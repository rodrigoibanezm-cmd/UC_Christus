import unittest
from .checklist import fill, extract_field, ORDER, QUESTIONS, ControlledFailure
from .run import cohort, score, summarize, passed

class ChecklistTests(unittest.TestCase):
    def test_coverage_and_order(self):
        calls=[]
        def infer(prompt,payload,schema):
            calls.append(prompt)
            self.assertEqual(set(payload),{"note"})
            return {"value":None,"evidence":[]}
        result=fill("Nota ficticia",infer=infer)
        self.assertEqual(tuple(result),ORDER)
        self.assertEqual(len(calls),9)
        self.assertTrue(all(q.endswith(QUESTIONS[k]) for q,k in zip(calls,ORDER)))
        self.assertTrue(all(r.candidate.fact.value is None for r in result.values()))

    def test_metadata_not_question(self):
        def infer(prompt,payload,schema):
            self.assertFalse(prompt.endswith(QUESTIONS["sex"]))
            return {"value":None,"evidence":[]}
        result=fill("Nota ficticia",sex_metadata="2",infer=infer)
        self.assertEqual(result["sex"].candidate.fact.value,"2")
        self.assertEqual(result["sex"].reason,"metadata_n231")
        self.assertEqual(sum(r.calls for r in result.values()),8)

    def test_literal_and_semantic_review(self):
        note="Tiene 62 años."
        calls=[]
        def infer(prompt,payload,schema):
            calls.append(payload)
            if len(calls)==1:
                return {"value":62,"evidence":["62 años"]}
            self.assertEqual(payload,{"note":note,"value":62,"evidence":["62 años"]})
            return {"verdict":"confirmed"}
        r=extract_field(note,"age",infer)
        self.assertEqual(r.candidate.fact.value,62)
        self.assertEqual(r.calls,2)

    def test_review_rejects_wrong_variable_or_context(self):
        for verdict in ("unsupported","uncertain","unsafe"):
            outputs=iter([{"value":42,"evidence":["Creatinina 42"]},{"verdict":verdict}])
            r=extract_field("Creatinina 42","vfg",lambda *args:next(outputs))
            self.assertIsNone(r.candidate.fact.value)
            self.assertEqual(r.reason,verdict)

    def test_nonliteral_no_review(self):
        r=extract_field("Tiene 62 años","age",lambda *a:{"value":62,"evidence":["61 años"]})
        self.assertEqual(r.reason,"invalid_literal")
        self.assertEqual(r.calls,1)
        self.assertIsNone(r.candidate.fact.value)

    def test_bad_type_no_review(self):
        r=extract_field("Tiene 62 años","age",lambda *a:{"value":"62","evidence":["62 años"]})
        self.assertEqual(r.reason,"invalid_typed_fact")
        self.assertEqual(r.calls,1)

    def test_fail_closed_on_model_failure(self):
        def fail(*args):
            raise ControlledFailure("model_response_failure")
        r=extract_field("Tiene 62 años","age",fail)
        self.assertEqual(r.reason,"technical_failure")
        self.assertIsNone(r.candidate.fact.value)

    def test_reference_coverage(self):
        cases,gold=cohort()
        self.assertEqual(len(cases),6)
        self.assertEqual(sum(v is not None for c in gold.values() for v in c.values()),47)

    def test_score_blocks_leak_and_all_missing(self):
        def infer(prompt,payload,schema):
            if "value" in payload:
                return {"verdict":"confirmed"}
            if prompt.endswith(QUESTIONS["age"]):
                return {"value":62,"evidence":["Ficticio-007, 62 años"]}
            return {"value":None,"evidence":[]}
        case={"id":"test","raw":"Ficticio-007, 62 años","secrets":["Ficticio-007"]}
        readings=fill(case["raw"],infer=infer)
        row=score(case,{k:None for k in ORDER},readings)
        self.assertEqual(row["fields"]["age"]["final_secret_overlaps"],1)
        self.assertEqual(row["fields"]["age"]["evidence_offsets"],[])
        self.assertNotIn("Ficticio-007",str(row))
        self.assertFalse(passed(summarize([row],0)))

if __name__=="__main__":
    unittest.main()
