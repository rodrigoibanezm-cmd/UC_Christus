"""Experimental VFG-only certification, no clinical eligibility aggregation."""
from decimal import Decimal, InvalidOperation
import re
import unicodedata

from .p2 import load_protocol

# Maximal numeric token, including sign, malformed decimal and exponent.
# Unsupported forms are retained as evidence, never truncated into a valid value.
TOKEN = re.compile(r"(?<![\w.,+\-−<>≤≥~≈])(?:[<>]=?\s*|[≤≥~≈]\s*)?(?:[+\-−]\s*)?(?:[0-9]+(?:[.,][0-9]+)*(?:[eE][+\-]?[0-9]+)?|nan|inf(?:inity)?|∞)(?![\w+\-−]|[.,][0-9])", re.I)
EXACT = re.compile(r"(?:[+\-−]\s*)?[0-9]+(?:[.,][0-9]+)?")
# Unit notation only. Allow the historical synthetic indexed convention without
# implying a physical BSA conversion. Keep indexed and absolute units distinct.
UNIT = re.compile(r"m[lL]\s*/\s*min(?:\s*/\s*1[.,]73\s*m(?:²|2|\^2))?(?![\w/])", re.I)
UNIT_LIKE = re.compile(r"(?:[A-Za-zµμ]+\s*/\s*[A-Za-zµμ]+|%)")
FRACTION = re.compile(r"\s*/")
ALLOWED_UNITS = {"ml/min":"mL/min","ml/min/1.73m2":"mL/min/1.73m2"}


def canonical_unit(unit):
    normalized = "".join(unicodedata.normalize("NFKC",unit).lower().replace(",",".").replace("^","").split())
    return ALLOWED_UNITS.get(normalized)


def literal_range(note, quote):
    if type(quote) is not str or not 1 <= len(quote) <= 600:
        raise ValueError("invalid_evidence")
    at=note.find(quote)
    if at < 0:
        raise ValueError("nonliteral_evidence")
    if note.find(quote,at+1)>=0:
        raise ValueError("nonunique_evidence")
    return [at,at+len(quote)]


def observation(note, item, ranges):
    """Verify full signed magnitude and adjacent explicit unit in the same quote."""
    if type(item) is not dict or set(item)!={"quantity","unit"}:
        raise ValueError("invalid_measurement_structure")
    quantity, unit=item["quantity"],item["unit"]
    if type(quantity) is not str or not 1<=len(quantity)<=60 or (unit is not None and
            (type(unit) is not str or not 1<=len(unit)<=80)):
        raise ValueError("invalid_measurement_types")
    spans=[]
    for m in TOKEN.finditer(note):
        if m.group()!=quantity:
            continue
        a,b=m.span()
        for lo,hi in ranges:
            if not lo<=a<b<=hi or note[lo:hi]==quantity:
                continue
            # Full source tail outside the quote is used to prevent truncating a unit.
            tail=note[b:]
            whitespace=len(tail)-len(tail.lstrip())
            offset=b+whitespace
            remaining=note[offset:]
            standard=UNIT.match(remaining)
            if unit is None:
                if standard or UNIT_LIKE.match(remaining) or FRACTION.match(tail):
                    continue
                spans.append((a,b,None))
                continue
            end=offset+len(unit)
            if not remaining.startswith(unit) or end>hi:
                continue
            if standard and standard.group()!=unit:
                continue
            if note[end:end+1] and (note[end].isalnum() or note[end] in "/^²"):
                continue
            spans.append((a,b,(offset,end)))
    spans=list(set(spans))
    if len(spans)!=1:
        raise ValueError("quantity_or_unit_not_literal_complete_unique")
    a,b,u=spans[0]
    result=dict(quantity_range=[a,b],unit_range=list(u) if u else None, value=None,
                unit=canonical_unit(unit) if unit is not None else None)
    if not EXACT.fullmatch(quantity):
        reason="bounded_or_invalid_quantity"
        if quantity.startswith(("<",">","≤","≥","~","≈")):
            reason="bounded_quantity"
        return dict(result, state="invalid", reason=reason)
    try:
        value=Decimal("".join(quantity.replace(",",".").replace("−","-").split()))
    except InvalidOperation:
        return dict(result,state="invalid",reason="invalid_quantity")
    if not value.is_finite() or value<0 or quantity.startswith(("-","−")):
        return dict(result,state="invalid",reason="negative_or_nonfinite_quantity")
    result["value"]=format(value,"f")
    if "." in result["value"]:
        result["value"]=result["value"].rstrip("0").rstrip(".")
    if result["value"].startswith("+"):
        result["value"]=result["value"][1:]
    if unit is None:
        return dict(result,state="unit_missing",reason="unit_missing")
    if result["unit"] is None:
        return dict(result,state="unit_incompatible",reason="unit_incompatible")
    return dict(result,state="accepted",reason="certified")


def certify(note, proposal):
    result=dict(state="rejected",proposal_state=None,reason="invalid_contract",value=None,
                unit=None,evidence=[],measurements=[])
    if type(proposal) is not dict or set(proposal)!={"state","measurements","evidence"}:
        return result
    state,measurements,quotes=(proposal[k] for k in ("state","measurements","evidence"))
    if state not in ("observed","missing","conflicting") or type(measurements) is not list or type(quotes) is not list:
        return result
    result["proposal_state"]=state
    if state=="missing" and measurements==[] and quotes==[]:
        return dict(result,state="missing",reason="missing")
    if not 1<=len(quotes)<=4 or (state=="observed" and len(measurements)!=1) or (
            state=="conflicting" and not 2<=len(measurements)<=4) or state=="missing":
        return dict(result,reason="invalid_field_structure")
    try:
        ranges=[literal_range(note,q) for q in quotes]
        if len(set(map(tuple,ranges)))!=len(ranges):
            raise ValueError("duplicate_evidence")
        values=[observation(note,m,ranges) for m in measurements]
        result.update(evidence=ranges,measurements=values)
        if state=="conflicting":
            if len({tuple(v["quantity_range"]) for v in values})!=len(values) or len({
                    (v["value"],v["unit"],v["state"]) for v in values})<2:
                return dict(result,reason="conflict_not_supported")
            return dict(result,state="conflicting",reason="conflicting")
        val=values[0]
        return dict(result,state=val["state"],reason=val["reason"],value=val["value"],unit=val["unit"])
    except ValueError as exc:
        # Only fixed internal codes are emitted; no raw proposal in metrics.
        return dict(result,reason=str(exc))


def decide(fact,protocol):
    if fact["state"]!="accepted":
        return "sin_info"
    criterion=next(c for c in protocol.criteria if c.code=="renal")
    return "cumple" if Decimal(fact["value"])<Decimal(str(criterion.parameters["threshold"])) else "no_cumple"


def evaluate(note,output,protocol=None):
    if type(output) is not dict or set(output)!={"vfg"}:
        raise ValueError("invalid_vfg_envelope")
    fact=certify(note,output["vfg"])
    return {"vfg":dict(fact,decision=decide(fact,protocol or load_protocol()))}
