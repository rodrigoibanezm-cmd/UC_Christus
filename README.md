# UC Christus — asistente de preselección EST-01

Prototipo reproducible para el problema 3 del desafío. Datos y estudio 100 % ficticios. No diagnostica, no confirma elegibilidad ni contacta pacientes. **El LLM interpreta. El software determina. El médico decide.**


## Entrega consolidada — 22-12-2026

**Estado del prototipo: validación operativa aprobada; benchmark clínico estricto no aprobado.** [CI final O38](https://github.com/rodrigoibanezm-cmd/UC_Christus/actions/runs/51229414790) · [Resultados por ficha](evaluation/objective38/results-51229414790.json) · [Informe de cierre](docs/ENTREGA.md).

| Indicador | Resultado final |
|---|---:|
| Recorrido operativo P1/P2/P3, evidencia, aviso y revisión | 50/50 |
| Criterios correctos | 304/308 (98,7%) |
| Clasificaciones correctas | 41/50 (82%) |
| Falsos candidatos / descartes de candidatos etiquetados | 0 / 0 |
| Pruebas unitarias en CI | 96/96 |
| Respuestas históricas reutilizadas / llamadas nuevas | 50 / 0 |

Gemini interpretó previamente el corpus sintético aprobado; la ejecución final reproduce esas propuestas y una de respaldo sobre PostgreSQL efímero real. No hubo nuevas llamadas pagadas. El umbral temporal y las etiquetas no se ajustaron para mejorar la métrica. Las nueve discrepancias restantes se explican en el informe de cierre. Este resultado no constituye autorización de uso clínico ni certificación de generalización del modelo en expedientes reales.

## Qué hace

CSV local → proyección positiva local fail-closed → P1 (hechos y citas literales seguros, selector opcional sin texto) → P2 (siete criterios versionados) → aviso al médico asignado y decisión humana. P3 registra ingreso, mutaciones, fallos y accesos; MCP permite auditoría externa de sólo lectura. PostgreSQL 16 con RLS y referencias compuestas por tenant. No hay aplicación web desplegada; la interfaz local es CLI y MCP stdio.

## Resultados históricos del benchmark fijo (objetivo 8)

Fuente: 30 etiquetas oficiales, 10 candidato / 14 no candidato / 6 revisar, y 60 notas sintéticas procesadas antes de abrir las etiquetas. [CI de benchmark 50671566362](https://github.com/rodrigoibanezm-cmd/UC_Christus/actions/runs/50671566362) y [reporte JSON de CA1–CA7](evaluation/results.json). No es un conjunto ciego: el corpus y las etiquetas ya habían sido auditados; no acredita generalización clínica.

| Métrica | Determinista | Selector simulado | Baseline lexical |
|---|---:|---:|---:|
| Exactitud de clasificación | 30/30 (100%) | 30/30 (100%) | 16/30 (53,3%) |
| Criterios correctos | 210/210 | 210/210 | No aplica |
| Candidatos descartados erróneamente | 0/10 | 0/10 | 0/10 |
| Recall de candidato | 10/10 | 10/10 | 10/10 |

La exactitud mide las tres clases, no sólo detección de candidato. El control crítico CA1 mide falsos descartes por separado. El baseline usa palabras clave positivas de exclusión y presencia de DM2/HbA1c; reconoce negaciones explícitas de insulina, pero no interpreta umbrales, temporalidad ni todos los faltantes. No es un comparador optimizado ni un sistema clínico alternativo.

Matriz del baseline (filas: esperado; columnas: candidato, no_candidato, revisar): candidato 10/0/0; no_candidato 8/5/1; revisar 5/0/1. La matriz histórica del asistente era diagonal 10/14/6.

### Tres errores observados (baseline)

- NOTA-005: predijo candidato, esperado no candidato. Detectó HbA1c como palabra pero no su valor fuera del intervalo.
- NOTA-044: predijo candidato, esperado no candidato. No evaluó VFG inferior a 30.
- NOTA-015: predijo candidato, esperado revisar. No exigió información sobre otro estudio.

No se observaron errores de clasificación ni de criterio del asistente en estas 30 etiquetas; no se inventan tres errores del asistente. Las pruebas adversariales muestran límites: prosa no reconocida se bloquea, hechos contradictorios quedan sin certificación y selección abstencionista produce incertidumbre. Un médico debe verificar la nota original y el protocolo antes de cualquier decisión.

### Aporte histórico del selector y costo

58 llamadas simuladas en 60 notas; cero cambios de clasificación frente al modo determinista. El simulador no es un LLM real. No hay proveedor contratado ni llamadas externas; costo pagado US$0 total, US$0 por nota (no incluye cómputo local). P3 registra costo cero en modo sin llamadas y costo desconocido cuando no hay medición de proveedor. No se atribuye mejora al modelo. El contrato actual sólo confirma, contradice o se abstiene sobre una interpretación ya resuelta por el backend. Un LLM real podría aumentar revisiones, no mejorar una clasificación correcta en este corpus. El transporte opcional ChatSelector existe en el histórico, pero su rendimiento, costo y aporte semántico real no fueron validados. No está autorizado en el candidato vigente. El enunciado admite modelo simulado.

## Reproducir desde clon limpio

Requisitos: Linux/POSIX, Python 3.13, PostgreSQL 16 y cliente psql, Git. Usar exclusivamente una base desechable nueva llamada uc_test, con roles nuevos en un clúster aislado. Ejemplo local con Docker (puerto publicado sólo en localhost). No usar una base clínica o comercial.

    python3.13 -m venv .venv
    . .venv/bin/activate
    python -m pip install --no-deps -r requirements.lock
    docker run --rm -d --name uc-est01-test -p 127.0.0.1:5432:5432 \
      -e POSTGRES_PASSWORD=local_test_only -e POSTGRES_DB=uc_test postgres:16
    export PGHOST=localhost PGPORT=5432 PGUSER=postgres PGPASSWORD=local_test_only PGDATABASE=uc_test
    export UC_RAW_ANCHOR_KEY="$(python -c 'import secrets; print(secrets.token_hex(32))')"
    until pg_isready -q; do sleep 1; done
    for f in db/migrations/*.sql; do psql -X -v ON_ERROR_STOP=1 -f "$f" || exit 1; done
    psql -X -v ON_ERROR_STOP=1 -f db/tests/fixtures.sql
    python -m evaluation.benchmark --output benchmark-results.json

El benchmark crea seis actores médicos ficticios a partir de MED, publica el protocolo, ejecuta las 60 notas en modo determinista con comunicación, repite en modo simulado, consulta P1/P2 por MCP contract y sólo entonces abre etiquetas. Genera matriz, errores, resultados por nota y aceptación sin texto clínico ni PII. Requiere base nueva para cada ejecución (revisiones 100/101 reservadas al benchmark); no borra registros. La clave HMAC debe conservarse fuera del directorio RAW para recuperar evidencia; el ejemplo la genera sólo para una base efímera.

Para reproducir todas las pruebas en otra base nueva, aplicar migraciones/fixtures como arriba y ejecutar en este orden:

    python -m unittest discover -s tests -p 'test_*.py'
    for f in isolation clinical p3_atomic certification; do psql -X -v ON_ERROR_STOP=1 -f "db/tests/$f.sql" || exit 1; done
    python -m tests.integration_privacy
    python -m tests.integration_p1
    python -m tests.integration_p2
    python -m tests.integration_communication
    python -m tests.integration_auditor
    python -m tests.integration_delivery
    python -m evaluation.benchmark --output benchmark-results.json
    python -m pip install --no-deps -r requirements-mcp-test.lock
    python -m pip check
    python -m tests.mcp_external_client

El SDK externo 1.30.0 es sólo una dependencia de prueba; el runtime no depende de él. Las versiones exactas verificadas están en requirements-mcp-test.lock. CI conserva versiones resueltas y resultados JSON. Los scripts de prueba usan credenciales efímeras de CI; no son configuración de producción.

## Interfaz local y auditoría

El administrador provisiona un login PostgreSQL dedicado sin bypass RLS, con membresía uc_runtime para un actor médico/científico o uc_auditor para auditor, y una fila en uc.login_bindings con tenant, actor y rol activos. El login debe ser exclusivo de ese actor; no se aceptan IDs de identidad como argumentos. Configurar la conexión por entorno o servicio libpq, fuera del repo.

    export UC_CLINICAL_DSN='service=uc_physician'
    python -m uc_christus.cli alerts
    python -m uc_christus.cli detail UUID_DEL_AVISO
    python -m uc_christus.cli review UUID_DE_EVALUACION
    export UC_LOCAL_INCIDENTS=/ruta/privada/incidents.jsonl
    python -m uc_christus.cli action UUID_DEL_AVISO visto
    python -m uc_christus.cli action UUID_DEL_AVISO acepto_evaluar

El médico también puede descartar. La decisión no altera P2. Para MCP:

    export UC_MCP_DSN='service=uc_audit'
    python -m uc_christus.mcp_server

Ver [contratos MCP](docs/MCP_AUDITOR.md) y [controles de entrega](docs/ENTREGA.md). La CLI es para operador local confiable: no entregar credenciales SQL runtime a usuarios no confiables. La autenticación web y el aislamiento fino frente a SQL arbitrario dentro del tenant no están implementados.

## Aceptación y límites (candidato vigente; 61a426d)

| Criterio | Evidencia |
|---|---|
| CA1 | 0/10 candidatos descartados erróneamente. |
| CA2 | Citas verificadas literalmente en las 60 notas, ambos modos. |
| CA3 | 10/10 notas sensibles del corpus sin datos personales anotados en salidas; cero llamadas al selector; regresiones adversariales conocidas, no garantía universal. |
| CA4 | NOTA-025: HbA1c sin_info, revisar. |
| CA5 | NOTA-028: insulina cumple con evidencia literal, no_candidato. |
| CA6 | 20 avisos, todos <=60 palabras y sin datos de contacto. |
| CA7 | Este README, métricas y tres errores del baseline; reporte JSON reproducible. |

Privacidad: el candidato objetivo 13 implementa proyección positiva tipada y citas estrictamente autorizadas; el detector de entidades del objetivo 11 queda histórico tras las fugas del objetivo 12. No es un detector universal de PII. RAW y manifiestos permanecen locales; etiquetas no entran al runtime. El HMAC persistido de RAW detecta modificación conjunta de nota y manifiesto local si el registro remoto permanece íntegro. No es una firma de custodia clínica ni protege contra administrador de base de datos. Sin EHR, correo, datos reales, servicio pagado ni despliegue público.

Documentación: [requisitos](docs/REQUISITOS.md), [metodología](docs/METODOLOGIA_DISENO.md), [arquitectura](docs/ARQUITECTURA.md), [modelo de datos](docs/MODELO_DATOS.md), [privacidad](docs/PRIVACIDAD.md), [P1](docs/P1.md), [P2](docs/P2.md), [comunicación/P3](docs/COMUNICACION_P3.md), [MCP](docs/MCP_AUDITOR.md), [estado](STATUS.md). [CI integral verde 50815413246](https://github.com/rodrigoibanezm-cmd/UC_Christus/actions/runs/50815413246): CA1–CA7, 27 unitarias, integración SQL/P1/P2/P3/MCP/entrega. Auditoría independiente y nueva cohorte ciega pendientes.

## Evaluación adicional de generalización (objetivo 9)
[Reporte separado](evaluation/generalization/REPORT.md) y [resultados por caso](evaluation/generalization/results.json). Motor congelado: 30 notas nuevas, todas bloqueadas por la gramática de privacidad; 12 controles diagnósticos compatibles, 11/12 correctos. El 100% del benchmark original no demuestra generalización. No se mezclan cohortes ni se modificó el motor. [CI de ejecución](https://github.com/rodrigoibanezm-cmd/UC_Christus/actions/runs/50674317330).

## Objetivo 10 — candidato experimental local
[Diseño y límites](docs/OBJETIVO10.md), [resultados](evaluation/objective10/REPORT.md). La privacidad lexical se desacopla de la gramática de P1 y el metadato N231 se certifica con procedencia separada. Regresión original 30/30; generalización 23/30, diagnóstico 12/12, adicional 11/12. No es anonimización universal ni validación clínica. Ingreso limitado a PostgreSQL local uc_test, transporte LLM externo deshabilitado y sin despliegue hasta auditoría independiente.

Reproducción adicional, tras migraciones y fixtures en base local desechable: `python -m tests.integration_objective10` y `python -m evaluation.objective10.run --output objective10-results.json`. No modificar etiquetas. Los resultados del objetivo 9 permanecen históricos.

## Objetivo 11 — reemplazo de la política lexical (candidato experimental)
[Diseño y límites](docs/OBJETIVO11.md), [protocolo de evaluación](evaluation/objective11/PROTOCOL.md). Reconocimiento local de entidades en español, diccionarios independientes de nombres y apellidos y verificaciones de identificadores; campos ambiguos bloqueados. Preserva rangos literales y HMAC. P1/P2/P3 y etiquetas congeladas. En el commit histórico bdb6e93, instalar requirements-privacy.lock y ejecutar `python -m evaluation.objective11.run --output objective11-results.json`. El control no prueba anonimización universal. Ambos CI verdes: [regresión integral](https://github.com/rodrigoibanezm-cmd/UC_Christus/actions/runs/50714867721) y [cohortes/privacidad](https://github.com/rodrigoibanezm-cmd/UC_Christus/actions/runs/50714867734). Validación independiente pendiente; no se habilita LLM externo ni despliegue.

### Resultados del objetivo 11
| Control | Resultado |
|---|---:|
| Original / criterios / CA1–CA7 | 30/30; 210/210; 7/7 |
| Generalización / diagnóstico / adicional | 23/30; 12/12; 10/12 |
| Privacidad (casos separados por procedencia) | 93 |
| Fragmentos sensibles eliminados / contenidos por bloqueo | 26 / 22 |
| Fugas detectadas / pérdidas clínicas entre admitidos | 0/26 / 0/86 |
| Bloqueos innecesarios | 1/71 esperados admitidos |

La reducción de 11/12 a 10/12 adicional es consecuencia del bloqueo de un nombre no verificable (NOTA-804); no es un falso descarte clínico. D20 se bloquea por falso positivo NER. NOTA-910 se envía a revisión por P1 insuficiente para una cláusula compuesta. Ver [reporte y límites](docs/OBJETIVO11.md) y [resultados por caso](docs/OBJETIVO11_RESULTADOS.json). No se considera cerrada la auditoría de privacidad: sólo un fragmento adversarial aportado por el auditor está incorporado, el resto de casos adversariales es de desarrollo; falta una cohorte ciega de autoría externa. Sin LLM real ni despliegue, coste pagado US$0.

## Objetivo 12 — evaluación adversarial ciega declarada: control de privacidad no aprobado
El detector congelado bdb6e93 fue probado con 40 notas sintéticas entregadas por el usuario, de autoría independiente declarada. [Cohorte y protocolo](evaluation/objective12/PROTOCOL.md), [reporte](docs/OBJETIVO12.md) y [resultados por caso](docs/OBJETIVO12_RESULTADOS.json). La prueba local y el [CI 50723027638](https://github.com/rodrigoibanezm-cmd/UC_Christus/actions/runs/50723027638) coinciden: **6/30 notas sensibles con fuga íntegra (20%)**, 24/30 contenidas por bloqueo, 0/30 desidentificadas; 8/10 limpias admitidas, 2/10 bloqueos innecesarios; 0/27 fragmentos clínicos anotados perdidos entre admitidos. El CI se mantiene rojo por `privacy_leak`. Los resultados previos son históricos y no compensan este fallo crítico. No se modificaron detector, P1/P2/P3 ni etiquetas. No se autoriza LLM externo, datos reales o despliegue. Reproducir con `python -m evaluation.objective11.run --external evaluation/objective12/cases.json --output objective12-results.json`; el exit code 1 es la reproducción del hallazgo, no un fallo de infraestructura.

## Objetivo 13 — decisión arquitectónica y candidato experimental
Ante las seis fugas de la cohorte del objetivo 12, se acuerda pasar de detectar datos prohibidos a extraer localmente sólo la información autorizada por EST-01. [Decisión, checklist de siete criterios/nueve hechos P1 y aceptación propuesta](docs/OBJETIVO13.md). Diseño congelado en d76ca62; candidato implementado y evaluado en 61a426d; P2/P3 y etiquetas intactos. El cierre requiere regresión completa, cero fugas detectadas en una nueva cohorte independiente y auditoría sin hallazgos críticos. Sin LLM externo ni despliegue.

### Resultados vigentes del contrato positivo
El diseño aprobado y congelado reduce el texto a evidencia pertinente autorizada, con incertidumbre por campo y selector opcional sin citas, sin llamadas en el motor actual. Ver [contrato](docs/OBJETIVO13.md) y [protocolo](evaluation/objective13/PROTOCOL.md). Evaluación CI PostgreSQL 16 sobre el corpus oficial: **28/30**, 208/210 criterios, frente a 30/30 histórico y baseline 16/30. NOTA-012 y NOTA-026: participación en estudio identificado por código no proyectable; otro_estudio sin_info y revisión en lugar de descarte. No se fuerza una cita que pierda sentido ni se ajustan las etiquetas. CA1–CA7 (7/7) verificados de extremo a extremo en CI; no se habilita servicio externo ni despliegue. Los resultados históricos no representan esta versión.

Para regresiones de la versión experimental actual, sobre otra base local `uc_test` después de migraciones y fixtures: `python -m evaluation.objective10.run --output objective10-results.json` y `python -m evaluation.objective13.run --database --output objective13-results.json`. El workflow histórico del objetivo 9 fija 4922f72; las cohortes 9–12 se vuelven a ejecutar con el motor actual en el CI de objetivo 13. No confundir el evaluador de nota completa del objetivo 11 con esta proyección.


| Control en candidato 61a426d | Resultado medido |
|---|---:|
| Original / criterios / baseline | 28/30 (93,3%) / 208/210 / 16/30 (53,3%) |
| Candidatos originales descartados | 0/10 |
| Generalización / diagnóstico / adicional conocidos | 25/30 / 12/12 / 12/12 |
| Candidatos descartados en cohortes adicionales | 0/18 (4 candidatos enviados a revisar) |
| Privacidad en casos conocidos | 133 casos; 0/78 fragmentos sensibles con fuga detectada |
| Citas alteradas / superficies locales con fuga detectada | 0 / 0 de 927 comprobaciones |
| Bloqueos / proyecciones vacías | 6 / 40 |
| Indicador léxico de pertinencia auxiliar | 47/61 completos, 1 parcial, 9 omitidos, 4 bloqueados |
| Llamadas al selector o proveedor / costo pagado | 0 / US$0 por nota |

Tres errores del asistente: NOTA-012 y NOTA-026 (original): exclusión por otro estudio no certificada al omitir su código, ambos enviados a revisar; NOTA-903 (generalización): evidencia renal abreviada no certificada, candidato enviado a revisión. El proxy léxico de pertinencia no equivale a exactitud clínica; las anotaciones de privacidad anteriores no se diseñaron para medir extracción EST-01. En la cohorte objetivo 12 ya conocida, 0/30 fragmentos sensibles con fuga detectada, 35/40 proyecciones vacías; no constituye una nueva evaluación ciega. El usuario médico conserva la decisión y debe revisar la fuente original ante faltantes.

Fuentes: [CI integral](https://github.com/rodrigoibanezm-cmd/UC_Christus/actions/runs/50815413246), [CI de cohortes](https://github.com/rodrigoibanezm-cmd/UC_Christus/actions/runs/50815413591), [registro de implementación y límites](docs/OBJETIVO13_IMPLEMENTACION.md), [resultados extraídos de logs](docs/OBJETIVO13_RESULTADOS.json). Implementación experimental aprobada con observaciones según [dictamen independiente comunicado por el usuario](docs/OBJETIVO13_IMPLEMENTACION.md#dictamen-independiente-comunicado-por-el-usuario--21-12-2026). La seguridad no está validada; cierre pendiente de nueva cohorte ciega sobre 61a426d9 y dictamen final.

### Prueba ciega independiente — objetivo 13
La cohorte nueva congelada antes de ejecutar se evaluó contra `61a426d9` ([CI verde](https://github.com/rodrigoibanezm-cmd/UC_Christus/actions/runs/50840257023), [reporte](evaluation/objective13_blind/REPORT.md), [resultados completos](evaluation/objective13_blind/RESULTADOS.json)). **0/90 fragmentos sensibles con fuga detectada** en 40 notas, 0/400 comprobaciones de superficie con fuga, 0 citas alteradas y 0 fallos técnicos. **15/40 (37,5%) de exactitud y 95/280 (33,9%) criterios; 0/10 candidatos identificados, 10/10 remitidos a revisión, 15/16 no candidatos remitidos a revisión**. No hay falso descarte ni falso candidato ni aviso nuevo. 23/40 proyecciones vacías, incluyendo 10/10 notas limpias. Los gates técnicos verdes no validan utilidad clínica ni anonimización universal. No se modificaron motor ni etiquetas. El objetivo está pendiente de dictamen independiente; no habilitar LLM externo, datos reales ni despliegue.

## Objetivo 14 — comprensión semántica local (experimento)

La gramática positiva del objetivo 13 tuvo cobertura insuficiente en la cohorte de 40 notas. El nuevo contrato define conceptos y tipos, no listas de términos; un modelo local propone hechos y evidencia verificable, P2 permanece intacto. Ver [diseño](docs/OBJETIVO14.md) y [pre-registro y reproducción](evaluation/objective14/PROTOCOL.md). La alternativa aún no está integrada al flujo P1/P3 operativo. Las cifras anteriores permanecen históricas; no representan resultados del nuevo modelo. Inferencia local con datos ficticios, sin API pagada ni despliegue; evaluación real pendiente de resultados.

## Objetivo 23 — evaluación local de GLiNER2-PII
[Protocolo y reproducción](docs/OBJETIVO23.md). Diagnóstico de detección y preservación clínica con la cohorte sintética congelada de 40 notas, 90 fragmentos sensibles y 231 clínicos. Workflow manual [objective23.yml](.github/workflows/objective23.yml), una nota primero. Seis pruebas unitarias e instalación verificadas; inferencia real pendiente. Sin cambios de motor, datos reales, API externa ni despliegue.

## Objetivo 25 — diagnóstico Gemini pagado
[Contrato y reproducción](docs/OBJETIVO25.md). [Action manual](.github/workflows/objective25.yml), `scope: one` inicialmente, secreto `GEMINI_API_KEY`. Una llamada por nota sintética limpia congelada, reglas P2 intactas, P3 diagnóstico y métricas sin texto. 26 pruebas unitarias locales aprobadas (incluye regresiones anteriores); inferencia real y preflight PostgreSQL aprobados. [CI una nota](https://github.com/rodrigoibanezm-cmd/UC_Christus/actions/runs/51122670932): 1/1, 7/7 criterios, 5/5 eventos, 5,287 s, USD 0,00322350. [CI diez notas](https://github.com/rodrigoibanezm-cmd/UC_Christus/actions/runs/51123093420): 10/10, 70/70 criterios, 50/50 eventos, 72,808 s, USD 0,030666 estimados; 0 fallos técnicos, falsos candidatos, falsos descartes o campos inválidos. Gate experimental aprobado; privacidad y generalización no certificadas. No habilita envío de datos reales, notas arbitrarias ni despliegue.

## Objetivo 26 — privacidad local sin interpretación clínica
[Protocolo](docs/OBJETIVO26.md), [Action manual](.github/workflows/objective26.yml). Qwen propone fragmentos identificatorios exactos, backend enmascara sólo esos caracteres y mide preservación. 34 pruebas locales aprobadas; inferencia real pendiente. Sin API externa ni modificación de P2/P3.

## Objetivo 27 — Gemini único LLM, benchmark oficial
[Contrato](docs/OBJETIVO27.md), [Action](.github/workflows/objective27.yml). Retirar campo explícito terminal de contacto antes del proveedor; 30 payloads revisados y congelados, una nota con contacto retirado primero. 24 pruebas locales aprobadas; inferencia y P3 diagnóstico aprobados. [CI una nota](https://github.com/rodrigoibanezm-cmd/UC_Christus/actions/runs/51127689064): 1/1, 7/7, 5/5 eventos, 4,739 s, USD 0,00331050. [CI 30 notas](https://github.com/rodrigoibanezm-cmd/UC_Christus/actions/runs/51128448519): 30/30, 210/210 criterios, 150/150 eventos, 30 llamadas, 172,213 s, USD 0,09164085 estimados; cero errores técnicos, falsos candidatos, falsos descartes o campos inválidos. Diez campos de contacto retirados offline; cinco fichas con contacto procesadas tras autorización del payload. CA4/CA5 correctos. [Reporte](evaluation/objective27/results-full.json). No permite texto arbitrario ni datos reales. Qwen queda sólo como historial experimental.

## Objetivo 28 — integración operativa Gemini
[Contrato](docs/OBJETIVO28.md) y [Action](.github/workflows/objective28.yml), `scope: one` inicialmente. P1 persiste hechos, P2 calcula y P3 audita, aviso local al médico ficticio. Modo de privacidad limitado a 30 RAW aprobados; 44 unitarias locales aprobadas, integración PostgreSQL y Gemini real pendientes. Sin datos reales ni despliegue.

## Objetivo 29 — generalización sintética independiente
[Protocolo](docs/OBJETIVO29.md) y [Action manual](.github/workflows/objective29.yml): `scope: offline` (por defecto, sin API), `one` y `full` tras revisión. 50 pruebas unitarias locales aprobadas; integración y puntuación real pendientes. No autoriza datos reales.

### Objetivo 32 — Prueba temporal aislada

[Contrato, cohortes y reproducción](docs/OBJETIVO32.md). Action manual [Objective 32 - temporal only](.github/workflows/objective32.yml): `offline` por defecto, `original50` y `border30` por separado. Sólo dos campos temporales; no produce clasificaciones integrales ni requiere PostgreSQL. Pruebas locales: `python -m unittest evaluation.objective32.test_run`. Inferencia real pendiente; no se modifican las etiquetas originales ni reglas clínicas.

### Objetivo 33 — Componente VFG aislado
[Contrato, referencias y reproducción](docs/OBJETIVO33.md). Action manual [Objective 33 - VFG only](.github/workflows/objective33.yml): offline por defecto, original50 y border30 independientes. Sólo magnitud, unidad y evidencia VFG; no decide candidatura. Pruebas locales: `python -m unittest evaluation.objective33.test_run`. Traza de propuestas sintéticas de un día y replay offline. Inferencia real e integración pendientes.

### Objetivo 34 — Integración de fechas y VFG
[Contrato, evidencia y límites](docs/OBJETIVO34.md) y [Action manual](.github/workflows/objective34.yml): offline por defecto, one y full. Una llamada Gemini por ficha sintética admitida, nueve hechos certificados, siete criterios P2, trazabilidad P3 y avisos mediante el recorrido existente. Incluye preflight PostgreSQL efímero sin API obligatorio antes de cualquier inferencia. 75 pruebas locales aprobadas; validación SQL y benchmark real pendientes. Etiquetas históricas intactas.

### Objetivo 35 — Embarazo aislado
[Experimento y resultados](docs/OBJETIVO35.md), [Action manual](.github/workflows/objective35.yml) offline/one/border30. Replay O34: 44/44 comparables frente a 41/44, sin nuevas llamadas. 30 casos de borde y 80 unitarias locales aprobadas. P2 operativo y reglas originales intactos; pendiente inferencia de borde y ratificación de política.

Resultado real O35: 30/30 decisiones, 90/90 certificación, 83/90 extracción estricta; gate original rojo. Replay local de las mismas propuestas: 90/90 cobertura contextual de hechos certificados, sin alterar anclas ni decisiones y USD 0 adicionales. 84 unitarias locales aprobadas. [Reproducción](docs/OBJETIVO35.md#resultado-real-y-tratamiento-de-evidencia-ci-51223657992).

### Objetivo 36 — Respaldo temporal dirigido
[Experimento](docs/OBJETIVO36.md) y [Action manual](.github/workflows/objective36.yml) offline/rejected/boundary. Únicamente las dos discrepancias históricas de otro estudio; una pregunta semántica directa con ventana inclusiva calculada por backend, respuesta booleana/null y evidencia. No cambia el motor operativo ni etiquetas. 87 unitarias locales aprobadas; pruebas reales pendientes.

### Objetivo 37 — Integración offline de respaldo temporal
[Diseño y replay](docs/OBJETIVO37.md), [Action manual sin API](.github/workflows/objective37.yml). Una activación de respaldo en 50 fichas; criterio otro estudio 42/44 -> 43/44, sin llamadas adicionales. 92 unitarias locales aprobadas. Evaluación sombra; P2 operativo, P3, protocolo y etiquetas intactos.

### Objetivo 38 — Consolidación P1/P2/P3
[Diseño, resultados y límites](docs/OBJETIVO38.md), [Action manual de replay operacional](.github/workflows/objective38.yml). Proyección local sobre propuestas congeladas: 41/50, 304/308, 0 falsos candidatos/descartes, 96 unitarias, 0 nuevas llamadas. El Action descarga artefactos privados temporales, aplica migración 016 y verifica el flujo con PostgreSQL efímero. Pendiente CI real de esta versión; no se declara gate clínico estricto aprobado.
