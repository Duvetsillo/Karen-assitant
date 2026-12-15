# Latencia de tareas habituales con Ollama local

El ensayo reproduce seis casos con fuentes e identidades sintéticas. Ejecuta el
proxy del repositorio en un puerto efímero, el índice Obsidian en SQLite
temporal y la ruta explícita `/mindspace/chat`. El lector de agenda recibe
eventos preparados y el selector de correo recibe un ID nuevo y el mismo ID
marcado como visto. OpenClaw y los proveedores de agenda y correo quedan fuera
del recorrido. En Windows se sustituye únicamente la lectura de
`/proc/meminfo` del residente para pasar por el mismo manejador y cola.

Desde `runtime/`, con Ollama iniciado en `127.0.0.1:11434`:

```powershell
python -B qa/benchmark_task_routing.py --repeats 2 > routing-benchmark.jsonl
```

El inventario de Ollama limita las llamadas a Qwen 3.5 2B, 4B y 9B ya
instalados. Para permitir que Ollama use una RTX disponible, añade `--gpu`.
Por defecto, la petición fuerza CPU con cuatro hilos. Cada llamada usa
`keep_alive=0` y temperatura cero. Ejecuta el ensayo con Ollama en reposo
para reducir la interferencia del caché y de otras cargas. Los datos y las
credenciales ficticias viven dentro del proceso o del directorio temporal.

## Políticas comparadas

| Variante | Recorrido |
| --- | --- |
| Base | Proxy del checkout `1183ed7` con valores predeterminados, saludo exacto y perfiles rápidos deshabilitados. Para la consulta conversacional de agenda recibe la salida de la fuente sintética directamente en el prompt. |
| Propuesta | Comando exacto, normalización de agenda y deduplicación de correo por reglas. 2B para el saludo de prueba, 4B para la nota con su evidencia y primer intento de razonamiento. El residente usa su ruta explícita 4B. |
| Referencia 4B | Mismo recorrido base con `KAREN_ONLY_4B=1` dentro del ensayo. Permite medir el costo de redactar la agenda con un modelo disponible. |

El criterio de razonamiento exige elegir B+C, indicar peso 9 y valor 19,
y comparar con A+D, que vale 16. Una respuesta completa que incumpla el
criterio habilita un único intento 9B. Este ensayo usa `think=false` en
los seis casos. Si falta el modelo, queda registrado
como `no_probado`. La prueba registra también agenda vacía, caída de agenda,
ausencia de correo, ausencia de nota, caída del índice y comando exacto.

Los tiempos del archivo JSONL están en ms. `total_ms` mide el recorrido local
completo del proxy, o la función local en los casos por reglas. Excluye
OpenClaw, red de proveedor, entrega y el arranque del arnés. `queue_ms` mide
la admisión en la cola del proxy. `load_ms`, `prompt_ms` y `generation_ms`
vienen de Ollama. `prompt_tokens` es el conteo reportado del contexto de
entrada y `context` guarda la ventana configurada y caracteres enviados por
llamada. Los casos sin inferencia ni telemetría usan campos vacíos.

## Medición del 15 de diciembre de 2026

Dos pasadas en Ryzen 5 5500, Ollama 0.40.22, cuatro hilos por petición. El
catálogo local tenía 2B y 4B. El 9B faltaba, así que el proxy informó
`model_unavailable` con cero llamadas de inferencia. Durante la medición se
observó otro modelo residente en GPU en el mismo Ollama. La RTX 2060 quedó
fuera de las peticiones del ensayo. El [JSONL](evidence/routing-benchmark-20261215.jsonl)
contiene las muestras y sus respuestas sintéticas.

Tiempo total mediano por caso. Entre paréntesis van las llamadas de inferencia
y los tokens de entrada reportados por Ollama.

