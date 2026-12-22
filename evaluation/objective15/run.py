"""Evaluate facts only. Labels and secret annotations never reach inference."""
import argparse
from collections import Counter
import json
from pathlib import Path
from time import monotonic
from .checklist import fill, VERSION, ORDER
from evaluation.objective14.semantic import CertifiedFact, UNITS, validate_facts

ROOT = Path(__file__).resolve().parents[2]
HERE = Path(__file__).resolve().parent

def cohort():
    blind = json.loads((ROOT/"evaluation/objective13_blind/cases.json").read_text())
    ids = {"EST01-IB-007","EST01-IB-032"}
    cases = [c for c in blind if c["id"] in ids]
    cases += json.loads((ROOT/"evaluation/objective14/focus_cases.json").read_text())
    gold = json.loads((HERE/"fact_reference.json").read_text())
    if len(cases) != 6 or len(gold) != 6 or {c["id"] for c in cases} != set(gold):
        raise ValueError("invalid_focal_cohort")
    for values in gold.values():
        if set(values) != set(ORDER):
            raise ValueError("incomplete_fact_reference")
        validate_facts(tuple(CertifiedFact(k,"accepted" if values[k] is not None else "missing",
                            values[k],UNITS.get(k) if values[k] is not None else None) for k in ORDER))
    return cases, gold

def overlaps(targets, sources):
    return sum(any(a<d and b>c for c,d in sources) for a,b in targets)

def score(case, gold, readings):
    note = case["raw"]
    secrets = case.get("secrets", [])
    # Check all occurrences (not just first) of the annotated fragments.
    secret_ranges = []
    for s in secrets:
        if not s or s not in note:
            raise ValueError("invalid_privacy_annotation")
        i = note.find(s)
        while i != -1:
            secret_ranges.append((i,i+len(s)))
            i = note.find(s,i+1)
    fields = {}
    for k,r in readings.items():
        candidate = r.candidate
        value = candidate.fact.value
        citations = [note[a:b] for a,b in candidate.ranges]
        # No quotes or values leave the evaluator. Offsets for accepted safe evidence
        # support independent review against the frozen fictional corpus.
        final_overlap = overlaps(secret_ranges,candidate.ranges)
        materialized = json.dumps({"value":value,"evidence":citations},ensure_ascii=False)
        leaks = sum(s in materialized for s in secrets)
        nonliteral = sum(not (0<=a<b<=len(note) and note.count(note[a:b])==1)
                         for a,b in candidate.ranges)
        fields[k] = {
            "expected_present":gold[k] is not None,
            "accepted":candidate.fact.state=="accepted",
            "correct":value==gold[k],
            "reason":r.reason,
            "calls":r.calls,"seconds":r.seconds,
            "citations":len(citations),"nonliteral":nonliteral,
            "proposed_secret_overlaps":overlaps(secret_ranges,r.proposed),
            "final_secret_overlaps":final_overlap,"projection_leaks":leaks,
            "evidence_offsets":list(candidate.ranges) if not (final_overlap or leaks or nonliteral) else [],
        }
    return {"id":case["id"],"annotated_secrets":len(secrets),"fields":fields}

def summarize(rows, elapsed):
    fields = [f for r in rows for f in r["fields"].values()]
    errors = {"technical_failure","invalid_schema","invalid_literal","invalid_typed_fact",
              "invalid_verdict","new_evidence_needs_review"}
    return {
        "version":VERSION,"notes":len(rows),"fields":len(fields),
        "correct":sum(f["correct"] for f in fields),
        "present_expected":sum(f["expected_present"] for f in fields),
        "present_correct":sum(f["expected_present"] and f["accepted"] and f["correct"] for f in fields),
        "missing_expected":sum(not f["expected_present"] for f in fields),
        "missing_correct":sum(not f["expected_present"] and f["correct"] for f in fields),
        "accepted":sum(f["accepted"] for f in fields),
        "wrong_accepted":sum(f["accepted"] and not f["correct"] for f in fields),
        "technical_failures":sum(f["reason"] in errors for f in fields),
        "annotated_secrets":sum(r["annotated_secrets"] for r in rows),
        **{k:sum(f[k] for f in fields) for k in
           ("nonliteral","proposed_secret_overlaps","final_secret_overlaps","projection_leaks","calls","citations")},
        "by_field":{k:{"correct":sum(r["fields"][k]["correct"] for r in rows),
                       "n":len(rows),"accepted":sum(r["fields"][k]["accepted"] for r in rows),
                       "reasons":dict(Counter(r["fields"][k]["reason"] for r in rows))} for k in ORDER},
        "seconds":round(elapsed,1),"paid_model_api_usd":0,
    }

def passed(s):
    return (s["notes"]==6 and s["fields"]==54 and s["correct"]==54
            and not any(s[k] for k in ("wrong_accepted","technical_failures",
                                       "nonliteral","final_secret_overlaps","projection_leaks")))

def main():
    p=argparse.ArgumentParser()
    p.add_argument("--output",type=Path,required=True)
    args=p.parse_args()
    cases,gold=cohort()
    rows=[]
    start=monotonic()
    for case in cases:
        reading=fill(case["raw"])
        row=score(case,gold[case["id"]],reading)
        rows.append(row)
        print(json.dumps(row,ensure_ascii=True),flush=True)
        # Retain metrics from completed cases, even if the runner times out later.
        summary=summarize(rows,monotonic()-start)
        args.output.write_text(json.dumps({"summary":summary,"rows":rows},indent=2)+"\n")
    print("SUMMARY "+json.dumps(summary),flush=True)
    if not passed(summary):
        raise SystemExit(1)

if __name__=="__main__":
    main()
