"""Real disposable PostgreSQL journal, simulated inference only."""
import json
import unittest
from uuid import UUID, uuid4

import psycopg

from evaluation.objective17.trace import Journal, trace_other_study, TraceError
from uc_christus.ingress import Context, _context

A=UUID("10000000-0000-0000-0000-000000000001")
B=UUID("10000000-0000-0000-0000-000000000002")
ACTOR=UUID("20000000-0000-0000-0000-000000000001")
OTHER_ACTOR=UUID("20000000-0000-0000-0000-000000000002")

class P3TraceIntegration(unittest.TestCase):
    def test_append_order_bounds_and_isolation(self):
        with psycopg.connect(autocommit=True) as conn:
            conn.execute("SET ROLE uc_runtime")
            ctx=Context(A,ACTOR,uuid4())
            journal=Journal(conn,ctx,simulated=True)
            def infer(*args):
                with conn.transaction():
                    _context(conn,ctx)
                    events=conn.execute("""SELECT event_type FROM uc.execution_journal
                        WHERE tenant_id=%s AND run_id=%s ORDER BY sequence""",
                        (A,journal.run_id)).fetchall()
                    self.assertEqual(events,[("recibido",),("p1_trace_started",)])
                return {"value":{"status":"none_reported"},"evidence":["Nunca participó"]}
            r=trace_other_study("Nunca participó",journal,infer=infer)
            self.assertEqual(r.reason,"proposed")
            with conn.transaction():
                _context(conn,ctx)
                rows=conn.execute("""SELECT sequence,event_type,reason_code,decision_trace
                    FROM uc.execution_journal WHERE tenant_id=%s AND run_id=%s ORDER BY sequence""",
                    (A,journal.run_id)).fetchall()
                self.assertEqual([r[0] for r in rows],[1,2,3])
                decision=rows[2][3]
                self.assertEqual(decision["value"],{"status":"none_reported"})
                self.assertEqual(decision["evidence_refs"],[[0,15]])
                self.assertNotIn("Nunca participó",json.dumps(decision))
            # Duplicate request cannot trigger another model call.
            with self.assertRaises(TraceError):
                trace_other_study("Nunca participó",Journal(conn,ctx,simulated=True),
                    infer=lambda *a:self.fail("duplicate inference"))
            with conn.transaction():
                _context(conn,Context(B,OTHER_ACTOR,uuid4()))
                self.assertEqual(conn.execute("""SELECT count(*) FROM uc.execution_journal
                    WHERE run_id=%s""",(journal.run_id,)).fetchone()[0],0)
            with self.assertRaises(psycopg.Error):
                with conn.transaction():
                    _context(conn,ctx)
                    conn.execute("""INSERT INTO uc.execution_journal
                       (tenant_id,run_id,idempotency_key,actor_id,stage,event_type,reason_code,decision_trace)
                       VALUES (%s,%s,%s,%s,'p1','p1_trace_result','proposed',%s::jsonb)""",
                       (A,journal.run_id,uuid4(),ACTOR,json.dumps(dict(decision,raw="forbidden"))))
            with self.assertRaises(psycopg.Error):
                with conn.transaction():
                    _context(conn,ctx)
                    conn.execute("UPDATE uc.execution_journal SET reason_code='tamper' WHERE run_id=%s",
                                 (journal.run_id,))

    def test_ended_and_rejected(self):
        with psycopg.connect(autocommit=True) as conn:
            conn.execute("SET ROLE uc_runtime")
            for val,note,secret,expected in (
                ({"status":"ended","end":{"year":2025,"month":2,"precision":"month"}},
                 "Terminó en febrero de 2025",(),"proposed"),
                ({"status":"ended","end":{"year":2025,"precision":"year"}},
                 "Terminó en 2025",(),"proposed"),
                ({"status":"current"},"Nombre Ficticio participa",("Nombre Ficticio",),"privacy_withheld"),
            ):
                ctx=Context(A,ACTOR,uuid4())
                j=Journal(conn,ctx,simulated=True)
                trace_other_study(note,j,annotated_secrets=secret,
                    infer=lambda *a:{"value":val,"evidence":[note]})
                with conn.transaction():
                    _context(conn,ctx)
                    code,payload=conn.execute("""SELECT reason_code,decision_trace
                       FROM uc.execution_journal WHERE run_id=%s AND event_type='p1_trace_result'""",
                       (j.run_id,)).fetchone()
                    self.assertEqual(code,expected)
                    if secret:
                        self.assertIsNone(payload["value"])
                        self.assertEqual(payload["evidence_refs"],[])

    def test_evidence_only_persists_without_classification(self):
        from evaluation.objective18.evidence_only import trace_evidence
        with psycopg.connect(autocommit=True) as conn:
            conn.execute("SET ROLE uc_runtime")
            ctx=Context(A,ACTOR,uuid4())
            journal=Journal(conn,ctx,simulated=True)
            note = "Nunca estuvo en ensayos"
            trace_evidence(note,journal,
                infer=lambda *args:{"evidence":[note]})
            with conn.transaction():
                _context(conn,ctx)
                events=conn.execute("""SELECT event_type,reason_code,decision_trace
                    FROM uc.execution_journal WHERE tenant_id=%s AND run_id=%s
                    ORDER BY sequence""",(A,journal.run_id)).fetchall()
            self.assertEqual([e[0] for e in events],["recibido","p1_trace_started","p1_trace_result"])
            self.assertEqual(events[-1][1],"evidence_only")
            self.assertEqual(events[-1][2]["validation"],"evidence_only")
            self.assertIsNone(events[-1][2]["value"])
            self.assertEqual(events[-1][2]["foundation"],"not_requested")
            self.assertEqual(events[-1][2]["evidence_refs"],[[0,len(note)]])
            self.assertNotIn(note,json.dumps(events[-1][2]))

    def test_foundation_persisted(self):
        with psycopg.connect(autocommit=True) as conn:
            conn.execute("SET ROLE uc_runtime")
            ctx=Context(A,ACTOR,uuid4())
            journal=Journal(conn,ctx,simulated=True,with_foundation=True)
            trace_other_study("No participó",journal,with_foundation=True,
                infer=lambda *a:{"value":{"status":"none_reported"},"evidence":["No participó"],
                                 "foundation":"explicit_negation"})
            with conn.transaction():
                _context(conn,ctx)
                foundation,prompt=conn.execute("""SELECT decision_trace->>'foundation',versions->>'prompt'
                  FROM uc.execution_journal WHERE run_id=%s AND event_type='p1_trace_result'""",
                  (journal.run_id,)).fetchone()
                self.assertEqual(foundation,"explicit_negation")
                self.assertEqual(prompt,"objective18-study-foundation-v1")

if __name__=="__main__":
    unittest.main()
