"""Local, experimental de-identification; no clinical vocabulary allowlist.
Only explicit bounded identity fields are deleted. Ambiguous prose is blocked.
Statistical entity recognition is not proof of universal anonymity.
"""
from dataclasses import dataclass, field
from functools import lru_cache
import re
import unicodedata

VERSION = "privacy-local-ner-3.0.0"
MAX_CHARS = 16000

SEGMENT = re.compile(r".+?(?:[.;](?=\s|$)|(?=\r?\n|$))")
TITLE_PAIR = re.compile(r"\b[A-ZÁÉÍÓÚÜÑ][a-záéíóúüñ]+[ \t]+[A-ZÁÉÍÓÚÜÑ][a-záéíóúüñ]+\b")
IDENTITY_LABEL = re.compile(r"\b(?:nombre(?:s)?|apellido(?:s)?|m[eé]dico|contacto|rut|run|tel[eé]fono|correo|email|fono|celular|direcci[oó]n)\s*:", re.I)
IDENTITY_SIGNAL = re.compile(r"\b(?:rut|run|tel[eé]fono|celular|fono|email|correo|arroba|apellido(?:s)?|nombre(?:s)?|se llama|dr|dra)\b", re.I)
LONG_NUMBER = re.compile(r"(?:[0-9][ .,/\t()-]*){7,}")
UPPER_PAIR = re.compile(r"\b[A-ZÁÉÍÓÚÜÑ]{3,}[ \t]+[A-ZÁÉÍÓÚÜÑ]{3,}\b")
PERSONAL_MARKER = re.compile(r"[@＠]|(?:\(\s*(?:at|arroba|dot|punto)\s*\))", re.I)

@lru_cache(maxsize=1)
def _model():
    """Load pinned model locally. Never download models or send data at runtime."""
    try:
        import spacy
        import es_core_news_sm
        if spacy.__version__ != "3.8.21" or es_core_news_sm.__version__ != "3.8.0":
            raise ValueError()
        model = es_core_news_sm.load()
        if not {"ner", "morphologizer", "parser"}.issubset(model.pipe_names):
            raise ValueError()
        return model
    except Exception:
        raise PrivacyBlocked("local_detector_unavailable") from None


def _fold(value):
    return "".join(ch for ch in unicodedata.normalize("NFD", value.casefold())
                   if unicodedata.category(ch) != "Mn")


@lru_cache(maxsize=1)
def _given_names():
    # A public, independently authored name dictionary; use only membership,
    # never infer/retain gender. Spanish entries provide a second signal
    # for lowercase and homonymous given names missed by the entity model.
    try:
        from importlib.metadata import version
        from gender_guesser.detector import Detector
        if version("gender-guesser") != "0.4.0":
            raise ValueError()
        dictionary = Detector(case_sensitive=False)
        index = dictionary.COUNTRIES.index("spain")
        return frozenset(_fold(name) for name, values in dictionary.names.items()
                         if any(country[index] != " " for country in values.values()))
    except Exception:
        raise PrivacyBlocked("local_detector_unavailable") from None


# Calendar syntax, not a clinical vocabulary or whitelist of safe words.
MONTHS = ("enero febrero marzo abril mayo junio julio agosto septiembre octubre noviembre diciembre").split()
DATED_MONTH = re.compile(r"\b(?:" + "|".join(MONTHS) + r")\s+(?:de\s+)?[0-9]{4}\b", re.I)


def _analyses(text):
    try:
        return tuple(_model().pipe((text, text.lower())))
    except Exception:
        raise PrivacyBlocked("local_detector_unavailable") from None


@lru_cache(maxsize=1)
def _surnames():
    # Independent aggregate surname dictionary bundled with names 0.3.0.
    # An unfamiliar surname makes the explicit contact field unverifiable,
    # rather than risking deletion of clinical text disguised as a name.
    try:
        from importlib.metadata import version
        from importlib.resources import files
        if version("names") != "0.3.0":
            raise ValueError()
        source = files("names").joinpath("dist.all.last").read_text(encoding="ascii")
        return frozenset(_fold(line.split()[0]) for line in source.splitlines() if line.strip())
    except Exception:
        raise PrivacyBlocked("local_detector_unavailable") from None


