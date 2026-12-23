"""Re-evaluate the saved structured proposals offline; never call Gemini."""
import argparse
from copy import deepcopy
import json
from pathlib import Path

from evaluation.objective25.run import save
from uc_christus.fixture_privacy import digest
from uc_christus.p2 import load_protocol
from uc_christus.temporal import evaluate
from .run import selected, MODEL, VERSION
from .trace import TRACE_VERSION, bounded, fingerprint
from .score import score


def replay(report, trace):
    protocol = load_protocol()
    if (trace.get("version") != TRACE_VERSION or report.get("version") != VERSION
            or report.get("model") != MODEL
            or any(trace.get(k) != report.get(k) for k in ("run_id", "model", "scope", "reference"))
            or not report.get("run_id") or report["reference"] != protocol.reference.isoformat()
            or trace.get("protocol_version") != protocol.version):
        raise ValueError("trace_report_mismatch")
    notes = {r["id"]:r["texto_clinico"] for r in selected(report["scope"])}
    entries = trace["rows"]
    by = {r["id"]:r for r in entries}
    if len(by) != len(entries) or not set(by) <= set(notes):
        raise ValueError("invalid_trace_ids")
    for key, entry in by.items():
        if entry["note_sha256"] != digest(notes[key]):
            raise ValueError("trace_note_mismatch")
        if entry["state"] == "captured" and (
                not bounded(entry["proposal"]) or entry["proposal_sha256"] != fingerprint(entry["proposal"])):
            raise ValueError("trace_proposal_mismatch")
    new = deepcopy(report)
    replayed = 0
    for row in new["rows"]:
        if row["id"] not in by:
            raise ValueError("trace_row_missing")
        entry = by[row["id"]]
        if entry["state"] != "captured":
            continue
        row.update(status="technical_failure", fields={}, reason="contract_failure")
        try:
            row.update(status="evaluated", fields=evaluate(notes[row["id"]], entry["proposal"], protocol))
            row.pop("reason", None)
        except (ValueError, TypeError, KeyError):
            pass
        replayed += 1
    new["replay"] = {"replayed_rows": replayed, "new_api_attempts": 0,
                     "historical_api_attempts": report["api_attempts"],
                     "historical_cost_preserved": True,
                     "unreplayed_rows": len(new["rows"]) - replayed}
    return new


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--input", type=Path, required=True)
    p.add_argument("--trace", type=Path, required=True)
    p.add_argument("--output", type=Path, required=True)
    args = p.parse_args()
    if args.output.resolve() in (args.input.resolve(), args.trace.resolve()):
        p.error("output must not overwrite replay inputs")
    report = replay(json.loads(args.input.read_text()), json.loads(args.trace.read_text()))
    result = score(report)
    result["replay"] = report["replay"]
    save(args.output, result)
    print("REPLAY (zero new calls): " + json.dumps(result["replay"]))
    print("SUMMARY (original inference cost): " + json.dumps(result["summary"]))
    return 0 if result["summary"]["gate_pass"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
