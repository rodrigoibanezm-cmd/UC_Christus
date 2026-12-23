# Objetivo 32 — Contrato temporal aislado

## Alcance autorizado

Corregir y medir exclusivamente la interpretación temporal observada en O29/O30, sin pedir edad, diagnóstico categórico, VFG, HbA1c, insulina, embarazo, candidaturas ni reglas al modelo. Dos ejecuciones manuales separadas: primero las 50 fichas independientes de O29 sin cambios, después 30 fichas temporales sintéticas nuevas (6 exactas, 6 parciales, 6 relativas, 4 inválidas, 4 contradictorias, 4 sin fecha). No se realiza inferencia pagada durante la implementación. El usuario autorizó las dos cohortes completas; el modelo y transporte siguen siendo los ya medidos en O29, sin nuevos proveedores ni reintentos. Máximo 15 minutos por job.

**Experimento de componente**, no flujo integral: no se modifica el P1/P2/P3 operativo, las siete reglas, el modelo, el protocolo, la VFG, las migraciones, ni los benchmarks existentes. No usa PostgreSQL, emite avisos ni clasifica pacientes. Persistencia local de resultados estructurados por nota, no certificación de escritura SQL/P3 operativo. La integración del contrato temporal en el flujo completo y el cambio correspondiente al esquema SQL quedan condicionados al resultado de esta prueba. Las notas completas son exclusivamente las sintéticas aprobadas; se pide al proveedor únicamente salida temporal.

## Contrato

Gemini recibe instrucciones independientes del umbral y el texto sintético autorizado. Devuelve exclusivamente dos campos: fecha de primer diagnóstico E11 y fecha de última participación/término de otro estudio. Cada campo tiene estado (observed, missing, conflicting), expresión temporal literal (o null), y citas literales mínimas con contexto del evento (0, 1 o 2–4). No calcula fechas ni elegibilidad.

P1 experimental (`uc_christus/temporal.py`):
- Valida el envelope y cada campo en forma aislada; el modelo no puede inventar una fecha ni truncar un token de calendario malformado. Comprueba cita literal no ambigua, expresión completa dentro de ella y rangos de evidencia. Conserva propuesta, estado, motivo de rechazo e intervalo.
- Normaliza fecha exacta, mes, año, DD/MM/YYYY, ISO, meses castellanos, ayer/hoy/anteayer y duraciones explícitas con unidades días, semanas, meses o años. Admite más de, menos de y al menos; aritmética de calendario con clipping de fin de mes. No usa listas de expresiones clínicas. La asociación semántica al evento y detección de contradicciones siguen siendo hipótesis del modelo, verificadas por el benchmark; literalidad no garantiza corrección semántica.
- Fechas parciales producen intervalos cerrados; duración explícita sin calificativo se interpreta como desplazamiento exacto respecto a referencia fija del estudio, no a fecha de ejecución (convención experimental para estas fichas sin fecha de nota). Para edades relativas con límite abierto, el día inmediatamente adyacente y la fecha mínima representable son los límites conservadores. Unidades o duraciones vagas no soportadas deben quedar sin información, no adivinarse. Fecha futura imposible, calendario inválido, contradicción o contrato rechazado no producen fecha certificada. No se corrige una fecha inválida por aproximación.
- P2 experimental compara sólo el intervalo validado: diagnóstico >= 12 meses (inclusión), fecha de otro estudio en últimos 6 meses (exclusión), con umbrales tomados del protocolo versionado y comparación inclusiva. Si todo el intervalo cumple: cumple; si nada cumple: no_cumple; cruce de umbral, intervalo con futuro o falta de dato: sin_info. Comparte el cálculo de meses de P2 existente. No equivale al criterio clínico completo: negar participación, participación vigente sin fecha, diagnóstico no consignado y otras situaciones se marcan sin fecha en este experimento. No se concluye ausencia de participación por falta de fecha.

## Verificación y etiquetas

- O29: 50 notas, 49 no vacías aprobadas por el manifiesto anterior. Una nota vacía se bloquea localmente sin llamada, permanece en denominador.
- Nuevos casos: 30 notas inventadas para esta prueba, sin nombres, identificadores, contactos o datos reales; corpus de texto congelado con SHA-256, no se acepta texto arbitrario ni una variante de una nota. Las referencias nuevas se congelan por separado. No se amplía la política de privacidad operativa; sólo se permite este corpus cerrado al adaptador experimental.
- Las etiquetas originales O29 se mantienen intactas. Se añadieron referencias temporales manuales por nota, separadas de inferencia, con intervalos, estados y decisión temporal. No son una nueva evaluación independiente: derivadas por el implementador de las notas y revisables. El caso EST01-015 tiene fecha explícita en límite de seis meses; el predicado temporal cumple, aunque la etiqueta clínica original exige revisar. La discrepancia queda visible y no se cambia la etiqueta. Notas que niegan participación no tienen fecha y no se intenta resolver su exclusión completa.
- Se puntúan por separado extracción (propuesta y evidencia temporal), normalización (estado e intervalo) y decisión (predicado del umbral), literalidad y operación/costo. Denominadores 100 y 60 hechos temporales, con todos los casos incluidos; la referencia temporal de textos sin nota válida es sin fecha, no clasificación de entrada inválida. Gate: 100% de cada métrica, sin errores técnicos ni llamadas adicionales; se informa desacuerdo con etiqueta clínica histórica cuando hay fecha aceptada, pero no se usa como gate temporal.
- Informe incremental incluye ID sintético, rangos de evidencia, intervalo normalizado, estado, motivos, tiempo, uso y costo estimado; nunca cita, texto de nota, respuesta cruda ni secreto. El evaluador lee referencias sólo después de inferencia. Sin llamadas automáticas, sin reintento, una por nota no vacía.

