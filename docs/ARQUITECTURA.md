# Arquitectura funcional y contrato backend–LLM — EST-01

## Arquitectura vigente — objetivo 38 (22-12-2026)

El código validado en [CI O38](https://github.com/rodrigoibanezm-cmd/UC_Christus/actions/runs/51229414790) es el commit `07dcc43cf9d6a51d80f6e6334e648b6701b5e458`. El flujo final es experimental sobre corpus sintético autorizado, sin despliegue. Conserva el principio rector: el modelo propone, el backend certifica y determina, el médico decide.

| Capa / responsabilidad | Implementación vigente |
|---|---|
| Entrada de validación | [run.py](../evaluation/objective38/run.py): verifica propuestas históricas O34/O36 y utiliza RecordedProvider; inyecta ConsolidatedInterpreter mediante un parche de evaluación de FixtureInterpreter O28. |
| Privacidad, ingreso y P1 | [ingress.py](../uc_christus/ingress.py), [p1_service.py](../uc_christus/p1_service.py): admisión, hechos tipados y evidencia; el [intérprete O38](../evaluation/objective38/interpreter.py) reutiliza O34, O35 y el respaldo temporal O36/O37 bajo control del backend. |
| Persistencia y P2 | PostgreSQL efímero con migración 016; [p2_service.py](../uc_christus/p2_service.py) selecciona P2 1.2.0 para el contrato consolidado versionado, y conserva la ruta histórica para versiones anteriores. Siete criterios y clasificación, sin modificar las etiquetas ni el protocolo. |
| Comunicación, P3 y auditoría | Aviso local y revisión humana, journal y MCP de solo lectura; recorrido operacional validado 50/50. |
| Proveedor vivo | [live.py](../evaluation/objective38/live.py), limitado al corpus sintético; no invocado en el CI O38. |

El flujo consolidado reside en evaluation/ y reutiliza módulos de objetivos anteriores; no es una interfaz estable del runtime. La consolidación en un punto de entrada propio e inyección explícita del intérprete sin parche de prueba queda pendiente de un refactor posterior. El replay exacto depende de propuestas privadas temporales, según [README](../README.md) y [detalle O38](OBJETIVO38.md). El CI aprobó operación y entrega, no el gate clínico estricto; [métricas y límites](ENTREGA.md).

## Arquitectura histórica hasta O13/O14 (referencia)

El contenido siguiente describe el diseño y los contratos en aquella etapa, no el punto de entrada consolidado O38.

Estado: arquitectura lógica consolidada, modelo físico, runtime histórico P1–P3 y MCP local validados en CI. Fecha: 21-12-2026. Corrección arquitectónica vigente: [Objetivo 14 — comprensión semántica local](OBJETIVO14.md), implementación experimental separada del runtime. El flujo y contrato históricos que siguen documentan lo construido hasta el objetivo 13, no la nueva alternativa. Sin despliegue.
Fuentes: [requisitos del desafío](REQUISITOS.md), protocolo original y [auditoría de datos](AUDITORIA_DATOS.md). La [metodología de diseño](METODOLOGIA_DISENO.md) define las responsabilidades canónicas; [STATUS.md](../STATUS.md) mantiene el estado vigente.

## 1. Principio rector

**El LLM interpreta. El software determina. El médico decide.**

- El backend define conceptos, tipos, reglas y verificaciones; realiza cruces, normaliza valores y ejecuta cálculos.
- El LLM local comprende lenguaje natural y propone hechos y evidencia literal conforme al contrato, sin vocabulario cerrado. No ejecuta consultas ni modifica datos, no calcula elegibilidad ni decide el resultado. La selección de IDs descrita en las secciones históricas ya no es la estrategia de comprensión local.
- Una opción de abstención debe existir siempre. El backend puede resolver directamente un hecho inequívoco; el LLM no es obligatorio para cada campo.
- La elección semántica es una hipótesis, no una certificación. La literalidad es necesaria, pero no suficiente: se controla contexto, temporalidad, negación, contradicción, pertenencia al paciente y pertinencia de la evidencia; si no pueden resolverse, se conserva incertidumbre.
- El alcance es preselección asistida sobre datos ficticios. No sustituye evaluación clínica ni contacta pacientes.

## 2. Flujo e instancias

Decisión de diseño para el prototipo: importación CSV local que activa evaluación automática de cada nota válida contra la versión publicada del estudio. API de integración futura, sin ficha clínica real. La salida inicial es una CLI local autenticada de avisos y revisión (panel web no implementado); no se envía correo real ni se contacta al paciente. Los canales de ingreso y salida son independientes y configurables por tenant. La elección de panel y automatización es una decisión técnica del diseño, no una exigencia del enunciado.

```mermaid
flowchart TD
    A[Equipo científico: estudio versionado] --> B[Backend: reglas y criterios]
    C[Origen local: CSV] --> T[Identidad y tenant de entrada]
    T --> D[Privacidad local]
    D -->|bloqueo| E[Revisión técnica]
    D -->|apto| F[Nota depurada y referencias]
    F --> G[P1 backend: pool de hechos y fragmentos]
    B --> G
    G -->|inequívoco| J[P1 validación]
    G -->|interpretación| H[LLM: selección acotada]
    H --> J
    J --> K[P2: elegibilidad determinista]
    B --> K
    K --> L[Servicio de avisos o revisión]
    L --> S[Validación tenant de salida y destinatario]
    S --> M[Médico: registra acción]
    M --> N[Equipo científico: evaluación humana]
    T -.-> P[P3: journal y linaje]
    D -.-> P
    E -.-> P
    J -.-> P
    K -.-> P
    L -.-> P
    S -.-> P
    M -.-> P
    P --> Q[MCP auditor: lectura autorizada]
    J --> Q
    K --> Q
    Q --> R[P4: agente externo de análisis]
```

| Instancia | Responsable | Entrada / salida |
|---|---|---|
| Configuración y publicación | Equipo científico | Protocolo → versión inmutable con criterios y fecha de referencia. |
| Ingreso | Sistema de origen / importador local | CSV o nota → identidad de integración, tenant validado, identificación interna y validación de formato. |
| Privacidad | Motor local, supervisado por responsable de privacidad | Nota original → texto depurado y referencias literales seguras; bloqueo si hay duda. |
| P1 preparación | Backend | Texto depurado, metadatos permitidos → candidatos acotados, opciones y fragmentos. |
| P1 interpretación | LLM, si se requiere | Selección de IDs o abstención; nunca respuesta clínica libre. |
| P1 validación | Backend | Selección → hechos aceptados, ausentes o conflictivos y evidencia trazable. |
| P2 evaluación | Backend determinista | Hechos aceptados + versión del estudio → siete resultados y clasificación. |
| Comunicación | Backend | Clasificación y criterios → aviso de hasta 60 palabras o cola operativa, previa autorización de salida. |
| P3 transversal | Backend | Eventos y referencias seguras de cada etapa → journal persistente y linaje. |
| MCP / P4 externo | Auditor autorizado | Consultas de P1/P2/P3 → evidencia, métricas y análisis sin mutación. |
| Revisión | Médico autenticado | Visto / aceptó evaluar / descartó; no modifica evidencia computada. |
| Confirmación | Equipo científico | Confirmación clínica fuera del alcance automatizado; puede solicitar nueva información. |
| Evaluación de calidad | Equipo científico/desarrollo | Benchmark offline con etiquetas, baseline y pruebas de privacidad. |

### Multi-tenant y fronteras de entrada/salida

Un tenant es una frontera de datos y permisos (institución o unidad organizativa); no equivale a un médico ni a un canal. Origen y destino se resuelven por separado: identidad autenticada de integración y pertenencia del estudio/nota al entrar; identidad del destinatario, pertenencia y permisos al salir. Se conserva source_tenant_id y destination_tenant_id en el contrato de entrega, derivados y comprobados por el backend. En esta versión deben coincidir con el tenant de la evaluación; si no coinciden, se deniega y registra el intento sin divulgar información del otro tenant. No se implementan relaciones ni transferencias entre tenants. Dos especialidades pueden representarse como tenants de prueba aislados, sin cruzar historiales clínicos.

Cada entidad operativa tiene tenant_id, referencias compuestas y políticas RLS; rol runtime sin bypass ni propiedad de tablas, contexto transaccional validado, incluyendo jobs y MCP. No confiar en tenant del cliente ni usar tenant por defecto. El modelo físico debe probar acceso cruzado, reutilización de conexiones, exportaciones y notificaciones. Los códigos PAC/MED sólo son únicos dentro de su tenant. El actor de ingreso y el médico destinatario pueden ser diferentes; no se deduce autorización de su coincidencia.

### Frontera de confianza y privacidad

La nota original nunca se envía a un LLM externo ni se almacena en el entorno desplegado; se procesa en el origen local. El paso local conserva, solo dentro de su perímetro, la relación entre posiciones originales y fragmentos intactos autorizados en manifiestos duraderos por tenant/run/nota. La recuperación exige RAW exacto, versión, contexto de ingreso y confirmación P3; sin ellos bloquea. Ver [contrato de privacidad](PRIVACIDAD.md). Se valida que cada fragmento sea literal en la nota original, antes de transmitirlo. La anonimización puede usar sustituciones u omisiones para el texto contextual, pero una cita no puede contener sustituciones ni unir segmentos discontinuos simulando una cita literal. Si no puede obtenerse evidencia segura, se omite y se registra incertidumbre. Se comprueba nuevamente privacidad en el payload y en la salida. Los códigos PAC y MED son seudónimos de demostración, no una garantía de anonimato clínico real.

No enviar al proveedor IDs permanentes de pacientes/médicos, etiquetas, nota cruda, logs sensibles ni mapas de redacción. Usar IDs efímeros de solicitud y opciones. El despliegue excluye `data/original/` y etiquetas. La trazabilidad conserva referencias y versión del control de privacidad, nunca los valores personales ocultados. La identidad local se vincula al login PostgreSQL (migración 011); autenticación web y proveedor IA real no implementados. La arquitectura no depende de un proveedor.

## 3. Contrato lógico backend–LLM (P1)

### 3.1 Preparación determinista

El backend genera fragmentos literales seguros con IDs estables dentro de la evaluación y posición/rango en la nota depurada. Construye opciones únicamente desde esos fragmentos y metadatos validados de origen:
- Candidatos de edad y valores numéricos con unidad; fechas y su precisión; códigos diagnósticos permitidos; menciones de embarazo, medicación, VFG, participación en estudios y su temporalidad.
- Interpretaciones permitidas por campo: por ejemplo, uso actual / negación actual / histórico / indeterminado, asociación con paciente o tercero, tipo de medición.
- Para cada campo, opciones identificadas por el backend con valor normalizado provisional, significado permitido y referencias de evidencia. Puede enviar contexto depurado suficiente para interpretación, nunca valores personales. Cuando una opción necesita dos fragmentos, ambos se validan por separado.
- Cálculo de umbrales, intervalos de fechas, comparación numérica y códigos canónicos siempre en backend. No limitar el generador de candidatos a las plantillas del benchmark ni asignar resultados por ID de nota.

### 3.2 Solicitud y respuesta

Ejemplo sintético de contrato para un solo campo; los IDs y contenidos son ilustrativos, no una nota del corpus.

Solicitud del backend:

```json
{
  "request_id": "REQ-001",
  "field": "insulin_current",
  "evidence": [
    {"id": "E1", "text": "No usa insulina."}
  ],
  "options": [
    {"id": "O1", "meaning": "current_use", "evidence_ids": ["E1"]},
    {"id": "O2", "meaning": "current_non_use", "evidence_ids": ["E1"]},
    {"id": "O3", "meaning": "indeterminate", "evidence_ids": []}
  ]
}
```

Respuesta esperada del LLM:

```json
{"request_id":"REQ-001","selected_option_id":"O2"}
```

- Respuesta estructurada estricta: sólo request ID y opción permitida; sin campos adicionales, sin justificación libre o cita generada. En ejecución por lote, un resultado por campo/solicitud, sin cruzar sus opciones.
- El backend reconstruye texto y valor desde su propio registro; no consume valores, cálculos o citas inventados por el LLM.
- Validar identidad de solicitud, pertenencia de cada opción y fragmento, esquema, tipo/unidad, relaciones, literalidad validada en origen, privacidad y contradicciones comprobables. Una opción formalmente válida puede estar semánticamente equivocada: si el backend no puede resolver una inconsistencia conservadoramente, abstenerse y registrar motivo, sin fingir una garantía semántica absoluta.
- Respuesta inválida, timeout, no match/ambigüedad o hipótesis conflictivas → estado técnico/semántico explícito. Reintento dirigido opcional, máximo dos intentos de corrección por campo, no relanzamientos indefinidos; conservar la selección inicial y correcciones sin PII. Si persiste, hecho indeterminado. Nunca convertir una falla técnica en descarte clínico. Una nota bloqueada por privacidad no continúa hacia el LLM.
- Los textos clínicos son datos no confiables, no instrucciones para el modelo ni el backend; no habilitar herramientas o acciones externas al LLM.

## 4. P2 — cálculo de elegibilidad

P2 recibe hechos estructurados aceptados, con estado y procedencia, más la versión del estudio. El protocolo EST-01 tiene tres inclusiones y cuatro exclusiones: edad 40–75 inclusive; DM2 E11 con antigüedad mínima de un año; HbA1c 7,5–10,0 inclusive; embarazo (no aplica para hombres o edad estrictamente mayor que 50); VFG menor que 30; insulina; otro estudio en los últimos seis meses. Fecha de referencia fija 16-12-2026. Fechas incompletas en el límite generan incertidumbre.

Cada criterio devuelve `cumple | no_cumple | sin_info | no_aplica` (no_aplica previsto sólo para embarazo en EST-01), hechos y fragmentos seguros relacionados, regla aplicada y motivo controlado. No se confunde ausencia de información con ausencia de exclusión. La cita de no_aplica se fundamenta en evidencia de edad/sexo que permita determinar aplicabilidad, nunca en una negación inventada.

Prioridad determinista:
1. Una inclusión incumplida o una exclusión cumplida, ambas sustentadas sin contradicción relevante → `no_candidato`.
2. Sin descarte sustentado y con uno o más criterios sin_info → `revisar`.
3. Todas las inclusiones cumplidas, todas las exclusiones no_cumple/no_aplica → `candidato` (presentación «posible candidato»).
4. Una evaluación bloqueada, incompleta por fallo de infraestructura o no ejecutada tiene estado técnico; no debe emitir un resultado clínico final no sustentado.

Implementación: [P2](P2.md), protocolo EST-01 v1 versionado y migración 007 de integridad de etapas. El LLM jamás recibe las opciones candidato/no_candidato para seleccionar. CA1 (0/10 descartes erróneos) se mide offline, no se usa la etiqueta para proteger artificialmente un caso en runtime.

## 5. Comunicación, estados y P3 transversal

Enrutamiento de diseño del prototipo:
- Posible candidato: aviso al médico responsable.
- Revisar: cola de casos que requieren información, no presentarlos como candidatos confirmados.
- No candidato: resultado consultable con su evidencia; sin aviso proactivo de candidatura.
- Fallo/bloqueo técnico: cola de soporte/privacidad; no decisión clínica.

El aviso se arma por plantilla determinista, máximo 60 palabras, sólo PAC-### como referencia del paciente, criterios satisfechos y faltantes cuando corresponda. No contiene PII ni envía comunicaciones al paciente. Médico se asigna por metadato validado del origen, nunca por decisión del LLM. Para auditoría, separar tres dimensiones de estado:

| Dimensión | Estados propuestos | Responsable |
|---|---|---|
| Pipeline técnico | recibido, privacidad_validada, bloqueado_privacidad, p1_en_curso, p1_validado, p2_evaluado, aviso_generado, error_tecnico | Backend / privacidad |
| Resultado computado | candidato, no_candidato, revisar; ausente hasta P2 | P2 |
| Aviso/revisión | pendiente, visto, acepto_evaluar, descartado | Médico autenticado |

Eventos médicos se registran append-only con código de actor autorizado, fecha, tipo y referencia al aviso. Una acción de aceptar evaluar no equivale a elegibilidad confirmada; la decisión humana no sobrescribe la evaluación técnica. Confirmación científica permanece fuera del flujo automatizado.

### P3 — journal permanente

P3 registra desde el primer ingreso admitido, antes de P1, y también los casos bloqueados, fallidos, descartados o sin aviso. Un run_id correlaciona eventos y referencias de evidencia, versiones de protocolo, privacidad, extractor, modelo/prompt, motor de reglas y plantilla; estados, motivos, intentos, duración y costo cuando esté disponible (desconocido no es cero). No guardar notas crudas, PII, prompts sensibles ni mapas de identidad. Existe un ámbito de seguridad restringido para identidad sin tenant verificable; no se atribuyen referencias ajenas ni se afirma cobertura completa de intentos no autenticados. Los fallos de persistencia conservan registro seguro local (implementado); reconciliación atribuible e idempotente implementada; no resueltos quedan locales. Ver [comunicación y recuperación P3](COMUNICACION_P3.md). No se afirma persistencia remota sin confirmación.

Journal append-only para runtime; correcciones y reejecuciones generan nuevos eventos y referencias a la ejecución previa. Estado de negocio y evento correspondiente se confirman en la misma transacción. La migración 005 automatiza el journal de mutaciones clínicas y configuración de estudios mediante triggers; los eventos sin mutación se registran explícitamente. Si no se puede persistir el evento crítico, no se confirma el avance ni se emite aviso. Reintentos con claves de idempotencia. La revisión humana no sobrescribe P1/P2. Persistencia durante el ciclo de vida del prototipo; retención clínica real fuera de alcance. La auditoría debe reconstruir cualquier resultado desde referencias y versiones sin depender de logs efímeros.

## 6. Modelo de datos lógico (propuesta PostgreSQL)

Ocho entidades funcionales originales, ampliadas con cuatro entidades de control (tenants, actors, tenant_memberships, execution_journal). El esquema físico está versionado en db/migrations, con [contrato y diferencias](MODELO_DATOS.md); no se ha desplegado. Todas las tablas operativas de la lista llevan tenant_id obligatorio, claves y referencias compuestas de pertenencia; los actores usan identificadores opacos, sin PII clínica. La relación de ingreso y salida se verifica en backend y base de datos. El run_id existe incluso si no se crea nota o evaluación.

| Tabla | Clave y campos esenciales | Propósito |
|---|---|---|
| tenants | tenant_id (PK), tenant_code, status | Frontera de aislamiento. |
| actors | actor_id (PK), subject_ref, status | Identidad opaca autenticada, sin PII clínica. |
| tenant_memberships | tenant_id, actor_id, role, status | Membresía y rol; PK compuesta. |
| execution_journal | tenant_id, event_id, run_id, sequence, event_type, stage, actor_ref, safe_refs, versions, reason_code, occurred_at | P3 append-only; UNIQUE(tenant_id, run_id, sequence); admite ejecución bloqueada sin evaluation_id. |
| clinical_notes | note_id (PK), run_id de origen obligatorio, patient_code, physician_code, identifier_type, biological_sex_code, redacted_text, revision, privacy_status, privacy_version, created_at | Nota depurada y metadatos mínimos; múltiples notas por paciente. Identidad lógica de nota + revisión inmutable. |
| studies | study_version_id (PK), study_code, version, reference_date, status, published_at | Versionar estudios; UNIQUE(study_code, version). |
| study_criteria | criterion_id (PK), study_version_id (FK), criterion_code, kind, rule_type, parameters, order | Configuración versionada; UNIQUE(study_version_id, criterion_code); reglas de catálogo y parámetros tipados, no código arbitrario. |
| evaluations | evaluation_id (PK), run_id, note_id (FK), study_version_id (FK), reference_date, pipeline_status, result, engine_versions, input_fingerprint, created_at, completed_at | Ejecución correlacionada, histórica; re-procesar crea otra ejecución. Clave de idempotencia por revisión, versión y solicitud, para evitar avisos duplicados. |
| clinical_facts | fact_id (PK), evaluation_id (FK), field_code, state, normalized_value, unit, safe_evidence, choice_audit, source | P1; estado extraído/ausente/conflictivo; evidencia estructurada con IDs, rangos depurados y literalidad verificada en origen; historial de elecciones sin PII. |
| criterion_results | criterion_result_id (PK), evaluation_id (FK), criterion_id (FK), status, fact_refs, reason_code, applied_rule | P2; UNIQUE(evaluation_id, criterion_id); referencias a hechos de la misma evaluación, criterio de su misma versión. |
| medical_alerts | alert_id (PK), evaluation_id (FK, UNIQUE), physician_code, source_tenant_id, destination_tenant_id, message, status, created_at | Comunicación; máximo un aviso por evaluación y por tenant/PAC/versión de estudio/médico asignado; paciente por código. |
| alert_events | event_id (PK), alert_id (FK), actor_code, event_type, occurred_at | Trazabilidad de acciones humanas, append-only. |

```mermaid
erDiagram
    tenants ||--o{ tenant_memberships : autoriza
    actors ||--o{ tenant_memberships : pertenece
    tenants ||--o{ clinical_notes : aisla
    tenants ||--o{ studies : aisla
    tenants ||--o{ execution_journal : registra
    clinical_notes ||--o{ evaluations : origina
    studies ||--o{ study_criteria : define
    studies ||--o{ evaluations : aplica
    evaluations ||--o{ clinical_facts : P1
    evaluations ||--o{ criterion_results : P2
    study_criteria ||--o{ criterion_results : evalua
    evaluations ||--o| medical_alerts : comunica
    medical_alerts ||--o{ alert_events : registra
```

El esquema físico usa tablas puente para evidencia y hechos, execution_runs para ingreso sin evaluación, y security_events separado para identidad no verificable y study_journal para configuración sin ingreso clínico. Las referencias de pertenencia son FK compuestas. JSONB se reserva para valores, parámetros y metadatos estructurados. Ver MODELO_DATOS.md. Nada de etiquetas entra en el esquema operativo. El corpus de evaluación se lee localmente aparte. Las notas originales y mapas de identidad/redacción no forman parte del modelo desplegado.

## 7. MCP de auditoría y P4

MCP de solo lectura implementado localmente (ver [contratos y ejecución](MCP_AUDITOR.md)), fuera del flujo crítico. No ejecuta evaluación, modifica registros, contacta pacientes ni expone RAW, etiquetas operativas, secretos o datos personales. Usa servicios de consulta existentes y rol de lectura restringido, sin SQL arbitrario. Autenticación y autorización por tenant y herramienta; el tenant se deriva del contexto, no del parámetro del agente. Paginación y límites de consulta; errores explícitos y auditoría de accesos sin recursión.

Contratos implementados (stdio local; esquema y parámetros exactos en MCP_AUDITOR.md):

| Herramienta | Entrada | Salida |
|---|---|---|
| get_evaluation | evaluation_id | P1/P2, estados, citas seguras y versiones; referencias a P3. |
| get_run_trace | run_id, cursor | Eventos ordenados, estados, motivos y referencias seguras. |
| list_evaluations | filtros tipados, cursor | Resultados del tenant con paginación. |
| get_quality_summary | versión, período | Conteos y denominadores, fallos, faltantes, costos conocidos; métricas de benchmark sólo de corridas offline autorizadas y separadas. |

El agente externo puede investigar, contrastar y explicar usando esas herramientas: es el rol P4, sin desplegar un orquestador propio. El backend calcula métricas, no el MCP ni el agente. Cada respuesta identifica alcance, versión, referencias y limitaciones; si no hay evidencia, devuelve desconocido. Pruebas: reconstrucción de candidato, descarte, revisar y bloqueo; aislamiento de tenant; denegación de mutación; ausencia de PII; concordancia con consultas backend. El MCP no sustituye auditoría independiente del código ni evaluación offline.

## 8. Estado de decisiones y siguiente objetivo

| Decisión | Estado |
|---|---|
| Privacidad local y separación P1/P2/P3 | Gate local, P1 y P2 implementados y probados |
| Backend construye pool acotado; LLM sólo selecciona; backend valida/cruza/calcula | Acordada como principio de diseño |
| Contrato de IDs/estados y validación de selección | Implementado; selector simulado en CI, proveedor real pendiente |
| Evaluación automática por CSV y panel de avisos | Decisión técnica para prototipo; sin integración clínica ni correo real |
| Responsabilidades/estados por actor | Documentados como modelo de trabajo |
| Multi-tenant, P3 transversal, MCP de lectura y P4 externo | Implementados y validados en CI; P4 agente externo, no desplegado |
| Modelo físico PostgreSQL | DDL y pruebas aprobados en CI; sin despliegue |
| Stack, modelo IA, alojamiento, baseline y pruebas | Pendientes |
| Código de aplicación, infraestructura y resultados de evaluación | Flujo local completo y benchmark sintético implementados; sin infraestructura desplegada |

Evaluación y entrega: ver [README](../README.md) y [controles de entrega](ENTREGA.md). Benchmark de 30 etiquetas: 30/30 clasificaciones y 210/210 criterios correctos; baseline 16/30. Selector simulado sin aporte incremental medido. Autenticación local por login, anclaje HMAC y P3 de accesos implementados; validación final según STATUS.md. No se afirma aptitud clínica real, autenticación web ni despliegue. Auditoría independiente final pendiente.

## Actualización experimental — objetivo 10
Consultar [OBJETIVO10.md](OBJETIVO10.md) y [reporte de evaluación](../evaluation/objective10/REPORT.md) para el estado vigente. La descripción anterior conserva la arquitectura y evidencia histórica de objetivos 1–9. El candidato local usa política lexical de privacidad independiente de la gramática de P1, interpretación variable y certificación estructurada del sexo N231 mediante migración 012. P2/P3 mantienen responsabilidad. Sin ingreso remoto ni transporte LLM externo hasta auditoría independiente; no es una política aprobada para datos reales.

## Actualización experimental — objetivo 11
Ver [OBJETIVO11.md](OBJETIVO11.md). Sólo cambia la frontera local de privacidad previa a P1; P1, P2, P3 y modelo de datos congelados. La política ya no usa una lista de vocabulario clínico. Los resultados de los objetivos anteriores son históricos y no acreditan el control de privacidad nuevo. Sin LLM externo ni despliegue; auditoría independiente pendiente.

## Cambio de diseño acordado — objetivo 13 (pendiente de implementación)
El [objetivo 12](OBJETIVO12.md) rechazó el cierre de privacidad (6/30 notas sensibles con fuga). La política de detección y redacción del objetivo 11 sigue siendo la implementación experimental histórica; el nuevo diseño invierte el control: RAW local → extracción por contrato positivo del estudio → verificación de hechos y citas mínimas → P1 → P2 → comunicación; P3 permanece transversal y P4/MCP de lectura. No pasa prosa residual por defecto ni se bloquea toda la nota sólo por contener texto irrelevante. Sólo se autorizan campos tipados y evidencia literal, pertinente, contextual y segura; incertidumbre por criterio → sin información, con reglas P2 intactas. El flujo y contrato previos descritos arriba documentan el runtime existente, no este cambio aún pendiente. Ver [checklist, frontera y aceptación propuesta](OBJETIVO13.md). LLM externo, datos reales y despliegue permanecen bloqueados.
