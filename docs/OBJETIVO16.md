# Objetivo 16 — Rendimiento de una ficha

Autorizado por el usuario tras cancelar el [run 50941918261](https://github.com/rodrigoibanezm-cmd/UC_Christus/actions/runs/50941918261) del objetivo 15. Logs recuperados: tres notas completas de seis, no constituye benchmark completo.

| Nota | Hechos correctos | Llamadas | Segundos de inferencia | Errores |
|---|---:|---:|---:|---|
| EST01-IB-007 | 8/9 | 17 | 684,486 | otro estudio faltante |
| EST01-IB-032 | 7/9 | 14 | 403,398 | fecha de diagnóstico, otro estudio faltantes |
| FOCUS-NEW-01 | 7/9 | 17 | 547,160 | embarazo con valor incorrecto, otro estudio faltante |

Total parcial: 22/27, 48 llamadas, 1.635 s de inferencia; sin fugas anotadas detectadas en las tres notas. La instalación tardó aproximadamente 4 minutos. No inferir desempeño para las notas no terminadas.

## Diseño experimental
- Una sola nota: la primera del foco anterior, EST01-IB-007 (9 hechos presentes), para comparar con 684,486 segundos medidos. No ajustar conceptos a ese caso.
- Mantener las 9 preguntas y tipos del objetivo 15. Reutilizar validación literal y tipada mediante refactor de propuesta; las pruebas del objetivo 15 siguen pasando. Colocar la pregunta después de nota dentro del payload para facilitar reutilización del prefijo (beneficio aún no medido).
- Una llamada de verificación conjunta de los hechos propuestos, sólo veredictos enumerados por campo, sin alterar ni añadir evidencia. Fallo de esquema: rechazar todo el lote propuesto. Máximo 10 llamadas. Sin SOS ni integración clínica.
- Progreso por pregunta con duración y razón controlada. Conservar métricas parciales si vence el tiempo; nunca textos ni valores clínicos en logs o artefactos.
- Runner manual, 15 minutos máximo para el job completo; inferencia y arranque con timeout de 8 minutos. No lanzar automáticamente. En un arranque frío la compilación/descarga/caché puede agotar el presupuesto: no ampliar el límite; reutilizar el caché ya guardado para una nueva corrida autorizada.
- Caché separado de pesos y binarios públicos, guardado inmediatamente tras validación, antes de inferencia. Pesos con SHA-256 original; runtime fijado al commit exacto observado en el run anterior, compilación portable AVX2/FMA/F16C (en vez de nativa) para reducir incompatibilidades entre runners. Manifest de integridad de archivos del binario. Nunca cachear datos del repositorio, notas, logs ni prompts. No se garantiza cache hit ni igualdad de velocidad entre máquinas.
- Métricas de aceptación: una nota completa, 9/9 campos correctos, sin hechos aceptados erróneos, fallos técnicos, citas no literales o fugas anotadas; máximo 10 llamadas, inferencia inferior a la referencia anterior. Las métricas de parcialidad no acreditan cierre; no repetir 6/70 notas todavía.

Workflow: [Objective 16 - one note](https://github.com/rodrigoibanezm-cmd/UC_Christus/actions/workflows/objective16.yml), sin parámetros, ejecución manual. El workflow anterior es histórico y no se debe volver a ejecutar sin autorización explícita por su límite superior.

P2, P3, datos y etiquetas congelados; JSON de referencia del objetivo 15 intacto. Lo único medido antes de correr son 31 pruebas unitarias simuladas. El funcionamiento real del caché, timeout y runtime quedará pendiente de la Action. LLM externo, datos reales y despliegue siguen bloqueados.
