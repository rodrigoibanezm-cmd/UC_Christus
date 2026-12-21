"""Synthetic local privacy and variable P1 regression controls."""
import json
from pathlib import Path
import unittest
from uc_christus.privacy import sanitize, PrivacyBlocked
from uc_christus.p1 import extract

ROOT=Path(__file__).resolve().parents[1]/"evaluation/objective10"

class Objective10Tests(unittest.TestCase):
    def test_frozen_privacy_cases(self):
        for case in json.loads((ROOT/"privacy_cases.json").read_text()):
            try:
                safe=sanitize(case["raw"])
            except PrivacyBlocked:
                continue
            for secret in case["secrets"]:
                self.assertFalse(secret in safe.text,"secret retained")
            for span in safe.ranges:
                self.assertEqual(safe.text[span.safe_start:span.safe_end],
                                 case["raw"][span.original_start:span.original_end])
    def test_privacy_does_not_require_clinical_grammar(self):
        raw="Control reciente. Actividad física regular. Edad 55 años; DM2 desde 2018."
        safe=sanitize(raw)
        self.assertEqual(safe.text,"Edad 55 años; DM2 desde 2018.")
        facts={f.field_code:f for f in extract(safe,"1")}
        self.assertEqual(facts["age"].value,55)
        self.assertEqual(facts["diagnosis_type"].value,"E11")
        self.assertEqual(facts["sex"].source,"metadata")
        self.assertEqual(facts["sex"].evidence,())
        self.assertEqual(facts["sex"].audit,{"reason":"structured_sex_code","field":"biological_sex_code"})
    def test_metadata_conflict_and_uncertainty(self):
        facts={f.field_code:f for f in extract(sanitize("Mujer de 45 años."),"1")}
        self.assertEqual(facts["sex"].state,"conflicting")
        self.assertTrue(facts["sex"].evidence)
        facts={f.field_code:f for f in extract(sanitize("Edad 45 años."),"99")}
        self.assertEqual(facts["sex"].state,"missing")
    def test_unrecognized_clinical_context_not_positive(self):
        facts={f.field_code:f for f in extract(sanitize("No usa insulina. Insulina actual no confirmada."),"1")}
        self.assertEqual(facts["insulin_current"].state,"missing")
        self.assertEqual(facts["insulin_current"].audit,{"reason":"context_conflict_unprojectable"})
    def test_identifier_and_name_ambiguity(self):
        for raw in ("Edad 55 años. 12.345.678.9.", "Paciente Abril de 55 años.",
                    "Paciente julio de 55 años.", "Edad 55 años. 12 345 678 9."):
            try:
                safe=sanitize(raw)
            except PrivacyBlocked:
                continue
            self.assertTrue(safe.text in (" ","Edad 55 años."))

if __name__=="__main__":
    unittest.main()
