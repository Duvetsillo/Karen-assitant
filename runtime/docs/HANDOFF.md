# Checkpoint de desarrollo — 2026-11-26

## Modo RTX por orden del propietario · 2026-12-21

La rama `codex/owner-compute-mode` se publicó y desplegó desde el source
verificado en CT101; el checkout principal con cambios de Mindspace quedó intacto.
Inference, relay y assistant están activos; durante CS2 el modo se cambió a
`auto` y Qwen 4B se descargó. Tras cerrar el juego volvió a `gpu`; una
inferencia respondió por la RTX y Ollama reportó todo el modelo en VRAM. Una
inferencia real desde CT101 respondió `RTX lista` con Qwen 3.5 4B; Ollama
reportó 2.990 MiB del modelo en VRAM. Para tareas breves se reutiliza el perfil
ligero de Karen y se omiten tools no necesarias. Ollama evalúa el límite real
de tokens después de compactar el historial; se probó el aviso exacto con
formato y tool schemas. No se reinició Ollama.
CT101 no tiene detector de juegos conectado a este proxy; este cambio de modo
fue manual mediante relay autorizado. Respaldo y límites:
[OWNER_COMPUTE_MODE.md](OWNER_COMPUTE_MODE.md).

## Evolución en servidor · 2026-12-20

Reanudar desde [auditoría](SERVER_AUDIT_2026-12-20.md) y
[plan por fases](SERVER_EVOLUTION.md). La agenda directa quedó publicada en
main, con la bandera ausente en producción. Las ramas de laboratorio de
búsqueda y router se publicaron por separado. Se preservó el trabajo local
de Mindspace. Siguiente paso: identificar un destino independiente apto,
resolver el bloqueo de almacenamiento con el operador y completar el
[ensayo de recuperación](SERVER_RECOVERY.md) antes de cambios persistentes
en CT101.

## Historial Edge completo disponible — 2026-12-13

Usuario autorizó todo el historial disponible; no volver a pedir período.
Backend0.3.0 actualizado: públicoHTTPS filtrado, ventanas reanudables, backoff,
consentimiento ligado al alcance, cuota250000 y progreso reportado sin falsa
completitud. Prueba HTTPS real con visita sintética de80 días, dedupe y exclusiones
correctas; fixture retirado y auditoría conservada.77 Python/28 Node correctos;
API History real y flujoMV3/TLS en perfiles desechables. Ninguna lectura personal.
Edge individual preparado, clave privada propia, todavía SIN permiso/captura
activa en navegador. Falta paso humano de cargar extensión y aceptar History;
no leer bases internas ni eludir permiso. Paquete0.3.0 e instrucciones listos.
No cambios de modelos/horarios/Pet; cambios ajenos de Mindspace preservados.
Detalle, límites, comprobaciones y rollback: [BROWSER_HISTORY.md](BROWSER_HISTORY.md).

## Browser Companion fase2 — 2026-12-13

Backend desplegado en servicios192.168.100.115:19443/browser/digital/, Guardian
UID separado, HTTPS existente y banco Hindsight documental con consentimiento.
Retrospectiva7/30/90/todo por visitas, dedupe y cobertura parcial explícita.
Broker nativo de lectura en Karen192.168.100.41 y plugin main/WhatsApp instalados;
healthok, WhatsApp conectado. Consulta LAN administrativa sintética verificada;
mensaje entrante auténtico todavía pendiente. Resúmenes: sugerencia protegida
opcional, sin nuevo horario ni envío de pruebas. Modelos/proxy/Pet intactos.
69 Python y21 Node correctos; Chromium temporal y HTTPS real con datos sintéticos,
reinicio, Guardian caído, STOP, revocación y borrado Hindsight404 verificados.
Fixture retirado, auditoría conservada. Cero dispositivos/registro personales.
Edge0.2.0 empaquetado, IDestable, NO instalado/activado: autorización explícita
de período/dominios/memoria solicitada y pendiente; no asumirla por silencio.
Snapshots SQLite incorporados al backup existente, servicio de backupsuccess.
Consumo puntual reposo: browser21MiB, Guardian18MiB; no benchmark de historial real.
Pendiente: permiso/aceptación Edge, consulta WhatsApp entrante, conexiones de contexto
cruzado vivas, delegación aprobada, Registry/Life Observatory y móvil reales.
Commits3352fa2/4523d7e y siguiente incremento verificable; sin push.
Ejecución, fuentes, rollback selectivo, rutas de backups y siguientes pasos:
[BROWSER_COMPANION_PHASE2.md](BROWSER_COMPANION_PHASE2.md).

## Browser Companion local — 2026-12-13

Extensión MV3 y panel /digital/ aditivos, no instalados en perfiles personales.
Captura manual con alcance revisado antes de consentir, filtros locales/servidor,
HTTPS y claves individuales, cola limitada, dedupe, STOP y eliminación verificados
con Chromium y datos sintéticos. Reinicio del navegador conserva cola y exige
nuevo consentimiento; reinicio del servidor conserva SQLite.28 Python dirigidas,
13 Node y50 regresiones correctas. Servidor medido~32MiB; cero inferencia por visita.
EventBus/Guardian reutilizados localmente; Hindsight solo propuesta revisable.
Life Observatory/Universal Registry no localizados en alcance inspeccionado:
panel acoplable, sin integración productiva simulada. Historial/marcadores reales,
móvil, delegación y WhatsApp pendientes. Sin despliegue/push. Operación, límites,
QA reproducible y reversión: [BROWSER_COMPANION.md](BROWSER_COMPANION.md).

## Observatorio neuronal y MCP de lectura — 2026-12-12

Vista adicional LAN /brain/ con clave del dashboard: recuerdos y relaciones reales,
Canvas2D, búsqueda/procedencia, pulsos por actividad observada, pausa y movimiento
reducido. Obsidian542 documentos/2586 unidades; bancos vacíos sin actividad ficticia.
17 contratos Python,2 de geometría y navegador escritorio/móvil emulado correctos.
MCP /mcp/memory probado con shared temporal; clave revocada, cero clientes externos.
Solo gateway/web actualizados con respaldo; Mindspace/retratos ajenos conservados.
Sin nuevos modelos, inferencia ambiental, ingesta automática o push. Operación,
evidencia, límites y reversión: [NEURAL_OBSERVATORY.md](NEURAL_OBSERVATORY.md).

## Obsidian documental migrado — 2026-12-12

542 notas completas/2586 fragmentos en banco privado obsidian, lectura Karen/admin.
Del índice de554: siete posibles credenciales y cinco vacías excluidas; adjuntos
permanecen en Obsidian con referencias. Checksums542, recuperación5/5, dashboard542,
27 contratos y backup restaurado correctos. Importador deshabilitado y clave revocada;
no sync continuo ni extracción masiva Qwen. Originales/NoteGuardian intactos.
[OBSIDIAN_MIGRATION.md](OBSIDIAN_MIGRATION.md) contiene evidencia y continuidad.

