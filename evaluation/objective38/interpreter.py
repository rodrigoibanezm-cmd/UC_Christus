"""Consolidated fixture-only P1 interpreter: one primary, at most one fallback."""
from evaluation.objective25.run import MODEL,ControlledFailure
from evaluation.objective34.interpreter import certify_fields,evidence
from evaluation.objective35.component import certify as certify_pregnancy
from evaluation.objective36.component import certify as certify_answer,window
from evaluation.objective37.component import candidate_anchor
from uc_christus.p2 import load_protocol
from uc_christus.fixture_privacy import authorize_clean
from uc_christus.projection import Fact

PROMPT_VERSION="gemini-consolidated-v3"

class ConsolidatedInterpreter:
    model=MODEL
    prompt_version=PROMPT_VERSION
    def __init__(self,provider):
        self.provider=provider
        self.inference_mode=provider.inference_mode
        self.model_calls=0
        self.replayed_proposals=0
        self.fallback_attempts=0
        self.last_usage=None

    def interpret(self,note):
        authorize_clean(note)
        before=self.provider.attempts
        primary=self.provider.infer(note)
        protocol=load_protocol()
        facts,diagnostics=certify_fields(note,primary,protocol)
        # Adopt the isolated age validation without changing other contracts.
        verified=certify_pregnancy(note,{k:primary[k] for k in ("age","sex","pregnancy")})
        mutable=list(facts)
        if verified["age"]["state"]!="accepted" and mutable[0].state=="accepted":
            mutable[0]=Fact("age","missing",source="llm_extraction",audit={"reason":"age_literal_not_certified"})
        anchor=candidate_anchor(note,primary["other_study"],diagnostics["other_study"],protocol)
        if anchor is not None:
            self.fallback_attempts=1
            replacement=Fact("other_study","missing",source="llm_extraction",audit={"reason":"semantic_fallback_unresolved"})
            try:
                q=self.provider.infer_fallback(note)
                r=certify_answer(note,q)
                if (r["valid"] and r["decision"]!="sin_info"
                        and any(a<=anchor[0]<anchor[1]<=b for a,b in r["ranges"])):
                    start,end=window()
                    value=dict(status="window_answer",recent=r["value"],start=start,end=end,protocol_version=protocol.version)
                    replacement=Fact("other_study","accepted",value,evidence=evidence(note,r["ranges"]),
                                     source="llm_extraction",audit={"reason":"semantic_window_answer"})
            except (ControlledFailure,ValueError,TypeError,KeyError,ArithmeticError):
                pass
            mutable[-1]=replacement
        count=self.provider.attempts-before
        if self.inference_mode=="replay":self.replayed_proposals=count
        else:self.model_calls=count
        self.last_usage=self.provider.last_usage
        return tuple(mutable),self.last_usage
