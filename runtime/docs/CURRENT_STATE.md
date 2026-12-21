# Estado comprobado — 2026-11-26

## Modo RTX por orden del propietario · 2026-12-21

Modo propietario actualmente `gpu`, restaurado tras CS2. La prueba de juego
descargó Qwen 4B, y una inferencia real volvió a cargarlo después del juego;
Ollama reportó el modelo completamente en VRAM.
desde Qwen 3.5 4B; Ollama reportó 2.990 MiB en VRAM de 2.990 MiB de modelo.
El perfil ligero existente también se reutiliza en GPU para solicitudes breves,
sin enviar herramientas innecesarias; otras solicitudes conservan sus tools y
fallan con aviso explícito si exceden el contexto.
Los tres servicios activos; Ollama no se reinició. No hay detector de juegos
conectado al proxy. Detalle: [OWNER_COMPUTE_MODE.md](OWNER_COMPUTE_MODE.md).

## Evolución en servidor · 2026-12-20

CT101 verificado con 6 vCPU, 24 GiB de RAM y 4,8 GiB libres en raíz.
Gmail, iCloud y los cuatro cron respondieron según la
[auditoría](SERVER_AUDIT_2026-12-20.md). Proxmox informa el volumen
de datos de Karen sin montar. Diagnóstico nuevo ejecutado desde stdin
en el servidor, sin instalación. La restauración aislada de Browser y
la corrección de seguimiento matutino se verificaron con fixtures.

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

## Mindspace ejecutable en CT101 y Pet local — 2026-12-11

Core/Guardian activos con tres identidades de texto y conversaciones persistentes.
STOP persistente, credenciales distintas y ACL negativas comprobados. Karen Pet
local respondió usando selección automática (gemma3:1b con RAM actual). Detalle y
límites en [RESIDENTS.md](mindspace/RESIDENTS.md). WhatsApp e integraciones conservadas.

## Cliente PC — 2026-12-11

Broker de calendario con propuesta/aprobación exacta instalado; aceptación de
creación real pendiente. Lecturas agenda/correo paralelas acotadas instaladas.
Pruebas y límites: [CALENDAR_WRITE.md](CALENDAR_WRITE.md),
[CPU_SOURCE_READS.md](CPU_SOURCE_READS.md).

Desktop Pet 1.10.2 conectado a CT101 mediante relay SSH local autenticado.
Recepción real de un turno breve verificada. Modo servidor omite gestión de modelos
Windows; no usa su GPU. 259 pruebas y empaquetado correctos. Detalles y límites:
[DESKTOP_SERVER.md](DESKTOP_SERVER.md). No extrapolar el turno de 0,552 s a tareas LLM.

## Sugerencias y avisos Gmail — 2026-12-08

Resúmenes con sugerencias fundamentadas en agenda/correos, sin inferencia.
Monitor nuevo de correo importante cada cinco minutos, 07:00–23:30 Santo Domingo;
mismo destinatario autorizado, siete tareas anteriores conservadas. El baseline
evita avisos sobre correo anterior a activación; dedupe y cursor persisten.
73 pruebas locales y 68 Linux pasan. Gmail/iCloud reales consultados en preview
sin escrituras ni entrega. Primer aviso por llegada nueva aún no certificado.
Primera revisión programada real 19:35: ok, sin novedades y sin envío.
Detalles y límites en [DAILY_INTELLIGENCE.md](DAILY_INTELLIGENCE.md).

## Memoria conversacional — 2026-12-08

memory_search funciona en conversación y WhatsApp. El catálogo compacto de
Tool Search causó el error histórico; su desactivación previa quedó confirmada.
Nuevo hook de memory-core instalado: búsqueda determinista antes de inferencia,
tres fragmentos acotados con fuentes y permisos efectivos, sin embeddings externos.
WhatsApp real respondió 5.569 s, Qwen3.5 2B y fuente correcta; búsqueda 558 ms,
turno completo 215,967 s. Cinco pruebas de contratos correctas; servicios activos.
Segunda conversación: cuatro hilos y MEMORY.md, 47,009 s. Sin resultados:
31,554 s, sin datos inventados sobre la clave. Saludo: 122 ms, cero tokens.
No se alcanzó el objetivo de respuesta menor de 30 s. Ver
[evidencia y límites](CONVERSATIONAL_MEMORY_REPAIR_2026-12-08.md).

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


