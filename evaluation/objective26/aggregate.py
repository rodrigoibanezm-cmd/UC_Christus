"""Require complete, non-duplicated coverage of the frozen cohort."""
import argparse
import json
from pathlib import Path
from evaluation.objective26.run import summarize, load_cases, COHORT_SHA, VERSION, save
from evaluation.objective14.semantic import ControlledFailure


def aggregate(reports, scope):
    cases=load_cases()
    selected=cases[:1] if scope=="one" else cases
    expected={c["id"] for c in selected}
    shards=set()
    rows={}
    for report in reports:
        shard=report["shard"]
        if (report["scope"]!=scope or report["version"]!=VERSION
                or report["cohort_sha256"]!=COHORT_SHA or report["external_api_calls"]!=0
                or type(shard) is not int or not 0<=shard<(1 if scope=="one" else 8)
                or shard in shards):
            raise ControlledFailure("invalid_shard")
        shards.add(shard)
        allowed={c["id"] for c in (cases[:1] if scope=="one" else cases[shard*5:(shard+1)*5])}
        for row in report["rows"]:
            if row["id"] in rows or row["id"] not in allowed:
                raise ControlledFailure("duplicate_or_wrong_case")
            rows[row["id"]]=row
    summary=summarize(list(rows.values()),len(expected))
    summary["missing_cases"]=len(expected-set(rows))
    summary["expected_shards"]=1 if scope=="one" else 8
    summary["completed_shards"]=len(shards)
    summary["gate_pass"]=summary["gate_pass"] and len(shards)==summary["expected_shards"]
    return {"scope":scope,"version":VERSION,"cohort_sha256":COHORT_SHA,
            "summary":summary,"rows":list(rows.values()),"external_api_calls":0}


def main():
    p=argparse.ArgumentParser()
    p.add_argument("--scope",choices=("one","full"),required=True)
    p.add_argument("--directory",type=Path,required=True)
    p.add_argument("--output",type=Path,required=True)
    a=p.parse_args()
    try:
        reports=[json.loads(f.read_text()) for f in sorted(a.directory.rglob("objective26-results.json"))]
        result=aggregate(reports,a.scope)
    except Exception:
        result={"summary":{"gate_pass":False,"reason":"invalid_aggregate"}}
    save(a.output,result)
    print("AGGREGATE "+json.dumps(result["summary"]),flush=True)
    return 0 if result["summary"]["gate_pass"] else 1


if __name__=="__main__":
    raise SystemExit(main())
