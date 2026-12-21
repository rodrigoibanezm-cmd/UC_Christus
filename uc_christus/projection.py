"""Versioned positive EST-01 projection. RAW is read only by the local constructor.

Patterns recognize complete bounded statements, not arbitrary substrings of prose.
A capture may omit irrelevant, explicitly typed context only after the entire
statement has been recognized. Unknown relevant context vetoes certification.
"""
from dataclasses import dataclass, field
from decimal import Decimal
import json
import re
import unicodedata

from .clinical_syntax import CLINICAL, MONTH, YEAR, NUM, INT, AGE

VERSION = "privacy-positive-est01-4.0.0"
MAX_CHARS = 16000
FIELDS = ("age", "sex", "diagnosis_type", "diagnosis_date", "hba1c", "vfg",
          "pregnancy", "insulin_current", "other_study")
MONTHS = {name: i for i, name in enumerate(MONTH[3:-1].split("|"), 1)}
UNITS = {"age": "years", "hba1c": "%", "vfg": "mL/min"}
SEGMENT = re.compile(r"[^\r\n]+?(?:[.;](?=\s|$)|(?=\r?\n|$))")
# These are contextual VETOES, not word allowlists or identity detectors.
IDENTITY = re.compile(r"\b(?:datos de contacto|nombre(?:s)?|apellido(?:s)?|rut|run|tel[eé]fono|fono|correo|e-?mail|"
                      r"celular|direcci[oó]n|ficha|usuario|identificador|nacimiento|m[eé]dico|m[eé]dica|"
                      r"doctor(?:a)?|contacto|se llama|identidad|iniciales)\b\s*(?:[:=]|\b)", re.I)
THIRD = re.compile(r"\b(?:madre|padre|herman[oa]|hij[oa]|abuel[oa]|espos[oa]|pareja|familiar|"
                   r"acompañante|tercero|otro paciente|tutor(?:a)?)\b", re.I)
CONTACT_SCOPE = re.compile(r"\b(?:datos de contacto|contacto|identidad)\s*:", re.I)
PATIENT_RESET = re.compile(r"^(?:paciente (?:hombre|mujer|varón|de)|paciente (?:refiere|niega))", re.I)
MARKERS = {
    "age": r"\bedad\b|\b(?:\d{1,3}\s+años|paciente.{0,40}años)\b",
    "sex": r"\b(?:hombre|mujer|varón|femenina|masculino|sexo)\b",
    "diagnosis_type": r"\b(?:diabetes|dm[12]|e1[01])\b",
    "diagnosis_date": r"\b(?:diabetes|dm[12]|e1[01])\b",
    "hba1c": r"\b(?:hba1c|a1c|hemoglobina\s+g(?:li|lu)cosilada)\b",
    "vfg": r"\b(?:vfg|egfr|filtrado glomerular|insuficiencia renal)\b",
    "pregnancy": r"\b(?:embarazo|embarazada|gestaci[oó]n)\b",
    "insulin_current": r"\b(?:insulina|medicamentos|medicaci[oó]n)\b",
    "other_study": r"\b(?:estudio(?:s)?|ensayo(?:s)?)\s*(?:cl[ií]nic[oa]s?|que|abc-|est-|$)|\bparticip(?:a|ó|ación)\b",
}
MARKERS = {k: re.compile(v, re.I) for k,v in MARKERS.items()}
# Medication list format from the protocol's closed synthetic dialect.
# No arbitrary names, numbers of arbitrary length, or free text.
MED = rf"(?:metformina {INT} mg cada {INT} horas|linagliptina {INT} mg diarios|losartán {INT} mg diarios|empagliflozina {INT} mg diarios|atorvastatina {INT} mg|insulina (?:NPH {INT} UI en la mañana|glargina {INT} UI cada noche))"
MED_UNDOSED = r"(?:metformina|losartán|linagliptina|empagliflozina|atorvastatina|insulina)"

class PrivacyBlocked(Exception):
    def __init__(self, reason: str):
        self.reason = reason
        super().__init__(reason)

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

@dataclass(frozen=True)
class LiteralRange:
    safe_start: int
    safe_end: int
    original_start: int
    original_end: int

@dataclass(frozen=True)
class Match:
    start: int
    end: int
    values: tuple
    # Value None means explicit uncertainty, not a negative fact.
    historical: bool = False

