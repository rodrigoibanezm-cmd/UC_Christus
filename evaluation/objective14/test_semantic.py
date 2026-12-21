"""Contract tests with doubles, not model comprehension measurements."""
import unittest
from .semantic import FIELDS, ControlledFailure, checked_ranges, interpret, PROJECTION_SCHEMA

def projection(**kwargs):
    return {k:kwargs.get(k,[]) for k in FIELDS}

def decision(state="missing",value=None,evidence=None):
    return {"state":state,"value":value,"evidence":evidence or []}

def review(**kwargs):
    return {k:kwargs.get(k,decision()) for k in FIELDS}

class Contract(unittest.TestCase):
    def run_with(self,note,responses,enable_sos=True):
        calls=[]
        answers=iter(responses)
        def infer(system,payload,schema,deep=False):
            calls.append((payload,schema,deep))
            return next(answers)
        return interpret(note,infer,enable_sos=enable_sos),calls

    def test_schema_requires_every_field_and_arrays(self):
        self.assertEqual(set(PROJECTION_SCHEMA["required"]),set(FIELDS))
        self.assertEqual(PROJECTION_SCHEMA["properties"]["age"]["type"],"array")

    def test_literal_and_field_allowlist(self):
        r,why=checked_ranges("45 años. 45 años.",{"age":["45 años"],"other":["45"]})
        self.assertEqual(r,{})
        self.assertEqual(why["age"],"invalid_literal")

    def test_two_light_passes_when_resolved(self):
        r,calls=self.run_with("45 años.",[projection(age=["45 años"]),
            review(age=decision("accepted",45,["45 años"]))])
        self.assertEqual(len(calls),2)
        self.assertFalse(r.sos["activated"])
        self.assertEqual(r.facts["age"].fact.value,45)

    def test_sos_reviews_new_evidence_and_records_reason(self):
        r,calls=self.run_with("45 años.",[projection(),
            review(age=decision("retry",None,["45 años"])),
            {"age":decision("accepted",45,["45 años"])}])
        self.assertEqual(len(calls),3)
        self.assertTrue(calls[-1][2])
        self.assertEqual(set(calls[-1][1]["required"]),{"age"})
        self.assertEqual(r.sos["concepts"]["age"]["why"],"review_requested")
        self.assertEqual(r.sos["after"]["age"]["state"],"accepted")
        self.assertEqual(r.facts["age"].fact.value,45)

    def test_privacy_rejection_final(self):
        r,calls=self.run_with("Persona privada. 45 años.",[projection(age=["Persona privada"]),
            review(age=decision("unsafe"))])
        self.assertEqual(len(calls),2)
        self.assertFalse(r.sos["activated"])
        self.assertFalse(r.authorized)

    def test_sos_cannot_certify_new_unreviewed_quote(self):
        r,calls=self.run_with("45 años. 46 años.",[projection(age=["45 años"]),
            review(age=decision("retry",None,["45 años"])),
            {"age":decision("accepted",46,["46 años"])}])
        self.assertEqual(r.facts["age"].fact.state,"missing")
        self.assertEqual(r.sos["after"]["age"]["reason"],"unverified_new_evidence")

    def test_invalid_typed_value_never_certified(self):
        r,calls=self.run_with("45 años.",[projection(age=["45 años"]),
            review(age=decision("accepted","45",["45 años"])),
            {"age":decision("accepted","45",["45 años"])}])
        self.assertEqual(r.facts["age"].fact.state,"missing")

    def test_sos_failure_has_audit(self):
        responses=iter([projection(age=["45 años"]),review(age=decision("retry",None,["45 años"]))])
        def infer(_,p,schema,deep=False):
            if deep:
                raise ControlledFailure("model_response_failure")
            return next(responses)
        with self.assertRaises(ControlledFailure) as cm:
            interpret("45 años",infer,enable_sos=True)
        self.assertEqual(cm.exception.sos["concepts"]["age"]["why"],"review_requested")
        self.assertEqual(cm.exception.sos["failure"],"model_response_failure")

    def test_default_sos_off_retains_reason_without_third_call(self):
        responses=iter([projection(),review(age=decision("retry",None,["45 años"]))])
        calls=[]
        def infer(*args,**kwargs):
            calls.append(args)
            return next(responses)
        r=interpret("45 años",infer)
        self.assertEqual(len(calls),2)
        self.assertFalse(r.sos["enabled"])
        self.assertFalse(r.sos["activated"])
        self.assertEqual(r.sos["concepts"]["age"]["why"],"review_requested")
        self.assertEqual(r.facts["age"].fact.state,"missing")
