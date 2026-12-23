"""Explicit live provider for approved synthetic fixtures; never used by replay CI."""
from decimal import Decimal
from evaluation.objective25.run import Gemini,ControlledFailure,_generation_body
from evaluation.objective34.run import request_body as primary_body
from evaluation.objective36.component import system,SCHEMA
from uc_christus.fixture_privacy import approved_objective29,digest

def secondary_body(note):
    if type(note) is not str or digest(note) not in approved_objective29():
        raise ControlledFailure("external_payload_blocked")
    body=_generation_body(note)
    body["systemInstruction"]["parts"][0]["text"]=system()
    body["generationConfig"].update(responseJsonSchema=SCHEMA,maxOutputTokens=1024)
    return body

class Primary(Gemini):request_body=staticmethod(primary_body)
class Secondary(Gemini):request_body=staticmethod(secondary_body)

class LiveProvider:
    inference_mode="live"
    def __init__(self,key):
        self.primary=Primary(key);self.secondary=Secondary(key)
        self.last_usage=None;self._note=None
    @property
    def attempts(self):return self.primary.attempts+self.secondary.attempts
    def infer(self,note):
        self._note=note
        self.last_usage=None
        try:return self.primary.infer(note)
        finally:self.last_usage=self.primary.last_usage
    def infer_fallback(self,note):
        if self._note!=note:raise ControlledFailure("fallback_not_bound_to_primary")
        self._note=None
        first=self.last_usage
        try:return self.secondary.infer(note)
        finally:
            second=self.secondary.last_usage
            if first is None or second is None:self.last_usage=None
            else:
                self.last_usage={"estimated_usd":str(Decimal(first["estimated_usd"])+Decimal(second["estimated_usd"])),
                    "tokens":{k:first["tokens"][k]+second["tokens"][k] for k in first["tokens"]}}