def _ambiguous_contact(name):
    words = name.split()
    return (len(words) < 2 or _fold(words[0]) not in _given_names()
            or any(_fold(word) not in _surnames() for word in words[1:]))


def _verify_text(text):
    # Independent typed-identifier and character checks on retained prose.
    if (IDENTITY_LABEL.search(text) or IDENTITY_SIGNAL.search(text)
            or PERSONAL_MARKER.search(text) or LONG_NUMBER.search(text)
            or TITLE_PAIR.search(text) or UPPER_PAIR.search(text)):
        raise PrivacyBlocked("identity_or_ambiguous_text")
    original, lower = _analyses(text)
    dated_months = [(m.start(), m.end()) for m in DATED_MONTH.finditer(text)]
    names = _given_names()
    for t in original:
        if t.is_alpha and (_fold(t.text) in names or t.text.casefold() in MONTHS):
            if t.text.casefold() in MONTHS and any(a <= t.idx < b for a, b in dated_months):
                continue
            raise PrivacyBlocked("possible_given_name")
    # Surnames can occur alone and can also be ordinary words. Use the
    # independent surname list in person-role and referential contexts, not
    # as an allowlist of clinical tokens.
    surnames = _surnames()
    human_roles = frozenset(("paciente", "médico", "médica", "doctor", "doctora",
                             "enfermero", "enfermera", "persona", "familiar",
                             "padre", "madre", "hermano", "hermana", "tutor", "tutora"))
    for t in original:
        if not t.is_alpha or _fold(t.text) not in surnames:
            continue
        if t.pos_ in ("ADP", "DET", "PRON", "CCONJ", "SCONJ", "PART", "ADV"):
            continue
        preceding = [x.text.casefold() for x in original[max(0,t.i-3):t.i] if not x.is_space]
        if (t.text.isupper() and len(t.text) >= 3
                or (preceding and preceding[-1] in human_roles)
                or (len(preceding) >= 2 and preceding[-2] in human_roles and preceding[-1] in ("es","llamado","llamada"))
                or (preceding and preceding[-1] in ("con","por") and t.i+1 < len(original) and original[t.i+1].is_punct)):
            raise PrivacyBlocked("possible_surname")
    lower_by_offset = {t.idx: t for t in lower}
    # A single capitalized common noun or verb at a clause boundary is not
    # sufficient evidence of a name. A multiword person or a proper noun
    # in context is reason to abstain rather than guess deletion boundaries.
    for doc in (original, lower):
        for ent in doc.ents:
            if ent.label_ != "PER":
                continue
            t = ent[0]
            # Alphanumeric measurement labels are not personal names when
            # followed by a numeric measurement; raw identifier patterns
            # have already been checked independently.
            if len(ent) == 1 and not t.is_alpha and 0 < sum(ch.isdigit() for ch in t.text) <= 2 and t.i + 1 < len(doc) and doc[t.i+1].like_num:
                continue
            low = lower_by_offset.get(t.idx)
            if len(ent) > 1 and low is not None:
                counterparts = [lower_by_offset.get(token.idx) for token in ent]
                # A sequence that BOTH analyses parse as an indicative verb
                # with ordinary grammatical complements is not a person by
                # NER alone. Any proper noun or independent name signal wins.
                first = counterparts[0]
                original_tokens = {token.idx: token for token in original}
                if (first.pos_ == "VERB" and first.morph.get("Mood") == ["Ind"]
                        and original_tokens.get(t.idx) is not None
                        and original_tokens[t.idx].pos_ == "VERB"
                        and original_tokens[t.idx].morph.get("Mood") == ["Ind"]
                        and all(token is not None and token.pos_ in ("NOUN","ADJ","ADP","DET","ADV")
                                and original_tokens.get(token.idx) is not None
                                and original_tokens[token.idx].pos_ in ("NOUN","ADJ","ADP","DET","ADV")
                                and _fold(token.text) not in names and _fold(token.text) not in surnames
                                for token in counterparts[1:])):
                    continue
            if len(ent) != 1 or low is None or low.pos_ == "PROPN":
                raise PrivacyBlocked("possible_person")
            if t.pos_ == "PROPN" and low.pos_ not in ("NOUN", "ADJ", "VERB", "AUX"):
                raise PrivacyBlocked("possible_person")
            if t.pos_ == "PROPN" and low.pos_ in ("VERB", "AUX") and (t.is_sent_start or low.morph.get("Mood") in (["Sub"], ["Imp"])):
                raise PrivacyBlocked("ambiguous_statement")
    # Homonymous lowercase names can escape NER. Adjacent bare nominal
    # tokens without a separator are ambiguous independently of vocabulary.
    for left, right in zip(lower, lower[1:]):
        if (left.is_alpha and right.is_alpha
                and left.pos_ in ("NOUN", "PROPN") and right.pos_ in ("NOUN", "PROPN")
                and not text[left.idx:left.idx+len(left)].isupper()
                and not text[right.idx:right.idx+len(right)].isupper()):
            raise PrivacyBlocked("ambiguous_nominal_sequence")
    for sent in original.sents:
        # An unlabelled sequence of proper names is unsafe even if NER
        # assigned an organization or location instead of person.
        toks = [t for t in sent if not t.is_punct and not t.is_space]
        if len(toks) >= 2 and all(t.is_alpha and t.pos_ == "PROPN" for t in toks):
            raise PrivacyBlocked("ambiguous_proper_names")
    # Instructions embedded in data are never executed; reject explicit
    # imperative forms rather than passing them downstream.
    for t in lower:
        if t.dep_ == "ROOT" and t.morph.get("Mood") == ["Imp"] and t.morph.get("Person") == ["2"]:
            raise PrivacyBlocked("ambiguous_statement")

