"""P4 contract, P3 access audit and actual MCP stdio process on synthetic data."""
import csv
import json
import os
from pathlib import Path
import subprocess
import sys
import unittest
from uuid import UUID,uuid4

import psycopg

from uc_christus.auditor import AuditContext,AuditError,query
from uc_christus.communication import CommunicationError,detail
from uc_christus.access import ActorContext
from tests.integration_privacy import A,B,ACTOR,PHYSICIAN

AUDITOR=UUID("20000000-0000-0000-0000-000000000005")


class AuditorIntegration(unittest.TestCase):
    def test_p4_and_access_audit(self):
        with psycopg.connect(autocommit=True) as conn:
            rows=conn.execute("""SELECT e.evaluation_id,e.run_id,e.result,n.source_note_code
                FROM uc.evaluations e JOIN uc.clinical_notes n USING(tenant_id,note_id)
                JOIN uc.studies s USING(tenant_id,study_version_id)
                JOIN uc.execution_runs r ON (r.tenant_id,r.run_id)=(e.tenant_id,e.run_id)
                WHERE e.tenant_id=%s AND n.revision=2 AND r.previous_run_id IS NULL
                AND s.study_code='EST-01' AND e.result IS NOT NULL""",(A,)).fetchall()
            self.assertEqual(len(rows),60)
            with Path("data/original/notas_clinicas.csv").open(encoding="utf-8-sig",newline="") as f:
                raw={r["nota_id"]:r["texto"] for r in csv.DictReader(f)}
            blocked=conn.execute("""SELECT run_id FROM uc.execution_journal WHERE tenant_id=%s
                AND event_type='bloqueado_privacidad' LIMIT 1""",(A,)).fetchone()[0]
            other_run=conn.execute("SELECT run_id FROM uc.execution_runs WHERE tenant_id=%s LIMIT 1",(B,)).fetchone()[0]
            alert=conn.execute("""SELECT a.alert_id FROM uc.medical_alerts a JOIN uc.evaluations e USING(tenant_id,evaluation_id)
                WHERE a.tenant_id=%s AND a.physician_actor_id=%s AND e.evaluation_id=ANY(%s) LIMIT 1""",
                (A,PHYSICIAN,[r[0] for r in rows])).fetchone()[0]
            expected=conn.execute("""SELECT count(*),count(result),count(*) FILTER(WHERE result='candidato'),
                count(*) FILTER(WHERE result='no_candidato'),count(*) FILTER(WHERE result='revisar')
                FROM uc.evaluations e JOIN uc.studies s USING(tenant_id,study_version_id)
                WHERE e.tenant_id=%s AND s.study_code='EST-01'""",(A,)).fetchone()
            expected_criteria={}
            for eid,code,status in conn.execute("""SELECT r.evaluation_id,c.criterion_code,r.status
                FROM uc.criterion_results r JOIN uc.study_criteria c USING(tenant_id,study_version_id,criterion_id)
                WHERE r.tenant_id=%s AND r.evaluation_id=ANY(%s)""",(A,[r[0] for r in rows])).fetchall():
                expected_criteria.setdefault(eid,{})[code]=status
            conn.execute("SET ROLE uc_auditor")
            ctx=AuditContext(A,AUDITOR)
            for eid,rid,result,code in rows:
                dto=query(conn,ctx,"get_evaluation",{"evaluation_id":str(eid)})["data"]
                self.assertEqual(dto["result"],result)
                self.assertEqual(len(dto["facts"]),9)
                self.assertEqual(len(dto["criteria"]),7)
                self.assertEqual(len(dto["protocol_rules"]),7)
                self.assertEqual({c["criterion_code"]:c["status"] for c in dto["criteria"]},expected_criteria[eid])
                self.assertEqual(dto["run_id"],rid)
                self.assertNotIn("redacted_text",dto)
                for e in dto["evidence"]:
                    self.assertIn(e["literal_text"],raw[code])
                self.assertTrue(all(x["fact_id"] in {f["fact_id"] for f in dto["facts"]} for x in dto["criterion_facts"]))
            # Reconstruct each classification and a blocked ingress, paginate
            # P3 with a fixed access watermark to avoid chasing own reads.
            for result in ("candidato","no_candidato","revisar"):
                rid=next(r[1] for r in rows if r[2]==result)
                events=[]
                cursor=0
                while cursor is not None:
                    page=query(conn,ctx,"get_run_trace",{"run_id":str(rid),"after_sequence":cursor,"limit":10})["data"]
                    events.extend(page["events"])
                    cursor=page["next_sequence"]
                self.assertEqual([e["sequence"] for e in events],list(range(1,len(events)+1)))
                self.assertIn("p2_completed",[e["event_type"] for e in events])
            # The access stream must stop at the first page watermark,
            # even though each subsequent page itself creates an access.
            rid=rows[0][1]
            page=query(conn,ctx,"get_run_trace",{"run_id":str(rid),"limit":1})["data"]
            watermark=page["access_through_id"]
            seen=[a["access_id"] for a in page["accesses"]]
            cursor=page["next_access_id"]
            for _ in range(100):
                if cursor is None:
                    break
                page=query(conn,ctx,"get_run_trace",{"run_id":str(rid),"limit":1,
                    "after_access_id":cursor,"access_through_id":watermark})["data"]
                seen.extend(a["access_id"] for a in page["accesses"])
                cursor=page["next_access_id"]
            self.assertIsNone(cursor)
            self.assertTrue(seen and max(seen)<=watermark and len(seen)==len(set(seen)))
            trace=query(conn,ctx,"get_run_trace",{"run_id":str(blocked)})["data"]
            self.assertIn("bloqueado_privacidad",[e["event_type"] for e in trace["events"]])
            self.assertTrue(all(e["evaluation_id"] is None for e in trace["events"]))
            cursor=None
            ids=[]
            while True:
                args={"limit":7}
                if cursor:
                    args["cursor"]=str(cursor)
                page=query(conn,ctx,"list_evaluations",args)["data"]
                ids.extend(r["evaluation_id"] for r in page["evaluations"])
                cursor=page["next_cursor"]
                if cursor is None:
                    break
            self.assertEqual(len(ids),len(set(ids)))
            self.assertEqual(len(ids),expected[0])
            summary=query(conn,ctx,"get_quality_summary",{})["data"]
            self.assertEqual(tuple(summary["counts"][k] for k in ("evaluations","classified","candidato","no_candidato","revisar")),expected)
            self.assertIsNone(summary["accuracy"])
            self.assertEqual(summary["inference_cost"]["unknown_cost_events"],0)
            self.assertGreater(summary["inference_cost"]["known_cost_events"],0)
            self.assertEqual(summary["inference_cost"]["known_cost_usd"],0)
            self.assertEqual(query(conn,ctx,"get_quality_summary",{"from_date":"1900-01-01","to_date":"1900-01-02"})["data"]["counts"]["evaluations"],0)
            for operation,args in (("get_run_trace",{"run_id":str(other_run)}),
                ("get_evaluation",{"evaluation_id":str(uuid4())}),
                ("list_evaluations",{"tenant_id":str(B)}),("list_evaluations",{"limit":101}),
                ("get_quality_summary",{"from_date":"2026-12-20","to_date":"2026-12-19"}),
                ("execute_sql",{"sql":"DELETE FROM uc.evaluations"})):
                with self.assertRaises(AuditError):
                    query(conn,ctx,operation,args)
            with self.assertRaises(AuditError):
                query(conn,AuditContext(B,AUDITOR),"list_evaluations",{})
            with self.assertRaises(AuditError):
                query(conn,AuditContext(A,ACTOR),"list_evaluations",{})
            with conn.transaction():
                conn.execute("SELECT set_config('uc.tenant_id',%s,true),set_config('uc.actor_id',%s,true)",(str(A),str(AUDITOR)))
                for sql in ("SELECT redacted_text FROM uc.clinical_notes","DELETE FROM uc.evaluations",
                            "DELETE FROM uc.access_journal","INSERT INTO uc.access_journal(tenant_id) VALUES (uc.current_tenant())"):
                    with self.assertRaises(psycopg.errors.InsufficientPrivilege):
                        with conn.transaction():
                            conn.execute(sql)
            conn.execute("RESET ROLE")
            self.assertEqual(conn.execute("SELECT count(*) FROM uc.access_journal WHERE tenant_id=%s AND operation='get_evaluation' AND outcome='allowed'",(A,)).fetchone()[0],60)
            self.assertGreaterEqual(conn.execute("SELECT count(*) FROM uc.access_journal WHERE operation='medical_review'").fetchone()[0],120)
            self.assertGreater(conn.execute("SELECT count(*) FROM uc.access_journal WHERE outcome=\'denied\'").fetchone()[0],0)
            # If access audit fails, neither clinical nor MCP data is returned.
            conn.execute("ALTER TABLE uc.access_journal ADD CONSTRAINT test_access_failure CHECK(false) NOT VALID")
            try:
                conn.execute("SET ROLE uc_auditor")
                with self.assertRaises(AuditError):
                    query(conn,ctx,"get_evaluation",{"evaluation_id":str(rows[0][0])})
                conn.execute("RESET ROLE")
                conn.execute("SET ROLE uc_runtime")
                with self.assertRaises(CommunicationError):
                    detail(conn,ActorContext(A,PHYSICIAN,uuid4(),"physician"),alert)
            finally:
                conn.execute("RESET ROLE")
                conn.execute("ALTER TABLE uc.access_journal DROP CONSTRAINT test_access_failure")
            # Actual subprocess using a non-admin login with only auditor membership.
            conn.execute("CREATE ROLE uc_mcp_ci LOGIN PASSWORD 'local_mcp_test_only' NOINHERIT NOBYPASSRLS")
            conn.execute("GRANT uc_auditor TO uc_mcp_ci")
            conn.execute("INSERT INTO uc.login_bindings VALUES (%s,%s,%s,%s)",("uc_mcp_ci",A,AUDITOR,"auditor"))
            env={**os.environ,"UC_MCP_TENANT_ID":str(A),"UC_MCP_ACTOR_ID":str(AUDITOR),
                 "UC_MCP_DSN":"host=localhost dbname=uc_test user=uc_mcp_ci password=local_mcp_test_only"}
            requests=[{"jsonrpc":"2.0","id":1,"method":"initialize","params":{"protocolVersion":"2025-06-18"}},
                      {"jsonrpc":"2.0","method":"notifications/initialized"},
                      {"jsonrpc":"2.0","id":2,"method":"tools/list"},
                      {"jsonrpc":"2.0","id":3,"method":"tools/call","params":{"name":"get_evaluation","arguments":{"evaluation_id":str(rows[0][0])}}},
                      {"jsonrpc":"2.0","id":4,"method":"tools/call","params":{"name":"get_run_trace","arguments":{"run_id":str(other_run)}}}]
            proc=subprocess.run([sys.executable,"-m","uc_christus.mcp_server"],env=env,
                input="".join(json.dumps(r)+"\n" for r in requests),capture_output=True,text=True,timeout=20)
            self.assertEqual(proc.returncode,0,proc.stderr)
            admin_env={**env,"UC_MCP_DSN":"host=localhost dbname=uc_test user=postgres password=local_test_only"}
            denied=subprocess.run([sys.executable,"-m","uc_christus.mcp_server"],env=admin_env,input="",capture_output=True,text=True,timeout=10)
            self.assertEqual(denied.returncode,1)
            self.assertEqual(denied.stdout,"")
            responses=[json.loads(x) for x in proc.stdout.splitlines()]
            self.assertEqual(len(responses),4)
            self.assertEqual(len(responses[1]["result"]["tools"]),4)
            self.assertFalse(responses[2]["result"]["isError"])
            self.assertTrue(responses[3]["result"]["isError"])
            self.assertEqual(json.loads(responses[2]["result"]["content"][0]["text"])["data"]["result"],rows[0][2])
            print("MCP: 60 evaluations, P1/P2 concordance, P3 reconstruction, access audit, tenant isolation and real stdio process passed")


if __name__=="__main__":
    unittest.main()