## Hindsight en sombra — 2026-12-12

Hindsight 1.3.2/PostgreSQL pg17/embeddings multilingües CPU activos en nodo de
servicios, dashboard https://192.168.100.115:19443. Retain/recall/reflect reales,
permisos por banco, persistencia y backup restaurado: nueve recuerdos (Karen5/QA4).
Una sección Obsidian revisada, sin modificar vault/NoteGuardian. 22 contratos locales
correctos. API pico1424,4MiB; recall79–118ms, retain110s, reflect174,504s.
Sin reemplazar memoria, ingesta automática, MCP o push. Tras corte, nodos no se
reiniciaron y servicios continuaban activos. Límites, acceso, respaldo, pendientes
y reversión: [HINDSIGHT.md](HINDSIGHT.md). No repetir inferencias para comprobar salud.

## Prioridad servidor, PC y réplica — 2026-12-12

Karen tiene prioridad sobre solicitudes pendientes Aqua/Rebecca, sin interrumpir
respuestas en curso. Releases CT101 b2ca746/30dc732 activos; proxy principal y
Gateway conservados. Tres respuestas reales CPU desde PC; 17 conversaciones iguales
en servidor/réplica, sin duplicar inferencias por UUID. Cliente actual:
http://127.0.0.1:8790/v4, lanzador pet/scripts/start-mindspace-desktop.ps1.
Karen PC: prueba Electron/Gateway/Ollama real, gemma3:1b, 2,52 s; interfaz instalada
física y funcionamiento con PC apagado no comprobados en esta aceptación.
55 pruebas, 53 correctas/dos omitidas Windows; 41 correctas Linux. Navegador 8790:
login, tres historiales y estado de réplica correctos, cero inferencias nuevas.
No se fusionaron memorias nativas ni cambiaron modelos, permisos o integraciones.
Detalle, tiempos, arranque, pendientes y reversión:
[TUNING_20261212.md](mindspace/TUNING_20261212.md) y
[REPLICATION.md](mindspace/REPLICATION.md). Commits locales, sin push.

## Karen local y habitantes Mindspace — 2026-12-11

Pet conectado al Gateway del PC con selección automática y respuesta real; 4B
rechazado por presupuesto actual, gemma3:1b activo. Mindspace Core/Guardian y los
tres perfiles de texto funcionan en CT101, independientes del PC. Leer
[migración y reversión](mindspace/RESIDENTS.md). Servidor web por SSH: 8780/v4;
preview 8784 conservado. Sin push. No migradas voces/herramientas/memorias privadas.

## Cliente PC recuperado — 2026-12-11

Calendario: broker separado instalado, catálogo nativo y lectura iCloud reales;
crear una cita aprobada aún pendiente de aceptación. Ver [CALENDAR_WRITE.md](CALENDAR_WRITE.md).
Agenda/correo paralelos ya instalados: dos trabajadores, medición ABBA sin LLM,
62 pruebas dirigidas. Ver [CPU_SOURCE_READS.md](CPU_SOURCE_READS.md).

Pet 1.10.2 instalado: modo servidor sin preparar modelos del PC, relay SSH
loopback y suscripción chat.startup. Turno sintético real recibido; 259 pruebas,
typecheck/build/paquete y contrato del relay correctos. Operación, límites y
rollback: [DESKTOP_SERVER.md](DESKTOP_SERVER.md). Optimización de inferencia general
sigue pendiente. Mindspace solicitado ahora en 2D.

## Sugerencias y correo proactivo — 2026-12-08

Instalado en CT101: sugerencias según agenda/correos en los cuatro resúmenes y
monitor Gmail cada cinco minutos, 07:00–23:30 Santo Domingo, mismo WhatsApp del
matutino. No reinicios, modelos ni permisos nuevos. Siete tareas anteriores intactas.
Baseline persistente desde activación, dedupe por ID, paginación progresiva y
silencio sin novedades. Solo entregas confirmadas suprimen correos en resúmenes.
Nocturno conserva únicamente importancia de mañana. 73 pruebas locales y 68 Linux
correctas. Preview real: cinco correos y cinco eventos sin fallos ni envío.
Primera revisión nativa 19:35: ok, cero novedades y cero mensajes enviados.
Recepción humana de primera alerta nueva pendiente. Operación, rollback y respaldo:
[DAILY_INTELLIGENCE.md](DAILY_INTELLIGENCE.md).

## Memoria conversacional — 2026-12-08

P0 reparado por el ajuste previo `tools.toolSearch=false`, ahora verificado en
conversación real. Causa: catálogo compacto ocultaba memory_search al ejecutor;
el modelo llamaba directamente al nombre oculto. No era ausencia del recuerdo.
P1 instalado en memory-core: recuperación local antes de inferencia mediante
herramienta nativa, autoridad efectiva e identidad de sesión/canal/cuenta;
sin base paralela ni falsificación de senderIsOwner.

WhatsApp real: 5.569 s, Qwen3.5 2B y archivo correcto; recuperación 558 ms,
turno completo 215,967 s, envío 291 ms. El sender permaneció no propietario.
La latencia general sigue pendiente. Cinco pruebas Node pasan. Estado y
respaldos: [reparación de memoria](CONVERSATIONAL_MEMORY_REPAIR_2026-12-08.md).
Segunda conversación recupera cuatro hilos desde MEMORY.md en 47,009 s;
consulta inexistente devuelve cero recuerdos en 31,554 s; saludo 122 ms y
cero tokens de modelo. Recuperación automática persiste tras reiniciar gateway.
No redesplegar los archivos antiguos de inferencia del repositorio sobre los
parches manuales del servidor sin conservar primero sus diferencias.

## Saludo WhatsApp y nombre — 2026-12-06

Corregido USER.md privado del servidor: nombre preferido Dayver. No se publica
el perfil personal en Git. Respaldo privado dayver-greeting-20261206-233530.
El saludo de 23:23 tardó 291,047 s de extremo a extremo: 287,159 s en proxy,
280,100 s de prefill, 11.124 tokens y 55 mensajes. Envío WhatsApp 360 ms.
La cabecera directa `[WhatsApp +numero +1m fecha GMT-4] +numero: Hola` no se
reconocía. Parser acotado ahora exige número coincidente en cabecera/cuerpo;
citas, grupos, cabeceras desconocidas y solicitudes mixtas no toman el atajo.
22 pruebas de inferencia OK. Proxy real con formato WhatsApp e historial largo
sintéticos: 0,0049 s, cero tokens de modelo. No es medición WhatsApp de extremo
a extremo; siguiente saludo humano pendiente. Solo 4B conservado y canal healthy.
Preguntas generales aún pueden necesitar prefill largo: este cambio resuelve
la ruta de saludos, no acredita una mejora general de latencia.


## Recuperación WhatsApp — 2026-12-06, 23:22 -04:00

