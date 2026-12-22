import unittest
from .run import diagnostic, CASE_ID, ControlledFailure

class DiagnosticTests(unittest.TestCase):
    def test_only_one_call_and_prior_answer(self):
        c={"id":CASE_ID,"secrets":[],"raw":"Nota inventada X","clinical":["Nota inventada X"],
           "criteria":{"otro_estudio":{"evidence":["Nota inventada X"]}}}
        calls=[]
        def infer(system,payload,schema):
            calls.append(payload)
            self.assertIsNone(payload["prior_answer"]["value"])
            self.assertEqual(payload["reference"]["value"],{"status":"none_reported"})
            return {"diagnosis":"Confusión entre negación y ausencia de datos.",
                    "proposed_question":"Identifica el estado de participación documentado."}
        self.assertIn("diagnosis",diagnostic(c,infer))
        self.assertEqual(len(calls),1)
    def test_source_not_exported(self):
        c={"id":CASE_ID,"secrets":[],"raw":"Nota inventada X","clinical":["Nota inventada X"],
           "criteria":{"otro_estudio":{"evidence":["Nota inventada X"]}}}
        with self.assertRaises(ControlledFailure):
            diagnostic(c,lambda *a:{"diagnosis":"Nota inventada X","proposed_question":"Pregunta"})
    def test_sensitive_fixture_refused(self):
        with self.assertRaises(ControlledFailure):
            diagnostic({"id":CASE_ID,"secrets":["dato"]},lambda *a:self.fail("no call"))
