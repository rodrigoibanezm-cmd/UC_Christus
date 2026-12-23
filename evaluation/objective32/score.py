"""Offline temporal scoring. Independent original clinical labels are unmodified."""
import argparse
from collections import Counter
from decimal import Decimal
import hashlib
import json
from pathlib import Path

from evaluation.objective25.run import save
from evaluation.objective29.cohort import labels as old_labels, allowed_status
from uc_christus.temporal import FIELDS
from .run import HERE, selected, VERSION, MODEL

REFS = {
    "original50": ("original_temporal_labels.json", "4a12bb015be6857b25e94befd4087cb957822c9147ccbfb244f28674807cc2a4"),
    "border30": ("border_labels.json", "00773efc0473b181fdc5bbba0ea4abf1533781debff78e3a825c33e04e0dc330"),
}


def references(scope):
    name, sha = REFS[scope]
    raw = (HERE / name).read_bytes()
    if hashlib.sha256(raw).hexdigest() != sha:
        raise ValueError("reference_hash_mismatch")
    rows = json.loads(raw)
    notes = {r["id"]: r["texto_clinico"] for r in selected(scope)}
    if len(rows) != len(notes) or {r["id"] for r in rows} != set(notes):
        raise ValueError("invalid_reference_cohort")
    for r in rows:
        if set(r["fields"]) != set(FIELDS):
            raise ValueError("invalid_reference_fields")
        for fact in r["fields"].values():
            for expr in ([fact["expression"]] if "expression" in fact else fact.get("evidence", [])):
                if expr not in notes[r["id"]]:
                    raise ValueError("nonliteral_reference")
    return {r["id"]: r for r in rows}


def quote(note, span):
    if (type(span) is not list or len(span) != 2 or any(type(x) is not int for x in span)
            or not 0 <= span[0] < span[1] <= len(note)):
        return None
    return note[span[0]:span[1]]


def field_scores(note, expected, actual):
    # Separate extraction/literal evidence, backend normalization and temporal decision.
    state = actual.get("state")
    quotes = [quote(note, s) for s in actual.get("evidence", [])]
    literal = all(q is not None for q in quotes)
    expected_proposal = "observed" if expected["state"] in ("accepted", "invalid") else expected["state"]
    extraction = literal and actual.get("proposal_state") == expected_proposal
    if expected["state"] in ("accepted", "invalid"):
        expression_span = actual.get("expression_range")
        extraction = (extraction and len(quotes) == 1
                      and quote(note, expression_span) == expected["expression"]
                      and actual["evidence"][0][0] <= expression_span[0] < expression_span[1] <= actual["evidence"][0][1])
    elif expected["state"] == "conflicting":
        extraction = (extraction and len(quotes) >= 2
                      and any(expected["evidence"][0] in x and expected["evidence"][1] in y
                              for i, x in enumerate(quotes) for j, y in enumerate(quotes)
                              if i != j and x is not None and y is not None))
    elif expected["state"] == "missing":
        extraction = extraction and not quotes
    return dict(extraction=bool(extraction),
                normalization=state == expected["state"] and actual.get("interval") == expected["interval"],
                decision=actual.get("decision") == expected["decision"],
                literal=bool(literal and state in ("accepted", "missing", "invalid", "conflicting")))


def score(report):
    scope = report["scope"]
    cases = selected(scope)
    refs = references(scope)
    ids = [c["id"] for c in cases]
    rows = report["rows"]
    by = {r["id"]: r for r in rows}
    if (report["version"] != VERSION or report["model"] != MODEL or report["selected"] != ids
            or len(by) != len(rows) or not set(by) <= set(ids)
            or report["api_attempts"] != sum(r["api_attempts"] for r in rows)):
        raise ValueError("invalid_report")
    independent = old_labels() if scope == "original50" else {}
    details = []
    totals = Counter()
    costs = Decimal(0)
    for case in cases:
        key, note = case["id"], case["texto_clinico"]
        row = by.get(key, {})
        expected = refs[key]["fields"]
        checks = {}
        usage = row.get("usage")
        if usage is not None:
            costs += Decimal(usage["estimated_usd"])
        operational = (row.get("status") == "evaluated" and row.get("api_attempts") == 1 and usage is not None
                       if note else row.get("status") == "empty_blocked" and row.get("api_attempts") == 0)
        for field in FIELDS:
            actual = row.get("fields", {}).get(field, {})
            check = field_scores(note, expected[field], actual)
            for name, passed in check.items():
                totals[name] += int(passed)
            check.update(expected_state=expected[field]["state"], actual_state=actual.get("state"),
                         expected_interval=expected[field]["interval"], actual_interval=actual.get("interval"),
                         expected_decision=expected[field]["decision"], actual_decision=actual.get("decision"),
                         reason=actual.get("reason"))
            if independent:
                code = "diagnostico" if field == "diagnosis_date" else "otro_estudio"
                original = independent[key]["criterios"][code]["resultado"]
                check["original_clinical_label"] = original
                # The old clinical label covers more than dates, so this is diagnostic,
                # not part of the temporal gate.
                if expected[field]["state"] == "accepted":
                    check["dated_predicate_matches_original"] = actual.get("decision") in allowed_status(code, original)
            checks[field] = check
        details.append(dict(id=key, status=row.get("status", "not_executed"),
                            operational=bool(operational), fields=checks))
    summary = dict(expected=len(ids), completed=len(rows), fields_total=len(ids)*len(FIELDS),
                   extraction_correct=totals["extraction"], normalization_correct=totals["normalization"],
                   decision_correct=totals["decision"], literal_valid=totals["literal"],
                   operational_valid=sum(d["operational"] for d in details),
                   api_attempts=report["api_attempts"], measured_usage=sum(r.get("usage") is not None for r in rows),
                   estimated_total_usd=str(costs), seconds=report["seconds"])
    summary["gate_pass"] = (summary["completed"] == summary["operational_valid"] == len(ids)
        and all(totals[k] == summary["fields_total"] for k in ("extraction","normalization","decision","literal")))
    return dict(scope=scope, summary=summary, cases=details)


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--input", type=Path, required=True)
    p.add_argument("--output", type=Path, required=True)
    a = p.parse_args()
    scored = score(json.loads(a.input.read_text(encoding="utf-8")))
    save(a.output, scored)
    print("SUMMARY " + json.dumps(scored["summary"]))
    return 0 if scored["summary"]["gate_pass"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
