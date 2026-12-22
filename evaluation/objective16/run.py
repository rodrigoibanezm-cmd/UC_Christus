"""One previously measured case; bounded timing and sanitized progress."""
import argparse
import json
from pathlib import Path
from time import monotonic
from evaluation.objective15.run import cohort, score, summarize
from .checklist import fill, VERSION

PRIOR_SECONDS = 684.486

def passed(s):
    return (s["notes"]==1 and s["fields"]==9 and s["correct"]==9
            and s["calls"]<=10 and s["seconds"]<PRIOR_SECONDS
            and not any(s[k] for k in ("wrong_accepted","technical_failures",
                                       "nonliteral","final_secret_overlaps","projection_leaks")))

def main():
    p=argparse.ArgumentParser()
    p.add_argument("--output",type=Path,required=True)
    args=p.parse_args()
    cases,gold=cohort()
    # Select the first completed case from the previous run for timed comparison.
    case=cases[0]
    events=[]
    def progress(event):
        events.append(event)
        print(json.dumps(event),flush=True)
        args.output.write_text(json.dumps({"version":VERSION,"status":"partial","events":events},indent=2)+"\n")
    start=monotonic()
    readings,verification=fill(case["raw"],progress=progress)
    row=score(case,gold[case["id"]],readings)
    summary=summarize([row],monotonic()-start)
    summary.update(version=VERSION,verification=verification,
                   extraction_seconds=round(sum(r.seconds for r in readings.values()),3),
                   previous_inference_seconds=PRIOR_SECONDS)
    summary["calls"]+=verification["calls"]
    args.output.write_text(json.dumps({"summary":summary,"rows":[row],"events":events},indent=2)+"\n")
    print("SUMMARY "+json.dumps(summary),flush=True)
    if not passed(summary):
        raise SystemExit(1)

if __name__=="__main__":
    main()
