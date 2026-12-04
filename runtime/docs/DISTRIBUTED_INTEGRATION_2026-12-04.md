# Integración distribuida: primer incremento verificable

Continuación vigente: [router por tarea y dos residentes](GREETING_ROUTING_2026-12-04.md).
Este informe conserva la línea base y el primer despliegue; las políticas de
residencia y selección posteriores están en esa continuación y CURRENT_STATE.

Fecha: 2026-12-04. Fuente vigente: `Karen-assitant/runtime`; `C:/karen` es histórico.
Este incremento implementa componentes y pruebas, pero **no completa toda la fase**.
El usuario autorizó expresamente instalar y activar el proxy de inferencia: ya
está operativo en CT101. Los adaptadores de entorno permanecen preparados sin
credenciales ni instalación. La aceptación previa usó estado/configuración temporales.

## Arquitectura actual y preparada

```mermaid
flowchart LR
    WhatsApp --> Gateway[OpenClaw: autenticación, conversación, tools y cron]
    Ollama[Ollama CPU local: 9B actual]
    Gateway --> Readers[Lectores Python Gmail / iCloud]
    Gateway --> State[(SQLite existente)]
    Gateway --> Proxy[Proxy loopback autenticado]
    Proxy --> Router[Reglas, presupuesto y selección conservadora]
    Router --> Queue[Admisión: una inferencia; prioridades P0 a P4]
    Queue --> Ollama
    Env[Adaptadores de entorno preparados] -. token / CA pendientes .-> PVE[Proxmox principal y nodo de servicios]
    Env -. token / transporte pendientes .-> HA[Home Assistant existente]
    Env -. tablas aditivas .-> State
    PET[PET futuro: cliente del mismo núcleo] -. API y eventos de OpenClaw .-> Gateway
```

Líneas discontinuas: conexión propuesta/preparada, todavía no operativa.
No se creó otro asistente, memoria personal, interfaz Pet ni clúster Proxmox.
El transporte, identidad, herramientas y rutinas productivas siguen siendo los existentes.

## Inventario comprobado por SSH

| Componente | Evidencia real | Límite |
| --- | --- | --- |
| Host Karen | Ryzen 3 3100, 4 núcleos/8 hilos, 32 GB; governor performance | Sin cambio de BIOS, afinidad ni cuotas |
| RAM | Dos DIMM de 16 GB, canales A/B reportados, 2667 MT/s configurados | No se midió ancho de banda efectivo ni modo eléctrico de canales |
| CT101 Karen | Ubuntu, 4 vCPU, 24 GB, swap límite 1 GB, sin swap usado; cpuset 0-3 | Ocho hilos lógicos disponibles en host; cuatro asignados al CT |
| CPU del CT | `cpu.max=max 100000`, cero throttling en muestra | No prueba ausencia de contención bajo carga prolongada |
| Red | CT sigue usando DHCP; dirección vigente coincide con la anterior | Reserva DHCP/DNS persistente pendiente; no se modificó red |
| Servicios Karen | Ollama y karen-assistant activos/habilitados; PID 271 y 277 conservados | No hubo reinicios ni envíos de prueba |
| Lectores/canal | Health real confirma correo/calendario disponibles; WhatsApp linked/running/connected y sin último error | No prueba entrega, lectura humana ni PC apagado |
| Nodo de servicios | Alias SSH existente friday-datacenter accesible; once LXC activos | Diagnóstico desde estación; no equivale a credencial operativa desde Karen |
| Jellyfin | CT100 activo; `systemctl is-active jellyfin` devuelve active | No se probó reproducción ni toda su cadena funcional |
| Otro host | friday-home accesible; tres CT activos | No se asumió miembro de clúster ni se integró automáticamente |
| Home Assistant | Docker en CT101 del nodo de servicios, red host; GET local /api/ devuelve 401 | Servicio responde y exige autenticación; no se consultaron entidades sin token |
| Temperatura Karen | Dos lecturas sysfs: 38 y 38,75 °C; HDD 34 °C | Instantáneas, sin prueba térmica sostenida |
| SSD | Sistema y CT en SSD; root del host con unos 34,6 GB disponibles | No se ejecutó benchmark de escritura sobre datos reales |
| Backups | `pvesm list local --content backup` vacío en Karen; archivos presentes en nodo de servicios | No demuestra inexistencia en otros destinos ni restauración válida |

