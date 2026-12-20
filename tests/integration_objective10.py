"""Verify metadata provenance and local-only restrictions in disposable PG."""
from pathlib import Path
import tempfile
import unittest
from unittest.mock import Mock, patch
from uuid import uuid4
import psycopg
from psycopg.types.json import Jsonb
from evaluation.benchmark import TENANT, INGRESS, SCIENTIST
from tests.integration_privacy import PHYSICIAN
from uc_christus.ingress import Context, NoteInput, admit, IngressUnavailable
from uc_christus.local_evidence import LocalEvidenceStore
from uc_christus.access import ActorContext
from uc_christus.p1 import P1Error
from uc_christus.p1_service import certify
from uc_christus.p2_service import publish_est01, calculate
from uc_christus.communication import deliver, detail
from uc_christus.selector import ChatSelector

class Objective10Integration(unittest.TestCase):
    def test_metadata_provenance_and_network_guard(self):
        with tempfile.TemporaryDirectory() as tmp, psycopg.connect(autocommit=True) as conn:
            directory=Path(tmp)/"evidence"
            directory.mkdir(mode=0o700)
            store=LocalEvidenceStore(directory)
            fallback=Path(tmp)/"incidents.jsonl"
            conn.execute("SET ROLE uc_runtime")
            sid=publish_est01(conn,ActorContext(TENANT,SCIENTIST,uuid4(),"scientific"))
            ctx=Context(TENANT,INGRESS,uuid4())
            raw="Edad 55 años. DM2 desde 2018. HbA1c 8,5 %. VFG 60 mL/min. Sin insulina. No participa en otros estudios clínicos."
            note=NoteInput("NOTA-790","PAC-790",PHYSICIAN,"7","1",raw)
            a=admit(conn,ctx,note,fallback,evidence_store=store)
            self.assertEqual(a.status,"privacidad_validada")
            model=ChatSelector("https://example.test/v1/chat/completions","test-model","fake")
            with patch.object(model,"select") as call:
                with self.assertRaises(P1Error):
                    certify(conn,ctx,a.run_id,raw,sid,store,fallback,selector=model)
                call.assert_not_called()
            # Attempt forged structured metadata before legitimate certification.
            with conn.transaction(force_rollback=True):
                conn.execute("SELECT set_config('uc.tenant_id',%s,true),set_config('uc.actor_id',%s,true)",
                             (str(TENANT),str(INGRESS)))
                eid=conn.execute("""INSERT INTO uc.evaluations(tenant_id,run_id,note_id,study_version_id,engine_versions,input_fingerprint)
                    VALUES (%s,%s,%s,%s,'{}',repeat('a',64)) RETURNING evaluation_id""",
                    (TENANT,a.run_id,a.note_id,sid)).fetchone()[0]
                sql="""INSERT INTO uc.clinical_facts(tenant_id,evaluation_id,field_code,state,normalized_value,source,choice_audit)
                    VALUES (%s,%s,%s,'accepted',%s,'metadata',%s)"""
                audit=Jsonb({"reason":"structured_sex_code","field":"biological_sex_code"})
                with self.assertRaises(psycopg.errors.CheckViolation):
                    with conn.transaction():
                        conn.execute(sql,(TENANT,eid,"sex",Jsonb("2"),audit))
                with self.assertRaises(psycopg.errors.CheckViolation):
                    with conn.transaction():
                        conn.execute(sql,(TENANT,eid,"pregnancy",Jsonb(False),audit))
            p1=certify(conn,ctx,a.run_id,raw,sid,store,fallback)
            self.assertEqual(p1.status,"p1_validado")
            p2=calculate(conn,ctx,a.run_id,fallback)
            self.assertEqual(p2.result,"candidato")
            d=deliver(conn,ctx,a.run_id,fallback)
            medical=detail(conn,ActorContext(TENANT,PHYSICIAN,uuid4(),"physician"),d.alert_id)
            pregnancy=next(c for c in medical["criteria"] if c["code"]=="embarazo")
            self.assertEqual(pregnancy["status"],"no_aplica")
            self.assertEqual(pregnancy["evidence"],[])
            self.assertEqual(pregnancy["metadata_evidence"],[{"field":"biological_sex_code","value":"1","source":"metadata"}])
            conn.execute("RESET ROLE")
            row=conn.execute("""SELECT f.source,f.choice_audit,count(x.evidence_id)
                FROM uc.clinical_facts f LEFT JOIN uc.fact_evidence x USING(tenant_id,evaluation_id,fact_id)
                WHERE f.evaluation_id=%s AND f.field_code='sex' GROUP BY f.source,f.choice_audit""",(p1.evaluation_id,)).fetchone()
            self.assertEqual(row,("metadata",{"reason":"structured_sex_code","field":"biological_sex_code"},0))
            remote=Mock()
            remote.info.dbname="uc_test"
            remote.info.host="remote.example.test"
            with self.assertRaises(IngressUnavailable):
                admit(remote,ctx,note,fallback,evidence_store=store)
            remote.execute.assert_not_called()

if __name__=="__main__":
    unittest.main()
