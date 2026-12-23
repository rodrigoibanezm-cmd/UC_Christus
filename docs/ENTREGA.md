# Entrega del problema 3 — asistente de preselección EST-01
Fecha: 22-12-2026. Código evaluado: `07dcc43cf9d6a51d80f6e6334e648b6701b5e458`. [CI de validación final](https://github.com/rodrigoibanezm-cmd/UC_Christus/actions/runs/51229414790).

## Resultado
Prototipo sintético con benchmark histórico reproducible y replay O38 condicionado a artefactos originales, circuito de admisión y privacidad, extracción semántica P1, reglas P2, journal P3, aviso local y decisión humana. MCP de solo lectura, separación de roles y tenant, PostgreSQL efímero en CI. Sin despliegue ni atención a pacientes reales.

| Indicador | Resultado |
|---|---:|
| Pruebas unitarias CI | 96/96 |
| Validación operacional | 50/50 |
| Clasificación global | 41/50 (82%) |
| Criterios | 304/308 (98,7%) |
| Falsos candidatos | 0 |
| Candidatos etiquetados descartados | 0 |
| Respuestas históricas recuperadas | 50 |
| Respaldo temporal | 1 |
| Nuevas llamadas al modelo | 0 |
| Duración del replay | 17,394 s |
| Costo incremental de inferencia | USD 0 |

El gate operacional y el gate de entrega del benchmark proyectado fueron aprobados; el gate clínico estricto permanece rechazado. La validación final reutiliza propuestas reales de Gemini ya generadas; no es una tercera evaluación ciega de extracción. Costo histórico de las propuestas utilizadas: USD 0,11563989 ($0,11528664 primaria + $0,00035325 respaldo), no equivale al costo de todo el desarrollo experimental. Se reutilizan 49 respuestas primarias más una de respaldo; una ficha vacía se bloqueó sin consulta.

## Matriz final independiente
Filas: referencia congelada; columnas: resultado del asistente.

| Referencia | Candidato | No candidato | Revisar | Entrada inválida |
|---|---:|---:|---:|---:|
| Candidato | 8 | 0 | 1 | 0 |
| No candidato | 0 | 8 | 2 | 0 |
| Revisar | 0 | 1 | 24 | 0 |
| Entrada inválida | 0 | 0 | 5 | 1 |

Ocho candidatos emitidos, todos etiquetados candidato; ocho de nueve candidatos de referencia detectados. Un caso etiquetado revisar fue no candidato por límite temporal inclusive. No confundir cero falsos candidatos con precisión global perfecta.

## Discrepancias residuales
- VFG sin unidad (EST01-007, 018, 047): el backend conserva sin_info; una candidatura y dos no candidaturas se mantienen en revisión. Política conservadora explícita y sin cambio de etiqueta. 
- EST01-015: límite exacto de seis meses incluido por la regla canónica; la etiqueta independiente espera revisión. Se conserva la discrepancia.
- EST01-016, 028, 039, 041 y 043: no hay contenido clínico evaluable según las referencias; se devolvió revisar por abstención del modelo. El sistema no convierte ausencia de nueve hechos en invalidez de documento sin evidencia adicional. No se computan criterios clínicos de las fichas etiquetadas inválidas.

## Reproducción y límites
[README](../README.md) contiene instalación y benchmark histórico de 30 etiquetas (30/30, baseline léxico 16/30; evidencia separada de la cohorte independiente). [O38](OBJETIVO38.md) contiene el protocolo de replay integral. [Resultados reales](../evaluation/objective38/results-51229414790.json) preservan métricas, casos y matriz sin notas crudas ni propuestas. Los artefactos privados originales del modelo tienen retención de un día; si expiran, la reproducción exacta necesita copias autorizadas, no se publica contenido clínico ni payloads. La integración O38 opera desde evaluation/objective38/run.py e inyecta el intérprete mediante un parche de evaluación; no constituye todavía un punto de entrada estable en el runtime. Ver [mapa de arquitectura](ARQUITECTURA.md). El proveedor vivo consolidado no fue llamado durante O38 y no se afirma su confiabilidad en datos reales. No hubo despliegue público. El estado de entrega es un prototipo de investigación con límites explícitos, no un producto clínico certificado. No se realizó una auditoría externa adicional para esta entrega.
