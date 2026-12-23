"""Real service path over fixed approved synthetic corpus, with local medical alerts."""
import argparse
import json
import os
import tempfile
from pathlib import Path
from time import monotonic
from uuid import UUID, uuid4
from decimal import Decimal

from evaluation.objective27.run import cohort, raw_rows, DATA, NOTES_SHA, OfficialGemini
from evaluation.objective25.run import save
from evaluation.objective28.interpreter import FixtureInterpreter
from uc_christus.fixture_privacy import VERSION as PRIVACY_VERSION

TENANT=UUID("10000000-0000-0000-0000-000000000001")
ACTOR=UUID("20000000-0000-0000-0000-000000000001")
PHYSICIAN=UUID("20000000-0000-0000-0000-000000000003")
SCIENTIST=UUID("20000000-0000-0000-0000-000000000006")
AUDITOR=UUID("20000000-0000-0000-0000-000000000005")


def pipeline(conn,case,raw,source,study,store,fallback,provider,*,code=None,patient=None):
    from uc_christus.ingress import Context, NoteInput, admit
    from uc_christus.p1_service import certify
    from uc_christus.p2_service import calculate
    from uc_christus.communication import deliver, review_evaluation, detail
    from uc_christus.access import ActorContext
    from uc_christus.auditor import AuditContext, query
    ctx=Context(TENANT,ACTOR,uuid4())
    note=NoteInput(code or source["nota_id"],patient or source["paciente_id"],PHYSICIAN,
                  source["tipo_identificador"],source["sexo_biologico_codigo"],raw)
    admission=admit(conn,ctx,note,fallback,evidence_store=store,privacy_version=PRIVACY_VERSION)
    if admission.status!="privacidad_validada":
        return dict(status=admission.status,id=case["id"],run_id=str(admission.run_id))
    if admission.safe.text!=case["raw"]:
        raise RuntimeError("authorized_payload_mismatch")
    adapter=FixtureInterpreter(provider)
    p1=certify(conn,ctx,admission.run_id,raw,study,store,fallback,fixture_interpreter=adapter)
    if p1.status!="p1_validado":
        raise RuntimeError("p1_not_validated")
    p2=calculate(conn,ctx,admission.run_id,fallback)
    delivery=deliver(conn,ctx,admission.run_id,fallback)
    review=review_evaluation(conn,ActorContext(TENANT,SCIENTIST,uuid4(),"scientific"),p2.evaluation_id)
    criteria={d["code"]:d["status"] for d in review["criteria"]}
    expected={k:v["status"] for k,v in case["criteria"].items()}
    if delivery.alert_id:
        medical=detail(conn,ActorContext(TENANT,PHYSICIAN,uuid4(),"physician"),delivery.alert_id)
        alert_valid=(len(medical["criteria"])==7 and len(medical["message"].split())<=60)
    else:
        alert_valid=p2.result!="candidato"
    # Existing auditor service, as non-owner reader. No full note access.
    conn.execute("RESET ROLE")
    conn.execute("SET ROLE uc_auditor")
    try:
        audit=query(conn,AuditContext(TENANT,AUDITOR),"get_evaluation",{"evaluation_id":str(p2.evaluation_id)})["data"]
        trace=query(conn,AuditContext(TENANT,AUDITOR),"get_run_trace",{"run_id":str(admission.run_id),"limit":100})["data"]
    finally:
        conn.execute("RESET ROLE");conn.execute("SET ROLE uc_runtime")
    events=[e["event_type"] for e in trace["events"]]
    required=["recibido","privacidad_validada","p1_model_started","p1_completed","p2_completed",
              "communication_completed" if p2.result=="candidato" else "sin_aviso"]
    ordered=all(e in events for e in required) and [events.index(e) for e in required]==sorted(events.index(e) for e in required)
    completed=[e for e in trace["events"] if e["event_type"]=="p1_completed"]
    usage=adapter.last_usage
    expected_calls=getattr(adapter,"model_calls",1)
    cost_valid=(len(completed)==1 and usage is not None and completed[0]["cost_usd"] is not None
                and Decimal(str(completed[0]["cost_usd"]))==Decimal(usage["estimated_usd"])
                and completed[0]["versions"].get("model_calls")==expected_calls)
    if getattr(adapter,"prompt_version",None)=="gemini-consolidated-v3":
        expected_versions=dict(inference_mode=adapter.inference_mode,replayed_proposals=adapter.replayed_proposals,fallback_attempts=adapter.fallback_attempts)
        cost_valid=cost_valid and all(completed[0]["versions"].get(k)==v for k,v in expected_versions.items()) if completed else False
    p3_valid=ordered and cost_valid and events.count("p1_model_started")==events.count("p1_completed")==1
    persisted_valid=len(audit["facts"])==9 and len(audit["criteria"])==7 and all(f["source"]=="llm_extraction" for f in audit["facts"])
    # Check literal evidence against exact original without exporting it.
    literal_valid=all(raw[e["start_offset"]:e["end_offset"]]==e["literal_text"] for e in audit["evidence"])
    extra={}
    if getattr(adapter,"prompt_version",None)=="gemini-consolidated-v3":
        study_fact=next(f for f in audit["facts"] if f["field_code"]=="other_study")
        extra=dict(model_calls=expected_calls,replayed_proposals=adapter.replayed_proposals,
                   fallback_attempts=adapter.fallback_attempts,inference_mode=adapter.inference_mode,
                   study_mechanism=study_fact["choice_audit"].get("reason","primary"),
                   persisted_window=study_fact["normalized_value"] if study_fact["choice_audit"].get("reason")=="semantic_window_answer" else None)
    return dict(**extra,status="evaluated",id=case["id"],run_id=str(admission.run_id),evaluation_id=str(p2.evaluation_id),
        expected=case["expected_result"],actual=p2.result,criteria_correct=sum(criteria[k]==v for k,v in expected.items()),
        criteria=criteria,p3_valid=p3_valid,journal_events=len(events),persisted_valid=persisted_valid,
        literal_valid=literal_valid,alert_valid=alert_valid,alert_created=bool(delivery.alert_id),
        usage=adapter.last_usage,contact_removed=case["contact_removed"])


