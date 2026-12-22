import unittest
from .checklist import fill, ORDER, ControlledFailure
from .run import passed

class BatchTests(unittest.TestCase):
    def test_one_question_then_one_batch(self):
        calls=[]
        events=[]
        def infer(prompt,payload,schema):
            calls.append(payload)
            if "proposals" in payload:
                self.assertEqual(set(payload["proposals"]),{"age","sex"})
                return {"age":"confirmed","sex":"uncertain"}
            self.assertEqual(set(payload),{"note","question"})
            if len(calls)==1:
                return {"value":42,"evidence":["42 años"]}
            if len(calls)==2:
                return {"value":"2","evidence":["Mujer"]}
            return {"value":None,"evidence":[]}
        rows,verify=fill("Mujer de 42 años",infer=infer,progress=events.append)
        self.assertEqual(tuple(rows),ORDER)
        self.assertEqual(len(calls),10)
        self.assertEqual(verify["calls"],1)
        self.assertEqual(rows["age"].candidate.fact.value,42)
        self.assertIsNone(rows["sex"].candidate.fact.value)
        self.assertEqual(rows["sex"].reason,"uncertain")
        self.assertEqual(len(events),11)
        self.assertNotIn("Mujer",str(events))

    def test_empty_no_verification(self):
        calls=[]
        def infer(*a):
            calls.append(a)
            return {"value":None,"evidence":[]}
        rows,verify=fill("Nota",infer=infer)
        self.assertEqual(len(calls),9)
        self.assertEqual(verify["calls"],0)
        self.assertTrue(all(r.reason=="missing" for r in rows.values()))

    def test_invalid_batch_fails_closed(self):
        for result in ({}, {"age":"confirmed","extra":"confirmed"}, {"age":"invented"}):
            i=0
            def infer(prompt,payload,schema):
                nonlocal i
                i+=1
                if i==1: return {"value":42,"evidence":["42 años"]}
                if "proposals" in payload: return result
                return {"value":None,"evidence":[]}
            rows,_=fill("42 años",infer=infer)
            self.assertIsNone(rows["age"].candidate.fact.value)
            self.assertEqual(rows["age"].reason,"invalid_verdict")

    def test_timeout_failure_fails_closed(self):
        i=0
        def infer(prompt,payload,schema):
            nonlocal i
            i+=1
            if i==1: return {"value":42,"evidence":["42 años"]}
            if "proposals" in payload: raise ControlledFailure("model_response_failure")
            return {"value":None,"evidence":[]}
        rows,_=fill("42 años",infer=infer)
        self.assertEqual(rows["age"].reason,"technical_failure")
        self.assertIsNone(rows["age"].candidate.fact.value)

    def test_gate(self):
        s=dict(notes=1,fields=9,correct=9,calls=10,seconds=100,wrong_accepted=0,
               technical_failures=0,nonliteral=0,final_secret_overlaps=0,projection_leaks=0)
        self.assertTrue(passed(s))
        for key,value in (("correct",8),("calls",11),("seconds",685),("projection_leaks",1)):
            self.assertFalse(passed(dict(s,**{key:value})))
