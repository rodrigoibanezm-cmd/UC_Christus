# Objetivo 19 — Preguntar al modelo por la discrepancia

[Objetivo 18, run 50955457229](https://github.com/rodrigoibanezm-cmd/UC_Christus/actions/runs/50955457229): 10/10 preguntas, 4/10 hechos correctos, 30/30 eventos P3, 10 fundamentos, 0 fallos técnicos, 0 contenciones por secretos anotados, 299,1 s. Actual 1/1, ausencia 0/4, finalizado 0/2, sin información 3/3. Nueve respuestas no_evidence. El modelo sólo diferenció participación actual; la causa exacta no está probada.

## Prueba autorizada
Una llamada al mismo Qwen3-4B-Q4_K_M, con prompt/esquema originales, una nota sintética sin secretos anotados (EST01-IB-032), respuesta previa registrada en P3 y la referencia ya conocida. Solicitar diagnóstico hipotético de la discrepancia y propuesta de una pregunta semántica más clara; no pedir razonamiento interno ni cambiar todavía el extractor. Mantener los tipos del contrato. Sin casuística ni ejemplos derivados de la nota en el prompt propuesto. El resultado del modelo es una hipótesis, no prueba causal ni benchmark.

En esta prueba retrospectiva se revela la referencia deliberadamente; no se puntúa exactitud. No se genera una decisión clínica nueva, por lo que el diagnóstico de texto genérico se guarda sólo como artefacto de investigación, no en el journal clínico P3. La explicación puede citar los fragmentos de la única nota ficticia sin datos personales anotados; no aplicar al flujo clínico ni a otras notas. Datos reales y LLM externo bloqueados.

Action manual de una llamada, 6 minutos de job máximo, 3 de inferencia máximo. Reutiliza ambos cachés o falla sin descargar. 3/3 pruebas de contrato locales aprobadas. Inferencia pendiente.

[Run 50957867241](https://github.com/rodrigoibanezm-cmd/UC_Christus/actions/runs/50957867241): Qwen respondió en 145,7 s; el filtro experimental descartó la respuesta por repetir un fragmento clínico de la nota limpia. Por indicación del usuario se elimina dicho filtro y los límites artificiales de caracteres sólo en el diagnóstico retrospectivo. La ficha sigue fijada y sin fragmentos personales anotados. Nueva inferencia pendiente.
