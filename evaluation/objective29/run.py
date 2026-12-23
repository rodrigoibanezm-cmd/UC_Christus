"""Run the unchanged operational inference path; score only after inference."""
import argparse
import json
import os
import tempfile
import traceback
from pathlib import Path
from time import monotonic
from uuid import uuid4

from evaluation.objective25.run import Gemini, _generation_body, save, ControlledFailure
from evaluation.objective28.run import pipeline, TENANT, SCIENTIST, AUDITOR
from uc_christus.fixture_privacy import digest, approved_objective29
from .cohort import inputs, NOTES_SHA


def request_body(text):
    if type(text) is not str or digest(text) not in approved_objective29():
        raise ControlledFailure("external_payload_blocked")
    return _generation_body(text)


class IndependentGemini(Gemini):
    request_body = staticmethod(request_body)


def run_cases(conn, selected, provider, output, scope, *, code_start=100):
    from uc_christus.local_evidence import LocalEvidenceStore
    from uc_christus.p2_service import publish_est01
    from uc_christus.access import ActorContext
    from uc_christus.auditor import AuditContext, query
    rows = []
    started = monotonic()
    replay_mode=getattr(provider,"inference_mode",None)=="replay"
    def report():
        result=dict(scope=scope, notes_sha256=NOTES_SHA, selected=[c["id"] for c in selected],
                    api_attempts=0 if replay_mode else provider.attempts, seconds=round(monotonic()-started,3),rows=rows)
        if replay_mode:result.update(replayed_proposals=provider.attempts,inference_mode="replay")
        save(output,result)
    report()
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        directory = root / "evidence"; directory.mkdir(mode=0o700)
        store = LocalEvidenceStore(directory)
        fallback = root / "incidents.jsonl"
        conn.execute("SET ROLE uc_runtime")
        study = publish_est01(conn, ActorContext(TENANT, SCIENTIST, uuid4(), "scientific"))
        for i, note in enumerate(selected, code_start):
            tick = monotonic()
            before = provider.attempts
            raw = note["texto_clinico"]
            # Labels never enter the operational path; absence of external metadata is explicit.
            source = dict(nota_id=f"NOTA-{i}", paciente_id=f"PAC-{i}",
                          tipo_identificador="7", sexo_biologico_codigo="99")
            case = dict(id=note["id"], raw=raw, criteria={}, expected_result=None, contact_removed=False)
            try:
                row = pipeline(conn, case, raw, source, study, store, fallback, provider)
                for key in ("expected", "criteria_correct"):
                    row.pop(key, None)
                if row["status"] == "bloqueado_privacidad":
                    # Only an explicit empty input is mapped to invalid input;
                    # other privacy blocks remain distinct and are not counted as success.
                    conn.execute("RESET ROLE"); conn.execute("SET ROLE uc_auditor")
                    try:
                        trace = query(conn, AuditContext(TENANT, AUDITOR), "get_run_trace",
                                      {"run_id": row["run_id"], "limit": 100})["data"]["events"]
                    finally:
                        conn.execute("RESET ROLE"); conn.execute("SET ROLE uc_runtime")
                    events = [e["event_type"] for e in trace]
                    row["p3_valid"] = ("recibido" in events and "bloqueado_privacidad" in events
                                       and events.index("recibido") < events.index("bloqueado_privacidad")
                                       and "p1_model_started" not in events)
                    row["actual"] = "entrada_invalida" if not raw else "bloqueado_privacidad"
                    row["journal_events"] = len(events)
            except Exception as exc:
                # Bounded code location only; never print exception text, SQL or note.
                sites = [(Path(f.filename).name, f.lineno) for f in traceback.extract_tb(exc.__traceback__) if "uc_christus" in f.filename or "evaluation" in f.filename][-4:]
                row = dict(id=note["id"], status="technical_failure", reason="pipeline_failed",
                           failure_type=type(exc).__name__, failure_sites=sites,
                           usage=provider.last_usage if provider.attempts > before else None)
            delta=provider.attempts-before
            if replay_mode:
                if row.get("status")=="evaluated" and row.get("replayed_proposals")!=delta:row["p3_valid"]=False
                row.update(api_attempts=0,replayed_proposals=delta)
            else:row["api_attempts"]=delta
            row.update(seconds=round(monotonic()-tick,3))
            rows.append(row)
            report()
            print(json.dumps(row), flush=True)
            # Continue after case-level failures to measure the entire cohort.
            if monotonic()-started > 570:
                break
    report()


def main():
    from psycopg import connect
    p = argparse.ArgumentParser()
    p.add_argument("--scope", choices=("one", "full"), default="one")
    p.add_argument("--output", type=Path, required=True)
    args = p.parse_args()
    rows = inputs()
    selected = rows[:1] if args.scope == "one" else rows
    with connect(autocommit=True) as conn:
        run_cases(conn, selected, IndependentGemini(os.environ.get("GEMINI_API_KEY")), args.output, args.scope)


if __name__ == "__main__":
    try:
        main()
    except Exception:
        raise SystemExit("objective29_technical_failure") from None
