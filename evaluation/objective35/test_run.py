import json,tempfile,unittest
from pathlib import Path
from evaluation.objective25.run import ControlledFailure
from .cohort import borders,labels
from .component import KEYS,evaluate
from .run import run,request_body
from .score import score

def proposal(ref):
    return {k:dict(**v,source_concept=k,basis="direct",quantity=None,unit=None) for k,v in ref["facts"].items()}

class Fake:
    attempts=0
    last_usage=None
    def infer(self,note):
        k=next(r["id"] for r in borders() if r["texto_clinico"]==note)
        self.attempts+=1;self.last_usage={"estimated_usd":"0"}
        return proposal(labels()[k])

class TestPregnancy(unittest.TestCase):
    def test_gold_cases(self):
        refs=labels()
        for r in borders():
            with self.subTest(id=r["id"]):
                result=evaluate(r["texto_clinico"],proposal(refs[r["id"]]))
                self.assertEqual(result["decision"]["status"],refs[r["id"]]["decision"])
                for k,v in result["facts"].items():
                    self.assertEqual((v["state"],v["value"]),(refs[r["id"]]["facts"][k]["state"],refs[r["id"]]["facts"][k]["value"]))
    def test_negative_age(self):
        r=borders()[17];q=proposal(labels()[r["id"]]);q["age"].update(state="accepted",value=53,evidence=["edad -53 años"])
        self.assertEqual(evaluate(r["texto_clinico"],q)["facts"]["age"]["state"],"missing")
    def test_privacy_schema(self):
        with self.assertRaises(ControlledFailure):request_body("unapproved")
        b=request_body(borders()[0]["texto_clinico"])
        self.assertEqual(set(b["generationConfig"]["responseJsonSchema"]["properties"]),set(KEYS))
        self.assertNotIn("PREG-B01",json.dumps(b))
    def test_full_simulation(self):
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp);result=run("border30",Fake(),p/"out.json",p/"trace.json")
            self.assertTrue(score(result)["summary"]["gate_pass"])
            self.assertEqual(result["api_attempts"],30)
    def test_frozen_replay_summary(self):
        p=Path(__file__).parent/"replay-51220831966.json"
        s=json.loads(p.read_text())["summary"]
        self.assertEqual((s["before_correct"],s["after_correct"],s["comparable"],s["new_api_attempts"]),(41,44,44,0))

class TestContextReplay(unittest.TestCase):
    def test_context_does_not_replace_anchor(self):
        from .context import contextualize,MAX_CONTEXT
        from .cohort import borders,labels
        for r in borders():
            p=proposal(labels()[r["id"]])
            f=evaluate(r["texto_clinico"],p)["facts"]
            result=contextualize(r["texto_clinico"],f)
            for key,c in result.items():
                self.assertTrue(c["context_valid"])
                self.assertEqual(c["state"],f[key]["state"])
                self.assertEqual(c["value"],f[key]["value"])
                if c["state"]=="missing":
                    self.assertEqual(c["ranges"],[])
                else:
                    self.assertEqual(c["anchor_ranges"],f[key]["ranges"])
                    for a,b in c["anchor_ranges"]:
                        self.assertTrue(any(x<=a<b<=y and y-x<=MAX_CONTEXT for x,y in c["ranges"]))
    def test_context_rejects_unapproved_and_overlong(self):
        from unittest.mock import patch
        from .context import contextualize
        r=borders()[0];f=evaluate(r["texto_clinico"],proposal(labels()[r["id"]]))["facts"]
        with self.assertRaises(ValueError):contextualize("una nota arbitraria",f)
        # Even if an experimental test admits a long note, context won't include it.
        note=r["texto_clinico"].replace(".", ";")+" x"*200
        with patch("evaluation.objective35.context.borders",return_value=[{"texto_clinico":note}]):
            result=contextualize(note,f)
            self.assertFalse(result["age"]["context_valid"])
            self.assertEqual(result["age"]["ranges"],[])
    def test_offline_replay_and_tampering(self):
        from copy import deepcopy
        from .replay_border import replay
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp)
            r=run("border30",Fake(),p/"out.json",p/"trace.json")
            t=json.loads((p/"trace.json").read_text())
            result=replay(r,t)
            self.assertEqual(result["summary"]["context_correct"],90)
            self.assertEqual(result["new_api_attempts"],0)
            tampered=deepcopy(t);tampered["rows"][0]["proposal"]["age"]["value"]=75
            with self.assertRaises(ValueError):replay(r,tampered)
            tampered=deepcopy(r);tampered["rows"][0]["decision"]["status"]="no_aplica"
            with self.assertRaises(ValueError):replay(tampered,t)
    def test_real_replay_preserves_raw_gate(self):
        p=Path(__file__).parent/"context-replay-51223657992.json"
        result=json.loads(p.read_text())
        s=result["summary"]
        self.assertEqual((s["extraction_correct"],s["certification_correct"],s["context_correct"],s["decision_correct"]),(83,90,90,30))
        self.assertFalse(s["gate_pass"])
        self.assertTrue(s["context_gate_pass"])
        self.assertEqual(result["new_api_attempts"],0)
