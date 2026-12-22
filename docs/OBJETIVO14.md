# Objetivo 14 — comprensión semántica local, sin casuística

## Decisión
La cohorte declarada independiente del objetivo 13 mostró 15/40 aciertos y 0/10 candidatos identificados; la proyección léxica confundió seguridad con pérdida de información. Se corrige la responsabilidad: no se mantiene una whitelist de palabras, expresiones, abreviaturas ni variantes clínicas. Se mantiene un contrato positivo **de conceptos, tipos y evidencia**, no de vocabulario. El LLM interpreta lenguaje natural; el software verifica y determina; el médico decide.

El usuario autorizó inferencia real en un runner aislado de GitHub Actions, con pesos descargados y notas ficticias. No se autorizaron proveedor externo, datos reales ni despliegue. Este experimento no sustituye el flujo de persistencia ni certifica P1 operativo.

## Diseño experimental v1 (histórico, sustituido por v2)
1. Privacidad local: el modelo identifica semánticamente fragmentos identificatorios en RAW dentro de la frontera aislada. El software exige literalidad, enmascara todas las ocurrencias conservando posiciones; incertidumbre o respuesta inválida bloquean.
2. P1 semántico: el modelo recibe la nota enmascarada y nueve definiciones conceptuales (edad, sexo, tipo y fecha del diagnóstico, HbA1c, VFG, embarazo, uso actual de insulina, participación en otro estudio). Propone hechos tipados y citas exactas o se abstiene. No conoce etiquetas, pacientes, resultados esperados ni reglas de decisión.
3. Certificación experimental: el software valida tipos mediante el contrato P2 existente, reconstruye citas en RAW, exige correspondencia literal única y ausencia de caracteres enmascarados. Una segunda consulta local comprueba contexto, sustento y seguridad de las propuestas; devuelve sólo booleanos. Un rechazo deja el hecho indeterminado; una respuesta inválida del verificador bloquea. No es una prueba independiente de seguridad: es el mismo modelo en otra consulta.
4. P2 congelado calcula siete criterios y resultado. P3/persistencia, interfaces y etiquetas permanecen intactos. La integración de esta alternativa con sus contratos de evidencia y linaje se considera sólo después de medirla. No se modifica el runtime existente ni se afirma haberlo reemplazado.
5. La única salida del experimento es telemetría controlada: estados por criterio, clasificación, conteos, motivos técnicos fijos y tiempo. No contiene notas, citas, prompts, valores identificatorios ni respuestas generadas.

No se ajustarán patrones a casos: los errores se clasifican por concepto y responsabilidad; cualquier cambio posterior del prompt, pesos o contrato se versiona y requiere otra evaluación. Las fechas día-exacto y duraciones relativas no admitidas por el contrato P2 actual pueden perder precisión; se conserva esa limitación para medir el efecto sin alterar P2.

## Prueba
Protocolo y comandos: [evaluation/objective14/PROTOCOL.md](../evaluation/objective14/PROTOCOL.md). Primero prueba de transporte/inferencia real y guardas; después evaluación de las cohortes congeladas, revisión de errores y nueva cohorte verdaderamente ciega antes de integrar. La ausencia de fugas en una muestra no garantiza privacidad universal; el modelo tampoco es árbitro de elegibilidad.