## Lectura y escritura aprobada de Obsidian — 2026-12-06

Activo NoteGuardian y plugin de propuestas del gateway. Solo Karen Inbox, con
aprobación administrativa exacta, expiración y uso único; sin edición/borrado o
autoaprobación. Misma carpeta Syncthing Send & Receive, ACL Linux e índice existentes.
Dos notas sintéticas idénticas en ambos sentidos; cinco PID previos preservados.
587 pruebas Windows OK (siete omitidas), 34 contratos Linux OK. Scope y límites en
[OBSIDIAN_WRITE](mindspace/OBSIDIAN_WRITE.md). No equivale a desplegar todo Mindspace.

## Project MINDSPACE — 2026-12-06

Incremento aditivo en desarrollo, sin instalación: Core/Guardian/bus/cliente 2D,
persistencia y recuperación; puente opcional de texto Karen probado en CT101.
No constituye paridad de sus herramientas/memoria/voz. Aqua/Rebecca desconectadas,
sin personalidades sustitutas. Servicios originales conservaron PID. No descarga,
envío WhatsApp o prueba física PC apagado. Evidencia, fases y pendientes en
[PROJECT_STATE](mindspace/PROJECT_STATE.md). Mantener estado operativo existente.

## Servidor CPU y Obsidian — 2026-12-05

Desplegados router determinista/perfiles y RAG read-only sobre réplica Syncthing
local de CT101. 2B solo social tras fallo factual; 4B texto y fuentes; 9B análisis
y herramientas. Contextos 4096/8192/16384, cuatro hilos, retención 5/15 minutos.
Saludo y cálculos/siglas conocidos sin inferencia, con preservación de personalidad.

553 pruebas y aceptación real gateway/índice/sync correctas. Réplica offline para
consulta: prueba completa con transporte pausado y restaurado, 98,485 s con citas.
No equivale a apagar Windows. 488 notas, sin escritura de Karen ni embeddings.
Charla fría y RAG siguen superando los objetivos de latencia. WhatsApp sin nueva
medición de entrega. Correo/calendario y cinco cron Santo Domingo conservados;
HA/Proxmox desde Karen no configurados. Detalles, fallos preservados y mediciones
en [informe de inferencia/Obsidian](INFERENCE_OBSIDIAN_2026-12-05.md).

## Intercalación automática activa — 2026-12-04

Dos residentes permitidos: 4B para seis perfiles de texto verificados y 9B para
herramientas, razonamiento/contexto amplio y casos no reconocidos. Sin LLM para
OK/hora exactos. Una inferencia total por el proxy; llamadas directas aún pueden
saltarlo. Identidad y conversación admitida completas; no se truncaron archivos.

532 pruebas, 20 dirigidas posteriores y seis casos reales de perfiles correctos.
Saludo real 43,00 s frío; 5,52/8,03 s continuación. Herramienta 68,72 s en esa
secuencia: latencia general sigue abierta. Aproximadamente 12,66 GB disponibles,
dos modelos en /api/ps y swap sin incremento. Gateway sigue PID 277; Ollama se
reinició con autorización. [Contrato y límites](GREETING_ROUTING_2026-12-04.md).

El modo de evaluación de perfiles está cerrado. HA/nodos siguen preparados sin
credenciales de servicio. Pet y cuatro rutinas conservados; WhatsApp no medido
de extremo a extremo. Las secciones siguientes conservan evidencia anterior.

## Proxy instalado e integración distribuida preparada — 2026-12-04

Código nuevo: proxy de inferencia autenticado loopback, cola P0–P4 de una
inferencia, métricas sin prompts, breaker y residencia conservadora; adaptadores
Proxmox READ, índice HA FTS5, mirror con transporte existente y eventos locales.
Probado con contratos temporales y proxy Linux en memoria. Tras excepción expresa
del usuario, proxy instalado y activado con respaldo privado, token root 0600 y
hashes/permisos verificados. Adaptadores del entorno todavía sin desplegar.

Gateway real: OK 181,359 s nuevo / 5,212 s continuación; contexto inicial de
4285 tokens. API 9B residente cerca de 0,507 s. Proxy exacto sin modelo por debajo
de 2 ms; gateway real después 4,171 s nuevo / 1,425 s continuación, sin modelo.
No se certifica mejora de WhatsApp. 4B instalado, aún sin promoción
de calidad. Saludo normal 9B: 184,204 s; health mediante herramienta: 27,259 s.
La latencia general sigue abierta. No se interpreta OK rápido como mejora global.
No se descargó ningún modelo. Memoria personal y coordinación global
siguen incompletas. Ver [informe y límites](DISTRIBUTED_INTEGRATION_2026-12-04.md).