def _date(year, month=None):
    return {"year": int(year), **({"month": MONTHS[month.casefold()], "precision":"month"}
                                 if month else {"precision":"year"})}

def _number(value):
    return float(Decimal(value.replace(",", ".")))

def _matches(clause):
    """Complete clinical statements with exact quote groups and typed values.
    Does not decide context across clauses; that is the local constructor's job.
    All output spans are rescanned against this grammar before use.
    """
    def match(pattern, values, historical=False):
        m = re.fullmatch(pattern + r"(?P<terminal>[.;]?)", clause, re.I)
        if not m:
            return None
        a,b = m.span("cite")
        if b == m.start("terminal"):
            b = m.end("terminal")
        return Match(a,b,tuple(values(m)),historical)
    boolean = lambda name, value: lambda m: [(name,value)]
    rules = [
        (rf"(?P<cite>(?:paciente )?(?P<sex>hombre|mujer|varón|femenina|masculino)(?: de|,)?\s+(?P<age>{AGE})\s*(?:años|a))",
         lambda m: [("age",int(m["age"])),("sex","1" if m["sex"].casefold() in ("hombre","varón","masculino") else "2")],False),
        (rf"(?P<cite>(?:paciente de|edad)\s+(?P<age>{AGE})\s+años)",lambda m:[("age",int(m["age"]))],False),
        (rf"(?:antecedentes:\s*)?(?P<cite>(?P<dx>diabetes(?: mellitus)? tipo [12]|dm[12]|e1[01])(?: (?:diagnosticad[ao] en|conocida desde|desde|diagnosticad[ao] desde) (?:(?P<month>{MONTH}) de )?(?P<year>{YEAR})| en control regular)?)(?:, hipertensión arterial)?",
         lambda m:[("diagnosis_type","E10" if m["dx"].casefold() in ("dm1","e10","diabetes tipo 1","diabetes mellitus tipo 1") else "E11"),("diagnosis_date",_date(m["year"],m["month"]) if m["year"] else None)],False),
        (rf"(?:exámenes recientes:\s*)?(?P<cite>(?:hba1c|a1c|hemoglobina glicosilada|hemoglobina glucosilada)(?: actual)?\s*[:=]?\s*(?P<n>{NUM})(?:\s*%)?)(?:, colesterol LDL {NUM} mg/dL)?",
         lambda m:[("hba1c",_number(m["n"]))],False),
        (rf"(?:función renal:\s*creatinina {NUM} mg/dL,\s*)?(?P<cite>(?:vfg(?: estimada)?|egfr|filtrado glomerular)\s*[:=]?\s*(?P<n>{NUM})\s*ml/min)",
         lambda m:[("vfg",_number(m["n"]))],False),
        (rf"(?P<cite>cursa embarazo)(?: de {AGE} semanas)?",boolean("pregnancy",True),False),
        (r"(?P<cite>embarazo confirmado|test de embarazo positivo|embarazo positivo)",boolean("pregnancy",True),False),
        (r"(?P<cite>embarazo negativo|test de embarazo negativo|no está embarazada)",boolean("pregnancy",False),False),
        (r"(?P<cite>embarazo no confirmado)",boolean("pregnancy",None),False),
        (r"(?P<cite>(?:actualmente )?(?:no usa insulina|sin insulina|insulina suspendida|no recibe insulina|no utiliza insulina|niega uso de insulina|niega uso actual de insulina))",boolean("insulin_current",False),False),
        (r"(?P<cite>(?:actualmente )?(?:usa insulina|recibe insulina|utiliza insulina|uso actual de insulina))",boolean("insulin_current",True),False),
        (r"(?P<cite>tratamiento oral, sin insulina|sólo metformina; no recibe insulina)",boolean("insulin_current",False),False),
        (r"(?:usaba insulina|uso previo de insulina),\s*(?P<cite>actualmente no usa insulina)",boolean("insulin_current",False),False),
        (r"(?P<cite>uso previo de insulina|usaba insulina)",boolean("insulin_current",None),True),
        (r"(?P<cite>uso de insulina no confirmado)",boolean("insulin_current",None),False),
        # Recognize only the closed complete list format, not partial lists.
        (rf"(?P<cite>(?:medicamentos:|lista completa de medicamentos:) {MED}(?:, {MED}){{0,9}})",lambda m:[("insulin_current",bool(re.search(r"\binsulina\b",m["cite"],re.I)))],False),
        (rf"(?P<cite>(?:medicamentos:|lista completa de medicamentos:) {MED_UNDOSED}(?:, {MED_UNDOSED}){{0,9}})",lambda m:[("insulin_current",bool(re.search(r"\binsulina\b",m["cite"],re.I)))],False),
        (r"(?P<cite>no participa en otros estudios clínicos|no participa en ensayos clínicos|niega participación en ensayos clínicos|sin ensayos clínicos en los últimos 12 meses|niega participación en ensayos clínicos durante el último año)",lambda m:[("other_study",{"status":"none_reported"})],False),
        (r"(?P<cite>participa actualmente en otro (?:estudio|ensayo)(?: clínico)?)",lambda m:[("other_study",{"status":"current"})],False),
        (rf"(?P<cite>participó en (?:un|otro) (?:estudio|ensayo)(?: clínico)? que terminó en (?P<month>{MONTH}) de (?P<year>{YEAR}))",lambda m:[("other_study",{"status":"ended","end":_date(m["year"],m["month"])})],False),
        (r"(?P<cite>participación en estudio no confirmada)",boolean("other_study",None),False),
    ]
    for pattern, values, historical in rules:
        result = match(pattern,values,historical)
        if result:
            if clause.casefold().startswith("medicamentos:") and result.values==(("insulin_current",False),):
                # A negative is warranted only by the closed complete original
                # list format or an explicitly complete list. Arbitrary partial
                # lists (even familiar drugs) do not establish non-use.
                if not CLINICAL.fullmatch(clause.rstrip(".;")+"."):
                    return None
            return result
    # Explicit patient heading is ambiguous as a name field; permit only
    # ordinary lower/sentence-case clinical assertion, never Title Case.
    heading = re.fullmatch(r"Paciente:\s*(.+)", clause, re.S)
    if heading and not re.match(r"(?:[A-ZÁÉÍÓÚÑ][a-záéíóúñ]+\s+){1,}[A-ZÁÉÍÓÚÑ]", heading[1]):
        sub = _matches(heading[1])
        if sub and all(k in ("insulin_current","pregnancy","other_study") for k,_ in sub.values):
            return Match(heading.start(1)+sub.start,heading.start(1)+sub.end,sub.values,sub.historical)
    return None

