# Objetivo 13 — privacidad por contrato positivo de extracción

Fecha: 21-12-2026. Estado: **enfoque arquitectónico acordado; checklist aprobado como base; contrato pendiente de validación final de tres controles, implementación no autorizada todavía.** La política experimental del objetivo 11 permanece en el código, con cierre rechazado por el objetivo 12. No habilita LLM externo ni despliegue.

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

Este registro documenta la decisión de diseño, no una implementación ni un resultado de pruebas. El contrato técnico definitivo (tipos, forma mínima de citas y tratamiento de contextos ambiguos) necesita validación previa al desarrollo; ver sección 6. No se autorizan datos reales, LLM externo ni despliegue; costo de servicio pagado permanece USD 0. La decisión final permanece en manos del médico/equipo científico.

## 6. Revisión de diseño comunicada por el usuario — 21-12-2026

Sobre [f8c6fc3](https://github.com/rodrigoibanezm-cmd/UC_Christus/commit/f8c6fc3144bed5720634342f77daabae034577d5): aprobación del enfoque arquitectónico y del checklist de siete criterios/nueve hechos como base de diseño. Se condiciona el congelamiento del contrato a cerrar tres puntos: seguridad de cita literal, preservación de contexto clínico y frontera técnica de salida. No hay aprobación de implementación ni despliegue.

### 6.1 Reglas verificables propuestas — evidencia literal

1. **Doble validación.** El constructor local obtiene el fragmento mediante índices de RAW inmutable, no a partir de texto escrito por un modelo. Valida pertenencia a la nota y al run, rango Unicode continuo y contenido exacto; además valida el significado y el contenido autorizado. Un texto literal no es automáticamente seguro ni pertinente.
2. **Contrato positivo por construcción.** Cada fragmento debe ajustarse íntegramente a una forma clínica autorizada por campo: vocabulario clínico cerrado y ranuras de valores tipados y acotados (número, unidad, mes/año, polaridad, etc.). Prohibidos comodines de texto libre, capturas arbitrarias, completar la cita con frases vecinas o autorizar un nombre/ID sólo por su formato. Reusar gramática existente donde corresponda, aplicar cada forma a fragmentos completos y comprobar su función en el contexto original. Un detector de identificadores sólo puede añadir vetos; nunca conceder permiso.
3. **Evidencia mínima suficiente, no mínima longitud.** Se conserva completa la afirmación o negación y sus calificadores determinantes. Cuando hay un dato personal junto a la evidencia, sólo se permite citar una subcadena segura independiente si sigue sustentando el hecho y no cambia su interpretación clínica. De lo contrario se omite el hecho. No se emite texto reemplazado o concatenado como si fuera literal.
4. **Dos casos que requieren decisión explícita de diseño:** la lista de medicamentos clínicamente completa puede ser prueba de ausencia de insulina según el protocolo, pero no se autoriza por defecto una lista arbitraria ni una lista parcial. Propuesta: aceptar como soporte exclusivamente el listado completo de ese dialecto u otra forma de completitud explícita comprobada localmente, con entradas de vocabulario farmacológico versionado, formas tipadas estrictas y sólo detalles inevitables para preservar la cita; si una entrada no puede verificarse y citarse de forma segura, sin información. No convertir nombres de medicamentos en campos adicionales. Para otro estudio, resolver localmente que se trata de un estudio distinto de EST-01; no exportar nombre, código o ID del estudio mencionado. Si ese contexto es indispensable y no puede sustentarse con una cita autorizada, sin información.
5. **Metadatos.** El sexo biológico N231 validado mantiene su procedencia separada; no se construye una cita ficticia. Si el texto contradice al metadato o no puede determinarse la aplicabilidad, conservar incertidumbre conforme al contrato P1/P2.

Controles mínimos: comprobar 100 % de citas con los offsets originales y el tipo permitido; inyectar nombres, iniciales, correos, RUT, teléfonos y otros identificadores junto a los valores o dentro de la misma frase; verificar que ningún carácter sensible anotado sale y que no se recorta una negación. Añadir colisiones de identificadores con números, meses y expresiones clínicas, caracteres invisibles y Unicode inesperado. Los formatos y contexto se verifican antes de certificar; no se considera que una gramática limitada garantice que un término nunca pueda identificar a alguien.

### 6.2 Reglas verificables propuestas — contexto clínico

La extracción se ejecuta sobre RAW completo dentro de la frontera local, antes de omitir prosa. No se separa una mención de su sujeto, polaridad, temporalidad, unidad o relación con otras menciones relevantes. Un único interpretador compartido local evita duplicar la lógica de extracción entre privacidad y P1; P1 retiene su autoridad de certificación y P2 no calcula sobre hechos sin certificar.

| Situación sintética | Resultado esperado del diseño |
|---|---|
| «No usa insulina» | Certificar no uso actual si atribuible al paciente; la cita conserva «No». |
| «Su madre usa insulina» | No atribuir el uso al paciente. Si no hay otra evidencia válida, missing. |
| «Usaba insulina, actualmente no usa insulina» | Certificar no uso actual sólo si se establece inequívocamente el presente. Histórico solo no prueba uso actual. |
| Afirmación y negación actuales incompatibles | conflicting sin valor, si ambas pueden sustentarse con evidencia segura. Si no puede sustentarse el conflicto de forma segura, missing con motivo controlado de contexto no verificable; no certificar la afirmación aislada. |
| «Se solicita HbA1c» sin valor o valor hipotético | missing; no convertir solicitud o hipótesis en medición. |
| Fragmento con sujeto, negación, tiempo o unidad indeterminados | missing o conflicting según evidencia disponible; nunca elegir el valor más conveniente. |
| Lista de tratamientos parcial sin insulina | missing para uso actual, no false. |
| Varias menciones clínicas, una no proyectable que podría contradecir otra | Ante incertidumbre relevante se veta la certificación del campo. No basta evaluar sólo los fragmentos permitidos. |

Los estados son los existentes: accepted (valor y evidencia suficiente o metadato autorizado), missing (sin valor), conflicting (sin valor y evidencia segura de contradicción según las restricciones actuales). Un motivo controlado puede explicar falta de evidencia segura, nunca revelar el texto omitido. Si un conflicto no puede exponerse con evidencia segura y el esquema exige evidencia para conflicting, usar missing sin inferir el valor contrario; preservar la distinción mediante motivo controlado. No simular certeza mediante selección del fragmento conveniente. Si falla integridad/privacidad del DTO completo, bloqueo técnico sin clasificación. P2 sigue aplicando el protocolo: revisar si falta información y no hay motivo válido independiente para descartar.

Controles mínimos: pares de notas sintéticas que difieran sólo en negación, sujeto, tiempo, certeza, completitud de lista o unidad; contradicciones separadas por prosa irrelevante o datos personales; casos de edad, HbA1c, VFG y ventanas temporales en el límite. Comparar estado, valor y cita por hecho; comprobar que eliminar prosa irrelevante no cambia una decisión sustentada y que eliminar información relevante nunca crea un descarte ni una candidatura sin sustento. No modificar etiquetas.

### 6.3 Reglas verificables propuestas — contrato técnico y superficies

Contraste con el runtime actual (f8c6fc3): [privacy.py](../uc_christus/privacy.py) conserva SafeNote.text y external_payload() devuelve un diccionario de texto depurado; [p1.py](../uc_christus/p1.py) consume ese texto por cláusulas, vuelve a sanear citas y declara Fact.value como object; selection_request serializa texto literal de evidencia. [selector.py](../uc_christus/selector.py) serializa un diccionario genérico, aunque NETWORK_APPROVED=False impide transporte efectivo. El [modelo físico](MODELO_DATOS.md) verifica citas contra texto depurado, no RAW. Por tanto, no basta añadir un filtro al final ni una lista de nombres de campos; la nueva frontera debe reemplazar la autorización general de texto y preservar validación local original.

**Propuesta de mínimo contrato de proyección (no es API implementada):**

| Campo P1 | Tipo de valor permitido cuando accepted |
|---|---|
| age | Entero de años, no booleano; forma numérica acotada de edad, no fecha de nacimiento. |
| sex | Código N231 verificable de acuerdo con el P1 actual (1/2); otros códigos no resolubles generan falta de información, no se coaccionan. |
| diagnosis_type | Enumeración E10/E11 del contrato vigente; tipo desconocido no se fuerza a E11. |
| diagnosis_date | Objeto cerrado year y precision=year, o year, month y precision=month; mes válido, sin fechas inventadas. Si la antigüedad relativa no puede representarse inequívocamente, missing. |
| hba1c | Número finito, precisión del formato clínico vigente; unidad fija %. |
| vfg | Número finito, precisión del formato clínico vigente; unidad fija mL/min. |
| pregnancy | Booleano explícito. |
| insulin_current | Booleano explícito de uso actual. |
| other_study | Objeto cerrado status=current/none_reported o status=ended con end del tipo fecha de diagnóstico. |

- Conservar los nueve estados y sus motivos/procedencias enumerados; valor nulo en missing/conflicting. Rangos sintácticos numéricos acotados según la gramática tipada vigente (edad hasta 3 dígitos, números clínicos hasta 4 enteros y 2 decimales, fechas 1900–2099 y mes 1–12); no confundirlos con umbrales de inclusión o exclusión. Rechazar overflow, NaN/Infinity, booleanos como números, conversiones silenciosas, claves duplicadas, adicionales o estructuras arbitrarias. Si una forma válida clínicamente queda fuera de cobertura, se mide como pérdida o incertidumbre y se revisa, no se fuerza.
- Referencias a evidencia autorizada, vinculadas a hecho, run, tenant y versión. La cita literal es **la única excepción de texto de origen**, y sólo puede construirse por el validador positivo de 6.1; no un string abierto de entrada desde un cliente. Los offsets de RAW y mapa de recuperación quedan locales. Para compatibilidad de persistencia puede mantenerse un texto proyectado formado sólo por fragmentos autorizados con separadores controlados y rangos separados (nunca una cita que cruce separadores); no reconstruye una nota libre. Si no es compatible con P1 actual o restricciones del modelo, documentar adaptación antes de programar; no duplicar el motor ni relajar P2/P3.
- Un contrato separado para el selector: propuesta preferente, no enviar citas ni identificadores de registro al selector externo; sólo opciones tipadas estrictamente necesarias, códigos enumerados de interpretación/contexto e IDs efímeros generados por backend. Respuesta exclusiva request_id/selected_option_id. Un selector que ya no dispone de contexto discriminante no aporta interpretación: omitir llamada. Si alguna interpretación futura exige cita literal, requiere decisión explícita, aprobación independiente de su payload y nueva autorización. El simulador no debe consumir más información que el contrato de selector aprobado. Mantener NETWORK_APPROVED=False.
- Generar cada salida por su contrato desde objetos validados, no serializar objetos fuente, __dict__, excepciones, evidencia no certificada o raw/prompt. P1 fuera del constructor local sólo recibe proyección autorizada, nunca RAW ni residuo; la recuperación sigue siendo local, autenticada y anclada. No hay bypass por reintento, reevaluación, consulta, error o ruta alternativa. El servicio confiable de origen mantiene acceso a RAW por necesidad, no se afirma aislamiento frente a un administrador de confianza comprometido.

| Superficie | Permitido | Prueba de denegación |
|---|---|---|
| Ingreso/constructor local | RAW sólo dentro del perímetro, identidad y manifiesto local | No serialización de RAW, rutas de recuperación manipuladas o manifiestos ajenos. |
| Persistencia/P1 | Proyección validada, estados, referencias, citas mínimas y contexto operativo autorizado | DTO construido fuera del gate, claves extra, ID falso, cita manipulada, campo libre o rango discontinuo: rechazo previo a escritura/certificación. |
| P2 | Hechos certificados existentes, sin RAW | No aceptar proyección no certificada ni inventar clasificación tras error. |
| P3/logs/errores | IDs operativos autorizados, códigos fijos, métricas y referencias; no textos de origen | Inspeccionar logs, stderr, excepciones, incidencias locales y journal ante fallos inducidos. |
| Médico/CLI/MCP | DTOs de lectura autorizados, evidencia segura; aviso sólo PAC como referencia al paciente | Probar consultas directas, tenant/actor ajenos, exportaciones, respuestas de error y límite de 60 palabras. |
| Selector simulado/futuro proveedor | Contrato mínimo separado; red bloqueada | Capturar los bytes serializados mediante doble de transporte y probar valores/campos extra, inyección, ID persistente y denegación de red. |

Los tests deberán capturar todas las salidas reales de la aplicación, no sólo un saneador aislado; comparar valores y rangos de secretos anotados también para fugas parciales, sin imprimir sus contenidos. Una comprobación exclusivamente de claves JSON no prueba privacidad de los valores. Cero fugas detectadas en suites oficiales, históricas y nueva cohorte ciega; mantener separadas exactitud, cobertura, bloqueo y omisión pertinente. No afirmar anonimización universal.

### 6.4 Decisión pendiente

Las tres reglas anteriores son propuestas verificables para revisión, **no cierre de la auditoría ni contrato congelado**. Antes de autorizar implementación, validar explícitamente el tratamiento de listas completas de medicación, evidencia contextual mínima, estados en conflictos no proyectables, adaptación de P1 y el contrato separado del selector sin texto de origen. Congelar tipos, formas autorizadas, casos de aceptación y denominadores después de esa revisión. No modificar código ni ejecutar inferencia externa durante esta etapa.
