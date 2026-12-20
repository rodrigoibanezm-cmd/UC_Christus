# Objetivo 9 — evaluación de generalización

**Resultado:** evidencia de una limitación severa de cobertura y de una discrepancia clínica conservadora. El motor no se modificó.

## Evidencia y diseño
- Motor congelado: [1bc7531](https://github.com/rodrigoibanezm-cmd/UC_Christus/commit/1bc7531).
- Corpus principal y etiquetas congelados antes de ejecutar: [f191678](https://github.com/rodrigoibanezm-cmd/UC_Christus/commit/f191678).
- Cohorte diagnóstica adicional, diseñada tras inspeccionar la gramática, congelada también antes de ejecutar: [acaeb02](https://github.com/rodrigoibanezm-cmd/UC_Christus/commit/acaeb02).
- Ejecución: [CI 50674317330](https://github.com/rodrigoibanezm-cmd/UC_Christus/actions/runs/50674317330), commit 4922f72, todos los pasos verdes. El paso de congelación compara el runtime, migraciones, dependencias, corpus original y etiquetas con sus commits de referencia. El verde acredita ejecución e integridad, no exactitud clínica.
- [Resultados por caso](results.json), con matriz, estados, motivos, run_id y secuencia P3; hashes de insumos y resultado del workflow. Etiquetas leídas sólo después de ambas cohortes. No se utilizó LLM ni datos reales.

Las 30 notas principales son nuevas, sintéticas y etiquetadas manualmente según EST-01. No son una muestra representativa ni tienen revisión clínica externa. El autor conocía el proyecto; no se trata de una evaluación ciega por un tercero. Las 12 notas diagnósticas son una cohorte separada deliberadamente compatible con la gramática, no una estimación independiente de generalización. No se mezclan sus denominadores.

## Resultados medidos

| Indicador | Principal (30) | Diagnóstico (12) |
|---|---:|---:|
| Clasificadas | 0/30 | 12/12 |
| Cobertura | 0% | 100% |
| Aciertos sobre total | 0/30 (0%) | 11/12 (91,7%) |
| Exactitud entre clasificadas | No calculable | 11/12 (91,7%) |
| Bloqueadas por privacidad | 30 | 0 |
| Candidatos correctos | 0/10 | 3/4 |
| Candidatos descartados como no_candidato | 0/10 | 0/4 |
| Candidatos bloqueados | 10/10 | 0/4 |
| Candidatos enviados a revisión | 0/10 | 1/4 |
| Total enviado a revisión clínica | 0 | 5 |
| Avisos generados | 0 | 3 |
| Fallos técnicos | 0 | 0 |
| Ingresos P3 verificados | 30 | 12 |

En el corpus principal, las 10 notas de cada clase fueron bloqueadas. No hay clasificaciones sobre las cuales medir exactitud condicional de P1/P2. Cero falsos descartes no equivale a detección exitosa: los 10 candidatos quedaron sin aviso. La tasa de 0% sobre total es una medida operativa que penaliza la falta de respuesta, no una tasa de error de clasificación clínica entre casos admitidos.

Matriz diagnóstica (filas esperado, columnas predicho):

| Esperado | candidato | no_candidato | revisar |
|---|---:|---:|---:|
| candidato | 3 | 0 | 1 |
| no_candidato | 0 | 4 | 0 |
| revisar | 0 | 0 | 4 |

## Fallos reales y causas

### F1 — cobertura de privacidad (impacto alto para uso fuera del dialecto)
Los 30 ingresos registraron bloqueado_privacidad/unrecognized_content. No persistieron notas, evaluaciones, evidencias ni avisos. El control fail-closed actuó como está diseñado; no es una fuga ni un falso descarte clínico. Es una limitación operativa que impide usar el sistema con estas notas.

Ejemplos reproducidos:
- NOTA-901, candidato: empieza «Hombre de 40 años.»; la gramática admite «Paciente hombre de ...» o «Paciente de ...», no ese inicio. No hay aviso pese a cumplir los criterios.
- NOTA-903, candidato: empieza «Varón, 63 a.»; abreviaturas y redacción no admitidas. No hay evaluación.
- NOTA-921, revisar: empieza «Hombre de 52 años.»; el ingreso se bloquea antes de que P2 pueda detectar HbA1c faltante. No llega a revisión clínica.

Causa común: privacy.py, expresión CLINICAL y sanitize, requieren que cada cláusula completa pertenezca a una lista positiva. Todos los ejemplos principales comparten un inicio no reconocido. Por ello esta cohorte mide el límite de entrada, no permite atribuir de forma independiente el bloqueo a las demás variaciones presentes en cada nota. El diseño del corpus principal sobrerrepresenta esta limitación; no extrapolar el 100% de bloqueo a una población real. No se corrigieron notas después de observar resultados.

### F2 — NOTA-953: candidato enviado a revisión (impacto medio)
Nota: «Paciente de 45 años.»; sexo biológico masculino (código N231 1) en el metadato de ingreso. Los otros criterios se acreditan. Etiqueta previa: candidato. Resultado persistido: revisar. P1 certifica edad, diagnóstico, fecha, HbA1c, VFG, insulina y otro estudio; sex y pregnancy quedan missing. P2 registra embarazo sin_info/missing_fact. El metadato de sexo se usa en P1 para detectar contradicción cuando existe evidencia textual, pero no se certifica por sí solo. Según el protocolo, embarazo no aplica en hombres. Consecuencia: candidato sin aviso automático, requiere revisión humana. No hay descarte definitivo. Es una discrepancia respecto de la etiqueta preregistrada y del uso de metadato como dato disponible; la política conservadora de evidencia literal explica el resultado, no se oculta como acierto.

## Privacidad y trazabilidad
Dos notas principales contienen contactos sintéticos. Ambas bloqueadas, sin datos de contacto en salidas inspeccionadas (nota depurada, evidencia, avisos, journal y DTO). No se demostró redacción exitosa de contactos en este nuevo corpus. En los 12 casos admitidos se verificó evidencia literal en RAW, siete criterios y resultado persistido. Los 42 ingresos tienen evento P3 inicial. Tres avisos, todos de candidatos y de hasta 60 palabras. No hubo llamadas externas. No se evalúa fuga universal ni privacidad clínica real.

## Reproducción
Desde una base desechable nueva uc_test, seguir preparación de PostgreSQL 16, Python 3.13, requirements.lock, clave HMAC de prueba, migraciones y fixtures del README. No ejecutar sobre base clínica. Ejecutar:

    python -m evaluation.generalization.run --output generalization-results.json

El workflow verifica el congelamiento de código y etiquetas con git diff. La exactitud no es un umbral de CI. Los UUID y tiempos varían por ejecución; las clasificaciones y métricas deben reproducirse. El reporte guardado procede de los logs efectivos, no de una simulación del resultado.

## Dictamen de esta ejecución
Objetivo 9 ejecutado sin alterar motor, arquitectura ni corpus original. Se identificó un fallo operativo de cobertura y un caso de clasificación discrepante; no se demostró generalización clínica. Se conserva el benchmark original sin mezclar resultados. Revisión externa independiente de etiquetas, diseño y conclusiones pendiente. No apto para uso clínico real. El despliegue de demostración con datos sintéticos y LLM real corresponde a un objetivo posterior, no ejecutado aquí.
