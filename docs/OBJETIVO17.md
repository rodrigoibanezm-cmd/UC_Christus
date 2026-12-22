# Objetivo 17 — Trazabilidad de decisiones en P3

Aprobado por el usuario: registrar cada decisión antes de ampliar el experimento a diez fichas. No cambiar preguntas ni modelo todavía.

## Alcance y resultado anterior
[CI 50948484378](https://github.com/rodrigoibanezm-cmd/UC_Christus/actions/runs/50948484378), objetivo 16: 7/9, 10 llamadas, 230,5 s de inferencia frente a 684,486 s (66,3% menos), sin fallos técnicos ni fugas anotadas. Ambos cachés guardados. Otro estudio sin información; embarazo rechazado por verificador. Resultado clínico experimental no aprobado.

## Implementación inicial: otro estudio
- Reutiliza PostgreSQL uc.execution_journal, start_run, contexto tenant/actor, orden e inmutabilidad existentes. Migración 013 añade un único campo JSONB restringido a los eventos p1_trace_started / p1_trace_result; no crea otra tabla.
- La entrada crea un run sintético de diagnóstico sin evaluación clínica y confirma inicio antes de llamar al modelo. Una segunda transacción confirma resultado, decisión tipada, validación estructural, motivo, referencias de evidencia (offsets literales, nunca la nota), duración y versiones. Repetición de la misma solicitud falla cerrada, sin nueva inferencia.
- Los valores permitidos son los de P2: current, none_reported, ended con fecha permitida o null. Una propuesta no es un hecho clínico certificado. No se guardan cadenas libres del modelo ni texto de la nota. Las referencias/valores con solapamiento sensible anotado se retienen; la prueba de anotaciones sólo tiene alcance sintético. Decisiones inválidas se registran como rechazadas, sin almacenar el payload descartado.
- Fundamento: campo enumerado preparado, inicialmente not_requested. El prompt congelado todavía no solicita fundamento del modelo; no se inventa. El motivo de backend sí se guarda. En el próximo experimento se definirá la fundamentación acotada.
- Si la persistencia inicial falla, no inferir. Si falla la final, no devolver resultado; queda el inicio confirmado para detectar la interrupción. Sin datos reales, sin conectar DB remota, sin exposición MCP ni despliegue.
- Adaptador trace_other_study del experimento 17 llama exactamente a la pregunta existente; se prueba con inferencia simulada en unitarias y en PostgreSQL del CI habitual. No crea un nuevo Action de inferencia ni activa las diez notas. La próxima ejecución de modelo deberá usar este adaptador y el journal local, no el workflow histórico congelado del objetivo 16.

## Verificación
35 unitarias locales del conjunto experimental aprobadas; integración PG pendiente del CI Database checks (job máximo 12 minutos). Verifica orden y commit antes de inferencia, deduplicación, rechazo de datos fuera de esquema, inmutabilidad, aislamiento entre tenants, fecha y contención de evidencia anotada. No se ha ejecutado el modelo ni se han cambiado P2/P3 históricos, etiquetas o prompts; extensión del journal explícita y limitada al experimento. La validación PostgreSQL efectiva es obligatoria antes de evaluar diez notas.

Corrección del CI [50951691234](https://github.com/rodrigoibanezm-cmd/UC_Christus/actions/runs/50951691234): migraciones y SQL previos aprobados; integración falló por precedencia de operadores PostgreSQL en `v->'end' - ARRAY[...]` (token JSON `end` inválido). Se parentetiza la extracción del objeto y se comprueban ambas precisiones de fecha. Migración 013 sólo aplicada en bases descartables, no desplegada. Revalidación pendiente.
