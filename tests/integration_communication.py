"""Synthetic end-to-end communication from persisted P2, no external send."""
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from threading import Barrier
import tempfile
import unittest
from uuid import UUID,uuid4

import psycopg

from uc_christus.access import ActorContext,AccessDenied
from uc_christus.communication import CommunicationError,deliver,list_alerts,detail,act,review_evaluation
from uc_christus.ingress import Context,NoteInput,admit
from uc_christus.recovery import reconcile,abandon_interrupted
from uc_christus.local_evidence import LocalEvidenceStore
from uc_christus.p1_service import certify
from uc_christus.p2_service import calculate,publish_est01
from tests.integration_privacy import A,B,ACTOR,PHYSICIAN,OTHER_PHYSICIAN

SCIENTIST=UUID("20000000-0000-0000-0000-000000000006")
SAME_TENANT_OTHER=UUID("20000000-0000-0000-0000-000000000007")
RAW=("Paciente hombre de 55 años. Diabetes mellitus tipo 2 diagnosticada en marzo de 2020. "
     "HbA1c 8,5 %. VFG 60 mL/min. No usa insulina. No participa en otros estudios clínicos.")


class CommunicationIntegration(unittest.TestCase):
    def test_delivery_and_human_review(self):
        with tempfile.TemporaryDirectory() as tmp, psycopg.connect(autocommit=True) as conn:
            path=Path(tmp)
            (path/"evidence").mkdir(mode=0o700)
            store=LocalEvidenceStore(path/"evidence")
            fallback=path/"incidents.jsonl"
            rows=conn.execute("""SELECT r.run_id,r.idempotency_key,e.result,e.evaluation_id
                FROM uc.evaluations e JOIN uc.execution_runs r USING(tenant_id,run_id)
                JOIN uc.clinical_notes n USING(tenant_id,note_id)
                JOIN uc.studies s USING(tenant_id,study_version_id)
                WHERE e.tenant_id=%s AND n.revision=2 AND s.study_code='EST-01'
                AND r.previous_run_id IS NULL AND e.pipeline_status='p2_evaluado'""",(A,)).fetchall()
            self.assertEqual(len(rows),60)
            conn.execute("SET ROLE uc_runtime")
            with self.assertRaises(AccessDenied):
                publish_est01(conn,Context(A,ACTOR,uuid4()))
            sid=publish_est01(conn,ActorContext(A,SCIENTIST,uuid4(),"scientific"))
            physician=ActorContext(A,PHYSICIAN,uuid4(),"physician")
            other=ActorContext(A,SAME_TENANT_OTHER,uuid4(),"physician")
            cross=ActorContext(B,OTHER_PHYSICIAN,uuid4(),"physician")
            alerts=[]
            for rid,key,result,eid in rows:
                ctx=Context(A,ACTOR,key)
                d=deliver(conn,ctx,rid,fallback)
                self.assertEqual(deliver(conn,ctx,rid,fallback),d)
                self.assertEqual(d.status,"aviso_generado" if result=="candidato" else "sin_aviso")
                if d.alert_id:
                    alerts.append(d.alert_id)
            self.assertEqual(len(alerts),20)
            self.assertEqual(len(list_alerts(conn,physician)),20)
            self.assertEqual(list_alerts(conn,other),[])
            self.assertEqual(list_alerts(conn,cross),[])
            with self.assertRaises(CommunicationError):
                list_alerts(conn,Context(A,ACTOR,uuid4()))
            for aid in alerts:
                dto=detail(conn,physician,aid)
                self.assertEqual(len(dto["criteria"]),7)
                self.assertLessEqual(len(dto["message"].split()),60)
                self.assertRegex(dto["message"],r"^PAC-[0-9]{3}\.")
                self.assertNotIn("@",str(dto))
                self.assertNotIn("Datos de contacto",str(dto))
            scientific=ActorContext(A,SCIENTIST,uuid4(),"scientific")
            for _,_,result,eid in rows:
                self.assertEqual(review_evaluation(conn,scientific,eid)["result"],result)
                self.assertEqual(review_evaluation(conn,physician,eid)["result"],result)
            for denied in (other,cross,Context(A,ACTOR,uuid4())):
                with self.assertRaises(CommunicationError):
                    review_evaluation(conn,denied,rows[0][3])
                with self.assertRaises(CommunicationError):
                    detail(conn,denied,alerts[0])
                with self.assertRaises(CommunicationError):
                    act(conn,denied,alerts[0],"visto",fallback)
            with self.assertRaises(CommunicationError):
                act(conn,physician,alerts[0],"acepto_evaluar",fallback)
            seen=ActorContext(A,PHYSICIAN,uuid4(),"physician")
            self.assertEqual(act(conn,seen,alerts[0],"visto",fallback),"visto")
            self.assertEqual(act(conn,seen,alerts[0],"visto",fallback),"visto")
            decision=ActorContext(A,PHYSICIAN,uuid4(),"physician")
            self.assertEqual(act(conn,decision,alerts[0],"acepto_evaluar",fallback),"acepto_evaluar")
            self.assertEqual(act(conn,decision,alerts[0],"acepto_evaluar",fallback),"acepto_evaluar")
            with self.assertRaises(CommunicationError):
                act(conn,ActorContext(A,PHYSICIAN,uuid4(),"physician"),alerts[0],"descartado",fallback)
            self.assertEqual(detail(conn,physician,alerts[0])["state"],"acepto_evaluar")
            seen2=ActorContext(A,PHYSICIAN,uuid4(),"physician")
            self.assertEqual(act(conn,seen2,alerts[1],"visto",fallback),"visto")
            self.assertEqual(act(conn,ActorContext(A,PHYSICIAN,uuid4(),"physician"),alerts[1],"descartado",fallback),"descartado")
            # Two distinct runs for the same patient/study; one alert, not two.
            def new_run(code,pac,recipient=PHYSICIAN):
                ctx=Context(A,ACTOR,uuid4())
                a=admit(conn,ctx,NoteInput(code,pac,recipient,"7","1",RAW),fallback,evidence_store=store)
                p=certify(conn,ctx,a.run_id,RAW,sid,store,fallback)
                self.assertEqual(calculate(conn,ctx,a.run_id,fallback).result,"candidato")
                return ctx,a.run_id,p.evaluation_id
            first=new_run("NOTA-994","PAC-994")
            second=new_run("NOTA-995","PAC-994")
            barrier=Barrier(2,timeout=10)
            def worker(row):
                with psycopg.connect(autocommit=True) as fresh:
                    fresh.execute("SET ROLE uc_runtime")
                    barrier.wait()
                    return deliver(fresh,row[0],row[1],fallback)
            with ThreadPoolExecutor(max_workers=2) as pool:
                d1,d2=list(pool.map(worker,(first,second)))
            self.assertEqual({d1.status,d2.status},{"aviso_generado","duplicado_suprimido"})
            reassigned=new_run("NOTA-993","PAC-994",SAME_TENANT_OTHER)
            self.assertEqual(deliver(conn,reassigned[0],reassigned[1],fallback).status,"aviso_generado")
            self.assertEqual(len(list_alerts(conn,other)),1)
            # Recipient revoked after P2, no delivery and no result change.
            bad=new_run("NOTA-996","PAC-996",SAME_TENANT_OTHER)
            conn.execute("RESET ROLE")
            conn.execute("UPDATE uc.tenant_memberships SET active=false WHERE tenant_id=%s AND actor_id=%s",(A,SAME_TENANT_OTHER))
            try:
                conn.execute("SET ROLE uc_runtime")
                with self.assertRaises(CommunicationError):
                    deliver(conn,bad[0],bad[1],fallback)
                with self.assertRaises(CommunicationError):
                    list_alerts(conn,other)
            finally:
                conn.execute("RESET ROLE")
                conn.execute("UPDATE uc.tenant_memberships SET active=true WHERE tenant_id=%s AND actor_id=%s",(A,SAME_TENANT_OTHER))
            self.assertEqual(conn.execute("SELECT pipeline_status,result FROM uc.evaluations WHERE evaluation_id=%s",(bad[2],)).fetchone(),
                             ("p2_evaluado","candidato"))
            conn.execute("SET ROLE uc_runtime")
            # Both incomplete commit directions must fail at transaction end.
            from psycopg.errors import CheckViolation
            for insert_only in (True,False):
                with self.assertRaises(CheckViolation):
                    with conn.transaction():
                        conn.execute("SELECT set_config('uc.tenant_id',%s,true),set_config('uc.actor_id',%s,true)",(str(A),str(ACTOR)))
                        if insert_only:
                            conn.execute("""INSERT INTO uc.medical_alerts
                                (tenant_id,evaluation_id,source_tenant_id,destination_tenant_id,physician_actor_id,message,template_version)
                                VALUES (%s,%s,%s,%s,%s,uc.alert_message(%s,%s),'alert-est01-1.0.0')""",
                                (A,bad[2],A,A,SAME_TENANT_OTHER,A,bad[2]))
                        else:
                            conn.execute("UPDATE uc.evaluations SET pipeline_status='aviso_generado' WHERE evaluation_id=%s",(bad[2],))
            # Fault on final communication journal rolls back alert and transition.
            conn.execute("SET ROLE uc_runtime")
            fault=new_run("NOTA-997","PAC-997")
            conn.execute("RESET ROLE")
            conn.execute("""ALTER TABLE uc.execution_journal ADD CONSTRAINT test_communication_failure
                CHECK(event_type <> 'communication_completed') NOT VALID""")
            try:
                conn.execute("SET ROLE uc_runtime")
                with self.assertRaises(CommunicationError):
                    deliver(conn,fault[0],fault[1],fallback)
            finally:
                conn.execute("RESET ROLE")
                conn.execute("ALTER TABLE uc.execution_journal DROP CONSTRAINT test_communication_failure")
            self.assertEqual(conn.execute("SELECT count(*) FROM uc.medical_alerts WHERE evaluation_id=%s",(fault[2],)).fetchone()[0],0)
            self.assertEqual(conn.execute("SELECT pipeline_status,result FROM uc.evaluations WHERE evaluation_id=%s",(fault[2],)).fetchone(),
                             ("p2_evaluado","candidato"))
            conn.execute("SET ROLE uc_runtime")
            self.assertEqual(deliver(conn,fault[0],fault[1],fallback).status,"aviso_generado")
            # Local incident replay is attributable, idempotent and does not
            # alter a clinical result. Unknown/denied records remain local.
            counts=reconcile(conn,fault[0],fallback)
            self.assertGreaterEqual(counts["imported"],1)
            self.assertGreater(counts["unresolved"],0)
            again=reconcile(conn,fault[0],fallback)
            self.assertEqual(again["imported"],0)
            self.assertEqual(again["already_imported"],counts["imported"])
            # Explicit recovery of a stopped ingress, never implicit dispatch.
            stopped=Context(A,ACTOR,uuid4())
            with conn.transaction():
                conn.execute("SELECT set_config('uc.tenant_id',%s,true),set_config('uc.actor_id',%s,true)",(str(A),str(ACTOR)))
                stopped_run=conn.execute("SELECT uc.start_run(%s,%s,'integration')",(A,stopped.request_id)).fetchone()[0]
            self.assertEqual(abandon_interrupted(conn,stopped,stopped_run),"error_privacidad")
            self.assertEqual(abandon_interrupted(conn,stopped,stopped_run),"no_change")
            self.assertEqual(abandon_interrupted(conn,fault[0],fault[1]),"no_change")
            # A stopped P1 has an admitted note but no certified facts.
            pctx=Context(A,ACTOR,uuid4())
            pa=admit(conn,pctx,NoteInput("NOTA-998","PAC-998",PHYSICIAN,"7","1",RAW),
                     fallback,evidence_store=store)
            with conn.transaction():
                conn.execute("SELECT set_config('uc.tenant_id',%s,true),set_config('uc.actor_id',%s,true)",(str(A),str(ACTOR)))
                conn.execute("""INSERT INTO uc.evaluations(tenant_id,run_id,note_id,study_version_id,engine_versions,input_fingerprint)
                    VALUES (%s,%s,%s,%s,'{}',repeat('a',64))""",(A,pa.run_id,pa.note_id,sid))
            self.assertEqual(abandon_interrupted(conn,pctx,pa.run_id),"error_tecnico")
            self.assertEqual(abandon_interrupted(conn,pctx,pa.run_id),"no_change")
            # Medical action also rolls back if its automatic P3 event fails.
            conn.execute("RESET ROLE")
            conn.execute("""ALTER TABLE uc.execution_journal ADD CONSTRAINT test_medical_failure
                CHECK(entity_type IS DISTINCT FROM 'alert_events') NOT VALID""")
            try:
                conn.execute("SET ROLE uc_runtime")
                with self.assertRaises(CommunicationError):
                    act(conn,ActorContext(A,PHYSICIAN,uuid4(),"physician"),alerts[2],"visto",fallback)
                self.assertEqual(detail(conn,physician,alerts[2])["state"],"pendiente")
            finally:
                conn.execute("RESET ROLE")
                conn.execute("ALTER TABLE uc.execution_journal DROP CONSTRAINT test_medical_failure")
            conn.execute("SET ROLE uc_runtime")
            conn.execute("RESET ROLE")
            self.assertEqual(conn.execute("SELECT count(*) FROM uc.alert_events WHERE alert_id=%s",(alerts[0],)).fetchone()[0],2)
            self.assertEqual(conn.execute("""SELECT count(*) FROM uc.execution_journal
                WHERE entity_type='alert_events' AND entity_key->>'alert_id'=%s""",(str(alerts[0]),)).fetchone()[0],2)
            self.assertEqual(conn.execute("SELECT count(*) FROM uc.medical_alerts WHERE tenant_id=%s AND patient_code='PAC-994' AND study_version_id=%s",(A,sid)).fetchone()[0],2)
            self.assertEqual(conn.execute("""SELECT count(*) FROM uc.execution_journal WHERE event_type='aviso_duplicado_suprimido'
                AND run_id=ANY(%s)""",([first[1],second[1]],)).fetchone()[0],1)
            print("Communication corpus: 20 alerts, 40 no-alert decisions; CA6 template and physician review checked")


if __name__=="__main__":
    unittest.main()
