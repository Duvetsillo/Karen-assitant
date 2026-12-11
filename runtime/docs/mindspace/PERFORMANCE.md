# Rendimiento — 2026-12-06

Datos reales: [MINDSPACE_ACCEPTANCE_2026-12-06.jsonl](../MINDSPACE_ACCEPTANCE_2026-12-06.jsonl).
Aceptación temporal ejecutada en CT101, con fuentes actuales de Mindspace y proxy
instalado. No se instaló Mindspace, reinició servicio, descargó modelo ni envió
mensaje externo. Los cuatro PID de asistente/proxy/Neural/Ollama se conservaron.

| Capa | Total observado | Primer texto | Condiciones |
| --- | ---: | ---: | --- |
| Ollama directo | 56,097 s | 49,099 s | Primera muestra, modelos sin residentes al auditar; 9B, 802 tokens de entrada, salida 35 tokens, carga 17,653 s |
| Core HTTP → Guardian → proxy → Ollama | 46,764 s | 38,438 s | Segunda muestra, modelo caliente tras la anterior; identidad original, mismo mensaje y presupuesto 64 tokens, salida 43 tokens, 5,179 tokens/s |
| Gateway embedded aislado, exacto OK | 5,664 s | No medido | Estado temporal, channels={}, sin entrega externa. No es tiempo del gateway persistente ni conversación compleja |

No se atribuye la diferencia a optimización. Orden, caché, salida y carga difieren;
una muestra por ruta no determina p50/p95 ni regresión. El límite habitual del
puente es 256 tokens y 120 s; la aceptación utilizó 64 tokens. Su duración interna
no incluye toda la cola del Core: `observed_total_seconds` sí incluye HTTP y espera.

Revalidación después de endurecer cancelación y separación de credenciales:
[MINDSPACE_FINAL_2026-12-06.jsonl](../MINDSPACE_FINAL_2026-12-06.jsonl).
Ollama 49,992 s/TTFT 37,582 s, 64 tokens; Mindspace 47,450 s/TTFT 38,736 s,
45 tokens, 5,190 tokens/s; gateway embedded exacto 4,284 s. Cero modelos residentes
al iniciar esa secuencia, caché de prefijos no controlada y segunda muestra caliente.
La carga del modelo directo tardó 6,096 s. Tampoco es comparación válida para
afirmar mejora. Auditoría completa y cuatro PID originales conservados nuevamente.

La latencia sigue siendo importante: no se promete conversación instantánea.
Los resúmenes existentes mantienen su ruta determinista; no pasan por Mindspace.
No hay inferencia ambiental o de fondo. El cliente 2D consulta estado cada 2 s
solo cuando está visible; actualiza texto persistido como máximo cuatro veces/s.
No usa GPU de Windows ni introduce otra cola global o residencia paralela.

Contratos Linux y validación de unidades, sin inferencia:
[MINDSPACE_LINUX_2026-12-06.jsonl](../MINDSPACE_LINUX_2026-12-06.jsonl).
27 pruebas en 0,841 s; diferencias de duración respecto a Windows no son benchmark
de rendimiento del producto. Las unidades solo pasaron validación estática.

## Matriz pendiente

WhatsApp extremo a extremo, gateway persistente con prompt comparable, tres modelos
en condiciones fría/caliente alternadas, conversaciones grupales y prioridad bajo
carga necesitan mediciones propias. Grupo y tareas autónomas no existen todavía,
por lo que no hay cifras simuladas. Tampoco se midió RSS/CPU de servicios aislados
en una instalación permanente o el funcionamiento con PC físicamente apagado.

Antes de autonomía: comparar mismas entradas/contexto/modelo/orden, registrar
colas y cache hit/miss, p50/p95/TTFT/TPS/RAM/CPU/PSI y aislar carga del servidor.
Reducir/desactivar todo productor secundario ante una regresión de Karen. No
cambiar modelos/hilos/cuotas o descargar modelos para fabricar una mejora.

## Aceptación de residentes — 2026-12-11

Una solicitud sintética por habitante, sin herramientas, Qwen 3.5 4B, CPU cuatro
hilos, contexto 8192, máximo 256 tokens, una inferencia a la vez. Servidor existente;
sin cambiar residencia/modelos de Karen. Mediciones puntuales, no comparativa AB.

| Habitante | Primer texto en Guardian | Duración observada desde PC |
| --- | ---: | ---: |
| Karen | 23,75 s | 27,34 s |
| Aqua | 3,46 s | 8,12 s |
| Rebecca | 9,11 s | 15,99 s |

La duración PC incluye SSH/polling. No se midió TPS ni se atribuyen diferencias a
una optimización: cambian contexto y calentamiento. No se midieron WhatsApp ni
carga concurrente en esta aceptación. PC: presupuesto observado 2,68 GB RAM libre,
unos 4 GB VRAM libre; gestor rechazó 4B y seleccionó gemma3:1b. Pet recibió respuesta
real; no se cronometra ni se promete su velocidad.
