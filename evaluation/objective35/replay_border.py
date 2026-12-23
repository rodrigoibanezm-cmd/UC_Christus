"""Verify and replay captured O35 proposals; no paid calls and no database."""
import argparse
import hashlib
import json
from pathlib import Path
from evaluation.objective25.run import MODEL,save
from evaluation.objective32.trace import fingerprint
from evaluation.objective34.run import bounded
from uc_christus.fixture_privacy import digest
from .cohort import borders
from .component import KEYS,SCHEMA,SYSTEM,evaluate
from .run import raw_extraction
from .score import score
from .context import contextualize

def replay(report,trace):
    if (report.get("model")!=MODEL or trace.get("model")!=MODEL or not report.get("run_id")
            or report["run_id"]!=trace.get("run_id") or trace.get("prompt_sha256")!=fingerprint(SYSTEM)
            or trace.get("schema_sha256")!=fingerprint(SCHEMA)):
        raise ValueError("trace_report_mismatch")
    cases=borders()
    if report.get("scope")=="one":cases=cases[:1]
    elif report.get("scope")!="border30":raise ValueError("invalid_scope")
    ids=[c["id"] for c in cases]
    if report["selected"]!=ids or [r["id"] for r in report["rows"]]!=ids or [r["id"] for r in trace["rows"]]!=ids:
        raise ValueError("incomplete_or_mismatched_trace")
    rows=[];lineage=[]
    for c,r,t in zip(cases,report["rows"],trace["rows"]):
        note=c["texto_clinico"]
        if t.get("note_sha256")!=digest(note) or t.get("state")!="captured":
            raise ValueError("uncaptured_or_mismatched_note")
        q=t["proposal"]
        if set(q)!=set(KEYS) or not bounded(q) or fingerprint(q)!=t.get("proposal_sha256"):
            raise ValueError("proposal_integrity_failure")
        certified=evaluate(note,q)
        extracted=raw_extraction(note,q)
        if (certified!=t.get("certification") or certified["facts"]!=r.get("facts")
                or certified["decision"]!=r.get("decision") or extracted!=r.get("extraction")):
            raise ValueError("historical_result_mismatch")
        rows.append(dict(r,**certified,extraction=extracted))
        context=contextualize(note,certified["facts"])
        lineage.append(dict(id=c["id"],facts=context))
    scored=score(dict(report,rows=rows))
    return dict(source_run_id=trace["run_id"],source_commit=trace.get("source_commit"),
                historical_api_attempts=report["api_attempts"],new_api_attempts=0,
                **scored,lineage=lineage)

def main():
    p=argparse.ArgumentParser()
    for k in ("input","trace","output"):p.add_argument("--"+k,type=Path,required=True)
    a=p.parse_args()
    if a.output.resolve() in (a.input.resolve(),a.trace.resolve()):p.error("distinct output required")
    raw=a.input.read_bytes();tr=a.trace.read_bytes()
    result=replay(json.loads(raw),json.loads(tr))
    result.update(report_sha256=hashlib.sha256(raw).hexdigest(),trace_sha256=hashlib.sha256(tr).hexdigest())
    save(a.output,result)
    print("REPLAY "+json.dumps(result["summary"]))
if __name__=="__main__":main()