Canal vinculado pero detenido con desconexión terminal 405. Doce intentos
fallaron entre 01:55 y 02:00; el monitor omitía reinicios. El matutino de
07:00 ejecutó correctamente su comando, pero la entrega quedó `not-delivered`
por `No active WhatsApp Web listener`. Incidente anterior al cambio solo 4B.
Recuperación mediante RPC existente `channels.start` para whatsapp/default:
`linked/running/connected=true`, `healthy`, `ready`, sin último error.
Sin reinicio de procesos, QR, modificación de credenciales o envíos de prueba.
Los cinco cron existentes siguen habilitados; matutino siguiente 2026-12-07
07:00 America/Santo_Domingo. Recepción humana y ejecución futura pendientes.
No se afirma causa definitiva del 405: las consultas actuales de versiones
Baileys/Web devolvieron revisiones diferentes; el canal reconectó sin parche.


## Política temporal solo 4B — 2026-12-06

Solicitud del usuario aplicada en CT101: `KAREN_ONLY_4B=1` en
`/etc/karen-inference.env`. Todas las decisiones de inferencia, incluidas
herramientas, continuación y fallbacks, usan `qwen3.5:4b`; las respuestas
deterministas siguen sin modelo. 2B y 9B conservados en disco. Para revertir,
poner la variable a `0` y reiniciar solo `karen-inference` cuando esté libre.
Respaldo: `/var/lib/karen/backups/only-4b-20261206-231721`.
21 pruebas de inferencia correctas. Petición real dirigida a 9B respondió con
4B, `listo`, en 10,716 s; `/api/ps` confirmó solo 4B residente. Calidad general de herramientas en 4B
pendiente; esta política expresa la preferencia del usuario, no una promoción
basada en equivalencia de calidad. Gateway, permisos y Ollama sin reinicio.


## Obsidian aprobado activo — 2026-12-06

Lectura existente y creación aprobada en Karen Inbox enlazadas al servidor.
NoteGuardian separado y plugin `obsidian_note_propose` en gateway vivo. Autoaprobación
y escritura directa de Karen bloqueadas. Sync real en ambos sentidos e índice vivo
comprobados; 587 pruebas Windows OK (siete omitidas), 34 contratos Linux OK.
Cinco PID existentes conservados. Commit funcional `2de0de6`, operación/respaldo
en [OBSIDIAN_WRITE](mindspace/OBSIDIAN_WRITE.md). No desplegar de nuevo sobre las
rutas existentes con el instalador inicial. El resto de Mindspace sigue pendiente.

## Project MINDSPACE — 2026-12-06

Continuar desde [PROJECT_STATE](mindspace/PROJECT_STATE.md), no rehacer inventario.
Paquete aditivo `mindspace/`, Guardian independiente, persistencia, bus acotado y
cliente 2D. Puente Karen de texto limitado con inferencia real; Aqua/Rebecca
servidor pendientes, fuentes vigentes localizadas. Sin herramientas/autonomía.
No instalado. Aislamiento efectivo, memoria operativa, voces y 3D pendientes.
Conservar cambio ajeno previo en `deploy/server/install_inference.py` y JSONL
anteriores; no incluirlos en este incremento. Estado anterior de Karen debajo.

## Inferencia y vault del servidor — 2026-12-05

Proxy desplegado con respaldo, sin reiniciar gateway/Ollama. Incidente WhatsApp
medido: 499,662 s; timeout/reintento y prefill de contexto largo. Router sin LLM
clasificador: exactos inmediatos; 2B social, 4B texto/memoria, 9B análisis/tools.
2B no promovido para hechos: falló RAM. Perfiles conservan personalidad completa;
contexto por tarea, cuatro hilos y retención finita. No prometer tiempos fríos.

Syncthing existente revalidado; se conservan los dos shares Windows/iPhone. Nueva
réplica Receive Only en CT101, usuario separado y lectura efectiva de Karen.
520 Markdown, 488 notas seguras indexadas; cero pendientes/errores de sync.
FTS5 incremental, metadatos, encabezados, enlaces y citas; sin embeddings ni
escritura en notas. Prueba gateway con réplica pausada correcta y restaurada.

553 pruebas completas y 30 dirigidas posteriores OK. Saludo 1,410 s; aritmética
1,362 s; charla 28,589 s fría/14,618 s con caché; análisis 67,139 s; RAG 73–98,485 s.
WhatsApp posterior y PC físicamente apagado pendientes. Gmail/iCloud health OK;
cinco cron Santo Domingo conservados. Infra HA/Proxmox de Karen sin configurar.
Informe y evidencia: [INFERENCE_OBSIDIAN_2026-12-05.md](INFERENCE_OBSIDIAN_2026-12-05.md).
Reanudar por límites de prefill y aceptación real del canal, no reinstalar ni
repetir descubrimiento. Preservar modificaciones ajenas que ya existían al inicio.

## P2 Obsidian/Syncthing — 2026-12-04, detenido en descubrimiento

Nueva solicitud separada de P0/P1: lectura de vault completo y escritura solo
en carpeta dedicada, dos carpetas Syncthing y protección del SO. Windows ya tiene
Syncthing 2.1.7 en ejecución, API local 127.0.0.1:8384 y cero carpetas. Karen CT101
es Ubuntu 24.04; no tiene Syncthing. Candidato APT 1.27.2~ds4-1ubuntu0.24.04.3.
No se detectó otra instancia activa reutilizable en los catorce CT inspeccionados.

Bloqueo contractual: documentación oficial actual y 1.27.2 declara el anidamiento
no soportado. El usuario pidió detenerse en ese caso. No instalar/configurar ni
improvisar alternativa. Receive Only sí está soportado y no revierte automáticamente
todo cambio local en cada escaneo. Ruta/árbol del vault en bitácora privada.

No hay backup, carpetas nuevas, permisos/ignore/versioning, watchdog ni pruebas
de sincronización. Nombre propuesto Inbox/, sin crear y pendiente de confirmar.
Continuar solo tras revisar el requisito; backup completo antes de instalar.
Modelos, scheduler, discos y runtime conservados. Informe:
[OBSIDIAN_SYNCTHING_DISCOVERY_2026-12-04.md](OBSIDIAN_SYNCTHING_DISCOVERY_2026-12-04.md).

## Router por exigencia y dos residentes — 2026-12-04

Usuario autorizó reiniciar Ollama cuando estuviera libre y pidió intercalar según
la tarea. Política activa: sin LLM para exactos; 4B para perfiles acotados de saludo,
social, resumen de texto aportado, reformulación, traducción y explicación breve;
9B para tools, diagnóstico, planificación, contexto largo/ambiguo y fallback.
Reglas sin clasificador LLM, una inferencia por proxy, dos modelos residentes.

532 pruebas correctas (81,350 s), 20 dirigidas posteriores correctas. Seis perfiles
reales pasaron antes de promover; evaluación operativa deshabilitada. Saludo real
43,00 s frío / 5,52 y 8,03 s continuación. Tool health real 68,72 s en esa secuencia:
no declarar mejora global ni de WhatsApp. Ambos residentes, unos 12,66 GB disponibles,
swap sin incremento (4096 bytes antes/después). Gateway conserva PID 277.

