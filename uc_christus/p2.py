"""Deterministic EST-01 rules. No text extraction, labels or model calls."""
from calendar import monthrange
from dataclasses import dataclass
from datetime import date
from decimal import Decimal
import json
from pathlib import Path
from uuid import UUID

from .p1 import FIELDS

VERSION = "p2-est01-1.1.0"
CONSOLIDATED_VERSION = "p2-est01-1.2.0"


class P2Error(Exception):
    """Controlled technical failure, never a clinical classification."""


@dataclass(frozen=True)
class CertifiedFact:
    field: str
    state: str
    value: object
    unit: str | None
    fact_id: UUID | None = None


@dataclass(frozen=True)
class Criterion:
    code: str
    kind: str
    rule: str
    parameters: dict
    criterion_id: UUID | None = None


@dataclass(frozen=True)
class Protocol:
    code: str
    version: int
    reference: date
    criteria: tuple[Criterion, ...]


@dataclass(frozen=True)
class Decision:
    code: str
    status: str
    reason: str
    fields: tuple[str, ...]


@dataclass(frozen=True)
class Outcome:
    result: str
    criteria: tuple[Decision, ...]


def _num(x):
    if type(x) not in (int, float, Decimal):
        raise P2Error("invalid_numeric_value")
    d = Decimal(str(x))
    if not d.is_finite():
        raise P2Error("invalid_numeric_value")
    return d


def _bounds(value):
    if type(value) is dict and set(value) == {"precision", "start", "end"} and value["precision"] == "interval":
        try:
            if any(type(value[k]) is not str or len(value[k]) != 10 for k in ("start", "end")):
                raise ValueError
            lo, hi = (date.fromisoformat(value[k]) for k in ("start", "end"))
            if lo.isoformat() != value["start"] or hi.isoformat() != value["end"] or lo > hi:
                raise ValueError
            return lo, hi
        except (TypeError, ValueError):
            raise P2Error("invalid_date") from None
    if type(value) is not dict or type(value.get("year")) is not int:
        raise P2Error("invalid_date")
    year = value["year"]
    if not 1 <= year <= 9999:
        raise P2Error("invalid_date")
    if set(value) == {"year", "precision"} and value["precision"] == "year":
        return date(year, 1, 1), date(year, 12, 31)
    if (set(value) == {"year", "month", "precision"} and value["precision"] == "month"
            and type(value["month"]) is int and 1 <= value["month"] <= 12):
        month = value["month"]
        return date(year, month, 1), date(year, month, monthrange(year, month)[1])
    raise P2Error("invalid_date")


def _months_before(ref, months):
    year, month0 = divmod(ref.year * 12 + ref.month - 1 - months, 12)
    return date(year, month0 + 1, min(ref.day, monthrange(year, month0 + 1)[1]))


# Catalog of supported rule shapes, not per-note decisions. Numeric thresholds
# and reference date are loaded from the immutable study version.
CATALOG = {
    "edad": ("inclusion", "range", ("age",)),
    "diagnostico": ("inclusion", "diagnosis_duration", ("diagnosis_type", "diagnosis_date")),
    "hba1c": ("inclusion", "range", ("hba1c",)),
    "embarazo": ("exclusion", "pregnancy", ("sex", "age", "pregnancy")),
    "renal": ("exclusion", "below", ("vfg",)),
    "insulina": ("exclusion", "boolean", ("insulin_current",)),
    "otro_estudio": ("exclusion", "recent_study", ("other_study",)),
}


