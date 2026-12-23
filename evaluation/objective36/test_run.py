import json,tempfile,unittest
from pathlib import Path
from evaluation.objective25.run import ControlledFailure
from evaluation.objective29.cohort import labels,inputs
from .component import targets,selected,request_body,window,certify
from .run import run
from .score import score
from .replay import replay

class Fake:
    attempts=0
    last_usage=None
    def __init__(self,q):self.q=q
    def infer(self,note):
        self.attempts+=1;self.last_usage={"estimated_usd":"0"};return self.q

class TestTargeted(unittest.TestCase):
    def test_closed_manifest(self):
        self.assertEqual(len(targets()),2)
        self.assertEqual(window(),("2026-06-16","2026-12-16"))
        excluded=next(r["texto_clinico"] for r in inputs() if r["id"] not in {t["id"] for t in targets()})
        with self.assertRaises(ControlledFailure):request_body(excluded)
        with self.assertRaises(ControlledFailure):request_body("arbitrary")
        b=request_body(selected("rejected")["texto_clinico"])
        self.assertEqual(set(b["generationConfig"]["responseJsonSchema"]["properties"]),{"participacion_reciente","evidence"})
        self.assertNotIn("EST01-",json.dumps(b))
    def test_contract_rejections(self):
        note=selected("rejected")["texto_clinico"]
        for p in ({"participacion_reciente":1,"evidence":[]},{"participacion_reciente":False,"evidence":[]},
                  {"participacion_reciente":True,"evidence":["fabricated"]},{"participacion_reciente":None,"evidence":["fabricated"]}):
            self.assertFalse(certify(note,p)["valid"])
        self.assertEqual(certify(note,{"participacion_reciente":None,"evidence":[]})["decision"],"sin_info")
    def test_both_scopes_simulated_and_replay(self):
        refs=labels()
        for scope,v in (("rejected",False),("boundary",True)):
            c=selected(scope);q={"participacion_reciente":v,"evidence":[refs[c["id"]]["criterios"]["otro_estudio"]["evidencia_literal"]]}
            with tempfile.TemporaryDirectory() as tmp:
                p=Path(tmp);result=run(scope,Fake(q),p/"out.json",p/"trace.json");s=score(result)
                self.assertTrue(s["gate_pass"])
                self.assertEqual(s["reference_disagreement"],scope=="boundary")
                self.assertEqual(s["independent_match"],scope=="rejected")
                trace=json.loads((p/"trace.json").read_text())
                self.assertEqual(replay(result,trace)["new_api_attempts"],0)
                trace["proposal"]["participacion_reciente"]=None
                with self.assertRaises(ValueError):replay(result,trace)
