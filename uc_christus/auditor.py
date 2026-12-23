"""P4 read contracts over persisted P1/P2/P3; no RAW or clinical writes."""
from dataclasses import dataclass
from datetime import date
import re
from uuid import UUID

from psycopg.rows import dict_row

from .p2 import CertifiedFact, validate_facts, CATALOG
from .p2_service import _protocol
from .fixture_privacy import is_approved_fingerprint, VERSION as FIXTURE_VERSION
from .privacy import sanitize
from .access import record_denial

VERSION = "mcp-audit-1.0.0"
RESULTS = ("candidato","no_candidato","revisar")
OPERATIONS = ("get_evaluation","get_run_trace","list_evaluations","get_quality_summary")


class AuditError(Exception):
    pass


@dataclass(frozen=True)
class AuditContext:
    tenant_id: UUID
    actor_id: UUID

    def __post_init__(self):
        if not all(isinstance(x,UUID) for x in (self.tenant_id,self.actor_id)):
            raise AuditError("invalid_context")


def _uuid(v):
    if type(v) is not str:
        raise AuditError("invalid_uuid")
    return UUID(v)


def _integer(v,low,high):
    if type(v) is not int or not low<=v<=high:
        raise AuditError("invalid_integer")
    return v


def _date(v):
    if type(v) is not str or not re.fullmatch(r"\d{4}-\d{2}-\d{2}",v):
        raise AuditError("invalid_date")
    return date.fromisoformat(v)


def _rows(conn,sql,args=()):
    with conn.cursor(row_factory=dict_row) as cur:
        return cur.execute(sql,args).fetchall()


def _one(conn,sql,args=()):
    rows=_rows(conn,sql,args)
    if len(rows)!=1:
        raise AuditError("not_found_or_denied")
    return rows[0]


def _safe_versions(data):
    # Only documented scalar metadata, not arbitrary JSON or payloads.
    out={}
    for k in ("p1","p2","privacy","prompt","model","template","component_version","study","reference_date",
              "local_at","request_id","selected_option_id","study_version","model_calls","inference_mode","replayed_proposals","fallback_attempts"):
        v=data.get(k)
        if type(v) is int and k in ("study_version","model_calls","replayed_proposals","fallback_attempts") and 0<=v<=1000000:
            out[k]=v
        elif type(v) is str and k not in ("study_version","model_calls","replayed_proposals","fallback_attempts") and re.fullmatch(r"[A-Za-z0-9_.:/+-]{1,100}",v):
            out[k]=v
    return out


def _safe_refs(data):
    if data is None:
        return None
    out={}
    for k in ("note_id","evaluation_id","study_version_id","fact_id","evidence_id","criterion_id","alert_id","alert_event_id"):
        if k in data:
            out[k]=str(_uuid(data[k]))
    return out


def _safe_state(data):
    if data is None:
        return None
    allowed={"pipeline_status","result","previous_status","previous_result","state","status"}
    values={"p1_en_curso","p1_validado","p2_evaluado","aviso_generado","error_tecnico",
            *RESULTS,"accepted","missing","conflicting","cumple","no_cumple","sin_info","no_aplica",None}
    return {k:v for k,v in data.items() if k in allowed and (v is None or type(v) is str and v in values)}


def _safe_choice(data):
    out=_safe_versions(data)
    out={k:v for k,v in out.items() if k in ("request_id","selected_option_id")}
    if data.get("reason") in ("metadata_conflict","contradiction_or_uncertainty","not_established","model_abstention","semantic_mismatch",
                              "context_conflict_unprojectable","context_not_established","semantic_window_answer","semantic_fallback_unresolved","age_literal_not_certified"):
        out["reason"]=data["reason"]
    if data == {"reason":"structured_sex_code","field":"biological_sex_code"}:
        return dict(data)
    return out


def _bounded(rows,limit):
    if len(rows)>limit:
        raise AuditError("response_limit")
    return rows


