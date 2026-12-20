# Controles de entrega y trazabilidad

## Correcciones de auditoría 7
Migración 011: el registro P3 de accesos se serializa por tenant mediante bloqueo transaccional adquirido antes de asignar el ID. Una transacción posterior no puede confirmar un ID superior mientras la anterior conserva el bloqueo. La marca superior de paginación mantiene el corte de accesos; eventos operativos siguen su propia secuencia. Se agrega outcome allowed/denied. Los intentos denegados atribuibles a un actor activo se registran sin IDs de destino, incluso tras rollback de lectura. Identidades no resueltas, llamadas malformadas antes del servicio y fallos del propio journal no pueden atribuirse con seguridad; no se afirma cobertura total de intentos. Si falla la escritura de acceso permitido, no se devuelve dato.

Login PostgreSQL real vinculado a tenant/actor/rol mediante login_bindings, administrado fuera del runtime. authenticated_identity deriva contexto de session_user. allowed_tenant rechaza GUC de otro actor o tenant para logins no administradores. El administrador de pruebas conserva SET ROLE para fixtures. CLI médica/científica y MCP resuelven identidad desde el login, sin aceptar identidad de argumentos. El runtime es una credencial de backend confiable, no una interfaz SQL para médicos: las consultas dentro del tenant requieren servicios de autorización por actor. No hay proveedor de identidad web, sesiones HTTP ni panel. La CLI cumple el alcance de interfaz simple del desafío; no se afirma lista para producción.

Anclaje: HMAC-SHA256 de tenant, run y RAW exacto, clave de 32 bytes por entorno UC_RAW_ANCHOR_KEY. El tag se inserta en clinical_notes en la transacción de privacidad y queda inmutable. No se exporta RAW, hash sin clave ni mapa; la clave no se guarda en DB. La recuperación requiere tag válido, privacidad confirmada, RAW exacto y manifiesto coincidente. Filas históricas sin tag no pueden recuperarse; requieren nuevo ingreso explícito. La migración admite NULL para fixtures SQL históricos, no para el servicio admit. La prueba altera RAW y manifiesto conservando texto depurado y comprueba rechazo por anclaje. Custodiar clave separada de RAW; no hay rotación automatizada ni custodia de producción. Un administrador con control de la base y del origen queda fuera del modelo de amenaza.

## Matriz de trazabilidad
| Requisito | Implementación | Verificación |
|---|---|---|
| R1 | protocolo_est01.json, p2.py, p2_service.py | test_p2, integration_p2, benchmark |
| R2–R3 | p1.py, p1_service.py, evidence_fragments, criterion_facts | test_p1, integration_p1, integration_auditor, benchmark CA2 |
| R4–R5 | p2.py, certificación SQL 007 | test_p2, integration_p2, benchmark CA1/4/5 |
| R6 | privacy.py, local_evidence.py, ingress.py, HMAC | test_privacy, test_local_evidence, integration_privacy, integration_delivery, CA3 |
| R7 | communication.py, 008–010, cli.py | integration_communication, integration_delivery, CA6 |
| R8 | evaluation/benchmark.py, README | benchmark JSON, CA7 |
| Aislamiento y P3 | 001–011, access.py, auditor.py, recovery.py | SQL, cinco integraciones previas y delivery |
| MCP | mcp_server.py, auditor.py | test_mcp, integration_auditor, mcp_external_client |

## Evaluación
El benchmark fijo ya era conocido por auditoría de insumos. No se usa como test ciego; etiquetas sólo se cargan tras las predicciones. Se comparan dos modos del mismo motor y baseline lexical explícito, sin ajustar por IDs. El simulador es una doble implementación lexical del contrato de selección; no prueba inteligencia de un modelo. Las pruebas de regresión incluyen abstención, contradicción, temporalidad, inyección, RUT, fallo técnico y concurrencia. Los resultados son de datos ficticios, no de un estudio clínico real.

Pendientes no ocultos: proveedor LLM real no utilizado; costo y aporte real no medidos; interfaz web, autenticación web, custodia y rotación de claves de producción fuera del prototipo. No hay despliegue. La auditoría independiente final debe verificar los resultados, límites y código.

## Evidencia ejecutada
[CI 50672387678](https://github.com/rodrigoibanezm-cmd/UC_Christus/actions/runs/50672387678), SHA f6acc8d: 20 unitarias, siete pruebas de integración, cuatro scripts SQL, CA1–CA7 y cliente oficial MCP SDK 1.30.0 aprobados. El SDK anterior falló por incompatibilidad de dependencia; se actualizó al cliente mantenido y se fijaron las versiones exactas resueltas en requirements-mcp-test.lock. El reporte evaluation/results.json conserva la corrida de benchmark con paso verde; la CI completa posterior confirma los mismos resultados. Originales intactos. No se ejecutó auditoría independiente final.
