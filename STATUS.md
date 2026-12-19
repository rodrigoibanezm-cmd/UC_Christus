# Estado vigente — UC Christus
Corte: 19-12-2026. Alcance: esquema SQL y pruebas de base de datos incorporados; ejecución CI pendiente de verificar. No hay código de aplicación, infraestructura ni benchmark del asistente.

## Objetivos
| Orden | Objetivo | Estado | Evidencia / criterio de cierre |
|---|---|---|---|
| 0 | Insumos y auditoría | Terminado documental | data/original/ y docs/AUDITORIA_DATOS.md; 60 notas, 30 etiquetas; no certifica desempeño. |
| 1 | Arquitectura y metodología | Terminado documental | docs/METODOLOGIA_DISENO.md, docs/ARQUITECTURA.md, docs/REQUISITOS.md, AGENTS.md; flujo, tenants, contratos, P3 y MCP definidos a nivel lógico. |
| 2 | Modelo físico PostgreSQL | Implementado; validación pendiente | db/migrations, db/tests, docs/MODELO_DATOS.md; verificar CI PostgreSQL antes de cerrar. |
| 3 | Privacidad local | Pendiente | Redacción, evidencia literal segura, bloqueo y pruebas PII. |
| 4 | P1 | Pendiente | Pool, contrato de selección, validación y abstención. |
| 5 | P2 | Pendiente | Reglas versionadas, pruebas frontera y resultados reproducibles. |
| 6 | Comunicación y P3 | Pendiente | P3 se implementa desde objetivo 2 y se integra en cada etapa; completar avisos, eventos humanos y reconstrucción. |
| 7 | MCP auditor | Pendiente | Consultas P1/P2/P3 de lectura, aislamiento y concordancia; P4 externo. |
| 8 | Evaluación y entrega | Pendiente | Baseline, CA1–CA7, métricas, costo, errores, README reproducible y auditoría independiente. |

## Decisiones y límites
Multi-tenant desde el ingreso, validación independiente de salida, sin intercambio entre tenants. CSV local con activación automática y panel autenticado como decisiones técnicas del prototipo, no requisitos del enunciado. Sin correo real ni EHR real. P3 permanente y transversal. MCP de lectura fuera del flujo crítico. P4 externo sin orquestador propio. Pendientes: validación de esquema, autenticación, stack, proveedor IA, transporte MCP y benchmark. No se certifican pruebas técnicas sin ejecución observada. No ampliar alcance sin autorización.

## Siguiente objetivo
Verificar pruebas de base de datos y cerrar objetivo 2; después privacidad local. Mantener P3 desde ingreso. Mantener originales intactos y fuera de despliegue. Sin provisionar servicios ni publicar aplicaciones sin autorización específica.
