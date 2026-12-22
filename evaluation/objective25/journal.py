"""Synthetic P3 events in the existing append-only journal; no clinical writes."""
import json
from uuid import UUID, uuid4, uuid5
from uc_christus.ingress import Context, _context
from evaluation.objective14.semantic import ControlledFailure
from .run import MODEL, VERSION

TENANT = UUID("10000000-0000-0000-0000-000000000001")
ACTOR = UUID("20000000-0000-0000-0000-000000000001")


class Journal:
    experiment = VERSION

    def __init__(self, conn, *, simulated=False):
        if conn.info.dbname != "uc_test" or conn.info.host not in (
                "localhost","127.0.0.1","::1","/var/run/postgresql","/tmp/uc-est01-pg",""):
            raise ControlledFailure("synthetic_local_database_only")
        self.conn, self.ctx = conn, Context(TENANT,ACTOR,uuid4())
        self.run_id = None
        self.model = "simulated" if simulated else MODEL
        self.simulated = simulated

    def append(self, stage, event, reason, duration=None, cost=None):
        self.conn.execute("""INSERT INTO uc.execution_journal
            (tenant_id,run_id,idempotency_key,actor_id,stage,event_type,reason_code,
             versions,duration_ms,cost_usd)
            VALUES (%s,%s,%s,%s,%s,%s,%s,%s::jsonb,%s,%s)""",
            (self.ctx.tenant_id,self.run_id,uuid5(self.ctx.request_id,event),
             self.ctx.actor_id,stage,event,reason,json.dumps({"model":self.model,"experiment":self.experiment}),duration,cost))

    def begin(self):
        with self.conn.transaction():
            _context(self.conn,self.ctx)
            self.run_id = self.conn.execute("SELECT uc.start_run(%s,%s,%s)",
                (self.ctx.tenant_id,self.ctx.request_id,self.ctx.source_role)).fetchone()[0]
            self.append("privacy","gemini_fixture_authorized","synthetic_clean_fixture")
            self.append("p1","gemini_diagnostic_started","preflight_simulation" if self.simulated else "paid_api_attempt")

    def finish(self, row):
        with self.conn.transaction():
            _context(self.conn,self.ctx)
            cost = row["usage"]["estimated_usd"] if row.get("usage") else None
            self.append("p1","gemini_diagnostic_completed",row["status"],round(row["seconds"]*1000),cost)
            if row["status"]=="evaluated":
                self.append("p2","gemini_p2_diagnostic",row["actual"])
            events = self.conn.execute("""SELECT event_type FROM uc.execution_journal
                WHERE tenant_id=%s AND run_id=%s ORDER BY sequence""",
                (self.ctx.tenant_id,self.run_id)).fetchall()
            required = ["recibido","gemini_fixture_authorized","gemini_diagnostic_started",
                        "gemini_diagnostic_completed"]
            if row["status"]=="evaluated":
                required.append("gemini_p2_diagnostic")
            if [e[0] for e in events] != required:
                raise ControlledFailure("incomplete_p3")
            row["journal_events"] = len(events)
