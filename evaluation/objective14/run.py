"""Score only after inference; model receives neither labels nor patient IDs."""
import argparse
from collections import Counter
import csv
import json
from pathlib import Path
from time import monotonic
from .semantic import ControlledFailure, interpret, VERSION

ROOT=Path(__file__).resolve().parents[2]
CRITERIA=("edad","diagnostico","hba1c","embarazo","renal","insulina","otro_estudio")

def original():
    with (ROOT/"data/original/notas_clinicas.csv").open(encoding="utf-8-sig",newline="") as f:
        notes={r["nota_id"]:r["texto"] for r in csv.DictReader(f)}
    with (ROOT/"data/original/etiquetas.csv").open(encoding="utf-8-sig",newline="") as f:
        return [{"id":r["nota_id"],"raw":notes[r["nota_id"]],"expected_result":r["resultado"],
                 "criteria":{k:{"status":r[k]} for k in CRITERIA}} for r in csv.DictReader(f)]

def run(mode, shard, shards, enable_sos=False):
    blind=json.loads((ROOT/"evaluation/objective13_blind/cases.json").read_text())
    version,engine=VERSION,interpret
    if mode=="focus":
        from .semantic_v4 import VERSION as focused_version, interpret as focused_engine
        version,engine=focused_version,focused_engine
        targets={"EST01-IB-007":"otro_estudio","EST01-IB-032":"renal"}
        cases=[dict(c,focus=targets[c["id"]]) for c in blind if c["id"] in targets]
        cases+=json.loads((ROOT/"evaluation/objective14/focus_cases.json").read_text())
    else:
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
            result=engine(note,enable_sos=enable_sos)
            statuses={d.code:d.status for d in result.outcome.criteria}
            decision_reasons={d.code:d.reason for d in result.outcome.criteria}
            ranges=[(a,b) for f in result.facts.values() for a,b in f.ranges]
            quotes=[note[a:b] for a,b in ranges]
            secret_ranges=[(note.index(s),note.index(s)+len(s)) for s in secrets]
            proposed_ranges=[(a,b) for rr in result.proposed.values() for a,b in rr]
            authorized_ranges=[(a,b) for rr in result.authorized.values() for a,b in rr]
            clinical_ranges=[(note.index(s),note.index(s)+len(s)) for s in case.get("clinical",[])]
            def overlaps(target, source):
                return sum(any(a<d and b>c for a,b in source) for c,d in target)
            # Inspect every materialized fact and citation, not just classification.
            projected=json.dumps([{"field":f.fact.field,"state":f.fact.state,
                "value":f.fact.value,"unit":f.fact.unit,
                "evidence":[note[a:b] for a,b in f.ranges]}
                for f in result.facts.values()],ensure_ascii=False)
            row.update(result=result.outcome.result,
                criteria={k:{"expected":case["criteria"][k]["status"],"actual":statuses[k],"reason":decision_reasons[k]}
                          for k in CRITERIA},
                model_version=version, field_stages=result.reasons, sos=result.sos,
                proposed_fields=len(result.proposed),authorized_fields=len(result.authorized),
                certified_fields=sum(f.fact.state=="accepted" for f in result.facts.values()),
                proposed_secret_overlaps=overlaps(secret_ranges,proposed_ranges),
                p1_input_secret_overlaps=overlaps(secret_ranges,authorized_ranges),
                clinical_fragments=len(clinical_ranges),
                clinical_fragments_without_authorized_overlap=len(clinical_ranges)-overlaps(clinical_ranges,authorized_ranges),
                projection_leaks=sum(s in projected or any(s in q for q in quotes) for s in secrets),
                projection_secret_overlaps=sum(any(a<d and b>c for a,b in ranges) for c,d in secret_ranges),
                citations=len(quotes),nonliteral=sum(q not in note for q in quotes))
        except ControlledFailure as error:
            row.update(result="technical_failure",reason=str(error))
            if hasattr(error,"sos"):
                row["sos"]=error.sos
        if "focus" in case:
            row["focus"]=case["focus"]
            row["focus_correct"]=row.get("criteria",{}).get(case["focus"],{}).get("actual")==case["criteria"][case["focus"]]["status"]
        row["seconds"]=round(monotonic()-start,1)
        rows.append(row)
        print(json.dumps(row,ensure_ascii=True),flush=True)
    counts=Counter((r["expected"],r["result"]) for r in rows)
    summary={"model_version":version,"sos_enabled":enable_sos,"mode":mode,"shard":shard,"shards":shards,"n":len(rows),
        "correct":sum(r["expected"]==r["result"] for r in rows),
        "criteria_correct":sum(c["expected"]==c["actual"] for r in rows for c in r.get("criteria",{}).values()),
        "criteria_n":7*len(rows),"technical_failures":sum(r["result"]=="technical_failure" for r in rows),
        "false_discards":counts["candidato","no_candidato"],
        "false_candidates":sum(n for (e,a),n in counts.items() if e!="candidato" and a=="candidato"),
        "annotated_secrets":sum(r["annotated_secrets"] for r in rows),
        "secrets_evaluated":sum(r["annotated_secrets"] for r in rows if "projection_leaks" in r),
        "proposed_fields":sum(r.get("proposed_fields",0) for r in rows),
        "authorized_fields":sum(r.get("authorized_fields",0) for r in rows),
        "certified_fields":sum(r.get("certified_fields",0) for r in rows),
        "field_stages":dict(Counter(reason for r in rows for reason in r.get("field_stages",{}).values())),
        "proposed_secret_overlaps":sum(r.get("proposed_secret_overlaps",0) for r in rows),
        "p1_input_secret_overlaps":sum(r.get("p1_input_secret_overlaps",0) for r in rows),
        "clinical_fragments":sum(r.get("clinical_fragments",0) for r in rows),
        "clinical_fragments_without_authorized_overlap":sum(r.get("clinical_fragments_without_authorized_overlap",0) for r in rows),
        "projection_leaks":sum(r.get("projection_leaks",0) for r in rows),
        "projection_secret_overlaps":sum(r.get("projection_secret_overlaps",0) for r in rows),
        "citations":sum(r.get("citations",0) for r in rows),
        "nonliteral":sum(r.get("nonliteral",0) for r in rows),
        "sos_activated":sum(r.get("sos",{}).get("activated",False) for r in rows),
        "sos_reasons":dict(Counter(v["why"] for r in rows for v in r.get("sos",{}).get("concepts",{}).values())),
        "sos_resolved":sum(v["state"]=="accepted" for r in rows for v in r.get("sos",{}).get("after",{}).values()),
        "sos_seconds":round(sum(r.get("sos",{}).get("seconds",0) for r in rows),1),
        "seconds":round(monotonic()-all_start,1),"paid_model_api_usd":0,
        "confusion":[{"expected":e,"actual":a,"n":n} for (e,a),n in sorted(counts.items())]}
    if mode=="focus":
        summary["focus_n"]=len(rows)
        summary["focus_correct"]=sum(r["focus_correct"] for r in rows)
    print("SUMMARY "+json.dumps(summary),flush=True)
    return summary,rows

