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