Nodo antiguo y HA localizados; faltan credenciales de servicio y transporte TLS
o túnel para HA. No hay control doméstico ni nuevas tools disponibles en producción.
HDD 500 GB reaparecido con 19904 reasignados y 13232 pendientes: no fiable.

## Canal disponible y rutinas sin inferencia — 2026-12-03

8012c8e publicado e instalado: los cuatro resúmenes programados no llaman al
modelo por defecto. 63 pruebas específicas; vista matutina real en base temporal,
sin transporte, 6,011 s y cinco eventos completos. --cognitive es optativo.

WhatsApp conectado y sin error tras preservar un lock vacío inválido que bloqueaba
la reconexión. Credenciales, servicios y destinatario conservados. Pruebas
encoladas retiradas al cancelar el usuario; cero pendientes. Matutino habilitado
para 2026-12-04 07:00 America/Santo_Domingo. Recepción futura todavía no confirmada.
Evidencia en WHATSAPP_READINESS_2026-12-03.md y DAILY_EFFICIENCY_2026-12-03.json.

## Inteligencia diaria instalada en servidor — 2026-12-03

Alcance vigente: servidor exclusivamente, salvo petición expresa del usuario.
Cuatro cron activos con contexto compartido: 07:00 original, 13:00, 15:00 y 23:30
America/Santo_Domingo. Se reutilizan gateway/scheduler/WhatsApp, identidad,
lectores Gmail/iCloud y base SQLite; no se modificaron Pet ni Windows.
Código y configuración verificados con hashes, permisos, respaldos privados e
IDs persistentes; otros cron intactos y ambos servicios activos/habilitados.

Renderizado de eventos, rangos y cruces por código; modelo limitado a elegir
candidatos JSON validados. Errores de scheduled sin stdout/stderr reenviable.
503 pruebas generales y 62 específicas finales correctas; aceptación Linux
previa de 60 específicas y cuatro vistas reales sin envío correctas (15,765 s).
No se enviaron mensajes de prueba ni se forzaron ejecuciones diarias reales.
Qwen sintético anterior: 55,030 s; no es una comparación controlada de latencia.

La restauración completa sigue parcial: faltan fuentes de recordatorios,
memoria/proyectos, feedback conversacional, relevancia semántica más amplia y
prioridad real de inferencia; recepción de los nuevos horarios y prueba física
con Windows apagado pendientes. Ver DAILY_INTELLIGENCE.md y su auditoría.

## Identidad activa en servidor — 2026-12-02

Instalación de cinco archivos autorizada directamente por el usuario y verificada.
Perfil compartido proactivo, lectura y permisos como usuario de servicio, resumen
sintético y fuentes reales correctos. Gateway consumió 2919 caracteres de identidad
sin truncamiento y respondió con Qwen local en 193,728 s; 4310/63 tokens, sin
tools ni entrega en la sesión de prueba. No certifica comportamiento general.
Servicios con mismos PIDs, configuración, AGENTS/SOUL y cron conservados; dos
tareas preexistentes habilitadas y una sola de resumen. Wrapper publicado en
a94a6b9. Evidencia en PERSONALITY_INSTALLATION_2026-12-02.json y preparación en
PERSONALITY_INSTALL_REVIEW.md. Memoria y voz del Pet aún permanecen en Windows.

## Comparación de identidad y preparación — 2026-12-02

Código publicado en 00f0ca9: controles más claros de modo pasivo y brevedad;
verificador remoto reproducible sin datos privados. Comparación final real:
proactivo una pregunta y pasivo ninguna, ambos stop; resultados iniciales
fallidos conservados. No certifica calidad semántica general ni autonomía.
468 pruebas correctas en 77,645 s. Paquete de cinco archivos listo fuera de Git;
instalación sujeta a excepción explícita al AGENTS vigente. Servicio activo sin
cambios. Ver PERSONALITY_INSTALL_REVIEW.md.

## Evolución cognitiva — 2026-12-02

