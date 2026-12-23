import unittest
from dataclasses import replace
from datetime import date
from evaluation.objective34.test_run import reading,NOTES
from evaluation.objective35.cohort import borders,labels
from evaluation.objective35.test_run import proposal
from evaluation.objective35.component import certify,decide
from evaluation.objective36.component import selected
from uc_christus.p2 import load_protocol,evaluate,CertifiedFact,P2Error
from .interpreter import ConsolidatedInterpreter

class MockReplay:
    inference_mode="replay"
    attempts=0
    last_usage={"estimated_usd":"0.00000000","mode":"replay"}
    def __init__(self,p,q=None):self.p=p;self.q=q;self.attempts=0
    def infer(self,note):self.attempts+=1;return self.p
    def infer_fallback(self,note):self.attempts+=1;return self.q

def to_facts(fs):return tuple(CertifiedFact(f.field_code,f.state,f.value,f.unit) for f in fs)

class TestConsolidation(unittest.TestCase):
    def test_pregnancy_matches_all_isolated_cases(self):
        base=ConsolidatedInterpreter(MockReplay(reading("EST01-033"))).interpret(NOTES["EST01-033"]["texto_clinico"])[0]
        refs=labels()
        for r in borders():
            verified=certify(r["texto_clinico"],proposal(refs[r["id"]]))
            facts=tuple(replace(f,state=verified[f.field]["state"],value=verified[f.field]["value"],unit="years" if f.field=="age" and verified[f.field]["state"]=="accepted" else None)
                        if f.field in verified else f for f in to_facts(base))
            result=evaluate(load_protocol(),facts,consolidated=True)
            self.assertEqual(next(d.status for d in result.criteria if d.code=="embarazo"),decide(verified)["status"],r["id"])
    def test_window_bound_and_historical_policy(self):
        item=selected("rejected")
        p=reading("EST01-033");quote="último ensayo clínico en 2023, ninguno posterior"
        p["other_study"]=dict(state="observed",status="ended",expression="en 2023",evidence=[quote])
        a=ConsolidatedInterpreter(MockReplay(p,dict(participacion_reciente=False,evidence=[quote])))
        fs=to_facts(a.interpret(item["texto_clinico"])[0])
        self.assertEqual(a.model_calls,0);self.assertEqual(a.replayed_proposals,2)
        self.assertEqual(a.fallback_attempts,1)
        o=evaluate(load_protocol(),fs,consolidated=True)
        self.assertEqual(next(d.status for d in o.criteria if d.code=="otro_estudio"),"no_cumple")
        with self.assertRaises(P2Error):evaluate(load_protocol(),fs)
        with self.assertRaises(P2Error):evaluate(replace(load_protocol(),reference=date(2026,12,17)),fs,consolidated=True)
    def test_no_new_calls_for_primary_and_null_fallback(self):
        a=ConsolidatedInterpreter(MockReplay(reading("EST01-033")))
        a.interpret(NOTES["EST01-033"]["texto_clinico"]);self.assertEqual(a.replayed_proposals,1);self.assertEqual(a.fallback_attempts,0)
        item=selected("rejected");p=reading("EST01-033")
        p["other_study"]=dict(state="observed",status="ended",expression="en 2023",evidence=["último ensayo clínico en 2023, ninguno posterior"])
        a=ConsolidatedInterpreter(MockReplay(p,dict(participacion_reciente=None,evidence=[])))
        fs=a.interpret(item["texto_clinico"])[0]
        self.assertEqual(fs[-1].state,"missing");self.assertEqual(a.replayed_proposals,2)

    def test_live_transport_closed_and_no_network_simulation(self):
        from unittest.mock import patch,Mock
        from evaluation.objective38.live import LiveProvider,secondary_body
        from evaluation.objective25.run import ControlledFailure
        with self.assertRaises(ControlledFailure):secondary_body("arbitrary")
        note=selected("rejected")["texto_clinico"]
        self.assertEqual(set(secondary_body(note)["generationConfig"]["responseJsonSchema"]["properties"]),{"participacion_reciente","evidence"})
        one=Mock(attempts=1,last_usage={"estimated_usd":"0.001","tokens":{"promptTokenCount":5}})
        two=Mock(attempts=1,last_usage={"estimated_usd":"0.002","tokens":{"promptTokenCount":3}})
        with patch("evaluation.objective38.live.Primary",return_value=one),patch("evaluation.objective38.live.Secondary",return_value=two):
            p=LiveProvider("unused")
            with self.assertRaises(ControlledFailure):p.infer_fallback(note)
            p.infer(note);p.infer_fallback(note)
            self.assertEqual(p.last_usage,{"estimated_usd":"0.003","tokens":{"promptTokenCount":8}})
            with self.assertRaises(ControlledFailure):p.infer_fallback(note)
