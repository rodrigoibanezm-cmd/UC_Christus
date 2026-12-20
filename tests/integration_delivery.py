"""Delivery regressions: remote anchor, real login, ordered access commits."""
import csv
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import tempfile
import subprocess
import sys
import os
import time
import unittest
from uuid import uuid4,UUID

import psycopg

from uc_christus.ingress import Context,recover_evidence
from uc_christus.local_evidence import LocalEvidenceStore
from uc_christus.privacy import sanitize,PrivacyBlocked
from tests.integration_privacy import A,B,ACTOR,PHYSICIAN

AUDITOR=UUID("20000000-0000-0000-0000-000000000005")


class DeliveryControls(unittest.TestCase):
    def test_anchor_and_real_identity(self):
        with psycopg.connect(autocommit=True) as conn,tempfile.TemporaryDirectory() as tmp:
            with Path("data/original/notas_clinicas.csv").open(encoding="utf-8-sig",newline="") as f:
                row=next(r for r in csv.DictReader(f) if "Datos de contacto:" in r["texto"])
            raw=row["texto"]
            rid,nid,key,safe=conn.execute("""SELECT n.run_id,n.note_id,r.idempotency_key,n.redacted_text
                FROM uc.clinical_notes n JOIN uc.execution_runs r USING(tenant_id,run_id)
                WHERE n.tenant_id=%s AND n.revision=2 AND n.source_note_code=%s""",(A,row["nota_id"])).fetchone()
            store=LocalEvidenceStore(Path(tmp))
            store.save(A,rid,nid,raw,sanitize(raw))
            ctx=Context(A,ACTOR,key)
            conn.execute("SET ROLE uc_runtime")
            self.assertEqual(recover_evidence(conn,ctx,rid,raw,store).text,safe)
            # Rewrite RAW and manifest consistently, keeping sanitized text
            # identical. Independent immutable DB HMAC must still reject.
            altered=raw.partition("Datos de contacto:")[0]+"Datos de contacto: Persona Ficticia, correo: prueba@example.test."
            self.assertEqual(sanitize(altered).text,safe)
            next(Path(tmp).glob("*.json")).unlink()
            store.save(A,rid,nid,altered,sanitize(altered))
            with self.assertRaises(PrivacyBlocked):
                recover_evidence(conn,ctx,rid,altered,store)
            conn.execute("RESET ROLE")
            alert=conn.execute("""SELECT a.alert_id FROM uc.medical_alerts a
                JOIN uc.evaluations e USING(tenant_id,evaluation_id)
                JOIN uc.clinical_notes n USING(tenant_id,note_id)
                JOIN uc.studies s ON (s.tenant_id,s.study_version_id)=(e.tenant_id,e.study_version_id)
                WHERE a.tenant_id=%s AND a.physician_actor_id=%s
                AND n.revision=2 AND s.study_code='EST-01' AND e.pipeline_status='aviso_generado'
                LIMIT 1""",(A,PHYSICIAN)).fetchone()[0]
            conn.execute("CREATE ROLE uc_physician_ci LOGIN PASSWORD 'local_physician_test_only' NOINHERIT NOBYPASSRLS")
            conn.execute("GRANT uc_runtime TO uc_physician_ci")
            conn.execute("INSERT INTO uc.login_bindings VALUES (%s,%s,%s,'physician')",("uc_physician_ci",A,PHYSICIAN))
            dsn="host=localhost dbname=uc_test user=uc_physician_ci password=local_physician_test_only"
            with psycopg.connect(dsn,autocommit=True) as physician:
                physician.execute("SET ROLE uc_runtime")
                with physician.transaction():
                    physician.execute("SELECT set_config('uc.tenant_id',%s,true),set_config('uc.actor_id',%s,true)",(str(B),str(ACTOR)))
                    self.assertFalse(physician.execute("SELECT uc.allowed_tenant(%s,false)",(B,)).fetchone()[0])
                    self.assertEqual(physician.execute("SELECT count(*) FROM uc.evaluations").fetchone()[0],0)
                from uc_christus.access import authenticated_context
                from uc_christus.communication import detail
                bound=authenticated_context(physician,uuid4())
                self.assertEqual((bound.tenant_id,bound.actor_id,bound.role),(A,PHYSICIAN,"physician"))
                self.assertEqual(detail(physician,bound,alert)["alert_id"],str(alert))
            env={**os.environ,"UC_CLINICAL_DSN":dsn}
            p=subprocess.run([sys.executable,"-m","uc_christus.cli","detail",str(alert)],env=env,capture_output=True,text=True,timeout=10)
            self.assertEqual(p.returncode,0,p.stderr)
            p=subprocess.run([sys.executable,"-m","uc_christus.cli","detail",str(uuid4())],env=env,capture_output=True,text=True,timeout=10)
            self.assertEqual(p.returncode,1)
            conn.execute("DELETE FROM uc.login_bindings WHERE login_name='uc_physician_ci'")
            p=subprocess.run([sys.executable,"-m","uc_christus.cli","alerts"],env=env,capture_output=True,text=True,timeout=10)
            self.assertEqual(p.returncode,1)

    def test_access_commit_order(self):
        with psycopg.connect(autocommit=True) as admin,psycopg.connect(autocommit=True) as first:
            rid=admin.execute("SELECT run_id FROM uc.execution_runs WHERE tenant_id=%s LIMIT 1",(A,)).fetchone()[0]
            def append(conn):
                conn.execute("SET ROLE uc_auditor")
                conn.execute("SELECT set_config('uc.tenant_id',%s,true),set_config('uc.actor_id',%s,true)",(str(A),str(AUDITOR)))
                conn.execute("SELECT uc.record_access('get_run_trace','auditor',%s,NULL)",(rid,))
            def second():
                with psycopg.connect(autocommit=True,application_name="uc_access_order_test") as c:
                    with c.transaction():
                        append(c)
            with ThreadPoolExecutor(max_workers=1) as pool:
                with first.transaction():
                    append(first)
                    future=pool.submit(second)
                    deadline=time.monotonic()+5
                    waiting=False
                    while time.monotonic()<deadline:
                        waiting=admin.execute("""SELECT EXISTS(SELECT 1 FROM pg_stat_activity
                            WHERE application_name='uc_access_order_test' AND wait_event='advisory')""").fetchone()[0]
                        if waiting:
                            break
                        time.sleep(.05)
                    self.assertTrue(waiting)
                    self.assertFalse(future.done())
                future.result(timeout=5)
            ids=admin.execute("""SELECT access_id FROM uc.access_journal WHERE tenant_id=%s AND run_id=%s
                AND operation='get_run_trace' ORDER BY access_id DESC LIMIT 2""",(A,rid)).fetchall()
            self.assertGreater(ids[0][0],ids[1][0])


if __name__=="__main__":
    unittest.main()
