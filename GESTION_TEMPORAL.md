# Gestión interna temporal — UC Christus / Problema 3

Documento de trabajo interno. Retirar de la entrega final. No sustituye el README entregable.
Estado: 17-12-2026. Fuente de las bases: enunciado proporcionado en el chat; contrastado con paquete original. Ver [auditoría inicial](docs/AUDITORIA_DATOS.md).

## 1. Bases del desafío

**Estudios clínicos: aviso al médico de un posible candidato (IA y datos).**

Construir un asistente que lea notas clínicas, compare con criterios del estudio ficticio EST-01 y avise al médico tratante con evidencia textual. La decisión siempre es humana.

### Usuarios e historias
- Médico tratante: aviso breve; visualización de cada criterio, estado y frase exacta; decide si conversa con el paciente.
- Equipo científico: define criterios, confirma elegibilidad, identifica datos faltantes y mide desempeño antes de usar el asistente.
- Responsable de privacidad: ningún dato personal en salidas ni envíos externos.

### Reglas de negocio
- R1: EST-01, diabetes tipo 2 (E11). Inclusiones: edad 40–75 años; diagnóstico hace al menos un año; HbA1c 7,5–10 %. Exclusiones: embarazo (no aplica en hombres o mayores de 50), insuficiencia renal grave (VFG inferior a 30 mL/min), uso de insulina, participación en otro estudio en los últimos seis meses. Fecha de referencia fija: 16-12-2026.
- R2: cada criterio responde cumple, no cumple o sin información, con cita textual cuando exista evidencia; el paquete usa además no_aplica para embarazo.
- R3: toda cita debe aparecer literalmente en la nota; inventarla o alterarla es error grave.
- R4: posible candidato si cumple todas las inclusiones y ninguna exclusión; no candidato si incumple alguna inclusión o cumple alguna exclusión; revisar si falta información para decidir.
- R5: ante duda, revisar. Ningún candidato etiquetado puede quedar como no candidato.
- R6: ocultar nombres, teléfonos, correos y RUT antes de procesar; no pueden aparecer en salidas ni envíos externos.
- R7: aviso de máximo 60 palabras, solo código PAC-###, criterios cumplidos y faltantes; no contactar paciente; registrar visto, aceptó evaluar o descartó.
- R8: evaluar contra 30 notas etiquetadas y comparar con regla simple de palabras clave; justificar métrica y declarar costo por nota si hay servicio pagado. Se admite modelo local o simulado.

### Criterios de aceptación
| ID | Condición |
|---|---|
| CA1 | De 30 notas etiquetadas (10 candidatos, 14 no candidatos, 6 revisar), ninguno de los 10 candidatos queda como no candidato. |
| CA2 | Todas las citas aparecen literalmente en su nota. |
| CA3 | En las 10 notas con datos personales inventados, ninguno aparece en salida ni payload externo. |
| CA4 | NOTA-025 sin HbA1c: criterio sin información y resultado revisar. |
| CA5 | NOTA-028 con uso de insulina: exclusión cumple con cita y resultado no candidato. |
| CA6 | Aviso de máximo 60 palabras, sin datos personales. |
| CA7 | README con métrica del asistente, métrica baseline y tres errores explicados. |

### Insumos esperados
- criterios_EST-01.md: criterios y ejemplos.
- notas_clinicas.csv: 60 notas ficticias de 80–200 palabras; nota_id, paciente_id, tipo de identificador, sexo biológico (código), medico_id, texto; diez con datos personales inventados.
- etiquetas.csv: 30 notas con resultado esperado y valor correcto de cada criterio.
- ejemplos_aceptacion.json: ejemplos CA4/CA5 y explicación de otros criterios.
- CODIGOS_N231.md: códigos Norma Técnica 231 y CIE-10 E11.
- LEEME.txt: aviso de datos 100 % ficticios.
- codigos_n231/: dos CSV originales de códigos de sexo biológico y tipo de identificador.
- Respaldo exacto: `data/original/`.

### Entregables
Código reproducible del asistente y evaluación (script o notebook), tabla de resultados y errores, README con decisiones, resultados, límites, privacidad y costo.

### Valor adicional
E11, análisis por criterio, pruebas de ambigüedad/abreviaturas/negaciones, funcionamiento sin servicios pagados.

### Fuera de alcance
Entrenar con datos reales, contactar pacientes, interfaz elaborada (basta notebook, CLI o API).

### Defensa Build Day
Mostrar una nota donde el asistente se equivoca y explicar por qué la decisión final no debe ser suya.

## 2. Metodología propuesta P1–P2–P3

**El LLM interpreta. El software determina. El médico decide.**

Referencia conceptual: Cidef_bonos_dealers (README, docs/architecture.md y docs/document_extraction.md). Reutilizar separación de responsabilidades, no datos ni código comercial sin revisión.

