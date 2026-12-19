# Requisitos del desafío EST-01

Transcripción de trabajo del enunciado proporcionado y contrastado con el paquete original; ante discrepancia verificar el protocolo original. No es evidencia de implementación.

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

