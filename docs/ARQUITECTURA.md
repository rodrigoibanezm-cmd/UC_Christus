# Arquitectura funcional y contrato backend–LLM — EST-01

Estado: diseño lógico documentado, sujeto a revisión antes de implementación. Fecha: 17-12-2026.
Fuentes: enunciado y `data/original/criterios_EST-01.md`; [auditoría de datos](AUDITORIA_DATOS.md); decisiones de trabajo registradas en `GESTION_TEMPORAL.md`.
Referencia conceptual: [arquitectura Bonos Dealers](https://github.com/rodrigoibanezm-cmd/Cidef_bonos_dealers/blob/main/docs/architecture.md), [extracción y auditoría](https://github.com/rodrigoibanezm-cmd/Cidef_bonos_dealers/blob/main/docs/document_extraction.md) y [lookup de versiones y vigencias](https://github.com/rodrigoibanezm-cmd/Cidef_bonos_dealers/blob/main/docs/price_lookup_motor_llm.md). Se traslada el patrón de separación, determinismo y resolución explícita de ambigüedad, no las reglas comerciales ni datos del repositorio de referencia.

## 1. Principio rector

**El LLM interpreta. El software determina. El médico decide.**

- El backend obtiene y prepara los hechos observables, genera el universo acotado de opciones, realiza cruces, normaliza valores y ejecuta cálculos.
- El LLM utiliza su capacidad semántica únicamente para elegir entre opciones provistas por el backend. No inventa evidencia, identificadores ni valores, no ejecuta consultas ni modifica datos, no calcula elegibilidad ni decide el resultado.
- Una opción de abstención debe existir siempre. El backend puede resolver directamente un hecho inequívoco; el LLM no es obligatorio para cada campo.
- La elección semántica es una hipótesis, no una certificación. La literalidad es necesaria, pero no suficiente: se controla contexto, temporalidad, negación, contradicción, pertenencia al paciente y pertinencia de la evidencia; si no pueden resolverse, se conserva incertidumbre.
- El alcance es preselección asistida sobre datos ficticios. No sustituye evaluación clínica ni contacta pacientes.

## 2. Flujo e instancias

Propuesta operativa para el prototipo: activar la evaluación automáticamente al ingresar una nota válida, contra la versión publicada del estudio aplicable. Esta modalidad es la recomendada por el diseño, **pendiente de ratificación funcional**; el mismo motor admite ejecución masiva CSV para el desafío y futura integración por API. No requiere integrar una ficha clínica electrónica real.

```mermaid
flowchart TD
    A[Equipo científico: publica estudio versionado] --> B[Backend: reglas y criterios]
    C[Origen local: CSV o nota clínica] --> D[Privacidad local y control de salida]
    D -->|bloqueo| E[Revisión técnica/privacidad]
    D -->|apto| F[Nota depurada y referencias verificadas]
    F --> G[P1 backend: pool de hechos y fragmentos]
    B --> G
    G -->|opción inequívoca| J[Validación y consolidación P1]
    G -->|requiere interpretación| H[LLM: selección acotada]
    H --> I[Backend: valida selección y cita]
    I --> J
    J --> K[P2: reglas deterministas de elegibilidad]
    B --> K
    K --> L[P3: aviso o cola de revisión]
    L --> M[Médico tratante: registra acción]
    M --> N[Equipo científico: evaluación humana]
```

| Instancia | Responsable | Entrada / salida |
|---|---|---|
| Configuración y publicación | Equipo científico | Protocolo → versión inmutable con criterios y fecha de referencia. |
| Ingreso | Sistema de origen / importador local | CSV o nota → identificación interna y validación de formato. |
| Privacidad | Motor local, supervisado por responsable de privacidad | Nota original → texto depurado y referencias literales seguras; bloqueo si hay duda. |
| P1 preparación | Backend | Texto depurado, metadatos permitidos → candidatos acotados, opciones y fragmentos. |
| P1 interpretación | LLM, si se requiere | Selección de IDs o abstención; nunca respuesta clínica libre. |
| P1 validación | Backend | Selección → hechos aceptados, ausentes o conflictivos y evidencia trazable. |
| P2 evaluación | Backend determinista | Hechos aceptados + versión del estudio → siete resultados y clasificación. |
| P3 comunicación | Backend | Clasificación y criterios → aviso de hasta 60 palabras o cola operativa. |
| Revisión | Médico autenticado | Visto / aceptó evaluar / descartó; no modifica evidencia computada. |
| Confirmación | Equipo científico | Confirmación clínica fuera del alcance automatizado; puede solicitar nueva información. |
| Evaluación de calidad | Equipo científico/desarrollo | Benchmark offline con etiquetas, baseline y pruebas de privacidad. |

### Frontera de confianza y privacidad

La nota original nunca se envía a un LLM externo ni se almacena en el entorno desplegado; se procesa en el origen local. El paso local conserva, solo dentro de su perímetro, la relación entre posiciones originales y fragmentos intactos autorizados. Se valida que cada fragmento sea literal en la nota original, antes de transmitirlo. La anonimización puede usar sustituciones u omisiones para el texto contextual, pero una cita no puede contener sustituciones ni unir segmentos discontinuos simulando una cita literal. Si no puede obtenerse evidencia segura, se omite y se registra incertidumbre. Se comprueba nuevamente privacidad en el payload y en la salida. Los códigos PAC y MED son seudónimos de demostración, no una garantía de anonimato clínico real.

No enviar al proveedor IDs permanentes de pacientes/médicos, etiquetas, nota cruda, logs sensibles ni mapas de redacción. Usar IDs efímeros de solicitud y opciones. El despliegue excluye `data/original/` y etiquetas. La trazabilidad conserva referencias y versión del control de privacidad, nunca los valores personales ocultados. El esquema de autenticación y el modelo/proveedor de IA se seleccionarán después; la arquitectura no depende de un proveedor.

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

El LLM jamás recibe las opciones candidato/no_candidato para seleccionar. CA1 (0/10 descartes erróneos) se mide offline, no se usa la etiqueta para proteger artificialmente un caso en runtime.

## 5. P3 — comunicación y estados

Propuesta de enrutamiento:
- Posible candidato: aviso al médico responsable.
- Revisar: cola de casos que requieren información, no presentarlos como candidatos confirmados.
- No candidato: resultado consultable con su evidencia; sin aviso proactivo de candidatura.
- Fallo/bloqueo técnico: cola de soporte/privacidad; no decisión clínica.

El aviso se arma por plantilla determinista, máximo 60 palabras, sólo PAC-### como referencia del paciente, criterios satisfechos y faltantes cuando corresponda. No contiene PII ni envía comunicaciones al paciente. Médico se asigna por metadato validado del origen, nunca por decisión del LLM. Para auditoría, separar tres dimensiones de estado:

| Dimensión | Estados propuestos | Responsable |
|---|---|---|
| Pipeline técnico | recibido, privacidad_validada, bloqueado_privacidad, p1_en_curso, p1_validado, p2_evaluado, p3_generado, error_tecnico | Backend / privacidad |
| Resultado computado | candidato, no_candidato, revisar; ausente hasta P2 | P2 |
| Aviso/revisión | pendiente, visto, acepto_evaluar, descartado | Médico autenticado |

Eventos médicos se registran append-only con código de actor autorizado, fecha, tipo y referencia al aviso. Una acción de aceptar evaluar no equivale a elegibilidad confirmada; la decisión humana no sobrescribe la evaluación técnica. Confirmación científica permanece fuera del flujo automatizado.

## 6. Modelo de datos lógico (propuesta PostgreSQL)

Ocho tablas iniciales, derivadas del flujo; no se han creado físicamente. La propuesta evita tablas de identidad pobladas con PII. Todos los identificadores, versiones y relaciones se validan en backend.

| Tabla | Clave y campos esenciales | Propósito |
|---|---|---|
| clinical_notes | note_id (PK), patient_code, physician_code, identifier_type, biological_sex_code, redacted_text, revision, privacy_status, privacy_version, created_at | Nota depurada y metadatos mínimos; múltiples notas por paciente. Identidad lógica de nota + revisión inmutable. |
| studies | study_version_id (PK), study_code, version, reference_date, status, published_at | Versionar estudios; UNIQUE(study_code, version). |
| study_criteria | criterion_id (PK), study_version_id (FK), criterion_code, kind, rule_type, parameters, order | Configuración versionada; UNIQUE(study_version_id, criterion_code); reglas de catálogo y parámetros tipados, no código arbitrario. |
| evaluations | evaluation_id (PK), note_id (FK), study_version_id (FK), reference_date, pipeline_status, result, engine_versions, input_fingerprint, created_at, completed_at | Ejecución correlacionada, histórica; re-procesar crea otra ejecución. Clave de idempotencia por revisión, versión y solicitud, para evitar avisos duplicados. |
| clinical_facts | fact_id (PK), evaluation_id (FK), field_code, state, normalized_value, unit, safe_evidence, choice_audit, source | P1; estado extraído/ausente/conflictivo; evidencia estructurada con IDs, rangos depurados y literalidad verificada en origen; historial de elecciones sin PII. |
| criterion_results | criterion_result_id (PK), evaluation_id (FK), criterion_id (FK), status, fact_refs, reason_code, applied_rule | P2; UNIQUE(evaluation_id, criterion_id); referencias a hechos de la misma evaluación, criterio de su misma versión. |
| medical_alerts | alert_id (PK), evaluation_id (FK, UNIQUE), physician_code, message, status, created_at | P3; máximo un aviso por evaluación; paciente por código. |
| alert_events | event_id (PK), alert_id (FK), actor_code, event_type, occurred_at | Trazabilidad de acciones humanas, append-only. |

```mermaid
erDiagram
    clinical_notes ||--o{ evaluations : origina
    studies ||--o{ study_criteria : define
    studies ||--o{ evaluations : aplica
    evaluations ||--o{ clinical_facts : P1
    evaluations ||--o{ criterion_results : P2
    study_criteria ||--o{ criterion_results : evalua
    evaluations ||--o| medical_alerts : P3
    medical_alerts ||--o{ alert_events : registra
```

Para evidencia múltiple y referencias a hechos se propone inicialmente JSONB estructurado con validación de esquema y pertenencia transaccional, sin desnormalizar todas las notas en la tabla final. Si se necesita integridad referencial relacional para enlaces múltiples, pasar a tabla puente antes de implementar; la elección física queda pendiente. Nada de etiquetas entra en el esquema operativo. El corpus de evaluación se lee localmente aparte. Las notas originales y mapas de identidad/redacción no forman parte del modelo desplegado.

## 7. Estado de decisiones y siguiente objetivo

| Decisión | Estado |
|---|---|
| Privacidad local y separación P1/P2/P3 | Acordada |
| Backend construye pool acotado; LLM sólo selecciona; backend valida/cruza/calcula | Acordada como principio de diseño |
| Contrato de IDs/estados y validación de selección | Propuesta técnica derivada del principio; documentada |
| Evaluación automática al ingresar nota y distribución de avisos/revisión | Propuesta funcional documentada; pendiente ratificar |
| Responsabilidades/estados por actor | Documentados como modelo de trabajo |
| Modelo lógico de ocho tablas, PostgreSQL | Propuesta documentada, sin DDL |
| Stack, modelo IA, alojamiento, esquema físico, baseline y pruebas | Pendientes |
| Código, infraestructura y resultados de evaluación | No implementados |

Siguiente objetivo: confirmar el flujo y sus instancias, cerrar contrato de entradas/salidas y casos de abstención; después definir modelo físico y estrategia reproducible de evaluación. No afirmar cierre arquitectónico ni aprobación de CA1–CA7 antes de validar estos contratos y ejecutar pruebas.
