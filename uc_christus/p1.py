"""P1 validates the local positive projection; no RAW parser or general text DTO."""
from copy import deepcopy
import json
from uuid import UUID

from .projection import Evidence, Fact, FIELDS, PrivacyBlocked, SafeNote

VERSION="p1-est01-3.0.0"
PROMPT_VERSION="selection-structured-2.0.0"

class P1Error(Exception):
    """Fixed codes only; no clinical or provider text."""

def extract(safe: SafeNote, sex_code: str) -> tuple[Fact,...]:
    if type(safe) is not SafeNote or sex_code not in ("1","2","3","93","99"):
        raise PrivacyBlocked("invalid_projection")
    safe.projection_payload()
    facts=list(deepcopy(safe.facts))
    sex=facts[1]
    if sex.state=="accepted" and sex_code in ("1","2") and sex.value!=sex_code:
        facts[1]=Fact("sex","conflicting",evidence=sex.evidence,audit={"reason":"metadata_conflict"})
    elif sex.state=="missing" and sex.audit=={"reason":"not_established"} and not sex.evidence and sex_code in ("1","2"):
        facts[1]=Fact("sex","accepted",sex_code,source="metadata",
                      audit={"reason":"structured_sex_code","field":"biological_sex_code"})
    return tuple(facts)

# No current fact requires model-assisted discrimination; this contract is
# independent from the local evidence payload and intentionally dormant.
def selection_request(fact):
    raise P1Error("selection_not_applicable")

def _unique(pairs):
    result={}
    for key,value in pairs:
        if key in result:
            raise ValueError("duplicate_key")
        result[key]=value
    return result

def validate_selector_request(request):
    """Closed optional selector schema with only enumerated codes and ephemeral ID.
    No caller values, note IDs, evidence, arbitrary strings or clinical text.
    """
    try:
        if (type(request) is not dict or set(request)!={"request_id","field","options"}
            or type(request["request_id"]) is not str or str(UUID(request["request_id"],version=4))!=request["request_id"]
            or type(request["field"]) is not str or request["field"]!="insulin_current"
            or type(request["options"]) is not list or any(type(o) is not dict or set(o)!={"id","meaning"}
                or any(type(v) is not str for v in o.values()) for o in request["options"])
            or request["options"]!=[{"id":"O1","meaning":"current_use"},{"id":"O2","meaning":"current_non_use"},{"id":"O3","meaning":"indeterminate"}]):
            raise ValueError()
        return json.loads(json.dumps(request))
    except (ValueError,TypeError,KeyError,AttributeError,RecursionError):
        raise P1Error("invalid_selection_request") from None

def validate_selection_response(request,response):
    req=validate_selector_request(request)
    try:
        if type(response) is not str or len(response)>512:
            raise ValueError()
        obj=json.loads(response,object_pairs_hook=_unique)
        if (type(obj) is not dict or set(obj)!={"request_id","selected_option_id"}
            or obj["request_id"]!=req["request_id"]
            or type(obj["selected_option_id"]) is not str
            or obj["selected_option_id"] not in ("O1","O2","O3")):
            raise ValueError()
        return obj["selected_option_id"]
    except (ValueError,TypeError,KeyError,RecursionError):
        raise P1Error("invalid_selection") from None

def validate_selection(fact,request,response):
    # No eligible fact for selection: cannot use it to override certification.
    validate_selection_response(request,response)
    raise P1Error("selection_not_applicable")
