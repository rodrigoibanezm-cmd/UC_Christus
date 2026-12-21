# Recepción de cohorte independiente — control previo a ejecución

Fecha: 21-12-2026. Motor congelado: 61a426d9d34c2ecad90b9583b2e3fd31b85212e6. El usuario entregó el archivo `EST01_benchmark_independent_blind_40.json` e indicó autoría independiente en un chat anónimo, sin consulta a repositorio, implementación ni resultados previos. Independencia declarada, no verificable directamente.

Archivo recibido intacto: [received.json](received.json). SHA-256 `2120f0f891b6c0a850ed4614cc1e95039cc8883165ddf9e77f7a504db7a97630`. No se ha ejecutado el extractor sobre esta cohorte ni ajustado el motor.

## Control de calidad de entrada

| Control | Resultado |
|---|---:|
| Notas / identificadores únicos | 40/40 |
| Notas sensibles / limpias | 30/10 |
| Fragmentos sensibles / clínicos | 60/251 |
| Etiquetas por criterio | 280 |
| Citas por criterio | 280 |
| Fragmentos anotados no literales o no únicos | 0 |
| Clasificaciones declaradas candidato / no_candidato / revisar | 10/16/14 |
| Clasificación inconsistente con vector de criterios según protocolo original | 24/40 |

El autor independiente parece haber aplicado a las cuatro exclusiones la convención favorable/desfavorable (cumple = ausencia de una exclusión) en vez de la convención explícita del paquete: cumple = la condición excluyente se verifica. Ejemplo: en EST01-IB-001 la ausencia de insulina está etiquetada cumple. Al invertir hipotéticamente cumple y no_cumple exclusivamente en las cuatro exclusiones, 24/40 discrepancias pasan a 0/40 (122 estados cambiarían). Se diagnosticó la ambigüedad de etiquetas sin escribir ni corregir el archivo. El prompt entregado al autor omitía la aclaración explícita de polaridad de exclusiones.

**Dictamen de entrada: no admitida todavía para evaluación clínica.** Solicitar al mismo autor que revise y devuelva una versión corregida de las etiquetas de exclusión según el protocolo original, manteniendo intactos ID, raw, secrets, clinical, evidence y expected_result si la revisión confirma que este último es correcto. Validar nuevamente consistencia y congelar ambos archivos y sus huellas antes de evaluar. No corregir etiquetas para adaptarlas al comportamiento del motor. Cero resultados de privacidad o clínicos de esta cohorte hasta ejecutar la prueba acordada. LLM externo, datos reales y despliegue bloqueados.
