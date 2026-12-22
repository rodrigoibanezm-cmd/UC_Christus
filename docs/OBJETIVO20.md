# Objetivo 20 — Un ejemplo resuelto
Autorizado: 22-12-2026. Hipótesis: un ejemplo resuelto y una instrucción breve mejoran la interpretación sin casuística lingüística.
- Referencia: objetivo 18, CI 50955457229: 4/10 hechos correctos, 30/30 eventos P3, 299,1 s de inferencia. Objetivo 19, CI 50963191377: la primera respuesta omitió el dato; en la segunda reconoció la evidencia tras recibir la referencia.
- Única variable: prompt `objective20-study-one-example-v1` en `evaluation/objective18/example_prompt.py`. Ejemplo inventado, no una ficha etiquetada. No incorporar etiquetas ni identificadores al modelo.
- Misma cohorte y métrica, Qwen3-4B, esquema de respuesta, comprobación de evidencia contra la nota real del caso, control de privacidad anotada, P3 y P2 intactos. La inferencia sigue dentro del runner aislado.
- Workflow manual objective18.yml: elegir `example`; `original` reproduce el prompt previo. Una llamada por nota, diez notas, 8 minutos máximo para inferencia y 15 minutos para el job. Sin recompilar ni descargar si falta caché.
- Comparar exactitud con 4/10, propuestas incorrectas, abstenciones, duración, fundamento y 30 eventos P3. Para CI verde se mantiene 10/10, cero fallos técnicos y cero retenciones de privacidad. No confundir mejora parcial con aprobación clínica ni cohorte conocida con validación ciega.
- Resultado real pendiente; sin LLM externo, datos reales ni despliegue.

Pruebas locales: 43/43 unitarias de evaluación aprobadas con dobles de inferencia; no se ha ejecutado aún Qwen ni PostgreSQL para esta variante.
