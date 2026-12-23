"""Re-score VFG proposals locally; no provider/network access."""
import argparse
from copy import deepcopy
import json
from pathlib import Path
from evaluation.objective25.run import save
from evaluation.objective32.trace import fingerprint
from uc_christus.fixture_privacy import digest
from uc_christus.p2 import load_protocol
from uc_christus.renal_measurement import evaluate
from .run import selected,MODEL,VERSION,TRACE_VERSION,bounded
from .score import score


def replay(report,trace):
    protocol=load_protocol()
    if (trace.get("version")!=TRACE_VERSION or report.get("version")!=VERSION
            or report.get("model")!=MODEL or not report.get("run_id")
            or any(trace.get(k)!=report.get(k) for k in ("run_id","model","scope","protocol_version"))
            or report["protocol_version"]!=protocol.version):
        raise ValueError("trace_report_mismatch")
    notes={r["id"]:r["texto_clinico"] for r in selected(report["scope"])}
    entries=trace["rows"];by={r["id"]:r for r in entries}
    if len(by)!=len(entries) or not set(by)<=set(notes):raise ValueError("invalid_trace_ids")
    for key,entry in by.items():
        if entry["note_sha256"]!=digest(notes[key]):raise ValueError("trace_note_mismatch")
        if entry["state"]=="captured" and (not bounded(entry["proposal"]) or
                entry["proposal_sha256"]!=fingerprint(entry["proposal"])):
            raise ValueError("trace_proposal_mismatch")
    new=deepcopy(report);replayed=0
    for row in new["rows"]:
        if row["id"] not in by:raise ValueError("trace_row_missing")
        entry=by[row["id"]]
        if entry["state"]!="captured":continue
        row.update(status="technical_failure",fields={},reason="contract_failure")
        try:
            row.update(status="evaluated",fields=evaluate(notes[row["id"]],entry["proposal"],protocol))
            row.pop("reason",None)
        except (ValueError,TypeError,KeyError,ArithmeticError):pass
        replayed+=1
    new["replay"]=dict(replayed_rows=replayed,unreplayed_rows=len(new["rows"])-replayed,new_api_attempts=0,
                      historical_api_attempts=report["api_attempts"],historical_cost_preserved=True)
    return new


def main():
    p=argparse.ArgumentParser()
    for arg in ("input","trace","output"):p.add_argument("--"+arg,type=Path,required=True)
    a=p.parse_args()
    if a.output.resolve() in (a.input.resolve(),a.trace.resolve()):p.error("output must be distinct")
    report=replay(json.loads(a.input.read_text()),json.loads(a.trace.read_text()))
    result=score(report);result["replay"]=report["replay"];save(a.output,result)
    print("REPLAY (zero new calls) "+json.dumps(result["replay"]))
    print("SUMMARY "+json.dumps(result["summary"]))
    return 0 if result["summary"]["gate_pass"] else 1


if __name__=="__main__":raise SystemExit(main())
