# Objetivo 36 — Respaldo semántico temporal dirigido

## Alcance
O34 (CI 51220831966) tuvo 42/44 criterios de otro estudio correctos según O29. No volver a procesar los 42 ni los otros criterios. El replay verificó las dos discrepancias originales antes de congelar sus huellas:
- EST01-019: Gemini propuso la expresión literal «en 2023»; el normalizador rechazó su forma. La última participación documentada es anterior a la ventana. No se modifica el parser lingüístico.
- EST01-015: fecha exacta en el límite inclusivo, normalizador aceptó y P2 respondió cumple (exclusión). La referencia temporal O32 coincide, O29 espera revisar. No es fallo del normalizador; es control de frontera con discrepancia entre referencias.

## Experimento
Mantener intacto el camino principal y las reglas, etiquetas, Gemini, fechas de diagnóstico, embarazo y VFG. Pregunta directa al mismo Gemini únicamente por participación real en otro estudio dentro de la ventana inclusiva, cuyos extremos calcula el backend a partir de los parámetros de EST-01 (16/06/2026 a 16/12/2026). Devuelve exclusivamente booleano o null y citas literales. Sin fechas extraídas, diccionarios de expresiones lingüísticas, modificaciones de P2 o clasificación integral. Null mapea a sin_info. El backend comprueba tipo y literalidad unívoca, no prueba por sí solo que la interpretación temporal sea correcta. No es determinismo del modelo ni validación clínica.

Admisión cerrada al par de huellas de notas sintéticas del manifiesto verificado contra O29. No enviar IDs, respuestas esperadas ni notas reales. Sin PostgreSQL. Una llamada por scope, sin reintento automático; la primera prueba rejected, luego boundary (una nota distinta). La segunda no debe inducir a cambiar el límite para ajustar la etiqueta. Scoring posterior separado: referencia O32 temporal, O29 independiente, evidencia contextual de referencia; gate del componente usa O32 y cobertura de cita, reportando siempre desacuerdo entre referencias. No hay sustitución automática de resultados ni fallback instalado en el pipeline. Dos casos dirigidos no bastan para generalizar el respaldo; su integración requeriría validar incertidumbre y riesgo de respuestas incorrectas.

## Reproducción
Action manual Objective 36 - targeted temporal fallback: offline por defecto; rejected y boundary ejecutan una llamada cada uno. Trazabilidad temporal acotada 1 día, métricas 7 días. Reproceso local sin API:
```bash
python -m unittest evaluation.objective36.test_run
python -m evaluation.objective36.replay --input objective36-inference.json --trace objective36-proposals.json --output replay.json
```
Pruebas simuladas de ambos scopes, límites, tipos, citas inventadas, alcance y trazabilidad aprobadas; 87 unitarias locales. USD 0 de inferencia durante implementación. Resultados reales pendientes.

## Resultado de los Actions
CI 51226647446 rejected: no_cumple correcto contra O32 y O29; contrato y contexto válidos, USD 0,00035325. CI 51226769086 boundary: cumple correcto contra O32 y P2, discrepante con O29 (sin_info); contrato y contexto válidos, USD 0,00036150. Ambas pruebas con gate temporal aprobado, ninguna modificación de etiquetas. [Integración experimental offline siguiente](OBJETIVO37.md).
