# Objetivo 35 — Embarazo aislado

## Diagnóstico de O34 (CI 51220831966)
El preflight PostgreSQL y los 50 recorridos operativos pasaron. Benchmark congelado: 38/50 clasificaciones, 299/308 criterios, 2 falsos candidatos, 0 descartes de candidatos, 49 llamadas, 216,142 s, USD 0,11528664. No aprobado. Embarazo: 41/44 criterios clínicamente evaluables. Los casos EST01-001, 038 y 040 se declararon no_aplica por edad pese a sexo faltante/inválido o contradictorio. Los dos últimos fueron falsos candidatos. La traza O34 confirma que Gemini se abstuvo correctamente en sexo faltante y detectó las dos afirmaciones contrapuestas en 040; la causa común está en la decisión de aplicabilidad, no en una solicitud insuficiente al modelo.

## Experimento, no integración
- Único contrato: edad, sexo biológico y embarazo actual. El modelo devuelve hechos tipados con citas, nunca elegibilidad ni aplicabilidad; no solicita otros conceptos. Reutiliza Gemini y certificador O31, aísla errores por campo, añade comprobación de signo en el número de edad. Sin PostgreSQL, cambios de P2 operativo, reglas originales, etiquetas, fechas, VFG, P3 o aviso. No es certificación clínica.
- R1 dice no aplica en hombres o mayores de 50. Se preservan umbral estricto y códigos. La política experimental de incertidumbre exige sexo certificado antes de declarar no_aplica (incluso cuando edad >50), y no declara no_aplica ante embarazo contradictorio ni sexo masculino con embarazo afirmado. Para mujer con edad certificada >50 se mantiene no_aplica conforme a R1; embarazo negativo explícito con sexo femenino y edad desconocida es no_cumple; embarazo positivo con edad desconocida es sin_info. La precedencia conservadora para sexo incierto supone una interpretación más estricta que el OR literal de R1, requiere ratificación antes de pasar al P2 operativo. Nunca ajustar por identificador. No confundir indicador del estudio ficticio con plausibilidad médica.
- Reprocesadas las mismas 49 propuestas (más ficha vacía bloqueada), en las 50 originales: 41/44 -> 44/44 criterios comparables, sin nueva inferencia. Las seis entradas etiquetadas inválidas se excluyen del denominador clínico (no se corrige su admisión aquí). [Resultado sin propuestas ni notas](../evaluation/objective35/replay-51220831966.json). No certifica clasificación integral ni entrega. Las propuestas originales permanecen en artefacto temporal del Action O34, no se copian al repositorio.
- 30 casos nuevos ficticios independientes (no ciegos respecto al desarrollador): límites 49/50/51, información ausente, conflictos, fechas históricas, terceros, negación, fuente, signos, sexo no documentado e instrucciones incrustadas. Referencias congeladas por SHA-256 y separadas del prompt, 90 hechos y 30 decisiones. Comparar extracción contextual estricta (estado, valor, evidencia esperada), certificación (estado/valor) y decisión por separado. Ausencia de discrepancia no demuestra comprensión semántica general.
- Pruebas locales: 80 unitarias, 30/30 decisiones y 90/90 hechos simulados; no inferencia nueva. Action manual offline (por defecto), one (primero una nota), border30 (después de revisar one). No se requiere volver a pagar por original50. Admisión cerrada exclusivamente por hash de las 30 notas ficticias nuevas, ni notas reales ni etiquetas en prompt. Métricas acotadas 7 días, propuestas sintéticas separadas 1 día, sin logs de payload. Sin despliegue.

## Reproducción
```bash
python -m unittest evaluation.objective35.test_run
python -m evaluation.objective35.replay --input objective34-inference.json --trace objective34-proposals.json --output replay.json
# Action: Objective 35 - pregnancy only
# scope: offline | one | border30
```
No ejecutar el Action pagado sin autorización. USD 0 adicionales durante implementación. Pendiente prueba real en los 30 casos de borde y ratificación de política de incertidumbre antes de integración.
