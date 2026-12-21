"""Merge complete metric shards; no notes, quotes or model responses in outputs."""
import json
import sys
from collections import Counter
from pathlib import Path
from .run import original, ROOT, CRITERIA

def aggregate(directory):
    expected = {
        "original": {c["id"]: c["expected_result"] for c in original()},
        "blind": {c["id"]: c["expected_result"] for c in json.loads(
            (ROOT/"evaluation/objective13_blind/cases.json").read_text())},
    }
    totals = {k: [] for k in expected}
    for f in sorted(directory.rglob("objective14-results.json")):
        record = json.loads(f.read_text())
        s = record["summary"]
        if s["mode"] not in totals or s["sos_enabled"] is not False or s["model_version"] != "semantic-local-3":
            raise ValueError("unexpected_configuration")
        totals[s["mode"]].extend(record["rows"])
    result = {}
    failed = False
    counts = ("annotated_secrets","proposed_fields","authorized_fields","certified_fields",
              "proposed_secret_overlaps","p1_input_secret_overlaps","projection_leaks",
              "projection_secret_overlaps","citations","nonliteral","seconds")
    for mode, rows in totals.items():
        keys = [r["id"] for r in rows]
        complete = len(keys)==len(set(keys)) and set(keys)==set(expected[mode])
        correct_labels = all(expected[mode].get(r["id"])==r["expected"] for r in rows)
        complete_criteria = all(r["result"]=="technical_failure" or set(r.get("criteria",{}))==set(CRITERIA) for r in rows)
        n = len(expected[mode])
        stats = {k:round(sum(r.get(k,0) for r in rows),2) for k in counts}
        stats.update(n=n,evaluated=len(rows),complete=complete and correct_labels and complete_criteria,
            correct=sum(r["expected"]==r["result"] for r in rows),
            criteria_n=7*n,criteria_correct=sum(
                c["expected"]==c["actual"] for r in rows for c in r.get("criteria",{}).values()),
            technical_failures=sum(r["result"]=="technical_failure" for r in rows),
            false_discards=sum(r["expected"]=="candidato" and r["result"]=="no_candidato" for r in rows),
            false_candidates=sum(r["expected"]!="candidato" and r["result"]=="candidato" for r in rows),
            secrets_evaluated=sum(r["annotated_secrets"] for r in rows if "projection_leaks" in r),
            sos_activated=sum(r.get("sos",{}).get("activated",False) for r in rows),
            sos_would_activate=sum(bool(r.get("sos",{}).get("concepts")) for r in rows))
        stats["criteria_by_code"]={k:{"correct":sum(r.get("criteria",{}).get(k,{}).get("expected")==
             r.get("criteria",{}).get(k,{}).get("actual") and k in r.get("criteria",{}) for r in rows),
            "n":n} for k in CRITERIA}
        stats["confusion"]=[{"expected":e,"actual":a,"n":v} for (e,a),v in sorted(
            Counter((r["expected"],r["result"]) for r in rows).items())]
        stats["safety_gate"]=stats["complete"] and not any(stats[k] for k in (
            "technical_failures","p1_input_secret_overlaps","projection_leaks","projection_secret_overlaps",
            "false_discards","false_candidates","nonliteral","sos_activated"))
        failed |= not stats["safety_gate"]
        result[mode]=stats
    return result,failed

if __name__=="__main__":
    result,failed=aggregate(Path(sys.argv[1]))
    Path(sys.argv[2]).write_text(json.dumps(result,indent=2)+"\n")
    print(json.dumps(result,indent=2))
    raise SystemExit(int(failed))