**Disco degradado:** HDD de 500 GB volvió a aparecer, sin montaje. SMART reporta
19904 sectores reasignados, 13232 pendientes y 13160 no corregibles. El estado
global PASSED no lo hace fiable. No se formateó, reparó, montó ni usó para backups.
La evidencia de discos anterior no debe considerarse inventario actual.

Memoria después de las pruebas: `/api/ps` informa 6737341970 bytes para 9B,
VRAM cero. Cgroup: aproximadamente 8,10 GB anónimos y 11,96 GB de archivos/caché,
20,31 GB en `memory.current`, sin swap. No confundir caché con memoria no recuperable.
Son instantáneas: no se midieron picos por petición ni consumo eléctrico.

## Línea base y aceptación

Entradas sintéticas; sin entrega. `benchmark_server_stack.py` conserva métricas
crudas en [INTEGRATION_BASELINE_2026-12-04.jsonl](INTEGRATION_BASELINE_2026-12-04.jsonl).
Los modelos no se descargan ni se fuerzan fuera de RAM para simular frío.

| Capa y caso | Condición | Tiempo total |
| --- | --- | --- |
| API Ollama 9B, OK | Ausente de /api/ps antes de la petición | 18,909 s; carga 17,672 s |
| API Ollama 9B, OK | Dos repeticiones residentes | 0,508 / 0,506 s |
| API Ollama 4B, OK | Ausente de /api/ps antes de la petición | 11,236 s; carga 10,497 s |
| API Ollama 4B, OK | Dos repeticiones residentes | 0,319 / 0,311 s |
| Gateway productivo por CLI, OK | Sesión sintética nueva, sin entrega | 181,359 s; 4285 tokens de entrada |
| Mismo gateway y sesión, OK | Continuación | 5,212 s; 43 tokens nuevos y 4281 reutilizados |
| Proxy temporal, OK | Tres peticiones exactas; cero inferencia | 1,656 / 0,772 / 0,651 ms |
| Proxy temporal, 17+26 | 9B residente; streaming real | 0,697 s; TTFT 317,533 ms; 7,858 tokens/s |
| Gateway embebido aislado con proxy, OK | Dos invocaciones CLI; cero inferencia | 4,303 / 30,580 s; turnos internos 442 / 2913 ms |
| Gateway productivo tras activar, OK | Sesión nueva, misma entrada y CLI sin entrega | 4,171 s; turno interno 2779 ms; cero inferencia |
| Mismo gateway tras activar, OK | Continuación | 1,425 s; turno interno 115 ms; cero inferencia |
| Gateway activado, Buenos días | Sesión nueva, 9B sin prefijo en caché | 184,204 s; 170,076 s de prompt; TTFT 177,109 s |
| Mismo gateway, health de lectores | Herramienta autorizada y dos llamadas al modelo | 27,259 s; respuesta OK |

Últimas filas: [INFERENCE_FINAL_2026-12-04.jsonl](INFERENCE_FINAL_2026-12-04.jsonl).
Las filas embebidas no son comparación del mismo proceso. Las dos últimas sí
repiten la petición al gateway productivo con PID 277 conservado; evidencia en
[INFERENCE_DEPLOYED_2026-12-04.jsonl](INFERENCE_DEPLOYED_2026-12-04.jsonl).
Son dos muestras del caso exacto OK: **no es una medición de WhatsApp** ni demuestra
la misma mejora en conversación general. El arranque CLI aislado introduce variación.

