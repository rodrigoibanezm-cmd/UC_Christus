"""Deterministic communication from committed P2, no patient contact."""
from dataclasses import dataclass
import re
from uuid import UUID, uuid5

from .access import record_denial, require_role
from .ingress import _context, _fallback, _lock_run
from .fixture_privacy import verify_literal

VERSION = "alert-est01-1.0.0"


class CommunicationError(Exception):
    pass


@dataclass(frozen=True)
class Delivery:
    status: str
    alert_id: UUID | None = None


def _journal(conn,ctx,rid,eid,event,reason=None):
    conn.execute("""INSERT INTO uc.execution_journal
        (tenant_id,run_id,evaluation_id,idempotency_key,actor_id,stage,event_type,reason_code,versions)
        VALUES (%s,%s,%s,%s,%s,'communication',%s,%s,jsonb_build_object('template',%s::text))
        ON CONFLICT(tenant_id,run_id,idempotency_key) DO NOTHING""",
        (ctx.tenant_id,rid,eid,uuid5(ctx.request_id,event),ctx.actor_id,event,reason,VERSION))


def deliver(conn,ctx,run_id,fallback_path):
    """Original integration actor only; same tenant and assigned physician.
    Candidate: one alert per tenant/PAC/study version/assigned physician."""
    eid = None
    authorized = False
    try:
        if not isinstance(run_id,UUID) or conn.info.transaction_status.name != "IDLE":
            raise CommunicationError("invalid_delivery_context")
        with conn.transaction():
            require_role(conn,ctx,ctx.source_role)
            _lock_run(conn,ctx,run_id)
            row = conn.execute("""SELECT e.evaluation_id,e.pipeline_status,e.result,e.study_version_id,
                n.patient_code,n.physician_actor_id
                FROM uc.evaluations e JOIN uc.execution_runs r USING(tenant_id,run_id)
                JOIN uc.clinical_notes n USING(tenant_id,note_id)
                JOIN uc.studies s ON (s.tenant_id,s.study_version_id)=(e.tenant_id,e.study_version_id)
                WHERE e.tenant_id=%s AND e.run_id=%s AND r.source_actor_id=%s
                AND r.idempotency_key=%s AND r.source_role=%s AND s.study_code='EST-01'""",
                (ctx.tenant_id,run_id,ctx.actor_id,ctx.request_id,ctx.source_role)).fetchone()
            if row is None:
                raise CommunicationError("delivery_denied")
            eid,phase,result,sid,pac,physician = row
            authorized = True
            if phase not in ("p2_evaluado","aviso_generado"):
                raise CommunicationError("p2_not_completed")
            if result != "candidato":
                _journal(conn,ctx,run_id,eid,"sin_aviso",result)
                return Delivery("sin_aviso")
            if phase=="aviso_generado":
                existing = conn.execute("""SELECT alert_id FROM uc.medical_alerts
                    WHERE tenant_id=%s AND evaluation_id=%s""",(ctx.tenant_id,eid)).fetchone()
                if existing is None:
                    raise CommunicationError("alert_missing")
                return Delivery("aviso_generado",existing[0])
            # Serialize cross-run dedup before checking existing delivery.
            conn.execute("SELECT pg_advisory_xact_lock(hashtextextended(%s,2))",
                         (str(ctx.tenant_id)+pac+str(sid)+str(physician),))
            if conn.execute("""SELECT 1 FROM uc.medical_alerts WHERE tenant_id=%s
                AND patient_code=%s AND study_version_id=%s AND physician_actor_id=%s""",(ctx.tenant_id,pac,sid,physician)).fetchone():
                _journal(conn,ctx,run_id,eid,"aviso_duplicado_suprimido","patient_study_physician")
                return Delivery("duplicado_suprimido")
            # The database constructs and verifies the exact fixed template.
            alert = conn.execute("""INSERT INTO uc.medical_alerts
                (tenant_id,evaluation_id,source_tenant_id,destination_tenant_id,physician_actor_id,message,template_version)
                VALUES (%s,%s,%s,%s,%s,uc.alert_message(%s,%s),%s) RETURNING alert_id""",
                (ctx.tenant_id,eid,ctx.tenant_id,ctx.tenant_id,physician,ctx.tenant_id,eid,VERSION)).fetchone()[0]
            conn.execute("""UPDATE uc.evaluations SET pipeline_status='aviso_generado'
                WHERE tenant_id=%s AND evaluation_id=%s""",(ctx.tenant_id,eid))
            _journal(conn,ctx,run_id,eid,"communication_completed")
        return Delivery("aviso_generado",alert)
    except Exception:
        # Clinical result is immutable even if delivery fails.
        try:
            if authorized and conn.info.transaction_status.name=="IDLE":
                with conn.transaction():
                    require_role(conn,ctx,ctx.source_role)
                    _lock_run(conn,ctx,run_id)
                    _journal(conn,ctx,run_id,eid,"communication_failed","delivery_failed")
        except Exception:
            pass
        try:
            _fallback(fallback_path,ctx,run_id if isinstance(run_id,UUID) else None,
                      event="communication_failed",version=VERSION)
        except Exception:
            raise CommunicationError("communication_and_local_journal_failed") from None
        raise CommunicationError("communication_failed") from None


