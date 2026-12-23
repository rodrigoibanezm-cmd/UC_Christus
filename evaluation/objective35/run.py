"""One synthetic pregnancy-only extraction per approved fixture, no DB."""
import argparse,json,os
from pathlib import Path
from time import monotonic
from uuid import uuid4
from evaluation.objective25.run import Gemini,MODEL,_generation_body,save,ControlledFailure
from evaluation.objective32.trace import fingerprint,save_private
from evaluation.objective34.run import bounded as integrated_bounded
from uc_christus.fixture_privacy import digest
from .cohort import borders
from .component import SCHEMA,SYSTEM,evaluate,KEYS

def request_body(note):
    if type(note) is not str or note not in {r["texto_clinico"] for r in borders()}:
        raise ControlledFailure("external_payload_blocked")
    body=_generation_body(note)
    body["systemInstruction"]["parts"][0]["text"]=SYSTEM
    body["generationConfig"].update(responseJsonSchema=SCHEMA,maxOutputTokens=2048)
    return body

class Provider(Gemini):
    request_body=staticmethod(request_body)

def run(scope,provider,output,trace_path):
    if scope not in ("one","border30") or Path(output).resolve()==Path(trace_path).resolve():
        raise ValueError("invalid_scope_or_paths")
    selected=borders()[:1] if scope=="one" else borders()
    report=dict(scope=scope,model=MODEL,run_id=uuid4().hex,selected=[r["id"] for r in selected],rows=[],api_attempts=0)
    trace=dict(run_id=report["run_id"],model=MODEL,source_commit=os.environ.get("GITHUB_SHA"),
               prompt_sha256=fingerprint(SYSTEM),schema_sha256=fingerprint(SCHEMA),rows=[])
    start=monotonic()
    save(output,report);save_private(trace_path,trace)
    for case in selected:
        if monotonic()-start>600:break
        note=case["texto_clinico"];before=provider.attempts
        row=dict(id=case["id"],status="technical_failure",usage=None)
        entry=dict(id=case["id"],note_sha256=digest(note),state="provider_failure")
        try:
            q=provider.infer(note)
            if type(q) is dict and set(q)<=set(KEYS) and integrated_bounded(q):
                entry.update(state="captured",proposal=q,proposal_sha256=fingerprint(q))
            else:
                entry["state"]="unsafe_shape_omitted"
                raise ControlledFailure("invalid_trace_shape")
            result=evaluate(note,q)
            entry["certification"]=result
            row.update(status="evaluated",**result)
            # Bounded literal positions only; no proposal strings in metrics.
            def extracted(k):
                item=q[k]; value=item["value"]; state=item["state"]; quotes=item["evidence"]
                safe=(value is None or (k=="age" and type(value) is int and -150<=value<=150)
                      or (k=="sex" and value in ("1","2")) or (k=="pregnancy" and type(value) is bool))
                valid=(safe and state in ("accepted","missing","conflicting") and
                       all(s and note.count(s)==1 for s in quotes) and
                       ((state=="missing" and not quotes and value is None) or
                        (state=="conflicting" and len(quotes)>=2 and value is None) or
                        (state=="accepted" and bool(quotes) and value is not None)))
                return dict(state=state if valid else "invalid",value=value if safe else None,
                    ranges=[[note.index(s),note.index(s)+len(s)] for s in quotes if s and note.count(s)==1])
            row["extraction"]={k:extracted(k) for k in KEYS}
        except (ControlledFailure,ValueError,TypeError,KeyError,ArithmeticError):
            row["status"]="technical_failure"
        row.update(usage=provider.last_usage,api_attempts=provider.attempts-before)
        report["rows"].append(row);trace["rows"].append(entry)
        report.update(api_attempts=provider.attempts,seconds=round(monotonic()-start,3))
        save_private(trace_path,trace);save(output,report)
    return report

def main():
    p=argparse.ArgumentParser()
    p.add_argument("--scope",choices=("one","border30"),required=True)
    for k in ("output","trace"):p.add_argument("--"+k,type=Path,required=True)
    a=p.parse_args()
    result=run(a.scope,Provider(os.environ.get("GEMINI_API_KEY")),a.output,a.trace)
    return 0 if len(result["rows"])==len(result["selected"]) else 1
if __name__=="__main__":raise SystemExit(main())
