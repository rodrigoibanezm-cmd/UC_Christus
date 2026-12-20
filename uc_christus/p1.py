"""P1: typed factual extraction, never study eligibility or thresholds."""
from dataclasses import dataclass, field
from decimal import Decimal
import json
import re
from typing import Protocol
from uuid import uuid4

from .privacy import CLINICAL, MONTH, NUM, YEAR, SafeNote, PrivacyBlocked, sanitize

VERSION = "p1-est01-1.1.0"
PROMPT_VERSION = "selection-1.0.0"
FIELDS = ("age", "sex", "diagnosis_type", "diagnosis_date", "hba1c", "vfg",
          "pregnancy", "insulin_current", "other_study")
MONTHS = {name: i for i, name in enumerate(MONTH[3:-1].split("|"), 1)}


class P1Error(Exception):
    """Fixed technical error codes; no provider response or clinical text."""


@dataclass(frozen=True)
class Evidence:
    start: int
    end: int
    text: str = field(repr=False)


@dataclass(frozen=True)
class Fact:
    field_code: str
    state: str
    value: object = None
    unit: str | None = None
    evidence: tuple[Evidence, ...] = field(default=(), repr=False)
    source: str = "deterministic"
    audit: dict = field(default_factory=dict)


class Selector(Protocol):
    """Trusted transport: bounded timeout, no tools, no raw data or logs."""
    model: str
    def select(self, request: dict) -> str: ...


def _json(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False)


def _date(year, month=None):
    result = {"year": int(year), "precision": "year"}
    if month is not None:
        result.update(month=MONTHS[month], precision="month")
    return result


def _number(value):
    # JSON numeric, exact to the input's at-most-two decimal places.
    return float(Decimal(value.replace(",", ".")))


def _clauses(safe):
    safe.external_payload()
    for match in CLINICAL.finditer(safe.text):
        start, end = match.span()
        literal = safe.evidence(start, end)
        # Recheck each independently transmitted fragment.
        if sanitize(literal).text != literal:
            raise PrivacyBlocked("unsafe_fragment")
        yield Evidence(start, end, literal)


def extract(safe: SafeNote, sex_code: str) -> tuple[Fact, ...]:
    """Only facts supported by complete recognized clauses. Missing != false."""
    found = {name: [] for name in FIELDS}
    uncertain = {name: [] for name in FIELDS}
    historical = {name: [] for name in FIELDS}

    def add(name, value, ev, unit=None):
        found[name].append((value, unit, ev))

    for ev in _clauses(safe):
        s = ev.text.removeprefix("Paciente:").strip()
        m = re.fullmatch(r"(?:Paciente (?:(hombre|mujer) )?de|Edad) (\d+) años\.", s)
        if m:
            add("age", int(m[2]), ev, "years")
            if m[1]:
                add("sex", "1" if m[1] == "hombre" else "2", ev)
        m = re.search(r"[Dd]iabetes mellitus tipo ([12])", s)
        if m:
            add("diagnosis_type", "E11" if m[1] == "2" else "E10", ev)
            d = re.search(rf"diagnosticada en ({MONTH}) de ({YEAR})", s)
            y = re.search(rf"desde ({YEAR})", s)
            if d:
                add("diagnosis_date", _date(d[2], d[1]), ev)
            elif y:
                add("diagnosis_date", _date(y[1]), ev)
            else:
                uncertain["diagnosis_date"].append(ev)
        m = re.search(rf"(?:HbA1c|Hemoglobina glicosilada) ({NUM})(?: %)?", s)
        if m:
            add("hba1c", _number(m[1]), ev, "%")
        m = re.search(rf"VFG (?:estimada )?({NUM}) mL/min", s)
        if m:
            add("vfg", _number(m[1]), ev, "mL/min")
        if s.startswith("Cursa embarazo de "):
            add("pregnancy", True, ev)
        elif s == "Test de embarazo negativo.":
            add("pregnancy", False, ev)
        elif s == "Embarazo no confirmado.":
            uncertain["pregnancy"].append(ev)
        if s in ("No usa insulina.", "Sin insulina.", "Insulina suspendida."):
            add("insulin_current", False, ev)
        elif s == "Usa insulina.":
            add("insulin_current", True, ev)
        elif s.startswith("Medicamentos:"):
            # The protocol explicitly permits a medication list as evidence.
            # Only the closed medication grammar reaches this branch.
            add("insulin_current", bool(re.search(r"\binsulina\b", s)), ev)
        elif s == "Uso previo de insulina.":
            historical["insulin_current"].append(ev)
        elif s == "Uso de insulina no confirmado.":
            uncertain["insulin_current"].append(ev)
        if s == "No participa en otros estudios clínicos.":
            add("other_study", {"status": "none_reported"}, ev)
        elif s.startswith("Participa actualmente en el estudio "):
            add("other_study", {"status": "current"}, ev)
        else:
            m = re.fullmatch(rf"Participó en un estudio que terminó en ({MONTH}) de ({YEAR})\.", s)
            if m:
                add("other_study", {"status": "ended", "end": _date(m[2], m[1])}, ev)
            elif s == "Participación en estudio no confirmada.":
                uncertain["other_study"].append(ev)

    facts = []
    for name in FIELDS:
        candidates = found[name]
        evidence = tuple(dict.fromkeys([c[2] for c in candidates] + uncertain[name]))
        values = {_json(c[0]) for c in candidates}
        if name == "sex" and values and sex_code in ("1", "2") and _json(sex_code) not in values:
            facts.append(Fact(name, "conflicting", evidence=evidence, audit={"reason": "metadata_conflict"}))
        elif len(values) > 1 or (values and uncertain[name]):
            facts.append(Fact(name, "conflicting", evidence=evidence, audit={"reason": "contradiction_or_uncertainty"}))
        elif not values:
            facts.append(Fact(name, "missing", evidence=evidence + tuple(historical[name]), audit={"reason": "not_established"}))
        else:
            value, unit, _ = candidates[0]
            facts.append(Fact(name, "accepted", value, unit, evidence))
    return tuple(facts)


