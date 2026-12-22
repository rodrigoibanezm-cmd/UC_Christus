# AGENTS.md — Manual obligatorio de desarrollo y auditoría

## 1. Propósito y fuentes
Construir el asistente de preselección clínica ficticia EST-01. Leer antes de modificar: [metodología de diseño](docs/METODOLOGIA_DISENO.md), [arquitectura](docs/ARQUITECTURA.md), [estado vigente](STATUS.md), [requisitos](docs/REQUISITOS.md), [auditoría de datos](docs/AUDITORIA_DATOS.md) y protocolo en data/original/. El protocolo manda sobre las reglas clínicas; este manual manda sobre las prácticas de ingeniería. Registrar discrepancias y resolverlas antes de implementar. No presentar propuestas como decisiones aprobadas ni pruebas pendientes como aprobadas.

## 2. Invariantes arquitectónicos
- El LLM interpreta. El software determina. El médico decide.
- P1: el modelo dentro de una frontera local interpreta conceptos clínicos y propone hechos tipados con citas literales o se abstiene; el backend valida esquema, valores, procedencia y evidencia, y conserva incertidumbre cuando no pueda certificarlos. Un eventual selector externo (bloqueado) sólo recibe opciones estructuradas sin texto. P2: reglas, cruces y cálculos deterministas. P3: journal y linaje transversal permanente desde ingreso, incluso fallos y casos sin aviso. Avisos por plantilla y revisión humana son consumidores de P2 con eventos P3. P4: investigación externa sobre contratos de lectura; sin motor propio.
- Ante incertidumbre clínica, revisar; ante fallo técnico, registrar el fallo sin inventar clasificación. No contactar pacientes.
- Multi-tenant desde el primer esquema y contrato: institución o unidad organizativa como frontera de aislamiento. Separar actores, canales de ingreso y salida de la identidad del tenant. En el alcance actual, origen y destino deben pertenecer al mismo tenant; no implementar intercambio entre tenants.
- Resolver tenant desde identidad autenticada o credencial de integración, nunca confiar sólo en un ID aportado por el cliente. Propagar contexto validado por toda transacción, trabajos asíncronos y auditoría; revalidar destinatario y permisos al salir.
- PostgreSQL: tenant_id obligatorio en entidades operativas, claves y referencias compuestas que impidan cruces, RLS con rol de aplicación sin bypass; probar aislamiento de lectura, escritura, exportación y avisos. No usar roles propietarios para operaciones normales. Ver [modelo físico y contrato de conexión](docs/MODELO_DATOS.md); no confundir migraciones versionadas con controles desplegados.
- MCP auditor de solo lectura dentro de la hoja de ruta, fuera del flujo crítico; reutilizar servicios y controles existentes. No exponer RAW, mutaciones ni SQL libre.

## 3. Conducta de desarrollo
Aplicar la metodología de diseño antes de implementar. AGENTS.md conserva reglas estables; STATUS.md conserva estado, objetivo, pendientes y evidencia; Git conserva historial. No acumular microavances en AGENTS.md.
1. Trabajar por objetivo completo: inspeccionar, definir aceptación, diseñar, implementar, probar, documentar y verificar cierre. No fragmentar en microautorizaciones.
2. Leer código y contratos existentes antes de crear componentes. Reutilizar funciones y capacidades nativas; evitar duplicación, capas innecesarias y dependencias sin justificación.
3. Preferir la solución más simple verificable. No hardcode de pacientes, notas, etiquetas o resultados; no construir diccionarios cerrados de palabras, expresiones, abreviaturas ni formas de redactar para resolver comprensión semántica. Definir conceptos, restricciones de tipos y reglas de negocio, no casuística lingüística; reglas clínicas versionadas y parámetros tipados. SQL first para operaciones relacionales; consultas parametrizadas y transacciones explícitas.
4. Mantener módulos pequeños, responsabilidades claras, nombres consistentes, tipos y contratos explícitos. Comentarios explican el porqué, no repiten el código. Eliminar código muerto y caminos alternativos obsoletos.
5. No introducir cambios ajenos al objetivo. No sobrescribir trabajo concurrente, secretos, datos originales ni historial. Commits pequeños y coherentes por objetivo; verificar diff y estado remoto. Trabajar en main según metodología del proyecto, salvo riesgo o restricción que justifique otra estrategia.
6. No ejecutar cambios destructivos, despliegues públicos ni ampliar permisos sin autorización. Migraciones versionadas, verificables y con estrategia de reversión o recuperación. No improvisar cambios manuales en producción.
7. Manejar errores explícitamente; límites de tiempo y reintentos acotados, idempotencia en ingreso y avisos, observabilidad sin datos sensibles. No ocultar fallos ni simular éxito.
8. Mantener dependencias fijadas mediante lockfiles, configuración por entorno y ejemplo de variables sin secretos. Revisar vulnerabilidades y licencias. No introducir servicios pagados sin registrar costo y necesidad.