def summarize(rows,expected,seconds):
    good=[r for r in rows if r["status"]=="evaluated"]
    out=dict(expected=expected,completed=len(rows),evaluated=len(good),
        correct=sum(r["actual"]==r["expected"] for r in good),
        criteria_correct=sum(r["criteria_correct"] for r in good),criteria_total=7*expected,
        alerts=sum(r["alert_created"] for r in good),
        p3_valid=sum(r["p3_valid"] for r in good),persisted_valid=sum(r["persisted_valid"] for r in good),
        literal_valid=sum(r["literal_valid"] for r in good),alert_valid=sum(r["alert_valid"] for r in good),
        false_discards=sum(r["expected"]=="candidato" and r["actual"]=="no_candidato" for r in good),
        false_candidates=sum(r["expected"]!="candidato" and r["actual"]=="candidato" for r in good),
        measured_usage=sum(r.get("usage") is not None for r in good),
        estimated_total_usd=str(sum((Decimal(r["usage"]["estimated_usd"]) for r in rows if r.get("usage")),Decimal(0))),
        journal_events=sum(r["journal_events"] for r in good),seconds=round(seconds,3))
    out["gate_pass"]=(out["completed"]==expected==out["evaluated"]==out["correct"]==out["p3_valid"]
        ==out["persisted_valid"]==out["literal_valid"]==out["alert_valid"]==out["measured_usage"]
        and out["criteria_correct"]==7*expected and not out["false_discards"] and not out["false_candidates"]
        and all(r.get("api_attempts")==1 for r in good))
    return out


def main():
    from psycopg import connect
    from uc_christus.local_evidence import LocalEvidenceStore
    from uc_christus.p2_service import publish_est01
    from uc_christus.access import ActorContext
    p=argparse.ArgumentParser()
    p.add_argument("--scope",choices=("one","full"),default="one")
    p.add_argument("--output",type=Path,required=True)
    a=p.parse_args()
    cases=cohort()
    selected=[next(c for c in cases if c["contact_removed"] and c["expected_result"]=="candidato")] if a.scope=="one" else cases
    sources={r["nota_id"]:r for r in raw_rows(DATA/"notas_clinicas.csv",NOTES_SHA)}
    provider=OfficialGemini(os.environ.get("GEMINI_API_KEY"))
    rows=[];started=monotonic()
    def report():
        return dict(scope=a.scope,api_attempts=provider.attempts,summary=summarize(rows,len(selected),monotonic()-started),rows=rows)
    save(a.output,report())
    with tempfile.TemporaryDirectory() as tmp,connect(autocommit=True) as conn:
        directory=Path(tmp)/"evidence";directory.mkdir(mode=0o700)
        store=LocalEvidenceStore(directory);fallback=Path(tmp)/"incidents.jsonl"
        conn.execute("SET ROLE uc_runtime")
        study=publish_est01(conn,ActorContext(TENANT,SCIENTIST,uuid4(),"scientific"))
        for case in selected:
            before=provider.attempts;tick=monotonic()
            source=sources[case["id"]]
            try:
                row=pipeline(conn,case,source["texto"],source,study,store,fallback,provider)
            except Exception:
                row=dict(id=case["id"],status="technical_failure",reason="pipeline_failed",
                         usage=provider.last_usage if provider.attempts>before else None)
            row.update(api_attempts=provider.attempts-before,seconds=round(monotonic()-tick,3))
            rows.append(row);save(a.output,report());print(json.dumps(row),flush=True)
            if row["status"]!="evaluated":break
    final=report();save(a.output,final);print("SUMMARY "+json.dumps(final["summary"]),flush=True)
    return 0 if final["summary"]["gate_pass"] else 1


if __name__=="__main__":
    try:
        raise SystemExit(main())
    except Exception:
        print("objective28_technical_failure",flush=True)
        raise SystemExit(1) from None
