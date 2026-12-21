# Metodología de diseño de sistemas con LLM

Adaptación al desafío EST-01 de la estructura de diseño empleada en CIDEF: RAW, P1, P2, P3 y P4. Este documento es autónomo: no requiere acceso a repositorios comerciales ni a conversaciones anteriores. Las capas son responsabilidades lógicas, no servicios físicos independientes.

## 1. Diseñar desde el problema, no desde el modelo
1. Definir objetivo, actores, fuentes, reglas, decisiones humanas, límites y aceptación. Identificar qué evidencia hace verificable cada requisito.
2. Auditar los datos y su procedencia antes de diseñar transformaciones. Distinguir hechos, hipótesis, información faltante y errores técnicos.
3. Dibujar flujo e instancias, fronteras de confianza y tenant de entrada y salida. Determinar autoridad y permisos de cada actor.
4. Separar responsabilidades RAW/P1/P2/P3/P4. Primero consultar y certificar, después calcular, y sólo cuando sea necesario razonar. No delegar a un LLM una operación determinista.
5. Definir contratos de entradas, salidas, estados, errores, versiones y referencias antes de elegir tecnología o escribir código. El backend define el universo de conceptos, los tipos y condiciones de certificación; el LLM local comprende el lenguaje, propone hechos respaldados por evidencia o se abstiene. No reducir comprensión a un vocabulario cerrado; el software valida el resultado y determina las reglas.
6. Derivar modelo de datos, integridad y persistencia de esos contratos. SQL first para relaciones y cálculos apropiados; sin duplicar motores ni hardcode de casos.
7. Definir pruebas y benchmark antes de implementar. Trabajar por objetivos completos; medir y corregir con evidencia, no con impresiones.
8. Cerrar con trazabilidad, documentación, reproducción y auditoría independiente. Separar diseño, implementación, CI, despliegue y validación efectiva.

## 2. Capas y autoridad

| Capa | Responsabilidad canónica | Aplicación EST-01 |
|---|---|---|
| RAW | Fuente no certificada; diagnóstico y contraste | Nota original y corpus local; no disponible por MCP ni en runtime remoto. Etiquetas sólo para evaluación offline. |
| P1 — factual_certification | Hechos y evidencia certificados según controles explícitos | Privacidad local, comprensión semántica de hechos tipados y validación de evidencia/citas. El contrato acota conceptos y salidas, no vocabulario de la nota. No equivale a verdad clínica garantizada. |
| P2 — deterministic_transformation | Cruces, cálculos y reglas reproducibles | Evaluación de siete criterios y clasificación por protocolo versionado. |
| P3 — execution_journal_and_lineage | Registro transversal y permanente de ejecuciones, decisiones y evidencia | Eventos de ingreso, privacidad, P1, P2, avisos, errores y revisión médica; incluso si no hay candidato o aviso. |
| P4 — investigation_and_orchestration | Investigación y orquestación sobre resultados verificables | Agente auditor externo consume herramientas MCP de lectura, contrasta y sintetiza. Sin nuevo motor autónomo en el alcance inicial. |

P3 no es un paso terminal ni un generador de avisos: vive desde el ingreso. La comunicación clínica es un consumidor determinista de P2, con entrega y acciones registradas en P3. El LLM de P1 no es P4: interpreta un concepto bajo un contrato tipado, sin reglas de elegibilidad. P4 no recalcula cifras ni certifica hechos por su cuenta. MCP es una interfaz, no una capa de autoridad.

## 3. Contratos y trazabilidad
Cada ejecución admitida recibe un run_id estable, contexto tenant autenticado, versiones de insumos, reglas y motores, referencias de evidencia y estados. Los resultados se reutilizan por referencias (run_id, evidence_id, evaluation_id), no copiando payloads ni consultando RAW para producir resultados certificados. P3 conserva entradas y salidas mediante referencias seguras, motivos, errores, decisiones, costos disponibles y linaje; nunca datos personales. El backend valida pertenencia y permisos en cada consulta. Una investigación puede consultar P1 o P2 directamente; no se obliga a ejecutar P4 ni a recorrer todas las capas.

## 4. Gobierno de desarrollo
AGENTS.md contiene reglas estables; STATUS.md contiene objetivo vigente, estado, pendientes y evidencia; Git conserva historial. La arquitectura y contratos tienen documentación permanente. Una autorización por objetivo habilita diseño, implementación, pruebas, corrección y documentación dentro de su alcance; despliegues públicos, cambios destructivos o ampliación de permisos requieren autorización específica. Preferir una solución simple, módulos de responsabilidad única, reutilización y controles nativos. El criterio de término es evidencia verificable, no volumen de código. No incorporar infraestructura comercial, datos reales, RAG, un agente P4 autónomo o un segundo motor por analogía con CIDEF.