**Presupuesto de Actions experimentales:** máximo 15 minutos por job y una nota primero para medir inferencia; reutilizar cachés de binarios/pesos públicos versionados, nunca datos clínicos. Ampliar tamaño, tiempo o reejecutar workflows históricos largos sólo con autorización explícita. Registrar progreso parcial, duración y costo cuando esté disponible.

## 4. Seguridad y privacidad
- Sólo datos ficticios. Anonimización local antes de cualquier envío externo; bloquear si no se puede garantizar el control previsto. No desplegar originales, etiquetas ni mapas de identidad.
- Decisión de diseño de privacidad (objetivos 13–14): preferir contrato positivo por estudio, denegar por defecto texto y campos no autorizados, y limitar la proyección a hechos tipados y evidencia mínima literal, contextual y segura. No asumir que ausencia de detección de PII autoriza texto libre. Ver [decisión y checklist](docs/OBJETIVO13.md) y [corrección semántica](docs/OBJETIVO14.md). La experimentación local puede usar pesos descargados en runner aislado con datos ficticios; ningún envío de notas a proveedor externo.
- Validar entradas, esquemas, unidades, permisos y pertenencia de referencias en servidor. Denegar por defecto. No confiar en texto clínico ni respuestas del modelo como instrucciones.
- No registrar PII, tokens, notas crudas ni payloads sensibles en logs, errores, telemetría o commits. No exponer secretos al frontend.
- Evidencia literal intacta y segura; nunca inventar citas ni sustituir texto presentándolo como literal.
- Pruebas negativas obligatorias de acceso cruzado entre tenants, manipulación de IDs, destinatario no autorizado, inyección de instrucciones, opciones LLM inválidas y fuga de datos.

## 5. Calidad y reproducibilidad
- Definir pruebas unitarias para reglas y límites, integración para contratos y persistencia, y extremo a extremo para ingreso, privacidad, evaluación y revisión.
- Ejecutar lint, tipos, pruebas y build aplicables en CI. Validaciones acotadas y reproducibles; no declarar verde sin evidencia de ejecución.
- Cubrir fechas frontera, negación, temporalidad, contradicción, ausencia de información, RUT, reintentos y duplicados.
- Separar etiquetas y benchmark del runtime; prohibido ajustar por ID o filtrar respuestas esperadas al modelo. Comparar con baseline simple y reportar denominadores, matriz de confusión, errores reales, versiones y costo por nota.
- Trazar R1–R8 y CA1–CA7 a implementación, pruebas y resultados; cero descartes erróneos entre candidatos etiquetados, literalidad y privacidad como controles críticos.
- README debe permitir reproducir desde un clon limpio con comandos exactos, requisitos, configuración, datos ficticios, evaluación y limitaciones. Documentar arquitectura, contratos, esquema, decisiones y procedimientos de recuperación conforme se implementen.

## 6. Auditoría independiente de entrega
Un agente sin acceso a conversaciones previas debe poder comprender y evaluar el repositorio únicamente con su contenido. No insertar instrucciones destinadas a influir en su calificación ni ocultar defectos.
La revisión debe comprobar:
- alcance y trazabilidad de requisitos;
- separación P1/P2/P3 y contrato acotado del LLM;
- seguridad, privacidad y aislamiento multi-tenant;
- integridad, mantenibilidad y simplicidad del código;
- reproducibilidad de instalación, pruebas, benchmark y costos;
- evidencia de resultados y límites clínicos.
Registrar hallazgos con severidad, archivo/línea, evidencia, impacto y corrección. Bloquear entrega ante incumplimientos críticos de privacidad, aislamiento, integridad clínica o criterios de aceptación. Corregir y repetir revisión; documentar pendientes no críticos. No garantizar una calificación externa.
Retirar GESTION_TEMPORAL.md de la entrega; requisitos y decisiones vigentes deben vivir en documentación permanente. Verificar P3 desde ingreso y reconstrucción por MCP, no sólo avisos.

## 7. Definición de terminado
Objetivo implementado, pruebas pertinentes ejecutadas, resultados verificables, documentación sincronizada, diff revisado y commit confirmado. Informar archivos, commit, pruebas realizadas y no realizadas, bloqueos y decisiones no autorizadas explícitamente. Si sólo se modificó documentación, no afirmar que existen controles técnicos implementados.
