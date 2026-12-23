"""Score frozen border facts, contextual evidence and decision independently."""
import argparse,json
from decimal import Decimal
from pathlib import Path
from evaluation.objective25.run import save
from .cohort import borders,labels
from .component import KEYS
from .context import contextualize

def score(report):
    refs=labels();notes={r["id"]:r["texto_clinico"] for r in borders()}
    wanted=list(notes)[:1] if report["scope"]=="one" else list(notes) if report["scope"]=="border30" else []
    rows=report["rows"];by={r["id"]:r for r in rows}
    if not wanted or report["selected"]!=wanted or len(by)!=len(rows) or not set(by)<=set(wanted):raise ValueError("invalid_report")
    details=[]
    for k in wanted:
        r=by.get(k,{});ref=refs[k];note=notes[k]
        def match(actual,expected):
            ranges=actual.get("ranges",[])
            quotes=[note[a:b] for a,b in ranges if type(a) is int and type(b) is int and 0<=a<b<=len(note)]
            return (actual.get("state")==expected["state"] and actual.get("value")==expected["value"]
                    and all(any(q in s for s in quotes) for q in expected["evidence"]))
        def state_match(actual,expected):
            return actual.get("state")==expected["state"] and actual.get("value")==expected["value"]
        extraction=sum(match(r.get("extraction",{}).get(f,{}),ref["facts"][f]) for f in KEYS)
        certification=sum(state_match(r.get("facts",{}).get(f,{}),ref["facts"][f]) for f in KEYS)
        context=contextualize(note,r["facts"]) if r.get("status")=="evaluated" else {}
        context_correct=sum(bool(context.get(f,{}).get("context_valid")) and
                            match(context.get(f,{}),ref["facts"][f]) for f in KEYS)
        actual=r.get("decision",{}).get("status")
        details.append(dict(id=k,extraction_correct=extraction,certification_correct=certification,context_correct=context_correct,
                            expected=ref["decision"],actual=actual,decision_correct=actual==ref["decision"],
                            valid=r.get("status")=="evaluated" and r.get("api_attempts")==1 and r.get("usage") is not None))
    n=len(wanted)
    summary=dict(expected=n,completed=len(rows),fields_total=n*3,
        extraction_correct=sum(r["extraction_correct"] for r in details),
        certification_correct=sum(r["certification_correct"] for r in details),
        context_correct=sum(r["context_correct"] for r in details),
        decision_correct=sum(r["decision_correct"] for r in details),
        valid=sum(r["valid"] for r in details),api_attempts=report["api_attempts"],
        estimated_total_usd=str(sum((Decimal(r["usage"]["estimated_usd"]) for r in rows if r.get("usage")),Decimal(0))))
    summary["gate_pass"]=summary["extraction_correct"]==summary["certification_correct"]==n*3 and summary["decision_correct"]==summary["valid"]==summary["api_attempts"]==n
    summary["context_gate_pass"]=summary["context_correct"]==summary["certification_correct"]==n*3 and summary["decision_correct"]==summary["valid"]==summary["api_attempts"]==n
    return dict(summary=summary,cases=details)
def main():
    p=argparse.ArgumentParser()
    for k in ("input","output"):p.add_argument("--"+k,type=Path,required=True)
    a=p.parse_args();result=score(json.loads(a.input.read_text()));save(a.output,result)
    print("SUMMARY "+json.dumps(result["summary"]))
    return 0 if result["summary"]["gate_pass"] else 1
if __name__=="__main__":raise SystemExit(main())
