import json
import unittest
from .run import diagnostic, CASE_ID, ControlledFailure, SYSTEM, FIRST_SCHEMA

CASE={"id":CASE_ID,"secrets":[],"raw":"Nota ficticia",
      "criteria":{"otro_estudio":{"evidence":["Nota ficticia"]}}}

class DiagnosticTests(unittest.TestCase):
    def test_actual_error_then_followup(self):
        first={"value":None,"evidence":[],"foundation":"no_evidence"}
        calls=[]
        def infer(system,payload,schema,**kwargs):
            calls.append((system,payload,schema,kwargs))
            if len(calls)==1:
                self.assertEqual(payload["note"],CASE["raw"])
                self.assertEqual(set(payload),{"note","question"})
                self.assertEqual(schema,FIRST_SCHEMA)
                self.assertEqual(system,SYSTEM)
                return first
            history=kwargs["history"]
            self.assertEqual(json.loads(history[1]["content"]),first)
            self.assertEqual(json.loads(history[0]["content"]),calls[0][1])
            self.assertEqual(payload["correct_answer"]["value"],{"status":"none_reported"})
            return {"diagnosis":"Negación omitida","proposed_question":"Pregunta alternativa"}
        result=diagnostic(CASE,infer)
        self.assertEqual(len(calls),2)
        self.assertEqual(result["first_response"],first)
        self.assertEqual(result["status"],"diagnostic_only")

    def test_correct_first_not_forced_to_fail(self):
        result=diagnostic(CASE,lambda *a:{"value":{"status":"none_reported"},
                                          "evidence":["Nota ficticia"],"foundation":"explicit_negation"})
        self.assertEqual(result["status"],"first_correct")
        self.assertEqual(result["calls"],1)

    def test_sensitive_fixture_refused(self):
        with self.assertRaises(ControlledFailure):
            diagnostic(dict(CASE,secrets=["dato"]),lambda *a:self.fail("no call"))