## Reproducción

Desde clon del repositorio:

```bash
python -m unittest evaluation.objective32.test_run
# GitHub Actions: Objective 32 - temporal only, Run workflow:
# offline (por defecto), original50, border30
# Para puntuar un resultado ya existente, no ejecuta inferencia:
python -m evaluation.objective32.score --input objective32-inference.json --output objective32-results.json
```

Evidencia local: 60 pruebas unitarias aprobadas incluidas regresiones históricas O31; el proveedor simulado, sin red, recorrió las 80 fichas con propuestas conocidas y verificó 160/160 hechos en el contrato, normalización y predicado, además de bloqueo de corpus no aprobado, truncamiento, calendario y aislamiento. Esto prueba el backend contra propuestas de referencia, no la calidad de Gemini. Pendientes: ejecutar manualmente original50 y border30, revisar discrepancias, decidir integración operativa. No hay inferencia pagada ni despliegue.

## Diagnóstico real y trazabilidad temporal (22-12-2026)

[CI 51211363166](https://github.com/rodrigoibanezm-cmd/UC_Christus/actions/runs/51211363166): 50/50 completadas, 49 llamadas, 70/100 extracción, 71/100 normalización y predicado, 50/50 operación, 109,547 s, USD 0,02363025. Gate rechazado. Los 29 rechazos de certificación son de diagnóstico; 28 esperan 2020 y uno duración de 15 años. El estado observado de Gemini llegó al backend; no se guardó la propuesta y no es posible confirmar la causa específica de cada rechazo. Se reprodujo la hipótesis `desde 2020` frente a `2020`, sin cambiar la gramática ni atribuir causalidad no demostrada.

El usuario autorizó conservar temporalmente la propuesta estructurada para evitar repetir inferencia. El Action ahora genera otro artefacto privado `objective32-proposals-<scope>`, de retención de un día; el runner elimina su copia local. Incluye propuesta JSON exacta antes de certificación para los dos campos autorizados, IDs sintéticos, hashes de nota/propuesta/prompt/esquema, modelo, referencia, versión de protocolo, commit y run_id de enlace con métricas. No incluye nota original como campo, cabeceras, claves, respuesta HTTP ni razonamiento del proveedor; no se imprime ni se versiona. Payload fuera de los campos o límites permitidos se omite con estado explícito, aun cuando no pueda reproducirse. Sólo corpus sintético aprobado, nunca datos reales. Los motivos de rechazo del backend son códigos específicos. Artefactos de métricas siguen con 7 días, sin propuestas. Borrar el artefacto de propuestas cuando concluya análisis; la retención automática se configura a un día (según política GitHub).

Descargar los dos artefactos de la misma ejecución y reproducir offline desde el checkout del código a evaluar:

```bash
python -m evaluation.objective32.replay --input objective32-inference.json --trace objective32-proposals.json --output objective32-replay.json
```

El replay valida IDs, huellas, referencia y enlace a ejecución, conserva métricas de costo histórico, informa explícitamente cero nuevas llamadas y cuántas filas reprodujo; no trata respuesta ausente como éxito. Se permite revisar el backend sin pagar una segunda inferencia. No modifica el prompt, normalizador, predicados, etiquetas, VFG ni el runtime operativo. 62 pruebas locales aprobadas (incluyendo propuesta rechazada capturada, replay de 80 fichas simuladas y alteración de hash rechazada). Nueva ejecución paga pendiente, no disparada por la implementación.

## Corrección certificación de expresiones temporales completas

[CI 51213009061](https://github.com/rodrigoibanezm-cmd/UC_Christus/actions/runs/51213009061): 50/50 notas, 49 llamadas, 65/100 extracción, 66/100 normalización, literalidad y predicado, USD 0,02490525, 129,822 s. La traza capturó todas las 49 propuestas y bloqueó la nota vacía. Confirmación causal: 33 propuestas literales `desde 2020` y una `15 años de evolución` fueron rechazadas por exigir que la frase entera fuese idéntica al token puro de calendario o duración. No fue un error de calendario de Gemini.

Corrección: separar rango de propuesta literal completo y rango canónico del valor temporal, verificando ambos contra la cita y la nota. La preposición de comienzo `desde` y el complemento de duración `de evolución` se reconocen como construcciones gramaticales temporales, no vocabulario clínico ni casuística por paciente. Se preservan unidades, límites, precisión, signos y calificadores; no se eliminan palabras arbitrarias ni operadores de comparación. Fechas truncadas, intervalos múltiples, expresiones no soportadas y fechas imposibles se mantienen rechazadas o inválidas. La semántica del evento sigue siendo responsabilidad de la propuesta contextual del modelo. No se cambia el prompt, los parámetros EST-01, los criterios, la política de privacidad ni las etiquetas originales y temporales.

Replay real del artefacto de CI 51213009061 contra el código corregido: 49 propuestas guardadas, una nota vacía bloqueada, cero llamadas nuevas. 99/100 extracción estricta; 100/100 normalización, predicado y literalidad; 50/50 operación histórica. EST01-024 permanece como discrepancia de extracción: Gemini cita literalmente las dos fechas contradictorias, pero omite el complemento de atribución `según ingreso` de una referencia; el conflicto y la decisión sin_info son correctos. Se conserva el gate global rechazado por 99/100 de extracción; no se cambia el evaluador para convertir ese rojo en verde. No equivale a validación operativa integral. 64 pruebas locales aprobadas, incluidos nuevos casos positivos y negativos de gramática temporal. Siguiente prueba autorizada: border30, manual. No repetir original50 sólo para verificar el backend.