### Primer intento de ejecución
[CI 50865988329](https://github.com/rodrigoibanezm-cmd/UC_Christus/actions/runs/50865988329): congelamiento y cinco pruebas de contrato correctos; descarga del release b10345 terminó HTTP 404. No se ejecutó inferencia. Se corrige únicamente la instalación de llama.cpp mediante compilación de fuente release b6500, sin tocar prompts, datos, evaluación ni P2.

## Auditoría de la primera inferencia real (v1)

[CI 50866182628](https://github.com/rodrigoibanezm-cmd/UC_Christus/actions/runs/50866182628): entorno, pesos y aislamiento confirmados. 5/5 pruebas de contrato; 1/4 clasificaciones, 7/28 criterios; 2 fallos técnicos; 2 fragmentos sensibles completos residuales de 6 evaluables (12 anotados); 0 fugas finales detectadas y 0 citas no literales entre los dos casos que llegaron a P2; 349 s de evaluación. No infiere seguridad sobre los bloqueados. Dictamen comunicado por el usuario: dirección aceptada, motor no aprobado.

| Caso | Observación comprobada | Consecuencia |
|---|---|---|
| EST01-IB-001 | Candidato enviado a revisar; diagnóstico y otro estudio sin información. La fecha exacta está en el límite anual y el contrato P2 sólo representa año/mes. | No atribuir todo el error a interpretación ni falsear precisión de fechas. |
| EST01-IB-011 | privacy_uncertain pese a que la edad tiene evidencia separable. | El fallo global impide verificar incluso la exclusión independiente. |
| EST01-IB-021 | privacy_uncertain pese a evidencia clínica separable. | Se pierde evaluación de exclusiones; no tratar fallo como no candidato. |
| EST01-IB-031 | Revisar correcto, sólo 2/7 criterios; una cita. | Acierto de clasificación no demuestra cobertura; v1 no registra si falló extracción, guardia o tipado. |

### Corrección v2: proyección positiva por concepto

- Dentro de la frontera aislada, el modelo propone fragmentos literales clínicos por concepto, no una lista de todos los identificadores a eliminar. El software sólo admite rangos literales únicos de campos autorizados.
- Una segunda consulta local coteja esos fragmentos con RAW, por concepto: seguridad, atribución, contexto suficiente y contradicciones. Un rechazo o veredicto ausente elimina ese concepto; no bloquea los demás. Un fallo de transporte o raíz inválida permanece técnico.
- P1 interpretación sólo recibe los fragmentos autorizados, nunca prosa residual ni los rechazados. Produce estados y valores tipados, sin reescribir citas; el backend reconstruye evidencia desde rangos y valida con el contrato P2. Se registra faltante si un valor no es válido. P2, P3, etiquetas y runtime operativo permanecen congelados.
- La comprobación semántica la efectúa el mismo modelo en llamadas distintas: no es una garantía independiente de privacidad ni de corrección clínica. La privacidad local necesita leer RAW para seleccionar y revisar; interpretación posterior sólo recibe la proyección. No se usa ningún patrón de vocabulario ni se corrige por caso.
- Telemetría por concepto: no propuesto, literal inválido, rechazo/ausencia del guardia, interpretación faltante, valor inválido, aceptado o conflictivo. Medición de solapamiento con secretos anotados antes y después del guardia y en evidencia final, cobertura de fragmentos clínicos y razones P2. No persistir notas, valores, citas ni salidas de modelo.

Repetir exclusivamente los mismos cuatro casos con pesos, semilla y P2 congelados; esta es regresión de desarrollo, no prueba ciega. El caso de frontera temporal no se resuelve cambiando artificialmente un hecho; P2 queda fuera de alcance. Cierre pendiente de resultados y auditoría, sin ampliar la cohorte, conectar un proveedor ni integrar el motor.


## v3 — Contrato de salida y escalamiento SOS

Auditoría v2: [CI 50876479877](https://github.com/rodrigoibanezm-cmd/UC_Christus/actions/runs/50876479877) verde sólo en seguridad preliminar; 1/4 clasificaciones, 6/28 criterios, 0 hechos certificados, 26 campos con formato inválido, 10 no propuestos, 0 citas; no demuestra comprensión. Motor no aprobado.

Decisión autorizada por el usuario: búsqueda activa de los nueve conceptos, definiciones semánticas y tres ilustraciones sintéticas no exhaustivas; contrato JSON impuesto en la generación, no sólo en las instrucciones. Dos pasadas ligeras y una profunda opcional:

1. Proyectar los nueve conceptos en arrays de citas exactas. Buscar activamente; vacío si no hay evidencia segura.
2. En la misma frontera local aislada, verificar contra RAW y normalizar hechos tipados. Puede proponer evidencia alternativa para una tercera revisión, pero no certificarla hasta esta. Sólo pasan al backend P1 hechos, estados y citas autorizadas; P2 intacto. El gate local emplea el mismo modelo, no constituye verificación independiente de calidad clínica.
3. SOS: una única consulta profunda con thinking solicitado y límite de salida mayor, focalizada en conceptos con evidencia propuesta pero conflicto, discrepancia, formato/valor inválido o petición de revisión. El backend activa SOS y registra los motivos. No reconsiderar un rechazo explícito de privacidad, no inventar citas ni aceptar nueva evidencia que no haya aparecido en alguna de las dos pasadas ligeras. Si ambas no hallan evidencia, no activar SOS sólo por un dato ausente. Los conceptos no afectados quedan intactos. Máximo 3 llamadas por nota; fallo técnico en SOS queda registrado, no genera clasificación.

Journal experimental: activación, conceptos, códigos de motivo previos, estado previo, estado y motivo posteriores, duración y fallo técnico si corresponde. Sólo datos tipados de auditoría, no valores clínicos, textos o citas, ni razonamiento generado. Se conserva en los resultados de CI, no integra ni modifica el P3 operativo. Los estados/conflictos no resueltos pasan a P2 como indeterminados.

Se mantienen los cuatro casos, pesos, P2/P3, etiquetas y bloqueo externo. La nueva revisión modifica el diseño de v2: el último chequeo de contexto y tipado se hace dentro de la frontera local con RAW; P1 certificado no recibe RAW. Evaluar esta decisión sólo con datos ficticios y red aislada. Ocho pruebas de contrato; medir activaciones y recuperaciones SOS además de seguridad/cobertura. No ampliar casos ni integrar P1 sin auditoría favorable.


## Resultado v3 y congelamiento para evaluación completa

CI [50888586122](https://github.com/rodrigoibanezm-cmd/UC_Christus/actions/runs/50888586122) verde, commit 284f4a0. Inferencia real: 2/4 clasificación, 23/28 criterios (82,1%), 22 hechos certificados, 22 citas literales, 0 fallos técnicos, 0 falsos descartes, 0 falsos candidatos, 0 fugas finales entre 12 secretos anotados. Una propuesta inicial solapó un secreto y no llegó a P1 certificado. SOS: 3/4 notas, 4 conceptos, 0 recuperados; 141,7 de 683,8 segundos (20,7%). Dictamen independiente comunicado: avance experimental aprobado, motor clínico no aprobado.

Se congelan Qwen3-4B, pesos, prompts, esquemas, reglas de certificación y P2/P3. Único cambio de política: SOS apagado por defecto; se registran igualmente los conceptos/motivos que lo habrían activado. Opt-in explícito sólo para pruebas individuales. La evaluación completa no lo utiliza. No se corrigen errores por caso ni se cambia la precisión P2 antes de medir.

Workflow manual **Objective 14 local semantic experiment**, modo **full** por defecto: 30 notas originales etiquetadas y 40 de la cohorte independiente anterior, siete trabajos de diez notas, máximo cuatro simultáneos, 40 minutos por trabajo. Agregación de métricas por corpus, criterios, confusión, seguridad y cobertura; si faltan casos, falla el control de completitud. No declara aceptación clínica: los cuatro casos usados en desarrollo son conocidos y la cohorte de 40 tampoco es una nueva prueba ciega frente a la v3. El evaluador original no incluye secretos anotados por fragmento, por tanto no puede acreditar privacidad de las diez notas sensibles originales por sí solo. Sin datos reales, proveedor externo ni integración.

Estimación basada en v3 sin tiempo SOS: 542,1 s / 4 = 135,5 s/nota; para 70 notas ~158 min de inferencia más instalación/compilación (estimación, no duración medida). Se prepara el Action para lanzamiento manual y evitar ejecución automática costosa. 10 pruebas de contrato/agregación locales verdes; inferencia completa pendiente. No facturar API del modelo; los minutos de runner pueden consumir cuota o generar costo según plan.


## Auditoría del benchmark completo v3, sin SOS
CI [50899676412](https://github.com/rodrigoibanezm-cmd/UC_Christus/actions/runs/50899676412) rojo, agregación completa: original 24/30 y 200/210; generalización 25/40 y 243/280; 443/490 criterios globales, 0 fallos técnicos. En generalización un falso descarte (EST01-IB-007; interpretó evaluación sin ingreso como participación efectiva) y un falso candidato (EST01-IB-032; sólo creatinina, certificó filtración). Cero fugas detectadas en 90 fragmentos sensibles anotados, no garantiza otras identidades. La precisión temporal del diagnóstico explica otros errores, no estos dos. Validación clínica rechazada, investigación focalizada autorizada. No repetir benchmark masivo ni alterar etiquetas/P2.

## Experimento focalizado v4 (principios, no casos especiales)
El backend v3 verificaba tipo, cita literal y pertenencia al conjunto de citas propuesto; no exigía acuerdo de dos lecturas tipadas, ni procedencia de la magnitud. Se conserva semantic.py v3 y el modo full original, y se crea semantic_v4.py sólo para modo focus. Las dos consultas ligeras ahora proponen hechos tipados; la segunda lee RAW dentro de la misma frontera aislada y recibe únicamente las citas propuestas, no los valores de la primera. Cada lectura declara explícitamente concepto de origen, base directa/derivada/incierta, cita y valor. Se exige concordancia de valor tipado, base directa, concepto de origen correcto y apoyo literal; la discrepancia o procedencia inadecuada conserva incertidumbre. Rechazo de privacidad en cualquier pasada es definitivo. Sin SOS ni tercer llamado.

Para HbA1c y VFG, el número declarado debe coincidir con un numeral literal adyacente a la unidad explícita en una cita autorizada, con normalización de separador decimal y notación de unidad, sin cálculos ni conversiones entre variables. La notación de las unidades es un contrato dimensional, no una whitelist de lenguaje clínico; la ausencia de unidad explícita puede reducir cobertura deliberadamente. Se define participación efectiva semánticamente, distinguiéndola de selección/evaluación, intención, invitación, y participación anterior. No se hardcodean palabras, pacientes o clasificaciones. Si se necesita una transformación de variables, se abstiene mientras no exista una autorización y contrato determinista P2. Dos lecturas del mismo modelo pueden coincidir en un error; estos controles no garantizan verdad clínica o privacidad universal, y no se acredita semántica con dobles.

Prueba de desarrollo: seis notas, dos fallas conocidas y cuatro sintéticas nuevas de contraste redactadas para estas hipótesis (NO ciegas ni de autoría independiente). Etiquetas nuevas separadas, corpus anteriores intactos; identificadores usados únicamente por evaluador. Gate: 6/6 criterios focales y cero errores técnicos, descartes falsos, falsos candidatos, solapamientos sensibles autorizados y citas no literales en la muestra. Medir los siete criterios y clasificaciones como diagnóstico adicional. 17 pruebas de contrato locales, inferencia pendiente; ejecutar único Action manual modo focus, aproximadamente 12–25 minutos con CPU (estimación). No correr full, integrar P1 operativo ni desplegar. No se cambió P2/P3.

### Corrección de transporte del modo focus
[CI 50930027752](https://github.com/rodrigoibanezm-cmd/UC_Christus/actions/runs/50930027752): 17 pruebas correctas, modelo verificado y aislado; argparse rechazó el parámetro shard serializado como cadena JSON con comillas. No hubo inferencia ni resultados clínicos. Se corrige la interpolación a texto decimal y se verifican parámetros antes de descargar/compilar. No se modifica motor, prompts, datos, etiquetas ni P2/P3. Reejecución manual pendiente.