# Names are not recognizable from arbitrary prose by regex. Only the
# explicitly delimited contact suffix of the source dialect is removable.
# Unstructured name-like fields are blocked, not guessed.
NAME_WORD = r"[A-ZÁÉÍÓÚÜÑ][a-záéíóúüñ]+"
NAME = rf"{NAME_WORD}(?:[ \t]+{NAME_WORD}){{1,3}}"
EMAIL = r"[A-Za-z0-9.!#$%&'*+/=?^_{}|~-]+@[A-Za-z0-9-]+(?:\.[A-Za-z0-9-]+)+"
PHONE = r"(?:\+?56[ \t.-]*)?(?:\(?[2-9]\)?[ \t.-]*)?[0-9](?:[ \t.-]*[0-9]){6,9}"
RUT = r"(?:[0-9]{1,2}\.[0-9]{3}\.[0-9]{3}|[0-9]{7,8})[ \t]*-?[ \t]*[0-9Kk]"
CONTACT_VALUE = rf"(?:(?:teléfono|telefono|celular|fono)[ \t]*:?[ \t]*{PHONE}|(?:correo(?: electrónico)?|email)[ \t]*:?[ \t]*{EMAIL}|(?:RUT|RUN)[ \t]*:?[ \t]*{RUT})"
CONTACT_SUFFIX = re.compile(
    rf"Datos de contacto:[ \t]*(?P<name>{NAME}),[ \t]*(?i:{CONTACT_VALUE}(?:,[ \t]*{CONTACT_VALUE})*)\.[ \t\r\n]*\Z"
)
# A bare compact number could be a clinical date or value, not a
# contact. Only an explicit label or a distinctive identifier format
# is sufficient to remove it; other long numbers are blocked.
BARE_RUT = r"(?:[0-9]{1,2}\.[0-9]{3}\.[0-9]{3}|[0-9]{7,8})[ \t]*-[ \t]*[0-9Kk]"
BARE_PHONE = rf"\+56[ \t.-]*{PHONE}"
PRIVATE = re.compile(
    rf"(?:{CONTACT_VALUE}|{EMAIL}|{BARE_RUT}|{BARE_PHONE})\.(?=\s|$)",
    re.IGNORECASE,
)
SPACE = re.compile(r"[ \t\r\n]+")


