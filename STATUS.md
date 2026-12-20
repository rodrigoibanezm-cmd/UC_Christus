# Estado vigente — UC Christus
Corte: 20-12-2026. Alcance: esquema SQL y pruebas de base de datos incorporados; CI PostgreSQL 16 verificada. Motor de privacidad local incorporado; CI de privacidad verificada. P1 y P2 implementados y validados en CI con selector simulado. Sin infraestructura desplegada ni benchmark del asistente.

## Objetivos
| Orden | Objetivo | Estado | Evidencia / criterio de cierre |
|---|---|---|---|
| 0 | Insumos y auditoría | Terminado documental | data/original/ y docs/AUDITORIA_DATOS.md; 60 notas, 30 etiquetas; no certifica desempeño. |
| 1 | Arquitectura y metodología | Terminado documental | docs/METODOLOGIA_DISENO.md, docs/ARQUITECTURA.md, docs/REQUISITOS.md, AGENTS.md; flujo, tenants, contratos, P3 y MCP definidos a nivel lógico. |
| 2 | Modelo físico PostgreSQL | Terminado en CI | Cinco migraciones, 18 tablas, aislamiento, integridad clínica y P3 atómico; [CI 50532895981](https://github.com/rodrigoibanezm-cmd/UC_Christus/actions/runs/50532895981), SHA e1e5125. Sin despliegue. |
| 3 | Privacidad local | Aprobado por auditoría independiente | 60/60 notas admitidas y recuperadas, 10/10 bloques de contacto retirados, regresión nominal y persistencia local verificadas; [CI 50538366508](https://github.com/rodrigoibanezm-cmd/UC_Christus/actions/runs/50538366508), SHA 867323d. |
| 4 | P1 | Aprobado con observaciones; corrección alta y temporalidad verificadas en CI | 60 notas, 540 hechos persistidos (incluye faltantes), evidencia literal, selección simulada, linaje, concurrencia y rollback P3; [CI 50539085132](https://github.com/rodrigoibanezm-cmd/UC_Christus/actions/runs/50539085132), SHA 316945d. docs/P1.md. |
| 5 | P2 | Terminado en CI; auditoría independiente pendiente | 60 notas, 420 criterios, 20 candidato/28 no_candidato/12 revisar; CA4/CA5, integridad P1, concurrencia y rollback P3; [CI 50652717945](https://github.com/rodrigoibanezm-cmd/UC_Christus/actions/runs/50652717945), SHA 0c289ba. docs/P2.md. |
| 6 | Comunicación y P3 | Pendiente — siguiente tras auditoría | P3 se implementa desde objetivo 2 y se integra en cada etapa; completar avisos, eventos humanos y reconstrucción. |
| 7 | MCP auditor | Pendiente | Consultas P1/P2/P3 de lectura, aislamiento y concordancia; P4 externo. |
| 8 | Evaluación y entrega | Pendiente | Baseline, CA1–CA7, métricas, costo, errores, README reproducible y auditoría independiente. |

## Decisiones y límites
Multi-tenant desde el ingreso, validación independiente de salida, sin intercambio entre tenants. CSV local con activación automática y panel autenticado como decisiones técnicas del prototipo, no requisitos del enunciado. Sin correo real ni EHR real. P3 permanente y transversal. MCP de lectura fuera del flujo crítico. P4 externo sin orquestador propio. Pendientes: autenticación real, autorización fina de backend, eventos semánticos P3 de las etapas futuras, stack, proveedor IA, transporte MCP y benchmark. CI de esquema, privacidad sintética, P1 y P2 aprobadas; no se certifican CA1–CA7 completos ni privacidad clínica real. No ampliar alcance sin autorización.

## Siguiente objetivo
Auditoría independiente de P2 y correcciones P1; luego comunicación y P3. Mantener originales intactos y fuera de despliegue. Sin provisionar servicios ni publicar aplicaciones sin autorización específica.

## Auditoría del objetivo 2 — seguimiento
Correcciones altas verificadas en CI PostgreSQL 16, incluyendo fallo inducido del journal y rollback. Auditoría independiente posterior aprobó avance; observación adicional registrada abajo.
- Alta: escritura operativa sin evento P3. Corrección en migración 005: triggers atómicos para mutaciones clínicas y configuración de estudios; corregido y validado en CI.
- Alta: nota sin vínculo directo al ingreso. Corrección en migración 005: run_id obligatorio y FK compuesta; corregido y validado en CI.
- Media: permisos específicos por actor — objetivo backend/autenticación, antes de exposición de API y panel (objetivos 4–6).
- Media: pruebas concurrentes entre sesiones — prueba de dos sesiones sobre el mismo run aprobada en objetivo 4; no equivale a prueba de carga general.
- Media: deduplicación de avisos por paciente y estudio — objetivo 6; definir política de reaviso antes de implementar.

- Observación adicional de auditoría: una evaluación puede referenciar una nota de otro ingreso del mismo tenant. Migración 006 y servicio P1 verificados en CI; auditoría independiente confirmó corrección.

## Auditoría del objetivo 3 — seguimiento
- Alta: eliminación de evidencia por detector nominal genérico. Se elimina esa rama, se conserva evidencia reconocida y se bloquea ambigüedad; corregido y validado en CI.
- Alta: pérdida de mapa al reiniciar. Manifiesto local duradero vinculado a tenant/run/nota, revalidación contra RAW y P3; corregido y validado en CI.
- Media: gramática ajustada al dialecto sintético — cobertura ampliada con variantes tipadas independientes en objetivo 4; evaluar bloqueos en objetivo 8; no abrir paso libre.
- Media: recuperación y sincronización de incidentes P3 — objetivo 6, antes de entrega; incluir huérfanos de manifiestos locales.

- Media (auditoría de correcciones): hashes locales no protegen contra modificación conjunta de RAW/manifiesto — evaluar anclaje de integridad independiente y custodia en objetivo 6; amenaza de administrador local fuera del prototipo.
- Media (auditoría de correcciones): recuperación requiere RAW exacto — política de custodia/retención y recuperación en objetivo 6; bloquear si no está disponible.

- P1: proveedor real y medición de inferencia pendientes; contrato y transporte probados con dobles, no se certifica desempeño de un LLM real. Recuperación de ejecuciones interrumpidas y autorización fina antes de exposición, objetivo 6.

## Auditoría del objetivo 4 — seguimiento
- Alta: p1_validado sin nueve hechos y evidencia correspondiente. Migración 007 impone completitud, campos conocidos, evidencia para accepted/conflicting, inmutabilidad por etapa y transición obligatoria; servicio P2 revalida. Pruebas SQL negativas y CI 50652717945 aprobadas; auditoría independiente de corrección pendiente.
- Media: uso histórico de insulina compatible con afirmación/negación actual. P1 1.1 corrige el caso y prueba regresión; otras combinaciones ambiguas conservan incertidumbre.
- Media: selector sólo confirma/contradice/se abstiene sobre interpretación ya resuelta. Pendiente evaluación de ambigüedades semánticas con LLM real, antes de entrega si se habilita proveedor; objetivo 8. No se atribuye al modelo capacidad no probada.
- Media: 540 registros son cobertura estructural, no exactitud. Benchmark con 30 etiquetas y baseline en objetivo 8; conteos P2 tampoco son exactitud.
