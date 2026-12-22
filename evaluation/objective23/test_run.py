import unittest
from evaluation.objective23.run import score

class DiagnosticTest(unittest.TestCase):
    def setUp(self):
        self.case = dict(id="synthetic", raw="ABC ABC clinical", secrets=["ABC"], clinical=["clinical"])

    def result(self, *ranges):
        return {"entities": {"person": [{"text": self.case["raw"][a:b], "start": a, "end": b} for a,b in ranges]}}

    def test_no_detection(self):
        self.assertEqual(score(self.case, self.result())["missed"], 1)

    def test_repeated_secret_and_overlap(self):
        self.assertEqual(score(self.case, self.result((0,3)))["partially_masked"], 1)
        self.assertEqual(score(self.case, self.result((0,2),(1,3),(4,7)))["fully_masked"], 1)

    def test_clinical_loss(self):
        self.assertEqual(score(self.case, self.result((0,16)))["clinical_damaged"], 1)

    def test_clean_modified(self):
        self.case["secrets"] = []
        self.assertEqual(score(self.case, self.result((0,1)))["clean_modified"], 1)

    def test_invalid_offsets(self):
        with self.assertRaises(ValueError):
            score(self.case, self.result((-1,3)))
        with self.assertRaises(ValueError):
            score(self.case, {"entities":{"person":[{"start":0,"end":3,"text":"DEF"}]}})

    def test_missing_annotation(self):
        self.case["secrets"] = ["not present"]
        with self.assertRaises(ValueError):
            score(self.case, self.result())

if __name__ == "__main__":
    unittest.main()
