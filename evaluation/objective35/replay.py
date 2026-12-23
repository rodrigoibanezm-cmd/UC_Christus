"""Replay exact O34 trace; only pregnancy, no access to API or database."""
import argparse,json
from pathlib import Path
from evaluation.objective34.replay import replay as original_replay
from evaluation.objective29.cohort import inputs, labels, allowed_status
from evaluation.objective25.run import save
from .component import KEYS,evaluate
from evaluation.objective32.trace import fingerprint
from evaluation.objective34.interpreter import SYSTEM,SCHEMA,PROMPT_VERSION

def replay(report,trace):
    if (trace.get("prompt")!=PROMPT_VERSION or trace.get("prompt_sha256")!=fingerprint(SYSTEM)
            or trace.get("schema_sha256")!=fingerprint(SCHEMA)):
        raise ValueError("historical_prompt_mismatch")
    baseline=original_replay(report,trace)
    notes={r["id"]:r["texto_clinico"] for r in inputs()}
    refs=labels(); entries={r["id"]:r for r in trace["rows"]}
    rows=[]
    for r in baseline["rows"]:
        k=r["id"]; ref=refs[k]; e=entries.get(k,{})
        row=dict(id=k,comparable=ref["resultado_esperado"]!="entrada_invalida",
                 expected=list(allowed_status("embarazo",ref["criterios"]["embarazo"]["resultado"])),
                 before=r.get("criteria",{}).get("embarazo"),after=None)
        if e.get("state")=="captured":
            q=evaluate(notes[k],{f:e["proposal"][f] for f in KEYS})
            row.update(after=q["decision"]["status"],reason=q["decision"]["reason"],
                       certification={f:v["state"] for f,v in q["facts"].items()})
        rows.append(row)
    comparable=[r for r in rows if r["comparable"]]
    return dict(source_run_id=trace["run_id"],source_commit=trace.get("source_commit"),rows=rows,
                summary=dict(selected=len(rows),replayed=sum(r["after"] is not None for r in rows),
                  comparable=len(comparable),before_correct=sum(r["before"] in r["expected"] for r in comparable),
                  after_correct=sum(r["after"] in r["expected"] for r in comparable),new_api_attempts=0))

def main():
    p=argparse.ArgumentParser()
    for k in ("input","trace","output"):p.add_argument("--"+k,type=Path,required=True)
    a=p.parse_args()
    if a.output.resolve() in (a.input.resolve(),a.trace.resolve()):p.error("distinct output")
    result=replay(json.loads(a.input.read_text()),json.loads(a.trace.read_text()))
    save(a.output,result);print("REPLAY "+json.dumps(result["summary"]))
if __name__=="__main__":main()
