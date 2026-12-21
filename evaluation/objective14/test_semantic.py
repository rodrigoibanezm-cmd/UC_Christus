"""Deterministic contract tests; not evidence of model comprehension."""
import unittest
from .semantic import FIELDS, MASK, ControlledFailure, candidates, interpret, mask_note

class Contract(unittest.TestCase):
    def test_masks_all_occurrences_without_changing_offsets(self):
        self.assertEqual(mask_note("X abc abc 52",{"status":"complete","spans":["abc"]}),"X "+MASK*3+" "+MASK*3+" 52")
    def test_uncertainty_or_wrong_span_blocks(self):
        for r in ({"status":"uncertain","spans":[]},{"status":"complete","spans":["absent"]}):
            with self.assertRaises(ControlledFailure):
                mask_note("X",r)
    def test_model_values_not_trusted(self):
        note="Tengo 45 años."
        p={k:{"state":"missing","value":None,"evidence":[]} for k in FIELDS}
        p["age"]={"state":"accepted","value":45,"evidence":["45 años"]}
        p["insulin_current"]={"state":"accepted","value":"no","evidence":["45 años"]}
        p["hba1c"]={"state":"accepted","value":8,"evidence":["invented"]}
        c=candidates(note,note,p)
        self.assertEqual(c["age"].fact.value,45)
        self.assertEqual(c["insulin_current"].fact.state,"missing")
        self.assertEqual(c["hba1c"].fact.state,"missing")
    def test_verifier_rejection_never_certifies(self):
        p={k:{"state":"missing","value":None,"evidence":[]} for k in FIELDS}
        p["age"]={"state":"accepted","value":45,"evidence":["45 años"]}
        responses=iter([{"status":"complete","spans":[]},p,{"age":False}])
        r=interpret("45 años",lambda *_:next(responses))
        self.assertEqual(r.facts["age"].fact.state,"missing")
        self.assertEqual(r.outcome.result,"revisar")
    def test_invalid_verdict_blocks(self):
        p={k:{"state":"missing","value":None,"evidence":[]} for k in FIELDS}
        p["age"]={"state":"accepted","value":45,"evidence":["45 años"]}
        responses=iter([{"status":"complete","spans":[]},p,{"age":"true"}])
        with self.assertRaises(ControlledFailure):
            interpret("45 años",lambda *_:next(responses))
