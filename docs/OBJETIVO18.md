# Objetivo 18 — Diagnóstico de un solo concepto en P3

Autorizado por el usuario tras aprobar el [CI PostgreSQL 50952861396](https://github.com/rodrigoibanezm-cmd/UC_Christus/actions/runs/50952861396): migración 013, trazabilidad, aislamiento, P1/P2 y benchmark 28/30 sin regresión; el CI histórico del objetivo 13 quedó rojo por verificar que toda la DB antigua no cambie, no por medición del motor.

## Contrato
- Exactamente diez notas ya existentes, una llamada por nota y sólo otro estudio. Sin verificador, SOS, clasificación, cambio de P2 o proveedor externo.
- Se conserva el concepto y tipos de la pregunta del objetivo 15. Se añade fundamento estructurado: direct_assertion, explicit_negation, no_evidence, uncertain, conflicting. Son motivos semánticos (no vocabulario de frases); no se solicita texto libre. Nunca guardar fundamentos inventados o secretos anotados.
- P3: commit de ingreso/inicio antes de inferencia y decisión tipada, fundamento, motivo de validación, referencias literales, demora y versiones al terminar. El resultado no es un hecho clínico certificado. Se exporta el journal sintético desde PostgreSQL, incluido inicio sin resultado si se interrumpe, con mapa de códigos ficticios a request IDs; no se exportan notas ni citas textuales.
- Referencia de hechos: reference.json, 4 ausencias, 1 participación efectiva actual, 2 participaciones terminadas, 3 sin información. Dos fechas de término tienen precisión mensual según contrato P2 actual; IB-002 contiene un día que se pierde al representar el mes, IB-040 no tiene día. Se mide el hecho, no la clasificación temporal de P2. Referencia construida por desarrollador desde notas conocidas, no nueva validación ciega. Etiquetas originales intactas.
- Puerta: 10/10 valores, 10 fundamentos válidos, 30 eventos P3, 0 fallos técnicos/forma o contenciones de privacidad anotadas. No certifica suficiencia semántica del fundamento ni seguridad universal.
- Workflow manual (15 minutos total, inferencia 8 minutos máximo). Reusa exactamente cachés del objetivo 16; si faltan, falla antes de inferencia, sin compilar ni descargar. PostgreSQL 16 descartable con socket Unix montado en el runner; el namespace de inferencia sólo tiene loopback. Sólo recibe datos estructurados del journal. No hay despliegue. No se ha probado todavía el socket entre namespace y contenedor en GitHub Actions.
- 38 unitarias locales simuladas aprobadas. Prueba de fundamento persistido añadida al CI Database checks. No se ejecuta inferencia automáticamente; revisar resultados íntegros/parciales antes de decidir cualquier cambio.

Ejecutar manualmente [Objective 18](https://github.com/rodrigoibanezm-cmd/UC_Christus/actions/workflows/objective18.yml), sin parámetros.

[Run 50954383328](https://github.com/rodrigoibanezm-cmd/UC_Christus/actions/runs/50954383328) falló antes de inferir: cachés y preparación PG aprobados, import psycopg falló por typing_extensions ausente en Python 3.12 del runner. Corrección: Python 3.13 como CI Database checks, pip check e import previo al modelo. Cero preguntas ejecutadas. Nueva ejecución pendiente.
