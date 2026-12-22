import unittest
from evaluation.objective31 import certify_fields, missing, FIELDS, ControlledFailure

class IsolationTests(unittest.TestCase):
    def test_bad_abstention(self):
        output = {k: missing() for k in FIELDS}
        output["age"]["value"] = 55
        facts = certify_fields("Paciente de 55 años", output)
        self.assertEqual(tuple(f.field_code for f in facts), FIELDS)
        self.assertTrue(all(f.state == "missing" and f.value is None and not f.evidence for f in facts))
    def test_bad_schema(self):
        with self.assertRaises(ControlledFailure):
            certify_fields("Paciente", {})
