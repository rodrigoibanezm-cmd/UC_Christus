"""P2 consumes committed P1 only; no RAW, selector or benchmark dependency."""
from dataclasses import dataclass
from time import monotonic
from uuid import UUID, uuid4

from psycopg.types.json import Jsonb

from .ingress import _context, _fallback, _lock_run
from .access import require_role
from .p2 import VERSION, CONSOLIDATED_VERSION, CertifiedFact, Criterion, Protocol, P2Error, evaluate, load_protocol, validate_protocol


@dataclass(frozen=True)
class P2Result:
    run_id: UUID
    evaluation_id: UUID
    result: str


def _protocol(conn, tenant, study_id):
    row = conn.execute("""SELECT study_code,version,reference_date FROM uc.studies
        WHERE tenant_id=%s AND study_version_id=%s AND status='published'""",(tenant,study_id)).fetchone()
    if row is None:
        raise P2Error("unpublished_study")
    criteria = conn.execute("""SELECT criterion_code,kind,rule_type,parameters,criterion_id
        FROM uc.study_criteria WHERE tenant_id=%s AND study_version_id=%s ORDER BY ordinal""",
        (tenant,study_id)).fetchall()
    return validate_protocol(Protocol(*row,tuple(Criterion(*c) for c in criteria)))


def publish_est01(conn, ctx):
    """Explicit provisioning of the versioned synthetic study; not automatic
    during evaluation. Trusted configuration context, no new DB permissions."""
    if conn.info.transaction_status.name != "IDLE":
        raise P2Error("connection_not_idle")
    protocol = load_protocol()
    with conn.transaction():
        require_role(conn,ctx,'scientific')
        # Serialize publication by tenant and protocol version.
        conn.execute("SELECT pg_advisory_xact_lock(hashtextextended(%s,1))",
                     (str(ctx.tenant_id)+protocol.code+str(protocol.version),))
        existing = conn.execute("""SELECT study_version_id FROM uc.studies
            WHERE tenant_id=%s AND study_code=%s AND version=%s""",
            (ctx.tenant_id,protocol.code,protocol.version)).fetchone()
        if existing:
            persisted = _protocol(conn,ctx.tenant_id,existing[0])
            if (persisted.reference != protocol.reference or
                [(c.code,c.kind,c.rule,c.parameters) for c in persisted.criteria] !=
                [(c.code,c.kind,c.rule,c.parameters) for c in protocol.criteria]):
                raise P2Error("published_protocol_conflict")
            return existing[0]
        sid = conn.execute("""INSERT INTO uc.studies(tenant_id,study_code,version,reference_date)
            VALUES (%s,%s,%s,%s) RETURNING study_version_id""",
            (ctx.tenant_id,protocol.code,protocol.version,protocol.reference)).fetchone()[0]
        for ordinal,c in enumerate(protocol.criteria,1):
            conn.execute("""INSERT INTO uc.study_criteria
                (tenant_id,study_version_id,criterion_code,kind,rule_type,parameters,ordinal)
                VALUES (%s,%s,%s,%s,%s,%s,%s)""",
                (ctx.tenant_id,sid,c.code,c.kind,c.rule,Jsonb(c.parameters),ordinal))
        conn.execute("""UPDATE uc.studies SET status='published',published_at=clock_timestamp()
            WHERE tenant_id=%s AND study_version_id=%s""",(ctx.tenant_id,sid))
        return sid


def _event(conn,ctx,rid,eid,kind,versions,reason=None,duration=None):
    conn.execute("""INSERT INTO uc.execution_journal
        (tenant_id,run_id,evaluation_id,idempotency_key,actor_id,stage,event_type,
         versions,reason_code,duration_ms,cost_usd)
        VALUES (%s,%s,%s,%s,%s,'p2',%s,%s,%s,%s,0)""",
        (ctx.tenant_id,rid,eid,uuid4(),ctx.actor_id,kind,Jsonb(versions),reason,duration))


