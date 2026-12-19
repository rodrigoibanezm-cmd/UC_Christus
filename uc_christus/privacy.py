"""Fail-closed local privacy gate for the synthetic EST-01 note dialect.

Only recognized clinical syntax can leave this module. No network, model,
name dictionary, patient-specific exceptions or free-text pass-through.
"""
from dataclasses import dataclass, field
import re

VERSION = "privacy-est01-1.0.0"
MAX_CHARS = 16000

MONTH = r"(?:enero|febrero|marzo|abril|mayo|junio|julio|agosto|septiembre|octubre|noviembre|diciembre)"
YEAR = r"(?:19|20)[0-9]{2}"
NUM = r"[0-9]{1,4}(?:[,.][0-9]{1,2})?"
INT = r"[0-9]{1,4}"
AGE = r"[0-9]{1,3}"
# Grammar is a positive allowlist of clinical concepts, not note IDs or labels.
# Unknown prose is blocked, never silently considered free of names.
CLINICAL = re.compile(
    r"(?:"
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
    ]) + r")\.(?=\s|$)"
)
LETTER = r"[^\W\d_]"
NAME = rf"{LETTER}+(?:[-’']{LETTER}+)*(?:[ \t]+{LETTER}+(?:[-’']{LETTER}+)*){{0,7}}"
EMAIL = r"[A-Za-z0-9.!#$%&'*+/=?^_{}|~-]+@[A-Za-z0-9-]+(?:\.[A-Za-z0-9-]+)+"
PHONE = r"(?:\+?56[ \t.-]*)?(?:\(?[2-9]\)?[ \t.-]*)?[0-9](?:[ \t.-]*[0-9]){6,9}"
RUT = r"(?:[0-9]{1,2}\.[0-9]{3}\.[0-9]{3}|[0-9]{7,8})[ \t]*-?[ \t]*[0-9Kk]"
CONTACT_VALUE = rf"(?:(?:teléfono|telefono|celular|fono)[ \t]*:?[ \t]*{PHONE}|(?:correo(?: electrónico)?|email)[ \t]*:?[ \t]*{EMAIL}|(?:RUT|RUN)[ \t]*:?[ \t]*{RUT})"
# A contact field must have a known delimiter. Do not remove a whole arbitrary
# line that might contain clinical evidence. Invalid check digits are still PII.
PRIVATE = re.compile(
    rf"(?:Datos de contacto:[ \t]*{NAME},[ \t]*{CONTACT_VALUE}(?:,[ \t]*{CONTACT_VALUE})*"
    rf"|(?:Nombre(?: del paciente)?|Paciente|Médico(?: tratante)?|Doctor(?:a)?|Dr\.|Dra\.)[ \t]*:[ \t]*{NAME}"
    rf"|{CONTACT_VALUE}|{EMAIL}|{RUT}|{PHONE})\.(?=\s|$)",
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