def _encoded(value):
    return json.dumps(value,sort_keys=True,separators=(",",":"),allow_nan=False)

def _valid_raw(raw):
    if not isinstance(raw,str) or not raw.strip() or len(raw)>MAX_CHARS:
        raise PrivacyBlocked("invalid_note")
    if (any(not(ch.isprintable() or ch in "\t\r\n") for ch in raw)
        or unicodedata.normalize("NFC",raw)!=raw or unicodedata.normalize("NFKC",raw)!=raw
        or any((ch.isalpha() and "LATIN" not in unicodedata.name(ch,""))
               or (ch.isdigit() and ch not in "0123456789")
               or unicodedata.category(ch) in ("Cf","Co","Cs","Mn","Me") for ch in raw)):
        raise PrivacyBlocked("unsupported_character")

def validate_value(name,value):
    """Closed value schema; no bool-as-int, arbitrary keys or free strings."""
    def date(d):
        return (type(d) is dict and type(d.get("year")) is int and 1900<=d["year"]<=2099
                and ((set(d)=={"year","precision"} and d["precision"]=="year")
                     or (set(d)=={"year","month","precision"} and d["precision"]=="month"
                         and type(d["month"]) is int and 1<=d["month"]<=12)))
    if name=="age":
        ok=type(value) is int and 0<=value<=999
    elif name=="sex":
        ok=type(value) is str and value in ("1","2")
    elif name=="diagnosis_type":
        ok=type(value) is str and value in ("E10","E11")
    elif name=="diagnosis_date":
        ok=date(value)
    elif name in ("hba1c","vfg"):
        ok=type(value) in (float,int) and 0<=value<=9999.99 and Decimal(str(value)).as_tuple().exponent>=-2
    elif name in ("pregnancy","insulin_current"):
        ok=type(value) is bool
    elif name=="other_study":
        ok=(type(value) is dict and ((set(value)=={"status"} and value["status"] in ("current","none_reported"))
            or (set(value)=={"status","end"} and value["status"]=="ended" and date(value["end"]))))
    else:
        ok=False
    if not ok:
        raise PrivacyBlocked("invalid_projected_value")

