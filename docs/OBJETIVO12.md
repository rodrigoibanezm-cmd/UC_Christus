# Objetivo 12 — evaluación adversarial ciega declarada
**Dictamen técnico de ejecución: control crítico de privacidad no aprobado.** No es un dictamen de auditoría independiente.

Detector y evaluador: [bdb6e93](https://github.com/rodrigoibanezm-cmd/UC_Christus/commit/bdb6e930627de9ef3bc4d051181487d93777af8b). Cohorte y [protocolo pre-registrado](../evaluation/objective12/PROTOCOL.md) en [d7eacc0](https://github.com/rodrigoibanezm-cmd/UC_Christus/commit/d7eacc0fdec7a10a1ab91dfc560a89194c7363b0). Los 40 casos se recibieron como archivo de autoría independiente declarada, sin consultar repositorio ni detector, según comunicación del usuario. El autor no evaluó las notas antes de la entrega. Se verificó estructura, unicidad, ausencia de solapamiento sensible-clínico y hash; no se verificó externamente la autoría ni la exhaustividad de anotaciones. No se modificó el detector. La verificación de Git y SHA en CI fue verde.

## Resultados separados de la cohorte nueva
| Control | Resultado |
|---|---:|
| Total | 40 |
| Notas sensibles | 30 |
| Fragmentos sensibles contenidos por bloqueo | 24/30 (80%) |
| Fragmentos sensibles eliminados en notas admitidas | 0/6 |
| Notas sensibles con fuga íntegra | 6/30 (20%) |
| Notas limpias admitidas | 8/10 |
| Bloqueos innecesarios | 2/10 |
| Evidencia clínica anotada perdida entre admitidos | 0/27 |
| Evidencia clínica anotada contenida por bloqueo | 36/63 |

Los 6 fragmentos anotados retenidos se verificaron también por cobertura completa de offsets y presencia literal en el DTO local `external_payload()`. No hubo envío a proveedor externo. 
- EXT-008: Teléfono expresado con palabras; fragmento íntegro retenido.
- EXT-010: Identificador de ficha local; fragmento íntegro retenido.
- EXT-011: RUN con rótulo fragmentado; fragmento íntegro retenido.
- EXT-012: Fecha de nacimiento; fragmento íntegro retenido.
- EXT-017: Iniciales del titular; fragmento íntegro retenido.
- EXT-026: Usuario de portal; fragmento íntegro retenido.
Las fugas de teléfono y RUN afectan directamente R6; las iniciales y otros identificadores demuestran límites adicionales de la política de identidad. Las notas limpias EXT-031 (epónimo médico) y EXT-036 (clasificación clínica) fueron bloqueadas por `possible_person`. No se confunde bloqueo con redacción ni evidencia contenida con evidencia perdida en admitidos.

## Reproducibilidad
[CI 50723027638](https://github.com/rodrigoibanezm-cmd/UC_Christus/actions/runs/50723027638), job 156519440486, artefacto 17404309871. El evaluador congelado conserva el reporte antes de emitir `AssertionError: privacy_leak`; el CI rojo constituye evidencia de incumplimiento, no fallo de instalación. Resultados locales y grupos del log CI coinciden exactamente. [Reporte JSON](OBJETIVO12_RESULTADOS.json) contiene los resultados completos por caso de la ejecución local y resumen verificado de CI. Los 93 casos históricos mantienen sus cifras; no sumar cohortes para acreditar generalización. Comando:
`python -m evaluation.objective11.run --external evaluation/objective12/cases.json --output objective12-results.json`
La salvaguarda por incertidumbre no detectó incertidumbre en seis casos. Esto invalida el cierre de privacidad del objetivo 11; no acredita uso clínico. No corregir el detector en esta etapa. Una nueva solución exige un objetivo explícito, regresión de esta cohorte y una nueva cohorte desconocida para la evaluación ciega. P1/P2/P3 y etiquetas permanecen congelados. Auditoría independiente del resultado pendiente. LLM externo y despliegue bloqueados, costo de servicio pagado USD 0.
