# Objetivo 33 — VFG aislada

## Alcance
Experimento de componente independiente y autorizado: únicamente extracción directa de VFG (incluidas notaciones explícitas TFGe/eGFR), sin extracción de otros conceptos, cálculo de VFG a partir de creatinina, clasificación integral, PostgreSQL, avisos, datos reales ni cambios en el P1/P2/P3 operativo. Se mantiene modelo y transporte Gemini de objetivos anteriores. No se modifica el componente temporal O32 ni sus datos, prompt, reglas, evaluación o Action.

O32 cerró la prueba funcional de predicado temporal con 160/160 decisiones, 160/160 normalizaciones/literalidad y 158/160 extracciones estrictas. [CI border30 51214288511](https://github.com/rodrigoibanezm-cmd/UC_Christus/actions/runs/51214288511): 59/60 extracción, 60/60 resto, 30 llamadas, 114,569 s, USD 0,01373400. Gate estricto rojo por una cita abreviada sin «el mismo» en TIME-024; no se relajan etiquetas ni se declara integración aprobada.

## Contrato
Gemini devuelve sólo un campo `vfg`: estado observed/missing/conflicting, lista de observaciones (cantidad y unidad literales; unidad null si ausente), evidencia literal contextual. La cantidad incluye signo, decimal, comparador o representación inválida; no corrige ni inventa. Una medición ausente o no atribuible al paciente no se estima. Ante múltiples valores vigentes sin resolución devuelve conflicto, no escoge por umbral.

P1 experimental (`uc_christus/renal_measurement.py`):
- Valida los rangos de cita, magnitud numérica completa y unidad contigua. Examina también la continuación de la nota para impedir recortar una unidad indexada, un signo, decimal o comparador. Conserva rango de cada magnitud y unidad, la unidad normalizada separada y el valor decimal exacto sin float.
- Distingue estados accepted, missing, conflicting, invalid, unit_missing, unit_incompatible y rejected. Signo negativo (incluido cero negativo), número mal formado, no finito, notación no admitida y magnitud acotada/approx sin valor puntual no se certifican. No se inventa máximo numérico clínico. El experimento no resuelve desigualdades como sustituto de un punto; se abstiene.
- Para VFG positiva o cero con unidad explícita admite mL/min y la notación indexada mL/min/1.73m2 siguiendo la convención *sintética preexistente* de O14/O29, conservando ambas unidades distintas. No realiza una conversión física de indexada a absoluta ni afirma equivalencia clínica; antes de un uso real requeriría decisión científica. No convierte otras unidades, incluso L/min, dentro de este alcance. Si falta la unidad, conserva magnitud, no la inventa y devuelve sin_info. La comprensión de relevancia actual y atribución al paciente sigue en Gemini y está sujeta a benchmark; la literalidad no garantiza semántica.
- P2 experimental compara exclusivamente valor certificado contra el umbral renal del protocolo versionado: menor de 30 = cumple la exclusión, 30 o más = no_cumple. Cualquier estado no certificado = sin_info. Sin clasificación de pacientes.

## Cohortes y aceptación
Primero original50 (49 llamadas por nota vacía bloqueada), después border30 (30 llamadas). 30 sintéticas nuevas: 6 magnitudes y límites, 6 unidades, 6 valores inválidos/acotados, 6 conflictos/contexto, 6 sin dato aplicable. Corpus cerrado aprobado por huella; no se envía texto arbitrario. Es exclusivamente material ficticio, sin nombres, contactos, identificadores ni datos reales; no se amplía política de privacidad operativa. El presupuesto de 15 minutos por job y una llamada por nota se mantiene.

Referencias VFG experimentales congeladas con SHA-256, separadas de inferencia. Son proyecciones manuales del implementador, no una segunda evaluación independiente. Se conservan intactas las etiquetas O29. Discrepancia prevista explícita en EST01-007 (30), EST01-018 (29,9), EST01-047 (24): etiquetas clínicas originales deciden sin unidad, mientras nueva certificación conservadora devuelve sin_info. El comparador original se informa aparte; no se cambia la etiqueta, no se cuenta concordancia como éxito y no se altera el protocolo para alcanzar la métrica. Política de unidad ausente e indexada debe ratificarse antes de integrar; cero falsa certeza es prioritaria.

Métricas separadas: extracción literal y contextual, normalización de estado/valor/unidad, decisión del predicado, literalidad, operación, uso/costo y acuerdo con etiqueta original. Gate experimental exige 100% de las métricas de componente en cada cohorte, sin eliminar casos; no implica aprobación clínica integral ni resuelve las discrepancias de política.

## Trazabilidad y reproducción
Se conserva propuesta JSON exacta acotada antes de validación, sólo del campo VFG autorizado, en artefacto privado independiente de retención 1 día. Hashes del corpus/nota/propuesta/prompt/esquema, modelo, commit y run_id. Respuestas de forma no autorizada se omiten con estado explícito y no se consideran reproducibles. No se registran payloads completos, notas como campo, secretos o razonamiento de proveedor; métricas con rangos y códigos acotados tienen retención 7 días. El runner elimina copia local. Replay valida identidad y huellas, preserva costo histórico y declara 0 llamadas nuevas.

```bash
python -m unittest evaluation.objective33.test_run
# GitHub Actions: Objective 33 - VFG only
# offline (por defecto), original50, border30
python -m evaluation.objective33.score --input objective33-inference.json --output objective33-results.json
python -m evaluation.objective33.replay --input objective33-inference.json --trace objective33-proposals.json --output objective33-replay.json
```

Evidencia local: 69 pruebas aprobadas incluidas regresiones O32. 80/80 hechos con propuestas de referencia simuladas, cero llamadas reales; tests de truncamiento de signo, cifras, decimales, unidades, comparadores, conflicto, corpus no aprobado, traza y replay. Pendiente ejecutar Action manual original50 y border30, revisar resultados reales y resolver políticas antes de integración. No se declara Gemini validado.
