from copy import deepcopy
from dataclasses import replace
import unittest
import json
import tempfile
from pathlib import Path
from unittest.mock import patch

from evaluation.objective25.run import FIELDS,ControlledFailure
from evaluation.objective29.cohort import inputs
from evaluation.objective28.test_run import FakeProvider
from evaluation.objective31 import missing
from uc_christus.p2 import CertifiedFact, P2Error, evaluate, load_protocol
from .interpreter import IntegratedInterpreter,certify_fields
from .run import request_body,bounded,IntegratedGemini
from .replay import replay
from evaluation.objective29.cohort import NOTES_SHA

NOTES={n["id"]:n for n in inputs()}
# Fixed explicit mock for controlled operational preflight; not imported by
# inference nor used as a classifier or source of benchmark answers.
PRE = {
    "EST01-033":("2025-12-16","E11 diagnosticada el 2025-12-16","65","mL/min/1,73 m²","VFG 65 mL/min/1,73 m²","none_reported",None,"niega participación en estudios clínicos previos","candidato"),
    "EST01-026":("2025-12-17","E11 diagnosticada el 2025-12-17","65","mL/min/1,73 m²","VFG 65 mL/min/1,73 m²","none_reported",None,"niega participación en estudios clínicos previos","no_candidato"),
    "EST01-030":("hace 8 meses","E11 diagnosticada hace 8 meses","65","mL/min/1,73 m²","VFG 65 mL/min/1,73 m²","none_reported",None,"niega participación en estudios clínicos previos","no_candidato"),
    "EST01-047":("desde 2020","DM2 (E11) desde 2020","24",None,"TFGe (VFG) 24","none_reported",None,"niega participación en estudios clínicos previos","revisar"),
    "EST01-023":("2026-02-30","E11 desde 2026-02-30","-15",None,"VFG -15","none_reported",None,"niega participación en estudios clínicos previos","revisar"),
    "EST01-049":("desde 2020","DM2 (E11) desde 2020","65","mL/min/1,73 m²","VFG 65 mL/min/1,73 m²","dated","octubre de 2026","participó en ensayo clínico en octubre de 2026","no_candidato"),
    "EST01-029":("desde 2020","DM2 (E11) desde 2020","65","mL/min/1,73 m²","VFG 65 mL/min/1,73 m²","none_reported",None,"niega participación en estudios clínicos previos","candidato"),
}


def reading(key):
    dt,de,q,u,ve,status,exp,se,_=PRE[key]
    result={k:missing() for k in FIELDS}
    def add(k,v,e,qty=None,unit=None):
        result[k]=dict(state="accepted",value=v,evidence=[e],source_concept=k,
                       basis="direct",quantity=qty,unit=unit)
    add("age",62,"62 años");add("sex","1","sexo masculino (1)")
    add("diagnosis_type","E11",de)
    add("hba1c",8.4,"HbA1c 8,4%","8,4","%")
    add("insulin_current",False,"sin insulina actual")
    result["diagnosis_date"]=dict(state="observed",expression=dt,evidence=[de])
    result["vfg"]=dict(state="observed",measurements=[dict(quantity=q,unit=u)],evidence=[ve])
    result["other_study"]=dict(state="observed",status=status,expression=exp,evidence=[se])
    return result


def clinical(note,proposal):
    facts,diag=certify_fields(note,proposal)
    return evaluate(load_protocol(),tuple(CertifiedFact(f.field_code,f.state,f.value,f.unit) for f in facts)),diag


