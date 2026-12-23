"""Operational integrated PostgreSQL smoke pass, no Gemini/API credentials."""
import json
from pathlib import Path
import tempfile
from unittest.mock import patch

from psycopg import connect
from evaluation.objective29.run import run_cases
from evaluation.objective28.test_run import FakeProvider
from .test_run import NOTES,PRE,reading
from .interpreter import IntegratedInterpreter


class Fake:
    attempts=0
    last_usage=None
    def infer(self,note):
        lookup={NOTES[k]["texto_clinico"]:k for k in PRE}
        key=lookup[note]
        self.attempts+=1
        self.last_usage={"estimated_usd":"0.00000000"}
        return reading(key)


def main():
    selected=[NOTES[k] for k in PRE]+[NOTES["EST01-050"]]
    fake=Fake()
    with tempfile.TemporaryDirectory() as tmp,connect(autocommit=True) as conn,patch(
            "evaluation.objective28.run.FixtureInterpreter",IntegratedInterpreter):
        path=Path(tmp)/"preflight.json"
        run_cases(conn,selected,fake,path,"preflight",code_start=850)
        rows=json.loads(path.read_text())["rows"]
        assert len(rows)==len(selected)
        for row in rows[:-1]:
            assert row["status"]=="evaluated",row.get("reason")
            assert row["actual"]==PRE[row["id"]][-1],row["id"]
            assert all(row[k] for k in ("p3_valid","persisted_valid","literal_valid","alert_valid"))
            assert row["api_attempts"]==1
            assert row["alert_created"]==(row["actual"]=="candidato")
        assert rows[-1]["actual"]=="entrada_invalida" and rows[-1]["api_attempts"]==0 and rows[-1]["p3_valid"]
        assert fake.attempts==len(PRE)
    print("objective34_integrated_fake_preflight_ok")


if __name__=="__main__":main()
