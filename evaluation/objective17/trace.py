"""Use the existing P3 journal. No clinical facts or P2 outcomes are written."""
import json
from uuid import uuid5

from evaluation.objective14.semantic import missing
from evaluation.objective15.checklist import propose_field, call_local, Reading
from uc_christus.ingress import Context, _context

FIELD = "other_study"
VERSIONS = {"p1":"semantic-local-checklist-2","prompt":"objective15-checklist-v1",
            "model":"Qwen3-4B-Q4_K_M-7485fe6f","component_version":"p3-trace-1"}
REASONS = {"proposed","missing","invalid_schema","invalid_literal","invalid_typed_fact",
           "technical_failure","new_evidence_needs_review","guard_rejected","privacy_withheld"}

class TraceError(Exception):
    """Controlled failure; never include SQL values or note text."""

def payload(validation, value=None, refs=(), foundation="not_requested"):
    return {"field":FIELD,"value":value,"validation":validation,
            "foundation":foundation,"evidence_refs":[list(r) for r in refs]}

class Journal:
    def __init__(self, conn, ctx: Context, *, simulated=False):
        if conn.info.dbname != "uc_test" or conn.info.host not in (
                "localhost","127.0.0.1","::1","/var/run/postgresql",""):
            raise TraceError("synthetic_local_database_only")
        self.conn, self.ctx = conn, ctx
        self.versions = dict(VERSIONS, model="simulated" if simulated else VERSIONS["model"])
        self.run_id = None

    def _append(self, event, reason, data, duration=None):
        self.conn.execute("""INSERT INTO uc.execution_journal
            (tenant_id,run_id,idempotency_key,actor_id,stage,event_type,reason_code,
             versions,duration_ms,cost_usd,decision_trace)
            VALUES (%s,%s,%s,%s,'p1',%s,%s,%s::jsonb,%s,0,%s::jsonb)""",
            (self.ctx.tenant_id,self.run_id,uuid5(self.ctx.request_id,event),
             self.ctx.actor_id,event,reason,json.dumps(self.versions),duration,json.dumps(data)))

    def begin(self):
        try:
            if self.conn.info.transaction_status.name != "IDLE" or self.run_id is not None:
                raise TraceError("invalid_trace_context")
            with self.conn.transaction():
                _context(self.conn,self.ctx)
                rid = self.conn.execute("SELECT uc.start_run(%s,%s,%s)",
                    (self.ctx.tenant_id,self.ctx.request_id,self.ctx.source_role)).fetchone()[0]
                self.run_id = rid
                self._append("p1_trace_started","question_started",payload("pending"))
            return rid
        except Exception:
            self.run_id = None
            raise TraceError("p3_start_failed") from None

    def result(self, data, reason, seconds):
        try:
            if self.run_id is None or reason not in REASONS:
                raise TraceError("invalid_trace_context")
            with self.conn.transaction():
                _context(self.conn,self.ctx)
                self._append("p1_trace_result",reason,data,round(seconds*1000))
        except Exception:
            raise TraceError("p3_result_failed") from None

def safe_decision(note, reading, annotated_secrets):
    # Annotation checks are only a containment control for the synthetic evaluator,
    # never a source of model answers nor a universal privacy guarantee.
    if reading.reason != "proposed":
        why = reading.reason if reading.reason in REASONS else "technical_failure"
        return payload("missing" if why=="missing" else "rejected"),why
    refs = reading.candidate.ranges
    value = reading.candidate.fact.value
    materialized = json.dumps({"value":value,"evidence":[note[a:b] for a,b in refs]},ensure_ascii=False)
    for secret in annotated_secrets:
        if not secret or secret not in note:
            return payload("rejected"),"privacy_withheld"
        start = 0
        while (i:=note.find(secret,start)) != -1:
            if any(a<i+len(secret) and b>i for a,b in refs) or secret in materialized:
                return payload("rejected"),"privacy_withheld"
            start = i+1
    return payload("proposed",value,refs),"proposed"

def trace_other_study(note, journal, *, annotated_secrets=(), infer=call_local):
    if type(note) is not str or not 1<=len(note)<=16000:
        raise TraceError("invalid_note")
    journal.begin()  # committed before inference; no result if this fails
    try:
        reading = propose_field(note,FIELD,infer,shared_prefix=True)
        data,reason = safe_decision(note,reading,annotated_secrets)
    except Exception:
        journal.result(payload("rejected"),"technical_failure",0)
        raise TraceError("local_trace_failed") from None
    journal.result(data,reason,reading.seconds)
    if reason == "privacy_withheld":
        return Reading(missing(FIELD),reason,(),reading.calls,reading.seconds)
    return reading
