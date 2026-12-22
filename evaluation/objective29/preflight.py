"""New fixture admission and empty-input handling with zero network calls."""
import json
import tempfile
from pathlib import Path

from psycopg import connect
from evaluation.objective25.run import FIELDS
from evaluation.objective28.test_run import FakeProvider
from .cohort import inputs
from .run import run_cases


def main():
    cohort = inputs()
    selected = [cohort[0], next(n for n in cohort if not n["texto_clinico"])]
    fake = FakeProvider({k: dict(state="missing", value=None, evidence=[], source_concept="unknown",
                                basis="uncertain", quantity=None, unit=None) for k in FIELDS})
    with tempfile.TemporaryDirectory() as tmp, connect(autocommit=True) as conn:
        path = Path(tmp) / "results.json"
        run_cases(conn, selected, fake, path, "preflight", code_start=800)
        first, empty = json.loads(path.read_text())["rows"]
        assert first["status"] == "evaluated" and first["actual"] == "revisar"
        assert all(first[k] for k in ("p3_valid", "persisted_valid", "literal_valid", "alert_valid"))
        assert empty["status"] == "bloqueado_privacidad" and empty["actual"] == "entrada_invalida"
        assert empty["p3_valid"] and empty["api_attempts"] == 0 and fake.attempts == 1
    print("objective29_fake_preflight_ok")


if __name__ == "__main__":
    try:
        main()
    except Exception:
        raise SystemExit("objective29_fake_preflight_failed") from None
