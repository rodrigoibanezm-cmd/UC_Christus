"""Compare protocol/temporal reference and independent clinical label separately."""
import argparse,json
from pathlib import Path
from evaluation.objective25.run import MODEL,save
from evaluation.objective29.cohort import labels,allowed_status
from evaluation.objective32.score import references
from .component import selected,window

def score(report):
    c=selected(report["scope"]);key=c["id"];note=c["texto_clinico"]
    if report.get("id")!=key or report.get("model")!=MODEL or report.get("window")!=list(window()):
        raise ValueError("invalid_report")
    temporal=references("original50")[key]["fields"]["other_study_date"]["decision"]
    label=labels()[key]["criterios"]["otro_estudio"]
    allowed=allowed_status("otro_estudio",label["resultado"])
    r=report.get("result",{});ranges=r.get("ranges",[])
    spans_valid=all(type(v) is list and len(v)==2 and all(type(x) is int for x in v)
                    and 0<=v[0]<v[1]<=len(note) for v in ranges)
    quotes=[note[a:b] for a,b in ranges] if spans_valid else []
    exact=bool(label["evidencia_literal"] and any(label["evidencia_literal"] in q for q in quotes))
    actual=r.get("decision")
    valid=(report.get("status")=="evaluated" and r.get("valid") is True and spans_valid
           and report.get("api_attempts")==1 and report.get("usage") is not None)
    return dict(id=key,scope=report["scope"],historical_decision=c["historical_decision"],
                expected_temporal=temporal,expected_independent=list(allowed),actual=actual,
                reference_disagreement=temporal not in allowed,contract_valid=valid,
                reference_context_covered=exact,temporal_match=actual==temporal,
                independent_match=actual in allowed,api_attempts=report.get("api_attempts"),
                estimated_usd=report["usage"]["estimated_usd"] if report.get("usage") else None,
                gate_pass=valid and exact and actual==temporal)

def main():
    p=argparse.ArgumentParser()
    for k in ("input","output"):p.add_argument("--"+k,type=Path,required=True)
    a=p.parse_args();result=score(json.loads(a.input.read_text()));save(a.output,result)
    print("SUMMARY "+json.dumps(result))
    return 0 if result["gate_pass"] else 1
if __name__=="__main__":raise SystemExit(main())