def _evaluation(conn,t,eid):
    row=_one(conn,"""SELECT e.evaluation_id,e.run_id,e.note_id,e.study_version_id,e.pipeline_status,e.result,
        e.engine_versions,e.input_fingerprint,e.created_at,e.completed_at,s.study_code,s.version,s.reference_date
        FROM uc.evaluations e JOIN uc.studies s USING(tenant_id,study_version_id)
        WHERE e.tenant_id=%s AND e.evaluation_id=%s AND s.study_code='EST-01'""",(t,eid))
    fingerprint=row.pop("input_fingerprint")
    row["engine_versions"]=_safe_versions(row["engine_versions"])
    fixture_mode=row["engine_versions"].get("privacy")==FIXTURE_VERSION
    if fixture_mode and not is_approved_fingerprint(fingerprint):
        raise AuditError("unsafe_fixture_fingerprint")
    protocol=_protocol(conn,t,row["study_version_id"])
    row["protocol_rules"]=[{"criterion_id":c.criterion_id,"code":c.code,"kind":c.kind,
                            "rule":c.rule,"parameters":c.parameters} for c in protocol.criteria]
    facts=_bounded(_rows(conn,"""SELECT fact_id,field_code,state,normalized_value,unit,source,choice_audit
        FROM uc.clinical_facts WHERE tenant_id=%s AND evaluation_id=%s ORDER BY field_code LIMIT 10""",(t,eid)),9)
    if facts:
        validate_facts(tuple(CertifiedFact(f["field_code"],f["state"],f["normalized_value"],f["unit"],f["fact_id"]) for f in facts))
    for f in facts:
        f["choice_audit"]=_safe_choice(f["choice_audit"])
    evidence=_bounded(_rows(conn,"""SELECT evidence_id,start_offset,end_offset,literal_text,origin_verified
        FROM uc.evidence_fragments WHERE tenant_id=%s AND evaluation_id=%s ORDER BY start_offset,evidence_id LIMIT 257""",(t,eid)),256)
    for e in evidence:
        if len(e["literal_text"])>16000 or not e["origin_verified"]:
            raise AuditError("unsafe_evidence")
        # The DB checks literal offset and fixture hash at insertion; auditor
        # sees only committed evidence, never the full note.
        if not fixture_mode and sanitize(e["literal_text"]).text!=e["literal_text"]:
            raise AuditError("unsafe_evidence")
    links=_bounded(_rows(conn,"""SELECT fact_id,evidence_id FROM uc.fact_evidence
        WHERE tenant_id=%s AND evaluation_id=%s ORDER BY fact_id,evidence_id LIMIT 2305""",(t,eid)),2304)
    criteria=_bounded(_rows(conn,"""SELECT c.criterion_id,c.criterion_code,c.kind,r.status,r.reason_code
        FROM uc.criterion_results r JOIN uc.study_criteria c USING(tenant_id,study_version_id,criterion_id)
        WHERE r.tenant_id=%s AND r.evaluation_id=%s ORDER BY c.ordinal LIMIT 8""",(t,eid)),7)
    if any(c["criterion_code"] not in CATALOG for c in criteria):
        raise AuditError("unsupported_criterion")
    criterion_links=_bounded(_rows(conn,"""SELECT criterion_id,fact_id FROM uc.criterion_facts
        WHERE tenant_id=%s AND evaluation_id=%s ORDER BY criterion_id,fact_id LIMIT 64""",(t,eid)),63)
    alerts=_rows(conn,"""SELECT alert_id,physician_actor_id,template_version,created_at FROM uc.medical_alerts
        WHERE tenant_id=%s AND evaluation_id=%s""",(t,eid))
    actions=_rows(conn,"""SELECT v.alert_id,v.event_type,v.actor_id,v.occurred_at
        FROM uc.alert_events v JOIN uc.medical_alerts a USING(tenant_id,alert_id)
        WHERE a.tenant_id=%s AND a.evaluation_id=%s ORDER BY v.occurred_at,v.event_id""",(t,eid))
    return {**row,"facts":facts,"evidence":evidence,"fact_evidence":links,
            "criteria":criteria,"criterion_facts":criterion_links,"alerts":alerts,"medical_actions":actions}


