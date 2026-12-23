"""Re-evaluate captured targeted proposal without API, preserve source cost."""
import argparse,json
from pathlib import Path
from evaluation.objective25.run import MODEL,save
from evaluation.objective32.trace import fingerprint
from .component import selected,system,SCHEMA,window,bounded,certify
from .score import score

def replay(report,trace):
    c=selected(report["scope"])
    if (report.get("run_id")!=trace.get("run_id") or not report.get("run_id")
        or trace.get("scope")!=report["scope"] or trace.get("id")!=c["id"]
        or trace.get("model")!=MODEL or trace.get("note_sha256")!=c["note_sha256"]
        or trace.get("window")!=list(window()) or trace.get("prompt_sha256")!=fingerprint(system())
        or trace.get("schema_sha256")!=fingerprint(SCHEMA) or trace.get("state")!="captured"):
        raise ValueError("trace_mismatch")
    q=trace["proposal"]
    if not bounded(q) or fingerprint(q)!=trace.get("proposal_sha256"):
        raise ValueError("proposal_integrity_failure")
    r=certify(c["texto_clinico"],q)
    replayed=dict(report,status="evaluated" if r["valid"] else "contract_rejected",result=r)
    return dict(new_api_attempts=0,source_run_id=trace["run_id"],**score(replayed))

def main():
    p=argparse.ArgumentParser()
    for k in ("input","trace","output"):p.add_argument("--"+k,type=Path,required=True)
    a=p.parse_args()
    if a.output.resolve() in (a.input.resolve(),a.trace.resolve()):p.error("distinct output required")
    result=replay(json.loads(a.input.read_text()),json.loads(a.trace.read_text()));save(a.output,result);print("REPLAY "+json.dumps(result))
if __name__=="__main__":main()