class IntegratedTests(unittest.TestCase):
    def test_real_fixture_mock_combined_contract(self):
        for key in PRE:
            note=NOTES[key]["texto_clinico"];proposal=reading(key)
            with self.subTest(id=key):
                self.assertTrue(bounded(proposal))
                fake=FakeProvider(proposal)
                facts,_=IntegratedInterpreter(fake).interpret(note)
                outcome=evaluate(load_protocol(),tuple(CertifiedFact(f.field_code,f.state,f.value,f.unit) for f in facts))
                self.assertEqual(outcome.result,PRE[key][-1])
                self.assertEqual(fake.attempts,1)
                self.assertEqual(tuple(f.field_code for f in facts),FIELDS)
                self.assertTrue(all(f.source=="llm_extraction" for f in facts))
    def test_interval_transport_and_threshold(self):
        p=reading("EST01-033");note=NOTES["EST01-033"]["texto_clinico"]
        facts,_=certify_fields(note,p);by={f.field_code:f for f in facts}
        self.assertEqual(by["diagnosis_date"].value,dict(precision="interval",start="2025-12-16",end="2025-12-16"))
        self.assertEqual(by["vfg"].value,65)
        certified=tuple(CertifiedFact(f.field_code,f.state,f.value,f.unit) for f in facts)
        for bad in ({"precision":"interval","start":"2025-12-17","end":"2025-12-16"},
                    {"precision":"interval","start":"2025-02-30","end":"2025-03-01"},
                    {"precision":"interval","start":"20251216","end":"2025-12-16"}):
            with self.assertRaises(P2Error):
                evaluate(load_protocol(),tuple(replace(f,value=bad) if f.field=="diagnosis_date" else f for f in certified))
    def test_study_status_preserves_uncertainty(self):
        note=NOTES["EST01-033"]["texto_clinico"]+" Participó en un ensayo en enero de 2025."
        p=reading("EST01-033")
        p["other_study"]=dict(state="observed",status="dated",expression="enero de 2025",evidence=["Participó en un ensayo en enero de 2025"])
        outcome,_=clinical(note,p)
        self.assertEqual(next(d.status for d in outcome.criteria if d.code=="otro_estudio"),"sin_info")
        p["other_study"]["status"]="ended"
        outcome,_=clinical(note,p)
        self.assertEqual(next(d.status for d in outcome.criteria if d.code=="otro_estudio"),"no_cumple")
    def test_rejection_isolation(self):
        p=reading("EST01-033");note=NOTES["EST01-033"]["texto_clinico"]
        p["vfg"]["measurements"][0]["quantity"]="5"
        p["age"]["value"]={"invalid":True}
        outcome,diag=clinical(note,p)
        self.assertEqual(outcome.result,"revisar")
        self.assertEqual(diag["vfg"]["state"],"rejected")
        self.assertEqual(diag["diagnosis_date"]["state"],"accepted")
        self.assertEqual(diag["age"]["state"],"missing")
        with self.assertRaises(ControlledFailure):certify_fields(note,{})
    def test_trace_preserves_proposal_and_replay(self):
        key="EST01-033";case=NOTES[key];p=reading(key)
        with tempfile.TemporaryDirectory() as tmp:
            trace_path=Path(tmp)/"trace.json"
            provider=IntegratedGemini("fake",[case],trace_path)
            def fake_infer(self,note):
                self.attempts+=1;self.last_usage={"estimated_usd":"0"}
                return deepcopy(p)
            with patch("evaluation.objective25.run.Gemini.infer",fake_infer):
                IntegratedInterpreter(provider).interpret(case["texto_clinico"])
            trace=json.loads(trace_path.read_text())
            self.assertEqual(trace["rows"][0]["proposal"],p)
            self.assertIn("certification",trace["rows"][0])
            self.assertEqual(trace_path.stat().st_mode & 0o777,0o600)
            report=dict(trace_run_id=trace["run_id"],notes_sha256=NOTES_SHA,selected=[key],api_attempts=1)
            result=replay(report,trace)
            self.assertEqual(result["summary"]["new_api_attempts"],0)
            self.assertEqual(result["rows"][0]["actual"],"candidato")
            trace["rows"][0]["proposal"]["age"]["value"]=99
            with self.assertRaisesRegex(ValueError,"trace_proposal_mismatch"):replay(report,trace)

    def test_request_bounds(self):
        note=NOTES["EST01-033"]["texto_clinico"]
        body=request_body(note)
        self.assertEqual(set(body["generationConfig"]["responseJsonSchema"]["properties"]),set(FIELDS))
        self.assertEqual(body["contents"][0]["parts"][0]["text"],note)
        self.assertNotIn("resultado_esperado",str(body))
        with self.assertRaises(ControlledFailure):request_body(note+" ")
        self.assertFalse(bounded({"extra":"unapproved"}))


if __name__=="__main__":unittest.main()