def _trace(conn,t,rid,after,access_after,access_through,limit):
    run=_one(conn,"""SELECT run_id,previous_run_id,source_actor_id,source_role,created_at
        FROM uc.execution_runs WHERE tenant_id=%s AND run_id=%s""",(t,rid))
    events=_rows(conn,"""SELECT event_id,sequence,evaluation_id,actor_id,stage,event_type,reason_code,
        versions,duration_ms,cost_usd,occurred_at,entity_type,entity_key,operation,entity_state
        FROM uc.execution_journal WHERE tenant_id=%s AND run_id=%s AND sequence>%s
        ORDER BY sequence LIMIT %s""",(t,rid,after,limit+1))
    for e in events:
        e["versions"]=_safe_versions(e["versions"])
        e["entity_key"]=_safe_refs(e["entity_key"])
        e["entity_state"]=_safe_state(e["entity_state"])
    if access_through is None:
        access_through=_one(conn,"SELECT coalesce(max(access_id),0) AS last FROM uc.access_journal WHERE tenant_id=%s AND run_id=%s",(t,rid))["last"]
    accesses=_rows(conn,"""SELECT access_id,actor_id,role_code,operation,evaluation_id,occurred_at,outcome
        FROM uc.access_journal WHERE tenant_id=%s AND run_id=%s AND access_id>%s AND access_id<=%s
        ORDER BY access_id LIMIT %s""",(t,rid,access_after,access_through,limit+1))
    return {"run":run,"events":events[:limit],"next_sequence":events[limit-1]["sequence"] if len(events)>limit else None,
            "accesses":accesses[:limit],"next_access_id":accesses[limit-1]["access_id"] if len(accesses)>limit else None,
            "access_through_id":access_through,"access_snapshot":"before_current_query"}


def _list(conn,t,sid,result,after,limit):
    rows=_rows(conn,"""SELECT e.evaluation_id,e.run_id,e.study_version_id,s.version,e.pipeline_status,e.result,e.created_at
        FROM uc.evaluations e JOIN uc.studies s USING(tenant_id,study_version_id)
        WHERE e.tenant_id=%s AND s.study_code='EST-01'
        AND (%s::uuid IS NULL OR e.study_version_id=%s)
        AND (%s::text IS NULL OR e.result=%s)
        AND (%s::uuid IS NULL OR e.evaluation_id>%s)
        ORDER BY e.evaluation_id LIMIT %s""",(t,sid,sid,result,result,after,after,limit+1))
    return {"evaluations":rows[:limit],"next_cursor":rows[limit-1]["evaluation_id"] if len(rows)>limit else None}


def _summary(conn,t,sid,start,end):
    # Cohort = evaluation creation time UTC; counts are SQL aggregates, not
    # inferred accuracy. Run-level privacy counts are separately scoped.
    cohort="""FROM uc.evaluations e JOIN uc.studies s USING(tenant_id,study_version_id)
        WHERE e.tenant_id=%s AND s.study_code='EST-01'
        AND (%s::uuid IS NULL OR e.study_version_id=%s)
        AND (%s::date IS NULL OR e.created_at >= (%s::date::timestamp AT TIME ZONE 'UTC'))
        AND (%s::date IS NULL OR e.created_at < (%s::date::timestamp AT TIME ZONE 'UTC'))"""
    args=(t,sid,sid,start,start,end,end)
    counts=_one(conn,"""SELECT count(*) AS evaluations,count(result) AS classified,
        count(*) FILTER(WHERE result='candidato') AS candidato,
        count(*) FILTER(WHERE result='no_candidato') AS no_candidato,
        count(*) FILTER(WHERE result='revisar') AS revisar,
        count(*) FILTER(WHERE pipeline_status='error_tecnico') AS technical_errors,
        count(*) FILTER(WHERE pipeline_status='aviso_generado') AS alerts """+cohort,args)
    missing=_rows(conn,"""SELECT f.field_code,count(*) AS facts,
        count(*) FILTER(WHERE f.state='missing') AS missing,
        count(*) FILTER(WHERE f.state='conflicting') AS conflicting
        FROM uc.clinical_facts f JOIN (SELECT e.tenant_id,e.evaluation_id """+cohort+
        """) q USING(tenant_id,evaluation_id) GROUP BY f.field_code ORDER BY f.field_code""",args)
    costs=_one(conn,"""SELECT count(*) AS p1_completed_events,count(j.cost_usd) AS known_cost_events,
        count(*) FILTER(WHERE j.cost_usd IS NULL) AS unknown_cost_events,sum(j.cost_usd) AS known_cost_usd
        FROM uc.execution_journal j JOIN (SELECT e.tenant_id,e.evaluation_id """+cohort+
        """) q USING(tenant_id,evaluation_id) WHERE j.event_type='p1_completed'""",args)
    runs=_one(conn,"""SELECT count(*) AS admitted_runs,
        count(*) FILTER(WHERE EXISTS(SELECT 1 FROM uc.execution_journal j WHERE j.tenant_id=r.tenant_id
            AND j.run_id=r.run_id AND j.event_type='bloqueado_privacidad')) AS privacy_blocked,
        count(*) FILTER(WHERE NOT EXISTS(SELECT 1 FROM uc.evaluations e WHERE e.tenant_id=r.tenant_id
            AND e.run_id=r.run_id)) AS without_evaluation
        FROM uc.execution_runs r WHERE r.tenant_id=%s
        AND (%s::date IS NULL OR r.created_at >= (%s::date::timestamp AT TIME ZONE 'UTC'))
        AND (%s::date IS NULL OR r.created_at < (%s::date::timestamp AT TIME ZONE 'UTC'))""",(t,start,start,end,end))
    return {"study_version_id":sid,"from_date":start,"to_date_exclusive":end,"counts":counts,
            "facts_by_field":missing,"inference_cost":costs,"all_tenant_runs_in_period":runs,
            "accuracy":None,"benchmark":"offline_not_in_runtime"}


