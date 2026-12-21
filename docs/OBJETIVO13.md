# Objetivo 13 — privacidad por contrato positivo de extracción

Fecha: 21-12-2026. Estado: **enfoque arquitectónico acordado; checklist y tres controles aprobados como base; selector opcional sin texto de origen aprobado; dos decisiones finales aprobadas; contrato de diseño congelado para implementación experimental.** La política experimental del objetivo 11 permanece en el código, con cierre rechazado por el objetivo 12. No habilita LLM externo ni despliegue.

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

Las tres reglas anteriores fueron propuestas para revisión y posteriormente aprobadas como base (ver sección 7), **no cierre de la auditoría ni contrato congelado**. Antes de autorizar implementación, validar explícitamente el tratamiento de listas completas de medicación, evidencia contextual mínima, estados en conflictos no proyectables, adaptación de P1 y el contrato separado del selector sin texto de origen. Congelar tipos, formas autorizadas, casos de aceptación y denominadores después de esa revisión. No modificar código ni ejecutar inferencia externa durante esta etapa.

## 7. Segunda revisión de diseño comunicada por el usuario — 21-12-2026

Sobre [fb1cc78](https://github.com/rodrigoibanezm-cmd/UC_Christus/commit/fb1cc786f3da0fd816ec10f9478c090b08ad0788): aprobadas las tres reglas de literalidad segura, contexto y frontera técnica como base del contrato. Aprobado el selector opcional sin citas ni texto clínico libre: no llamar si el backend resuelve el hecho o si las opciones no contienen contexto estructurado discriminante. No se atribuye interpretación clínica a una selección entre opciones ya resueltas. La llamada no puede fabricar un hecho, levantar un veto de privacidad, decidir elegibilidad ni resolver una contradicción que el backend no puede verificar. El modo determinista es el predeterminado; el transporte externo continúa bloqueado.

Quedan dos decisiones concretas de diseño. Las siguientes son **propuestas para su aprobación final**, no nuevas funcionalidades ni un contrato implementado.

### 7.1 Evidencia clínica contextual mínima: hecho + prueba literal + contexto tipado

Se conserva la estructura de nueve hechos P1. No se añade una segunda nota, un resumen clínico libre ni un nuevo motor. La evidencia de cada hecho se representa mediante:

| Componente | Contenido autorizado |
|---|---|
| Hecho | Campo enumerado, estado existente, valor tipado sólo si accepted, unidad/precisión aplicable. |
| Prueba literal | Cero o más fragmentos autorizados según el estado. Para un hecho textual accepted, al menos uno que lo sustente. Cada fragmento se conserva exacto, continuo, con referencia estable vinculada al hecho/run/tenant y a su versión. Offsets RAW sólo en el manifiesto local. |
| Contexto | Sólo calificadores tipados necesarios para certificar: atribución al paciente, polaridad cuando proceda, vigencia actual/histórica o fecha documentada y procedencia texto/metadato. Fecha, polaridad y unidad que ya forman parte del valor no se duplican como campos libres. No se transmite texto contextual adicional. |
| Motivo | Código de falta de información, conflicto o verificación, de catálogo cerrado; nunca una descripción extraída de RAW. |

El constructor local verifica todos los calificadores contra el RAW completo **antes** de omitir texto. Sólo persiste la evidencia de hechos pertinentes y el significado que puede sostenerse con ella. Los calificadores son resultados del validador, no sustitutos de una cita: si son necesarios para el sentido pero no pueden fundamentarse en los fragmentos seguros y su relación inequívoca, se abstiene. Si se requieren dos fragmentos, se enlazan como citas independientes, no como una frase creada artificialmente. La procedencia de un metadato N231 se identifica como tal y no se inventa una cita.

| Ejemplo sintético | Proyección propuesta |
|---|---|
| «Paciente de 58 años; contacto: [identificador ficticio]» | age=58; cita «Paciente de 58 años»; nada del contacto. |
| «Usaba insulina; actualmente no usa insulina» | insulin_current=false; cita «actualmente no usa insulina» si el sujeto paciente es inequívoco en RAW. No se proyecta uso histórico innecesario para la decisión actual. |
| «Su madre no usa insulina» | No certificar un hecho del paciente ni proyectar una mención de tercero. |
| Lista completa de medicamentos del dialecto original, sin insulina | Admitirla como evidencia de no uso sólo si su completitud (en ese dialecto) y la totalidad de sus entradas son verificables localmente; sólo vocabulario y formatos farmacológicos cerrados. Los detalles posológicos inevitables en la cita literal se admiten exclusivamente como soporte, no como hechos nuevos. Si no puede proyectarse la prueba completa y segura, missing; no recortar una lista para aparentar completitud. |
| Participación en otro estudio | Se puede emitir una cita literal segura que sustente inequívocamente participación y distinción del estudio de EST-01, sin copiar su nombre/ID. Distinción verificada localmente, sin divulgar identificador. Si el fragmento autorizado no permite sustentar ese contexto relevante, missing; un código de contexto no sustituye evidencia indispensable. |

La representación es lógica: reutilizar evidence_fragments, fact_evidence y los motivos/procedencias existentes cuando permitan expresarla; no presuponer una migración, ni copiar el mapa RAW a la DB. El texto proyectado de compatibilidad, si se necesita, se compone únicamente de citas autorizadas con separadores no citables, sin párrafos residuales. P1 certifica el conjunto; P2 consume los mismos nueve hechos. Médico y MCP reciben sólo evidencia autorizada según permisos; journal y logs reciben referencias/códigos, no citas de origen; el selector no recibe ninguna cita.

Pruebas de aceptación a fijar: literalidad y pertenencia de cada cita al hecho/contexto; pares de negación, tercero, temporalidad y lista parcial/completa; rechazo de recortes engañosos y de cualquier fragmento no autorizado; relación exacta entre hecho certificado y cita, incluido metadato sin cita inventada. Si un calificador no puede verificarse, no hay accepted.

### 7.2 Contradicciones cuya evidencia no puede proyectarse: veto del campo

**Se propone conservar los estados P1 existentes y no añadir un estado de elegibilidad ni cambiar P2/P3.** La identificación del conflicto ocurre localmente, sobre RAW completo. Cualquier mención relevante no proyectable que pueda invalidar un hecho se considera antes de autorizar el campo. No se reconstruye el estado a partir únicamente de lo que atravesó el filtro.

| Estado local de evidencia | Estado P1 proyectado | Valor | Evidencia visible |
|---|---|---|---|
| Un hecho inequívoco, seguro y sustentado | accepted | Valor tipado | Citas suficientes y seguras (o procedencia estructurada autorizada) |
| Dos afirmaciones realmente contradictorias, ambas seguras y proyectables | conflicting | null | Citas de ambos lados; nunca sólo la más conveniente |
| Contradicción detectada o potencialmente relevante, al menos un lado no proyectable con seguridad | missing | null | Sin citas para ese hecho; motivo fijo propuesto `context_conflict_unprojectable` |
| Dato ausente o no verificable sin conflicto detectado | missing | null | Cita de falta explícita sólo si es literal y segura; en otro caso ninguna; motivo fijo distinto |
| Fallo de integridad de RAW, manifiesto, frontera o DTO | Bloqueo/error técnico | No emitir hecho clínico basado en el fallo | Evento P3 con código fijo |

La opción missing en el tercer caso preserva la compatibilidad con la restricción vigente de evidencia para conflicting ([P1](P1.md), migración 007), y el motivo diferenciado evita confundir un dato ausente con incertidumbre por contradicción no proyectable. Una plantilla al médico puede indicar «Información contradictoria o no verificable con evidencia segura» y solicitar revisión en la fuente, sin copiar la afirmación insegura ni crear una cita. El motivo es técnico/controlado, no una explicación generada de la nota. Se conservarán referencias de linaje locales para trazabilidad sin exponer valores ni fragmentos vetados. No se pasa este caso al selector.

P2 aplicará su contrato actual: sin_info para el criterio afectado cuando corresponda; revisar si faltan datos y no hay otra causa de descarte independiente, válida y verificada. La contradicción no permite por sí misma un descarte ni una candidatura. Un criterio inaplicable por regla de P2 conserva su semántica. La revisión del médico no altera el resultado computado.

Pruebas: (1) conflicto seguro → conflicting con las dos citas; (2) conflicto parcialmente no proyectable (incluida la afirmación segura de mayor conveniencia) → missing, null, sin citas, motivo fijo, sin fuga y sin llamada al selector; (3) misma nota sin el conflicto → accepted si la prueba sigue siendo suficiente; (4) conflicto con una exclusión independiente válida → P2 respeta R4; (5) fallo de referencia, vínculo o integridad → bloqueo técnico con P3. Medir separadamente falta clínica, conflicto visible, conflicto no proyectable y bloqueos completos, sin cambiar etiquetas.

### 7.3 Cierre propuesto del diseño

Si estas dos decisiones son aprobadas, el alcance del objetivo queda acotado a la proyección local positiva, la interfaz de certificación P1 y el selector opcional sin texto de origen. Congelar conjuntamente los siete criterios/nueve hechos, reglas de secciones 6–7 y casos de aceptación antes de programar. La implementación deberá especificar las formas clínicas autorizadas por campo de acuerdo con estas reglas sin hardcode de notas, reutilizando los módulos existentes y sin cambiar P2/P3, originales ni etiquetas. Cero fugas detectadas, preservación de evidencia, regresión completa, nueva cohorte ciega tras congelar motor y dictamen independiente sin hallazgos críticos continúan como condiciones de cierre. No se afirma anonimización universal. Sin autorización de implementación, LLM externo o despliegue en esta revisión.

## 8. Dictamen final de diseño y congelamiento — 21-12-2026

Dictamen comunicado por el usuario sobre [f461790](https://github.com/rodrigoibanezm-cmd/UC_Christus/commit/f4617908ebb03d5cad3fd06d5b9daba2c64656e3): aprueba ambas decisiones de sección 7, incluyendo `missing`, valor nulo, sin citas y motivo `context_conflict_unprojectable` ante contradicción no proyectable; selector opcional sin citas ni texto libre, sin llamada si no aporta interpretación adicional. Autoriza congelar el diseño e implementar experimentalmente. Se congelan secciones 2, 4, 6 y 7 como contrato de diseño aprobado por el usuario (las menciones anteriores de propuesta/pendiente documentan el historial, no una autorización previa). No acredita seguridad de la implementación futura. P2, P3, etiquetas y originales intactos. LLM externo, datos reales y despliegue bloqueados. Ver [protocolo de evaluación pre-registrado](../evaluation/objective13/PROTOCOL.md).