Auditoría inicial en COGNITIVE_EVOLUTION.md. Identidad compartida en fuentes:
14 parámetros persistentes, compatibilidad de perfiles previos, exportación CLI
y contexto sobrio del resumen, sin ampliar permisos. Primera respuesta real de
Qwen con prompt final: 32,399 s, caso ficticio y sin entrega. No se desplegó el
código nuevo ni se sustituyó el bootstrap activo. No certifica autonomía,
aprendizaje continuo, voz, visión ni PC físicamente apagado. Instalación y
comparación entre perfiles pendientes; conservar criterios de cierre por fase.
Regresión: 464 pruebas Python correctas en 79,695 s; focalizadas 10 y 25
correctas. Código publicado en d2d4715. Datos horarios existentes reutilizados
solo para el proceso de prueba; sin nuevas dependencias.

## Latencia de WhatsApp — 2026-12-02

Identificado coste de contexto en CPU: una petición real invirtió 201.774 s en
5022 tokens de entrada y 2.752 s en generar 13. Aplicado `params.keep_alive=-1`
al modelo del gateway, con respaldo privado, validación y recarga en caliente.
Misma sesión sintética sin entrega: primer saludo 157.252 s; continuación
7.477 s con 3562 tokens de caché. No se cambiaron modelo ni permisos ni se
reiniciaron servicios. Primera carga y cambios de contexto siguen siendo lentos;
entrega y latencia real desde WhatsApp pendientes. Ver SERVER_ASSISTANT.md.

## Privacidad del servidor — 2026-12-02

Auditor manual de dependencias desplegado y ejecutado sin modificar paquetes:
ambas instalaciones activas correctas, siete pruebas de mantenimiento correctas.
Arranque automático habilitado; no certifica prueba física con el PC apagado.

Aplicada y verificada la revisión en SECURITY_REVIEW_2026-12-02.md: 452 pruebas,
lectores disponibles, WhatsApp oficial conectado y dos auditorías npm sin avisos.
API del modelo aislada en loopback; configuración personal fuera del código.
El historial público conserva datos personales; cambio de visibilidad pendiente.

## Karen en servidor — 2026-12-02

Funciones de lectura de Gmail/iCloud y resumen matutino desplegadas mediante
`server_assistant.py`, Ollama y gateway Linux independiente del PC. Conversación
natural y runner real verificados; prueba del runner con entrega desactivada,
restaurada después. Canal conectado en servidor y desactivado en PC; rutina
matutina única en servidor. El acceso Windows usa TUI por SSH. Memoria y voz
del Pet permanecen en PC. No se certifica entrega futura ni prueba con apagado
físico; latencia de CPU significativa. Ver SERVER_ASSISTANT.md y aceptación
privada en Obsidian. Pruebas: runtime436 y adaptador15 correctos.

## Reposo activo — 2026-11-27 / 1.10.1

Confirmada 1.10.0 instalada por el usuario con sueño a 60 s: interrumpía los clips.
Añadido sleepAfter=0 y pausas menores según actividad. 257 pruebas Pet y QA nativa
76 s (tres clips, sin dormir, cero errores). 1.10.1 instalada, perfil con sueño 0 e
idle15; 78 audios copiados con respaldo y nuevo instalador en el escritorio. Karen
normal abierta, UI instalada confirmó versión y opción. Sin cambios de permisos.
Consulta las [notas de presencia](../../pet/docs/PRESENCE_1_10.md) y el
[registro de aceptación nativa](../../pet/docs/ACTIVE_IDLE_ACCEPTANCE_2026-11-27.json).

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


## Music Presence

Percepción GSMTC por eventos, minirreproductor independiente, comandos deterministas,
gestos silenciosos y seis comentarios pregenerados. Percepción, historial y comentarios
apagados por defecto. Complemento opcional de Chrome/Edge limitado a sitios musicales,
con canal autenticado local. No captura audio ni requiere GPU para clasificar música.
Memoria en Core existente, lector `ContextMemory.music` y herramienta READ `music_summary`
para resúmenes del scheduler; no se activó su runner ni se crearon tareas reales.

416 pruebas Python, 190 Pet y build/typecheck/C# correctos. Interoperabilidad SQLite
Node/Python real con datos temporales. Controles GSMTC verificados sobre MediaPlayer
sintético silenciado; UI/HTTP sobre navegador simulado. No se certifican plataformas
comerciales, llamadas o presentaciones reales por esas pruebas. Sin reemplazo del
ejecutable instalado. Ver `MUSIC_MEMORY.md` y `desktop-pet/docs/MUSIC_PRESENCE.md`.

