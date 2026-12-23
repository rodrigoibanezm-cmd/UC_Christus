# Objetivo 38 — Consolidación operativa y entrega
## Alcance
Integrar las políticas ya probadas de O35 y O37 en el circuito de evaluación sintético existente, sin nuevo ajuste lingüístico, sin alterar EST-01 ni etiquetas. Se autoriza la política conservadora de embarazo: sexo no certificado/contradictorio o embarazo contradictorio -> sin_info; conflicto sexo masculino/embarazo afirmado -> sin_info; mantiene el umbral de 50 y regla de embarazo negativo. Se aplica la certificación literal de signo de edad probada en O35. El contexto expandido de O35 fue un respaldo de análisis local, no se convierte en evidencia nueva ni se exporta en el recorrido operativo.

Se incorpora el hecho other_study con estado window_answer (booleano, inicio, fin y versión del protocolo), solo si procede el rechazo formal y la respuesta literal del respaldo O36 se vincula al ancla temprana, utilizando el mismo guard de O37. P2 1.2.0 verifica la ventana exacta de la versión publicada y aplica la exclusión sin fabricar fecha. El camino histórico P2 1.1.0 permanece para modelos/ejecuciones anteriores. La migración 016 vincula este hecho al modo sintético consolidado y a la ventana de la versión persistida. P1/P3 registran modo de inferencia, llamadas reales, propuestas reproducidas, activación de respaldo y costo nuevo; P3 permite reconstruir el hecho y su evidencia. Enfoque restringido a corpus sintéticos y DB uc_test local, sin despliegue ni datos reales. El proveedor vivo queda implementado y sujeto a autorización cerrada del corpus, pero no se ejecuta en este Action ni se acredita una nueva prueba de Gemini.

## Resultado en memoria (proyección, no validación SQL)
- O34 inicial: 38/50 clasificaciones, 299/308 criterios, 2 falsos candidatos.
- Consolidado O38 sobre las mismas propuestas O34 + O36: 41/50 clasificaciones, 304/308 criterios, 0 falsos candidatos, 0 falsos descartes. Una activación del respaldo, 50 propuestas históricas leídas, cero llamadas nuevas. [Detalle por ficha](../evaluation/objective38/projected.json).
- Pendientes sin modificar etiquetas: 3 discrepancias renales sin unidad (política conservadora), 1 discrepancia en el límite exacto de estudio (O29 frente a regla inclusiva), 5 entradas no clínicas que el sistema clasifica revisar (no convertir silencio de campos en entrada inválida por heurística). No corresponde declarar 100% de elegibilidad ni aptitud clínica.
- Pruebas unitarias locales: 96 aprobadas. PostgreSQL/psycopg no disponibles localmente. La validación operacional quedó pendiente en ese momento y posteriormente fue confirmada en CI (ver resultado inferior).

## Validación integral
Action manual Objective 38 - consolidated operational replay. Descarga métricas y propuestas sintéticas de O34 51220831966 y O36 51226647446 desde los artefactos privados de Actions, verifica integridad y reproduce el recorrido PostgreSQL efímero P1/P2/P3, avisos y revisión. No requiere clave Gemini. Propuestas no incorporadas al repositorio ni reexportadas; se eliminan al finalizar. Los artefactos históricos de propuestas tienen retención de un día; si expiran, la reproducción exacta no puede ejecutarse sin copias autorizadas. Las métricas no incluyen notas crudas. La ejecución de esta prueba no constituye una nueva validación de extracción del modelo.

Gate operacional: 50 recorridos completos, 50 lecturas de propuesta, 1 respaldo, 0 llamadas; gate de entrega del benchmark proyectado: 41/50, 304/308, 0 falsos candidatos o descartes, además del gate operacional. **Gate clínico estricto de 50/50 y 308/308 permanece rechazado**, independientemente del estado verde del gate operacional/de entrega. Esta distinción conserva la transparencia y no relaja las referencias. El resultado confirmado del Action se consigna en la sección siguiente.

```bash
python -m unittest evaluation.objective38.test_run
# Action manual: Objective 38 - consolidated operational replay
```

## Resultado confirmado en CI
[51229414790](https://github.com/rodrigoibanezm-cmd/UC_Christus/actions/runs/51229414790) completado correctamente: 96 unitarias y preflights O28/O29/O34 aprobados, PostgreSQL efímero con migración 016, 50/50 recorridos operativos, 41/50 clasificaciones, 304/308 criterios, cero falsos candidatos/descartes, un respaldo, 50 propuestas reutilizadas, cero nuevas llamadas, replay de 17,394 s. Gate operacional y de entrega verdaderos, gate clínico estricto falso. [Métricas del Action conservadas](../evaluation/objective38/results-51229414790.json). Se cierra el desarrollo de la entrega de este prototipo; no se afirma habilitación clínica.
