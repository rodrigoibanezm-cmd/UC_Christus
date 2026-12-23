import json
import unittest
from pathlib import Path
from unittest.mock import Mock
from copy import deepcopy
from evaluation.objective34.test_run import reading,NOTES
from evaluation.objective36.component import selected
from evaluation.objective25.run import ControlledFailure
from uc_christus.p2 import load_protocol
from uc_christus.temporal import certify
from .component import candidate_anchor,resolve

REJECTED=selected("rejected")
NOTE=REJECTED["texto_clinico"]
QUOTE="último ensayo clínico en 2023, ninguno posterior"
P=dict(state="observed",status="ended",expression="en 2023",evidence=[QUOTE])

class TestFallback(unittest.TestCase):
    def test_guard_only_unambiguous_form_rejection(self):
        proto=load_protocol()
        def diag(note,p):
            return certify(note,{k:v for k,v in p.items() if k!="status"},proto.reference)
        self.assertIsNotNone(candidate_anchor(NOTE,P,diag(NOTE,P),proto))
        for expression in ("en 2026-02-30","en 2027","en 2023 o 2024","en 2023-13"):
            note=f"Último ensayo {expression}."
            item=dict(P,expression=expression,evidence=[note])
            self.assertIsNone(candidate_anchor(note,item,diag(note,item),proto))
        for state,reason in (("accepted","certified"),("missing","missing"),("invalid","future_or_inverted_interval"),("conflicting","conflicting")):
            self.assertIsNone(candidate_anchor(NOTE,P,dict(state=state,reason=reason),proto))
        self.assertIsNone(candidate_anchor(NOTE,dict(P,evidence=["inventada"]),diag(NOTE,P),proto))
    def test_success_and_non_target_unchanged(self):
        proposal=reading("EST01-033")
        proposal["other_study"]=P
        reader=Mock(return_value={"participacion_reciente":False,"evidence":[QUOTE]})
        before,after,audit=resolve(NOTE,proposal,reader)
        reader.assert_called_once_with(NOTE)
        self.assertEqual(audit["mechanism"],"fallback_literal_proposal")
        self.assertEqual(next(d.status for d in after.criteria if d.code=="otro_estudio"),"no_cumple")
        self.assertEqual([d for d in before.criteria if d.code!="otro_estudio"],[d for d in after.criteria if d.code!="otro_estudio"])
    def test_failure_abstains(self):
        proposal=reading("EST01-033");proposal["other_study"]=P
        samples=[{"participacion_reciente":None,"evidence":[]},{"participacion_reciente":False,"evidence":["inventada"]},
                 {"participacion_reciente":False,"evidence":["ninguno posterior"]}]
        for response in samples:
            reader=Mock(return_value=response)
            before,after,audit=resolve(NOTE,proposal,reader)
            self.assertEqual(before,after);self.assertEqual(audit["fallback_attempts"],1)
        reader=Mock(side_effect=ControlledFailure("provider_failed"))
        before,after,audit=resolve(NOTE,proposal,reader)
        self.assertEqual(before,after);self.assertEqual(audit["reason"],"fallback_unavailable")
    def test_primary_has_priority(self):
        reader=Mock(side_effect=AssertionError("must not call"))
        for key in ("EST01-033","EST01-049"):
            before,after,audit=resolve(NOTES[key]["texto_clinico"],reading(key),reader)
            self.assertEqual(before,after);self.assertEqual(audit["fallback_attempts"],0)
        proposal=reading("EST01-033")
        proposal["other_study"]=dict(state="missing",status=None,expression=None,evidence=[])
        before,after,audit=resolve(NOTE,proposal,reader)
        self.assertEqual(before,after)
        reader.assert_not_called()
        with self.assertRaises(ControlledFailure):resolve("unapproved",proposal,reader)
    def test_recorded_replay(self):
        p=Path(__file__).parent/"replay-51220831966.json"
        s=json.loads(p.read_text())["summary"]
        self.assertEqual((s["selected"],s["other_before_correct"],s["other_after_correct"],s["fallback_activations"],
                          s["recorded_proposals_used"],s["new_api_attempts"]),(50,42,43,1,1,0))
        self.assertEqual((s["classification_before_correct"],s["classification_after_correct"]),(38,39))
