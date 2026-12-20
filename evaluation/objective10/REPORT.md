# Objetivo 10 — resultados y límites

**Estado:** candidato experimental implementado y evaluado en CI local sintético; pendiente auditoría independiente. No se habilita LLM real ni despliegue.

## Evidencia
- Corpus y etiquetas adicionales congelados antes del desarrollo: [06ec888](https://github.com/rodrigoibanezm-cmd/UC_Christus/commit/06ec888). Archivos del objetivo 9 y originales intactos. Los casos nuevos fueron redactados por el mismo asistente, no por un evaluador ciego externo; no constituyen independencia de autoría ni validación clínica.
- [CI 50686035779](https://github.com/rodrigoibanezm-cmd/UC_Christus/actions/runs/50686035779), commit aef8560: migraciones, controles de metadato y red, 54 notas. [Resultados individuales](results.json).
- [CI 50685830651](https://github.com/rodrigoibanezm-cmd/UC_Christus/actions/runs/50685830651) y [regresión final 50686035712](https://github.com/rodrigoibanezm-cmd/UC_Christus/actions/runs/50686035712), ambos verdes: regresión original, 30/30 determinista y simulado, 210/210 criterios, baseline 16/30, CA1–CA7, 60 notas y 10 contactos originales, MCP SDK. 

## Resultados
| Indicador | Principal objetivo 9 (30) | Diagnóstico objetivo 9 (12) | Adicional objetivo 10 (12) |
|---|---:|---:|---:|
| Aciertos sobre total | 23/30 (76,7%) | 12/12 (100%) | 11/12 (91,7%) |
| Cobertura | 26/30 (86,7%) | 12/12 (100%) | 12/12 (100%) |
| Exactitud entre admitidas | 23/26 (88,5%) | 12/12 (100%) | 11/12 (91,7%) |
| Bloqueos de privacidad | 4 | 0 | 0 |
| Falsos descartes clínicos de candidatos | 0 | 0 | 0 |
| Candidatos bloqueados | 2 | 0 | 0 |
| Candidatos enviados a revisar | 2 | 0 | 1 |
| Candidatos correctos / avisos | 6 | 4 | 3 |
| Total revisar | 11 | 4 | 5 |
| Fallos técnicos | 0 | 0 | 0 |
| Ingresos P3 | 30 | 12 | 12 |
| Casos con evidencia literal comprobada | 26 | 12 | 12 |

Antes: principal 0/30 clasificados, diagnóstico 11/12. Se corrige NOTA-953 (sexo estructurado). No combinar denominadores. Cero falsos descartes no equivale a detectar todos los candidatos: cuatro del principal y uno del adicional no reciben aviso. Siete hechos de sexo certificados desde metadatos. P2 intacto; P3 registra los 54 ingresos.

## Fallos conservados
- NOTA-903: eGFR sin unidad explícita, VFG no certificada; candidato a revisión.
- NOTA-906: frase narrativa compuesta, edad/diagnóstico no certificados; candidato a revisión.
- NOTA-907 y NOTA-910: bloqueos de vocabulario/segmentación antes de P1; candidatos sin aviso.
- NOTA-919: narrativa compuesta, estudio reciente no certificado; no candidato enviado a revisión.
- NOTA-929 y NOTA-930: contacto administrativo no reconocido e instrucción ajena al texto clínico; bloqueo operativo.
- NOTA-802: variantes en minúscula tras punto y coma no reconocidas por interpretación de negaciones; candidato a revisión. No se ajustó el motor a este resultado.

## Privacidad y seguridad
Diez casos adicionales congelados: 10/10 sin exposición de secretos en el texto depurado local; dos admitidos tras retirar RUT/teléfono y ocho bloqueados. El corpus original conserva CA3 y las regresiones de privacidad, aislamiento, recuperación, integridad y MCP. El nuevo contacto sintético se verificó en texto persistido. La integración rechaza metadato falso, comprueba procedencia en vista médica sin cita inventada, bloquea ingreso remoto y confirma que ChatSelector no se invoca. El transporte está deshabilitado por constante, sin habilitación por entorno. No se llamó a proveedor real.

**Límite crítico:** el vocabulario positivo no es un detector universal de nombres; homónimos de palabras permitidas, identificadores no previstos y texto ambiguo requieren controles adicionales. Por inspección, una secuencia de meses en minúscula fuera de un campo identificado (por ejemplo, «abril mayo») puede satisfacer el filtro léxico aunque se use como nombre ficticio. Las diez pruebas no demuestran equivalencia de seguridad con la gramática anterior. La ampliación queda confinada a base local desechable uc_test, sin transporte externo. El método external_payload conserva su nombre histórico para pruebas locales; no autoriza transmisión. No aprobar privacidad de producción a partir de estos resultados.

## Dictamen
Desarrollo experimental ejecutado, regresión original conservada y cobertura mejorada. No se cumple aún la condición de privacidad independiente validada para salida externa ni la independencia de autoría de los nuevos casos. Auditoría externa debe evaluar la política de privacidad, aportar casos ciegos y decidir si exige rediseño antes de autorizar LLM real o despliegue. No se modificaron etiquetas ni se ajustó el motor tras observar los resultados.
