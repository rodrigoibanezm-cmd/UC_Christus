"""Aggregate partial diagnostic reports; missing/duplicate notes are failures."""
import argparse
import json
from pathlib import Path
from .run import VERSION, load_cases, summarize, save


def aggregate(reports, scope):
    expected = load_cases()
    if scope == "one":
        expected = expected[:1]
    ids = {c["id"] for c in expected}
    rows, seen = [], set()
    invalid = 0
    for report in reports:
        if report.get("version") != VERSION or report.get("scope") != scope:
            invalid += 1
            continue
        for row in report["rows"]:
            if row["id"] not in ids or row["id"] in seen:
                invalid += 1
                continue
            seen.add(row["id"])
            rows.append(row)
    result = summarize(rows, len(expected))
    result["invalid_rows_or_reports"] = invalid
    result["missing_cases"] = len(ids-seen)
    result["gate_pass"] = result["gate_pass"] and invalid == 0
    return result


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--scope", choices=("one", "full"), required=True)
    p.add_argument("--directory", type=Path, required=True)
    p.add_argument("--output", type=Path, required=True)
    a = p.parse_args()
    reports = [json.loads(f.read_text()) for f in a.directory.glob("**/objective24-results.json")]
    result = aggregate(reports, a.scope)
    save(a.output, result)
    print(json.dumps(result), flush=True)
    return 0 if result["gate_pass"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
