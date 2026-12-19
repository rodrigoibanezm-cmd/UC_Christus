# Privacidad local — objetivo 3

## Alcance y decisión técnica
Sólo corpus ficticio EST-01. Python 3.13, biblioteca estándar para redacción y psycopg fijado para integración PostgreSQL. Sin LLM, NER remoto, diccionario de pacientes ni servicios pagados. Para este corpus de sintaxis controlada se eligió una gramática clínica positiva: sólo pasan frases reconocidas con valores tipados; se eliminan campos de contacto y nombres explícitos; cualquier texto libre no reconocido bloquea la nota completa. No es un detector universal de PII ni una solución clínica real. No se afirma anonimato estadístico; edad, sexo, fechas y hechos clínicos pueden ser cuasi-identificadores. Extender a texto libre requeriría otro control local validado y nueva evaluación, no desactivar el bloqueo.

## Contratos
- sanitize(raw): sólo memoria local. Reconoce campos explícitos de nombres, RUT/RUN (sin exigir dígito verificador válido), teléfonos y correos; no transmite caracteres desconocidos ni texto no reconocido. No normaliza Unicode ni reescribe las frases clínicas. No usa etiquetas ni IDs de notas.
- SafeNote: texto depurado, rangos locales de caracteres Unicode (inicio cero, fin exclusivo) y número de campos retirados. evidence(start,end) exige un único rango continuo original; no une dos fragmentos separados por PII. El mapa se conserva sólo en memoria local y no se serializa.
- external_payload(): vuelve a validar la gramática y entrega sólo texto depurado. Sin PAC, MED, tenant, nota original, mapa ni etiquetas. Es un contrato preparatorio, no una llamada al LLM. P1 deberá construir su propio pool acotado desde evidencia segura, no enviar toda la nota por defecto.
- admit(conn,ctx,note,fallback_path): conexión psycopg inactiva con rol runtime de confianza, contexto previamente autenticado y transacción local. Ingreso P3 confirmado antes de procesar; después nota depurada + evento automático nota_persistida + privacidad_validada en una transacción. Bloqueo/error local deja sólo ingreso y evento de privacidad; no hay nota ni DTO autorizado. No se retorna Admission exitosa antes del commit. Repetir solicitud terminal no produce otro DTO. UUID estable por solicitud; no reutilizar para contenido distinto. Reprocesar con solicitud nueva y linaje a definir en P1.
- Si falla DB/commit, no hay despacho. Si existe ingreso y la DB vuelve a estar disponible, se registra error_privacidad en una transacción nueva, salvo que ya exista evento terminal. Se registra incidente local JSONL con UUIDs de contexto, versión, fecha y código fijo, permisos 0600, sin contenido clínico ni detalles de error. Configurar directorio privado local; si también falla, error fijo y bloqueo. Reconciliación/sincronización autorizada de incidentes y recuperación tras caída del proceso quedan pendientes de integración; no se afirma persistencia remota ante indisponibilidad.
- No se cambia el modelo físico ni se crea una segunda ruta de auditoría para mutaciones: se reutiliza start_run, RLS y triggers P3. La aplicación no expone SQL libre, ni el gate sustituye autenticación. El prototipo sólo admite metadatos de códigos sintéticos; la resolución MED a actor es responsabilidad de la integración confiable.

## Pruebas
Desde clon limpio, Python 3.13:
    python -m unittest discover -s tests -p 'test_*.py'

Integración: PostgreSQL 16 efímero con las cinco migraciones, fixtures y tres scripts SQL descritos en MODELO_DATOS.md; credenciales PG* de la base de prueba:
    python -m pip install --no-deps -r requirements.lock
    python -m tests.integration_privacy

La CI prueba 60 notas, comparación exacta con prefijo clínico original, 10 campos de contacto (4 teléfono, 6 correo), casos independientes de RUT, nombres fuera del bloque estándar, texto desconocido, rangos discontinuos y límites. Integración comprueba persistencia de las 60 notas depuradas, P3, bloqueo, reintentos, tenant/actor incorrectos y fallo inducido del journal. Las pruebas no leen etiquetas ni llaman a servicios externos; las comparaciones del corpus usan mensajes fijos para evitar imprimir datos de contacto si falla una prueba. No constituyen CA2/CA3 completos: falta validar el pool P1, payload real de inferencia y avisos finales. No se despliega nada.

## Estado
Validación aprobada el 19-12-2026: [CI 50534744423](https://github.com/rodrigoibanezm-cmd/UC_Christus/actions/runs/50534744423), SHA c393fc77ec06203dc7263738f0456a94a6bf4435. Cuatro pruebas unitarias (incluyen los 60 casos del corpus y variantes independientes) y una prueba de integración con 60 admisiones, 60 reintentos, bloqueos y fallos inducidos; los tres scripts SQL de regresión también pasaron. 60/60 textos clínicos conservados exactamente, 10/10 bloques de contacto retirados, 4 teléfonos y 6 correos; RUT cubierto por casos independientes. Los ocho blobs originales permanecen intactos. Auditoría independiente pendiente. Costo de inferencia de esta etapa: USD 0 (no usa proveedor); no se ha medido costo de infraestructura.