Conclusión medida: el contexto inicial domina el caso del gateway; la generación
de dos tokens no explica 181 segundos. El caso exacto puede resolverse sin modelo.
No se ha demostrado la causa de toda la latencia de WhatsApp ni se han medido
recepción/envío, recuperación de memoria y herramientas por separado.

La muestra es pequeña. `quantiles()` calcula percentiles descriptivos; p95/p99
con estos tamaños no permiten certificar un SLO. Faltan matriz completa de correo,
calendario, HA, memoria, análisis complejo y herramientas, y repeticiones sostenidas.

La comprobación funcional adicional conserva respuesta y tools, pero demuestra
que **la latencia general no está resuelta**: un saludo todavía procesa 4294 tokens
con el 9B. Evidencia: [INFERENCE_FUNCTIONAL_2026-12-04.json](INFERENCE_FUNCTIONAL_2026-12-04.json).
La calidad semántica del saludo no se calificó; existencia de texto no acredita
personalidad global. En peticiones con caché, prompt_eval_count/duration puede
incluir tokens reutilizados: no presentarlo como rendimiento de prefill nuevo.

Los primeros intentos embebidos fallaron por bloqueo de estado compartido y un
EACCES de arranque. Se conservan como diagnóstico privado; el verificador final
usa estado temporal, cwd del servicio y devuelve fallo si algún caso no pasa.
La aceptación final sí completó ambas invocaciones. No se detuvo el gateway.

## Código implementado

- `server_inference.py`: reglas exactas para OK y hora en America/Santo_Domingo;
  saludo 4B optativo y desactivado por defecto; 9B conserva las demás tareas.
  Cola acotada de 32, FIFO por prioridad, timeout de admisión, cancelación de espera,
  circuit breaker por modelo y política conservadora de residencia.
- `server_inference_proxy.py`: API compatible `/api/chat`, descubrimiento de modelos,
  streaming, token obligatorio, bind loopback, cuerpos y respuestas limitados,
  rechazo de NaN/argumentos inválidos y sin rutas para descargar o borrar modelos.
  Preserva identidad, historial y schemas; limita presupuesto al del perfil actual.
- Métricas: UUID por petición del proxy, routing/cola/upstream/envío, TTFT de contenido,
  carga, prefill, generación, tokens/s y llamadas. No registra prompts, correos,
  parámetros de herramientas ni credenciales. **Todavía no hay tracing del canal completo.**
- Manager: una inferencia en el proxy; cgroup y memoria disponible con caché
  inactiva recuperable; 9B residente con margen, optativos cinco minutos.
  No precarga indiscriminada ni descarga modelos. Clientes directos Ollama y el
  modo cognitivo manual del resumen aún pueden saltarse esta coordinación.
- `server_environment.py`: Proxmox REST READ, dos nodos consultados en paralelo,
  identidad persistente configurada, recursos y degradación por fuente. TLS/CA
  obligatorio fuera de loopback; rechaza redirects y limita respuestas.
  SMART, temperaturas y backups no disponibles por API se devuelven desconocidos.
- Índice HA: tablas aditivas en SQLite existente, FTS5 por nombre/alias/área,
  búsqueda top-k, timestamps y frescura; eventos de estado mediante el transporte
  `karen_core2.home` existente. Snapshot tras desconexión y cada minuto para cambios
  de registro. Sin replay garantizado; pueden perderse transiciones en reconexión.
- Propuestas domésticas: solo luz/interruptor, entidad única fresca, servicio
  permitido explícitamente. **No ejecuta acciones**: autorización de producción,
  idempotencia de efectos y confirmaciones aún deben conectarse al workflow existente.
  Cámaras, cerraduras, seguridad, escenas y automatizaciones no reciben permisos.
- Eventos locales acotados con cursor y alertas persistentes con deduplicación y
  cooldown. No se envían notificaciones. El estado numérico debe normalizarse antes
  de generar fingerprints de alertas para evitar cambios por ruido.
- `server_environment_cli.py` / wrapper preparado: `infra`, `home-search`,
  `home-watch`, `events`. **No están instalados ni añadidos a la allowlist del gateway.**

