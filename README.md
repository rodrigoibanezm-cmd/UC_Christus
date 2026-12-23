# UC Christus — asistente de preselección EST-01

Prototipo de investigación para el problema 3 del desafío. Datos y estudio 100 % ficticios. No diagnostica, no confirma elegibilidad ni contacta pacientes. **El LLM interpreta. El software determina. El médico decide.**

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

Gemini interpretó previamente el corpus sintético aprobado; la ejecución final reproduce 49 propuestas primarias y una de respaldo sobre PostgreSQL efímero real. No hubo nuevas llamadas pagadas. El umbral temporal y las etiquetas no se ajustaron para mejorar la métrica. Las nueve discrepancias restantes se explican en el informe de cierre. Este resultado no constituye autorización de uso clínico ni certificación de generalización del modelo en expedientes reales.

## Arquitectura y alcance vigente

CSV local → admisión y privacidad → P1 (interpretación y certificación de hechos) → P2 (siete criterios EST-01 versionados) → aviso local y revisión humana. P3 registra ingreso, mutaciones, fallos y accesos; MCP permite auditoría de solo lectura. PostgreSQL 16 efímero en CI, RLS y referencias compuestas por tenant. Sin infraestructura persistente ni despliegue web.

La integración O38 validada se ejecuta mediante [evaluation/objective38/run.py](evaluation/objective38/run.py), con propuestas registradas y el intérprete consolidado inyectado en el recorrido de evaluación anterior mediante un parche de prueba. P1/P2/P3, persistencia, avisos y revisión son reales en ese recorrido; **no existe todavía un punto de entrada estable del intérprete O38 en el runtime independiente de evaluation/**. La separación definitiva es trabajo posterior, no condición ya cumplida. El proveedor vivo existe, pero no fue llamado en el CI final.

- [Informe de entrega](docs/ENTREGA.md): métricas, matriz, discrepancias y alcance.
- [Arquitectura vigente y mapa de módulos](docs/ARQUITECTURA.md).
- [Requisitos](docs/REQUISITOS.md) · [Metodología](docs/METODOLOGIA_DISENO.md) · [Modelo de datos](docs/MODELO_DATOS.md) · [Privacidad](docs/PRIVACIDAD.md).
- [P1](docs/P1.md) · [P2](docs/P2.md) · [Comunicación/P3](docs/COMUNICACION_P3.md) · [MCP](docs/MCP_AUDITOR.md).
- [Histórico de experimentos y benchmark original](docs/HISTORICO_README.md) · [Registro cronológico](STATUS.md).

## Instalación local y benchmark histórico sin API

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

El comando anterior ejecuta el benchmark histórico de 60 notas y 30 etiquetas, en modo determinista y selector simulado; no reproduce O38. La referencia histórica obtuvo 30/30, frente al baseline léxico 16/30; no acredita generalización y no debe mezclarse con la cohorte independiente O29/O38. [Resultados históricos](evaluation/results.json).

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

## Reproducción exacta O38 (sin inferencia nueva)

El [workflow manual O38](.github/workflows/objective38.yml) documenta las 96 pruebas unitarias, los preflights y el replay de las propuestas de Gemini sobre una base PostgreSQL desechable. El CI publicado está verde en su gate operacional y de entrega; el gate clínico estricto está rechazado.

Para repetir el recorrido local, preparar **otra base nueva** con los pasos de instalación, migraciones y fixtures anteriores (sin ejecutar el benchmark histórico). Se requieren copias autorizadas de los cuatro archivos siguientes, fuera del repositorio:

| Ejecución histórica | Artefacto | Archivo |
|---|---|---|
| [O34](https://github.com/rodrigoibanezm-cmd/UC_Christus/actions/runs/51220831966) | objective34-metrics-full | objective34-inference.json |
| O34 | objective34-proposals-full | objective34-proposals.json |
| [O36](https://github.com/rodrigoibanezm-cmd/UC_Christus/actions/runs/51226647446) | objective36-metrics-rejected | objective36-inference.json |
| O36 | objective36-proposals-rejected | objective36-proposals.json |

```bash
python -m unittest evaluation.objective38.test_run
python -m evaluation.objective28.preflight
python -m evaluation.objective29.preflight
python -m evaluation.objective34.preflight
# Ajustar PRIVATE a la ruta que contiene los cuatro archivos autorizados.
PRIVATE=/ruta/privada
python -m evaluation.objective38.run \
  --input "$PRIVATE/objective34-inference.json" \
  --trace "$PRIVATE/objective34-proposals.json" \
  --fallback-input "$PRIVATE/objective36-inference.json" \
  --fallback-trace "$PRIVATE/objective36-proposals.json" \
  --output objective38-inference.json
python -m evaluation.objective38.score \
  --input objective38-inference.json --output objective38-results.json
```

Los artefactos originales tienen retención de un día. Si expiran y no existen copias autorizadas, **no es posible reproducir exactamente O38 desde un clon limpio**. Las [métricas por ficha versionadas](evaluation/objective38/results-51229414790.json) y el código permanecen disponibles; no sustituyen las propuestas originales. No se publican propuestas privadas ni se requiere clave Gemini para el replay. [Detalle y límites O38](docs/OBJETIVO38.md).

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

Para finalizar una sesión de pruebas Docker: `docker stop uc-est01-test`. Nunca ejecutar estos comandos sobre una base real.

