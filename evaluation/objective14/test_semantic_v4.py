import unittest
from .semantic_v4 import FIELDS, interpret

def item(state="missing", value=None, evidence=None, source="unknown", basis="uncertain", quantity=None, unit=None):
    return {"state":state,"value":value,"evidence":evidence or [],"source_concept":source,
            "basis":basis,"quantity":quantity,"unit":unit}

def response(**kwargs):
    return {k:kwargs.get(k,item()) for k in FIELDS}

class DirectEvidence(unittest.TestCase):
    def run_with(self,note,one,two):
        calls=[]
        answers=iter([one,two])
        def infer(p,data,schema,deep=False):
            calls.append(data)
            return next(answers)
        r=interpret(note,infer)
        self.assertEqual(len(calls),2)
        self.assertNotIn("value",calls[1])
        return r

    def test_proxy_cannot_certify_even_with_agreement(self):
        quote="Creatinina plasmática 1,4 mg/dL"
        bad=item("accepted",42,[quote],"other","derived","1,4","mg/dL")
        r=self.run_with(quote,response(vfg=bad),response(vfg=bad))
        self.assertEqual(r.facts["vfg"].fact.state,"missing")

    def test_quantity_and_unit_must_be_adjacent(self):
        quote="Creatinina 1,4 mg/dL; VFG 42 mL/min"
        bad=item("accepted",1.4,[quote],"vfg","direct","1,4","mL/min")
        r=self.run_with(quote,response(vfg=bad),response(vfg=bad))
        self.assertEqual(r.facts["vfg"].fact.state,"missing")

    def test_source_numeric_mismatch_denied(self):
        quote="Filtrado estimado 42 mL/min"
        bad=item("accepted",52,[quote],"vfg","direct","42","mL/min")
        r=self.run_with(quote,response(vfg=bad),response(vfg=bad))
        self.assertEqual(r.facts["vfg"].fact.state,"missing")

    def test_direct_observation_with_agreement(self):
        quote="Filtrado estimado 42,5 mL/min"
        good=item("accepted",42.5,[quote],"vfg","direct","42,5","mL/min")
        r=self.run_with(quote,response(vfg=good),response(vfg=good))
        self.assertEqual(r.facts["vfg"].fact.value,42.5)

    def test_study_disagreement_retains_uncertainty(self):
        quote="Le ofrecieron participar y declinó"
        a=item("accepted",{"status":"current"},[quote],"other_study","direct")
        b=item("accepted",{"status":"none_reported"},[quote],"other_study","direct")
        r=self.run_with(quote,response(other_study=a),response(other_study=b))
        self.assertEqual(r.facts["other_study"].fact.state,"missing")
        self.assertEqual(r.reasons["other_study"],"semantic_disagreement")

    def test_unsafe_cannot_be_promoted_by_other_pass(self):
        quote="Edad 51 años"
        a=item("accepted",51,[quote],"age","direct")
        r=self.run_with(quote,response(age=a),response(age=item("unsafe")))
        self.assertEqual(r.facts["age"].fact.state,"missing")

    def test_two_agreeing_actual_participation(self):
        quote="Es participante activo de un ensayo clínico"
        both=item("accepted",{"status":"current"},[quote],"other_study","direct")
        r=self.run_with(quote,response(other_study=both),response(other_study=both))
        self.assertEqual(r.facts["other_study"].fact.value,{"status":"current"})