La cola no interrumpe una inferencia ya en ejecución. P0 puede esperar a una tarea
larga iniciada antes; falta coordinación/preempción segura y deadlines por tarea.
No se afirma que el primer manager sea el administrador global solicitado.

## Modelos: selección conservadora y candidatos

Instalados y medidos: Qwen3.5 9B Q4_K_M, archivo 6550825550 bytes; Qwen3.5 4B
Q4_K_M, 3324173934 bytes. Se conserva 9B como modelo de producción. 4B solo
superó el caso OK; no basta para sustituir conversación, herramientas o personalidad.
No hay candidato 0,5–2B instalado ni se autorizaron descargas en este incremento.

| Familia candidata | Evaluación pendiente en este CPU |
| --- | --- |
| Qwen3.5 0.8B / 2B | Español, JSON, latencia y tool calling; primera opción para comparar identidad de familia |
| Gemma3 1B / 4B | Español e instrucciones; no inferir soporte de tools por ser pequeño |
| Llama3.2 1B / 3B | Español, recuperación y herramientas verificadas |
| SmolLM2 1.7B | Español, instrucciones, JSON; no asumir paridad conversacional |
| Phi4-mini 3.8B | Calidad y coste real de razonamiento/tools en CPU |
| Ministral 3 3B / 8B | Calidad, herramientas, RAM y carga frente a Qwen instalado |
| Qwen MoE 35B | Descatalogado para despliegue inmediato: archivo de unos 22 GB, antes de KV/runtime; no prueba ventaja de CPU |

