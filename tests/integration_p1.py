"""Disposable PG16, synthetic only; independent sessions and mock selector."""
from concurrent.futures import ThreadPoolExecutor
import csv
import json
from pathlib import Path
import tempfile
from threading import Barrier
import unittest
from uuid import UUID, uuid4

import psycopg

from uc_christus.ingress import Context, NoteInput, admit
from uc_christus.local_evidence import LocalEvidenceStore
from uc_christus.p1 import FIELDS, P1Error
from uc_christus.p1_service import certify
from uc_christus.access import ActorContext
from uc_christus.p2_service import publish_est01
from tests.integration_privacy import A, B, ACTOR, PHYSICIAN

CORPUS = Path(__file__).resolve().parents[1] / "data/original/notas_clinicas.csv"


class FakeSelector:
    model = "test-selector"
    def __init__(self, option):
        self.option = option
        self.calls = 0
    def select(self, req):
        self.calls += 1
        return json.dumps({"request_id":req["request_id"],"selected_option_id":self.option})


class IntegrationP1(unittest.TestCase):
    def test_full_flow_and_concurrency(self):
        with tempfile.TemporaryDirectory() as tmp, psycopg.connect(autocommit=True) as conn:
            directory = Path(tmp) / "evidence"
            directory.mkdir(mode=0o700)
            store = LocalEvidenceStore(directory)
            fallback = Path(tmp) / "incidents.jsonl"
            conn.execute("SET ROLE uc_runtime")
            STUDY = publish_est01(conn,ActorContext(A,UUID('20000000-0000-0000-0000-000000000006'),uuid4(),'scientific'))
            with CORPUS.open(encoding="utf-8-sig", newline="") as source:
                rows = list(csv.DictReader(source))
            # Integration privacy already inserted revision 1 in this DB.
            admissions = []
            for row in rows:
                ctx = Context(A,ACTOR,uuid4())
                note = NoteInput(row["nota_id"],row["paciente_id"],PHYSICIAN,row["tipo_identificador"],
                                 row["sexo_biologico_codigo"],row["texto"],revision=2)
                admission = admit(conn,ctx,note,fallback,evidence_store=store)
                self.assertEqual(admission.status,"privacidad_validada")
                result = certify(conn,ctx,admission.run_id,note.raw,STUDY,store,fallback)
                self.assertEqual(result.status,"p1_validado")
                admissions.append((ctx,admission.run_id,note.raw,result))
            ctx, origin, raw, first = admissions[0]
            repeat = certify(conn,ctx,origin,raw,STUDY,store,fallback)
            self.assertEqual(repeat,first)
            # Explicit reevaluation: same immutable note, distinct run, prior link.
            fake = FakeSelector("O3")
            key = uuid4()
            second = certify(conn,ctx,origin,raw,STUDY,store,fallback,selector=fake,
                             previous_run=origin,reevaluation_key=key)
            self.assertEqual(second.status,"p1_validado")
            self.assertNotEqual(second.run_id,origin)
            self.assertEqual(fake.calls,0)
            self.assertEqual(certify(conn,ctx,origin,raw,STUDY,store,fallback,selector=fake,
                                     previous_run=origin,reevaluation_key=key),second)
            self.assertEqual(fake.calls,0)
            with self.assertRaises(P1Error):
                certify(conn,ctx,origin,raw,STUDY,store,fallback,
                        previous_run=admissions[1][1],reevaluation_key=uuid4())
            with self.assertRaises(P1Error):
                certify(conn,Context(B,ACTOR,ctx.request_id),origin,raw,STUDY,store,fallback)
            with self.assertRaises(P1Error):
                certify(conn,ctx,origin,raw+" ",STUDY,store,fallback)
            invalid = FakeSelector("O9")
            badkey = uuid4()
            third=certify(conn,ctx,origin,raw,STUDY,store,fallback,selector=invalid,
                        previous_run=second.run_id,reevaluation_key=badkey)
            self.assertEqual(third.status,"p1_validado")
            self.assertEqual(invalid.calls,0)
            # A relevant unprojectable contradiction must invalidate the whole
            # fact, with no unilateral evidence and no selector dispatch.
            xctx=Context(A,ACTOR,uuid4())
            xraw="Edad 55 años. No usa insulina. Usa insulina, informado por médico: Persona Ficticia."
            xa=admit(conn,xctx,NoteInput("NOTA-992","PAC-992",PHYSICIAN,"7","1",xraw,revision=313),fallback,evidence_store=store)
            self.assertEqual(xa.status,"privacidad_validada")
            xr=certify(conn,xctx,xa.run_id,xraw,STUDY,store,fallback,selector=fake)
            self.assertEqual(xr.status,"p1_validado")
            self.assertEqual(fake.calls,0)
            conn.execute("RESET ROLE")
            xfact=conn.execute("""SELECT f.state,f.normalized_value,f.choice_audit,count(x.evidence_id)
                FROM uc.clinical_facts f LEFT JOIN uc.fact_evidence x USING(tenant_id,evaluation_id,fact_id)
                WHERE f.evaluation_id=%s AND f.field_code='insulin_current' GROUP BY f.state,f.normalized_value,f.choice_audit""",(xr.evaluation_id,)).fetchone()
            self.assertEqual(xfact,("missing",None,{"reason":"context_conflict_unprojectable"},0))
            conn.execute("SET ROLE uc_runtime")
            # Concurrent requests share a single evaluation; no model call.
            cctx = Context(A,ACTOR,uuid4())
            craw = "Edad 55 años. No usa insulina."
            ca = admit(conn,cctx,NoteInput("NOTA-990","PAC-990",PHYSICIAN,"7","1",craw),
                       fallback,evidence_store=store)
            barrier = Barrier(2,timeout=10)
            def worker():
                with psycopg.connect(autocommit=True) as fresh:
                    fresh.execute("SET ROLE uc_runtime")
                    model = FakeSelector("O2")
                    barrier.wait()
                    result = certify(fresh,cctx,ca.run_id,craw,STUDY,store,fallback,selector=model)
                    return result,model.calls
            with ThreadPoolExecutor(max_workers=2) as pool:
                a,b = list(pool.map(lambda _:worker(),range(2)))
            self.assertEqual(a[0].evaluation_id,b[0].evaluation_id)
            self.assertEqual(a[1]+b[1],0)
            # Fail the final semantic journal event after facts and links
            # have been written. The whole P1 transaction must roll back.
            fault_ctx = Context(A,ACTOR,uuid4())
            fault_raw = "Edad 55 años. No usa insulina."
            fault = admit(conn,fault_ctx,NoteInput("NOTA-991","PAC-991",PHYSICIAN,"7","1",fault_raw),
                          fallback,evidence_store=store)
            conn.execute("RESET ROLE")
            conn.execute("""ALTER TABLE uc.execution_journal ADD CONSTRAINT test_p1_failure
                CHECK (event_type <> 'p1_completed') NOT VALID""")
            try:
                conn.execute("SET ROLE uc_runtime")
                with self.assertRaises(P1Error):
                    certify(conn,fault_ctx,fault.run_id,fault_raw,STUDY,store,fallback)
            finally:
                conn.execute("RESET ROLE")
                conn.execute("ALTER TABLE uc.execution_journal DROP CONSTRAINT test_p1_failure")
            fault_eval = conn.execute("SELECT evaluation_id,pipeline_status,result FROM uc.evaluations WHERE run_id=%s",
                                      (fault.run_id,)).fetchone()
            self.assertEqual(fault_eval[1:],("error_tecnico",None))
            for table in ("clinical_facts","evidence_fragments","fact_evidence"):
                self.assertEqual(conn.execute("SELECT count(*) FROM uc."+table+" WHERE evaluation_id=%s",
                                              (fault_eval[0],)).fetchone()[0],0)
            self.assertEqual(conn.execute("SELECT count(*) FROM uc.execution_journal WHERE run_id=%s AND event_type='p1_failed'",
                                          (fault.run_id,)).fetchone()[0],1)
            for _,rid,raw,result in admissions:
                facts = conn.execute("SELECT field_code,state FROM uc.clinical_facts WHERE evaluation_id=%s",
                                     (result.evaluation_id,)).fetchall()
                self.assertEqual({x[0] for x in facts},set(FIELDS))
                evidence = conn.execute("SELECT literal_text FROM uc.evidence_fragments WHERE evaluation_id=%s",
                                        (result.evaluation_id,)).fetchall()
                self.assertTrue(all(x[0] in raw for x in evidence),"literal mismatch")
                self.assertEqual(conn.execute("SELECT result FROM uc.evaluations WHERE evaluation_id=%s",
                                              (result.evaluation_id,)).fetchone()[0],None)
                self.assertEqual(conn.execute("SELECT count(*) FROM uc.execution_journal WHERE run_id=%s AND event_type='p1_completed'",
                                              (rid,)).fetchone()[0],1)
            self.assertEqual(conn.execute("SELECT previous_run_id FROM uc.execution_runs WHERE run_id=%s",
                                          (second.run_id,)).fetchone()[0],origin)
            self.assertEqual(conn.execute("SELECT state FROM uc.clinical_facts WHERE evaluation_id=%s AND field_code='insulin_current'",
                                          (second.evaluation_id,)).fetchone()[0],"accepted")
            failed = conn.execute("""SELECT e.evaluation_id,e.pipeline_status,e.result FROM uc.evaluations e
                JOIN uc.execution_runs r USING(tenant_id,run_id) WHERE r.idempotency_key=%s""",
                (badkey,)).fetchone()
            self.assertEqual(failed[1:],("p1_validado",None))
            self.assertEqual(conn.execute("SELECT count(*) FROM uc.clinical_facts WHERE evaluation_id=%s",
                                          (failed[0],)).fetchone()[0],9)
            seq = conn.execute("SELECT sequence FROM uc.execution_journal WHERE run_id=%s ORDER BY sequence",
                               (ca.run_id,)).fetchall()
            self.assertEqual([x[0] for x in seq],list(range(1,len(seq)+1)))
            self.assertEqual(conn.execute("SELECT count(*) FROM uc.clinical_facts WHERE evaluation_id=%s",
                                          (a[0].evaluation_id,)).fetchone()[0],len(FIELDS))
            # Direct SQL must also reject an unrelated same-tenant note.
            conn.execute("SET ROLE uc_runtime")
            with conn.transaction():
                conn.execute("SELECT set_config('uc.tenant_id',%s,true),set_config('uc.actor_id',%s,true)",
                             (str(A),str(ACTOR)))
                rid = conn.execute("SELECT uc.start_run(%s,%s,'integration')",(A,uuid4())).fetchone()[0]
                note_id = conn.execute("SELECT note_id FROM uc.clinical_notes WHERE run_id=%s",(origin,)).fetchone()[0]
                with self.assertRaises(psycopg.errors.CheckViolation):
                    with conn.transaction():
                        conn.execute("""INSERT INTO uc.evaluations
                            (tenant_id,run_id,note_id,study_version_id,engine_versions,input_fingerprint)
                            VALUES (%s,%s,%s,%s,'{}',repeat('a',64))""",(A,rid,note_id,STUDY))
            conn.execute("RESET ROLE")


if __name__ == "__main__":
    unittest.main()