REASONS = {"not_established","context_not_established","context_conflict_unprojectable",
           "contradiction_or_uncertainty"}
@dataclass(frozen=True)
class SafeNote:
    # Only cited spans; space is non-citable separator/empty-projection sentinel
    # for the existing nonempty DB column. No original residual text.
    text: str = field(repr=False)
    ranges: tuple[LiteralRange,...] = field(repr=False)
    facts: tuple[Fact,...] = field(repr=False)

    def evidence(self,start,end):
        if (type(start) is not int or type(end) is not int or not 0<=start<end<=len(self.text)
            or not any(r.safe_start<=start<end<=r.safe_end for r in self.ranges)):
            raise PrivacyBlocked("invalid_evidence_range")
        return self.text[start:end]

    def projection_payload(self):
        """Local typed projection; NEVER a selector/provider payload."""
        if (type(self.text) is not str or type(self.ranges) is not tuple or type(self.facts) is not tuple
            or any(type(f) is not Fact for f in self.facts) or tuple(f.field_code for f in self.facts)!=FIELDS):
            raise PrivacyBlocked("invalid_projection_fields")
        # All text must consist of the exact cited grammar spans and controlled separators.
        cursor=0
        ranges={}
        for i,r in enumerate(self.ranges):
            if (type(r) is not LiteralRange or any(type(n) is not int for n in
                    (r.safe_start,r.safe_end,r.original_start,r.original_end))
                or r.original_start<0 or r.original_end-r.original_start!=r.safe_end-r.safe_start
                or r.safe_start!=cursor+(1 if i else 0) or r.safe_end<=r.safe_start
                or r.safe_end>len(self.text)
                or (i and (self.text[cursor:r.safe_start]!=" " or r.original_start<self.ranges[i-1].original_end))):
                raise PrivacyBlocked("invalid_projection_range")
            literal=self.text[r.safe_start:r.safe_end]
            m=_matches(literal)
            if not m or (m.start,m.end)!=(0,len(literal)):
                raise PrivacyBlocked("unauthorized_quote")
            ranges[(r.safe_start,r.safe_end)]=(literal,m)
            cursor=r.safe_end
        if (self.ranges and cursor!=len(self.text)) or (not self.ranges and self.text!=" "):
            raise PrivacyBlocked("unprojected_text")
        output=[]
        used=set()
        for f in self.facts:
            if (type(f) is not Fact or f.source!="deterministic" or f.state not in ("accepted","missing","conflicting")
                or type(f.audit) is not dict or type(f.evidence) is not tuple or any(type(e) is not Evidence for e in f.evidence)):
                raise PrivacyBlocked("invalid_projected_fact")
            if f.unit!=(UNITS.get(f.field_code) if f.state=="accepted" else None):
                raise PrivacyBlocked("invalid_projected_unit")
            if f.state=="accepted":
                validate_value(f.field_code,f.value)
                if not f.evidence or f.audit:
                    raise PrivacyBlocked("unverified_fact")
            elif (f.value is not None or set(f.audit)!={"reason"} or
                  f.audit["reason"] not in REASONS or
                  (f.state=="conflicting" and (len(f.evidence)<2 or f.audit["reason"]!="contradiction_or_uncertainty")) or
                  (f.audit["reason"]=="context_conflict_unprojectable" and (f.evidence or f.state!="missing"))):
                raise PrivacyBlocked("invalid_projected_state")
            citations=[]
            seen=set()
            supported=[]
            for e in f.evidence:
                key=(e.start,e.end)
                if (type(e) is not Evidence or key not in ranges or key in seen or ranges[key][0]!=e.text):
                    raise PrivacyBlocked("invalid_projected_evidence")
                options=dict(ranges[key][1].values)
                if f.field_code not in options or (f.state=="accepted" and options[f.field_code]!=f.value):
                    raise PrivacyBlocked("evidence_value_mismatch")
                supported.append(options[f.field_code])
                used.add(key)
                seen.add(key)
                citations.append({"text":e.text,"start":e.start,"end":e.end})
            if f.state=="conflicting" and len({_encoded(x) for x in supported})<2:
                raise PrivacyBlocked("unverified_conflict")
            if f.state=="missing" and any(x is not None for x in supported):
                raise PrivacyBlocked("unverified_missing")
            output.append({"field":f.field_code,"state":f.state,"value":f.value,"unit":f.unit,
                           "reason":f.audit.get("reason"),"evidence":citations})
        if used!=set(ranges):
            raise PrivacyBlocked("unused_projection_text")
        # Return fresh value objects; avoid mutable alias of typed fact fields.
        return json.loads(_encoded({"facts":output}))