def query(conn,ctx,operation,args):
    """Commit the access record before returning any data. Failed audit
    persistence fails closed. Context comes from the trusted local launcher."""
    try:
        if not isinstance(ctx,AuditContext) or operation not in OPERATIONS or type(args) is not dict:
            raise AuditError("invalid_request")
        if conn.info.transaction_status.name!="IDLE":
            raise AuditError("connection_not_idle")
        allowed={
            "get_evaluation":{"evaluation_id"},
            "get_run_trace":{"run_id","after_sequence","after_access_id","access_through_id","limit"},
            "list_evaluations":{"study_version_id","result","cursor","limit"},
            "get_quality_summary":{"study_version_id","from_date","to_date"},
        }[operation]
        if set(args)-allowed:
            raise AuditError("unknown_argument")
        rid=eid=None
        with conn.transaction():
            conn.execute("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ")
            conn.execute("SET LOCAL statement_timeout='5s'")
            conn.execute("SET LOCAL lock_timeout='2s'")
            conn.execute("SELECT set_config('uc.tenant_id',%s,true),set_config('uc.actor_id',%s,true)",
                         (str(ctx.tenant_id),str(ctx.actor_id)))
            if not conn.execute("SELECT current_user='uc_auditor' AND uc.allowed_tenant(%s,true)",(ctx.tenant_id,)).fetchone()[0]:
                raise AuditError("auditor_denied")
            t=ctx.tenant_id
            if operation=="get_evaluation":
                eid=_uuid(args["evaluation_id"])
                data=_evaluation(conn,t,eid)
                rid=data["run_id"]
            elif operation=="get_run_trace":
                rid=_uuid(args["run_id"])
                data=_trace(conn,t,rid,_integer(args.get("after_sequence",0),0,2**63-1),
                    _integer(args.get("after_access_id",0),0,2**63-1),
                    _integer(args["access_through_id"],0,2**63-1) if "access_through_id" in args else None,
                    _integer(args.get("limit",50),1,100))
            else:
                sid=_uuid(args["study_version_id"]) if "study_version_id" in args else None
                if sid is not None:
                    _one(conn,"SELECT study_version_id FROM uc.studies WHERE tenant_id=%s AND study_version_id=%s AND study_code='EST-01'",(t,sid))
                if operation=="list_evaluations":
                    result=args.get("result")
                    if "result" in args and result not in RESULTS:
                        raise AuditError("invalid_result")
                    data=_list(conn,t,sid,result,_uuid(args["cursor"]) if "cursor" in args else None,
                               _integer(args.get("limit",50),1,100))
                else:
                    start=_date(args["from_date"]) if "from_date" in args else None
                    end=_date(args["to_date"]) if "to_date" in args else None
                    if start and end and start>=end:
                        raise AuditError("invalid_period")
                    data=_summary(conn,t,sid,start,end)
            conn.execute("SELECT uc.record_access(%s,'auditor',%s,%s)",(operation,rid,eid))
        return {"tenant_id":t,"contract_version":VERSION,"data":data}
    except Exception:
        if isinstance(ctx,AuditContext) and operation in OPERATIONS:
            record_denial(conn,ctx,operation,"auditor")
        raise AuditError("query_denied_or_failed") from None
