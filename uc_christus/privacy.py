"""Experimental local lexical privacy gate for synthetic notes only.
No clinical sentence grammar, no external model, no free-text pass-through.
Unknown vocabulary remains fail-closed; this is not universal anonymization.
"""
from dataclasses import dataclass, field
import re

VERSION = "privacy-lexical-2.0.0"
MAX_CHARS = 16000

# A conservative lexical policy, independent of clinical sentence grammar.
# This is a synthetic-only experimental gate, not a general name classifier.
# Unknown words, identifier-like tokens, ambiguous name fields and obfuscation
# block the note. Clinical meaning is not evaluated here.
WORDS = frozenset("""
a al ante antecedentes actual actuales actualmente actividad adherencia agosto abril
alimentación ambulatorio año años arterial atorvastatina ayunas baja basal buena
cada caso clínico clínica clínicos clínicas colesterol con confirmado confirmada
confirmados consulta control controlada controles conversa creatinina cursa
dato datos de del desde diabetes diagnosticada diagnosticado diagnóstico diarios
diciembre el ella él embarazo empagliflozina en enero ensayo ensayos estable
estimada estimado estudio estudios examen exámenes febrero femenina femenino
filtrado fin finalizado finalizada física físico función glargina glicemia
glicosilada glomerular glucosilada hallazgos hábitos hace hasta hemoglobina
hipertensión hombre horas historial histórico importancia insulina insulinas
julio junio la las le lesiones linagliptina lista los losartán marzo masculina
masculino mayo mañana medicamento medicamentos medicación mellitus metformina
mes meses min mujer negativa negativo niega no noche noviembre nuevos octubre
oral otros otra otro paciente para participa participado participación participó
periódicos peso pies por positiva positivo presión previo previa próxima próximo
que recibe refiere refuerzan regular relevantes renal reciente recientes rutina
se semanas septiembre sin sobre solo sólo solicita solicitan suspendida
suspendido síntomas término terminó test tipo toma tratamiento un una usa uso
utiliza varón velocidad vigente y último última últimos últimas conocida conocido
durante ausencia presente ausente desconocida desconocido habitual habituales
consignados incompleta incompleto evaluación fecha edad actualizada documentada
documentado antecedentes seguimiento crónica crónico leve moderada grave
insuficiencia renal riesgo laboratorio resultado resultados no confirmada
confirmado reportada reportado reporta informa informado informada
""".split())
ACRONYMS = frozenset(("HbA1c","A1c","DM2","DM1","E11","E10","VFG","eGFR","LDL","NPH","UI","mg","mL","mg/dL","mL/min","dL","ml","dl"))
TOKEN = re.compile(r"ABC-[0-9]{1,4}(?![A-Za-z0-9-])|[A-Za-zÁÉÍÓÚÜÑáéíóúüñ]+(?:[0-9]+[A-Za-z]*)?|[0-9]{1,4}(?:[,.][0-9]{1,2})?(?![0-9])|[.,:;/%-]")
SEGMENT = re.compile(r".+?(?:[.;](?=\s|$)|(?=\r?\n|$))")
TITLE_PAIR = re.compile(r"\b[A-ZÁÉÍÓÚÜÑ][a-záéíóúüñ]+[ \t]+[A-ZÁÉÍÓÚÜÑ][a-záéíóúüñ]+\b")
IDENTITY_LABEL = re.compile(r"\b(?:nombre|m[eé]dico|contacto|rut|run|tel[eé]fono|correo|email|fono|celular|direcci[oó]n)\s*:", re.I)
AMBIGUOUS_PATIENT = re.compile(r"\bpaciente\s*:(?!\s*(?:No|Sin|Test)\b)", re.I)

def _lexically_safe(text):
    if (TITLE_PAIR.search(text) or IDENTITY_LABEL.search(text) or AMBIGUOUS_PATIENT.search(text)
            or re.search(r"(?:[0-9][ .-]*){7,}", text)
            or re.search(r"\b(?:paciente|hombre|mujer|varón)\s+(?:abril|mayo|junio|julio)\b",text,re.I)):
        return False
    pos = 0
    previous_numeric = False
    while pos < len(text):
        ws = SPACE.match(text, pos)
        if ws:
            pos = ws.end()
            continue
        token = TOKEN.match(text, pos)
        if token is None:
            return False
        word = token.group()
        numeric = word[0].isdigit()
        if numeric and previous_numeric:
            return False
        if word[0].isalpha():
            if (word not in ACRONYMS and not word.startswith("ABC-")
                    and (word.casefold() not in WORDS or word.isupper())):
                return False
        elif not numeric and word == "-":
            # Hyphenated identity-like tokens are not admitted.
            return False
        previous_numeric = numeric
        pos = token.end()
    return True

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
        match = SEGMENT.match(raw, pos)
        if match and _lexically_safe(match.group().rstrip()):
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
    return SafeNote("".join(chunks), tuple(ranges), removed)
