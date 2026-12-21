"""Run after the SQL fixtures and regression scripts, on disposable PG16."""
import csv
import json
from pathlib import Path
import tempfile
import unittest
from uuid import UUID, uuid4

import psycopg

from uc_christus.ingress import Context, IngressUnavailable, NoteInput, admit, recover_evidence
from uc_christus.local_evidence import LocalEvidenceStore
from uc_christus.privacy import PrivacyBlocked, sanitize

A = UUID("10000000-0000-0000-0000-000000000001")
B = UUID("10000000-0000-0000-0000-000000000002")
ACTOR = UUID("20000000-0000-0000-0000-000000000001")
PHYSICIAN = UUID("20000000-0000-0000-0000-000000000003")
OTHER_PHYSICIAN = UUID("20000000-0000-0000-0000-000000000004")
CORPUS = Path(__file__).resolve().parents[1] / "data/original/notas_clinicas.csv"


class IntegrationTests(unittest.TestCase):
    def test_ingress_privacy_and_p3(self):
        with tempfile.TemporaryDirectory() as tmp, psycopg.connect(autocommit=True) as conn:
            fallback = Path(tmp) / "incidents.jsonl"
            directory = Path(tmp) / "evidence"
            directory.mkdir(mode=0o700)
            store = LocalEvidenceStore(directory)
            # Only the test administrator switches roles; actual service login
            # must be non-owner and have no BYPASSRLS.
            conn.execute("SET ROLE uc_runtime")
            with CORPUS.open(encoding="utf-8-sig", newline="") as source:
                rows = list(csv.DictReader(source))
            runs = []
            contexts = []
            for row in rows:
                ctx = Context(A, ACTOR, uuid4())
                note = NoteInput(row["nota_id"], row["paciente_id"], PHYSICIAN,
                                 row["tipo_identificador"], row["sexo_biologico_codigo"], row["texto"])
                result = admit(conn, ctx, note, fallback, evidence_store=store)
                self.assertEqual(result.status, "privacidad_validada")
                self.assertEqual(result.projection_payload(),sanitize(row["texto"]).projection_payload())
                self.assertTrue(all(result.safe.evidence(r.safe_start,r.safe_end)==row["texto"][r.original_start:r.original_end] for r in result.safe.ranges))
                runs.append(result.run_id)
                contexts.append(ctx)
                repeat = admit(conn, ctx, note, fallback, evidence_store=store)
                self.assertEqual(repeat.status, "solicitud_ya_procesada")
                with self.assertRaises(PrivacyBlocked):
                    repeat.projection_payload()
            ctx = Context(A, ACTOR, uuid4())
            blocked = admit(conn, ctx, NoteInput("NOTA-901", "PAC-901", PHYSICIAN, "7", "1",
                            "Paciente Persona Ficticia de 55 años.\u200b"), fallback, evidence_store=store)
            self.assertEqual(blocked.status, "bloqueado_privacidad")
            with self.assertRaises(PrivacyBlocked):
                blocked.projection_payload()
            badmeta = admit(conn, Context(A, ACTOR, uuid4()),
                            NoteInput("persona@example.test", "PAC-902", PHYSICIAN, "7", "1", "Edad 55 años."), fallback, evidence_store=store)
            self.assertEqual(badmeta.status, "bloqueado_privacidad")
            with self.assertRaises(IngressUnavailable):
                admit(conn, Context(B, ACTOR, uuid4()), NoteInput("NOTA-903", "PAC-903", PHYSICIAN, "7", "1",
                      "Edad 55 años."), fallback, evidence_store=store)
            with self.assertRaises(IngressUnavailable):
                admit(conn, Context(A, ACTOR, uuid4()), NoteInput("NOTA-904", "PAC-904", OTHER_PHYSICIAN, "7", "1",
                      "Edad 55 años."), fallback, evidence_store=store)
            # Force a failure of the terminal journal event itself. Note and
            # automatic mutation event must roll back; ingress survives.
            conn.execute("RESET ROLE")
            conn.execute("""ALTER TABLE uc.execution_journal ADD CONSTRAINT test_privacy_failure
                CHECK (event_type <> 'privacidad_validada') NOT VALID""")
            try:
                conn.execute("SET ROLE uc_runtime")
                with self.assertRaises(IngressUnavailable):
                    admit(conn, Context(A, ACTOR, uuid4()), NoteInput("NOTA-905", "PAC-905", PHYSICIAN, "7", "1",
                          "Edad 55 años."), fallback, evidence_store=store)
            finally:
                conn.execute("RESET ROLE")
                conn.execute("ALTER TABLE uc.execution_journal DROP CONSTRAINT test_privacy_failure")
            # Failure to persist local evidence must roll back the remote note.
            conn.execute("SET ROLE uc_runtime")
            missing = LocalEvidenceStore(Path(tmp) / "missing")
            with self.assertRaises(IngressUnavailable):
                admit(conn, Context(A, ACTOR, uuid4()),
                      NoteInput("NOTA-906", "PAC-906", PHYSICIAN, "7", "1", "Edad 55 años."),
                      fallback, evidence_store=missing)
            conn.execute("RESET ROLE")
            # A new store instance and connection recover only committed admissions.
            with psycopg.connect(autocommit=True) as fresh:
                fresh.execute("SET ROLE uc_runtime")
                for ctx, rid, row in zip(contexts, runs, rows):
                    recovered = recover_evidence(fresh, ctx, rid, row["texto"], LocalEvidenceStore(directory))
                    self.assertTrue(recovered == sanitize(row["texto"]),
                                    "recovery mismatch")
                with self.assertRaises(PrivacyBlocked):
                    recover_evidence(fresh, Context(B, ACTOR, contexts[0].request_id), runs[0], rows[0]["texto"], store)
                with self.assertRaises(PrivacyBlocked):
                    recover_evidence(fresh, Context(A, ACTOR, uuid4()), runs[0], rows[0]["texto"], store)
                with self.assertRaises(PrivacyBlocked):
                    recover_evidence(fresh, contexts[0], runs[0], rows[0]["texto"] + " ", store)
            incidents = [json.loads(line) for line in fallback.read_text().splitlines()]
            self.assertEqual(len(incidents), 4)
            self.assertTrue(all(set(x) == {"tenant_id","actor_id","request_id","run_id","event","version","at"}
                                for x in incidents))
            self.assertEqual(fallback.stat().st_mode & 0o777, 0o600)
            for rid, raw in zip(runs, (row["texto"] for row in rows)):
                saved = conn.execute("SELECT redacted_text FROM uc.clinical_notes WHERE tenant_id=%s AND run_id=%s",
                                     (A, rid)).fetchone()[0]
                self.assertTrue(saved == sanitize(raw).text, "persisted text mismatch")
                events = conn.execute("SELECT event_type FROM uc.execution_journal WHERE tenant_id=%s AND run_id=%s ORDER BY sequence",
                                      (A, rid)).fetchall()
                self.assertEqual(events, [("recibido",), ("nota_persistida",), ("privacidad_validada",)])
            for result in (blocked, badmeta):
                self.assertEqual(conn.execute("SELECT count(*) FROM uc.clinical_notes WHERE run_id=%s",
                                              (result.run_id,)).fetchone()[0], 0)
                self.assertEqual(conn.execute("SELECT event_type FROM uc.execution_journal WHERE run_id=%s ORDER BY sequence",
                                              (result.run_id,)).fetchall(), [("recibido",), ("bloqueado_privacidad",)])
            # The manifest written before the induced remote failure is an orphan.
            # A fresh authorized reader must not recover it as admitted evidence.
            orphan = incidents[2]
            orphan_run = UUID(orphan["run_id"])
            self.assertTrue((directory / f"{A}_{orphan_run}.json").is_file())
            with psycopg.connect(autocommit=True) as fresh:
                fresh.execute("SET ROLE uc_runtime")
                with self.assertRaises(PrivacyBlocked):
                    recover_evidence(fresh, Context(A, ACTOR, UUID(orphan["request_id"])),
                                     orphan_run, "Edad 55 años.", store)
            for incident in incidents[1:]:
                self.assertEqual(conn.execute("SELECT event_type FROM uc.execution_journal WHERE run_id=%s ORDER BY sequence",
                                              (incident["run_id"],)).fetchall(), [("recibido",), ("error_privacidad",)])
            self.assertEqual(conn.execute("SELECT count(*) FROM uc.clinical_notes WHERE source_note_code IN ('NOTA-904','NOTA-905','NOTA-906')").fetchone()[0], 0)


if __name__ == "__main__":
    unittest.main()
