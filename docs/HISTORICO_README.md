# Histórico de evaluación — EST-01

Este documento recoge resultados históricos, no el estado vigente. Consulta [README actual](../README.md) y [entrega O38](ENTREGA.md).

## Resultados históricos del benchmark fijo (objetivo 8)

Fuente: 30 etiquetas oficiales, 10 candidato / 14 no candidato / 6 revisar, y 60 notas sintéticas procesadas antes de abrir las etiquetas. [CI de benchmark 50671566362](https://github.com/rodrigoibanezm-cmd/UC_Christus/actions/runs/50671566362) y [reporte JSON de CA1–CA7](../evaluation/results.json). No es un conjunto ciego: el corpus y las etiquetas ya habían sido auditados; no acredita generalización clínica.

| Métrica | Determinista | Selector simulado | Baseline lexical |
|---|---:|---:|---:|
| Exactitud de clasificación | 30/30 (100%) | 30/30 (100%) | 16/30 (53,3%) |
| Criterios correctos | 210/210 | 210/210 | No aplica |
| Candidatos descartados erróneamente | 0/10 | 0/10 | 0/10 |
| Recall de candidato | 10/10 | 10/10 | 10/10 |

La exactitud mide las tres clases, no sólo detección de candidato. El control crítico CA1 mide falsos descartes por separado. El baseline usa palabras clave positivas de exclusión y presencia de DM2/HbA1c; reconoce negaciones explícitas de insulina, pero no interpreta umbrales, temporalidad ni todos los faltantes. No es un comparador optimizado ni un sistema clínico alternativo.

Matriz del baseline (filas: esperado; columnas: candidato, no_candidato, revisar): candidato 10/0/0; no_candidato 8/5/1; revisar 5/0/1. La matriz histórica del asistente era diagonal 10/14/6.

### Tres errores observados (baseline)

- NOTA-005: predijo candidato, esperado no candidato. Detectó HbA1c como palabra pero no su valor fuera del intervalo.
- NOTA-044: predijo candidato, esperado no candidato. No evaluó VFG inferior a 30.
- NOTA-015: predijo candidato, esperado revisar. No exigió información sobre otro estudio.

No se observaron errores de clasificación ni de criterio del asistente en estas 30 etiquetas; no se inventan tres errores del asistente. Las pruebas adversariales muestran límites: prosa no reconocida se bloquea, hechos contradictorios quedan sin certificación y selección abstencionista produce incertidumbre. Un médico debe verificar la nota original y el protocolo antes de cualquier decisión.

### Aporte histórico del selector y costo

58 llamadas simuladas en 60 notas; cero cambios de clasificación frente al modo determinista. El simulador no es un LLM real. No hay proveedor contratado ni llamadas externas; costo pagado US$0 total, US$0 por nota (no incluye cómputo local). P3 registra costo cero en modo sin llamadas y costo desconocido cuando no hay medición de proveedor. No se atribuye mejora al modelo. El contrato actual sólo confirma, contradice o se abstiene sobre una interpretación ya resuelta por el backend. Un LLM real podría aumentar revisiones, no mejorar una clasificación correcta en este corpus. El transporte opcional ChatSelector existe en el histórico, pero su rendimiento, costo y aporte semántico real no fueron validados. No está autorizado en el candidato vigente. El enunciado admite modelo simulado.

## Evolución del proyecto

El [README histórico completo, fijado al commit anterior](https://github.com/rodrigoibanezm-cmd/UC_Christus/blob/e260d138acf056cf566c40c523e1214b66cb1a10/README.md) preserva los objetivos y sus estados en el momento de implementación. Los detalles, resultados y decisiones permanecen en los documentos versionados y en [STATUS.md](../STATUS.md). Las menciones a validaciones pendientes en aquel README son históricas y no sustituyen el cierre O38.
