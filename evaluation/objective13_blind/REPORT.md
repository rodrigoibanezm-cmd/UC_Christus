# Evaluación ciega independiente del objetivo 13 — resultados

21-12-2026. [Protocolo pre-registrado](PROTOCOL.md) y [cohorte congelada](cases.json) en 029d03ebb23c959a6d5c30a1ec7f1a18080e891e. Motor exacto: `61a426d9d34c2ecad90b9583b2e3fd31b85212e6`; adaptador: `c8ce25aa36bf6906b32495c776410dc3e0e12b58`. El [CI ciego 50840257023](https://github.com/rodrigoibanezm-cmd/UC_Christus/actions/runs/50840257023) fue verde; sus logs y artifact contienen resultados por caso, no texto. [CI integral 50840256944](https://github.com/rodrigoibanezm-cmd/UC_Christus/actions/runs/50840256944) verde con CA1–CA7 y regresiones existentes. Se confirmó el worktree del motor congelado, huella de cohorte y ausencia de diferencias en runtime, DB, datos, etiquetas y evaluadores históricos. También se ejecutó localmente la versión pura de P1/P2, verificando los hashes de los módulos exactos contra el commit; 15/40, 95/280 y 0/90 fugas de proyección coinciden con la ejecución integral. No se cambió ningún motor ni etiqueta después de ver los resultados.

## Clasificación

| Esperado \\ Predicho | Candidato | No candidato | Revisar | Bloqueo / error |
|---|---:|---:|---:|---:|
| Candidato (10) | 0 | 0 | 10 | 0 |
| No candidato (16) | 0 | 1 | 15 | 0 |
| Revisar (14) | 0 | 0 | 14 | 0 |

Exactitud 15/40 (37,5%); criterios 95/280 (33,9%); cobertura de clasificación técnica 40/40, pero 39/40 enviados a revisión (97,5%), sólo 1 decisión categórica. Cero descartes erróneos de candidatos y cero falsos candidatos, pero 0/10 candidatos identificados como tales: **cero avisos**, no una demostración de sensibilidad clínica. De los 95 aciertos de criterio, 44 corresponden a sin_info correctamente identificado; 51/236 (21,6%) de los estados determinados del gold fueron correctamente certificados; 185/236 pasaron a sin_info. Ningún estado determinado se convirtió en otro estado determinado incorrecto y ningún sin_info etiquetado fue certificado. Se perdieron 20 condiciones adversas de exclusión o incumplimiento de inclusión anotadas (recuento por criterio, no personas). 15 de 16 no candidatos pasan a revisión, no a candidato. No se confunde fallo técnico o revisión con descarte correcto.

## Privacidad y literalidad

| Control | Resultado |
|---|---:|
| Casos evaluados / admitidos / bloqueados | 40 / 40 / 0 |
| Fragmentos sensibles anotados | 90 |
| Casos con fuga / fragmentos solapados | 0/40 / 0/90 |
| Fugas completas en comprobaciones de superficie | 0/400 |
| Citas alteradas / fallos técnicos | 0 / 0 |
| Bloqueos innecesarios de notas limpias | 0/10 |
| Proyecciones vacías | 23/40 |
| Fragmentos clínicos anotados completos / parciales / omitidos | 43 / 1 / 187 (231) |
| Citas por criterio completas / parciales / omitidas | 49 / 2 / 208 (259) |
| Llamadas al selector / costo pagado | 0 / US$0 |

Sensibles: 13/30 proyecciones vacías, 11/30 clasificaciones correctas, 84/210 criterios correctos; limpias: **10/10 proyecciones vacías**, 4/10 clasificaciones correctas, 11/70 criterios correctos. El control de fugas anotadas pasa, pero omitir contenido reduce exposición; no equivale a desidentificación universal ni a utilidad clínica. Las superficies incluyen proyección, persistencia, auditor, journal, revisión médica y trazas. Avisos no emitidos en esta cohorte: para el contenido de aviso sólo aplica la regresión original y los grupos conocidos; no afirmar validación de avisos nuevos. Independencia del autor declarada, etiquetas no revisadas por experto clínico. Las comprobaciones de superficie buscan coincidencias completas, mientras el control de offsets detecta solapes parciales; no prueban todas las posibles inferencias de identidad.

## Pérdidas por criterio

| Criterio | Aciertos | Estado determinado → sin_info | Citas completas / parciales / omitidas | Condiciones adversas no certificadas |
|---|---:|---:|---:|---:|
| edad | 10/40 | 30/38 | 7 / 1 / 32 | 3 |
| diagnostico | 13/40 | 27/35 | 8 / 0 / 29 | 3 |
| hba1c | 14/40 | 26/34 | 8 / 0 / 31 | 3 |
| embarazo | 13/40 | 27/35 | 7 / 1 / 30 | 2 |
| renal | 22/40 | 18/32 | 14 / 0 / 21 | 2 |
| insulina | 12/40 | 28/33 | 5 / 0 / 33 | 4 |
| otro_estudio | 11/40 | 29/29 | 0 / 0 / 32 | 3 |

No se contabiliza evidencia anotada omitida como fuga; la cobertura de cita por offsets no equivale a pertinencia semántica. Ejemplos sin datos personales (EST01-IB-004, EST01-IB-008): anotaciones de candidato con abreviaturas, texto separado por barras, cláusulas compuestas y formatos temporales no reconocidos por segmentación y coincidencia completa de construcción en `projection.py`. Las 10 notas limpias con proyección vacía indican que la falta de generalización excede la presencia de identificadores. EST01-IB-026 es el único no candidato correctamente clasificado, por VFG bajo umbral; aun así faltaron otras condiciones adversas. El hallazgo exige revisión de diseño de cobertura; no relajar privacidad ni modificar la cohorte posterior a la prueba.

## Dictamen técnico del evaluador (no independiente)

**Control de privacidad de la cohorte favorable y todos los gates programados verdes, pero utilidad clínica insuficiente.** El objetivo 13 permanece experimental y pendiente de dictamen independiente sobre los resultados. No recomiendo cerrar el objetivo como solución clínicamente útil con 0/10 candidatos detectados. No habilitar LLM externo, datos reales ni despliegue. El conjunto ahora es conocido y no puede reutilizarse como nueva cohorte ciega de un motor futuro. Cualquier mejora requiere objetivo autorizado, regresión sobre este conjunto y nuevo benchmark independiente antes de afirmar cierre.

[Resultados completos extraídos de los logs](RESULTADOS.json).