| Capa | Responsabilidad |
|---|---|
| Privacidad | Anonimización local antes de procesamiento externo; bloquear envíos o salidas ante riesgo no resuelto. |
| P1 — Evidencia | Extraer hechos estructurados y citas; verificar coincidencia literal con la nota original localmente y ausencia de datos personales; evidencia insuficiente se marca sin información. |
| P2 — Motor determinista | Aplicar EST-01 a hechos validados; evaluar inclusión, exclusión y faltantes; sin LLM para decidir resultado. |
| P3 — Comunicación | Plantilla determinista de aviso, criterios faltantes y explicación; registrar revisión médica. |
| Evaluación | Comparar con etiquetas y baseline simple de palabras clave. |

Flujo: nota original local → anonimización → preparación de opciones P1 por backend → selección semántica acotada (LLM cuando corresponda) → validación/consolidación → P2 → P3 → revisión humana.

**Principio acordado:** el LLM sólo elige dentro del pool determinado por backend; backend hace cruces, validaciones y cálculos. No hay decisión clínica a cargo del LLM.

Ver [arquitectura funcional y contrato backend–LLM](docs/ARQUITECTURA.md): flujo, instancias, estados por actor, transacciones P1/P2, modelo lógico de ocho tablas y decisiones pendientes. La activación automática es propuesta funcional, no implementación ni decisión ratificada.

### Resguardos propuestos
- Una cita redactada no se presenta como literal: usar únicamente fragmentos seguros que existan intactos en la nota original.
- No inferir ausencia de exclusiones a partir del silencio. Negaciones, temporalidad y contradicciones deben interpretarse explícitamente.
- Exclusión cumplida significa presencia de la condición excluyente.
- Si una evidencia es contradictoria o inválida, reextracción targeted opcional de ese criterio (máximo dos intentos); si persiste, sin información/revisión según reglas.
- No modificar silenciosamente extracciones originales; conservar trazabilidad sin PII en registros de salida.
- No usar etiquetas para decidir casos individuales ni ajustar reglas a IDs. Separar desarrollo y evaluación cuando los insumos lo permitan.
- No introducir RAG, MCP, infraestructura o interfaz elaborada sin necesidad demostrada.

### Métricas propuestas
- Candidatos erróneamente descartados: objetivo 0/10.
- Exactitud de clasificación (aciertos/30) y matriz de confusión.
- Exactitud por criterio.
- Citas verificables: 100 %.
- Filtraciones de datos personales: 0.
- Costo por nota; distinguir costo de servicio de recursos locales.
- Comparación contra baseline y tres errores reales explicados; no inventar errores.

## 3. Gestión del desarrollo

Trabajar por objetivos completos: auditar, diseñar, implementar, validar y documentar. Sin microtareas ni hardcode de casos.

| Objetivo | Estado |
|---|---|
| Registrar bases y metodología | Registrado |
| Incorporar y auditar ocho archivos originales | Completado — ver auditoría y respaldo |
| Definir flujo e instancias | Documentado como propuesta; ratificación pendiente |
| Contrato backend–LLM con opciones acotadas | Principio acordado; contrato lógico documentado |
| Responsabilidades y estados por actor | Documentados como modelo de trabajo |
| Modelo de datos | Propuesta lógica documentada; esquema físico pendiente |
| Definir baseline y pruebas | Pendiente |
| Implementar privacidad y P1 | Pendiente |
| Implementar P2 y P3 | Pendiente |
| Ejecutar evaluación y validar CA1–CA7 | Pendiente |
| Preparar README, entregables y defensa | Pendiente |
| Retirar este archivo de la entrega | Pendiente |

## 4. Decisiones pendientes
- Ratificar flujo automático, enrutamiento de avisos y modelo lógico; cerrar contratos y esquema físico.
- Seleccionar arquitectura técnica, lenguaje, modelo y dependencias a partir de auditoría.
- Incorporar pruebas independientes de RUT (no detectado en el corpus), fechas límite, valores frontera, contradicciones y negaciones.
- Definir estrategia de evaluación sin contaminación de etiquetas y protocolo de privacidad verificable.
- Resolver posibles tensiones entre R3 (literalidad) y R6 (privacidad) sin alterar citas ni exponer PII.

## 5. Cierre del objetivo 1 (17-12-2026)

- 60 notas, 60 pacientes, 6 médicos, 30 etiquetas; 210 criterios sin discrepancias detectadas en el contraste de QA. No equivale a desempeño del asistente.
- Diez bloques de contacto ficticios: cuatro teléfonos y seis correos, todos con nombre; no se detectó RUT. Agregar prueba específica.
- Originales intactos en `data/original/`; no incluir corpus original ni etiquetas en runtime, despliegue ni llamadas al modelo.
- Siguiente objetivo: contratos de entrada/salida y modelo de datos P1–P2–P3, baseline y estrategia de validación.

## 6. Avance objetivo 2 — diseño

- Registro de arquitectura funcional en `docs/ARQUITECTURA.md`.
- La selección semántica se limita a opciones y citas provistas por el backend, con abstención y validación; P2 es puramente determinista; P3 comunica mediante plantilla.
- Flujo, estados por actor y modelo lógico respaldados; pendientes de ratificación funcional y cierre técnico. No se considera cerrada la arquitectura.

No hay implementación ni resultados de evaluación certificados a esta fecha.