Fuentes oficiales consultadas: [Qwen](https://ollama.com/library/qwen3.5),
[Gemma](https://ollama.com/library/gemma3), [Llama](https://ollama.com/library/llama3.2),
[SmolLM](https://ollama.com/library/smollm2), [Phi](https://ollama.com/library/phi4-mini),
[Ministral](https://ollama.com/library/ministral-3). Las fichas no sustituyen benchmarks locales.
SmolLM3 no pudo verificarse en la página consultada; no se inventó disponibilidad.

Se conserva Ollama: ya usa runner llama.cpp y no se midió ventaja de reemplazarlo.
La comparación directa futura exige mismo GGUF, contexto, hilos, caché y entradas;
[llama-bench oficial](https://github.com/ggml-org/llama.cpp/tree/master/tools/llama-bench)
permite separar prefill/decode. No se instaló otro motor ni se tocó la RTX del PC.

## Activación realizada y recuperación preparada

El AGENTS proporcionado para C:/karen prohíbe despliegues en Proxmox. El usuario
autorizó expresamente la excepción para instalar y activar este paquete concreto.
Instalación aplicada a las 14:56:57 UTC. La excepción no autoriza otros despliegues,
tokens, cambios de infraestructura ni operaciones sensibles del producto.

Revisión inicial sin mutación desde la raíz del repositorio (ya realizada; el
instalador ahora rechazará reinstalar sobre los archivos existentes):

```powershell
python runtime/deploy/server/publish_inference.py
```

Paquete: dos módulos y `karen-inference.service`, hashes SHA256, token generado en
servidor en archivo root 0600, archivos de código root 0644 y respaldo root 0700.
El servicio nuevo limita memoria a 512 MB, tareas a 64 y logging por unidad.
Journald gestiona retención; no se cambió su cuota global ni se certificó rotación.

Comando autorizado y ejecutado; no repetirlo como comprobación:

```powershell
python runtime/deploy/server/publish_inference.py --apply --activate
```

Se verificaron hashes y permisos instalados, unidad nueva activa/habilitada,
PID 1869 y gateway/Ollama con los mismos PID 277/271. Solo cambiaron endpoint,
clave del proveedor y userTimezone a America/Santo_Domingo: comparación del resto
del JSON con el backup idéntica. Cuatro cron activos conservan sus horarios y zona;
WhatsApp sigue vinculado/ejecutándose/conectado, sin último error. Sin entregas.
La unidad del proxy consumía 14389248 bytes y 134166000 ns CPU acumulados en la
instantánea posterior. No son picos ni una medición de CPU de la inferencia.

Rollback preparado: ejecutar `rollback()` del instalador dentro de CT con la ruta
de respaldo devuelta. Comprueba el hash de configuración activa para no sobrescribir
cambios posteriores, restaura el JSON original y deshabilita solo la nueva unidad.
No borra bases ni modelos. El instalador debe estar disponible como herramienta
administrativa o cargarse por la misma ruta SSH revisada; no es herramienta del LLM.
Backup verificado modo 0700; hash de rollback coincide con configuración activa.
Procedimiento concreto desde la raíz del repositorio, solo si se solicita restaurar:

```powershell
Get-Content -Raw runtime/deploy/server/install_inference.py | ssh -T -o BatchMode=yes karen-local pct exec 101 -- python3 - --rollback /var/lib/karen/backups/inference-20261204T145657Z
```

El código restaurador está versionado; no ejecuta shell propuesto por modelos.
La restauración productiva y recepción humana permanecen sin ejecutar.

## Credenciales y conexiones pendientes

1. Proxmox: URL/CA verificadas por nodo, usuario dedicado con PVEAuditor o ACL READ
   equivalentes y token separado con privilege separation. Aprovisionar valores
   `USER@REALM!TOKENID=SECRET` en variables/credenciales systemd, nunca en el JSON.
   No se crearon usuarios, tokens, túneles, reglas de red ni clúster.
2. HA localizado en Docker: falta token de usuario dedicado y transporte seguro
   desde CT Karen. REST local respondió 401; no se transportó ningún token por HTTP
   LAN. Usar HTTPS con CA válida o túnel autenticado que termine en loopback.
3. `infrastructure.example.json` contiene solo dominios inválidos y nombres de
   variables. No pegar tokens en chat, Git o Obsidian. El mirror reutiliza aiohttp
   declarado en requirements-home; **no está instalado en el venv actual**.
4. Persistencia del mirror/monitor, autorización de acciones, salud de discos,
   backups, alertas agrupadas y API de eventos con scopes por cliente: siguientes
   incrementos. El journal actual solo prepara un contrato local para PET.
5. Memoria personal del servidor, RAG selectivo amplio, cancelación de inferencia
   activa, enrutamiento completo por capacidades y GPU opcional siguen pendientes.

## Verificación

522 pruebas finales de runtime correctas en 79,406 s usando Python 3.11 y `PYTHONTZPATH`
temporal dirigido a los datos ya instalados de Python 3.14. La primera corrida
sin esa variable tuvo dos errores de importación por falta de tzdata, no defectos
funcionales demostrados del cambio. La corrida intermedia pasó 516 pruebas;
las dirigidas de catálogo, TLS, protocolo y mirror y cuatro de instalador pasaron.
Rollback exacto y rechazo de edición concurrente se probaron con archivos temporales;
la llamada systemd se simuló. Compileall y diff --check correctos.

Pruebas Linux reales: seis llamadas API directas y dos al gateway productivo sin
entrega; proxy temporal con autenticación, streaming real y gateway embebido aislado.
Pruebas HA/Proxmox del nuevo código: transportes simulados, SQLite temporal; no
presentarlas como integraciones autenticadas reales. Rutinas diarias/cron leídos,
no disparados. PC apagado, recepción humana, restauración integral y voz física
continúan pendientes. No se cambió Pet ni el runtime de escritorio instalado.

Contratos oficiales: [Ollama chat/métricas](https://docs.ollama.com/api/chat),
[HA REST](https://developers.home-assistant.io/docs/api/rest/),
[HA WebSocket](https://developers.home-assistant.io/docs/api/websocket/).
La página API Proxmox no pudo abrirse mediante el navegador de investigación;
los endpoints READ se contrastaron con la instalación y el adaptador existente.