La primera activación reveló un fallo de scope: el proxy medía su propio límite
512 MB. Corregido a cgroup Ollama con prueba temporal y selección real. Ollama se
reinició una vez (PID 2275); los ajustes posteriores reiniciaron solo el proxy.
Los perfiles conservan completos los cuatro archivos y todo el contexto admitido;
no dejan ejecutar tool_calls del pequeño y escalan una vez si falla validación.

Ver [GREETING_ROUTING_2026-12-04.md](GREETING_ROUTING_2026-12-04.md) y su evidencia.
La prueba conjunta inicial de tool no pasó; la final hizo health real con 9B en
29,88 s y traducción 4B en 5,84 s. Resumen escaló al 9B al rechazarse/fallar el
pequeño (74,98 s), correctamente según contrato. El verificador inicialmente
prohibía ese fallback; evidencia y reanálisis explícitos en el informe.
No repetir instalación: el helper compara versiones/hash
y backups. Sigue pendiente correlación integral de canal, calidad amplia, HA/nodos
autenticados, cancelación/preempción global y aceptación física PC apagado.

## Integración distribuida — 2026-12-04, proxy instalado

Primer incremento de la directiva nueva en `server_inference*.py` y
`server_environment*.py`. Inventario SSH real: Karen CT101 4 vCPU/24 GB, dos DIMM
2667 MT/s, governor performance; nodo de servicios accesible, Jellyfin activo y
Home Assistant localizado en Docker del CT101 antiguo, API local 401 sin token.
HDD reaparecido con degradación SMART grave; no usarlo para backups.

Línea base sintética sin entrega: gateway 181,359 s en sesión nueva y 5,212 s
en continuación; API 9B caliente 0,506–0,508 s. Proxy temporal OK sin inferencia
en 0,651–1,656 ms; streaming matemático real correcto. Gateway embebido aislado
4,303/30,580 s: no equivale a WhatsApp ni a optimización productiva certificada.

522 pruebas generales finales correctas (79,406 s); pruebas dirigidas y revisión
remota sin mutación correctas. Instalador con hashes, secreto generado en servidor,
respaldo privado y rollback que rechaza cambios concurrentes. El usuario autorizó
la excepción: proxy instalado/activo/habilitado, hashes y permisos verificados.
Gateway productivo OK bajó de 181,359 a 4,171 s nuevo y de 5,212 a 1,425 s en
continuación; cero inferencia. PID gateway/Ollama conservados, otros ajustes JSON
idénticos al backup y WhatsApp conectado sin error. No repetir instalación.
Saludo normal todavía 184,204 s (170,076 s de prompt) y lectura con herramienta
27,259 s. La latencia general permanece abierta; no declarar solucionada por OK.

Continuar en [DISTRIBUTED_INTEGRATION_2026-12-04.md](DISTRIBUTED_INTEGRATION_2026-12-04.md).
Pendientes: token/CA READ por Proxmox y token/transporte
HA; matriz de calidad y latencia, coordinación global, memoria y controles de
acción. Pet intacto. Cron y PID 277/271 del gateway/Ollama conservados.

## Preparación matutina y eficiencia — cierre 2026-12-03

Último incremento funcional: 8012c8e, instalado por hash. Scheduled usa cero
inferencia salvo opción administrativa explícita --cognitive, ausente de los
cuatro cron. 63 pruebas específicas; matutino real en base temporal, sin transporte,
6,011 s, cinco eventos íntegros. Conversación y modelo existentes conservados.

Prueba WhatsApp cancelada por el usuario. Se retiraron sus dos entradas de cola
verificadas antes de recuperar el canal: cero pendientes y ningún dispatch
iniciado observado. Se preservó un lock vacío inválido de 10,19 h sin propietario;
reconexión automática correcta sin reinicio ni cambio de credenciales. WhatsApp
connected y lock JSON con propietario vivo; ambos servicios activos/habilitados.
Próximo matutino 2026-12-04 07:00 America/Santo_Domingo. No reenviar pruebas ni
repetir reparación de locks por este handoff. Recepción humana futura pendiente.
Ver WHATSAPP_READINESS_2026-12-03.md y DAILY_EFFICIENCY_2026-12-03.json.

## Destino servidor y resúmenes diarios — 2026-12-03

Desde hoy el usuario pide trabajar Karen exclusivamente en el servidor salvo
petición expresa. Pet/escritorio no se modificaron. Código base publicado en
8b1c1d8; paquete instalado en CT101 con respaldo privado, cuatro tareas activas
a 07:00, 13:00, 15:00 y 23:30 America/Santo_Domingo, destinatario e ID matutino
conservados. Reaplicación del ajuste de errores mantuvo los cuatro IDs sin duplicar.
No repetir la instalación para comprobarla ni ejecutar scheduled como prueba.

Motor `server_daily.py`: normalización, rangos, cruces, filtros nocturnos, JSON
validado y fallback, contexto en SQLite existente, recibos de entrega y leases.
La revisión del scheduler confirmó que también entrega stderr: los errores del
modo programado ahora quedan en syslog/estado de ejecución, sin texto capturable.
Solo entregas confirmadas suprimen información. Estado prepared ambiguo no se
reenvía automáticamente. No se ejecutó ninguna entrega nueva durante las pruebas.

503 pruebas generales (79,899 s), 62 específicas finales (1,962 s); Linux real
como usuario del servicio: 60 de la revisión anterior. Hashes, permisos 0644/0755,
base 0600, respaldo 0700 y servicios activos/habilitados verificados. Cuatro
previsualizaciones con Gmail/iCloud reales sin transporte: 15,765 s, sin errores;
matutino conserva los cinco eventos de la consulta. Cero filas de ejecuciones
diarias reales al cierre de la aceptación. Evidencia saneada en
DAILY_INSTALLATION_2026-12-03.json; auditoría y operación en DAILY_INTELLIGENCE.md
y SERVER_PARITY_AUDIT_2026-12-03.md.

Pendientes: recepción humana de los cuatro nuevos resúmenes, Windows apagado,
recordatorios/memoria/proyectos del servidor, feedback WhatsApp, relevancia
semántica amplia y prioridad frente a inferencia conversacional. No certificar
paridad integral ni migración de memoria/voz a partir de estos contratos.

## Identidad instalada y verificada — 2026-12-02

El usuario autorizó explícitamente instalar el paquete revisado de cinco archivos,
como excepción al AGENTS para este incremento. Instalación completada con hashes,
permisos y respaldo privado; restauración comprobada en archivos temporales.
Perfil /etc/karen-personality.json root:karen 0640, módulo/adapter y wrapper no
editables por karen. /etc/karen conserva root 0700. La prueba sintética del
adaptador pasó como usuario del servicio; health real confirmó correo/calendario.

