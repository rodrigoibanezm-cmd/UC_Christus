import unittest
from evaluation.objective26.run import diagnostic, spans, score, summarize, masked_text
from evaluation.objective14.semantic import ControlledFailure
from evaluation.objective24.run import load_cases, COHORT_SHA
from evaluation.objective26.run import VERSION
from evaluation.objective26.aggregate import aggregate


class RedactionTests(unittest.TestCase):
    def test_mask_preserves_other_text(self):
        note="Nombre: Persona Inventada. HbA1c 8,4%."
        covered,uncertain=spans(note,{"redact":["Nombre: Persona Inventada"],"uncertain":False})
        safe=masked_text(note,covered)
        self.assertFalse(uncertain)
        self.assertEqual(len(safe),len(note))
        self.assertEqual(safe[25:],note[25:])
        self.assertNotIn("Persona Inventada",safe)
    def test_invalid_spans(self):
        for response in ({"redact":["invented"],"uncertain":False},
                         {"redact":["a","a"],"uncertain":False},
                         {"redact":["a"],"uncertain":0},
                         {"redact":["a"],"uncertain":False}, {"redact":[]},
                         {"redact":[3],"uncertain":False}):
            with self.assertRaises(ControlledFailure):
                spans("a a",response)
    def test_labels_not_in_model(self):
        case=load_cases()[0]
        def infer(system,payload,schema):
            self.assertEqual(payload,{"note":case["raw"]})
            return {"redact":[],"uncertain":False}
        covered,uncertain=diagnostic(case["raw"],infer)
        self.assertEqual(covered,set())
        row=score(case,covered,uncertain)
        self.assertGreater(row["missed"],0)
        self.assertFalse(summarize([row],1)["gate_pass"])
    def test_clean_scope(self):
        case=next(c for c in load_cases() if not c["secrets"])
        row=score(case,set(),False)
        self.assertTrue(summarize([row],1)["gate_pass"])
        self.assertFalse(summarize([score(case,{0},False)],1)["gate_pass"])
    def test_review_is_blocking(self):
        case=next(c for c in load_cases() if not c["secrets"])
        self.assertFalse(summarize([score(case,set(),True)],1)["gate_pass"])
    def test_clinical_damage(self):
        case=load_cases()[0]
        row=score(case,set(range(len(case["raw"]))),False)
        self.assertEqual(row["fully_masked"],row["secrets"])
        self.assertGreater(row["clinical_damaged"],0)
        self.assertGreater(row["references_damaged"],0)
        self.assertFalse(summarize([row],1)["gate_pass"])
    def test_aggregate_rejects_duplicate_and_missing(self):
        c=load_cases()[0]
        row=score(c,set(),False)
        report=dict(shard=0,scope="one",version=VERSION,cohort_sha256=COHORT_SHA,external_api_calls=0,rows=[row])
        self.assertFalse(aggregate([],"one")["summary"]["gate_pass"])
        with self.assertRaises(ControlledFailure):
            aggregate([report,report],"one")
    def test_partial_incomplete(self):
        case=load_cases()[0]
        self.assertFalse(summarize([score(case,set(),False)],2)["gate_pass"])


if __name__=="__main__":
    unittest.main()