def validate_protocol(protocol):
    if (protocol.code != "EST-01" or type(protocol.version) is not int or protocol.version < 1
            or type(protocol.reference) is not date or len(protocol.criteria) != len(CATALOG)
            or {c.code for c in protocol.criteria} != set(CATALOG)):
        raise P2Error("unsupported_protocol")
    for c in protocol.criteria:
        kind, rule, fields = CATALOG[c.code]
        p = c.parameters
        if (c.kind, c.rule) != (kind, rule) or type(p) is not dict:
            raise P2Error("invalid_rule")
        if rule == "range":
            valid = (set(p) == {"field","min","max"} and p["field"] == fields[0]
                     and 0 <= _num(p["min"]) <= _num(p["max"]))
        elif rule == "below":
            valid = set(p) == {"field","threshold"} and p["field"] == fields[0] and _num(p["threshold"]) > 0
        elif rule == "boolean":
            valid = p == {"field": fields[0]}
        elif rule == "diagnosis_duration":
            valid = (set(p) == {"code","min_months"} and p["code"] == "E11"
                     and type(p["min_months"]) is int and 0 < p["min_months"] <= 1200)
        elif rule == "pregnancy":
            valid = (set(p) == {"male_code","female_code","age_above"}
                     and p["male_code"] == "1" and p["female_code"] == "2"
                     and type(p["age_above"]) is int and 0 <= p["age_above"] <= 150)
        else:
            valid = set(p) == {"months"} and type(p["months"]) is int and 0 < p["months"] <= 1200
        if not valid:
            raise P2Error("invalid_parameters")
    return protocol


def load_protocol():
    data = json.loads(Path(__file__).with_name("protocol_est01.json").read_text(encoding="utf-8"))
    return validate_protocol(Protocol(data["study_code"],data["version"],date.fromisoformat(data["reference_date"]),
        tuple(Criterion(c["code"],c["kind"],c["rule"],c["parameters"]) for c in data["criteria"])))


def validate_facts(facts):
    if len(facts) != len(FIELDS) or {f.field for f in facts} != set(FIELDS):
        raise P2Error("incomplete_p1")
    for f in facts:
        if f.state not in ("accepted","missing","conflicting"):
            raise P2Error("invalid_fact_state")
        if f.state != "accepted":
            if f.value is not None or f.unit is not None:
                raise P2Error("uncertified_value")
            continue
        v = f.value
        unit = {"age":"years","hba1c":"%","vfg":"mL/min"}.get(f.field)
        if f.unit != unit:
            raise P2Error("invalid_unit")
        if f.field == "age":
            valid = type(v) is int and 0 <= v <= 150
        elif f.field in ("hba1c","vfg"):
            valid = _num(v) >= 0
        elif f.field == "sex":
            valid = v in ("1","2")
        elif f.field == "diagnosis_type":
            valid = v in ("E10","E11")
        elif f.field == "diagnosis_date":
            _bounds(v)
            valid = True
        elif f.field in ("pregnancy","insulin_current"):
            valid = type(v) is bool
        else:
            valid = type(v) is dict and (
                (set(v)=={"status"} and v["status"] in ("current","none_reported")) or
                (set(v)=={"status","end"} and v["status"] in ("ended","dated")) or
                (set(v)=={"status","recent","start","end","protocol_version"} and v["status"]=="window_answer"
                 and type(v["recent"]) is bool and type(v["protocol_version"]) is int and v["protocol_version"]>=1))
            if valid and v["status"]=="window_answer":
                _bounds({"precision":"interval","start":v["start"],"end":v["end"]})
            if valid and v["status"] in ("ended","dated"):
                _bounds(v["end"])
        if not valid:
            raise P2Error("invalid_fact_value")
    return {f.field:f for f in facts}


