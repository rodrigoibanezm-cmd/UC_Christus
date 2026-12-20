# Estado vigente — UC Christus
Corte: 20-12-2026. Alcance: esquema SQL y pruebas de base de datos incorporados; CI PostgreSQL 16 verificada. Motor de privacidad local incorporado; CI de privacidad verificada. P1, P2, comunicación médica/P3 y MCP auditor local implementados y validados en CI con selector simulado. Sin infraestructura desplegada ni benchmark del asistente.

## Objetivos
| Orden | Objetivo | Estado | Evidencia / criterio de cierre |
|---|---|---|---|
| 0 | Insumos y auditoría | Terminado documental | data/original/ y docs/AUDITORIA_DATOS.md; 60 notas, 30 etiquetas; no certifica desempeño. |
| 1 | Arquitectura y metodología | Terminado documental | docs/METODOLOGIA_DISENO.md, docs/ARQUITECTURA.md, docs/REQUISITOS.md, AGENTS.md; flujo, tenants, contratos, P3 y MCP definidos a nivel lógico. |
| 2 | Modelo físico PostgreSQL | Terminado en CI | Cinco migraciones, 18 tablas, aislamiento, integridad clínica y P3 atómico; [CI 50532895981](https://github.com/rodrigoibanezm-cmd/UC_Christus/actions/runs/50532895981), SHA e1e5125. Sin despliegue. |
| 3 | Privacidad local | Aprobado por auditoría independiente | 60/60 notas admitidas y recuperadas, 10/10 bloques de contacto retirados, regresión nominal y persistencia local verificadas; [CI 50538366508](https://github.com/rodrigoibanezm-cmd/UC_Christus/actions/runs/50538366508), SHA 867323d. |
| 4 | P1 | Aprobado con observaciones; corrección alta y temporalidad verificadas en CI | 60 notas, 540 hechos persistidos (incluye faltantes), evidencia literal, selección simulada, linaje, concurrencia y rollback P3; [CI 50539085132](https://github.com/rodrigoibanezm-cmd/UC_Christus/actions/runs/50539085132), SHA 316945d. docs/P1.md. |
| 5 | P2 | Aprobado por auditoría independiente | 60 notas, 420 criterios, 20 candidato/28 no_candidato/12 revisar; CA4/CA5, integridad P1, concurrencia y rollback P3; [CI 50652717945](https://github.com/rodrigoibanezm-cmd/UC_Christus/actions/runs/50652717945), SHA 0c289ba. docs/P2.md. |
| 6 | Comunicación y P3 | Aprobado con observaciones | 20 avisos, 40 sin aviso, CA6, permisos, dedup, acciones humanas, recuperación y rollback P3; [CI 50655650152](https://github.com/rodrigoibanezm-cmd/UC_Christus/actions/runs/50655650152), SHA b304f44. docs/COMUNICACION_P3.md. |
| 7 | MCP auditor | Aprobado con observaciones | Cuatro herramientas, 60 evaluaciones y 420 criterios contrastados, reconstrucción P3, accesos auditados, login dedicado y stdio real; [CI 50669519477](https://github.com/rodrigoibanezm-cmd/UC_Christus/actions/runs/50669519477), SHA f64efa2. docs/MCP_AUDITOR.md. |
| 8 | Evaluación y entrega | En implementación | Baseline, CA1–CA7, métricas, costo, errores, README reproducible y auditoría independiente. |

## Decisiones y límites
Multi-tenant desde el ingreso, validación independiente de salida, sin intercambio entre tenants. CSV local con activación automática y panel autenticado como decisiones técnicas del prototipo, no requisitos del enunciado. Sin correo real ni EHR real. P3 permanente y transversal. MCP de lectura fuera del flujo crítico. P4 externo sin orquestador propio. Pendientes: autenticación real y autorización en transporte/API/panel, interfaz de privacidad, integración CSV automática y directorio MED, stack, proveedor IA y benchmark. MCP local stdio implementado; transporte remoto fuera de alcance actual. Servicios de comunicación y revisión con permisos por actor y P3 implementados. CI de esquema, privacidad sintética, P1, P2, comunicación y MCP aprobadas; no se certifican CA1–CA7 completos ni privacidad clínica real. No ampliar alcance sin autorización.

## Siguiente objetivo
Auditoría independiente de MCP y correcciones de auditoría 6; después evaluación y entrega. Mantener originales intactos y fuera de despliegue. Sin provisionar servicios ni publicar aplicaciones sin autorización específica.

## Auditoría del objetivo 2 — seguimiento
Correcciones altas verificadas en CI PostgreSQL 16, incluyendo fallo inducido del journal y rollback. Auditoría independiente posterior aprobó avance; observación adicional registrada abajo.
- Alta: escritura operativa sin evento P3. Corrección en migración 005: triggers atómicos para mutaciones clínicas y configuración de estudios; corregido y validado en CI.
- Alta: nota sin vínculo directo al ingreso. Corrección en migración 005: run_id obligatorio y FK compuesta; corregido y validado en CI.
- Media: permisos específicos por actor — servicios de comunicación/revisión y publicación científica implementados y probados; autenticación real, API/panel y autorización de transporte pendientes antes de exposición.
- Media: pruebas concurrentes entre sesiones — prueba de dos sesiones sobre el mismo run aprobada en objetivo 4; no equivale a prueba de carga general.
- Media: deduplicación por tenant/PAC/versión de estudio/médico asignado (actualizada en objetivo 7), sin reaviso al mismo médico; CI aprobada.

- Observación adicional de auditoría: una evaluación puede referenciar una nota de otro ingreso del mismo tenant. Migración 006 y servicio P1 verificados en CI; auditoría independiente confirmó corrección.

## Auditoría del objetivo 3 — seguimiento
- Alta: eliminación de evidencia por detector nominal genérico. Se elimina esa rama, se conserva evidencia reconocida y se bloquea ambigüedad; corregido y validado en CI.
- Alta: pérdida de mapa al reiniciar. Manifiesto local duradero vinculado a tenant/run/nota, revalidación contra RAW y P3; corregido y validado en CI.
- Media: gramática ajustada al dialecto sintético — cobertura ampliada con variantes tipadas independientes en objetivo 4; evaluar bloqueos en objetivo 8; no abrir paso libre.
- Media: reconciliación atribuible e idempotente y cierre explícito de ejecuciones interrumpidas implementados; registros no resueltos y huérfanos permanecen locales, revisión manual sin borrado automático.

- Media (auditoría de correcciones): hashes locales no protegen contra modificación conjunta de RAW/manifiesto — evaluado: no se añadió anclaje independiente ni servicio de custodia; amenaza de administrador local fuera del prototipo, resolver antes de uso real.
- Media (auditoría de correcciones): recuperación requiere RAW exacto — custodia local del RAW exacto y manifiestos durante prototipo/auditoría; bloquear si no disponible; retención clínica real fuera de alcance.

- P1: proveedor real y medición de inferencia pendientes; contrato y transporte probados con dobles, no se certifica desempeño de un LLM real. Recuperación explícita implementada; autorización de transporte antes de exposición pendiente.

## Auditoría del objetivo 4 — seguimiento
- Alta: p1_validado sin nueve hechos y evidencia correspondiente. Migración 007 impone completitud, campos conocidos, evidencia para accepted/conflicting, inmutabilidad por etapa y transición obligatoria; servicio P2 revalida. Pruebas SQL negativas y CI 50652717945 aprobadas; auditoría independiente de P2 confirmó corrección.
- Media: uso histórico de insulina compatible con afirmación/negación actual. P1 1.1 corrige el caso y prueba regresión; otras combinaciones ambiguas conservan incertidumbre.
- Media: selector sólo confirma/contradice/se abstiene sobre interpretación ya resuelta. Pendiente evaluación de ambigüedades semánticas con LLM real, antes de entrega si se habilita proveedor; objetivo 8. No se atribuye al modelo capacidad no probada.
- Media: 540 registros son cobertura estructural, no exactitud. Benchmark con 30 etiquetas y baseline en objetivo 8; conteos P2 tampoco son exactitud.

## Auditoría del objetivo 5 — seguimiento
- Media: pertinencia de hechos asociados al criterio. Migración 008 valida campos permitidos por criterio; backend conserva responsabilidad de conjunto exacto y regla clínica. Prueba SQL negativa aprobada.
- Media: transición terminal a error_tecnico. Migración 008 bloquea cambio de estados terminales, salvo candidato p2_evaluado a aviso_generado. Fallo de comunicación conserva resultado y registra P3. CI aprobada.
- Media: aporte semántico LLM real pendiente, objetivo 8.
- Baja: límite inclusivo de seis meses documentado; convención conservadora no explícita en protocolo original, sin cambio.

## Auditoría del objetivo 6 — seguimiento
- Media: aviso y estado podían confirmarse por separado. Migración 010 añade restricciones diferidas en ambas direcciones; pruebas de commit aprobadas en CI 50669519477.
- Media: cambio de médico. Deduplicación pasa a tenant/PAC/versión/médico asignado, sin reaviso al mismo médico; no transfiere ni revoca automáticamente avisos históricos. Pruebas de deduplicación concurrente y nuevo médico aprobadas en CI 50669519477.
- Media: accesos a evidencia sin P3. Nuevo stream access_journal append-only y registro de consultas médicas, científicas y MCP; fallo de persistencia bloquea respuesta. Pruebas aprobadas en CI 50669519477.
- Media: login PostgreSQL dedicado probado en CI; autenticación de usuario final y anclaje independiente de RAW pendientes de entrega; no desplegar ni afirmar resueltos.

## Auditoría del objetivo 7 — seguimiento
- Media: orden de commit del stream de accesos bajo concurrencia.
- Media: denegaciones no registradas.
- Media: interoperabilidad con cliente MCP externo pendiente.
- Media: autenticación de usuario final y anclaje independiente de RAW pendientes.
