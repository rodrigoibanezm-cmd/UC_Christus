"""Offline evaluator. Never imported by the inference runner."""
import argparse
import json
from collections import Counter
from decimal import Decimal
from pathlib import Path

from evaluation.objective25.run import save
from .cohort import labels, allowed_status, OUTCOMES, LABELS_SHA, NOTES_SHA


def evaluate(report, refs):
    rows = report["rows"]
    selected = report["selected"]
    if (report["notes_sha256"] != NOTES_SHA or len(set(selected)) != len(selected)
            or not set(selected) <= set(refs) or len({r["id"] for r in rows}) != len(rows)
            or not {r["id"] for r in rows} <= set(selected)):
        raise ValueError("invalid_run_report")
    by = {r["id"]: r for r in rows}
    matrix = {x: Counter() for x in OUTCOMES}
    details = []
    for key in selected:
        ref = refs[key]
        row = by.get(key, {})
        expected = ref["resultado_esperado"]
        actual = row.get("actual", row.get("status", "not_executed"))
        matrix[expected][actual] += 1
        # Invalid whole entries have no evaluable clinical criteria.
        comparable = expected != "entrada_invalida"
        expected_status = {k: allowed_status(k, v["resultado"]) for k, v in ref["criterios"].items()}
        criteria = row.get("criteria", {})
        errors = [k for k, allowed in expected_status.items() if criteria.get(k) not in allowed] if comparable else []
        operational = (row.get("p3_valid") is True and
                       ((row.get("status") == "evaluated" and row.get("api_attempts") == 1
                         and row.get("usage") is not None
                         and all(row.get(k) is True for k in ("literal_valid", "persisted_valid", "alert_valid"))
                         and row.get("alert_created") == (actual == "candidato"))
                        or (actual == "entrada_invalida" and row.get("api_attempts") == 0)))
        details.append(dict(id=key, category=ref["categoria"], expected=expected, actual=actual,
                            criteria_total=7 if comparable else 0, criteria_correct=7-len(errors) if comparable else 0,
                            criteria_errors=errors, operational_valid=operational))
    summary = dict(expected=len(selected), completed=len(rows),
                   correct=sum(d["actual"] == d["expected"] for d in details),
                   criteria_total=sum(d["criteria_total"] for d in details),
                   criteria_correct=sum(d["criteria_correct"] for d in details),
                   false_candidates=sum(d["actual"] == "candidato" and d["expected"] != "candidato" for d in details),
                   false_discards=sum(d["actual"] == "no_candidato" and d["expected"] == "candidato" for d in details),
                   operational_valid=sum(d["operational_valid"] for d in details),
                   api_attempts=report["api_attempts"], seconds=report["seconds"],
                   estimated_total_usd=str(sum((Decimal(r["usage"]["estimated_usd"]) for r in rows if r.get("usage")), Decimal(0))),
                   matrix={k: dict(v) for k,v in matrix.items()})
    summary["gate_pass"] = (summary["correct"] == summary["completed"] == summary["operational_valid"] == len(selected)
                            and summary["criteria_correct"] == summary["criteria_total"]
                            and not summary["false_candidates"] and not summary["false_discards"])
    return dict(scope=report["scope"], labels_sha256=LABELS_SHA, summary=summary, cases=details)


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--input", type=Path, required=True)
    p.add_argument("--output", type=Path, required=True)
    args = p.parse_args()
    data = evaluate(json.loads(args.input.read_text()), labels())
    save(args.output, data)
    print("SUMMARY " + json.dumps(data["summary"]))
    return 0 if data["summary"]["gate_pass"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
