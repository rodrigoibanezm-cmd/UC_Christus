"""Experimental temporal P1/P2: literal observations -> certified date ranges.

No diagnosis classification, eligibility aggregation, or external calls here.
A source date is an inclusive interval; relative bounds use the fixed reference.
"""
from calendar import monthrange
from dataclasses import dataclass
from datetime import date, timedelta
import re

from .p2 import _months_before, load_protocol

FIELDS = ("diagnosis_date", "other_study_date")
MONTHS = ("enero febrero marzo abril mayo junio julio agosto septiembre octubre noviembre diciembre").split()
MONTH = "|".join(MONTHS + ["setiembre"])
UNIT = r"d[ií]as?|semanas?|mes(?:es)?|a[nñ]os?"
DURATION = rf"(?:(?:hace\s+)?(?:(?:m[aá]s\s+de|menos\s+de|al\s+menos|aproximadamente|alrededor\s+de|cerca\s+de)\s+)?[0-9]+\s+(?:{UNIT}))"
# Calendar notation only, not a clinical language dictionary.
PATTERNS = (
    r"[0-9]{4}-[0-9]{1,2}-[0-9]{1,2}",
    r"[0-9]{1,2}/[0-9]{1,2}/[0-9]{4}",
    rf"[0-9]{{1,2}}\s+de\s+(?:{MONTH})\s+de\s+[0-9]{{4}}",
    r"[0-9]{4}-[0-9]{1,2}",
    r"[0-9]{1,2}/[0-9]{4}",
    rf"(?:{MONTH})\s+(?:de\s+)?[0-9]{{4}}",
    DURATION, r"anteayer|ayer|hoy", r"[0-9]{4}",
)
TOKEN = re.compile(r"(?<![\w/+\-−])(?:" + "|".join(PATTERNS) + r")(?![\w/\-−])", re.I)
RELATIVE = re.compile(rf"(?:hace\s+)?(?:(m[aá]s\s+de|menos\s+de|al\s+menos)\s+)?([0-9]+)\s+({UNIT})", re.I)


@dataclass(frozen=True)
class Interval:
    start: date
    end: date

    def json(self):
        return [self.start.isoformat(), self.end.isoformat()]


def _month(s):
    return MONTHS.index("septiembre" if s == "setiembre" else s) + 1


def temporal_core(expression):
    """Return canonical temporal token and its offsets within the literal phrase.

    An event-start preposition and elapsed-duration complement do not change
    the calendar value. Do not strip arbitrary words or temporal operators.
    """
    if TOKEN.fullmatch(expression):
        return expression, 0, len(expression)
    start = re.fullmatch(r"desde\s+(.+)", expression, re.I)
    elapsed = re.fullmatch(r"(.+?)\s+de\s+evoluci[oó]n", expression, re.I)
    if start and TOKEN.fullmatch(start[1]):
        return start[1], start.start(1), start.end(1)
    if elapsed and re.fullmatch(DURATION, elapsed[1], re.I):
        return elapsed[1], elapsed.start(1), elapsed.end(1)
    raise ValueError("expression_not_complete_or_ambiguous")


def normalize(expression, reference):
    """Parse only complete, explicit calendar notation; never invent a date."""
    token, _, _ = temporal_core(expression)
    s = token.lower()
    relative = RELATIVE.fullmatch(s)
    if s in ("hoy", "ayer", "anteayer"):
        d = reference - timedelta(days=("hoy", "ayer", "anteayer").index(s))
        return Interval(d, d)
    if relative:
        op, number, unit = relative.groups()
        n = int(number)
        if n > 1000000:
            raise ValueError("out_of_range")
        if unit.startswith(("d", "s")):
            d = reference - timedelta(days=n * (7 if unit.startswith("s") else 1))
        else:
            d = _months_before(reference, n * (12 if unit.startswith("a") else 1))
        if op and op.startswith(("más", "mas")):
            return Interval(date.min, d - timedelta(days=1))
        if op and op.startswith("al"):
            return Interval(date.min, d)
        if op:
            return Interval(d + timedelta(days=1), reference)
        return Interval(d, d)
    if re.fullmatch(DURATION, s):
        raise ValueError("unsupported_relative_qualifier")
    if re.fullmatch(r"[0-9]{4}", s):
        y = int(s)
        return Interval(date(y, 1, 1), date(y, 12, 31))
    if re.fullmatch(r"[0-9]{4}-[0-9]{1,2}(?:-[0-9]{1,2})?", s):
        parts = list(map(int, s.split("-")))
        y, m = parts[:2]
        d = parts[2] if len(parts) == 3 else None
    elif "/" in s:
        parts = list(map(int, s.split("/")))
        y, m = parts[-1], parts[-2]
        d = parts[0] if len(parts) == 3 else None
    else:
        parts = s.split()
        y, m = int(parts[-1]), _month(parts[-3] if parts[-2] == "de" else parts[-2])
        d = int(parts[0]) if len(parts) == 5 else None
    if d is not None:
        day = date(y, m, d)
        return Interval(day, day)
    return Interval(date(y, m, 1), date(y, m, monthrange(y, m)[1]))


