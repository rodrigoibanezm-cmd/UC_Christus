"""Fail-closed local privacy gate for the synthetic EST-01 note dialect.

Only recognized clinical syntax can leave this module. No network, model,
name dictionary, patient-specific exceptions or free-text pass-through.
"""
from dataclasses import dataclass, field
import re

VERSION = "privacy-est01-1.2.0"
MAX_CHARS = 16000

MONTH = r"(?:enero|febrero|marzo|abril|mayo|junio|julio|agosto|septiembre|octubre|noviembre|diciembre)"
YEAR = r"(?:19|20)[0-9]{2}"
NUM = r"[0-9]{1,4}(?:[,.][0-9]{1,2})?"
INT = r"[0-9]{1,4}"
AGE = r"[0-9]{1,3}"
# Grammar is a positive allowlist of clinical concepts, not note IDs or labels.
# Unknown prose is blocked, never silently considered free of names.
CLINICAL = re.compile(
    r"(?:Paciente:[ \t]*)?(?:"
    + "|".join([
        rf"Control ambulatorio del [0-9]{{1,2}} de {MONTH} de {YEAR}",
        rf"Paciente (?:hombre|mujer) de {AGE} años",
        rf"Antecedentes: Diabetes mellitus tipo [12] (?:diagnosticada en {MONTH} de {YEAR}|desde {YEAR}|en control regular), hipertensión arterial",
        rf"Exámenes recientes: HbA1c {NUM} %, colesterol LDL {NUM} mg/dL",
        rf"Exámenes recientes: colesterol LDL {NUM} mg/dL, glicemia en ayunas {NUM} mg/dL",
        rf"Función renal: creatinina {NUM} mg/dL, VFG estimada {NUM} mL/min",
        rf"Medicamentos: metformina {INT} mg cada {INT} horas, (?:linagliptina {INT} mg diarios, losartán {INT} mg diarios|empagliflozina {INT} mg diarios, atorvastatina {INT} mg|insulina NPH {INT} UI en la mañana, losartán {INT} mg diarios|insulina glargina {INT} UI cada noche, losartán {INT} mg diarios)",
        rf"Cursa embarazo de {AGE} semanas",
        rf"Participó en un estudio que terminó en {MONTH} de {YEAR}",
        r"Participa actualmente en el estudio ABC-[0-9]{1,4}",
        r"Examen físico sin hallazgos relevantes",
        r"No participa en otros estudios clínicos",
        r"No usa insulina",
        r"Paciente refiere buena adherencia al tratamiento",
        r"Peso estable en los últimos controles",
        r"Pies sin lesiones al examen físico",
        r"Presión arterial controlada en la consulta",
        r"Se conversa sobre la importancia de los controles periódicos",
        r"Se refuerzan hábitos de alimentación y actividad física",
        r"Se solicitan exámenes de rutina para el próximo control",
        r"Sin insulina",
        r"Sin síntomas nuevos desde el último control",
        r"Test de embarazo negativo",
        # Additional typed standalone statements; no free-text names.
        rf"HbA1c {NUM} %",
        rf"VFG {NUM} mL/min",
        rf"Edad {AGE} años",
        rf"Paciente de {AGE} años",
        rf"Hemoglobina glicosilada {NUM}(?: %)?",
        rf"Diabetes mellitus tipo [12](?: diagnosticada en {MONTH} de {YEAR}| desde {YEAR}| en control regular)?",
        r"Usa insulina",
        r"Insulina suspendida",
        r"Uso previo de insulina",
        r"Uso de insulina no confirmado",
        r"Embarazo no confirmado",
        r"Participación en estudio no confirmada",
    ]) + r")\.(?=\s|$)"
)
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
# Conservative ambiguity guard for the structured field. This is not a name
# classifier; it rejects protocol vocabulary and clinical modifiers even in
# title case. Other source dialects require a separately validated contract.
CLINICAL_WORD = re.compile(
    r"\b(?:no|sin|con|usa|uso|utiliza|recibe|toma|tratamiento|insulina|diabetes|diab[eé]tic\w*|"
    r"embaraz\w*|gestaci[oó]n|renal|insuficiencia|enfermedad|estudio|particip\w*|"
    r"diagn[oó]stic\w*|edad|paciente|medicaci[oó]n|medicamento\w*|metformina|"
    r"glargina|nph|hba1c|vfg|glicemia|creatinina|negativ\w*|positiv\w*|"
    r"actual\w*|previo\w*|suspend\w*|antecedente\w*|refiere|presenta|niega|"
    r"hipertensi[oó]n|arterial|control|regular|examen\w*|f[ií]sico|hallazgo\w*|"
    r"colesterol|peso|estable|lesi[oó]n\w*|s[ií]ntoma\w*|presi[oó]n|adherencia|"
    r"tratad\w*|medic\w*|dosis|alerg\w*|dolor|fiebre|cr[oó]nic\w*|grave)\b",
    re.IGNORECASE,
)
PRIVATE = re.compile(
    rf"(?:{CONTACT_VALUE}|{EMAIL}|{RUT}|{PHONE})\.(?=\s|$)",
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
        match = CLINICAL.match(raw, pos)
        if match:
            end = match.end()
            if previous_end is not None:
                # Consecutive safe clauses preserve the exact original spacing.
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
        contact = CONTACT_SUFFIX.match(raw, pos)
        if contact:
            if not ranges or CLINICAL_WORD.search(contact.group("name")):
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
        raise PrivacyBlocked("unrecognized_content")
    if not ranges:
        raise PrivacyBlocked("no_safe_clinical_content")
    return SafeNote("".join(chunks), tuple(ranges), removed)