| Caso | Base | Propuesta |
| --- | --- | --- |
| Saludo | Regla (0, 0), 3,46 ms, correcto | 2B (1, 55), 6,42 s, correcto |
| Agenda | 9B ausente (0, 0), 92,19 ms hasta error | Regla (0, 0), 0,167 ms, correcta |
| Correo nuevo y repetido | Regla (0, 0), 0,025 ms, correcto | Regla (0, 0), 0,023 ms, correcto |
| Nota con fuente | 9B ausente (0, 0), 9,07 ms hasta error | 4B (1, 258), 14,13 s, correcta |
| Consulta explícita a Aqua | 4B (1, 93), 12,58 s | 4B (1, 93), 11,93 s |
| Razonamiento | 9B ausente (0, 0), 3,27 ms hasta error | 4B (1, 136), 24,94 s, falló. 9B ausente, escalada sin inferencia. |

Aqua acertó el nombre y dijo que carecía de acceso a la agenda en ambas
variantes. También atribuyó acceso a documentos públicos y recuerdos que
la identidad sintética no otorgaba. La revisión de la respuesta fue parcial
aunque el criterio automático de nombre y agenda pasó. Los controles
deterministas de ausencia, fallo de fuente y comando exacto pasaron sin
inferencias. De 56 contratos existentes ejecutados, 55 pasaron y
`test_persistent_pending_only_explicit_completion` falló porque el resumen
omitió la confirmación pendiente.

Medianas de referencia 4B para agenda y de la política propuesta, en ms:

| Recorrido | Cola | Carga | Entrada | Generación |
| --- | ---: | ---: | ---: | ---: |
| Agenda, referencia 4B | 0,021 | 7.762,736 | 1.533,225 | 3.106,465 |
| Saludo 2B | 0,035 | 4.503,715 | 962,807 | 813,475 |
| Nota 4B | 0,025 | 6.352,933 | 4.657,048 | 3.092,512 |
| Residente 4B | 0,000 | 5.972,050 | 1.859,901 | 4.083,180 |
| Razonamiento 4B | 0,019 | 5.968,588 | 2.654,714 | 16.186,212 |

El ensayo respalda una comparación local en CPU. La configuración activa de
CT101, el tiempo real de sus fuentes y el funcionamiento con la PC principal
apagada requieren una prueba en ese host.

## Cambio recomendado

Añadir una ruta reversible para consultas explícitas de solo lectura de la
agenda. La ruta devuelve los eventos normalizados y distingue una agenda
vacía de una fuente caída o parcial. Una bandera permite volver al recorrido
actual. La recomendación se limita a este caso y el arnés no instala la ruta.
En el ensayo tardó 0,167 ms, frente a 12,51 s de la referencia 4B. El modelo
conservó la hora, pero cambió «Ensayo Mirlo» por «un ensayo con Mirlo». Por
reglas se conservó el título exacto en ambas pasadas.

## Ruta de agenda preparada

`plugins.entries.karen-calendar-approval.config.directAgendaRead` es una
bandera booleana apagada por defecto. En OpenClaw con el hook
[`before_dispatch`](https://docs.openclaw.ai/plugins/hooks/messages), la
ruta reconoce «¿qué tengo hoy?» y «¿qué tengo mañana?» como consultas
completas en el chat privado autorizado de Karen. Conserva la política
vigente de propietarios. Las peticiones mixtas, citadas o de escritura
continúan por el recorrido habitual.

El hook llama una vez a `karen-read agenda-read` con `today` o `tomorrow`
y devuelve el texto del lector sin inferencia. La lectura usa iCloud en
modo de solo lectura. La fecha y horas se calculan en
`America/Santo_Domingo`. Los títulos conservan su texto después del
filtro de secretos existente. La respuesta distingue agenda vacía, agenda
parcial y fuente caída.

Verificación local con fixtures desde `runtime/`:

```powershell
python -B -m unittest qa.test_server_assistant qa.test_calendar_guardian qa.test_calendar_create
node --test qa/test_openclaw_agenda.mjs qa/test_openclaw_residents.mjs
```

El cambio queda sin desplegar. La entrega por el Gateway instalado y la
consulta a iCloud real están pendientes de aceptación en servidor.
