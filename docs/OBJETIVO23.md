# Objetivo 23 — diagnóstico local de anonimización mediante GLiNER2

## Decisión y alcance

Separar la privacidad de la interpretación clínica; probar un detector especializado antes de considerar un LLM externo. Experimento aislado, únicamente sintético, sin integrar el detector en P1, sin cambiar P2/P3, sin clasificación ni despliegue. La salida del benchmark son métricas, no notas redactadas ni decisiones clínicas.

- [GLiNER2-PII multilingüe](https://huggingface.co/fastino/gliner2-privacy-filter-PII-multi/tree/bb79244e189b0b5ae62b0abe00922b5931800864), Apache 2.0, pesos safetensors 1,23 GB y tokenizer local; revisión bb79244e189b0b5ae62b0abe00922b5931800864, cinco hashes en `evaluation/objective23/model.sha256`. La ficha publica recall médico de 0,686 en SPY; no es evidencia de privacidad suficiente, ni evaluación específica de Chile.
- GLiNER2 2.2.0, PyTorch CPU 2.9.1, Transformers 4.57.6 elegido por compatibilidad de entorno; lock de dependencias transitivas y hashes de wheels Linux x86_64/Python 3.12. El checkpoint fue guardado con Transformers 5.8; carga efectiva pendiente. No se instala ninguna API ni se utiliza un proveedor de inferencia.
- Schema de entidades definido por categoría de PII, no por las palabras de las notas. Incluye etiquetas documentadas y tres categorías clínicas/contextuales de extrapolación (medical_record_number, patient_identifier, organization). Umbral 0,5 fijado antes de inferencia, no ajustado con etiquetas. No se eliminan fechas clínicas genéricas ni se consideran automáticamente seguras todas las fechas.
- Una nota primero; luego 40 si el usuario autoriza tras revisar diagnóstico y duración. Job máximo 15 minutos. Descarga y caché de archivos públicos verificados; inferencia sin red mediante namespace Linux, sin acceso a API externa. No se guarda texto ni citas, ni se usa caché de notas.

## Protocolo y aceptación diagnóstica

Cohorte ya conocida de objetivo 13, congelada SHA256 975f37e46adb20a708be84762e648cf3ce0c5b7fa417a26e54efeb7c8beb7f19. 40 notas (30 sensibles, 10 limpias), 90 fragmentos sensibles, 231 fragmentos clínicos. No constituye una nueva cohorte ciega para el proyecto. Sólo el texto entra en el modelo. Se evalúa a posteriori cobertura de caracteres originales mediante la unión de intervalos de detección (literalidad y offsets comprobados), incluyendo cada ocurrencia de cada fragmento anotado. Cualquier parte no cubierta, aunque sea un prefijo no identificatorio, cuenta conservadoramente como residuo. Cualquier solape clínico cuenta como pérdida. Se distinguen completos/parciales/omitidos, notas limpias modificadas y caracteres fuera de anotaciones (no necesariamente falsos positivos). Baseline sin máscara para referencia; comparación histórica con objetivo 13 no equivalente porque aquella política era proyección positiva. Aceptación: todos los secretos anotados completamente cubiertos, ninguna pérdida clínica, ninguna modificación de notas limpias y cero fallos técnicos. Fallo del gate conserva métricas y no habilita salida de texto.

El evaluador no es un control productivo, no genera datos redactados para proveedores y su gate depende de etiquetas experimentales no disponibles en producción. Incluso 90/90 no demuestra anonimato universal; sería necesaria una nueva cohorte independiente, una política de autorización positiva/fail-closed, evaluación de identificadores indirectos, revisión de bases del desafío y autorización antes de cualquier proveedor externo.

## Reproducción

Workflow manual [objective23.yml](../.github/workflows/objective23.yml). Scope `one` por defecto. Entorno Linux/CPU Python 3.12, instalar el lock con pip --no-deps --require-hashes --only-binary=:all:, verificar los cinco archivos según el workflow, y ejecutar `python -m evaluation.objective23.run --model-dir RUTA_LOCAL --scope one --output objective23-results.json` exclusivamente en aislamiento de red. El reporte JSON conserva IDs sintéticos, recuentos, duración, memoria pico y estado; coste de API USD 0, consumo de runner no cuantificado. Los errores técnicos se registran por tipo, sin texto de excepción.

Evidencia previa: seis unitarias de offsets, cobertura y preservación aprobadas; instalación exacta, pip check e import de GLiNER2/PyTorch aprobados localmente; revisión YAML y sintaxis Bash aprobadas. Inferencia real y prueba del workflow pendientes.