Aceptación posterior: Spotify Desktop real confirmado en lectura, clasificación y
renderizado del minirreproductor con portada/metadatos. Sin órdenes a Spotify ni
historial real; los controles reales y proveedores web/Apple siguen pendientes.

## Introducciones de inicio de Pet

Implementadas seis entradas usando Electron/React/Pixi y el avatar existente.
Ventana temporal separada, reloj monotónico, expresiones, saludo WAV con envolvente
pregenerada, transición al Pet, cancelación y fallback. Controles en Apariencia,
persistencia y comandos locales sin LLM. 40 saludos locales generados con la voz
original configurada; no se publican audios ni referencias privadas. Ver
`../desktop-pet/docs/STARTUP_INTROS.md`.

179 pruebas Pet y compilación correctas; 48 combinaciones de intro/apariencia más
seis reproducciones a tiempo real verificadas en Electron con perfil temporal.
Persistencia tras reiniciar, IPC aislado, modo gaming y Escape de Playwright correctos.
Aceptación física de voz/tecla y monitores/juegos/presentaciones reales pendiente.
El ejecutable instalado sigue sin reemplazarse. No hubo cambios funcionales de Python.

Fase 0 completada: [auditoría e inventario](MASTER_AUDIT_2026-11-26.md).
Fases 1 y 2: ampliaciones funcionales verificadas; todavía no cumplen toda la directiva.

Se conservaron Python/Tkinter, Pet, modelos locales, memoria, conocimiento, voz,
TaskEngine, Plans, perfiles, permisos, integraciones y mecanismos de backup.
No se cambiaron la interfaz ni los proveedores funcionales.

Cambios de esta entrega:

- Obsidian conectado al registro y a los planes con aprobación por operación.
  CLI, comandos locales y búsqueda determinista en español.
- Watcher de metadatos con debounce, FTS5, hashes, backups, historial y conflictos.
  La lectura conserva espacios y saltos de línea para evitar alterar Markdown al editar.
- Validación de ruta y credenciales antes de persistir un plan documental.
  Configuración inválida deshabilita Obsidian sin impedir el inicio del núcleo.
- EventBus conectado a conversaciones, tareas y Obsidian; journal rotativo acotado.
- El router respeta el modo gaming compartido al asignar nuevas inferencias.
- Protocolo Codex Bridge con handoffs cifrados, criterios, pruebas, bloqueos,
  estado persistente y hashes para rechazar actualizaciones obsoletas.

Configuración local creada fuera de Git: `.private/obsidian.json`, limitada a
`Karen Asistant/Desktop Pet` y `00_Sistema/Proyectos/karen` dentro del vault existente.
Indexación real: 27 notas aceptadas, 33 omitidas por validación, 0,629 s.
No se indexó toda la bóveda ni se modificaron plugins.

Pruebas base: Python 337 correctas en 60,426 s; Pet 163 en 8,67 s.
Regresión final: Python 355 correctas en 61,749 s; incluye inicio Tk real,
permisos, memoria, restauración con handoffs y compatibilidad existente.
Pet typecheck correcto. Aceptación real: respuesta y stream cancelable con
`gemma3:1b`, CPU en gaming, plan de nota temporal y modelos descargados al terminar.
Primer token 4,086 s, respuesta 4,348 s. [Mediciones](MASTER_METRICS_2026-11-26.json).

## Reanudación automática de las 05:32

Obsidian añade move/rename/delete, apertura por URI y edición estructurada de
propiedades YAML, etiquetas y casillas Markdown. Las escrituras conservan hashes,
backups y aprobación por paso. Delete exige confirmación del plan y paso exactos.
La apertura solo confirma solicitud al sistema operativo; no se abrió Obsidian
durante las pruebas. YAML complejo exige edición completa revisada.

El router dispone de cola acotada con prioridades dentro del proceso. RAM
desconocida bloquea nuevas cargas. Entrar en gaming cancela streams GPU activos.
Prueba real qwen3.5:2b: Ollama informó 1.904.339.844 bytes de VRAM durante la
generación; cancelación tras el cambio: 0,007 s. Al terminar, ningún modelo cargado.
Medidas: [GAMING_METRICS_2026-11-26.json](GAMING_METRICS_2026-11-26.json).

