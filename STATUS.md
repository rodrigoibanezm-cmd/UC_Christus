# Estado vigente — UC Christus
Corte: 19-12-2026. Alcance: esquema SQL y pruebas de base de datos incorporados; CI PostgreSQL 16 verificada. Motor de privacidad local incorporado; CI de privacidad verificada. Sin infraestructura desplegada ni benchmark del asistente.

## Objetivos
| Orden | Objetivo | Estado | Evidencia / criterio de cierre |
|---|---|---|---|
| 0 | Insumos y auditoría | Terminado documental | data/original/ y docs/AUDITORIA_DATOS.md; 60 notas, 30 etiquetas; no certifica desempeño. |
| 1 | Arquitectura y metodología | Terminado documental | docs/METODOLOGIA_DISENO.md, docs/ARQUITECTURA.md, docs/REQUISITOS.md, AGENTS.md; flujo, tenants, contratos, P3 y MCP definidos a nivel lógico. |
| 2 | Modelo físico PostgreSQL | Terminado en CI | Cinco migraciones, 18 tablas, aislamiento, integridad clínica y P3 atómico; [CI 50532895981](https://github.com/rodrigoibanezm-cmd/UC_Christus/actions/runs/50532895981), SHA e1e5125. Sin despliegue. |
| 3 | Privacidad local | Aprobado por auditoría independiente | 60/60 notas admitidas y recuperadas, 10/10 bloques de contacto retirados, regresión nominal y persistencia local verificadas; [CI 50538366508](https://github.com/rodrigoibanezm-cmd/UC_Christus/actions/runs/50538366508), SHA 867323d. |
| 4 | P1 | Implementado; CI pendiente | Extracción, contrato, persistencia, linaje y pruebas concurrentes. docs/P1.md. |
| 5 | P2 | Pendiente | Reglas versionadas, pruebas frontera y resultados reproducibles. |
| 6 | Comunicación y P3 | Pendiente | P3 se implementa desde objetivo 2 y se integra en cada etapa; completar avisos, eventos humanos y reconstrucción. |
| 7 | MCP auditor | Pendiente | Consultas P1/P2/P3 de lectura, aislamiento y concordancia; P4 externo. |
| 8 | Evaluación y entrega | Pendiente | Baseline, CA1–CA7, métricas, costo, errores, README reproducible y auditoría independiente. |

## Decisiones y límites
Multi-tenant desde el ingreso, validación independiente de salida, sin intercambio entre tenants. CSV local con activación automática y panel autenticado como decisiones técnicas del prototipo, no requisitos del enunciado. Sin correo real ni EHR real. P3 permanente y transversal. MCP de lectura fuera del flujo crítico. P4 externo sin orquestador propio. Pendientes: autenticación real, autorización fina de backend, eventos semánticos P3 de las etapas futuras, stack, proveedor IA, transporte MCP y benchmark. CI de esquema y privacidad sintética aprobadas; no se certifican CA1–CA7 completos ni privacidad clínica real. No ampliar alcance sin autorización.

## Siguiente objetivo
Validar P1 en CI y auditoría independiente; luego P2. Mantener originales intactos y fuera de despliegue. Sin provisionar servicios ni publicar aplicaciones sin autorización específica.

## Auditoría del objetivo 2 — seguimiento
Correcciones altas verificadas en CI PostgreSQL 16, incluyendo fallo inducido del journal y rollback. Auditoría independiente posterior aprobó avance; observación adicional registrada abajo.
- Alta: escritura operativa sin evento P3. Corrección en migración 005: triggers atómicos para mutaciones clínicas y configuración de estudios; corregido y validado en CI.
- Alta: nota sin vínculo directo al ingreso. Corrección en migración 005: run_id obligatorio y FK compuesta; corregido y validado en CI.
- Media: permisos específicos por actor — objetivo backend/autenticación, antes de exposición de API y panel (objetivos 4–6).
- Media: pruebas concurrentes entre sesiones — prueba de dos sesiones sobre el mismo run incorporada en objetivo 4; CI pendiente.
- Media: deduplicación de avisos por paciente y estudio — objetivo 6; definir política de reaviso antes de implementar.

- Observación adicional de auditoría: una evaluación puede referenciar una nota de otro ingreso del mismo tenant. Migración 006 y servicio P1 implementados; CI pendiente.

## Auditoría del objetivo 3 — seguimiento
- Alta: eliminación de evidencia por detector nominal genérico. Se elimina esa rama, se conserva evidencia reconocida y se bloquea ambigüedad; corregido y validado en CI.
- Alta: pérdida de mapa al reiniciar. Manifiesto local duradero vinculado a tenant/run/nota, revalidación contra RAW y P3; corregido y validado en CI.
- Media: gramática ajustada al dialecto sintético — ampliar cobertura con casos independientes en objetivo 4 y evaluar bloqueos en objetivo 8; no abrir paso libre.
- Media: recuperación y sincronización de incidentes P3 — objetivo 6, antes de entrega; incluir huérfanos de manifiestos locales.

- Media (auditoría de correcciones): hashes locales no protegen contra modificación conjunta de RAW/manifiesto — evaluar anclaje de integridad independiente y custodia en objetivo 6; amenaza de administrador local fuera del prototipo.
- Media (auditoría de correcciones): recuperación requiere RAW exacto — política de custodia/retención y recuperación en objetivo 6; bloquear si no está disponible.