def calculate(conn,ctx,run_id: UUID,fallback_path):
    """Idempotent calculation for the authenticated request of this run.
    P1 incomplete or still running: reject, do not modify its state.
    P2 technical failure: roll back results, mark technical error if possible."""
    started = monotonic()
    eid = None
    owned = False
    versions = {"p2":VERSION}
    try:
        if not isinstance(run_id,UUID) or conn.info.transaction_status.name != "IDLE":
            raise P2Error("invalid_p2_context")
        with conn.transaction():
            _context(conn,ctx)
            _lock_run(conn,ctx,run_id)
            row = conn.execute("""SELECT e.evaluation_id,e.study_version_id,e.pipeline_status,e.result,e.engine_versions
                FROM uc.evaluations e JOIN uc.execution_runs r USING(tenant_id,run_id)
                WHERE e.tenant_id=%s AND e.run_id=%s AND r.source_actor_id=%s
                  AND r.idempotency_key=%s AND r.source_role=%s FOR UPDATE OF e""",
                (ctx.tenant_id,run_id,ctx.actor_id,ctx.request_id,ctx.source_role)).fetchone()
            if row is None:
                raise P2Error("evaluation_not_authorized")
            eid,sid,status,result,engine_versions = row
            if status in ("p2_evaluado","aviso_generado"):
                return P2Result(run_id,eid,result)
            if status != "p1_validado":
                raise P2Error("p1_not_validated")
            owned = True
            if not conn.execute("SELECT uc.p1_complete(%s,%s)",(ctx.tenant_id,eid)).fetchone()[0]:
                raise P2Error("incomplete_p1")
            protocol = _protocol(conn,ctx.tenant_id,sid)
            versions.update(study=protocol.code,study_version=protocol.version,
                            reference_date=protocol.reference.isoformat())
            rows = conn.execute("""SELECT field_code,state,normalized_value,unit,fact_id
                FROM uc.clinical_facts WHERE tenant_id=%s AND evaluation_id=%s""",
                (ctx.tenant_id,eid)).fetchall()
            facts = tuple(CertifiedFact(*r) for r in rows)
            by = {f.field:f.fact_id for f in facts}
            criteria = {c.code:c.criterion_id for c in protocol.criteria}
            consolidated=engine_versions.get("prompt")=="gemini-consolidated-v3"
            if consolidated:versions["p2"]=CONSOLIDATED_VERSION
            outcome = evaluate(protocol,facts,consolidated=consolidated)
            for d in outcome.criteria:
                cid = criteria[d.code]
                conn.execute("""INSERT INTO uc.criterion_results
                    (tenant_id,evaluation_id,study_version_id,criterion_id,status,reason_code)
                    VALUES (%s,%s,%s,%s,%s,%s)""",(ctx.tenant_id,eid,sid,cid,d.status,d.reason))
                for field in d.fields:
                    conn.execute("""INSERT INTO uc.criterion_facts(tenant_id,evaluation_id,criterion_id,fact_id)
                        VALUES (%s,%s,%s,%s)""",(ctx.tenant_id,eid,cid,by[field]))
            conn.execute("""UPDATE uc.evaluations SET pipeline_status='p2_evaluado',
                result=%s,completed_at=clock_timestamp() WHERE tenant_id=%s AND evaluation_id=%s""",
                (outcome.result,ctx.tenant_id,eid))
            _event(conn,ctx,run_id,eid,"p2_completed",versions,duration=int((monotonic()-started)*1000))
        return P2Result(run_id,eid,outcome.result)
    except Exception:
        try:
            if conn.info.transaction_status.name == "IDLE" and isinstance(run_id,UUID):
                with conn.transaction():
                    _context(conn,ctx)
                    _lock_run(conn,ctx,run_id)
                    if owned:
                        changed = conn.execute("""UPDATE uc.evaluations SET pipeline_status='error_tecnico'
                            WHERE tenant_id=%s AND evaluation_id=%s AND pipeline_status='p1_validado'
                            RETURNING evaluation_id""",(ctx.tenant_id,eid)).fetchone()
                        if changed:
                            _event(conn,ctx,run_id,eid,"p2_failed",versions,"p2_execution_failed")
                    elif conn.execute("""SELECT 1 FROM uc.execution_runs WHERE tenant_id=%s AND run_id=%s
                        AND source_actor_id=%s AND idempotency_key=%s AND source_role=%s""",
                        (ctx.tenant_id,run_id,ctx.actor_id,ctx.request_id,ctx.source_role)).fetchone():
                        _event(conn,ctx,run_id,eid,"p2_rejected",versions,"p2_admission_failed")
        except Exception:
            pass
        try:
            _fallback(fallback_path,ctx,run_id if isinstance(run_id,UUID) else None,
                      event="p2_execution_failed",version=VERSION)
        except Exception:
            raise P2Error("p2_and_local_journal_failed") from None
        raise P2Error("p2_execution_failed") from None