Scheduler persistente dentro del runtime, optativo y limitado a herramientas READ.
Incluye una fecha o intervalo, reintentos acotados, simulación, historial,
idempotencia y recuperación de lecturas tras caída real de un proceso hijo de prueba.
No se crearon automatizaciones en la base real. [Uso y límites](AUTOMATION.md).
Se añadieron eventos de memoria después del commit SQLite.

Regresión de esta ampliación: 376 pruebas Python correctas en 64,379 s.
Validación posterior dirigida a scheduler/móvil/Tk: 28 correctas en 13,365 s.
Pet conserva la verificación previa; su código no se modificó en esta reanudación.

## Memoria y conversación determinista

Se añadieron memoria de usuario, autobiográfica y prospectiva, conservando los
tipos previos. La memoria de trabajo sigue en el contexto acotado de conversación.
Recuperación FTS5 en todo el proyecto, con hasta 200 candidatos pertinentes antes
del ranking y hasta 20 resultados. Cambios de clientes antiguos actualizan el índice
mediante triggers SQLite; los recuerdos sensibles quedan fuera del índice.
Cada recuperación registra último acceso y contador. El export incluye esos metadatos.
MemoryStore también rechaza nuevas credenciales incluso en la ruta CLI antigua.

Prueba sintética: un recuerdo relevante entre 501 registros se recuperó en
0,005613 s; el límite anterior de 200 recientes lo excluía. Ver MEMORY_METRICS.
Correcciones explícitas en español retiran el recuerdo anterior y sobreviven al
reinicio. Intenciones deterministas no necesitan un modelo disponible.
La creación y ampliación de notas en lenguaje natural conserva aprobación por paso.

Regresión final de la reanudación: **387 pruebas Python correctas en 67,457 s**.
Incluye corrección de redacción incompleta de encabezados de acceso y rechazo
de nuevas asignaciones de contraseñas en español. `compileall` correcto.

## Importación portable y clientes

Importación memory-engine-1 con preview, hash ligado al proyecto y transacción
SQLite. Diez pruebas verifican datos pendientes, revisión explícita por recuerdo,
rollback, colisiones sin alterar memoria local y procedencia reportada preservada.
Los procedimientos importados no adquieren evidencia local. Se protegieron sus
campos autoritativos frente a detalles falsificados.

Core API y móvil consultan metadatos de schedules/handoffs con permisos existentes.
Pet añade `/automatizaciones listar` y `/desarrollo listar` offline, sin transferir
datos a OpenClaw, pronunciar resultados ni permitir escrituras. Prueba cruzada
Python/SQLite/Node correcta: archivo de tareas intacto y cero planes ejecutados.
Pet pasa 166 pruebas, typecheck y build. El ejecutable instalado no se reemplazó.
Regresión Python: 400 pruebas correctas en 71,926 s. La última validación de
importación pasó diez pruebas adicionales dirigidas tras endurecer duplicados internos.

## Scheduler por eventos y condiciones

Triggers validados del EventBus, cooldown, deduplicación persistente, una ocurrencia
pendiente por tarea y supresión de eventos durante trabajo programado para evitar
bucles. Horas de silencio persistentes reutilizan la lógica del monitor existente.
Condiciones declarativas de modo, día, ventana, RAM/VRAM y CPU; sin sensores válidos
se aplaza la ejecución. Continúa limitado a READ y apagado por defecto.

Se corrigieron la reactivación de tareas pausadas al completarse un plan y el bloqueo
de tareas ejecutables detrás de diez tareas aplazadas. Dry-run ya no cambia estados
cuando una política está dañada. Pet muestra el tipo de trigger y fecha de aceptación.
Pruebas reales de cambios de memoria e índice de vault temporal disparan lecturas de RAM.
Regresión: 413 pruebas Python correctas en 74,398 s; 22 comprobaciones finales de
política/scheduler correctas. Pet: 166 pruebas, typecheck y build correctos.
Interoperabilidad Python/Node compilado correcta, incluidos metadatos de eventos.

Voz física, AEC/barge-in, productores adicionales de recursos/juegos, interfaz
móvil y gestión documental remota con alcances por cliente siguen pendientes.
La directiva completa continúa parcial. El ejecutable instalado no se reemplazó.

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
