# Auditoría inicial de datos — Problema 3 / EST-01

Fecha: 17-12-2026. Fuente única clínica: paquete proporcionado para el desafío, `problema-3.zip`. Datos 100 % ficticios según LEEME. No es protocolo real ni representa aptitud clínica real.

## 1. Inventario y trazabilidad

ZIP: 8 archivos, 47.087 bytes descomprimidos, prueba de integridad CRC sin errores. SHA-256 del ZIP recibido: `7372f5025f64295e3d3e5fa01f24166c4be2faff0c1147440e1d6c026eb4b9eb`.

Originales respaldados sin normalizar BOM, saltos de línea ni contenido en `data/original/`. El ZIP original se conserva en la biblioteca de trabajo del usuario; no se duplica en el repositorio.

| Archivo relativo a data/original | Bytes | SHA-256 |
|---|---:|---|
| CODIGOS_N231.md | 1374 | 1a8639ec4d825047d0ef13d7e9a8d036d0287979419eece143c64de5d5d5867b |
| LEEME.txt | 953 | 83cac0b0b7c056b05fb352717c489a71e7624cbaf4f94d93a9adaae27c4c2048 |
| codigos_n231/sexo_biologico_v1.0.0.csv | 85 | 8b5af077e0573bb1e4ef48e727d641f9748355af38563a1705ef49b9cd4f9a14 |
| codigos_n231/tipo_identificador_v1.0.0.csv | 266 | d53be323205ff45dcfae7d8b4f4ea4ed49dce463562fab0a2c2e2008004ffa80 |
| criterios_EST-01.md | 1793 | e83623648fb238505e8142fbdc527342d7ee51235b6572319ad8591233c8aabb |
| ejemplos_aceptacion.json | 939 | 4103b7252f29219c39d405c549ff229918e3f28cb355842719d1c071ffdc1fb3 |
| etiquetas.csv | 2542 | 0a1d52e7dd3af0be781fa5aebb1b2a81a23cdfbed7c6cbc9190658176af4b9c2 |
| notas_clinicas.csv | 39135 | 66820543a730d5d15b6eb99ee32b05ff32adb398699219b7e0dbfca2db15c25c |

## 2. Estructura y relaciones

