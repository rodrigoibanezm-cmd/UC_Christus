# Objetivo 30 — Auditoría histórica de discrepancias del Objetivo 29

Fuente: [CI 51141382628](https://github.com/rodrigoibanezm-cmd/UC_Christus/actions/runs/51141382628), base 68b1f15. Auditoría de las 50 fichas sintéticas, etiquetas independientes congeladas, protocolo original y contratos vigentes en esa ejecución. No evalúa los cambios posteriores de O31.

## Resultado reproducido offline

50/50 procesadas, 31/50 clasificaciones correctas, 240/308 criterios, 41/50 controles operativos válidos, 49 llamadas, 270,625 s, USD 0,13287953 estimados. Gate rechazado. Se reconstruyeron las filas de la ejecución a partir de los logs (excluyendo dos filas preflight) y se ejecutó el evaluador original de O29 sin nuevas llamadas: coincidencia exacta de resumen.

| Esperado / observado | candidato | no_candidato | revisar | entrada_invalida | fallo técnico |
|---|---:|---:|---:|---:|---:|
| candidato | 7 | 0 | 1 | 0 | 1 |
| no_candidato | 0 | 6 | 2 | 0 | 2 |
| revisar | 2 | 0 | 17 | 0 | 6 |
| entrada_invalida | 0 | 0 | 5 | 1 | 0 |

Las nueve fallas técnicas implican 63 de los 68 criterios no acertados. De las 35 fichas con criterios evaluables y ejecución sin fallo técnico, 240/245 correctos (97,96%); cifra condicionada, no sustituye 240/308 ni 31/50.

## Las 19 discrepancias

| IDs EST01 | Cantidad | Hallazgo | Severidad y acción propuesta |
|---|---:|---|---|
| 001, 002, 004, 007, 013, 018, 023, 024, 047 | 9 | P1Error posterior a intento y costo medido; no se conservaron respuestas ni motivos específicos, por lo que no se puede atribuir cada rechazo al modelo, estructura, evidencia, magnitud o persistencia. | Alta. Diagnóstico por campo y fase con códigos acotados; no imprimir contenido sensible. Aislar incertidumbre de hechos y distinguir fallos globales de contrato/transporte. |
| 016, 028, 039, 041, 043 | 5 | Entrada sin contenido clínico evaluable; siete criterios sin_info, resultado revisar en lugar de entrada_invalida. No se emitió aviso. | Media. Contrato de admisión/validez semántica general, sin casuística por ID; distinguir nota incompleta de entrada inválida. |
| 026, 030, 033 | 3 | Diagnóstico sin_info pese a fecha exacta a un día del umbral, duración relativa de ocho meses, y fecha exacta en umbral, respectivamente. Contrato del O29 admite sólo precisión año/mes y duración explícita en años completos; P2 usa intervalos conservadores. | Alta. Ampliar representación temporal y validación del calendario; cálculo determinista con referencia fija. No aceptar una fecha inválida ni truncar día cuando altera decisión. |
| 038, 040 | 2 | Edad 62, regla original de embarazo no aplica por edad >50, P2 devolvió candidato. Referencia independiente espera revisar por ausencia de sexo o contradicción. | Alta por impacto de evaluación y caso contradictorio. Diferencia confirmada de criterio respecto al protocolo escrito. Mantener etiquetas originales y métrica; solicitar decisión científica explícita para una política adicional de coherencia previa a candidaturas. No cambiar regla por benchmark. |

P1 rechazó en nueve casos tras llamar Gemini: cuatro campos clínicos potencialmente problemáticos incluyen fechas, unidades de VFG, contradicciones y valores malformados. Estas son hipótesis por contenido, no causas demostradas. La captura de error en p1_service.py transforma excepciones internas en P1Error genérico; el resumen no permite certificar motivos por campo ni reconstruir respuesta. No asumir que el fallo implica alucinación. No reejecutar el benchmark sólo para ocultar errores.

## Prioridad y cierre

1. Observabilidad técnica acotada y aislamiento de fallos por campo.
2. Soporte temporal explícito (día, mes, año, duraciones) y validación estructural de unidades y valores; sin cambiar umbrales del protocolo ni decisiones clínicas.
3. Política de entrada inválida y aclaración explícita de contradicciones de aplicabilidad. Diferenciar benchmark independiente y cumplimiento literal del protocolo.
4. Regresión contra las 30 originales y las 50 independientes, sin editar etiquetas ni ajuste por IDs; una inferencia por ficha, cero falso descarte y literalidad obligatoria.

Auditoría documental concluida; no se cambió motor, prompt, reglas, manifiestos ni datos, no se hizo inferencia pagada ni se certificó privacidad de notas reales. Las nueve causas internas siguen pendientes de diagnóstico específico. Los avances O31 y posteriores requieren su propia evidencia.