"""Offline VFG scoring, with frozen clinical labels retained for comparison."""
import argparse
from collections import Counter
from decimal import Decimal
import hashlib
import json
from pathlib import Path

from evaluation.objective25.run import save
from evaluation.objective29.cohort import labels as old_labels, allowed_status
from evaluation.objective32.score import quote
from .run import HERE, selected, VERSION, MODEL

REFS={"original50":("original_vfg_labels.json","7c7c711ec5e66aeba544fef6bb34e9f266b19b81e9925a701f4110bb04f60895"),
      "border30":("border_labels.json","a163967277097b14b1b322a1bbb05d054afbbbdd4b3bb2b27522e62b282d65e3")}


def references(scope):
    name,sha=REFS[scope];raw=(HERE/name).read_bytes()
    if hashlib.sha256(raw).hexdigest()!=sha:raise ValueError("reference_hash_mismatch")
    rows=json.loads(raw); notes={c["id"]:c["texto_clinico"] for c in selected(scope)}
    if len(rows)!=len(notes) or {r["id"] for r in rows}!=set(notes):raise ValueError("invalid_reference")
    for r in rows:
        f=r["vfg"]
        if any(e not in notes[r["id"]] for e in f["evidence"]):raise ValueError("nonliteral_reference")
        for m in f["measurements"]:
            if not any(m["quantity"] in e and (m["unit"] is None or m["unit"] in e)
                       for e in f["evidence"]):raise ValueError("nonliteral_measurement_reference")
    return {r["id"]:r for r in rows}


def field_scores(note,expected,actual):
    quotes=[quote(note,s) for s in actual.get("evidence",[])]
    literal=all(q is not None for q in quotes)
    actual_ms=actual.get("measurements",[])
    found=[]
    for m in actual_ms:
        q=quote(note,m["quantity_range"])
        u=quote(note,m["unit_range"]) if m["unit_range"] is not None else None
        literal=literal and q is not None and (m["unit_range"] is None or u is not None)
        found.append((q,u))
    desired=Counter((m["quantity"],m["unit"]) for m in expected["measurements"])
    desired_state=("missing" if expected["state"]=="missing" else "conflicting" if expected["state"]=="conflicting" else "observed")
    # A trailing sentence period is not essential evidence. Do not waive
    # attribution or same-measurement context in a minimal literal quote.
    context=all(any(e.rstrip(".") in q for q in quotes if q is not None) for e in expected["evidence"])
    return dict(extraction=bool(literal and actual.get("proposal_state")==desired_state
                                and Counter(found)==desired and context),
                normalization=actual.get("state")==expected["state"] and actual.get("value")==expected["value"]
                    and actual.get("unit")==expected["unit"],
                decision=actual.get("decision")==expected["decision"],
                literal=bool(literal and actual.get("state") in
                             ("accepted","missing","conflicting","invalid","unit_incompatible","unit_missing")))


def score(report):
    scope=report["scope"]; cases=selected(scope); refs=references(scope)
    ids=[c["id"] for c in cases]; rows=report["rows"]; by={r["id"]:r for r in rows}
    if (report["version"]!=VERSION or report["model"]!=MODEL or report["selected"]!=ids or
            len(by)!=len(rows) or not set(by)<=set(ids)
            or report["api_attempts"]!=sum(r["api_attempts"] for r in rows)):
        raise ValueError("invalid_report")
    independent=old_labels() if scope=="original50" else {}
    totals=Counter(); details=[]; costs=Decimal(0)
    for case in cases:
        key,note=case["id"],case["texto_clinico"]; row=by.get(key,{})
        expected=refs[key]["vfg"]; actual=row.get("fields",{}).get("vfg",{})
        checks=field_scores(note,expected,actual)
        for k,v in checks.items():totals[k]+=int(v)
        usage=row.get("usage")
        if usage is not None:costs+=Decimal(usage["estimated_usd"])
        operation=(row.get("status")=="evaluated" and row.get("api_attempts")==1 and usage is not None
                   if note else row.get("status")=="empty_blocked" and row.get("api_attempts")==0)
        detail=dict(id=key,checks=checks,operational=bool(operation),reason=actual.get("reason"),
                    expected_state=expected["state"],actual_state=actual.get("state"),
                    expected_value=expected["value"],actual_value=actual.get("value"),
                    expected_unit=expected["unit"],actual_unit=actual.get("unit"),
                    expected_decision=expected["decision"],actual_decision=actual.get("decision"))
        if independent:
            label=independent[key]["criterios"]["renal"]["resultado"]
            detail.update(original_clinical_label=label,
                          original_label_agrees=actual.get("decision") in allowed_status("renal",label))
        details.append(detail)
    summary=dict(expected=len(ids),completed=len(rows),fields_total=len(ids),
                 extraction_correct=totals["extraction"],normalization_correct=totals["normalization"],
                 decision_correct=totals["decision"],literal_valid=totals["literal"],
                 operational_valid=sum(d["operational"] for d in details),api_attempts=report["api_attempts"],
                 measured_usage=sum(r.get("usage") is not None for r in rows),
                 estimated_total_usd=str(costs),seconds=report["seconds"])
    if independent:summary["original_label_agrees"]=sum(d["original_label_agrees"] for d in details)
    summary["gate_pass"]=(summary["completed"]==summary["operational_valid"]==len(ids)
        and all(totals[k]==len(ids) for k in ("extraction","normalization","decision","literal")))
    return dict(scope=scope,summary=summary,cases=details)


def main():
    p=argparse.ArgumentParser();p.add_argument("--input",type=Path,required=True)
    p.add_argument("--output",type=Path,required=True);a=p.parse_args()
    r=score(json.loads(a.input.read_text()));save(a.output,r)
    print("SUMMARY "+json.dumps(r["summary"]));return 0 if r["summary"]["gate_pass"] else 1


if __name__=="__main__":raise SystemExit(main())