Gateway: IDENTITY.md inyectado completo, 2919 caracteres, sin truncamiento;
Ollama/qwen3.5:9b, status ok, 193,728 s, 4310/63 tokens. Sesión sintética nueva,
sin entrega; chat.history confirmó una petición, una respuesta y cero tools.
La latencia CPU permanece alta y no se generaliza calidad semántica.

Ollama y asistente conservan sus PIDs; configuración y especificaciones cron
idénticas. Hay dos tareas habilitadas preexistentes, una sola de resumen; no
modificarlas por asumir duplicación. AGENTS/SOUL del workspace conservados.
Wrapper alineado y publicado en a94a6b9; fuentes de personalidad en 00f0ca9.
Evidencia en PERSONALITY_INSTALLATION_2026-12-02.json. Suite previa 468 OK
corresponde al mismo código Python instalado por hashes; solo cambió el wrapper
de una línea y pasó sh -n y prueba Linux real. No se repitió la suite ni Pet.

Siguiente incremento: memoria del servidor con componentes existentes y pruebas
temporales. No se migraron aún memoria/voz del Pet ni se activó iniciativa
espontánea o Dream Cycle. Recepción matutina real y PC físicamente apagado
continúan pendientes. No repetir esta instalación: el manifest local ya figura
installed-gateway-verified. Respaldo exacto y aceptación privada en Obsidian.

## Identidad: comparación y paquete revisado — 2026-12-02

Continuación publicada en 00f0ca9. Las pruebas reales revelaron preguntas en
modo pasivo y truncamiento; se corrigieron instrucciones, sin ocultar fallos.
Comparación final de un caso ficticio: proactivo una pregunta, 14,529 s;
pasivo una frase sin preguntas, 31,261 s; ambos stop. Calidad semántica general
pendiente. Evidencia en PERSONALITY_COMPARISON_2026-12-02.json.
Regresión final: 468 pruebas correctas en 77,645 s, Python 3.11 y datos horarios
existentes mediante PYTHONTZPATH temporal; focalizadas 11/3/25 correctas.

Paquete local revisado: runtime/.private/cognitive-phase1-release-20261202-r2,
cinco archivos, hashes y copias previas. Perfil propuesto separado en
/etc/karen-personality.json, root:karen 0640; /etc/karen es root 0700 y no debe
abrirse. Adaptador instalado coincide con su predecesor comprobado. Candidato
importado en memoria en Linux con prueba sintética, sin instalación.

Siguiente paso: obtener excepción explícita a «sin […] despliegues en Proxmox»
de runtime/AGENTS.md antes de instalar. Plan concreto, reversión y límites en
PERSONALITY_INSTALL_REVIEW.md. No hay autorización nueva registrada aquí.
No se reiniciaron servicios ni cambiaron cron, permisos, conexiones o Pet.

## Evolución cognitiva — 2026-12-02

Nueva directiva: servidor prioritario y PC opcional. Auditoría inicial y primer
incremento de fase 1 en COGNITIVE_EVOLUTION.md; no usar la numeración histórica
para declarar cerradas las once fases nuevas. Repositorio canónico conservado.
Perfil existente ampliado con 14 parámetros, validación, CLI y exportación de
identidad; consumidor común para runtime y resumen sobrio del servidor. Ajustes
anteriores prevalecen. Perfil inválido conserva los recuentos del resumen.

Aceptación final directa con Qwen del servidor y datos ficticios: 32,399 s,
708 tokens de entrada, 27 de salida, finalización stop y pregunta pertinente.
No hubo herramientas, entrega de mensajes ni inferencia del PC. El bootstrap
activo y el adaptador instalado no se cambiaron. Instalación y comparación de
comportamiento entre perfiles pendientes; no hay autonomía espontánea nueva.
Memoria y voz siguen sin migrarse. Continuar con instalación revisada de fase 1
antes de fase 2; preservar la rutina matutina única. Las nuevas pruebas usan
perfiles temporales. Regresión final: 464 pruebas correctas en 79,695 s sobre
Python 3.11 con PYTHONTZPATH temporal hacia los datos horarios ya instalados;
10 pruebas de personalidad y 25 del adaptador también correctas. Implementación
publicada en d2d4715. Sin cambios de Pet, no se repite su compilación.

## Latencia de WhatsApp — 2026-12-02

Identificado coste de contexto en CPU: una petición real invirtió 201.774 s en
5022 tokens de entrada y 2.752 s en generar 13. Aplicado `params.keep_alive=-1`
al modelo del gateway, con respaldo privado, validación y recarga en caliente.
Misma sesión sintética sin entrega: primer saludo 157.252 s; continuación
7.477 s con 3562 tokens de caché. No se cambiaron modelo ni permisos ni se
reiniciaron servicios. Primera carga y cambios de contexto siguen siendo lentos;
entrega y latencia real desde WhatsApp pendientes. Ver SERVER_ASSISTANT.md.

## Privacidad del servidor — 2026-12-02

Continuación: auditor manual `deploy/server/audit_dependencies.py` instalado y
ejecutado en ambos proyectos npm activos, sin avisos. Siete pruebas focalizadas
correctas; no instala paquetes ni se añadió a herramientas/cron. Arranque
automático del contenedor/servicios habilitado y tarea antigua del PC desactivada.
Solo existe evidencia de runner sin entrega; recepción real y apagado físico
siguen pendientes. Ver sección de mantenimiento en el informe de privacidad.

Revisión aplicada: cuentas privadas fuera del código, redacción de secretos,
redirecciones/proxies bloqueados en lectores y Ollama solo loopback. Node y
dependencias corregidos; auditorías activas sin avisos. WhatsApp oficial conectado,
fuentes reales disponibles y 452 pruebas correctas. Repositorio público e historial
con datos personales: decisión de visibilidad pendiente; sin reescritura histórica.
Ver SECURITY_REVIEW_2026-12-02.md para evidencia, mantenimiento y límites.

## Karen en servidor — 2026-12-02

Desplegadas lecturas Gmail/iCloud y resumen matutino con modelo local, wrappers
de lectura y servicio sin privilegios. Canal trasladado al servidor y rutina
anterior deshabilitada; destinatario/horario conservados en configuración privada.
Conversación natural con herramienta real y runner del resumen verificados;
prueba del runner sin entrega, política de entrega restaurada después. Servicios
habilitados, gateway reiniciado y fuentes disponibles tras reiniciar. El acceso
del PC abre el TUI del asistente por SSH. No se migraron memoria ni voz del Pet.
Runtime436 pruebas y adaptador15 correctos. Entrega matutina real y PC apagado
físicamente pendientes; latencia de CPU alta en conversación con herramientas.
Operación: SERVER_ASSISTANT.md. Inventario y evidencia personal solo en Obsidian.

## Reposo activo — 2026-11-27 / 1.10.1

