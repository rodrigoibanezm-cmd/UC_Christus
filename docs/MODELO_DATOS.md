# Modelo físico PostgreSQL — objetivo 2

PostgreSQL 16 como versión de referencia para pruebas. Migraciones SQL ordenadas en db/migrations; no se ha provisionado base remota. Las migraciones requieren administrador de una base dedicada, con capacidad de crear roles y BYPASSRLS para las tareas administrativas (incluida la función fija de validación de destinatario). No usar ese rol para el runtime. Los roles de grupo NOLOGIN son uc_runtime, uc_auditor y uc_security. Crear logins de servicio separados al desplegar; no conceder ambos roles de aplicación a una misma credencial.

## Entidades y decisiones físicas
- Identidad: tenants, actors, tenant_memberships. Identidad opaca, no PII. Roles por membresía, no por especialidad ni canal.
- Ingreso y P3: execution_runs, execution_journal y security_events (sin tenant para rechazo de identidad). Un run puede existir sin nota ni evaluación. Journal append-only y secuencia por run; idempotencia por UUID de solicitud y evento. start_run inserta ambos registros atómicamente; trigger diferido impide confirmar un run sin ingreso. Reejecución crea nuevo run con referencia previa.
- P1: clinical_notes (sólo texto depurado, revisiones inmutables, run_id de origen obligatorio), evaluations, clinical_facts, evidence_fragments y fact_evidence. Rango de evidencia en caracteres Unicode, inicio cero, fin exclusivo; SQL comprueba literalidad contra texto depurado, no contra original. El control local de privacidad y literalidad original es objetivo 3.
- P2: studies, study_criteria, criterion_results, criterion_facts. Versión publicada inmutable; FK compuestas garantizan que criterio y hechos correspondan a la evaluación y su versión. Parámetros y valores JSONB se validarán con contratos tipados del backend; no hay SQL dinámico de reglas.
- Comunicación: medical_alerts, alert_events. Origen y destino independientes, restringidos al mismo tenant en esta versión. El destinatario debe ser el médico asignado y activo. Estado inicial pendiente y acciones derivadas del historial; no se sobrescribe el resultado clínico; un fallo posterior puede conservar el resultado previo. Máximo 60 palabras; privacidad del mensaje se valida en backend. No hay envío real.
- No se almacenan originales, etiquetas, mapas de identidad ni payloads crudos. JSONB de versiones/selecciones admite sólo metadatos seguros por contrato; SQL no garantiza por sí solo ausencia de PII.

## Contrato de conexión
Backend autentica al actor y determina tenant antes de abrir la transacción. Ejecuta SELECT set_config('uc.tenant_id', $1, true), set_config('uc.actor_id', $2, true) con parámetros verificados, y todas las consultas en esa misma transacción. Nunca SET de sesión, nunca tenant por defecto. RLS verifica membresía activa y rol de servicio; FK compuestas impiden referencias cruzadas. Los roles de servicio son de confianza: un cliente con SQL arbitrario podría falsificar GUC de contexto. No exponer credenciales, SQL libre ni conexiones a usuarios/LLM/MCP. La autenticación real y permisos finos por actor y destinatario al consultar se implementarán en backend; RLS no sustituye esa capa.

## Contrato de persistencia
1. Ingreso: start_run(tenant, request_uuid, source_role, previous_run) en transacción; repetir UUID devuelve mismo run si identidad y contexto coinciden. Backend valida que la solicitud sea la misma; no reutilizar UUID para contenido distinto.
2. La migración 005 exige run_id de origen en cada nota, FK compuesta y una nota por ingreso. Una evaluación posterior puede reutilizar una nota del mismo tenant conservando el origen. Triggers AFTER INSERT/UPDATE registran automáticamente cada mutación clínica con claves opacas, operación y estados controlados, en la misma transacción; si falla P3, falla la escritura. No repetir manualmente los eventos de mutación. Eventos semánticos sin mutación (bloqueo, error, costo) siguen siendo responsabilidad del backend con UUID estable. El runtime no puede insertar los campos reservados de auditoría automática. La configuración de estudios tiene stream study_journal separado, sin run ficticio. El ingreso conserva start_run y trigger diferido. Identidades/membresías son aprovisionamiento administrativo, fuera de las escrituras operativas del runtime. Secuencia por run mediante lock transaccional; usar READ COMMITTED y reintentar conflictos. Autorización fina, consistencia clínica y estados de negocio completos siguen pendientes.
3. MCP futuro consulta sólo por servicios autorizados, sin acceso a clinical_notes ni SQL arbitrario. Las tablas de hechos/evidencia contienen material depurado; el backend limita campos y permisos antes de exponerlo.

## Pruebas reproducibles
En una base PostgreSQL 16 vacía y desechable, con psql y credenciales de administrador:
```sh
for f in db/migrations/*.sql; do psql -X -v ON_ERROR_STOP=1 -f "$f" || exit 1; done
psql -X -v ON_ERROR_STOP=1 -f db/tests/fixtures.sql
psql -X -v ON_ERROR_STOP=1 -f db/tests/isolation.sql
psql -X -v ON_ERROR_STOP=1 -f db/tests/clinical.sql
psql -X -v ON_ERROR_STOP=1 -f db/tests/p3_atomic.sql
```
CI usa un servicio efímero, no una base real. Las pruebas usan dos tenants ficticios, claves repetidas por tenant, contexto ausente y reutilizado, FK cruzadas, publicación inmutable, ingreso idempotente, bloqueo de privacidad, rollback, journal inmutable y auditor de lectura; además evidencia literal depurada, resultado inmutable, destinatario, límite de palabras y acciones del médico. No son pruebas de CA1–CA7 ni de anonimización. Migraciones de una sola aplicación; recuperación de prototipo mediante base nueva o restauración de respaldo, no ejecutar DROP sobre datos reales. No se implementa rollback destructivo automático.

## Evidencia de cierre
19-12-2026: [GitHub Actions 50531843786](https://github.com/rodrigoibanezm-cmd/UC_Christus/actions/runs/50531843786), SHA 93e7be0f4ba4d8f1e6b9d62ea92a0e36eaac34c9, PostgreSQL 16 efímero. Las cuatro migraciones y los dos scripts de pruebas pasaron; logs: `isolation and journal checks passed`, `clinical integrity and delivery checks passed`. Una corrida intermedia falló por delimitación SQL de función; corregida en ese SHA. Los ocho originales conservan sus blobs. Sin despliegue, sin validación de autenticación real, sin pruebas de concurrencia multi-sesión ni CA1–CA7. La validación de roles y contexto en CI no prueba identidad de usuarios finales.

## Corrección de auditoría del objetivo 2
Migración 005: 18 tablas, cinco migraciones. La nueva columna de origen no infiere historial: si hubiera notas preexistentes, requiere backfill verificado antes de aplicar; no hay despliegue ni datos operativos previos conocidos. Triggers de auditoría con SECURITY DEFINER de administrador confiable, sin SQL arbitrario y con verificación de contexto. Sólo registran claves y estados controlados; no copian notas, evidencia ni payloads. El stream de configuración registra identidad de versión/criterio y operación, no snapshots de borradores. Las pruebas p3_atomic verifican cobertura, trazabilidad previa a evaluación, rollback, rechazo de escritura sin ingreso y permisos de auditoría. Validación CI pendiente de verificar.
