"""Objective 31: isolate invalid field proposals, preserving strict certification."""
from evaluation.objective25.run import validated_candidates, ControlledFailure, FIELDS
from evaluation.objective28.interpreter import FixtureInterpreter
from uc_christus.fixture_privacy import authorize_clean
from uc_christus.projection import Fact, Evidence

def missing():
    return dict(state="missing", value=None, evidence=[], source_concept="unknown",
                basis="uncertain", quantity=None, unit=None)

def certify_fields(text, output):
    if type(output) is not dict or set(output) != set(FIELDS):
        raise ControlledFailure("invalid_reading_schema")
    facts = []
    for field in FIELDS:
        isolated = {k: missing() for k in FIELDS}
        isolated[field] = output[field]
        try:
            candidates, reasons = validated_candidates(text, isolated)
            c = next(c for c in candidates if c.fact.field == field)
            if reasons[field] not in ("accepted", "conflicting", "not_found", "interpretation_missing"):
                raise ControlledFailure("invalid_certified_field")
        except ControlledFailure:
            facts.append(Fact(field, "missing", source="llm_extraction",
                              audit={"reason":"model_abstention"}))
            continue
        f = c.fact
        audit = ({"reason":"contradiction_or_uncertainty"} if f.state == "conflicting"
                 else {"reason":"model_abstention"} if f.state == "missing" else {})
        facts.append(Fact(field, f.state, f.value, f.unit,
                          tuple(Evidence(a,b,text[a:b]) for a,b in c.ranges),
                          "llm_extraction", audit))
    return tuple(facts)

class IsolatedInterpreter(FixtureInterpreter):
    def interpret(self, text):
        authorize_clean(text)
        return certify_fields(text, self.provider.infer(text)), self.last_usage
