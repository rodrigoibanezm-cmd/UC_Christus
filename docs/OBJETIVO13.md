# Objetivo 13 — privacidad por contrato positivo de extracción

Fecha: 21-12-2026. Estado: **enfoque arquitectónico acordado; diseño de contrato pendiente de validación final, implementación no autorizada todavía.** La política experimental del objetivo 11 permanece en el código, con cierre rechazado por el objetivo 12. No habilita LLM externo ni despliegue.

## 1. Motivo del cambio

El [objetivo 12](OBJETIVO12.md) reprodujo 6 fugas íntegras en 30 notas sensibles de una cohorte de 40 (20 % de las sensibles), pese a la detección local de entidades y el bloqueo conservador. Quedó demostrado que detectar lo prohibido no basta: el sistema puede no reconocer una identidad y, por tanto, dejarla pasar.

**Decisión:** invertir la frontera. No producir una versión general de la nota supuestamente anonimizada; extraer localmente sólo los hechos que necesita EST-01, con tipos cerrados y evidencia mínima verificable. Todo lo demás permanece en RAW, denegado por defecto. La detección de PII puede complementar la validación de evidencia, pero no es la condición suficiente para permitir su salida.

Esto tampoco repite la gramática de nota completa de los objetivos 3–9: el texto ajeno al contrato no debe bloquear por sí solo toda la nota ni pasar al exterior. Si ese texto crea incertidumbre relevante sobre un hecho (negación, tercero, temporalidad, contradicción), ese hecho no se certifica. No recortar una frase de modo que cambie su significado.

## 2. Checklist del contrato autorizado — propuesta para validar antes de programar

Fuente: [protocolo original](../data/original/criterios_EST-01.md), [requisitos](REQUISITOS.md) y [contrato P1 vigente](P1.md). Siete criterios, nueve hechos P1. Se admiten valores clínicos dentro y fuera de los umbrales de elegibilidad; el extractor no anticipa P2.

| Criterio | Campo(s) P1 | Información que se puede certificar localmente | Ejemplo sintético de evidencia literal mínima |
|---|---|---|---|
| Edad | age | Edad en años, explícita y atribuible al paciente | «58 años» |
| Diagnóstico | diagnosis_type, diagnosis_date | Tipo de diabetes (código permitido, p. ej. E11/E10); fecha o antigüedad comprobable con precisión explícita, conforme al contrato P1 | «diabetes tipo 2 diagnosticada en marzo de 2020» |
| HbA1c | hba1c | Valor decimal, unidad e identificación de la medición | «HbA1c 8,4 %» |
| Embarazo | pregnancy, sex (también age) | Estado explícito de embarazo; sexo N231 desde fuente validada y edad para aplicabilidad | «No está embarazada»; sexo con procedencia de texto o metadato autorizado, nunca cita inventada |
| Función renal | vfg | Valor de VFG y unidad | «VFG estimada 72 mL/min» |
| Insulina | insulin_current | Uso actual sí/no sustentado por afirmación, negación o lista de medicamentos explícitamente completa conforme al protocolo; distinguir uso histórico e incertidumbre | «No usa insulina» |
| Otro estudio | other_study | Participación actual, ausencia reportada o finalización con fecha y precisión verificables | «No participa en otros estudios clínicos» |

Los ejemplos son ilustrativos, no patrones únicos ni resultados de pruebas. Los límites del protocolo, aplicabilidad y cálculo temporal siguen en P2: edad 40–75 inclusive; DM2 E11 con al menos un año; HbA1c 7,5–10,0 % inclusive; embarazo no aplica en hombres o mayores de 50; VFG <30; uso de insulina; otro estudio en últimos seis meses; referencia fija 16-12-2026. Si una antigüedad relativa no puede representarse sin inventar una fecha o modificar el contrato existente, se deja indeterminada hasta resolver el diseño.

Datos operativos (tenant, run, PAC, MED, identidad de origen y destino) se validan bajo su contrato propio. No se extraen del texto libre para certificarlos ni se incorporan al payload del selector; sólo PAC se utiliza como referencia del paciente en el aviso. No autorizar nombres, teléfonos, correos, RUT/RUN, fecha de nacimiento, ficha local, usuario de portal, datos de terceros u otros fragmentos arbitrarios por aparecer cerca de una expresión clínica.

## 3. Flujo propuesto y fronteras

RAW local (no confiable) → extracción local por contrato específico de estudio → validación de tipo, procedencia, contexto, literalidad y seguridad → proyección autorizada (únicamente opciones/hechos y fragmentos mínimos) → P1 certifica → P2 determina → comunicación al médico. P3 registra transversalmente desde ingreso; P4/MCP mantiene sólo lectura autorizada.