def _state(conn,tenant,alert):
    row = conn.execute("""SELECT event_type FROM uc.alert_events WHERE tenant_id=%s AND alert_id=%s
        ORDER BY CASE event_type WHEN 'visto' THEN 0 ELSE 1 END DESC LIMIT 1""",(tenant,alert)).fetchone()
    return row[0] if row else "pendiente"


def _owned(conn,ctx,alert_id):
    require_role(conn,ctx,"physician")
    row = conn.execute("""SELECT a.alert_id,a.message,a.patient_code,e.evaluation_id,e.run_id
        FROM uc.medical_alerts a JOIN uc.evaluations e USING(tenant_id,evaluation_id)
        JOIN uc.studies s ON (s.tenant_id,s.study_version_id)=(e.tenant_id,e.study_version_id)
        WHERE a.tenant_id=%s AND a.alert_id=%s AND a.physician_actor_id=%s
        AND e.pipeline_status='aviso_generado' AND s.study_code='EST-01'""",
        (ctx.tenant_id,alert_id,ctx.actor_id)).fetchone()
    if row is None:
        raise CommunicationError("alert_not_authorized")
    return row


def list_alerts(conn,ctx):
    """No RAW, names, directory, or other physician's alerts."""
    try:
        if conn.info.transaction_status.name!="IDLE":
            raise CommunicationError("connection_not_idle")
        with conn.transaction():
            require_role(conn,ctx,"physician")
            rows = conn.execute("""SELECT a.alert_id,a.message FROM uc.medical_alerts a
                JOIN uc.evaluations e USING(tenant_id,evaluation_id)
                JOIN uc.studies s ON (s.tenant_id,s.study_version_id)=(e.tenant_id,e.study_version_id)
                WHERE a.tenant_id=%s AND a.physician_actor_id=%s
                AND e.pipeline_status='aviso_generado' AND s.study_code='EST-01'
                ORDER BY a.created_at,a.alert_id""",(ctx.tenant_id,ctx.actor_id)).fetchall()
            conn.execute("SELECT uc.record_access('medical_list','physician')")
            return [{"alert_id":str(a),"message":m,"state":_state(conn,ctx.tenant_id,a)} for a,m in rows]
    except Exception:
        record_denial(conn,ctx,"medical_list","physician")
        raise CommunicationError("alert_read_denied") from None


def _criteria(conn,ctx,eid):
    privacy_version,clean=conn.execute("""SELECT n.privacy_version,n.redacted_text FROM uc.evaluations e
        JOIN uc.clinical_notes n USING(tenant_id,note_id) WHERE e.tenant_id=%s AND e.evaluation_id=%s""",
        (ctx.tenant_id,eid)).fetchone()
    rows = conn.execute("""SELECT c.criterion_code,c.kind,r.status,r.reason_code,v.literal_text,cf.source,cf.field_code,cf.normalized_value,v.start_offset,v.end_offset
        FROM uc.criterion_results r JOIN uc.study_criteria c USING(tenant_id,study_version_id,criterion_id)
        JOIN uc.criterion_facts x USING(tenant_id,evaluation_id,criterion_id)
        JOIN uc.clinical_facts cf USING(tenant_id,evaluation_id,fact_id)
        LEFT JOIN uc.fact_evidence f USING(tenant_id,evaluation_id,fact_id)
        LEFT JOIN uc.evidence_fragments v USING(tenant_id,evaluation_id,evidence_id)
        WHERE r.tenant_id=%s AND r.evaluation_id=%s ORDER BY c.ordinal,v.start_offset""",
        (ctx.tenant_id,eid)).fetchall()
    criteria = {}
    for code,kind,status,reason,literal,source,field,value,start,end in rows:
        d = criteria.setdefault(code,{"code":code,"kind":kind,"status":status,"reason":reason,"evidence":[]})
        if source == "metadata" and field == "sex" and value in ("1","2"):
            d["metadata_evidence"] = [{"field":"biological_sex_code","value":value,"source":"metadata"}]
        if literal is not None:
            verify_literal(privacy_version,clean,start,end,literal)
            if literal not in d["evidence"]:
                d["evidence"].append(literal)
    return criteria