def selection_request(fact: Fact):
    """Finite interpretation pool. Only insulin needs the optional selector
    in this dialect; deterministic contradictions never reach the model."""
    if fact.field_code != "insulin_current" or fact.state != "accepted" or not fact.evidence:
        raise P1Error("selection_not_applicable")
    evidence = [{"id": f"E{i}", "text": ev.text} for i, ev in enumerate(fact.evidence, 1)]
    for ev in evidence:
        if sanitize(ev["text"]).text != ev["text"]:
            raise PrivacyBlocked("unsafe_fragment")
    refs = [ev["id"] for ev in evidence]
    return {"request_id": str(uuid4()), "field": "insulin_current", "evidence": evidence,
            "options": [{"id": "O1", "meaning": "current_use", "evidence_ids": refs},
                        {"id": "O2", "meaning": "current_non_use", "evidence_ids": refs},
                        {"id": "O3", "meaning": "indeterminate", "evidence_ids": []}]}


def _unique(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("duplicate_key")
        result[key] = value
    return result


def validate_selection(fact: Fact, request: dict, response: str) -> Fact:
    """Strict ID-only response; backend reconstructs value and evidence."""
    try:
        if type(response) is not str or len(response) > 512:
            raise ValueError("invalid_response")
        obj = json.loads(response, object_pairs_hook=_unique)
        if (type(obj) is not dict or set(obj) != {"request_id", "selected_option_id"}
                or obj["request_id"] != request["request_id"]
                or type(obj["selected_option_id"]) is not str
                or obj["selected_option_id"] not in {o["id"] for o in request["options"]}):
            raise ValueError("invalid_response")
    except (ValueError, TypeError, KeyError, RecursionError):
        raise P1Error("invalid_selection") from None
    selected = obj["selected_option_id"]
    audit = {"request_id": request["request_id"], "selected_option_id": selected,
             "prompt_version": PROMPT_VERSION}
    if selected == "O3":
        return Fact(fact.field_code, "missing", evidence=fact.evidence,
                    source="llm_selection", audit={**audit, "reason": "model_abstention"})
    if (selected == "O1") != fact.value:
        return Fact(fact.field_code, "conflicting", evidence=fact.evidence,
                    source="llm_selection", audit={**audit, "reason": "semantic_mismatch"})
    return Fact(fact.field_code, "accepted", fact.value, fact.unit, fact.evidence,
                "llm_selection", audit)
