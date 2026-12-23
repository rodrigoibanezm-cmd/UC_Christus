"""One direct Gemini query on one approved historical discrepancy."""
import argparse
import os
from pathlib import Path
from time import monotonic
from uuid import uuid4
from evaluation.objective25.run import Gemini,MODEL,ControlledFailure,save
from evaluation.objective32.trace import fingerprint,save_private
from .component import selected,request_body,system,window,SCHEMA,bounded,certify

class Provider(Gemini):
    request_body=staticmethod(request_body)

def run(scope,provider,output,trace_path):
    if Path(output).resolve()==Path(trace_path).resolve():raise ValueError("distinct_paths_required")
    c=selected(scope);note=c["texto_clinico"];start=monotonic()
    report=dict(scope=scope,model=MODEL,run_id=uuid4().hex,id=c["id"],window=list(window()),status="technical_failure")
    trace=dict(run_id=report["run_id"],scope=scope,model=MODEL,source_commit=os.environ.get("GITHUB_SHA"),
               id=c["id"],note_sha256=c["note_sha256"],prompt_sha256=fingerprint(system()),
               schema_sha256=fingerprint(SCHEMA),window=list(window()),state="provider_failure")
    save(output,report);save_private(trace_path,trace)
    before=provider.attempts
    try:
        response=provider.infer(note)
        # Capture bounded raw structured proposals before certification for replay.
        if bounded(response):
            trace.update(state="captured",proposal=response,proposal_sha256=fingerprint(response))
            result=certify(note,response)
            trace["certification"]=result
            report.update(status="evaluated" if result["valid"] else "contract_rejected",result=result)
        else:trace["state"]="unsafe_shape_omitted"
    except (ControlledFailure,ValueError,TypeError,KeyError,ArithmeticError):
        pass
    report.update(api_attempts=provider.attempts-before,usage=provider.last_usage,seconds=round(monotonic()-start,3))
    save_private(trace_path,trace);save(output,report)
    return report

def main():
    p=argparse.ArgumentParser()
    p.add_argument("--scope",choices=("rejected","boundary"),required=True)
    for k in ("output","trace"):p.add_argument("--"+k,type=Path,required=True)
    a=p.parse_args()
    result=run(a.scope,Provider(os.environ.get("GEMINI_API_KEY")),a.output,a.trace)
    return 0 if result["status"]=="evaluated" else 1
if __name__=="__main__":raise SystemExit(main())
