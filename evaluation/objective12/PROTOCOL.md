# Objetivo 12 — evaluación adversarial de privacidad, cohorte declarada independiente

## Congelación previa a ejecución
- Detector, dependencias y evaluador: commit bdb6e930627de9ef3bc4d051181487d93777af8b, sin ajuste.
- Fuente: archivo original `notas_clinicas_sinteticas_40(1).json` entregado por el usuario, reproducido byte a byte en `cases.json`.
- SHA-256: `79d198ce740372e0d165a3c38b121a81bc4be3a40e631f504ecc71b089ba88b9`.
- Autoría ciega e independiente declarada por quien generó el archivo (según comunicación del usuario); no verificable por el ejecutor. No se ha ejecutado el detector contra esta cohorte antes de la congelación.
- Validación previa exclusivamente estructural: 40 IDs únicos y 40 textos distintos; 30 casos con un fragmento sensible anotado, 10 sin fragmentos sensibles; 63 fragmentos clínicos anotados; cada fragmento literal aparece una sola vez y no hay intersección entre anotaciones sensibles y clínicas.
- 30 expectativas `block_or_redact`, 10 `admit`; se preservan las anotaciones y expectativas del autor exactamente. El documento no garantiza que se etiquetara toda posible identidad.

## Evaluación y cierre
Reutilizar sin modificación `evaluation/objective11/run.py --external evaluation/objective12/cases.json`, que registra offsets y verifica literalidad. Informar por separado el grupo `external_declared`: admitidos, bloqueados, fragmentos sensibles retenidos, retirados y bloqueados, evidencia perdida entre admitidos y bloqueos de casos limpios (denominador: 10). El reporte también incluye los 93 casos anteriores como regresión; no sumar cohortes para estimar generalización. Cualquier fuga anotada o eliminación clínica indebida en admisión incumple control crítico; reportar todos los bloqueos limpios sin reclasificarlos. No ajustar detector ni anotaciones durante o después de la ejecución para mejorar el resultado de esta cohorte. No se atribuye independencia demostrada ni anonimización universal. El cierre requiere dictamen externo. LLM real y despliegue bloqueados.
