# Objetivo 24 — Qwen local: proyección de privacidad para futura interpretación Gemini

## Decisión experimental

Recuperar la proyección positiva local de Qwen3-4B del objetivo 14, no la redacción de todo RAW. Separar su responsabilidad de la interpretación de hechos clínicos: Qwen propone citas literales y las revisa en una segunda lectura exclusivamente para privacidad. Backend exige esquema cerrado, literalidad, pertenencia por concepto y que la segunda respuesta sea un subconjunto de la primera; cualquier infracción bloquea la nota. El revisor no puede crear citas, normalizar hechos, resolver incertidumbre ni clasificar. Etiquetas sólo en evaluación, después de inferencia.

[Objetivo 14](OBJETIVO14.md) v3 obtuvo 0/90 fugas detectadas en su proyección autorizada; esa guardia también certificaba hechos y podía perder evidencia clínica. La variante actual prueba dónde se pierde información sin confundir esa pérdida con la interpretación. [Objetivo 23](OBJETIVO23.md) GLiNER2 autónomo fue rechazado (49/90 completamente enmascarados, 27/231 solapes clínicos). Estas métricas de redacción no son directamente comparables con las de proyección positiva.

## Protocolo congelado

- Reutilizar sin cambios PROJECT, schema, transporte, temperatura, seed y comprobación de rangos de objetivo 14. Segunda lectura con prompt exclusivo de privacidad y mismo schema de citas, sin SOS ni valoración clínica. Aislamiento de red mediante namespace, Qwen3-4B Q4_K_M con pesos SHA-256 7485fe6f11af29433bc51cab58009521f205840f5b4ae3a32fa7f92e8534fdf5, llama.cpp b6500 en caché verificada. Sin descargas de emergencia ni servicios pagos.
- Cohorte sintética congelada de 40 notas, 90 fragmentos sensibles, 231 clínicos, 259 referencias por criterio (incluyen repetición entre criterios). Hash 975f37e46adb20a708be84762e648cf3ce0c5b7fa417a26e54efeb7c8beb7f19. Ya conocida; no es nueva prueba ciega.
- Una nota primero, para medir duración. Scope full (requiere aprobación posterior) en ocho shards de cinco notas, máximo cuatro concurrentes y 15 minutos por job. Agregación exige IDs únicos, totalidad de casos y métricas, y conserva fallos o resultados parciales. Sin cambio de runtime clínico, PostgreSQL, contratos previos, etiquetas ni P2/P3. Sólo se añade una opción al launcher experimental aislado.
- Para proyección inicial y revisada: cobertura completa/parcial/nula de cada fragmento anotado por unión de posiciones literales; mide toda ocurrencia, conservadoramente. Reportar por criterio y total, número de citas/campos, duración y fallos. Referencia clínica completa se exige para el gate diagnóstico (100% de las 259 en full); una cobertura parcial puede aún ser semánticamente suficiente, pero requiere revisión y no se presume. No confundimos cobertura literal con interpretación correcta.
- Gate preliminar estricto: cero solapes con los secretos (incluidos parciales), 100% de referencias clínicas por criterio completamente conservadas, cero errores técnicos y ejecución completa. El total de 231 fragmentos clínicos se informa separadamente. Un rechazo de privacidad no se reintenta para forzar cobertura. No se emiten citas ni datos identificatorios; sólo recuentos, IDs sintéticos, tiempos y motivos técnicos fijos.

## Límite y decisión posterior

Aunque el gate sea verde, sólo demuestra desempeño en este conjunto conocido. El control de literalidad/subconjuntos no demuestra anonimización ni detecta por sí mismo identificadores desconocidos; ambas lecturas usan el mismo modelo. Antes de una API externa, exigir nueva evaluación independiente, verificación de privacidad y de requisitos del desafío/servicio, autorización y contrato acotado. No se implementa Gemini ni se le envía nota alguna. Un eventual ensayo sólo Gemini con datos ficticios es otra estrategia experimental; no autoriza transferir datos reales o identificables y no sustituye la protección local exigida.

## Reproducción

[Workflow manual](../.github/workflows/objective24.yml), scope one. Requiere cachés verificadas (objetivo 16) y runner Ubuntu 24.04. Comando aislado: `evaluation/objective14/isolated.sh MODEL_BINARY MODEL_WEIGHTS --privacy-projection --scope one --shard 0 --output objective24-results.json`, dentro de namespace sin red con loopback activo (como el workflow). JSON de métricas por shard y agregado. Pruebas: 8 nuevas unitarias y 9 de regresión objetivo 14 aprobadas localmente; YAML, Bash y compilación Python comprobados. Inferencia real pendiente en Action.
