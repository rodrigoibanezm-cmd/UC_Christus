"""Full synthetic operational benchmark with one model call, temporary trace."""
import argparse
from copy import deepcopy
import json
import os
from pathlib import Path
from unittest.mock import patch
from uuid import uuid4

from evaluation.objective25.run import Gemini,MODEL,_generation_body,save,ControlledFailure
from evaluation.objective29.cohort import inputs,NOTES_SHA
from evaluation.objective29.run import run_cases
from evaluation.objective32.trace import bounded as bounded_date,fingerprint,save_private
from evaluation.objective33.run import bounded as bounded_vfg
from uc_christus.fixture_privacy import digest,approved_objective29
from .interpreter import IntegratedInterpreter,SCHEMA,SYSTEM,FIELDS,LEGACY,PROMPT_VERSION

TRACE_VERSION="objective34-trace-v1"


def request_body(note):
    if type(note) is not str or digest(note) not in approved_objective29():
        raise ControlledFailure("external_payload_blocked")
    body=_generation_body(note)
    body["systemInstruction"]["parts"][0]["text"]=SYSTEM
    body["generationConfig"]["responseJsonSchema"]=deepcopy(SCHEMA)
    return body


def bounded(proposal):
    if type(proposal) is not dict or not set(proposal)<=set(FIELDS):
        return False
    for field,item in proposal.items():
        if field=="vfg":
            if not bounded_vfg({"vfg":item}):return False
        elif field in ("diagnosis_date","other_study"):
            if type(item) is not dict:return False
            base=dict(item)
            if field=="other_study":
                status=base.pop("status",None)
                if status is not None and (type(status) is not str or len(status)>60):return False
            if not bounded_date({"diagnosis_date":base}):return False
        elif field in LEGACY:
            if type(item) is not dict or not set(item)<={"state","value","evidence","source_concept","basis","quantity","unit"}:return False
            for key,value in item.items():
                if key=="evidence":
                    if type(value) is not list or len(value)>4 or any(type(q) is not str or len(q)>600 for q in value):return False
                elif value is not None and type(value) not in (str,int,float,bool):return False
                elif type(value) is str and len(value)>600:return False
    return True


class IntegratedGemini(Gemini):
    request_body=staticmethod(request_body)
    def __init__(self,key,selected,trace_path):
        super().__init__(key)
        self.path=trace_path
        self.ids={digest(c["texto_clinico"]):c["id"] for c in selected if c["texto_clinico"]}
        self.trace=dict(version=TRACE_VERSION,run_id=uuid4().hex,model=MODEL,prompt=PROMPT_VERSION,
                        prompt_sha256=fingerprint(SYSTEM),schema_sha256=fingerprint(SCHEMA),
                        notes_sha256=NOTES_SHA,source_commit=os.environ.get("GITHUB_SHA"),
                        selected=[c["id"] for c in selected],rows=[])
        save_private(self.path,self.trace)
    def infer(self,note):
        h=digest(note)
        if h not in self.ids or h not in approved_objective29():
            raise ControlledFailure("external_payload_blocked")
        entry=dict(id=self.ids[h],note_sha256=h,state="provider_failure")
        try:
            response=super().infer(note)
        except ControlledFailure:
            self.trace["rows"].append(entry);save_private(self.path,self.trace);raise
        if bounded(response):
            entry.update(state="captured",proposal=response,proposal_sha256=fingerprint(response))
        else:entry["state"]="unsafe_shape_omitted"
        self.trace["rows"].append(entry);save_private(self.path,self.trace)
        return response
    def record_validation(self,note,diagnostics):
        entry=self.trace["rows"][-1]
        if entry["note_sha256"]!=digest(note):raise ControlledFailure("trace_note_mismatch")
        entry["certification"]=diagnostics
        save_private(self.path,self.trace)


def main():
    from psycopg import connect
    p=argparse.ArgumentParser()
    p.add_argument("--scope",choices=("one","full"),required=True)
    p.add_argument("--output",type=Path,required=True);p.add_argument("--trace",type=Path,required=True)
    a=p.parse_args()
    if a.output.resolve()==a.trace.resolve():p.error("separate trace required")
    cases=inputs();selected=cases[:1] if a.scope=="one" else cases
    provider=IntegratedGemini(os.environ.get("GEMINI_API_KEY"),selected,a.trace)
    try:
        with connect(autocommit=True) as conn,patch("evaluation.objective28.run.FixtureInterpreter",IntegratedInterpreter):
            run_cases(conn,selected,provider,a.output,a.scope,code_start=100)
    finally:
        if a.output.exists():
            data=json.loads(a.output.read_text())
            data.update(trace_run_id=provider.trace["run_id"],prompt=PROMPT_VERSION)
            save(a.output,data)
    return 0 if len(data["rows"])==len(selected) else 1


if __name__=="__main__":raise SystemExit(main())
