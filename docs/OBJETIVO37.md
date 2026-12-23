# Objetivo 37 — Integración offline del respaldo temporal
## Evidencia
O36 CI 51226647446 (rechazo de forma): respuesta no_cumple correcta frente a ambas referencias, evidencia literal contextual válida, USD 0,00035325. CI 51226769086 (límite inclusivo): cumple correcto según O32 y P2, O29 espera sin_info, evidencia válida, USD 0,00036150. No se modifica la discrepancia.

## Composición experimental
Reusar los nueve hechos O34, su certificación y los siete criterios P2. El único punto de respaldo es un rechazo de otro_estudio con motivo expression_not_complete_or_ambiguous y estado observado/ended o dated. La puerta comprueba cita literal unívoca, una expresión literal única y un solo token temporal completo reconocido por el mecanismo de calendario existente, cuyo valor no puede ser imposible ni futuro. No añade palabras ni expresiones al parser. Este chequeo no interpreta la frase ni determina el predicado. Si la fecha fue certificada, se conserva la decisión determinista; si faltan datos, hay contradicción, fecha inválida, evidencia no literal o múltiples tokens, no se invoca el respaldo. No generalizar por IDs.

Si corresponde, el adaptador admite como máximo una respuesta del contrato O36. El lector de respuestas es inyectado: en esta entrega se utiliza únicamente un archivo histórico verificado, sin proveedor vivo. Si el resultado falta, es null, inválido o su cita no incluye el ancla temporal original, no hay sustitución. Si es válido, se proyecta únicamente el estado del criterio otro_estudio en una evaluación sombra, con su mecanismo, offsets y motivo registrados. No se inventa una fecha ni se mapea ausencia reciente a ausencia histórica. La agregación sombra solo reemplaza una exclusión previamente sin_info: conserva descartes existentes, conserva las restantes incertidumbres y toma la exclusión positiva como descarte. Los seis criterios restantes son exactamente las decisiones originales de P2. Nunca se dispara un aviso médico ni se persiste en PostgreSQL en este modo.

La respuesta semántica no es determinista ni su literalidad demuestra la veracidad. Dos casos dirigidos no certifican confiabilidad clínica. Decisión de alcance: esta primera integración es offline, no habilita fallback de red ni cambia los contratos operativos. Antes de una integración real se debe definir hecho de ventana con inicio/fin y versión de protocolo, procedencia y capacidad de persistencia P1/P3, contabilizar llamadas y costo y realizar preflight de integración. No reutilizar un estado de fecha falsa o ignorar incertidumbre.

## Replay real
Se verificaron 50 fichas O34 con hash de nota, trazas, resultados originales y respuestas O36; las etiquetas solo se emplean para medir el resultado, no seleccionar el respaldo. Se reutilizó una de las dos propuestas O36: el segundo caso quedó como control sin activar el respaldo. Resultado: 42/44 -> 43/44 criterios otro_estudio; 299/308 -> 300/308 criterios totales; 38/50 -> 39/50 clasificaciones proyectadas. El límite exacto sigue discrepante con O29. Los cambios de embarazo O35 continúan aislados, no se mezclan. Cero nuevas llamadas, cero costo adicional. Los artefactos originales no se copian al repositorio; el resultado guarda hashes, decisiones y rangos acotados de evidencia. 92 unitarias locales aprobadas, incluye casos negativos independientes y simulación. No acredita operación PostgreSQL/P3 nueva.

[Replay registrado](../evaluation/objective37/replay-51220831966.json).

## Reproducción
Action manual offline Objective 37 - offline fallback integration. No acceso a secretos ni Gemini. Con los artefactos originales vigentes:
```bash
python -m unittest evaluation.objective37.test_run
python -m evaluation.objective37.replay --input objective34-inference.json --trace objective34-proposals.json --fallback rejected-inference.json rejected-proposals.json --fallback boundary-inference.json boundary-proposals.json --output replay.json
```
El Action solo vuelve a ejecutar las pruebas locales del componente y regresiones, no requiere artefactos expirables.