Confirmada 1.10.0 instalada por el usuario con sueño a 60 s: interrumpía los clips.
Añadido sleepAfter=0 y pausas menores según actividad. 257 pruebas Pet y QA nativa
76 s (tres clips, sin dormir, cero errores). 1.10.1 instalada, perfil con sueño 0 e
idle15; 78 audios copiados con respaldo y nuevo instalador en el escritorio. Karen
normal abierta, UI instalada confirmó versión y opción. Sin cambios de permisos.
Ver ../../pet/docs/PRESENCE_1_10.md y ACTIVE_IDLE_ACCEPTANCE_2026-11-27.json.
## Experience Update 1.9.0 — entrega 2026-11-26

Pet siempre flotante sin extremidades, Presencia y centro de control, treinta
estados, saludos configurables, cápsula musical, router que reutiliza LocalModels
y contexto Windows optativo con permisos separados. Commits fed51db, ab3bdaf,
9643dbb, dc7d9ca y 5ce2a22 publicados. Paquete 1.9.0 instalado, acceso directo
verificado y proceso normal abierto con qwen3:4b local/manual. No se habilitó voz,
observación, herramientas ni scheduler. 425 runtime, 236 Pet, 26 voz, cuatro legacy,
tres interoperabilidades y aceptación Core temporal correctos. Ver
../../pet/docs/EXPERIENCE_UPDATE.md y JSON de aceptación para medidas y límites;
no declarar voz física, topmost o pantalla completa certificados.

## Destino canónico e interfaz — 2026-11-26

Trabajar y publicar en `C:/Users/Dayve/Documents/GitHub/Karen-assitant`, rama main.
Core está en runtime/ y Pet en pet/. Integraciones `65f9c28` y `8dfa530` publicadas;
se conservaron voz/presets propios de Pet y personal_learning.py del runtime.
425 pruebas Python y tres interoperabilidades reales con datos temporales correctas.
Interfaz: navegación/búsqueda, conversación completa y opciones de inicio/música
organizadas; 210 pruebas Pet, build y QA de diez secciones en dos tamaños correctos.
Ver ../../KAREN_PROGRESS.md y ../../pet/docs/INTERFACE_ACCEPTANCE_2026-11-26.json.
C:/karen y su Pet separado son fuentes históricas, no destinos de nuevas entregas.
La instalación y los datos privados permanecen intactos. Audición/HiDPI físico pendiente.

## Introducciones y chat — 2026-11-26

Pet: nitidez adaptada a pantalla/DPI, ojos de Awakening a 8× en 1080p,
regreso con fotograma de escritorio preparado y saludo sincronizado al reloj de
audio/dispositivo de salida. Despedida nativa de 780 ms con fallback de 1200 ms,
reducción de movimiento y omisión en sesión bloqueada/mascota oculta. Tres formas
de respuesta (Globo/Panel/Cinta), editor multilínea con borrador conservado,
barra reducida y Más opciones; lectura de historial sin desplazamiento forzado.
Se conservan las ocho apariencias y los permisos existentes.

Verificado: 197 pruebas Pet, typecheck, Vite y compilación Electron; 54 secuencias
nativas (6 con audio real local y 48 visuales aceleradas), 58–59 FPS, cero errores.
QA adicional con datos sintéticos: seis variantes de chat, teclado, persistencia,
calidad 8× y cierre ~961 ms. Se reutilizó el helper musical compilado para conservar
abierta la instancia anterior. Aceptación humana de saludo/despedida y monitores
físicos 4K/HiDPI pendiente. No se sustituyó el ejecutable instalado ni se repitieron
las 416 pruebas Python: el Core no cambió funcionalmente. Evidencia y límites en
`desktop-pet/docs/STARTUP_INTROS.md` y `POLISH_ACCEPTANCE_2026-11-26.json`.

Commits Pet publicados: `0cab30c` (implementación) y `f9d0f24` de
aceptación/documentación; rama `codex/karen-core-2`. No se publicó información
musical personal. Conservar `ollama-openclaw.Modelfile` sin agregar a Git.


## Solicitud actual: Music Presence

Comprobación posterior con Spotify Desktop real: GSMTC, clasificación y minirreproductor
correctos, incluida portada y metadatos. Perfil temporal sin historial/comentarios/voz,
sin Core y cero órdenes de reproducción; no se guardaron pistas personales en Git.
Prueba reproducible: `desktop-pet/scripts/music-spotify-live.cjs`. Los controles
de Spotify real y el resto de plataformas continúan sin certificarse. El ejecutable
instalado no se reemplazó. La continuidad tras cuota se gestiona en Codex, fuera del repo.

Pet: `4a0cb43` y `ce01fc0` publicados, puente C#/.NET Framework de Windows con GSMTC por eventos,
clasificador estricto, transporte local autenticado y política de comentarios.
Controles reales play/pause/next/previous comprobados contra una sesión sintética
silenciada de Windows MediaPlayer; esto no certifica Spotify/Apple/YouTube reales.
Python: lector `ContextMemory.music` sobre la base Core existente, sin promover
observaciones a recuerdos confirmados. `music_summary` READ disponible para Plans
y scheduler existente, con receta temporal verificada. 416 pruebas Python y
verificación real de SQLite Node/Python correctas. Pet: 190 pruebas y build completo
correctos. UI/HTTP local real con metadatos de navegador sintéticos pasa controles,
varias sesiones, filtros, historial y borrado. Extensión limitada a cinco sitios,
pairing local en loopback 18796; no instalada en Chrome/Edge del usuario.
Seis comentarios locales pregenerados y copiados fuera de Git; audio reutiliza el
pipeline actual sin TTS para estos clips. Medidas en
`desktop-pet/docs/MUSIC_METRICS_2026-11-26.json`: Electron total 619,90–624,86 MiB,
CPU media/pico 3,024/7,836 %; helper 39,06–40,75 MiB, 0,31 % de un núcleo en reposo.
GPU global compartida 32–38 %, no atribuible al módulo. Ver MUSIC_PRESENCE.md.
Percepción, historial y comentarios apagados por defecto. Sin modelos ni runner nuevo.
Pendiente: cuentas reales de Spotify/Apple/YT, llamadas y juegos/presentaciones
reales, audición humana, escritura periódica Obsidian configurada y pruebas prolongadas.
No se reemplazó el ejecutable instalado ni se cambió el modo real del usuario.

## Solicitud actual: introducciones de inicio

