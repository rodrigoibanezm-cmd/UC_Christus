import unittest
from evaluation.objective24.run import (
    FIELDS, VERSION, ControlledFailure, project, score, summarize, load_cases,
)

def proposal(**kw):
    return {k: kw.get(k, []) for k in FIELDS}


class TestPrivacyOnly(unittest.TestCase):
    def setUp(self):
        self.case = {"raw": "Paciente ABC. Sin insulina. Edad 50.", "secrets": ["ABC"],
                     "clinical": ["Sin insulina.", "Edad 50."],
                     "criteria": {"insulina": {"evidence": ["Sin insulina."]},
                                  "edad": {"evidence": ["Edad 50."]}}}

    def simulate(self, first, second):
        outputs = iter([first, second])
        return project(self.case["raw"], lambda *args: next(outputs))

    def test_review_preserves_safe_but_discards_identity(self):
        first, final = self.simulate(
            proposal(insulin_current=["Paciente ABC. Sin insulina."], age=["Edad 50."]),
            proposal(age=["Edad 50."]))
        initial, end = score(self.case, first), score(self.case, final)
        self.assertEqual(initial["secrets"]["full"], 1)
        self.assertEqual(end["secrets"]["missing"], 1)
        self.assertEqual(end["clinical"]["missing"], 1)
        self.assertFalse(summarize([{"status":"evaluated", "proposed":initial,"reviewed":end}], 1)["gate_pass"])

    def test_pass(self):
        first, end = self.simulate(proposal(insulin_current=["Sin insulina."], age=["Edad 50."]),
                                   proposal(insulin_current=["Sin insulina."], age=["Edad 50."]))
        self.assertTrue(summarize([{"status":"evaluated", "proposed":score(self.case, first),
                                   "reviewed":score(self.case, end)}], 1)["gate_pass"])

    def test_review_cannot_add_or_reassign(self):
        for proposed, kept in [(proposal(), proposal(age=["Edad 50."])),
                               (proposal(age=["Edad 50."]), proposal(sex=["Edad 50."]))]:
            with self.assertRaises(ControlledFailure):
                self.simulate(proposed, kept)

    def test_invalid_schema_or_nonliteral(self):
        for invalid in [{}, dict(proposal(), extra=[]), proposal(age=["Edad 51"])]:
            with self.assertRaises(ControlledFailure):
                self.simulate(invalid, proposal())

    def test_partial_secret_detected(self):
        first, kept = self.simulate(proposal(age=["AB"]), proposal(age=["AB"]))
        self.assertEqual(score(self.case, kept)["secrets"]["partial"], 1)

    def test_missing_is_not_success(self):
        self.assertFalse(summarize([], 1)["gate_pass"])
        self.assertFalse(summarize([{"status":"technical_failure"}], 1)["gate_pass"])

    def test_frozen_cohort(self):
        self.assertEqual(len(load_cases()), 40)

    def test_aggregate_rejects_duplicate_and_incomplete(self):
        from evaluation.objective24.aggregate import aggregate
        first, end = self.simulate(proposal(insulin_current=["Sin insulina."], age=["Edad 50."]),
                                   proposal(insulin_current=["Sin insulina."], age=["Edad 50."]))
        row = {"id": load_cases()[0]["id"], "status":"evaluated",
               "proposed":score(self.case, first), "reviewed":score(self.case, end)}
        report = {"version": VERSION, "scope": "one", "rows":[row]}
        self.assertTrue(aggregate([report], "one")["gate_pass"])
        self.assertFalse(aggregate([report,report], "one")["gate_pass"])
        self.assertFalse(aggregate([], "one")["gate_pass"])


if __name__ == "__main__":
    unittest.main()
