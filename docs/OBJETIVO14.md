# Objetivo 14 — comprensión semántica local, sin casuística

## Decisión
La cohorte declarada independiente del objetivo 13 mostró 15/40 aciertos y 0/10 candidatos identificados; la proyección léxica confundió seguridad con pérdida de información. Se corrige la responsabilidad: no se mantiene una whitelist de palabras, expresiones, abreviaturas ni variantes clínicas. Se mantiene un contrato positivo **de conceptos, tipos y evidencia**, no de vocabulario. El LLM interpreta lenguaje natural; el software verifica y determina; el médico decide.

El usuario autorizó inferencia real en un runner aislado de GitHub Actions, con pesos descargados y notas ficticias. No se autorizaron proveedor externo, datos reales ni despliegue. Este experimento no sustituye el flujo de persistencia ni certifica P1 operativo.

## Diseño experimental
1. Privacidad local: el modelo identifica semánticamente fragmentos identificatorios en RAW dentro de la frontera aislada. El software exige literalidad, enmascara todas las ocurrencias conservando posiciones; incertidumbre o respuesta inválida bloquean.
2. P1 semántico: el modelo recibe la nota enmascarada y nueve definiciones conceptuales (edad, sexo, tipo y fecha del diagnóstico, HbA1c, VFG, embarazo, uso actual de insulina, participación en otro estudio). Propone hechos tipados y citas exactas o se abstiene. No conoce etiquetas, pacientes, resultados esperados ni reglas de decisión.
3. Certificación experimental: el software valida tipos mediante el contrato P2 existente, reconstruye citas en RAW, exige correspondencia literal única y ausencia de caracteres enmascarados. Una segunda consulta local comprueba contexto, sustento y seguridad de las propuestas; devuelve sólo booleanos. Un rechazo deja el hecho indeterminado; una respuesta inválida del verificador bloquea. No es una prueba independiente de seguridad: es el mismo modelo en otra consulta.
4. P2 congelado calcula siete criterios y resultado. P3/persistencia, interfaces y etiquetas permanecen intactos. La integración de esta alternativa con sus contratos de evidencia y linaje se considera sólo después de medirla. No se modifica el runtime existente ni se afirma haberlo reemplazado.
5. La única salida del experimento es telemetría controlada: estados por criterio, clasificación, conteos, motivos técnicos fijos y tiempo. No contiene notas, citas, prompts, valores identificatorios ni respuestas generadas.

No se ajustarán patrones a casos: los errores se clasifican por concepto y responsabilidad; cualquier cambio posterior del prompt, pesos o contrato se versiona y requiere otra evaluación. Las fechas día-exacto y duraciones relativas no admitidas por el contrato P2 actual pueden perder precisión; se conserva esa limitación para medir el efecto sin alterar P2.

## Prueba
Protocolo y comandos: [evaluation/objective14/PROTOCOL.md](../evaluation/objective14/PROTOCOL.md). Primero prueba de transporte/inferencia real y guardas; después evaluación de las cohortes congeladas, revisión de errores y nueva cohorte verdaderamente ciega antes de integrar. La ausencia de fugas en una muestra no garantiza privacidad universal; el modelo tampoco es árbitro de elegibilidad.

### Primer intento de ejecución
[CI 50865988329](https://github.com/rodrigoibanezm-cmd/UC_Christus/actions/runs/50865988329): congelamiento y cinco pruebas de contrato correctos; descarga del release b10345 terminó HTTP 404. No se ejecutó inferencia. Se corrige únicamente la instalación de llama.cpp mediante compilación de fuente release b6500, sin tocar prompts, datos, evaluación ni P2.
