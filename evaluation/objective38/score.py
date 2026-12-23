"""Report clinical and operational gates separately for zero-network replay."""
import argparse,json
from pathlib import Path
from evaluation.objective25.run import save
from evaluation.objective29.cohort import labels
from evaluation.objective29.score import evaluate as evaluate_original
from evaluation.objective36.component import window
from uc_christus.p2 import load_protocol

def score(report):
    result=evaluate_original(report,labels())
    by={r["id"]:r for r in report["rows"]}
    expected_start,expected_end=window()
    expected_window=dict(status="window_answer",recent=False,start=expected_start,end=expected_end,
                         protocol_version=load_protocol().version)
    for d in result["cases"]:
        r=by.get(d["id"],{})
        if r.get("status")=="evaluated":
            count=r.get("fallback_attempts")
            valid=(type(count) is int and count in (0,1) and r.get("api_attempts")==0
                   and r.get("inference_mode")=="replay" and r.get("model_calls")==0
                   and r.get("replayed_proposals")==1+count and r.get("usage",{}).get("estimated_usd")=="0.00000000"
                   and all(r.get(k) is True for k in ("p3_valid","persisted_valid","literal_valid","alert_valid"))
                   and r.get("alert_created")== (r.get("actual")=="candidato"))
            if count==1:
                valid=valid and r.get("study_mechanism")=="semantic_window_answer" and r.get("persisted_window")==expected_window
            else:valid=valid and r.get("persisted_window") is None
        else:
            valid=r.get("status")=="bloqueado_privacidad" and r.get("actual")=="entrada_invalida" and r.get("p3_valid") is True and r.get("api_attempts")==0 and r.get("replayed_proposals")==0
        d["operational_valid"]=bool(valid)
    s=result["summary"]
    s.update(operational_valid=sum(r["operational_valid"] for r in result["cases"]),
             replayed_proposals=report.get("replayed_proposals"),
             fallback_attempts=sum(r.get("fallback_attempts",0) for r in report["rows"]),
             new_api_attempts=report["api_attempts"],historical_costs=report.get("historical_costs"))
    s["operational_gate_pass"]=(s["expected"]==s["completed"]==s["operational_valid"]==50
        and s["new_api_attempts"]==0 and s["replayed_proposals"]==50 and s["fallback_attempts"]==1)
    s["gate_pass"]=(s["operational_gate_pass"] and s["correct"]==s["expected"] and s["criteria_correct"]==s["criteria_total"]
                    and not s["false_candidates"] and not s["false_discards"])
    s["delivery_gate_pass"]=(s["operational_gate_pass"] and s["correct"]==41 and s["criteria_correct"]==304
                             and s["criteria_total"]==308 and not s["false_candidates"] and not s["false_discards"])
    return result

def main():
    p=argparse.ArgumentParser()
    for k in ("input","output"):p.add_argument("--"+k,type=Path,required=True)
    a=p.parse_args();result=score(json.loads(a.input.read_text()));save(a.output,result);print("SUMMARY "+json.dumps(result["summary"]))
    return 0 if result["summary"]["delivery_gate_pass"] else 1
if __name__=="__main__":raise SystemExit(main())
