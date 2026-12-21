"""Contract tests with doubles, not model comprehension measurements."""
import unittest
from .semantic import FIELDS, ControlledFailure, checked_ranges, interpret

class Contract(unittest.TestCase):
    def test_literal_and_field_allowlist(self):
        r,why=checked_ranges("Tengo 45 años. 45 años.",{"age":["45 años"],"other":["Tengo"]})
        self.assertEqual(r,{})
        self.assertEqual(why["age"],"invalid_literal")
        self.assertNotIn("other",r)

    def test_individual_rejection_does_not_block_other_fields(self):
        note="Persona privada. 45 años. HbA1c 8%."
        responses=iter([{"age":["45 años"],"hba1c":["HbA1c 8%"],"sex":["Persona privada"]},
                        {"age":True,"hba1c":True,"sex":False},
                        {"age":{"state":"accepted","value":45},"hba1c":{"state":"accepted","value":8}}])
        payloads=[]
        def infer(_,p):
            payloads.append(p)
            return next(responses)
        r=interpret(note,infer)
        self.assertEqual(r.facts["age"].fact.value,45)
        self.assertEqual(r.facts["hba1c"].fact.value,8)
        self.assertEqual(r.facts["sex"].fact.state,"missing")
        self.assertNotIn("Persona privada",str(payloads[2]))
        self.assertNotIn("note",payloads[2])
        self.assertEqual(r.reasons["sex"],"guard_rejected")

    def test_missing_or_invalid_verdict_never_projects(self):
        responses=iter([{"age":["45 años"]},{"age":"true"}])
        r=interpret("45 años",lambda *_:next(responses))
        self.assertFalse(r.authorized)
        self.assertEqual(r.outcome.result,"revisar")

    def test_typed_contract_no_extra_fields_or_uncertified_value(self):
        responses=iter([{"age":["45 años"]},{"age":True},
                        {"age":{"state":"accepted","value":"45"},
                         "insulin_current":{"state":"accepted","value":True}}])
        r=interpret("45 años",lambda *_:next(responses))
        self.assertEqual(r.facts["age"].fact.state,"missing")
        self.assertEqual(r.facts["insulin_current"].fact.state,"missing")

    def test_invalid_root_is_technical_failure(self):
        with self.assertRaises(ControlledFailure):
            interpret("45 años",lambda *_:[])