- La extracción dentro de la frontera local es parte del control de privacidad previo a procesamiento posterior; RAW completo no pasa a P1 fuera de esa frontera, persistencia operativa, logs, salida ni selector. Reutilizar extractores y validadores existentes cuando cumplan el nuevo contrato, sin duplicar motores. Si es necesario adaptar la interfaz de entrada de P1, conservar semántica, hechos y límites de certificación; documentar el cambio antes de implementarlo. P2, P3, etiquetas y originales se mantienen intactos.
- Para cada hecho: campo enumerado, valor estrictamente tipado si verificable, estado P1 accepted/missing/conflicting, unidad/precisión según campo, procedencia y referencias de evidencia. Sin texto arbitrario en valores, motivos, opciones o estados. Los nueve hechos conservan representación de faltantes.
- Cada cita es una subcadena continua exacta de RAW, con offsets Unicode verificables y referencias seguras; puede haber varias citas separadas, pero no concatenaciones ni sustituciones presentadas como cita literal. Conservar el alcance de negaciones y contradicciones, sujeto, temporalidad y unidad. Si no se puede construir evidencia que conserve contexto suficiente y excluya datos no autorizados, abstenerse. El metadato N231 conserva su procedencia separada; no se inventa texto.
- Texto omitido por irrelevancia no equivale a un hecho ausente confirmado ni a una exclusión negativa. Si la incertidumbre afecta un criterio, sin información; P2 aplica R4/R5 y marca revisar cuando no existe descarte válido independiente. Si no puede garantizarse la frontera de salida o falla la verificación técnica, bloqueo técnico con registro P3, nunca un descarte clínico inventado.
- Anclaje HMAC, manifiestos locales, linaje, versiones, permisos y aislamiento por tenant conservan sus controles. La salida al médico puede usar sólo citas seguras verificadas. Al selector simulado, únicamente el mínimo de opciones e información autorizada necesario para su interpretación; IDs efímeros, sin nota completa, metadatos de identidad ni mapas. Antes de cualquier proveedor real deberá auditarse y aprobarse su payload exacto; el transporte sigue bloqueado.
- No se afirma anonimización universal: incluso edad, sexo, fechas clínicas, valores y combinaciones autorizadas pueden identificar indirectamente; la validez clínica de una cita depende de su contexto. El contrato positivo reduce superficie de exposición, no elimina todo riesgo.

## 4. Criterios de aceptación propuestos (a congelar antes de implementar)

| Control | Criterio |
|---|---|
| Frontera | Denegación por defecto: ningún campo, texto o metadato fuera del contrato en salidas o payloads; prueba de tipos estrictos, inyección y colisión de identificadores con valores clínicos. |
| Privacidad | Cero fugas detectadas, incluidas parciales, en corpus oficial, regresiones históricas y nueva cohorte independiente; comprobar todas las superficies (persistencia operativa, evidencia, DTO simulado, aviso/CLI/MCP, logs y errores). |
| Literalidad | 100 % de citas continuas verificadas contra RAW, sin alteraciones, sin pérdida de contexto relevante ni PII. |
| Seguridad clínica | CA1: 0/10 candidatos etiquetados como no candidato; casos faltantes/negación/tercero/temporalidad/contradicción con abstención conservadora; CA4/CA5 intactos. |
| Regresión integral | Reejecutar CA1–CA7, pruebas SQL/RLS, P3, recuperación, comunicación y MCP; objetivo de mantener 30/30 clasificaciones y 210/210 criterios originales; publicar diferencias frente a objetivos 9–12 sin ocultarlas ni cambiar etiquetas. |
| Utilidad | Medir exactitud y cobertura por criterio y cohorte, hechos pertinentes perdidos, fugas parciales/íntegras, bloqueos innecesarios y revisiones adicionales. Separar omisión intencional fuera de contrato, pérdida de evidencia pertinente, redacción/proyección admitida y bloqueo completo. |
| Independencia | Conservar las 40 notas del objetivo 12 como regresión conocida, no como test ciego nuevo. Congelar versión, protocolo y una nueva cohorte adversarial de autoría independiente antes de evaluar; dictamen independiente sin hallazgos críticos para cierre. |

Los criterios detallados y la anotación pertinente a EST-01 deben quedar fijados antes de la implementación; no modificar las cohortes ni sus anotaciones históricas para favorecer el resultado. Una prueba que exigía conservar prosa irrelevante mide una política anterior; mantener el resultado histórico y, si procede, añadir una evaluación separada y explícita para la proyección. No relajar controles críticos.

## 5. Estado y límites

Este registro documenta la decisión de diseño, no una implementación ni un resultado de pruebas. El contrato técnico definitivo (tipos, forma mínima de citas y tratamiento de contextos ambiguos) necesita validación previa al desarrollo. No se autorizan datos reales, LLM externo ni despliegue; costo de servicio pagado permanece USD 0. La decisión final permanece en manos del médico/equipo científico.
