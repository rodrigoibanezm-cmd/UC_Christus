"""Frozen independent synthetic inputs and offline reference validation."""
import hashlib
import json
from pathlib import Path
from collections import Counter

from uc_christus.fixture_privacy import approved_objective29, digest
from uc_christus.p2 import CATALOG

HERE = Path(__file__).parent
NOTES_SHA = "dc47b55e89273c4520f32e7dbfa14746f964f84359213f51cb04f4ddff3c04f9"
LABELS_SHA = "c52f29910ad33bca45351b7e16a266382cd0e833e75c5ee27ac7734b1d23cc85"
OUTCOMES = ("candidato", "no_candidato", "revisar", "entrada_invalida")
CATEGORIES = ("normal", "incompleta", "contradictoria", "limite", "defectuosa")


def frozen(name, sha):
    raw = (HERE / name).read_bytes()
    if hashlib.sha256(raw).hexdigest() != sha:
        raise ValueError("source_hash_mismatch")
    return json.loads(raw)


def inputs():
    rows = frozen("fichas.json", NOTES_SHA)
    if (len(rows) != 50 or len({r["id"] for r in rows}) != 50
            or any(set(r) != {"id", "texto_clinico"} or type(r["texto_clinico"]) is not str
                   for r in rows)):
        raise ValueError("invalid_input_cohort")
    if {digest(r["texto_clinico"]) for r in rows if r["texto_clinico"]} != approved_objective29():
        raise ValueError("unapproved_cohort")
    return rows


def labels():
    rows = frozen("respuestas_esperadas.json", LABELS_SHA)
    notes = {r["id"]: r["texto_clinico"] for r in inputs()}
    if (len(rows) != 50 or len({r["id"] for r in rows}) != 50
            or set(notes) != {r["id"] for r in rows}
            or Counter(r["categoria"] for r in rows) != dict.fromkeys(CATEGORIES, 10)):
        raise ValueError("invalid_label_cohort")
    for r in rows:
        if r["resultado_esperado"] not in OUTCOMES or set(r["criterios"]) != set(CATALOG):
            raise ValueError("invalid_label")
        for v in r["criterios"].values():
            if v["resultado"] not in ("cumple", "no_cumple", "revisar", "dato_invalido"):
                raise ValueError("unknown_label")
            q = v["evidencia_literal"]
            if q is not None and (not isinstance(q, str) or not q or q not in notes[r["id"]]):
                raise ValueError("nonliteral_reference")
    return {r["id"]: r for r in rows}


def allowed_status(code, label):
    # External labels express eligibility, not truth of the exclusion.
    # They do not distinguish favorable pregnancy from not applicable.
    if label in ("revisar", "dato_invalido"):
        return ("sin_info",)
    if CATALOG[code][0] == "inclusion":
        return (label,)
    if label == "no_cumple":
        return ("cumple",)
    return ("no_cumple", "no_aplica") if code == "embarazo" else ("no_cumple",)
