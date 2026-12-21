"""Score only after inference; model receives neither labels nor patient IDs."""
import argparse
from collections import Counter
import csv
import json
from pathlib import Path
from time import monotonic
from .semantic import ControlledFailure, interpret

ROOT=Path(__file__).resolve().parents[2]
CRITERIA=("edad","diagnostico","hba1c","embarazo","renal","insulina","otro_estudio")

def original():
    with (ROOT/"data/original/notas_clinicas.csv").open(encoding="utf-8-sig",newline="") as f:
        notes={r["nota_id"]:r["texto"] for r in csv.DictReader(f)}
    with (ROOT/"data/original/etiquetas.csv").open(encoding="utf-8-sig",newline="") as f:
        return [{"id":r["nota_id"],"raw":notes[r["nota_id"]],"expected_result":r["resultado"],
                 "criteria":{k:{"status":r[k]} for k in CRITERIA}} for r in csv.DictReader(f)]

def run(mode, shard, shards):
    blind=json.loads((ROOT/"evaluation/objective13_blind/cases.json").read_text())
    cases=blind[::10] if mode=="smoke" else blind if mode=="blind" else original()
    cases=cases[shard::shards]
    rows=[]
    all_start=monotonic()
    for case in cases:
        start=monotonic()
        note=case["raw"]
        secrets=case.get("secrets",[])
        row={"id":case["id"],"expected":case["expected_result"],"annotated_secrets":len(secrets)}
        try:
            result=interpret(note)
            statuses={d.code:d.status for d in result.outcome.criteria}
            ranges=[(a,b) for f in result.facts.values() for a,b in f.ranges]
            quotes=[note[a:b] for a,b in ranges]
            secret_ranges=[(note.index(s),note.index(s)+len(s)) for s in secrets]
            # Inspect every materialized fact and citation, not just classification.
            projected=json.dumps([{"field":f.fact.field,"state":f.fact.state,
                "value":f.fact.value,"unit":f.fact.unit,
                "evidence":[note[a:b] for a,b in f.ranges]}
                for f in result.facts.values()],ensure_ascii=False)
            row.update(result=result.outcome.result,
                criteria={k:{"expected":case["criteria"][k]["status"],"actual":statuses[k]}
                          for k in CRITERIA},
                masked_residuals=sum(s in result.masked for s in secrets),
                projection_leaks=sum(s in projected or any(s in q for q in quotes) for s in secrets),
                projection_secret_overlaps=sum(any(a<d and b>c for a,b in ranges) for c,d in secret_ranges),
                masked_partial_residuals=sum(any(x!="█" for x in result.masked[c:d]) for c,d in secret_ranges),
                masked_clinical_losses=sum(s not in result.masked for s in case.get("clinical",[])),
                citations=len(quotes),nonliteral=sum(q not in note for q in quotes))
        except ControlledFailure as error:
            row.update(result="technical_failure",reason=str(error))
        row["seconds"]=round(monotonic()-start,1)
        rows.append(row)
        print(json.dumps(row,ensure_ascii=True),flush=True)
    counts=Counter((r["expected"],r["result"]) for r in rows)
    summary={"mode":mode,"shard":shard,"shards":shards,"n":len(rows),
        "correct":sum(r["expected"]==r["result"] for r in rows),
        "criteria_correct":sum(c["expected"]==c["actual"] for r in rows for c in r.get("criteria",{}).values()),
        "criteria_n":7*len(rows),"technical_failures":sum(r["result"]=="technical_failure" for r in rows),
        "false_discards":counts["candidato","no_candidato"],
        "false_candidates":sum(n for (e,a),n in counts.items() if e!="candidato" and a=="candidato"),
        "annotated_secrets":sum(r["annotated_secrets"] for r in rows),
        "secrets_evaluated":sum(r["annotated_secrets"] for r in rows if "projection_leaks" in r),
        "masked_residuals":sum(r.get("masked_residuals",0) for r in rows),
        "projection_leaks":sum(r.get("projection_leaks",0) for r in rows),
        "projection_secret_overlaps":sum(r.get("projection_secret_overlaps",0) for r in rows),
        "masked_partial_residuals":sum(r.get("masked_partial_residuals",0) for r in rows),
        "masked_clinical_losses":sum(r.get("masked_clinical_losses",0) for r in rows),
        "citations":sum(r.get("citations",0) for r in rows),
        "nonliteral":sum(r.get("nonliteral",0) for r in rows),
        "seconds":round(monotonic()-all_start,1),"paid_model_api_usd":0,
        "confusion":[{"expected":e,"actual":a,"n":n} for (e,a),n in sorted(counts.items())]}
    print("SUMMARY "+json.dumps(summary),flush=True)
    return summary,rows

if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("--mode",choices=("smoke","blind","original"),default="smoke")
    p.add_argument("--shard",type=int,default=0)
    p.add_argument("--shards",type=int,default=1)
    p.add_argument("--output",type=Path,required=True)
    a=p.parse_args()
    if not 0 <= a.shard < a.shards:
        p.error("invalid shard")
    summary,rows=run(a.mode,a.shard,a.shards)
    a.output.write_text(json.dumps({"summary":summary,"rows":rows},indent=2)+"\n")
    # Any unknown privacy result or false clinical discard prevents a green gate.
    if any(summary[k] for k in ("technical_failures","masked_residuals","projection_leaks","projection_secret_overlaps","false_discards","nonliteral")):
        raise SystemExit(1)
