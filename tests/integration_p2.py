"""Use the committed P1 output from integration_p1, no labels in runtime."""
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import tempfile
from threading import Barrier
import unittest
from uuid import UUID, uuid4

import psycopg

from uc_christus.ingress import Context, NoteInput, admit
from uc_christus.local_evidence import LocalEvidenceStore
from uc_christus.p1_service import certify
from uc_christus.p2 import P2Error
from uc_christus.access import ActorContext
from uc_christus.p2_service import calculate, publish_est01
from tests.integration_privacy import A,B,ACTOR,PHYSICIAN


class IntegrationP2(unittest.TestCase):
    def test_corpus_persistence_and_failures(self):
        with tempfile.TemporaryDirectory() as tmp, psycopg.connect(autocommit=True) as conn:
            directory = Path(tmp)/"evidence"
            directory.mkdir(mode=0o700)
            store = LocalEvidenceStore(directory)
            fallback = Path(tmp)/"incidents.jsonl"
            rows = conn.execute("""SELECT r.run_id,r.idempotency_key,n.source_note_code,e.evaluation_id
                FROM uc.execution_runs r JOIN uc.clinical_notes n USING(tenant_id,run_id)
                JOIN uc.evaluations e USING(tenant_id,run_id)
                JOIN uc.studies s USING(tenant_id,study_version_id)
                WHERE r.tenant_id=%s AND n.revision=2 AND s.study_code='EST-01'
                ORDER BY n.source_note_code""",(A,)).fetchall()
            self.assertEqual(len(rows),60)
            conn.execute("SET ROLE uc_runtime")
            sid = publish_est01(conn,ActorContext(A,UUID('20000000-0000-0000-0000-000000000006'),uuid4(),'scientific'))
            results = {}
            for rid,key,code,eid in rows:
                ctx = Context(A,ACTOR,key)
                result = calculate(conn,ctx,rid,fallback)
                self.assertEqual(result.evaluation_id,eid)
                self.assertEqual(calculate(conn,ctx,rid,fallback),result)
                results[code] = result.result
            self.assertEqual(results["NOTA-025"],"revisar")
            self.assertEqual(results["NOTA-028"],"no_candidato")
            rid,key,_,_ = rows[0]
            with self.assertRaises(P2Error):
                calculate(conn,Context(B,ACTOR,key),rid,fallback)
            with self.assertRaises(P2Error):
                calculate(conn,Context(A,ACTOR,uuid4()),rid,fallback)
            # No P1 yet: reject without manufacturing a clinical result.
            ctx = Context(A,ACTOR,uuid4())
            raw = "Edad 55 años. No usa insulina."
            admission = admit(conn,ctx,NoteInput("NOTA-992","PAC-992",PHYSICIAN,"7","1",raw),
                              fallback,evidence_store=store)
            with self.assertRaises(P2Error):
                calculate(conn,ctx,admission.run_id,fallback)
            p1 = certify(conn,ctx,admission.run_id,raw,sid,store,fallback)
            # Concurrent calculation, same immutable result, one completion event.
            barrier = Barrier(2,timeout=10)
            def worker():
                with psycopg.connect(autocommit=True) as fresh:
                    fresh.execute("SET ROLE uc_runtime")
                    barrier.wait()
                    return calculate(fresh,ctx,admission.run_id,fallback)
            with ThreadPoolExecutor(max_workers=2) as pool:
                a,b = list(pool.map(lambda _:worker(),range(2)))
            self.assertEqual(a,b)
            self.assertEqual(a.result,"revisar")
            # Fail terminal P3 after all criteria have been written.
            badctx = Context(A,ACTOR,uuid4())
            bad = admit(conn,badctx,NoteInput("NOTA-993","PAC-993",PHYSICIAN,"7","1",raw),
                        fallback,evidence_store=store)
            badp1 = certify(conn,badctx,bad.run_id,raw,sid,store,fallback)
            conn.execute("RESET ROLE")
            conn.execute("""ALTER TABLE uc.execution_journal ADD CONSTRAINT test_p2_failure
                CHECK(event_type <> 'p2_completed') NOT VALID""")
            try:
                conn.execute("SET ROLE uc_runtime")
                with self.assertRaises(P2Error):
                    calculate(conn,badctx,bad.run_id,fallback)
            finally:
                conn.execute("RESET ROLE")
                conn.execute("ALTER TABLE uc.execution_journal DROP CONSTRAINT test_p2_failure")
            self.assertEqual(conn.execute("SELECT pipeline_status,result FROM uc.evaluations WHERE evaluation_id=%s",
                                          (badp1.evaluation_id,)).fetchone(),("error_tecnico",None))
            for table in ("criterion_results","criterion_facts"):
                self.assertEqual(conn.execute("SELECT count(*) FROM uc."+table+" WHERE evaluation_id=%s",
                                              (badp1.evaluation_id,)).fetchone()[0],0)
            self.assertEqual(conn.execute("SELECT count(*) FROM uc.clinical_facts WHERE evaluation_id=%s",
                                          (badp1.evaluation_id,)).fetchone()[0],9)
            for rid,_,code,eid in rows:
                criteria = conn.execute("""SELECT c.criterion_code,r.status FROM uc.criterion_results r
                    JOIN uc.study_criteria c USING(tenant_id,study_version_id,criterion_id)
                    WHERE r.tenant_id=%s AND r.evaluation_id=%s""",(A,eid)).fetchall()
                self.assertEqual(len(criteria),7)
                if code=="NOTA-025":
                    self.assertEqual(dict(criteria)["hba1c"],"sin_info")
                if code=="NOTA-028":
                    self.assertEqual(dict(criteria)["insulina"],"cumple")
                    evidence = conn.execute("""SELECT v.literal_text FROM uc.criterion_results r
                        JOIN uc.study_criteria c USING(tenant_id,study_version_id,criterion_id)
                        JOIN uc.criterion_facts x USING(tenant_id,evaluation_id,criterion_id)
                        JOIN uc.fact_evidence f USING(tenant_id,evaluation_id,fact_id)
                        JOIN uc.evidence_fragments v USING(tenant_id,evaluation_id,evidence_id)
                        WHERE r.tenant_id=%s AND r.evaluation_id=%s AND c.criterion_code='insulina'""",
                        (A,eid)).fetchall()
                    self.assertTrue(any("insulina" in v[0].lower() for v in evidence))
                self.assertEqual(conn.execute("SELECT count(*) FROM uc.execution_journal WHERE run_id=%s AND event_type='p2_completed'",
                                              (rid,)).fetchone()[0],1)
            self.assertEqual(conn.execute("SELECT count(*) FROM uc.execution_journal WHERE run_id=%s AND event_type='p2_completed'",
                                          (admission.run_id,)).fetchone()[0],1)
            self.assertEqual(conn.execute("SELECT count(*) FROM uc.execution_journal WHERE run_id=%s AND event_type='p2_failed'",
                                          (bad.run_id,)).fetchone()[0],1)
            self.assertEqual(conn.execute("SELECT count(*) FROM uc.medical_alerts WHERE evaluation_id=ANY(%s)",
                                          ([r[3] for r in rows],)).fetchone()[0],0)
            print("P2 corpus:",len(results),"notes,",len(results)*7,"criteria;",
                  {k:list(results.values()).count(k) for k in ("candidato","no_candidato","revisar")})


if __name__=="__main__":
    unittest.main()
