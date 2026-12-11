# Lecturas paralelas acotadas — 2026-12-11

`server_assistant.collect_sources` consulta CalDAV y Gmail simultáneamente con
dos trabajadores. Cada proveedor conserva su cliente, timeouts, validaciones y
permisos de lectura. Se conserva el orden de fuentes/errores, resultados parciales
y errores redactados. No añade inferencia, modelos, embeddings o tareas periódicas.
Los resúmenes reutilizan esta función; horarios/destinatarios no cambiaron.

Prueba real CT101 sin escrituras: ABBA, secuencial/paralelo/paralelo/secuencial,
dos muestras por condición, ambas fuentes disponibles y cero llamadas LLM:

| Condición | Segundos |
| --- | --- |
| Secuencial | 7,570; 5,310 |
| Paralelo | 5,268; 4,248 |

Medianas 6,440 y 4,758 s. Es una mejora observada de esta lectura, con muestra
pequeña y variación de red; no demuestra una reducción equivalente de latencia de
WhatsApp o inferencia. La prueba de barrera exige solapamiento real de las dos
lecturas; otros contratos cubren fallos individuales/ambos y orden estable.
62 pruebas dirigidas correctas. No se repitió toda la suite después de añadir
estas dos pruebas; la suite inmediatamente anterior pasó 630 (11 omitidas).

Instalación: cambio exclusivo de esa función tras comparar su cuerpo original,
con copia íntegra previa en
`/var/lib/karen/backups/source-reads-20261211T053305Z`. Resto del archivo y ajustes
manuales de inferencia preservados; sin reinicios. Para revertir, sustituir solo
la función por el cuerpo del respaldo tras revisar cambios posteriores.

El proxy sigue CPU (`num_gpu=0`), cuatro hilos predeterminados y un modelo residente
según política existente. No se redujo contexto ni calidad a ciegas. Los archivos
de inferencia desplegados difieren del repositorio y se preservaron en respaldo
privado antes de esta sesión; no se redeplegaron. Sigue pendiente una comparación
general de Ollama/gateway/WhatsApp bajo carga y contextos equivalentes.
