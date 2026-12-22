# Objetivo 21 — extracción de evidencia sin clasificación

Experimento local sobre el mismo check de participación en otros estudios. El modelo sólo devuelve citas literales; backend valida forma, rangos y contención anotada, P3 registra referencias sin texto. No se certifica un hecho clínico ni se ejecuta P2. La interpretación semántica posterior queda pendiente; no se sustituye por diccionarios. 

Action objective18.yml: prompt evidence, scope one (EST01-IB-032), luego ten si se autoriza. Una llamada por nota, mismo modelo y caché, máximo 15 minutos. Referencias de evidencia fijadas antes de inferencia en evidence_reference.json, usadas sólo offline. Ocho notas con evidencia (incluida participación sin fechas), dos sin evidencia del paciente. Acierto exige una cita que cubra la frase anotada o ausencia correcta; no equivale a exactitud del valor tipado ni demuestra suficiencia semántica o privacidad universal. Se permite contexto adicional literal; no se mide precisión de cada cita adicional. P3 debe tener tres eventos por nota y cero errores técnicos o retenciones. Sin despliegue. Pruebas unitarias e inferencia pendientes de Action.

## Corrección tras CI 51084916770
El modelo produjo una propuesta con cita literal, pero la base rechazó `validation=proposed` con `value=null` bajo la restricción `p1_trace_contract`. Migración 014 añade explícitamente `validation=evidence_only` y `reason_code=evidence_only` con `value=null`, al menos una cita por offsets y `foundation=not_requested`. No permite conclusiones clínicas ni modifica estados históricos. Prueba SQL del contrato en Action antes de inferencia. El resultado real de exactitud de la cita sigue pendiente.

## Corrección del segundo CI 51086148230
El artefacto P3 registra dos eventos (`recibido`, `p1_trace_started`), sin resultado. La migración 014 pasó; el servicio `Journal.result` rechazaba el nuevo `reason_code=evidence_only` por no estar en su allowlist REASONS. Se amplía esa lista sin modificar P2 y se incorpora prueba de persistencia real en PostgreSQL, además de prueba unitaria de correspondencia. La cita no quedó registrada y la exactitud sigue pendiente.
