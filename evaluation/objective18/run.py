"""Measure proposals only; no classification, no raw note in results."""
import argparse
import json
from pathlib import Path
from time import monotonic
from uuid import UUID, uuid4

import psycopg
from uc_christus.ingress import Context, _context
from evaluation.objective17.trace import Journal, trace_other_study, TraceError, FOUNDATIONS
from evaluation.objective18.example_prompt import infer_example, VERSION
from evaluation.objective14.semantic import call_local

ROOT=Path(__file__).resolve().parents[2]
TENANT=UUID("10000000-0000-0000-0000-000000000001")
ACTOR=UUID("20000000-0000-0000-0000-000000000001")

def cohort():
    gold=json.loads(Path(__file__).with_name("reference.json").read_text())
    cases={}
    for path in ("evaluation/objective13_blind/cases.json","evaluation/objective14/focus_cases.json"):
        for row in json.loads((ROOT/path).read_text()):
            cases[row["id"]]=row
    if len(gold)!=10 or not set(gold)<=set(cases):
        raise TraceError("invalid_diagnostic_cohort")
    return [(cases[k],v) for k,v in gold.items()]

def read_trace(conn, ctx, run_id):
    with conn.transaction():
        _context(conn,ctx)
        return conn.execute("""SELECT sequence,event_type,reason_code,duration_ms,decision_trace
             FROM uc.execution_journal WHERE tenant_id=%s AND run_id=%s ORDER BY sequence""",
             (ctx.tenant_id,run_id)).fetchall()

def summarize(rows, elapsed):
    return {"completed":len(rows),"expected":10,"calls":len(rows),
            "correct":sum(r["correct"] for r in rows),
            "wrong_proposals":sum(r["decision"]["validation"]=="proposed" and not r["correct"] for r in rows),
            "privacy_withheld":sum(r["reason"]=="privacy_withheld" for r in rows),
            "technical_or_invalid":sum(r["reason"] not in ("proposed","missing","privacy_withheld") for r in rows),
            "with_foundation":sum(r["decision"]["foundation"] in FOUNDATIONS for r in rows),
            "journal_events":sum(r["events"] for r in rows),
            "seconds":round(elapsed,1)}

def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("--output",type=Path,required=True)
    parser.add_argument("--prompt",choices=("original","example"),default="original")
    args=parser.parse_args()
    infer = infer_example if args.prompt == "example" else call_local
    print("PROMPT "+args.prompt,flush=True)
    rows=[]
    mapping=[]
    start=monotonic()
    with psycopg.connect(autocommit=True) as conn:
        conn.execute("SET ROLE uc_runtime")
        for case,expected in cohort():
            ctx=Context(TENANT,ACTOR,uuid4())
            mapping.append({"case_id":case["id"],"request_id":str(ctx.request_id)})
            args.output.with_name("objective18-case-map.json").write_text(json.dumps(mapping,indent=2)+"\n")
            journal=Journal(conn,ctx,with_foundation=True)
            if args.prompt == "example":
                journal.versions["prompt"]=VERSION
            trace_other_study(case["raw"],journal,annotated_secrets=case.get("secrets",()),
                              with_foundation=True,infer=infer)
            events=read_trace(conn,ctx,journal.run_id)
            if [r[1] for r in events]!=["recibido","p1_trace_started","p1_trace_result"]:
                raise TraceError("incomplete_committed_trace")
            seq,event,reason,duration,decision=events[-1]
            row={"case_id":case["id"],"run_id":str(journal.run_id),"events":len(events),
                 "reason":reason,"decision":decision,"expected":expected,
                 "correct":decision["value"]==expected and reason in ("proposed","missing"),
                 "duration_ms":duration}
            rows.append(row)
            # Output only bounded decisions committed to P3, never proposal prose or original note.
            print(json.dumps(row),flush=True)
            args.output.write_text(json.dumps({"summary":summarize(rows,monotonic()-start),"rows":rows},indent=2)+"\n")
    summary=summarize(rows,monotonic()-start)
    print("SUMMARY "+json.dumps(summary),flush=True)
    if (summary["completed"]!=10 or summary["correct"]!=10 or summary["with_foundation"]!=10
            or summary["journal_events"]!=30 or summary["technical_or_invalid"] or summary["privacy_withheld"]):
        raise SystemExit(1)

if __name__=="__main__":
    try:
        main()
    except (TraceError,psycopg.Error):
        print("diagnostic_journal_failure",flush=True)
        raise SystemExit(1) from None
