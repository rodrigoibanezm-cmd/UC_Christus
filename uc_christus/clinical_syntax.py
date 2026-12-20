"""Legacy clinical syntax for P1 interpretation only; not a privacy gate."""
import re

MONTH = r"(?:enero|febrero|marzo|abril|mayo|junio|julio|agosto|septiembre|octubre|noviembre|diciembre)"
YEAR = r"(?:19|20)[0-9]{2}"
NUM = r"[0-9]{1,4}(?:[,.][0-9]{1,2})?"
INT = r"[0-9]{1,4}"
AGE = r"[0-9]{1,3}"
# Legacy exact clinical clauses, retained for regression compatibility.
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