def _literal(note, quote):
    if type(quote) is not str or not 1 <= len(quote) <= 600:
        raise ValueError("invalid_evidence")
    i = note.find(quote)
    if i < 0:
        raise ValueError("nonliteral_evidence")
    if note.find(quote, i + 1) >= 0:
        raise ValueError("nonunique_evidence")
    return [i, i + len(quote)]


def certify(note, proposal, reference):
    """Return bounded provenance, never source text, with independent field errors."""
    result = dict(state="rejected", proposal_state=None, reason="invalid_contract", interval=None, evidence=[])
    try:
        if type(proposal) is not dict or set(proposal) != {"state", "expression", "evidence"}:
            return result
        state, expr, quotes = (proposal[k] for k in ("state", "expression", "evidence"))
        if state not in ("observed", "missing", "conflicting"):
            return dict(result, reason="invalid_proposal_state")
        if type(quotes) is not list or len(quotes) > 4:
            return dict(result, reason="invalid_evidence_structure")
        result["proposal_state"] = state
        if state == "missing" and expr is None and quotes == []:
            return dict(result, state="missing", reason="missing")
        ranges = [_literal(note, q) for q in quotes]
        if len({tuple(r) for r in ranges}) != len(ranges):
            raise ValueError("duplicate_evidence")
        if state == "conflicting" and expr is None and len(ranges) >= 2:
            return dict(result, state="conflicting", reason="conflicting", evidence=ranges)
        if state != "observed" or type(expr) is not str or not 1 <= len(expr) <= 100 or len(ranges) != 1:
            return dict(result, reason="invalid_field_structure")
        # Match in the entire note to prevent certifying a substring of a date
        # or a signed/qualified duration by truncating the quote.
        a, b = ranges[0]
        if quotes[0] == expr:
            raise ValueError("evidence_without_context")
        if expr not in quotes[0]:
            raise ValueError("expression_not_in_evidence")
        phrase_positions = [m.start() for m in re.finditer(re.escape(expr), note[a:b])]
        if len(phrase_positions) != 1:
            raise ValueError("expression_not_complete_or_ambiguous")
        phrase_start = a + phrase_positions[0]
        token, offset_start, offset_end = temporal_core(expr)
        canonical = (phrase_start + offset_start, phrase_start + offset_end)
        spans = [(m.start(), m.end()) for m in TOKEN.finditer(note)
                 if m.group() == token and a <= m.start() < m.end() <= b]
        if spans != [canonical]:
            raise ValueError("expression_not_complete_or_ambiguous")
        # Preserve the exact full proposal separately from its canonical value.
        result.update(evidence=ranges, expression_range=list(canonical),
                      proposal_range=[phrase_start, phrase_start + len(expr)])
        try:
            interval = normalize(expr, reference)
            if interval.start > reference or interval.start > interval.end:
                return dict(result, state="invalid", reason="future_or_inverted_interval")
        except (ValueError, OverflowError):
            return dict(result, state="invalid", reason="invalid_temporal_value")
        return dict(result, state="accepted", reason="certified", interval=interval.json())
    except ValueError as exc:
        # Only fixed local rejection codes may leave this boundary.
        codes = {"invalid_evidence", "nonliteral_evidence", "nonunique_evidence",
                 "duplicate_evidence", "evidence_without_context",
                 "expression_not_in_evidence", "expression_not_complete_or_ambiguous"}
        reason = str(exc)
        return dict(result, reason=reason if reason in codes else "literal_or_structure_rejected")
    except TypeError:
        return dict(result, reason="invalid_field_type")


def decide(field, fact, protocol):
    """Only the time predicate, not a complete clinical criterion."""
    if fact["state"] != "accepted":
        return "sin_info"
    lo, hi = map(date.fromisoformat, fact["interval"])
    if hi > protocol.reference:
        return "sin_info"
    rules = {c.code: c.parameters for c in protocol.criteria}
    if field == "diagnosis_date":
        cutoff = _months_before(protocol.reference, rules["diagnostico"]["min_months"])
        return "cumple" if hi <= cutoff else "no_cumple" if lo > cutoff else "sin_info"
    if field == "other_study_date":
        cutoff = _months_before(protocol.reference, rules["otro_estudio"]["months"])
        return "cumple" if lo >= cutoff else "no_cumple" if hi < cutoff else "sin_info"
    raise ValueError("unknown_temporal_field")


def evaluate(note, output, protocol=None):
    protocol = protocol or load_protocol()
    if type(output) is not dict or set(output) != set(FIELDS):
        raise ValueError("invalid_temporal_envelope")
    result = {}
    for field in FIELDS:
        fact = certify(note, output[field], protocol.reference)
        result[field] = dict(fact, decision=decide(field, fact, protocol))
    return result