| Indicador | Resultado |
|---|---:|
| Notas | 60 |
| Pacientes distintos (PAC-###) | 60 |
| Médicos distintos (MED-##) | 6 |
| Notas etiquetadas | 30 |
| Notas sin etiqueta | 30 |
| IDs de nota duplicados | 0 |
| IDs de etiqueta duplicados | 0 |
| Etiquetas sin nota asociada | 0 |
| Textos duplicados exactos | 0 |
| Campos CSV nulos | 0 |
| Palabras por nota, mínimo / promedio / máximo | 80 / 89,27 / 103 |
| Fechas de consulta | 02-11-2026 a 12-12-2026 |

- notas_clinicas.csv: nota_id, paciente_id, tipo_identificador, sexo_biologico_codigo, medico_id, texto.
- etiquetas.csv: nota_id, resultado, edad, diagnostico, hba1c, embarazo, renal, insulina, otro_estudio.
- Relación para evaluar: notas.nota_id = etiquetas.nota_id. Hay una nota por paciente **en este paquete**, no asumirlo como restricción para un sistema futuro.
- Sexo biológico según las listas suministradas: 24 código 1 y 36 código 2; concordancia con texto 60/60. Tipo identificador 7 (número de historia clínica) en 60/60.
- Médicos MED-01 a MED-06: 10, 10, 14, 6, 15, 5 notas respectivamente.
- Listas N231: UTF-8 BOM, separador punto y coma; datos del desafío: CSV con coma y comillas en el texto cuando corresponde. Códigos de diagnóstico E11 para DM2 según paquete; no atribuir E11 a diabetes tipo 1.

## 3. Reglas exactas del estudio ficticio

Fecha de referencia fija del desafío: 16-12-2026 (no fecha del sistema ni fecha de consulta). Tres inclusiones y cuatro exclusiones.

| Criterio | Tipo | Regla |
|---|---|---|
| edad | Inclusión | 40 a 75 años, inclusive |
| diagnostico | Inclusión | Diabetes tipo 2 diagnosticada hace al menos un año |
| hba1c | Inclusión | 7,5–10,0 %, inclusive |
| embarazo | Exclusión | Embarazo; no aplica si hombre o edad estrictamente mayor que 50 |
| renal | Exclusión | VFG menor de 30 mL/min |
| insulina | Exclusión | Uso de insulina |
| otro_estudio | Exclusión | Participación en otro estudio clínico en los últimos 6 meses |

Estados canónicos del paquete: cumple, no_cumple, sin_info y no_aplica (este último presente para embarazo). Una exclusión cumplida es desfavorable. La prioridad es: evidencia válida de inclusión incumplida o exclusión cumplida → no_candidato; sin descarte pero con dato faltante → revisar; todas las inclusiones y ninguna exclusión → candidato (visualizar «posible candidato»). En ningún caso se confirma elegibilidad médica.

Para meses sin día y cercanos al límite temporal, si el mes no permite resolver inequívocamente la antigüedad, revisar, no inventar un día. En el paquete no se detectó un diagnóstico en el mes exacto del corte de un año. Un no_aplica de embarazo debe respaldarse con frase de edad/sexo y regla, no inventar una negación textual. Para sin_info no debe fabricarse una cita; admitir evidencia contextual literal si la nota documenta explícitamente que falta el dato.

## 4. Etiquetas y consistencia

| Criterio | Cumple | No cumple | Sin info | No aplica |
|---|---:|---:|---:|---:|
| edad | 27 | 3 | 0 | 0 |
| diagnostico | 26 | 3 | 1 | 0 |
| hba1c | 27 | 2 | 1 | 0 |
| embarazo | 1 | 6 | 1 | 22 |
| renal | 2 | 27 | 1 | 0 |
| insulina | 2 | 27 | 1 | 0 |
| otro_estudio | 2 | 27 | 1 | 0 |
| Total | 87 | 95 | 6 | 22 |

Total: 210 criterios.

Resultados de etiqueta: 10 candidato, 14 no_candidato, 6 revisar.

Comprobación local de QA: aplicar las reglas documentadas a los 30 vectores de etiquetas produce 30/30 coincidencias de resultado. Además, se contrastaron los siete hechos de cada nota con su etiqueta mediante lectura de las frases y chequeos locales específicos del formato sintético (edad/sexo, mes y año de diagnóstico, decimal HbA1c, VFG, negaciones/medicación, embarazo y temporalidad de estudios); no se encontraron discrepancias en los 210 criterios. Se revisaron las 60 notas del paquete; los seis tipos de datos faltantes aparecen dos veces cada uno. Esta es una auditoría de consistencia de insumos, **no una ejecución del futuro asistente ni una métrica de generalización**.

Casos etiquetados faltantes:
- NOTA-015: otro estudio.
- NOTA-017: embarazo.
- NOTA-019: medicación/insulina.
- NOTA-024: antigüedad de diagnóstico.
- NOTA-025: HbA1c (CA4).
- NOTA-045: VFG.
- NOTA-028: uso explícito de insulina, exclusión cumple (CA5).

Las 30 notas sin etiqueta no son verdad de referencia y no deben asignárseles etiquetas oficiales. Mantener etiquetas fuera de la ruta de inferencia y del prompt. Esta auditoría ya inspeccionó las etiquetas; la evaluación de 30 es un benchmark fijo conocido, no un test ciego independiente. Congelar versiones, no ajustar por identificadores y añadir pruebas sintéticas separadas para generalización.

## 5. Privacidad

En 10/60 notas se encontró el patrón «Datos de contacto:» con un nombre ficticio más un dato de contacto; 5/30 de ellas están etiquetadas. Distribución:
- Nombre + teléfono: 4 (NOTA-009, 016, 019, 046).
- Nombre + correo: 6 (NOTA-030, 035, 041, 047, 050, 055).
- RUT: 0 detectados mediante búsqueda de marcador y formatos chilenos con/sin puntos y guion. El LEEME anuncia esa categoría pero no aparece en estas notas.

No se reproducen valores de contacto en este documento. El desafío exige cubrir RUT igualmente: agregar pruebas sintéticas independientes, incluso dígito verificador inválido, sin limitar la detección a identificadores válidos. Probar los 10 bloques de contacto y nombres, correos y teléfonos en salida, logs y payload externo; incluir análisis de nombres fuera del bloque estándar. Anonimizar localmente y rechazar envío si el control es incierto. Usar fragmentos de evidencia que existan literalmente en la nota original y no contengan PII; una transformación de la cita no satisface CA2. La privacidad de un asistente aún no implementado no está certificada.

El respaldo en GitHub privado conserva únicamente este corpus declarado ficticio; excluir `data/original/` del deploy, bundles frontend, servicios de inferencia, bases de datos desplegadas y logs. No cambiar visibilidad del repo sin revisar historial y distribución del corpus. Nunca aplicar esta política de respaldo a datos clínicos reales.

## 6. Cobertura y limitaciones

- Notas altamente estructuradas y repetitivas: «Paciente hombre/mujer de ... años», diagnóstico con mes y año, HbA1c con coma decimal, VFG entera, lista de fármacos y frases cortas de negación. Un conjunto pequeño y sintético no acredita desempeño en ficha clínica real.
- Ejemplos seguros: «No usa insulina.» / «Sin insulina.»; «Participó en un estudio que terminó en enero de 2025.» no implica participación reciente. No confundir negación con presencia.
- Rangos observados: edad 31–85, HbA1c 6,1–11,6 %, VFG 14–109. No hay casos exactos de edad 40/75, HbA1c 7,5/10,0 ni VFG 30; edad 50 aparece cuatro veces. Agregar pruebas de límites, diagnóstico hace exactamente un año y estudios alrededor de seis meses, abreviaturas, negaciones de alcance ambiguo, contradicciones, falta de metadatos y evidencia con PII.
- CA7 pide tres errores explicados: reportar errores reales del asistente o del baseline y/o casos adversariales identificados como tales. Si el benchmark no contiene tres errores, explicitarlo y no inventarlos.

## 7. Estado

Objetivo 1: insumos auditados, sin discrepancias de estructura/etiquetas detectadas; una brecha de cobertura de privacidad (RUT) y limitaciones de cobertura de límites/ambigüedad explícitas. No se ha implementado P1, P2, P3, baseline, despliegue ni anonimización. Próximo objetivo: contratos/versionado y diseño del flujo de datos; usar esta auditoría como referencia.
