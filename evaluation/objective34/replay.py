"""Re-evaluate P1/P2 against fixed saved proposals; no network or operational claims."""
import argparse
from collections import Counter
import json
from pathlib import Path

from evaluation.objective25.run import MODEL,save,ControlledFailure
from evaluation.objective29.cohort import inputs,labels,allowed_status,NOTES_SHA
from evaluation.objective32.trace import fingerprint
from uc_christus.fixture_privacy import digest
from uc_christus.p2 import CertifiedFact,evaluate,load_protocol
from .interpreter import certify_fields
from .run import TRACE_VERSION,bounded


def replay(report,trace):
    if (trace.get("version")!=TRACE_VERSION or trace.get("model")!=MODEL
            or not report.get("trace_run_id") or report["trace_run_id"]!=trace.get("run_id")
            or report.get("notes_sha256")!=NOTES_SHA or trace.get("notes_sha256")!=NOTES_SHA
            or report.get("selected")!=trace.get("selected")):
        raise ValueError("trace_report_mismatch")
    notes={n["id"]:n["texto_clinico"] for n in inputs()}
    expected=labels(); entries=trace["rows"];by={r["id"]:r for r in entries}
    if len(by)!=len(entries) or not set(by)<=set(report["selected"]) or not set(report["selected"])<=set(notes):
        raise ValueError("invalid_trace_ids")
    for key,e in by.items():
        if digest(notes[key])!=e["note_sha256"]:raise ValueError("trace_note_mismatch")
        if e["state"]=="captured" and (not bounded(e["proposal"]) or fingerprint(e["proposal"])!=e["proposal_sha256"]):
            raise ValueError("trace_proposal_mismatch")
    protocol=load_protocol();rows=[];totals=Counter()
    for key in report["selected"]:
        note=notes[key];ref=expected[key];e=by.get(key,{})
        row={"id":key,"status":"not_replayed","expected":ref["resultado_esperado"]}
        if ref["resultado_esperado"]!="entrada_invalida":
            totals["criteria_total"]+=7
        if not note:
            row.update(status="empty_blocked",actual="entrada_invalida")
        elif e.get("state")=="captured":
            try:
                facts,diagnostics=certify_fields(note,e["proposal"],protocol)
                outcome=evaluate(protocol,tuple(CertifiedFact(f.field_code,f.state,f.value,f.unit) for f in facts))
                row.update(status="replayed",actual=outcome.result,criteria={d.code:d.status for d in outcome.criteria},
                           certification=diagnostics)
                if ref["resultado_esperado"]!="entrada_invalida":
                    totals["criteria_correct"]+=sum(row["criteria"][k] in allowed_status(k,v["resultado"])
                        for k,v in ref["criterios"].items())
            except (ControlledFailure,ValueError,TypeError,KeyError,ArithmeticError,RuntimeError):
                row.update(status="contract_failure")
        totals["correct"]+=int(row.get("actual")==row["expected"])
        rows.append(row)
    # No operational/P3 gate claimed: this replay is pure, historical costs are
    # separate from new calls (always zero).
    return dict(summary=dict(expected=len(rows),replayed=sum(r["status"]=="replayed" for r in rows),
                            new_api_attempts=0,historical_api_attempts=report["api_attempts"],
                            correct=totals["correct"],criteria_total=totals["criteria_total"],
                            criteria_correct=totals["criteria_correct"]),rows=rows)


def main():
    p=argparse.ArgumentParser()
    for k in ("input","trace","output"):p.add_argument("--"+k,type=Path,required=True)
    a=p.parse_args()
    if a.output.resolve() in (a.input.resolve(),a.trace.resolve()):p.error("output must be distinct")
    result=replay(json.loads(a.input.read_text()),json.loads(a.trace.read_text()));save(a.output,result)
    print("REPLAY "+json.dumps(result["summary"]))


if __name__=="__main__":main()
