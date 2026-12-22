"""Offline instrumentation of the unchanged P1 service for O29 failures."""
import argparse
import json
import os
import sys
from pathlib import Path
from psycopg import connect
from evaluation.objective29.cohort import inputs
from evaluation.objective29.run import run_cases, IndependentGemini

FAILED = (1, 2, 4, 7, 13, 18, 23, 24, 47)

def trace(frame, event, arg):
    if event == "exception" and frame.f_code.co_name == "certify" and frame.f_globals.get("__name__") == "uc_christus.p1_service":
        kind, exc, tb = arg
        sites = []
        while tb:
            f = tb.tb_frame
            module = f.f_globals.get("__name__", "")
            if module.startswith(("uc_christus.", "evaluation.")):
                sites.append([module, tb.tb_lineno])
            tb = tb.tb_next
        # Never emit exception messages, locals, SQL, notes or payloads.
        print("P1_DIAGNOSTIC " + json.dumps({"type": kind.__name__, "sites": sites}), flush=True)
    return trace

def main():
    p = argparse.ArgumentParser()
    p.add_argument("--scope", choices=("one", "full"), required=True)
    p.add_argument("--output", type=Path, required=True)
    a = p.parse_args()
    ids = {f"EST01-{n:03d}" for n in (FAILED[:1] if a.scope == "one" else FAILED)}
    selected = [row for row in inputs() if row["id"] in ids]
    assert len(selected) == len(ids)
    with connect(autocommit=True) as conn:
        sys.settrace(trace)
        try:
            run_cases(conn, selected, IndependentGemini(os.environ["GEMINI_API_KEY"]), a.output, a.scope)
        finally:
            sys.settrace(None)

if __name__ == "__main__":
    try:
        main()
    except Exception:
        raise SystemExit("objective30_technical_failure") from None
