"""P1: typed factual extraction, never study eligibility or thresholds."""
from dataclasses import dataclass, field
from decimal import Decimal
import json
import re
from typing import Protocol
from uuid import uuid4

from .privacy import SEGMENT, SafeNote, PrivacyBlocked, sanitize
from .clinical_syntax import CLINICAL, MONTH, NUM, YEAR

VERSION = "p1-est01-2.0.0"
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
    for span in safe.ranges:
        for match in SEGMENT.finditer(safe.text, span.safe_start, span.safe_end):
            literal = match.group().strip()
            if not literal:
                continue
            start = match.start() + len(match.group()) - len(match.group().lstrip())
            end = start + len(literal)
            if safe.evidence(start, end) != literal or sanitize(literal).text != literal:
                raise PrivacyBlocked("unsafe_fragment")
            yield Evidence(start, end, literal)


def _variable_clause(s, ev, add, uncertain, historical):
    """Recognize bounded clinical statements; ambiguous mentions stay unknown.
    No thresholds or eligibility decisions. Never infer from a substring alone.
    """
    t = s.rstrip(".").strip().casefold()
    m = re.fullmatch(r"(?:paciente )?(hombre|mujer|varón|femenina|masculino)(?: de|,)?\s+(\d{1,3})\s*(?:años|a)", t)
    if m:
        add("age", int(m[2]), ev, "years")
        add("sex", "1" if m[1] in ("hombre","varón","masculino") else "2", ev)
        return
    m = re.fullmatch(rf"(diabetes mellitus tipo [12]|dm[12]|e1[01])(?: (?:diagnosticad[ao] en|conocida desde|desde) (?:({MONTH}) de )?({YEAR}))?", t)
    if m:
        add("diagnosis_type", "E10" if m[1] in ("dm1","e10","diabetes mellitus tipo 1") else "E11", ev)
        if m[3]:
            add("diagnosis_date", _date(m[3],m[2]), ev)
        else:
            uncertain["diagnosis_date"].append(ev)
        return
    m = re.fullmatch(rf"(?:hba1c|a1c|hemoglobina glicosilada|hemoglobina glucosilada)(?: actual)?\s*[:=]?\s*({NUM})\s*%?",t)
    if m:
        add("hba1c",_number(m[1]),ev,"%")
        return
    m = re.fullmatch(rf"(?:vfg(?: estimada)?|egfr|filtrado glomerular)\s*[:=]?\s*({NUM})\s*ml/min",t)
    if m:
        add("vfg",_number(m[1]),ev,"mL/min")
        return
    if t in ("embarazo confirmado","test de embarazo positivo","embarazo positivo"):
        add("pregnancy",True,ev)
        return
    if t in ("embarazo negativo","test de embarazo negativo"):
        add("pregnancy",False,ev)
        return
    if t in ("no recibe insulina","no utiliza insulina","niega uso de insulina","niega uso actual de insulina","tratamiento oral, sin insulina","sólo metformina; no recibe insulina"):
        add("insulin_current",False,ev)
        return
    if t in ("recibe insulina","utiliza insulina","uso actual de insulina"):
        add("insulin_current",True,ev)
        return
    if re.fullmatch(r"medicamentos: (?:metformina|losartán|linagliptina|empagliflozina|atorvastatina)(?:, (?:metformina|losartán|linagliptina|empagliflozina|atorvastatina))*",t):
        add("insulin_current",False,ev)
        return
    if t in ("no participa en ensayos clínicos","niega participación en ensayos clínicos","sin ensayos clínicos en los últimos 12 meses","niega participación en ensayos clínicos durante el último año"):
        add("other_study",{"status":"none_reported"},ev)
        return
    m = re.fullmatch(rf"participó en un (?:estudio|ensayo) clínico que terminó en ({MONTH}) de ({YEAR})",t)
    if m:
        add("other_study",{"status":"ended","end":_date(m[2],m[1])},ev)
        return
    # A relevant but unsupported statement may contradict an accepted fact.
    # Mark uncertainty rather than extracting a value from partial context.
    markers = {
        "age":r"\b(?:edad|años)\b",
        "sex":r"\b(?:hombre|mujer|varón|femenina|masculino)\b",
        "diagnosis_type":r"\b(?:diabetes|dm[12]|e1[01])\b",
        "diagnosis_date":r"\b(?:diabetes|dm[12]|e1[01])\b",
        "hba1c":r"\b(?:hba1c|a1c|hemoglobina)\b",
        "vfg":r"\b(?:vfg|egfr|filtrado|renal)\b",
        "pregnancy":r"\bembarazo\b",
        "insulin_current":r"\b(?:insulina|medicamentos|medicación)\b",
        "other_study":r"\b(?:estudio|estudios|ensayo|ensayos)\b",
    }
    for field, pattern in markers.items():
        if re.search(pattern,t):
            uncertain[field].append(ev)


def extract(safe: SafeNote, sex_code: str) -> tuple[Fact, ...]:
    """Only facts supported by complete recognized clauses. Missing != false."""
    found = {name: [] for name in FIELDS}
    uncertain = {name: [] for name in FIELDS}
    historical = {name: [] for name in FIELDS}

    def add(name, value, ev, unit=None):
        found[name].append((value, unit, ev))

    for ev in _clauses(safe):
        s = ev.text.removeprefix("Paciente:").strip().rstrip(".;") + "."
        if not CLINICAL.fullmatch(s):
            _variable_clause(s, ev, add, uncertain, historical)
            continue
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
        elif name == "sex" and not values and not uncertain[name] and sex_code in ("1", "2"):
            facts.append(Fact(name, "accepted", sex_code, source="metadata",
                              audit={"reason":"structured_sex_code","field":"biological_sex_code"}))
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