Motor implementado en el repositorio separado `desktop-pet`, rama
`codex/karen-core-2`; incrementos `7f61389` y `47d0109` publicados. Ver
`desktop-pet/docs/STARTUP_INTROS.md` para arquitectura y aceptación.
Se conservan los ocho estilos y el Core Python; no se cambiaron memoria ni voz.
Seis coreografías Pixi, superficie independiente sin foco/clics, guardia Windows,
preferencias persistentes en Apariencia y cinco órdenes deterministas sin Gateway.
40 saludos generados con el perfil local configurado, envolventes RMS de 20 ms;
archivos privados fuera de Git en `.private/startup-greetings` y copia local en
`%APPDATA%/karen-desktop-pet/startup-greetings`. Nunca hay TTS durante la entrada.
179 pruebas Pet y build/typecheck correctos. Matriz nativa de 48 combinaciones y
seis reproducciones a tiempo real; Escape entregado por Playwright, persistencia
tras reinicio, IPC y bloqueo en modo gaming verificados. Pasada final: 54 entradas,
cero errores, con liberación explícita de Pixi antes del cierre normal. FPS reales:
58–59 a 1080p. CPU media/pico 3,996/9,071 %; working sets de toda la instancia QA
305,39–812,44 MiB. GPU global compartida 4–44 %, sin atribución exclusiva al Pet.
Informe: `desktop-pet/docs/STARTUP_INTRO_METRICS_2026-11-26.json`.
No se reemplazó el ejecutable instalado. Faltan aceptación visual/auditiva humana,
Escape físico y juegos, presentaciones y monitores/DPI físicos distintos.
La directiva anterior de Core mantiene sus pendientes independientes.

## Continuidad

Última fase totalmente cerrada: fase 0. Incrementos de fases 1, 2 y 5 implementados;
la directiva completa sigue pendiente. No repetir la auditoría general.

Rama: `codex/personal-ai-upgrade`. Remote: `origin`, karen-classic-core.
Base anterior: `1ced62b`. Reanudación: `95f4ceb`, `0008b35`, `74641fa`,
`53bae0a` y `6df097b`, con 387 pruebas correctas.
Continuación manual: Core `22bb19d`; Pet `5ce738d` en su rama
`codex/karen-core-2`. Python 400 pruebas; Pet 166, typecheck y build correctos.
El usuario autorizó commits, push e inicio de Ollama para pruebas locales.
No comprar créditos, usar APIs de pago, canjear reinicios ni desplegar Proxmox.

Incremento actual cerrado: triggers acotados, condiciones y horas de silencio del
scheduler READ. Core `16464cd`; Pet `0245bbb`. Incluye deduplicación persistente,
cooldown, aplazamiento por recursos desconocidos y conservación de pausas concurrentes.
No se activó el runner ni se crearon tareas reales. Ver AUTOMATION.md.
Próxima tarea: alcances documentales por cliente; después interfaz móvil de metadatos
y productores automáticos de recursos/gaming. Aceptación física de voz pendiente.

## Archivos relevantes y decisiones

- `karen_core2/runtime.py`: fachada, comandos y eventos; conserva clientes existentes.
- `obsidian.py` y `events.py`: código previo sin seguimiento, reutilizado y probado.
  Modificaciones Obsidian: preservar Markdown y prevalidar antes de persistir planes.
- `obsidian_bridge.py`: configuración explícita y adaptadores del registro.
- `event_journal.py`: solo metadatos validados, rotación acotada.
- `models.py`: modo gaming compartido limita nuevas asignaciones GPU.
- `inference_queue.py`: cola acotada y priorizada dentro del router. `models.py`
  cancela streams GPU al entrar en gaming y rechaza presupuestos RAM desconocidos.
- `markdown_edits.py`: propiedades simples YAML, tags y casillas; conserva cuerpo,
  BOM y CRLF. Obsidian añade move/rename/delete/open con permisos y backups.
- `automation.py`: scheduler READ sobre Plans; apagado por defecto. Recetas cifradas,
  intervalos, simulación, historial y recuperación de lecturas tras caída de proceso.
- `automation_policy.py`: predicados permitidos, ventana local o con offset fijo,
  días, modo y métricas. Migración aditiva automation_policy_version=1.
  Eventos del propio trabajo programado se suprimen mientras un plan está en ejecución;
  pueden perderse eventos externos coincidentes. No hay replay ni bus entre procesos.
- `memory.py`: tipos user/autobiographical/prospective, FTS5 y último acceso.
  `memory_retrieval_version=1` es una migración aditiva con triggers para clientes antiguos.
- `cognition.py`: memoria explícita y notas en español sin inferencia innecesaria.
- `memory_portability.py`: preview/apply por hash, promoción explícita por recuerdo,
  procedencia reportada separada y rollback SQLite. Migración memory_import_version=1.
- `api.py` y `core_local_api.py`: schedules/handoffs, solo metadatos con core.read.
  `mobile_server.py` reutiliza esas lecturas con su archivo de tareas correcto.
- Pet: `electron/core-tasks.ts`, `core-store.ts`, `gateway.ts` y shared/local-commands.ts;
  comandos offline `/automatizaciones listar` y `/desarrollo listar`. No reemplaza el
  ejecutable 1.8.1 instalado desde otro checkout.
- `privacy.py`: redacción completa de encabezados Bearer, claves privadas y
  asignaciones de contraseñas en español; pruebas solo con marcadores sintéticos.
- `handoff.py`: solicitudes cifradas en Core SQLite, JSON, hash optimista y datos reportados.
- `.private/obsidian.json`: configuración local no publicada; no reescribir si existe.
- `ollama-openclaw.Modelfile`: archivo previo ajeno a la entrega, conservar sin cambios.

## Pruebas y medidas

Base Python 337/337; Pet 163/163 y typecheck correctos.
Entrega anterior: Python 355/355 en 61,749 s. Reanudación: 387/387 en 67,457 s.
Filesystem/FTS5, handoff, scheduler, restauración, inicio Tk y compatibilidad correctos.
La recuperación del scheduler se probó cerrando abruptamente un proceso hijo
sintético y retomando el mismo plan sin duplicarlo. RAM Windows medida realmente.
`compileall` y `git diff --check` correctos. La apertura de Obsidian usa un launcher
simulado en pruebas; su efecto visual no está certificado. No repetirlo sin necesidad.
Continuación manual: 400 pruebas Python correctas en 71,926 s; validación posterior
dirigida de importación/HTTP tras endurecer entradas malformadas. Pet 166 pruebas,
typecheck y build correctos. `qa/verify_metadata_interop.py`: Python crea SQLite y
Node compilado lo consulta; cero planes ejecutados, archivo de tareas intacto y
payloads privados ausentes. No requiere un Gateway real ni toca bases del usuario.
Aceptación real: `python qa/verify_master_live.py`, con datos sintéticos y vault temporal.
Incremento de políticas: 413 pruebas Python correctas en 74,398 s. Tras los ajustes
finales: 22 pruebas de automatización correctas en 3,154 s. Incluyen RAM real y
conflicto de memoria/cambio externo en vault temporal que disparan planes READ.
Presión GPU y carga CPU se simulan en contratos; no prueban detección de videojuegos.
Pet: 166 pruebas en 8,71 s y build/typecheck correctos. Interoperabilidad Python/Node
con event_topic verificada: sin payloads privados, sin planes y SQLite intacto.
Chat CPU gemma3:1b: primer token 4,086 s; total 4,348 s; cancelación real después
del primer fragmento. `/api/ps` vacío después; sin modelos descargados de Internet.
Mediciones: `MASTER_METRICS_2026-11-26.json`.