class PrivacyBlocked(Exception):
    """Fixed reason only; never include the source text or matched PII."""
    def __init__(self, reason: str):
        super().__init__(reason)
        self.reason = reason


@dataclass(frozen=True)
class LiteralRange:
    safe_start: int
    safe_end: int
    original_start: int
    original_end: int


@dataclass(frozen=True)
class SafeNote:
    text: str = field(repr=False)
    ranges: tuple[LiteralRange, ...] = field(repr=False)
    removed_fields: int

    def evidence(self, start: int, end: int) -> str:
        """A citation must fit in one contiguous unchanged original range."""
        if type(start) is not int or type(end) is not int or not 0 <= start < end <= len(self.text):
            raise PrivacyBlocked("invalid_evidence_range")
        if not any(r.safe_start <= start < end <= r.safe_end for r in self.ranges):
            raise PrivacyBlocked("discontinuous_evidence")
        return self.text[start:end]

    def external_payload(self) -> dict[str, str]:
        """Minimal future P1 boundary; never serialize the local offset map."""
        checked = sanitize(self.text)
        if checked.removed_fields or checked.text != self.text:
            raise PrivacyBlocked("unsafe_payload")
        return {"text": self.text}


def sanitize(raw: str) -> SafeNote:
    if not isinstance(raw, str) or not raw or len(raw) > MAX_CHARS:
        raise PrivacyBlocked("invalid_note")
    # Reject invisible/control characters except ordinary line/word spacing.
    if any(not (ch.isprintable() or ch in "\t\r\n") for ch in raw):
        raise PrivacyBlocked("unsupported_character")
    if unicodedata.normalize("NFC", raw) != raw or unicodedata.normalize("NFKC", raw) != raw or any(
        (ch.isalpha() and "LATIN" not in unicodedata.name(ch, ""))
        or (ch.isdigit() and ch not in "0123456789")
        or unicodedata.category(ch) in ("Cf", "Co", "Cs", "Mn", "Me")
        for ch in raw
    ):
        raise PrivacyBlocked("unsupported_character")
    pos = 0
    removed = 0
    chunks: list[str] = []
    ranges: list[LiteralRange] = []
    length = 0
    previous_end = None
    while pos < len(raw):
        ws = SPACE.match(raw, pos)
        if ws:
            pos = ws.end()
            if pos == len(raw):
                break
        contact = CONTACT_SUFFIX.match(raw, pos)
        if contact:
            if not ranges or _ambiguous_contact(contact.group("name")):
                raise PrivacyBlocked("ambiguous_contact")
            removed += 1
            pos = contact.end()
            continue
        match = PRIVATE.match(raw, pos)
        if match:
            removed += 1
            previous_end = None
            pos = match.end()
            continue
        match = SEGMENT.match(raw, pos)
        if match:
            end = pos + len(match.group().rstrip())
            if end <= pos:
                raise PrivacyBlocked("unrecognized_content")
            if previous_end is not None:
                gap = raw[previous_end:pos]
                chunks.append(gap + raw[pos:end])
                old = ranges[-1]
                length += len(gap) + end - pos
                ranges[-1] = LiteralRange(old.safe_start, length, old.original_start, end)
            else:
                if chunks:
                    chunks.append(" ")
                    length += 1
                start = length
                chunks.append(raw[pos:end])
                length += end - pos
                ranges.append(LiteralRange(start, length, pos, end))
            previous_end = end
            pos = end
            continue
        raise PrivacyBlocked("unrecognized_content")
    if not ranges:
        raise PrivacyBlocked("no_safe_clinical_content")
    safe = SafeNote("".join(chunks), tuple(ranges), removed)
    _verify_text(safe.text)
    # The unchanged P1 certifies literal clauses independently. Preflight
    # the same neutral sentence boundaries before admitting a note, so a
    # context-dependent detector conflict is a privacy block, not a P1 error.
    for span in safe.ranges:
        for match in SEGMENT.finditer(safe.text, span.safe_start, span.safe_end):
            literal = match.group().strip()
            if literal and literal != safe.text:
                _verify_text(literal)
    return safe

