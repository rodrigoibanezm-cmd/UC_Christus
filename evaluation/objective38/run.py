"""Run consolidated real P1/P2/P3 over authenticated historical proposals, no API."""
import argparse,json,os
from pathlib import Path
from unittest.mock import patch
from evaluation.objective25.run import ControlledFailure,save
from evaluation.objective29.cohort import inputs
from evaluation.objective29.run import run_cases
from evaluation.objective34.replay import replay as verify_primary
from evaluation.objective36.replay import replay as verify_fallback
from evaluation.objective36.component import selected,certify
from uc_christus.fixture_privacy import approved_objective29,digest
from .interpreter import ConsolidatedInterpreter

class RecordedProvider:
    inference_mode="replay"
    def __init__(self,report,trace,secondary_report,secondary_trace):
        # Validate historical traces, not their correctness as a selection filter.
        verify_primary(report,trace)
        verify_fallback(secondary_report,secondary_trace)
        case=selected(secondary_report["scope"])
        if case["scope"]!="rejected":raise ValueError("fallback_trace_wrong_scope")
        checked=certify(case["texto_clinico"],secondary_trace["proposal"])
        if checked!=secondary_report["result"] or checked!=secondary_trace["certification"]:
            raise ValueError("fallback_trace_result_mismatch")
        self.primary={r["note_sha256"]:r["proposal"] for r in trace["rows"] if r["state"]=="captured"}
        self.secondary={secondary_trace["note_sha256"]:secondary_trace["proposal"]}
        if set(self.primary)!=approved_objective29():
            raise ValueError("incomplete_primary_trace")
        self.attempts=0
        self.last_usage=None
        self.historical_costs={"primary":sum_cost(report["rows"]),"fallback":secondary_report["usage"]["estimated_usd"]}
    def infer(self,note):
        h=digest(note)
        if h not in self.primary:raise ControlledFailure("primary_not_recorded")
        self.attempts+=1
        self.last_usage={"estimated_usd":"0.00000000","mode":"replay"}
        return self.primary[h]
    def infer_fallback(self,note):
        h=digest(note)
        self.attempts+=1
        if h not in self.secondary:raise ControlledFailure("fallback_not_recorded")
        return self.secondary[h]

def sum_cost(rows):
    from decimal import Decimal
    return str(sum((Decimal(r["usage"]["estimated_usd"]) for r in rows if r.get("usage")),Decimal(0)))

def main():
    from psycopg import connect
    p=argparse.ArgumentParser()
    for k in ("input","trace","fallback-input","fallback-trace","output"):
        p.add_argument("--"+k,type=Path,required=True)
    a=p.parse_args()
    paths=(a.input,a.trace,a.fallback_input,a.fallback_trace)
    if a.output.resolve() in {p.resolve() for p in paths}:p.error("distinct output required")
    provider=RecordedProvider(*(json.loads(p.read_text()) for p in paths))
    with connect(autocommit=True) as conn,patch("evaluation.objective28.run.FixtureInterpreter",ConsolidatedInterpreter):
        run_cases(conn,inputs(),provider,a.output,"full",code_start=100)
    report=json.loads(a.output.read_text())
    report.update(historical_costs=provider.historical_costs,inference_mode="replay")
    save(a.output,report)
if __name__=="__main__":main()