GPU real qwen3.5:2b: 22 capas solicitadas; `/api/ps` informó 1.904.339.844 bytes
de VRAM. Cancelación después de cambiar a gaming: 0,007 s; modelo descargado al
terminar y cola liberada. `GAMING_METRICS_2026-11-26.json` y verify_foundations_live.py.
Memoria: un resultado pertinente entre 501 registros sintéticos en 0,005613 s,
incluido un recuerdo fuera de los 200 recientes. `MEMORY_METRICS_2026-11-26.json`.

Vault real: solo carpetas Karen autorizadas; 27 notas indexadas, 33 omitidas por
validación, 0,629 s. No se enviaron documentos reales al modelo.

## Bloqueos y pasos siguientes

Voz física/AEC/barge-in requieren aceptación humana. No grabar al usuario dormido.
Siguen pendientes: control documental remoto con alcances por cliente,
interfaz móvil para los nuevos datos y productores automáticos de recursos/gaming.
La importación revisada, políticas del scheduler y metadatos de
móvil/Pet están implementados. Ver ROADMAP y KNOWN_ISSUES. No crear módulos paralelos.
El scheduler real no tiene tareas creadas y su runner permanece apagado por defecto.

Reanudar: revisar Git y documentos cambiados; ejecutar pruebas dirigidas al cambio;
conservar credenciales privadas; usar vault temporal; actualizar este checkpoint,
CURRENT_STATE y memoria Obsidian antes de agotar contexto. Hacer commit y push
solo de archivos revisados; no incluir `.private/` ni el Modelfile previo.

La continuación de este hilo se ejecutó el 2026-11-26 a las 05:32 America/La_Paz.
La misma automatización se actualizó para las 15:42:55 del 2026-11-26, cinco
minutos después del siguiente reset informado por la app. ID:
`retomar-karen-tras-reinicio-del-l-mite`. Conserva el hilo y las instrucciones.
Como quedan objetivos independientes, sigue activa. Al completar la directiva,
eliminarla con automation_update; no comprar créditos ni canjear reinicios.

## Protocolo estructurado Codex Bridge

`python -m karen_core2 handoff list` lista metadatos. `create --args JSON` acepta
project, description, acceptance y opcionalmente priority/context/files.
`read --args '{"identity":"ID"}'` exporta la tarea JSON y su hash.
`update --args JSON` exige id, expected_hash, status, test_results y blockers.
Los mismos comandos existen como `/handoff` en clásica.

Cada tarea contiene ID, proyecto, descripción, prioridad, contexto, criterios de
aceptación, estado, archivos, resultados, fecha y bloqueos. Estados: pending,
active, needs_validation, complete, blocked. Complete exige resultados reportados;
no certifica evidencia externa ni habilita herramientas. Actualizaciones con hash
obsoleto se rechazan. No hay acceso a sesiones privadas ni ejecución autónoma de código.

## Neural Core — contrato de eventos, 2026-12-04

Implementado feed autenticado loopback `/neural/snapshot?after=N`, buffer de 128
metadatos, época/cursor y pulsos de generación limitados a 4 Hz por petición.
No incluye prompts, respuestas ni argumentos. Telemetría consume Trace existente.
Verificación: 4 pruebas Neural Core y 12 pruebas de inferencia correctas; compilación
Python correcta. Interfaz, instalación LAN y aceptación real todavía pendientes.

## Neural Core instalado — 2026-12-04

Interfaz LAN independiente en http://192.168.100.41:8766/ con Three.js cliente,
SSE real del proxy, métricas sin contenido y reconexión. Servicio enabled; CT
onboot=1. Consulta real gateway 17+26=43 (36,162 s); generación observada en web.
539 pruebas OK; PC/iPhone/iPad emulados, offline/online y reinicio del servicio OK.
Gateway/Ollama conservan PID, WhatsApp conectado y lectores health OK. Memoria,
ciclo completo de tools, HA/nodos sin fuente activa; dispositivos físicos y reinicio
completo pendientes. Contrato, despliegue y evidencia en [NEURAL_CORE.md](NEURAL_CORE.md).

## Neural Core: referencia orgánica — 2026-12-04

Red blanca irregular con nodos interiores y 3351/1209 conexiones PC/móvil;
pulsos rojizos por generación y registro real inferior acotado. Build, tres pruebas
Node y 15 Python dirigidas correctos. Consulta real 1–12, 38 tokens, 15,868 s;
web mostró 14 eventos y destellos. Tres tamaños sin overflow/errores JS.
Desplegado sin reiniciar proxy/gateway/Ollama. Detalles en NEURAL_CORE.md.


## Inteligencia contextual — 2026-12-09

Preparados módulo central, correo interpretado/agrupado, dedupe semántico,
seguimientos persistentes y propuestas concretas de agenda con geografía privada.
85 pruebas locales correctas; WhatsApp real conectado y cron intactos por lectura.
No instalado por prohibición de despliegue de runtime/AGENTS.md. No hay búsquedas
reales de comida ni escritura en calendario. Detalles y límites en
[DAILY_INTELLIGENCE.md](DAILY_INTELLIGENCE.md).


Actualizador contextual específico preparado: preflight real sin escritura
confirma baseline db401de, cuatro fuentes y ocho cron conservados. Siete pruebas
del instalador correctas. Aplicación pendiente de autorización explícita por la
prohibición de despliegue de runtime/AGENTS.md; no se alteró el servidor.


## Contextual instalado en CT101 — 2026-12-09

Autorización explícita del usuario aplicada. Cuatro fuentes y perfil privado
instalados con respaldo mínimo; 80 pruebas de fuentes instaladas correctas como
usuario del servicio. Cuatro previews reales de Gmail/iCloud sin fallos, inferencia
ni transporte. Bytes/permisos verificados; WhatsApp conectado, seis servicios
activos y ocho cron conservados, sin reinicios. Recepción futura, conversación,
escritura de agenda y P2/P3 pendientes. Véase DAILY_INTELLIGENCE.md.


## Cierre viable — 2026-12-10

Contexto integrado e instalado en lecturas conversacionales existentes; rechazos
explícitos persistentes entre días. 93 pruebas locales y 82 instaladas correctas.
Calendario real con contexto OK y WhatsApp conectado; ocho cron conservados.
Gmail rechaza renovación OAuth y necesita revinculación: nueva ruta de correo
verificada por contratos, no por cuenta real. Sin web autorizada ni escritura de
calendario en el perfil; ofertas y acciones no se simulan. Detalles operativos en
DAILY_INTELLIGENCE.md. Geografía y correcciones permanecen privadas.


## Gmail operativo — 2026-12-10

Reautorización readonly completada por usuario; credencial cifrada instalada y
gateway reiniciado para cargarla. Health real correo/calendario OK, dos correos
interpretados y cinco eventos. WhatsApp reconectado; ocho cron conservados.
Bloqueo invalid_grant observado cerrado. Sin envíos de prueba. Evidencia y
restauración intermedia en DAILY_INTELLIGENCE.md.
