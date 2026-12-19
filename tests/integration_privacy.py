"""Run after the SQL fixtures and regression scripts, on disposable PG16."""
import csv
import json
from pathlib import Path
import tempfile
import unittest
from uuid import UUID, uuid4

import psycopg

from uc_christus.ingress import Context, IngressUnavailable, NoteInput, admit
from uc_christus.privacy import PrivacyBlocked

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
            # Only the test administrator switches roles; actual service login
            # must be non-owner and have no BYPASSRLS.
            conn.execute("SET ROLE uc_runtime")
            with CORPUS.open(encoding="utf-8-sig", newline="") as source:
                rows = list(csv.DictReader(source))
            runs = []
            for row in rows:
                ctx = Context(A, ACTOR, uuid4())
                note = NoteInput(row["nota_id"], row["paciente_id"], PHYSICIAN,
                                 row["tipo_identificador"], row["sexo_biologico_codigo"], row["texto"])
                result = admit(conn, ctx, note, fallback)
                self.assertEqual(result.status, "privacidad_validada")
                self.assertTrue(result.external_payload()["text"] == row["texto"].partition("Datos de contacto:")[0].rstrip(), "payload mismatch")
                runs.append(result.run_id)
                repeat = admit(conn, ctx, note, fallback)
                self.assertEqual(repeat.status, "solicitud_ya_procesada")
                with self.assertRaises(PrivacyBlocked):
                    repeat.external_payload()
            ctx = Context(A, ACTOR, uuid4())
            blocked = admit(conn, ctx, NoteInput("NOTA-901", "PAC-901", PHYSICIAN, "7", "1",
                            "Paciente Persona Ficticia de 55 años."), fallback)
            self.assertEqual(blocked.status, "bloqueado_privacidad")
            with self.assertRaises(PrivacyBlocked):
                blocked.external_payload()
            badmeta = admit(conn, Context(A, ACTOR, uuid4()),
                            NoteInput("persona@example.test", "PAC-902", PHYSICIAN, "7", "1", "Edad 55 años."), fallback)
            self.assertEqual(badmeta.status, "bloqueado_privacidad")
            with self.assertRaises(IngressUnavailable):
                admit(conn, Context(B, ACTOR, uuid4()), NoteInput("NOTA-903", "PAC-903", PHYSICIAN, "7", "1",
                      "Edad 55 años."), fallback)
            with self.assertRaises(IngressUnavailable):
                admit(conn, Context(A, ACTOR, uuid4()), NoteInput("NOTA-904", "PAC-904", OTHER_PHYSICIAN, "7", "1",
                      "Edad 55 años."), fallback)
            # Force a failure of the terminal journal event itself. Note and
            # automatic mutation event must roll back; ingress survives.
            conn.execute("RESET ROLE")
            conn.execute("""ALTER TABLE uc.execution_journal ADD CONSTRAINT test_privacy_failure
                CHECK (event_type <> 'privacidad_validada') NOT VALID""")
            try:
                conn.execute("SET ROLE uc_runtime")
                with self.assertRaises(IngressUnavailable):
                    admit(conn, Context(A, ACTOR, uuid4()), NoteInput("NOTA-905", "PAC-905", PHYSICIAN, "7", "1",
                          "Edad 55 años."), fallback)
            finally:
                conn.execute("RESET ROLE")
                conn.execute("ALTER TABLE uc.execution_journal DROP CONSTRAINT test_privacy_failure")
            incidents = [json.loads(line) for line in fallback.read_text().splitlines()]
            self.assertEqual(len(incidents), 3)
            self.assertTrue(all(set(x) == {"tenant_id","actor_id","request_id","run_id","event","version","at"}
                                for x in incidents))
            self.assertEqual(fallback.stat().st_mode & 0o777, 0o600)
            for rid, raw in zip(runs, (row["texto"] for row in rows)):
                saved = conn.execute("SELECT redacted_text FROM uc.clinical_notes WHERE tenant_id=%s AND run_id=%s",
                                     (A, rid)).fetchone()[0]
                self.assertTrue(saved == raw.partition("Datos de contacto:")[0].rstrip(), "persisted text mismatch")
                events = conn.execute("SELECT event_type FROM uc.execution_journal WHERE tenant_id=%s AND run_id=%s ORDER BY sequence",
                                      (A, rid)).fetchall()
                self.assertEqual(events, [("recibido",), ("nota_persistida",), ("privacidad_validada",)])
            for result in (blocked, badmeta):
                self.assertEqual(conn.execute("SELECT count(*) FROM uc.clinical_notes WHERE run_id=%s",
                                              (result.run_id,)).fetchone()[0], 0)
                self.assertEqual(conn.execute("SELECT event_type FROM uc.execution_journal WHERE run_id=%s ORDER BY sequence",
                                              (result.run_id,)).fetchall(), [("recibido",), ("bloqueado_privacidad",)])
            for incident in incidents[1:]:
                self.assertEqual(conn.execute("SELECT event_type FROM uc.execution_journal WHERE run_id=%s ORDER BY sequence",
                                              (incident["run_id"],)).fetchall(), [("recibido",), ("error_privacidad",)])
            self.assertEqual(conn.execute("SELECT count(*) FROM uc.clinical_notes WHERE source_note_code IN ('NOTA-904','NOTA-905')").fetchone()[0], 0)


if __name__ == "__main__":
    unittest.main()