def detail(conn,ctx,alert_id):
    """Per-criterion status, reason and literal evidence; recheck privacy."""
    try:
        if not isinstance(alert_id,UUID) or conn.info.transaction_status.name!="IDLE":
            raise CommunicationError("invalid_alert_request")
        with conn.transaction():
            a,message,pac,eid,rid = _owned(conn,ctx,alert_id)
            criteria = _criteria(conn,ctx,eid)
            if len(criteria)!=7 or not re.fullmatch(r"PAC-[0-9]{3}",pac):
                raise CommunicationError("invalid_alert_detail")
            conn.execute("SELECT uc.record_access('medical_detail','physician',%s,%s)",(rid,eid))
            return {"alert_id":str(a),"patient_code":pac,"message":message,
                    "state":_state(conn,ctx.tenant_id,a),"criteria":list(criteria.values())}
    except Exception:
        record_denial(conn,ctx,"medical_detail","physician")
        raise CommunicationError("alert_read_denied") from None


def act(conn,ctx,alert_id,event,fallback_path):
    """Explicit viewed then accept evaluation/discard. Same key is idempotent.
    Human action does not change the clinical evaluation."""
    rid = None
    try:
        if (not isinstance(alert_id,UUID) or event not in ("visto","acepto_evaluar","descartado")
                or conn.info.transaction_status.name!="IDLE"):
            raise CommunicationError("invalid_medical_action")
        with conn.transaction():
            a,_,_,eid,rid = _owned(conn,ctx,alert_id)
            _lock_run(conn,ctx,rid)
            prior = conn.execute("""SELECT event_type FROM uc.alert_events
                WHERE tenant_id=%s AND alert_id=%s AND idempotency_key=%s""",
                (ctx.tenant_id,a,ctx.request_id)).fetchone()
            if prior:
                if prior[0]!=event:
                    raise CommunicationError("action_key_conflict")
                return _state(conn,ctx.tenant_id,a)
            conn.execute("""INSERT INTO uc.alert_events(tenant_id,alert_id,actor_id,event_type,idempotency_key)
                VALUES (%s,%s,%s,%s,%s)""",(ctx.tenant_id,a,ctx.actor_id,event,ctx.request_id))
            return event
    except Exception:
        try:
            _fallback(fallback_path,ctx,rid,event="medical_action_failed",version=VERSION)
        except Exception:
            raise CommunicationError("medical_and_local_journal_failed") from None
        raise CommunicationError("medical_action_denied") from None


def review_evaluation(conn,ctx,evaluation_id):
    """Scientific review within tenant, or the assigned physician. Includes
    non-candidates and review cases; no raw note or personal identifiers."""
    try:
        if not isinstance(evaluation_id,UUID) or conn.info.transaction_status.name!="IDLE":
            raise CommunicationError("invalid_review_request")
        role=getattr(ctx,"role",None)
        if role not in ("physician","scientific"):
            raise CommunicationError("review_denied")
        with conn.transaction():
            require_role(conn,ctx,role)
            row=conn.execute("""SELECT e.result,n.patient_code,e.run_id FROM uc.evaluations e
                JOIN uc.clinical_notes n USING(tenant_id,note_id)
                JOIN uc.studies s USING(tenant_id,study_version_id)
                WHERE e.tenant_id=%s AND e.evaluation_id=%s AND s.study_code='EST-01'
                AND e.pipeline_status IN ('p2_evaluado','aviso_generado')
                AND (%s='scientific' OR n.physician_actor_id=%s)""",
                (ctx.tenant_id,evaluation_id,role,ctx.actor_id)).fetchone()
            if row is None:
                raise CommunicationError("review_denied")
            criteria=_criteria(conn,ctx,evaluation_id)
            if len(criteria)!=7 or not re.fullmatch(r"PAC-[0-9]{3}",row[1]):
                raise CommunicationError("invalid_review")
            conn.execute("SELECT uc.record_access('medical_review',%s,%s,%s)",(role,row[2],evaluation_id))
            return {"evaluation_id":str(evaluation_id),"result":row[0],"patient_code":row[1],
                    "criteria":list(criteria.values())}
    except Exception:
        record_denial(conn,ctx,"medical_review",getattr(ctx,"role",None))
        raise CommunicationError("review_denied") from None
