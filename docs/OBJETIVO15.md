# Objetivo 15 — Checklist semántico por campo

## Contrato congelado (diseño aprobado por el usuario, 21-12-2026)

Fuente: [criterios EST-01](../data/original/criterios_EST-01.md), catálogo y tipos de P2 vigentes. Se abandona la lectura conjunta v4, no la comprensión semántica. El CI focal [50932037409](https://github.com/rodrigoibanezm-cmd/UC_Christus/actions/runs/50932037409) fue rojo: 9/42 criterios, 10/54 hechos certificados y 4/6 criterios focales. La abstención no demuestra extracción correcta.

| Orden | Pregunta / concepto | Campo P2 | Valor permitido |
|---|---|---|---|
| 1 | Edad actual | age | entero, años cumplidos |
| 2 | Tipo de diabetes confirmado | diagnosis_type | E10 / E11 |
| 3 | Fecha de diagnóstico | diagnosis_date | año o año/mes, precisión explícita |
| 4 | HbA1c más reciente documentada | hba1c | número, % |
| 5 | VFG más reciente documentada | vfg | número, mL/min |
| 6 | Embarazo actual | pregnancy | booleano |
| 7 | Uso actual de insulina | insulin_current | booleano |
| 8 | Participación efectiva en otro estudio | other_study | current / none_reported / ended con fecha |
| Auxiliar, tras edad | Sexo biológico | sex | código N231 1/2 |

El backend toma sexo de metadato válido cuando existe, con procedencia estructurada; de lo contrario formula la pregunta auxiliar. No deduce sexo del nombre. Las seis notas focales carecen de metadato: son nueve preguntas por nota. La pregunta de embarazo busca el hecho, no su aplicabilidad; P2 conserva esa decisión. No hay otros campos ni umbrales clínicos en el prompt. Fechas/duraciones sin representación fiable en el contrato P2 actual se abstienen; no se modifica P2 ni se inventa precisión. La exclusión de otro estudio se resuelve en P2, no en el extractor.

## Ejecución
1. Backend fija una pregunta, su concepto semántico y el tipo de respuesta. Cada llamada recibe únicamente la nota local y una pregunta, sin ejemplos de casos, IDs, etiquetas ni decisiones de elegibilidad.
2. Respuesta acotada: `value` (tipo P2 o null), `evidence` (citas literales mínimas; [] si null). No asumir ausencia por silencio. Buscar todo el contexto, atribución, negación, tiempo, contradicciones y errores ortográficos. No calcular VFG desde creatinina ni inventar un resultado.
3. Backend comprueba literalidad, unicidad, esquema, valores y unidades del contrato existente. Sólo para propuesta válida no nula, segunda llamada breve del mismo modelo para verificar **ese hecho** contra nota y cita: confirmed / unsupported / uncertain / unsafe. Debe establecer el valor exacto, su contexto y seguridad; de lo contrario el campo queda sin información, con motivo acotado. No se reintenta, no hay SOS ni una segunda extracción global. El verificador no es independiente del modelo: su acuerdo es un control experimental, no prueba clínica.
4. Todo ocurre dentro del mismo namespace sin red; no se persiste ni imprime texto, valores propuestos, prompts o citas. Resultados son métricas, estados y offsets de evidencia aceptada en notas ficticias, excluidos si solapan un secreto anotado. No hay integración P1/P2/P3, avisos ni salida clínica.

## Evaluación preregistrada
Mismas seis notas del foco v4: dos del benchmark independiente y cuatro contrastes. Sus etiquetas originales quedan congeladas. Como las etiquetas sólo califican criterios, se añade un **oráculo de hechos** de autoría del desarrollador, leído exclusivamente por el evaluador; no sustituye las etiquetas originales ni es validación ciega. Comparar 54 valores (47 hechos presentes, 7 faltantes; incluidas abstenciones correctas), por campo, cobertura de hechos presentes (recall), hechos erróneamente certificados, faltantes, evidencia literal, solapamientos de secretos anotados en propuestas y hechos aceptados, llamadas, tiempo y fallos técnicos. La exactitud de las citas semánticas requerirá auditoría humana independiente de los offsets; la confirmación del mismo modelo no basta. Para pasar la puerta experimental de seis notas se exige 54/54 exactitud, cero hechos erróneos aceptados, cero fallos técnicos, cero citas no literales aceptadas y cero solapamientos/fugas finales anotados. Si falla, conservar el resultado y analizar por campo; no correr 70 notas. Una puerta verde tampoco aprueba uso clínico ni anonimización universal.

Modelo y hash, versión llama.cpp, namespace y configuración de inferencia existentes; workflow manual Objective 14, modo checklist, shard 0, shards 1, SOS desmarcado. No ejecutar automáticamente. Coste API pagada USD 0; tiempo de runner no gratuito por definición. LLM externo, datos reales y despliegue siguen bloqueados. 

Verificación de implementación previa a inferencia: 26 pruebas unitarias locales aprobadas (17 de v3/v4/aggregate, 9 de checklist); validan contratos simulados, no desempeño del modelo. El límite del job sigue siendo 40 minutos.