def evaluate(protocol: Protocol, facts: tuple[CertifiedFact, ...], *, consolidated=False) -> Outcome:
    validate_protocol(protocol)
    by = validate_facts(facts)
    ref = protocol.reference

    def value(field):
        f = by[field]
        return f.value if f.state == "accepted" else None

    decisions = []
    for c in protocol.criteria:
        p = c.parameters
        fields = CATALOG[c.code][2]

        def decision(status, reason, used=fields):
            return Decision(c.code,status,reason,tuple(used))

        def unknown(used=fields):
            reason = "conflicting_fact" if any(by[k].state=="conflicting" for k in used) else "missing_fact"
            return decision("sin_info",reason,used)

        def truth(flag, yes, no, used=fields):
            return decision("cumple" if flag else "no_cumple",yes if flag else no,used)

        if c.rule in ("range","below","boolean"):
            v = value(p["field"])
            if v is None:
                d = unknown()
            elif c.rule == "range":
                d = truth(_num(p["min"]) <= _num(v) <= _num(p["max"]),"within_range","outside_range")
            elif c.rule == "below":
                d = truth(_num(v) < _num(p["threshold"]),"below_threshold","at_or_above_threshold")
            else:
                d = truth(v,"current_use","current_non_use")
        elif c.rule == "diagnosis_duration":
            typ, when = value("diagnosis_type"),value("diagnosis_date")
            if typ is None:
                d = unknown(("diagnosis_type",))
            elif typ != p["code"]:
                d = decision("no_cumple","different_diagnosis",("diagnosis_type",))
            elif when is None:
                d = unknown()
            else:
                lo, hi = _bounds(when)
                cutoff = _months_before(ref,p["min_months"])
                if hi > ref:
                    d = decision("sin_info","date_not_established")
                elif hi <= cutoff:
                    d = decision("cumple","minimum_duration_met")
                elif lo > cutoff:
                    d = decision("no_cumple","minimum_duration_not_met")
                else:
                    d = decision("sin_info","date_precision_at_boundary")
        elif c.rule == "pregnancy":
            sex, age, pregnant = value("sex"),value("age"),value("pregnancy")
            if consolidated and sex is None:
                d = decision("sin_info","sex_not_certified",("sex",))
            elif consolidated and by["pregnancy"].state=="conflicting":
                d = decision("sin_info","pregnancy_conflicting",("pregnancy",))
            elif consolidated and sex==p["male_code"] and pregnant is True:
                d = decision("sin_info","inconsistent_pregnancy_and_sex",("sex","pregnancy"))
            elif sex == p["male_code"]:
                d = decision("no_aplica","male_sex",("sex",))
            elif age is not None and age > p["age_above"]:
                d = decision("no_aplica","age_not_applicable",("age",))
            elif pregnant is None:
                d = unknown()
            elif pregnant is False:
                d = decision("no_cumple","negative_pregnancy",("pregnancy",))
            elif sex == p["female_code"] and age is not None:
                d = decision("cumple","pregnancy_present")
            else:
                d = decision("sin_info","applicability_unknown")
        else:
            study = value("other_study")
            if study is None:
                d = unknown()
            elif study["status"] == "window_answer":
                if not consolidated:
                    raise P2Error("window_answer_requires_consolidated")
                if (study["protocol_version"]!=protocol.version or study["start"]!=_months_before(ref,p["months"]).isoformat()
                        or study["end"]!=ref.isoformat()):
                    raise P2Error("window_answer_protocol_mismatch")
                d = truth(study["recent"],"semantic_window_answer","semantic_window_answer")
            elif study["status"] == "current":
                d = decision("cumple","current_study")
            elif study["status"] == "none_reported":
                d = decision("no_cumple","no_study_reported")
            else:
                lo,hi = _bounds(study["end"])
                cutoff = _months_before(ref,p["months"])
                if hi > ref:
                    d = decision("sin_info","date_not_established")
                elif lo >= cutoff:
                    d = decision("cumple","within_lookback")
                elif hi < cutoff:
                    # A dated participation alone proves presence, not that it was
                    # the final participation. Do not invent a termination.
                    if study["status"] == "dated":
                        d = decision("sin_info","date_not_established")
                    else:
                        d = decision("no_cumple","outside_lookback")
                else:
                    d = decision("sin_info","date_precision_at_boundary")
        decisions.append(d)

    kinds = {c.code:c.kind for c in protocol.criteria}
    if any((kinds[d.code]=="inclusion" and d.status=="no_cumple") or
           (kinds[d.code]=="exclusion" and d.status=="cumple") for d in decisions):
        result = "no_candidato"
    elif any(d.status=="sin_info" for d in decisions):
        result = "revisar"
    else:
        result = "candidato"
    return Outcome(result,tuple(decisions))
