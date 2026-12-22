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
from evaluation.objective18.evidence_only import trace_evidence, matches_reference, VERSION as EVIDENCE_VERSION
from evaluation.objective18.scoring import minimal_match

GEMMA_VERSION = "Gemma4-E4B-it-Q4_0-a555b900"
GEMMA_RUNTIME = "llama.cpp-b12531-ctx4096"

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

def summarize(rows, elapsed, expected=10):
    return {"completed":len(rows),"expected":expected,"calls":len(rows),
            "correct":sum(r["correct"] for r in rows),
            "wrong_proposals":sum(r["decision"]["validation"] in ("proposed","evidence_only") and not r["correct"] for r in rows),
            "privacy_withheld":sum(r["reason"]=="privacy_withheld" for r in rows),
            "technical_or_invalid":sum(r["reason"] not in ("proposed","evidence_only","missing","privacy_withheld") for r in rows),
            "with_foundation":sum(r["decision"]["foundation"] in FOUNDATIONS for r in rows),
            "journal_events":sum(r["events"] for r in rows),
            "seconds":round(elapsed,1),
            **({"minimal_correct":sum(r["minimal_correct"] for r in rows)}
               if rows and all("minimal_correct" in r for r in rows) else {})}

def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("--output",type=Path,required=True)
    parser.add_argument("--prompt",choices=("original","example","evidence"),default="original")
    parser.add_argument("--scope",choices=("one","ten"),default="ten")
    parser.add_argument("--model",choices=("qwen","gemma"),default="qwen")
    args=parser.parse_args()
    evidence_only = args.prompt == "evidence"
    if args.model == "gemma" and not evidence_only:
        parser.error("Gemma experiment requires evidence prompt")
    cases = cohort()
    if args.scope == "one":
        cases = [pair for pair in cases if pair[0]["id"] == "EST01-IB-032"]
    gold = json.loads(Path(__file__).with_name("evidence_reference.json").read_text())
    infer = infer_example if args.prompt == "example" else call_local
    print("PROMPT "+args.prompt,flush=True)
    rows=[]
    mapping=[]
    start=monotonic()
    with psycopg.connect(autocommit=True) as conn:
        conn.execute("SET ROLE uc_runtime")
        for case,expected in cases:
            ctx=Context(TENANT,ACTOR,uuid4())
            mapping.append({"case_id":case["id"],"request_id":str(ctx.request_id)})
            args.output.with_name("objective18-case-map.json").write_text(json.dumps(mapping,indent=2)+"\n")
            journal=Journal(conn,ctx,with_foundation=not evidence_only)
            if args.model == "gemma":
                journal.versions.update(model=GEMMA_VERSION, runtime=GEMMA_RUNTIME)
            if args.prompt == "example":
                journal.versions["prompt"]=VERSION
            if evidence_only:
                journal.versions["prompt"]=EVIDENCE_VERSION
                trace_evidence(case["raw"],journal,annotated_secrets=case.get("secrets",()))
            else:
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
            if evidence_only:
                row["expected"] = "evidence_present" if gold[case["id"]] is not None else "no_evidence"
                row["correct"] = reason in ("evidence_only","missing") and matches_reference(case["raw"],decision["evidence_refs"],gold[case["id"]])
                row["minimal_correct"] = row["correct"] and minimal_match(case["raw"],decision["evidence_refs"],gold[case["id"]])
            rows.append(row)
            # Output only bounded decisions committed to P3, never proposal prose or original note.
            print(json.dumps(row),flush=True)
            args.output.write_text(json.dumps({"summary":summarize(rows,monotonic()-start,len(cases)),"rows":rows},indent=2)+"\n")
    summary=summarize(rows,monotonic()-start,len(cases))
    print("SUMMARY "+json.dumps(summary),flush=True)
    if (summary["completed"]!=len(cases) or summary["correct"]!=len(cases) or (not evidence_only and summary["with_foundation"]!=len(cases))
            or summary["journal_events"]!=3*len(cases) or summary["technical_or_invalid"] or summary["privacy_withheld"]
            or (args.model=="gemma" and summary.get("minimal_correct")!=len(cases))):
        raise SystemExit(1)

if __name__=="__main__":
    try:
        main()
    except (TraceError,psycopg.Error):
        print("diagnostic_journal_failure",flush=True)
        raise SystemExit(1) from None