def sanitize(raw):
    """Local-only exact-surface projection and context veto.
    No detector or language model is a positive authorization mechanism.
    """
    _valid_raw(raw)
    found={k:[] for k in FIELDS}
    unresolved=set()
    contact=False
    third=False
    continuation=False
    for segment in SEGMENT.finditer(raw):
        clause=segment.group().strip()
        if not clause:
            continue
        start=segment.start()+len(segment.group())-len(segment.group().lstrip())
        marker_fields={k for k,p in MARKERS.items() if p.search(clause)}
        if CONTACT_SCOPE.search(clause) or re.fullmatch(r"(?:paciente|nombre|apellido|rut|run|ficha|usuario|correo|teléfono|médico|dirección)\s*:",clause,re.I):
            contact=True
        # Never resume from a contact section on an ambiguous delimiter.
        # A third-party clause vetoes until the patient is re-established.
        if third and PATIENT_RESET.match(clause) and not THIRD.search(clause):
            third=False
        if THIRD.search(clause):
            third=True
        if contact:
            # Contact scope is deliberately terminal; possible clinical
            # mentions within it cannot authorize or reverse a value.
            unresolved.update(marker_fields)
            continue
        if continuation and not PATIENT_RESET.match(clause):
            unresolved.update(marker_fields)
            continuation=not clause.endswith((".", ";"))
            continue
        continuation=False
        if IDENTITY.search(clause) or third or "@" in clause:
            unresolved.update(marker_fields)
            continue
        m=_matches(clause)
        if not m:
            unresolved.update(marker_fields)
            continuation=(not clause.endswith((".", ";")) or bool(re.fullmatch(r"(?:no|niega|sin|posible|duda)[.;]?",clause,re.I)))
            continue
        if m.historical:
            # History alone is not a current state; never negate current facts.
            continue
        for k,v in m.values:
            found[k].append((v,start+m.start,start+m.end))
    specs=[]
    for name in FIELDS:
        candidates=found[name]
        values={_encoded(v) for v,_,_ in candidates if v is not None}
        uncertainty=any(v is None for v,_,_ in candidates)
        if name in unresolved:
            state="missing"; value=None; refs=()
            reason="context_conflict_unprojectable" if candidates else "context_not_established"
        elif len(values)>1 or (values and uncertainty):
            state="conflicting";value=None
            refs=tuple(dict.fromkeys((a,b) for _,a,b in candidates)); reason="contradiction_or_uncertainty"
        elif values:
            state="accepted";value=next(v for v,_,_ in candidates if v is not None)
            refs=tuple(dict.fromkeys((a,b) for v,a,b in candidates if v is not None));reason=None
        else:
            state="missing";value=None
            refs=tuple(dict.fromkeys((a,b) for _,a,b in candidates));reason="not_established"
        specs.append((name,state,value,refs,reason))
    positions=sorted({ref for _,_,_,refs,_ in specs for ref in refs})
    ranges=[]; chunks=[]; evidence={}; pos=0
    for a,b in positions:
        if ranges and a<ranges[-1].original_end:
            # Ambiguous overlapping spans are not serialized.
            raise PrivacyBlocked("overlapping_projection")
        if chunks:
            pos+=1
        literal=raw[a:b]
        e=Evidence(pos,pos+len(literal),literal)
        ranges.append(LiteralRange(e.start,e.end,a,b))
        chunks.append(literal);evidence[(a,b)]=e;pos=e.end
    facts=tuple(Fact(name,state,value,UNITS.get(name) if state=="accepted" else None,
                     tuple(evidence[r] for r in refs),audit={"reason":reason} if reason else {})
                for name,state,value,refs,reason in specs)
    safe=SafeNote(" ".join(chunks) if chunks else " ",tuple(ranges),facts)
    safe.projection_payload()
    return safe
