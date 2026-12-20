from dataclasses import replace
from datetime import date
import unittest

from uc_christus.p1 import extract
from uc_christus.privacy import sanitize
from uc_christus.p2 import CertifiedFact, P2Error, evaluate, load_protocol

PROTOCOL = load_protocol()
BASE = (
    "Paciente mujer de 50 años. Diabetes mellitus tipo 2 diagnosticada en marzo de 2020. "
    "HbA1c 7,5 %. Test de embarazo negativo. VFG 30 mL/min. "
    "No usa insulina. No participa en otros estudios clínicos."
)


def facts(raw=BASE,sex="2"):
    return tuple(CertifiedFact(f.field_code,f.state,f.value,f.unit) for f in extract(sanitize(raw),sex))


def run(raw=BASE,sex="2",protocol=PROTOCOL):
    return evaluate(protocol,facts(raw,sex))


def statuses(outcome):
    return {d.code:d.status for d in outcome.criteria}


class P2Tests(unittest.TestCase):
    def test_inclusive_numeric_boundaries(self):
        self.assertEqual(run().result,"candidato")
        for age in (40,75):
            self.assertEqual(statuses(run(BASE.replace("50 años",f"{age} años")))["edad"],"cumple")
        for age in (39,76):
            self.assertEqual(run(BASE.replace("50 años",f"{age} años")).result,"no_candidato")
        for h in ("7,5","10,0"):
            self.assertEqual(run(BASE.replace("7,5",h)).result,"candidato")
        for h in ("7,4","10,1"):
            self.assertEqual(run(BASE.replace("7,5",h)).result,"no_candidato")
        self.assertEqual(run(BASE.replace("VFG 30","VFG 29")).result,"no_candidato")

    def test_diagnosis_precision(self):
        for month,year,expected in (("noviembre",2025,"cumple"),("diciembre",2025,"sin_info"),
                                    ("enero",2026,"no_cumple"),("enero",2027,"sin_info")):
            raw = BASE.replace("marzo de 2020",f"{month} de {year}")
            self.assertEqual(statuses(run(raw))["diagnostico"],expected)
        # On a month-end reference, the entire boundary month qualifies.
        ref = replace(PROTOCOL,reference=date(2026,12,31))
        self.assertEqual(statuses(run(BASE.replace("marzo de 2020","diciembre de 2025"),protocol=ref))["diagnostico"],"cumple")
        self.assertEqual(statuses(run(BASE.replace("tipo 2","tipo 1")))["diagnostico"],"no_cumple")
        self.assertEqual(statuses(run(BASE.replace("diagnosticada en marzo de 2020","en control regular")))["diagnostico"],"sin_info")

    def test_study_lookback_precision(self):
        for month,year,expected in (("mayo",2026,"no_cumple"),("junio",2026,"sin_info"),
                                    ("julio",2026,"cumple"),("enero",2027,"sin_info")):
            raw = BASE.replace("No participa en otros estudios clínicos.",
                               f"Participó en un estudio que terminó en {month} de {year}.")
            self.assertEqual(statuses(run(raw))["otro_estudio"],expected)
        ref = replace(PROTOCOL,reference=date(2026,12,1))
        raw = BASE.replace("No participa en otros estudios clínicos.",
                           "Participó en un estudio que terminó en junio de 2026.")
        self.assertEqual(statuses(run(raw,protocol=ref))["otro_estudio"],"cumple")

    def test_pregnancy_applicability(self):
        missing = BASE.replace("Test de embarazo negativo. ","")
        self.assertEqual(statuses(run(missing))["embarazo"],"sin_info")
        self.assertEqual(statuses(run(missing.replace("50 años","51 años")))["embarazo"],"no_aplica")
        self.assertEqual(statuses(run(missing.replace("mujer","hombre"),"1"))["embarazo"],"no_aplica")
        positive = BASE.replace("Test de embarazo negativo.","Cursa embarazo de 12 semanas.")
        self.assertEqual(run(positive).result,"no_candidato")
        self.assertEqual(statuses(run(positive.replace("50 años","51 años")))["embarazo"],"no_aplica")

    def test_missing_conflicting_and_priority(self):
        missing = BASE.replace("HbA1c 7,5 %. ","")
        self.assertEqual(run(missing).result,"revisar")
        self.assertEqual(run(missing.replace("No usa insulina.","Usa insulina.")).result,"no_candidato")
        self.assertEqual(run(BASE.replace("No usa insulina.","No usa insulina. Usa insulina.")).result,"revisar")
        self.assertEqual(run(BASE.replace("No usa insulina.","Uso previo de insulina. No usa insulina.")).result,"candidato")
        self.assertEqual(run(BASE.replace("No usa insulina.","Uso previo de insulina.")).result,"revisar")

    def test_reject_invalid_contracts(self):
        fs = facts()
        for bad in (fs[:-1],fs[:-1]+(fs[0],),tuple(replace(f,unit="wrong") if f.field=="hba1c" else f for f in fs),
                    tuple(replace(f,value=True) if f.field=="age" else f for f in fs),
                    tuple(replace(f,value={"year":2025,"month":13,"precision":"month"}) if f.field=="diagnosis_date" else f for f in fs)):
            with self.assertRaises(P2Error):
                evaluate(PROTOCOL,bad)
        with self.assertRaises(P2Error):
            evaluate(replace(PROTOCOL,criteria=PROTOCOL.criteria[:-1]),fs)
        with self.assertRaises(P2Error):
            evaluate(replace(PROTOCOL,criteria=(replace(PROTOCOL.criteria[0],parameters={"field":"age","min":75,"max":40}),)+PROTOCOL.criteria[1:]),fs)
