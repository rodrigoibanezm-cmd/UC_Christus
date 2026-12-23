# Estado vigente — UC Christus
Corte: 22-12-2026. Objetivos 1–8 aprobados con observaciones por auditoría independiente comunicada por el usuario; objetivo 9 aprobado como evaluación por auditoría independiente; objetivo 10 aprobado parcialmente para experimentación, con hallazgo crítico en privacidad; objetivo 11 aprobado experimentalmente por auditoría independiente comunicada por el usuario, pero el objetivo 12 detectó fugas críticas en cohorte declarada ciega; cierre de privacidad rechazado. Objetivo 13: enfoque, checklist y tres controles aprobados como base; selector opcional sin texto de origen aprobado según revisión comunicada por el usuario; dos decisiones finales aprobadas; contrato de diseño congelado e implementación experimental realizada, regresiones CI aprobadas; implementación experimental aprobada con observaciones por auditoría independiente comunicada por el usuario; nueva cohorte ciega ejecutada (0/90 fugas detectadas, 15/40 clasificación, 0/10 candidatos identificados); utilidad clínica insuficiente y dictamen de cierre pendiente. Objetivo 14 autorizado: reemplazar la estrategia léxica por comprensión semántica local y evaluar inferencia real en runner aislado; primera inferencia real CI 50866182628 roja (1/4, 7/28, 2 fallos técnicos, 2 residuos sensibles); diseño aprobado, motor no aprobado según auditoría comunicada por el usuario. v2 obtuvo 1/4, 6/28 y 0 hechos (CI verde por abstención); motor no aprobado. v3 con esquema impuesto y SOS trazable: CI verde, 2/4 y 23/28; SOS 0/4 recuperaciones. Dirección experimental aprobada; congelar modelo/prompt, SOS por defecto desactivado y evaluar cohortes completas mediante Action manual. Sin despliegue ni LLM externo. Objetivo 15: estrategia de checklist dirigido por backend aprobada por el usuario, implementación experimental; ejecución cancelada tras tres notas completas. Objetivo 16 autorizado: optimizar y medir una nota, 15 minutos máximo.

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
| 8 | Evaluación y entrega | Aprobado con observaciones por auditoría independiente | CA1–CA7, 30/30 clasificaciones, 210/210 criterios, baseline 16/30, 58 llamadas simuladas sin cambio, costo pagado USD 0; [CI 50672387678](https://github.com/rodrigoibanezm-cmd/UC_Christus/actions/runs/50672387678), SHA f6acc8d. README, evaluation/results.json, docs/ENTREGA.md. |
| 9 | Generalización independiente del corpus original | Aprobado como evaluación; no validación clínica | 30 notas nuevas, 30 bloqueos de privacidad; 12 controles adicionales, 11/12 correctos, un candidato enviado a revisar. Motor congelado 1bc7531. [CI 50674317330](https://github.com/rodrigoibanezm-cmd/UC_Christus/actions/runs/50674317330), [reporte](evaluation/generalization/REPORT.md). |
| 10 | Privacidad desacoplada y P1 variable | Aprobado parcialmente, no habilitado para LLM ni despliegue | 23/30 principal, 12/12 diagnóstico, 11/12 adicional; 10/10 controles nuevos de privacidad, sin demostrar seguridad universal. [CI 50686035779](https://github.com/rodrigoibanezm-cmd/UC_Christus/actions/runs/50686035779), [reporte](evaluation/objective10/REPORT.md). |
| 11 | Desidentificación local verificable | Aprobación experimental histórica; cierre rechazado por objetivo 12 | [Diseño](docs/OBJETIVO11.md), [pre-registro](evaluation/objective11/PROTOCOL.md). 93 casos, 0 fugas detectadas, 0 pérdidas clínicas entre admitidos, 1/71 bloqueos innecesarios; original 30/30. CI 50714867721 y 50714867734. Prueba adversarial objetivo 12 detectó 6 fugas; no habilitado. |
| 12 | Validación adversarial ciega declarada | Evaluación ejecutada; control crítico de privacidad no aprobado | 40 casos, 6/30 con fuga íntegra, 24/30 contenidos por bloqueo, 0/30 desidentificados, 2/10 bloqueos innecesarios. [CI](https://github.com/rodrigoibanezm-cmd/UC_Christus/actions/runs/50723027638), [reporte](docs/OBJETIVO12.md). Detector bdb6e93 congelado. |
| 13 | Privacidad por contrato positivo de extracción | Implementación experimental aprobada con observaciones; prueba ciega ejecutada, cobertura insuficiente; cierre pendiente | [Decisión, checklist y aceptación propuesta](docs/OBJETIVO13.md). [Resultados medidos](docs/OBJETIVO13_IMPLEMENTACION.md): 28/30 original, 208/210 criterios, 25/30 + 12/12 + 12/12 adicionales, 0/78 fugas en 133 casos conocidos; CA1–CA7 y ambos CI verdes. [Dictamen independiente](docs/OBJETIVO13_IMPLEMENTACION.md#dictamen-independiente-comunicado-por-el-usuario--21-12-2026). [Prueba ciega](evaluation/objective13_blind/REPORT.md): 40 notas, 0/90 fugas, 95/280 criterios, 15/40 clasificaciones, 0/10 candidatos identificados; dictamen obligatorio para cierre. |
| 14 | Comprensión semántica local | Validación clínica v3 rechazada; investigación focalizada v4 rechazada | [CI completo](https://github.com/rodrigoibanezm-cmd/UC_Christus/actions/runs/50899676412): 24/30, 25/40, 443/490; 1 falso descarte y 1 falso candidato. [Diseño focal](docs/OBJETIVO14.md); CI focal 50932037409 rojo: 9/42 criterios, 10/54 hechos; v4 no aprobada. P2/P3 y etiquetas previas intactos. |
| 15 | Checklist semántico por campo | Diseño aprobado, inferencia incompleta (cancelada) | [Contrato y evaluación](docs/OBJETIVO15.md). Seis notas, 54 hechos, sin SOS ni cambio P2/P3/etiquetas; 26 pruebas locales aprobadas (simuladas). Run 50941918261: 22/27 campos en tres notas, 0 fugas anotadas. |
| 16 | Optimizar inferencia de una ficha | Inferencia ejecutada, exactitud no aprobada | [CI 50948484378](https://github.com/rodrigoibanezm-cmd/UC_Christus/actions/runs/50948484378): 7/9, 10 llamadas, 230,5 s; cachés guardados, cero fugas anotadas. |
| 17 | Trazabilidad de decisiones P1 en P3 | Integración PostgreSQL aprobada | [Contrato y pruebas](docs/OBJETIVO17.md). 35 pruebas locales simuladas; [CI verde](https://github.com/rodrigoibanezm-cmd/UC_Christus/actions/runs/50952861396). |
| 18 | Diagnóstico de otro estudio en diez notas | Ejecución completa, exactitud 4/10; 30/30 eventos P3 | [Contrato](docs/OBJETIVO18.md); 38 pruebas locales, una llamada por nota, fundamento en P3, límite 15 minutos. |
| 19 | Diagnóstico del error en conversación real | Ejecutado; reconoció la negación tras mostrar referencia | [CI 50963191377](https://github.com/rodrigoibanezm-cmd/UC_Christus/actions/runs/50963191377); primera respuesta incorrecta, segunda reconoce la evidencia; no prueba causa interna. |
| 20 | Prompt mínimo con un ejemplo resuelto | Preparado; inferencia pendiente | [Experimento](docs/OBJETIVO20.md). Mismas diez notas y contrato del objetivo 18, una llamada por nota, sin cambiar P2/P3. |
| 22 | Gemma local vs Qwen | Ejecutado; exactitud insuficiente | [Una nota](https://github.com/rodrigoibanezm-cmd/UC_Christus/actions/runs/51104450878) 1/1; [diez notas](https://github.com/rodrigoibanezm-cmd/UC_Christus/actions/runs/51105714796) 8/10 cobertura, 8/10 minimal, 103 s; Qwen 8/10 y 6/10. |
| 23 | Diagnóstico local GLiNER2-PII | Ejecutado completo; rechazado por privacidad y utilidad | [CI 51114478796](https://github.com/rodrigoibanezm-cmd/UC_Christus/actions/runs/51114478796): 40/40 ejecutadas, 49/90 completos, 30 parciales, 11 omitidos, 27/231 fragmentos clínicos dañados, 7/10 notas limpias modificadas; 41,283 s; 0 llamadas externas. No habilitar API. |
| 24 | Qwen privacidad local desacoplada de interpretación | Ejecutado uno; gate diagnóstico rechazado | [CI 51118173049](https://github.com/rodrigoibanezm-cmd/UC_Christus/actions/runs/51118173049): 0/3 secretos en proyección, 5/6 fragmentos clínicos completos y 1 parcial, 6/7 referencias por criterio completas y diagnóstico parcial, 140,743 s/nota, 0 fallos técnicos. No ampliar sin revisar duración y estrategia; Gemini no conectado. |

| 25 | Gemini pagado, diagnóstico semántico sobre notas ficticias limpias | Gate diagnóstico aprobado en CI; no habilita producción | [CI una nota](https://github.com/rodrigoibanezm-cmd/UC_Christus/actions/runs/51122670932): 1/1, 7/7 criterios, 5/5 eventos, 5,287 s, USD 0,00322350. [CI diez notas](https://github.com/rodrigoibanezm-cmd/UC_Christus/actions/runs/51123093420): 10/10, 70/70 criterios, 50/50 eventos, 72,808 s, USD 0,030666 estimados; 0 fallos técnicos, falsos candidatos, falsos descartes o campos inválidos. Gate experimental aprobado; privacidad y generalización no certificadas. |

| 26 | Detección local de identificadores y máscara literal Qwen | Ejecutado uno; gate rechazado | [CI 51125202127](https://github.com/rodrigoibanezm-cmd/UC_Christus/actions/runs/51125202127): 1/1 ejecutada, 2/3 secretos completos, 1 parcial, 5/6 fragmentos clínicos dañados, 6/7 referencias por criterio dañadas, 34,95 s, 0 fallos técnicos y 0 llamadas externas. Gate rojo por privacidad y preservación; no ampliar a 40. |

| 27 | Gemini único LLM; benchmark oficial sobre notas depuradas | Gate diagnóstico aprobado en CI | [CI una nota](https://github.com/rodrigoibanezm-cmd/UC_Christus/actions/runs/51127689064): 1/1, 7/7, 5/5 eventos, 4,739 s, USD 0,00331050. [CI 30 notas](https://github.com/rodrigoibanezm-cmd/UC_Christus/actions/runs/51128448519): 30/30, 210/210 criterios, 150/150 eventos, 30 llamadas, 172,213 s, USD 0,09164085 estimados; cero errores técnicos, falsos candidatos, falsos descartes o campos inválidos. Diez campos de contacto retirados offline; cinco fichas con contacto procesadas tras autorización del payload. CA4/CA5 correctos. [Resultados](evaluation/objective27/results-full.json). No certifica anonimización de texto libre ni el flujo completo operativo. |

| 28 | Integración operativa P1 Gemini–P2–P3 y avisos sintéticos | Implementado; 44 pruebas unitarias locales, CI de integración pendiente | [Contrato y gate](docs/OBJETIVO28.md), [Action](.github/workflows/objective28.yml). Modo de origen limitado a 30 RAW aprobados, migración 015, preflight simulado sin API. |

## Decisiones y límites
Multi-tenant desde ingreso, validación independiente de salida, sin intercambio entre tenants. CSV local automático y CLI autenticada (no panel web), seis médicos ficticios, P3 permanente, MCP stdio de lectura, P4 externo. Login PostgreSQL vinculado y HMAC de RAW inmutable, no equivalen a autenticación web ni custodia clínica real. El runtime sigue siendo credencial de backend confiable. Proveedor LLM real de producción no habilitado; objetivo 25 aprobó diagnóstico pagado con diez fichas ficticias limpias congeladas; objetivo 27 prepara diagnóstico adicional de 30 fichas oficiales depuradas y aprobadas. Qwen retirado de la ruta propuesta. No despliegue, datos reales, correo ni EHR. Benchmark fijo conocido, no validación clínica real. CA1–CA7 verificados en CI del candidato experimental, no validación de seguridad. No ampliar alcance sin autorización.

## Siguiente objetivo
Objetivo 28 — ejecutar primero integración operativa de una ficha candidata autorizada con contacto retirado; validar P1/P2/P3 y aviso local, luego 30. Después preparar cohorte nueva con fichas defectuosas. No habilitar datos reales.

### Evidencia objetivo 21
[CI una nota 51097278546](https://github.com/rodrigoibanezm-cmd/UC_Christus/actions/runs/51097278546) verde: 1/1 cobertura, 23 s, tres eventos P3, una cita irrelevante. [CI diez notas 51098677657](https://github.com/rodrigoibanezm-cmd/UC_Christus/actions/runs/51098677657) rojo por calidad: 8/10 cobertura, 6/10 respuestas mínimas limpias, 30/30 eventos P3, cero fallos técnicos o retenciones, 106,2 s. Gemini Auto y ChatGPT reportados por usuario 10/10 en prueba manual exploratoria con notas sanitizadas agrupadas; no comparables como benchmark controlado ni reproducibles con versión exacta. No habilitan envío externo.

### Objetivo anterior
Objetivo 20 — comparar un prompt mínimo con un ejemplo resuelto contra 4/10 del objetivo 18, autorizado repetir las mismas diez notas. Una llamada por nota, máximo 15 minutos, sin cambiar modelo, esquema, P2/P3 ni etiquetas. Sin LLM externo, datos reales ni despliegue.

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
- Media: orden de commit del stream de accesos bajo concurrencia. Migración 011 serializa antes de asignar ID; prueba concurrente aprobada.
- Media: denegaciones atribuibles registradas en P3 sin referencias ajenas; identidad no resuelta o fallo del journal no se atribuye. CI aprobada.
- Media: cliente externo oficial MCP Python SDK 1.30.0 probado con handshake, catálogo y llamada. CI 50672387678 aprobada. Dependencias exactas fijadas tras prueba.
- Media: login PostgreSQL real vinculado y CLI local, prueba de identidad cruzada/revocación; HMAC remoto inmutable con prueba de modificación conjunta RAW/manifiesto. CI aprobada. Autenticación web y custodia clínica real no implementadas.

## Evidencia final de objetivo 8
CI 50672387678, SHA f6acc8d: 11 migraciones, 20 tablas, 20 unitarias, siete pruebas de integración en seis módulos, cuatro scripts SQL, benchmark CA1–CA7 y cliente SDK oficial aprobados. 60 notas, 6 médicos ficticios, 20 avisos y 40 sin aviso; 30/30 resultados y 210/210 criterios; baseline 16/30; cero descartes erróneos de candidatos. Originales intactos y GESTION_TEMPORAL.md retirado. El reporte JSON conserva una ejecución anterior cuyo paso benchmark fue verde aunque el SDK falló por dependencia; la ejecución completa posterior confirmó los mismos resultados. No se afirma auditoría independiente final ni desempeño de un LLM real. El lock del SDK reproduce las versiones resueltas en CI 50672346862.

Revalidación final con dependencias SDK fijadas: [CI 50672569460](https://github.com/rodrigoibanezm-cmd/UC_Christus/actions/runs/50672569460), SHA 2d71551. Todos los pasos y logs efectivos aprobados: 20 unitarias, siete integraciones, cuatro scripts SQL, CA1–CA7 y cliente MCP oficial; pip check sin dependencias rotas. Sólo documentación posterior.

## Evidencia objetivo 9
Etiquetas principales congeladas f191678 y controles diagnósticos acaeb02 antes de ejecución. CI 50674317330 verde, código congelado verificado, 42 ingresos P3. Corpus principal 0/30 clasificados por bloqueo conservador de gramática; exactitud condicional no calculable. Cohorte diagnóstica 11/12 correctos, 3 avisos, 5 revisar, 4 no candidato; NOTA-953 discrepancia por sexo sólo en metadato. No combinar cohortes. Sin LLM real, sin modificación de motor ni originales. Auditoría independiente aprobó el objetivo 9 como evaluación, no validación clínica.

## Evidencia objetivo 10
Candidato local experimental aef8560; 54 ingresos P3, 50 admitidos, 13 avisos, cero descartes clínicos erróneos. Original 30/30 y CA1–CA7 conservados en CI final 50686035712 verde. CI 50686035779 verde, metadato estructurado y bloqueo de red comprobados. Privacidad lexical con riesgo de homónimos, no autorizada para salida externa; casos nuevos de misma autoría, auditoría ciega pendiente. Ver docs/OBJETIVO10.md y evaluation/objective10/REPORT.md.

## Evidencia objetivo 11
Candidato bdb6e93. [Regresión integral verde](https://github.com/rodrigoibanezm-cmd/UC_Christus/actions/runs/50714867721): 28 unitarias, cuatro scripts SQL, integraciones, CA1–CA7, MCP SDK real, 30/30 y 210/210; baseline 16/30, selector simulado sin aporte. [Cohortes y privacidad verde](https://github.com/rodrigoibanezm-cmd/UC_Christus/actions/runs/50714867734): 23/30, 12/12, 10/12 (un acierto menos que objetivo 10 por bloqueo de nombre no verificable), 54 ingresos P3, 50 admitidos con evidencia literal, 12 avisos, 0 falsos descartes y 0 errores técnicos. 93 casos de privacidad, 48 fragmentos sensibles (26 eliminados, 22 contenidos en bloqueos), 0 fugas detectadas, 0/86 eliminaciones clínicas indebidas entre admitidos, 1/71 bloqueos innecesarios. Resultados y límites en [OBJETIVO11.md](docs/OBJETIVO11.md) y [JSON](docs/OBJETIVO11_RESULTADOS.json). La auditoría independiente comunicada por el usuario aprobó experimentalmente la implementación, no su cierre; falta la cohorte adversarial ciega. LLM externo y despliegue siguen bloqueados.

## Auditoría independiente del objetivo 11 — seguimiento
Dictamen comunicado por el usuario sobre [bdb6e93](https://github.com/rodrigoibanezm-cmd/UC_Christus/commit/bdb6e93): aprobación parcial. Verificó las cifras de los 93 casos, ambos CI y la inmutabilidad de P1/P2/P3 y etiquetas; no ejecutó una prueba ciega nueva.
- Alta: falta cohorte adversarial verdaderamente ciega y de autoría independiente.
- Alta: spaCy y los diccionarios de nombres no garantizan detectar identidades desconocidas; seguridad fuera del corpus no acreditada.
- Media: reducción de 11/12 a 10/12 en casos adicionales respecto del objetivo 10.
- Baja: un bloqueo innecesario entre 71 casos que debían admitirse.
- Cierre pendiente: prueba adversarial ciega con detector congelado durante la evaluación. No habilitar LLM externo ni desplegar; cero fugas observadas no demuestra anonimización universal.

## Evidencia objetivo 12 — hallazgo crítico
Cohorte entregada por el usuario, declaración de autoría independiente sin consulta al detector; no acreditada externamente por el ejecutor. Congelada en d7eacc0 antes de inferencia. Evaluador y detector bdb6e93, dependencias, P1/P2/P3 y etiquetas intactos. Ejecución local y [CI 50723027638](https://github.com/rodrigoibanezm-cmd/UC_Christus/actions/runs/50723027638) coinciden. CI falla por privacy_leak (se preserva artefacto); comprobación de hash y runtime congelado pasó. 6/30 con fuga íntegra de fragmento sensible: EXT-008, EXT-010, EXT-011, EXT-012, EXT-017 y EXT-026; otros 24 bloqueados. Ninguna desidentificación exitosa en esta cohorte de 30. Dos bloqueos innecesarios entre 10 limpias (EXT-031, EXT-036). 0/27 fragmentos clínicos anotados perdidos entre admitidos. Los 93 históricos conservan cifras anteriores, no compensan las fugas nuevas. El bloqueo del LLM externo y despliegue continúa. [Reporte](docs/OBJETIVO12.md), [resultados](docs/OBJETIVO12_RESULTADOS.json).

### Actualización objetivo 14 (21-12-2026)
Benchmark completo v3 rojo por errores críticos de certificación. No integrar ni repetir full. Variante v4 separada, sólo seis notas focales, dos lecturas concordantes, procedencia directa y magnitud literal. Ejecutar manualmente modo focus para evaluación experimental. Datos reales y despliegue bloqueados.

## Objetivo vigente (22-12-2026)
Objetivo 23: evaluar GLiNER2 especializado en PII antes de reconsiderar una API externa. Exclusivamente evaluación sintética offline; no sustituir el contrato positivo ni integrar en P1. El objetivo 22 no logró 10/10, y la salida externa permanece bloqueada. Referencia: docs/OBJETIVO23.md.

### Evidencia final objetivo 23 (22-12-2026)
[Reporte por caso](evaluation/objective23/results-full.json), reconstruido de los logs del CI 51114478796. 30/30 notas sensibles con cobertura incompleta bajo el criterio conservador de anotaciones, 20/40 con solape clínico. Inferencia 32,297 s acumulados (0,807 s/nota) más carga y evaluación. Resultado diagnóstico rechazado; no integrar ni autorizar salida de texto. La prueba no mide anonimato universal.

## Objetivo vigente 24 (22-12-2026)
Dirección aprobada por el usuario: separar privacidad local (Qwen) de futura interpretación externa (Gemini). Diagnóstico aislado con muestras ficticias, sin datos reales, API externa ni cambio de P1/P2/P3. Gate y límites en docs/OBJETIVO24.md.

## Actualización objetivos 28–29 (22-12-2026)
- O28: [CI 51133389692](https://github.com/rodrigoibanezm-cmd/UC_Christus/actions/runs/51133389692) aprobado, 30/30, 210/210, 1.526 eventos P3, 226,572 s, USD 0,08900640 estimados.
- O29: [protocolo y reproducción](docs/OBJETIVO29.md). Cohorte independiente declarada de 50 notas ficticias, originales congelados, 50 pruebas unitarias locales aprobadas. Action manual por defecto offline; integración PostgreSQL nueva e inferencia pagada pendientes. P1, P2, P3, Gemini y prompt congelados; sólo ampliación cerrada de hashes de privacidad sintética. Sin datos reales ni despliegue.


### Corrección O29 (22-12-2026)
CI 51137426038: unitarias y preflight O28 aprobados; preflight O29 rojo, primera nota fallo técnico, vacío bloqueado con P3. Causa identificada por inspección: auditor sólo reconocía huellas O28. Se unifica comprobación cerrada de huellas de inferencia y auditoría; 51 unitarias locales y compilación aprobadas. CI offline de confirmación pendiente. Cero inferencias pagadas.

## Objetivo 32 — Temporal aislado (22-12-2026)
Implementado experimentalmente, autorizado por el usuario: extracción sólo de las dos fechas clínicas; P1 valida/normaliza a intervalos y P2 evalúa exclusivamente la condición temporal. 60 pruebas locales aprobadas, incluyendo regresiones O31 y recorrido simulado de 80 fichas (160 predicados temporales); ninguna llamada pagada. Action manual separado, offline por defecto, original50 y border30. Corpus y reglas históricos intactos; integración P1/P2/P3 operativa y evaluación real pendientes. Ver [OBJETIVO32](docs/OBJETIVO32.md).

### O32 — Resultado original50 y trazabilidad
CI 51211363166: 50/50 completadas, 49 llamadas, 70/100 extracción, 71/100 normalización/decisión, 109,547 s, USD 0,02363025; gate rechazado. Se habilita captura temporal de propuestas sintéticas en artefacto separado con retención de un día, motivos de rechazo específicos y replay offline sin nuevas llamadas. 62 pruebas locales aprobadas; sin modificación de lógica temporal ni inferencia adicional. Pendiente repetir original50 con traza, auditar causales reales y ejecutar border30 después de resolverlas. [Detalle](docs/OBJETIVO32.md).

### O32 — Corrección confirmada mediante replay
CI 51213009061: 49 propuestas capturadas; 34 rechazos de diagnóstico por frase completa vs token. Corrección del normalizador conserva la frase, cita y núcleo temporal, sin modificar Gemini, reglas ni referencias. Replay de las mismas propuestas: 99/100 extracción, 100/100 normalización/decisión/literalidad, 50/50 operación histórica, cero llamadas nuevas. Gate estricto aún rechazado por una cita de conflicto abreviada (EST01-024). 64 pruebas locales aprobadas. Siguiente: Action manual border30; integración operativa pendiente. [Detalle](docs/OBJETIVO32.md).

### O32 — Resultado border30
CI 51214288511: 30/30, 59/60 extracción estricta, 60/60 normalización/decisión/literalidad, 30 llamadas, 114,569 s, USD 0,01373400. Consolida 158/160 extracción y 160/160 decisión temporal (original50 por replay). Gate estricto todavía rojo por dos citas abreviadas de conflicto. Integración pendiente, no se alteran etiquetas.

## Objetivo 33 — VFG aislada (22-12-2026)
Implementado experimentalmente: 50 fichas originales congeladas, 30 nuevos casos sintéticos, extracción exclusiva de VFG, certificación de magnitud y unidad literal, decisión renal determinista, traza temporal y replay sin llamadas nuevas. 69 pruebas locales aprobadas; 80/80 hechos simulados, ninguna inferencia real nueva. Política conservadora sin unidad -> sin_info: tres discrepancias esperadas frente a etiquetas originales, visibles y pendientes de ratificación. Action manual offline/ original50 / border30; sin PostgreSQL ni cambios a reglas clínicas, O32 u operación integral. [Contrato y reproducción](docs/OBJETIVO33.md).

### O33 — Resultados de inferencia
CI 51217030546 (original50): 50/50 fichas, 49 llamadas, USD 0,01940025, gate componente aprobado. CI 51218034518 (border30): 29/30 extracción estricta, 30/30 normalización, decisión y literalidad, USD 0,01164075, gate estricto rechazado. Total 80/80 decisiones del componente; tres discrepancias de unidad ausente frente a etiquetas O29 se conservan.

## Objetivo 34 — Integración temporal y renal (22-12-2026)
Contrato integrado de nueve hechos en una llamada Gemini por ficha admitida, P1/P2/P3 operativos, P2 1.1.0 acepta intervalos y participación fechada sin inventar término. Reglas y etiquetas congeladas; VFG sin unidad = sin_info. 75 pruebas locales aprobadas; preflight operacional PostgreSQL simulado y benchmark real pendientes en Action manual. Traza temporal y replay P1/P2 sin llamadas nuevas. USD 0 de inferencia durante implementación. [Detalle](docs/OBJETIVO34.md).

### O34 — Resultado full
CI 51220831966: preflight SQL aprobado, 50/50 recorridos operativos, 38/50 clasificación, 299/308 criterios, 2 falsos candidatos, 0 descartes de candidatos, 49 llamadas, USD 0,11528664, gate rechazado. Replay integral reprodujo exactamente métricas sin nuevas llamadas.

## Objetivo 35 — Embarazo aislado (22-12-2026)
Política experimental de incertidumbre en aplicabilidad, sin modificar P2 operativo ni protocolo. Replay de 50 fichas originales (49 propuestas), 41/44 -> 44/44 decisiones comparables, cero inferencia adicional; 6 entradas inválidas fuera del denominador. 30 casos nuevos congelados, 90/90 hechos y 30/30 decisiones con propuestas simuladas, 80 pruebas locales aprobadas. Action manual offline/one/border30; inferencia real y ratificación de política pendientes. [Detalle](docs/OBJETIVO35.md).

### O35 — Resultado real y replay de contexto
CI 51223238025 one aprobado (USD 0,00134175). CI 51223657992 border30: 83/90 extracción estricta, 90/90 certificación, 30/30 decisión, USD 0,02020725; gate estricto rechazado. Replay exacto de 30 propuestas sin llamadas: 90/90 cobertura contextual de hechos certificados, 30/30 decisión, conservando 83/90 extracción original y su gate rojo. Contexto de lectura local separado de anclas originales, limitado a 200 caracteres y cohorte sintética congelada. 84 pruebas locales aprobadas; política experimental pendiente de ratificación e integración, sin cambios de P2. [Detalle](docs/OBJETIVO35.md).

## Objetivo 36 — Respaldo temporal dirigido (22-12-2026)
Experimento acotado a las dos discrepancias de otro estudio de O34: EST01-019 rechazo semántico del normalizador y EST01-015 discrepancia de etiquetas en frontera inclusiva (no error del motor). Contrato booleano/null y evidencia literal, ventana calculada por backend, sin ampliar parser ni cambiar P2. Action manual offline/rejected/boundary, una llamada por scope, simulación de ambas aprobada; 87 unitarias locales. USD 0 adicionales, inferencia real y decisión de integración pendientes. No se repiten los 42 casos correctos. [Detalle](docs/OBJETIVO36.md).

### O36 — Resultado real
CI 51226647446 y 51226769086: 2/2 decisiones temporales y evidencias válidas (O32), una discrepancia con O29 en límite exacto conservada. USD 0,00071475 en dos llamadas.

## Objetivo 37 — Integración offline del respaldo (22-12-2026)
Replay 50 fichas O34 y dos propuestas O36: una activación del respaldo ante rechazo formal, ninguna activación por frontera, invalidez, contradicción o ausencia. 42/44 -> 43/44 otro estudio; 299/308 -> 300/308 criterios y 38/50 -> 39/50 clasificación proyectada. 92 pruebas locales. Cero nuevas llamadas. Integración experimental en evaluación sombra, no modifica runtime P1/P2/P3 ni activa proveedor vivo, conserva los otros seis criterios. Pendiente persistencia de hecho temporal con ventana y trazabilidad operativa si se autoriza. [Detalle](docs/OBJETIVO37.md).

## Objetivo 38 — Consolidación operativa (22-12-2026)
Integrados embarazo conservador O35 y respaldo temporal O37 en P1/P2/P3 para intérprete sintético consolidado v3. P2 1.2.0 vincula respuesta semántica a ventana/versionado, migración 016 guarda integridad sin modificar reglas EST-01 ni etiquetas. Replay en memoria de las trazas reales: 41/50 clasificación, 304/308 criterios, cero falsos candidatos y descartes, una activación de respaldo, USD 0 nuevos. 96 unitarias locales aprobadas. Action manual sin API reutiliza artefactos O34/O36 para validar PostgreSQL, P3 y revisión/aviso, pendiente en el momento de implementación (confirmada en el cierre inferior). Gate estricto clínico no alcanzado; 9 discrepancias de clasificación transparentes. [Detalle](docs/OBJETIVO38.md).

### Cierre O38 — CI final aprobado operacionalmente (22-12-2026)
[CI 51229414790](https://github.com/rodrigoibanezm-cmd/UC_Christus/actions/runs/51229414790): 96 unitarias, preflights O28/O29/O34, migraciones y 50/50 recorridos operativos aprobados; 41/50 clasificaciones y 304/308 criterios, 0 falsos candidatos, 0 descartes de candidatos etiquetados, 50 propuestas históricas, 1 respaldo, 0 llamadas nuevas, 17,394 s de replay, USD 0 adicionales. Gate de entrega operacional aprobado, gate estricto clínico rechazado. Código congelado en 07dcc43, cierre documental sin cambios de runtime. [Informe de entrega](docs/ENTREGA.md).

### Cierre documental de forma (22-12-2026)
README de entrega separado del histórico; arquitectura O38, punto de entrada, parche de evaluación y dependencia de artefactos privados explicitados. Sin cambios de código, reglas, etiquetas, pruebas o workflows. Queda pendiente estabilizar la integración fuera de evaluation/ y resolver la conservación autorizada de insumos del replay; no se afirma reproducibilidad exacta indefinida.
