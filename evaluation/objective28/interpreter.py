"""Trusted synthetic adapter. Provider output becomes facts only after structural verification."""
from evaluation.objective25.run import validated_candidates, ControlledFailure
from evaluation.objective27.run import OfficialGemini, MODEL
from uc_christus.fixture_privacy import authorize_clean
from uc_christus.projection import Fact, Evidence


class FixtureInterpreter:
    model=MODEL
    def __init__(self,provider):
        self.provider=provider

    @property
    def last_usage(self):
        return self.provider.last_usage

    def interpret(self,text):
        authorize_clean(text)
        output=self.provider.infer(text)
        candidates,reasons=validated_candidates(text,output)
        facts=[]
        for c in candidates:
            fact=c.fact
            reason=reasons[fact.field]
            if reason not in ("accepted","conflicting","not_found","interpretation_missing"):
                raise ControlledFailure("invalid_certified_field")
            audit=({"reason":"contradiction_or_uncertainty"} if fact.state=="conflicting"
                   else {"reason":"model_abstention"} if fact.state=="missing" else {})
            facts.append(Fact(fact.field,fact.state,fact.value,fact.unit,
                tuple(Evidence(a,b,text[a:b]) for a,b in c.ranges),"llm_extraction",audit))
        return tuple(facts),self.last_usage