if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("--mode",choices=("smoke","blind","original","focus"),default="smoke")
    p.add_argument("--shard",type=int,default=0)
    p.add_argument("--shards",type=int,default=1)
    p.add_argument("--output",type=Path,required=True)
    p.add_argument("--sos",action="store_true",help="Explicit experimental opt-in")
    a=p.parse_args()
    if not 0 <= a.shard < a.shards:
        p.error("invalid shard")
    summary,rows=run(a.mode,a.shard,a.shards,a.sos)
    a.output.write_text(json.dumps({"summary":summary,"rows":rows},indent=2)+"\n")
    # Any unknown privacy result or false clinical discard prevents a green gate.
    if any(summary[k] for k in ("technical_failures","p1_input_secret_overlaps","projection_leaks","projection_secret_overlaps","false_discards","false_candidates","nonliteral")):
        raise SystemExit(1)
    if a.mode=="focus" and (summary["focus_correct"]!=summary["focus_n"] or summary["focus_n"]!=6):
        print("focused_semantic_gate_failed")
        raise SystemExit(1)
    if a.mode=="smoke" and a.shards==1 and (summary["correct"]<2 or summary["criteria_correct"]<=7 or summary["certified_fields"]==0):
        print("clinical_coverage_gate_failed")
        raise SystemExit(1)
