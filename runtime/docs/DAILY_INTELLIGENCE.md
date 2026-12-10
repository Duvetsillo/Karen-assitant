# Inteligencia diaria de Karen en servidor

## Inteligencia contextual — 2026-12-09 (preparada, no instalada)

Módulo único `contextual_intelligence.py`, integrado en `server_daily.py` y
`server_mail_alerts.py`. Interpreta por reglas estados de envío, referencias,
fechas, peso y plazos reportados; agrupa por tracking o hilo Gmail. Presenta
interpretaciones breves sin copiar extractos. No atribuye productos ni confirma
recepción personal a partir de una entrega del transportista. Los mensajes de
contenido desconocido conservan el asunto sin inventar su significado.

Dedupe semántico conserva recibos confirmados y la protección de avisos preparados
con entrega incierta. Pendientes en tabla `karen_contextual_threads` de la SQLite
existente; su resolución exige feedback explícito `thread:CLAVE`, acción complete.
Los pendientes reaparecen de forma acotada en el matutino como estado por confirmar,
no como afirmación actual. Recuperación limitada a 40 hilos; dedupe del monitor
consulta hasta 200 resultados recientes. No constituye memoria personal completa.

Consulta la agenda antes de proponer un retiro, evita huecos con fuentes parciales,
fechas inválidas o eventos sin fin. Propone intervalos específicos, margen de cinco
minutos y traslado de actividades explícitamente flexibles, siempre con confirmación.
No mueve eventos ni crea reservas: el perfil vigente solo autoriza lectura.
El intervalo de retiro se configura en el perfil; el horario comercial sigue sin
verificarse y las propuestas lo dicen. Agrupa necesidades bancarias y pagos por
servicios declarados del establecimiento; no supone que los cajeros funcionen.

Geografía solicitada guardada únicamente en
`runtime/.private/contextual_intelligence.json` del checkout, fuera de Git.
Incluye Santo Domingo, ubicaciones, tiempos declarados y preferencias de servicios.
En Linux la ruta es `/var/lib/karen/contextual_intelligence.json`; puede seleccionarse
con `KAREN_CONTEXTUAL_PROFILE`. No se copió al servidor. Correcciones futuras se
persisten editando ese perfil; aprendizaje conversacional automático pendiente.

Se conservan los cuatro horarios y el filtro nocturno. Resúmenes de día omiten
extractos, secciones opcionales vacías y frases de indisponibilidad repetitivas.
Fallos materiales se expresan brevemente. No se añadieron conectores de clima,
finanzas, Obsidian o servidores al motor diario: esas secciones requieren fuentes
reales, no datos inferidos. Tampoco se instaló infraestructura web de reparto.
`food_offers` devuelve cero resultados y el límite de acceso vigente cuando hay
necesidad alimentaria explícita; no busca ofertas ni infiere hambre por la agenda.

Validación: 85 contratos locales, incluidos 12 nuevos, con SQLite y datos sintéticos;
correo de retiro, correlación/dedupe, cambio de estado, conflictos, fuente parcial,
geografía, rechazo, persistencia y ausencia de ofertas inventadas. Lectura real de
CT101: seis servicios activos, WhatsApp configured/linked/running/connected true;
cuatro resúmenes y monitor habilitados con horarios Santo Domingo conservados.
Sin mensajes, mutaciones remotas, inferencia, instalación o reinicios.

No se desplegó: `runtime/AGENTS.md` prohíbe despliegues en Proxmox. Los bundles
incluyen el nuevo módulo, pero el instalador proactivo original rechaza una versión
ya instalada diferente. Próximo paso: actualización específica revisada, perfil
privado y aceptación sin transporte; no reutilizar un instalador de primera
instalación para sobrescribir el monitor vigente. Quedan P2 (búsqueda real), P3,
contexto conversacional de WhatsApp y acciones de calendario sujetas a permisos.

## Sugerencias y avisos de correo — 2026-12-08

Los cuatro resúmenes incorporan hasta tres sugerencias referidas a sus fuentes:
preparar próximos compromisos, revisar ingredientes antes de cocinar, elegir una
tarea para un bloque de trabajo/estudio, revisar confirmaciones o plazos de correo
y comprobar posibles relaciones entre asunto/extracto y agenda. Se conservan
los cruces de horario. Las referencias de correo sin señal específica proponen
revisión, sin inventar urgencia ni acciones realizadas. No se aconseja preparar
eventos ya iniciados. La selección combina agenda y correo para que una lista
larga de actividades no oculte todas las sugerencias sobre mensajes.

El nocturno mantiene su filtro: solo asuntos importantes de mañana y conflictos;
no incorpora actividades rutinarias ni correos sin fecha explícita de mañana.

Nueva tarea nativa `karen-important-mail-alerts`, cada cinco minutos en horario
07:00–23:30 America/Santo_Domingo. Reutiliza el destino WhatsApp autorizado del
matutino, transporte OpenClaw, credenciales de solo lectura y SQLite existentes.
No usa Ollama, GPU, procesos permanentes nuevos ni permisos conversacionales nuevos.

La consulta excluye spam, papelera, promociones y categoría social. Considera
marcas IMPORTANTE/DESTACADO de Gmail o señales explícitas de urgencia, vencimiento,
entrevista o seguridad. Omite correo leído y listas masivas salvo destacado
explícitamente. Es una detección conservadora por reglas; puede tener falsos
positivos/negativos y no certifica autenticidad ni seguridad del remitente.

La activación fija una fecha persistente: no envía una ráfaga de mensajes antiguos.
Cada revisión consulta hasta diez mensajes recientes y una página adicional
pendiente. El cursor avanza entre revisiones y siempre vuelve a comprobar la
primera página para detectar llegadas nuevas. El límite/paginación se anuncia
cuando el resultado es parcial. Solo se publica texto si hay mensajes nuevos.

Las reservas transaccionales y los identificadores Gmail evitan repetir avisos.
Una salida preparada con entrega incierta no se reenvía automáticamente; debe
revisarse localmente. Solo una entrega confirmada suprime el correo en resúmenes
posteriores. Los avisos no desplazan el historial de saludos ni de agenda.
Una ejecución posterior del monitor no puede confirmar la entrega ambigua de
una anterior. No se promete entrega exactamente una vez de extremo a extremo.

Operación: `python deploy/server/publish_proactive.py` revisa; `--apply` instala
el paquete exacto, respalda y añade exclusivamente la tarea nueva. Los archivos
originales deben coincidir por hash con la versión revisada; una instalación
existente diferente exige actualización específica revisada. No se ejecutan
avisos reales como prueba ni se reinician servicios. Para detener solo el monitor:
`openclaw cron disable ID_DEL_MONITOR`; los cuatro resúmenes siguen operativos.

Instalado en CT101 con respaldo
`/var/lib/karen/backups/proactive-20261208T233021Z`. Incluye estado SQLite,
especificaciones cron originales y fuentes previas. El ajuste posterior de
recomendaciones rutinarias tiene respaldo adicional
`server_daily-before-routine-advice.py` dentro del mismo directorio.

Verificado: 73 pruebas locales, incluidas reserva/dedupe, horario, fuentes,
paginación, reinicio, rechazo de cambios inesperados y rollback. En Linux,
68 contratos sobre las fuentes instaladas. Previsualización real de Gmail/iCloud
con cinco mensajes y cinco eventos, sin fallos, sin persistencia o entrega y sin
inferencias; la versión final produjo una sugerencia vinculada a esas fuentes.
La primera revisión programada real, 19:35 Santo Domingo, terminó `ok`, sin errores
y con estado local `empty`: no había avisos nuevos que emitir. `not-delivered`
en ese caso significa que no hubo texto para transportar. Los seis servicios
permanecen activos y los tres archivos instalados coinciden por SHA-256.
La recepción de un aviso por un correo real nuevo requiere todavía
esa llegada; no se enviaron correos o WhatsApp sintéticos para simularla.

## Alcance y arquitectura

El destino del desarrollo es exclusivamente el servidor por instrucción directa
del usuario del 2026-12-03. El repositorio local prepara fuentes y pruebas; no
instala cambios en Pet, voz, modelos o configuración de Windows.

Se conserva OpenClaw/Node como gateway, scheduler y transporte WhatsApp; se
reutilizan los lectores Python de Gmail/iCloud y `personal_profile.py`, ya
instalados en CT101. No se reescribe el backend ni se crea otra memoria SQLite.

`server_daily.py` separa recopilación, normalización, reglas de selección,
contribución cognitiva, renderizado y validación. El código conserva títulos,
inicio/fin, orden cronológico y cruces; reconoce eventos de duración cero sin
interpretarlos como errores ni dar actividades por completadas.

Las rutinas programadas no solicitan inferencia por defecto: seleccionan los
candidatos y consejos deterministas, conservando datos y variación mediante
historial. No ocupan la cola de Ollama y no dependen de su disponibilidad.
Una previsualización real del matutino instalado, sin transporte y con SQLite
temporal, tomó 6,011 s: cinco eventos preservados, cero peticiones de modelo.
Evidencia de esta revisión en `DAILY_EFFICIENCY_2026-12-03.json`.

Con `scheduled --cognitive`, opción administrativa explícita no usada en cron,
la identidad existente guía una petición local estructurada, sin tools,
razonamiento extendido ni cuerpos de correo. El modelo selecciona índices de
saludos, despedidas y consejos fundamentados por las reglas. No puede reescribir
horarios ni insertar prosa libre. Se valida tipo, rango y cardinalidad; hay una
sola petición, máximo 96 tokens, timeout de lectura de 60 s y fallback determinista.
Esta primera versión ofrece variación controlada, no generación literaria libre
ni una garantía de equivalencia semántica con la personalidad del escritorio.

Los correos se presentan por asunto y extracto atribuido al remitente, recortado
a 500 caracteres e identificado cuando corresponde. Cuerpos e invitaciones son
datos; jamás se ejecutan ni se utilizan para modificar permisos. Se omiten códigos
y secretos. Las fechas ISO y dd/mm/aaaa válidas se conservan para no destruir
evidencia de plazos. El resumen no califica notificaciones financieras como seguras
o fraudulentas. Las consultas siguen limitadas a cinco correos importantes no
leídos de las últimas 24 horas y 50 eventos; los límites se anuncian.

## Cuatro horarios

| Resumen | Hora | Zona | Selección |
| --- | --- | --- | --- |
| Matutino | Hora original conservada: 07:00 | America/Santo_Domingo | Agenda completa consultada y correo importante |
| Mediodía | 13:00 | America/Santo_Domingo | Novedades y compromisos aún pertinentes |
| Preparación | 15:00 | America/Santo_Domingo | Próximas tres horas y compromisos explícitamente importantes |
| Nocturno | 23:30 | America/Santo_Domingo | Mañana: consecuencias explícitas, preparación y conflictos |

El instalador obtiene el horario real de la tarea matutina existente; no lo
deduce de esta tabla. Conserva su identificador y destinatario. Crea las otras
tres deshabilitadas, configura comandos argv fijos, verifica y habilita cuatro
tareas. Las demás tareas existentes no se modifican. No hay cron del PC nuevo.
No se cambia la zona horaria del host, del usuario ni de otras automatizaciones.

La regla nocturna exige importancia alta: entrevistas, exámenes, entregas,
pagos/vencimientos, citas médicas, cumpleaños o excepcionalidad explícita.
Las rutinas quedan fuera salvo conflicto o señal extraordinaria. Un correo solo
entra de noche si el asunto tiene importancia alta y su extracto menciona
explícitamente la fecha de mañana (ISO o dd/mm/aaaa). No se infieren plazos de
un correo sin fecha. Esta clasificación por vocabulario es conservadora y tiene
falsos negativos; una evaluación semántica contextual más amplia queda pendiente.

## Contexto compartido y entregas

Las tablas `karen_daily_runs` y `karen_daily_feedback` se añaden a
`/var/lib/karen/.openclaw/state/openclaw.sqlite`, la base ya existente. No se
reescriben tablas del gateway ni se importa memoria del PC. Cada ejecución guarda
UUID, día, slot, tarea, intentos, estado, snapshot, mensaje, saludo, despedida,
consejos, elementos comunicados y métricas. Los datos permanecen privados en el
servidor y bajo sus respaldos habituales.

Solo una entrega confirmada en el estado cron participa en la supresión de
información repetida. `prepared` significa texto generado y reservado para stdout;
no significa recibido. El siguiente resumen reconcilia ese estado con el recibo
del gateway. No se promete exactamente una entrega de extremo a extremo: WhatsApp
y el gateway controlan su transporte y reintentos.

`BEGIN IMMEDIATE` y la clave única día/slot impiden dos generadores simultáneos.
Una ejecución interrumpida antes de preparar texto puede recuperarse después de
15 minutos, con máximo dos intentos. Una salida preparada nunca se reemite
automáticamente: un fallo después de stdout tiene entrega ambigua y requiere
revisión del operador. Se favorece evitar duplicados sobre reenviar sin evidencia.
Las ejecuciones tempranas o retrasadas más de 45 minutos no producen texto.
La expiración se comprueba otra vez después de las consultas y generación.

Los cambios de horario se comparan mediante identificador estable/ocurrencia y
hash. Un evento desaparecido no se declara completado. No se compara como borrado
un calendario fallido o parcial. Solo los asuntos efectivamente comunicados y
confirmados suprimen correos posteriores. La ausencia de lecturas se distingue de
consulta vacía, consulta parcial o datos malformados.

## Operación y simulación

Desde `runtime/`, sin consultar cuentas ni enviar mensajes:

```powershell
python -X utf8 server_daily.py simulate --slot morning --fixture qa/fixtures/daily_intelligence.json
python -X utf8 server_daily.py simulate --slot midday --fixture qa/fixtures/daily_intelligence.json --now 2026-12-03T13:00:00-04:00
python -X utf8 server_daily.py simulate --slot afternoon --fixture qa/fixtures/daily_intelligence.json --now 2026-12-03T15:00:00-04:00
python -X utf8 server_daily.py simulate --slot night --fixture qa/fixtures/daily_intelligence.json --now 2026-12-03T23:30:00-04:00
python -X utf8 deploy/server/publish_daily.py
```

El último comando revisa hashes y configuración sin instalar. `--apply` instala
solo el paquete revisado en el servidor mediante el alias SSH existente.
La instalación respalda archivos, especificaciones cron y SQLite mediante backup
online en un directorio root 0700 bajo `/var/lib/karen/backups/daily-*`.
El instalador no ejecuta los resúmenes ni envía mensajes de prueba.

El comando manual `karen-briefing` sin argumentos conserva una previsualización
con fuentes reales, sin persistencia ni entrega. Los cron usan explícitamente
`scheduled --slot SLOT --job-id ID --morning HH:MM`. No ejecutar ese modo para
probar producción: reserva una ejecución real. Simular siempre con fixture/base
temporal. El wrapper `karen-read` no incorpora operaciones de escritura nuevas.

Para registrar una confirmación explícita como administrador, utilizando un ID
real del contexto y la fecha correspondiente:

```text
/opt/karen-tools/venv/bin/python /opt/karen-tools/server_daily.py feedback --day AAAA-MM-DD --item-id ID --action complete
/opt/karen-tools/venv/bin/python /opt/karen-tools/server_daily.py feedback --day AAAA-MM-DD --item-id ID --action reject
```

Esto no interpreta conversaciones ni está añadido a la allowlist conversacional.
La integración de respuestas WhatsApp con estas confirmaciones queda pendiente;
no se presume que el usuario haya realizado una actividad por pasar su horario.

## Recuperación y límites

Instalación aplicada y verificada el 2026-12-03: cuatro tareas habilitadas, hashes
y permisos correctos, fuentes reales disponibles y servicios activos/habilitados.
Hay un respaldo inicial completo anterior al incremento y otro anterior al ajuste
de errores capturables. Para volver a la rutina antigua completa, usar el respaldo
inicial (`daily-20261204T023643Z`, UTC), no el del ajuste posterior. Los datos
privados permanecen exclusivamente en el servidor. Evidencia saneada en
`DAILY_INSTALLATION_2026-12-03.json`. Las pruebas no enviaron mensajes.

Ante fallo de instalación se deshabilitan las rutinas diarias afectadas, se
restauran archivos y especificación matutina anteriores y se reactiva su estado
previo. Las nuevas tareas quedan deshabilitadas para diagnóstico. Después de una
instalación exitosa, revertir por CLI únicamente esos cuatro identificadores y
restaurar los archivos del respaldo privado. No restaurar toda la base antigua
sobre un gateway vivo: se perderían cambios posteriores. Conservar las tablas
diarias y estados ambiguos hasta resolver la entrega; no borrarlos para reintentar.

El modo cognitivo optativo usa la identidad y modelo existentes, `qwen3.5:9b`, contexto 16384 y
`keep_alive=-1` para alinearse con la conversación. No descarga modelos ni usa GPU
del PC. Recopilación y generación se miden por separado. La petición es breve,
pero la cola interna de Ollama no garantiza prioridad del usuario en ese modo:
las rutinas predeterminadas evitan esa contención al no pedir inferencia.
Una cola con prioridades para el modo optativo sigue pendiente. No se afirman mejoras de
latencia WhatsApp a partir de una prueba aislada.

No están conectados al motor diario recordatorios, Obsidian/GitHub autorizados,
memoria personal ni preferencias conversacionales; su indisponibilidad se muestra.
La memoria/voz del Pet y percepción física no se migran por esta entrega. Faltan
retención configurable del contexto diario, reconciliación administrativa de
entregas ambiguas, aceptación de los cuatro envíos y prueba con Windows apagado.


## Actualización contextual revisada — 2026-12-09

`python deploy/server/publish_proactive.py --contextual` ejecuta solo preflight.
Compara los tres archivos instalados con hashes exactos de db401de, comprueba el
paquete Python y el perfil privado y exige las cinco rutinas existentes sin
ambigüedad. Preflight real CT101: applied=false, cuatro fuentes, perfil privado,
ocho cron conservados y cero reinicios. No escribió archivos ni modificó cron.

El modo `--contextual --apply` queda preparado, sin ejecutar y sujeto a excepción
expresa a la prohibición de despliegue en runtime/AGENTS.md. Actualiza exclusivamente
cuatro fuentes y `/var/lib/karen/contextual_intelligence.json`; no toca modelos,
servicios, credenciales, configuración Proxmox o especificaciones cron.
Rechaza fuentes divergentes, perfiles contextuales previos diferentes, paquetes
corruptos y ejecuciones cron activas. Respalda solo las fuentes existentes en un
directorio privado, instala dependencia primero con sustituciones atómicas y
restaura fuentes ante fallo. Perfil root:grupo-karen 0440. Idempotencia por bytes;
no inicia resúmenes, pruebas con datos reales ni mensajes para validar instalación.

Siete pruebas del actualizador correctas: incluyen cinco casos nuevos de preflight
sin escritura, rechazo de deriva/paquete corrupto/trabajo activo, aplicación e
idempotencia, rollback y conservación de staging preexistente. Aplicación real,
rollback en Linux y aceptación de la nueva versión permanecen pendientes.


## Instalado y aceptado en CT101 — 2026-12-09

Tras autorización explícita del usuario («Autorizo todo»), se aplicó la actualización
contextual preparada en e1053b1 como excepción puntual a la prohibición de despliegue.
Instaladas las cuatro fuentes de 6d31008 y el perfil geográfico privado solicitado.
Respaldo mínimo: `/var/lib/karen/backups/contextual-20261209T171442561790Z`.
Perfil `/var/lib/karen/contextual_intelligence.json`, propietario root:grupo-karen,
modo 0440; cinco lugares y zona America/Santo_Domingo. No se publica su contenido.

Aceptación bajo usuario karen y Python del servicio: 80 pruebas sobre las fuentes
instaladas, cero fallos/errores, con QA y SQLite temporales. Lecturas reales Gmail
e iCloud sin fallos y cuatro vistas sin transporte: mañana 7 eventos/3 correos/3
recomendaciones; mediodía 2/3/3; tarde 1/3/3; noche 0/0/0 asuntos seleccionados.
Cero intentos de modelo; sin extractos crudos en las vistas. Estas vistas se generaron
como preview; no son mensajes entregados ni prueba de recepción humana.

Comprobación posterior por bytes: already_installed=true y preserved_jobs=8.
Seis servicios activos; WhatsApp configured/linked/running/connected true. Los
cuatro resúmenes conservan 07:00, 13:00, 15:00 y 23:30 Santo Domingo, y el monitor
su horario previo. Sin reinicios, modificaciones de cron, mensajes de prueba ni
invocaciones scheduled contra estado real para probar. Las siguientes ejecuciones
nativas utilizan las fuentes instaladas; su recepción futura queda pendiente.

P0/P1 del motor diario/monitor instalados con los límites ya descritos. No se
añadieron herramientas conversacionales ni permisos de escritura del calendario.
Pendientes: ofertas reales P2 (perfil sin navegador autorizado), aprendizaje
conversacional P3, integración del planificador en conversación y fuentes adicionales
de clima/proyectos/finanzas/incidencias. Rollback fue probado con fallos sintéticos,
no se ejecutó una restauración de producción innecesaria.


## Cierre contextual conversacional — 2026-12-10

Las lecturas existentes `karen-read calendar today/tomorrow` y `mail search/read`
ahora añaden `contextual`: interpretaciones, correlación con hilos persistidos,
propuestas de agenda, geografía privada, fecha/zona y capacidades reales. No se
registraron herramientas nuevas ni se amplió la allowlist de exec. La memoria de
conversación se consulta en SQLite read-only, solo por claves de los mensajes
recuperados (máximo 20), sin crear una base ausente. En lectura de correo se consulta
la agenda antes de recomendar; si falla, se impiden propuestas de huecos seguros.
Los rechazos explícitos existentes perduran entre días; no se infieren rechazos ni
finalización de tareas desde mensajes externos. Correcciones de geografía siguen
siendo administrativas sobre el perfil privado, no aprendizaje conversacional libre.

Instalado en CT101 con autorización vigente y backup
`/var/lib/karen/backups/contextual-20261210T163335546622Z`, sin reinicios ni cambios
de los ocho cron. Actualizador admite la revisión previa exacta 6d31008 y conserva
el perfil ya instalado; reconoce LF/CRLF equivalentes para el baseline, manteniendo
verificación exacta de bytes del paquete final. El primer intento rechazó diferencias
de finales de línea y no aplicó cambios; se comprobó equivalencia antes de ajustar.

Validación: 93 contratos locales correctos; 82 sobre fuentes instaladas como karen,
cero fallos/errores. Lectura conversacional real de calendario correcta con contexto
y cinco lugares. WhatsApp linked/running/connected true. Gmail rechazó renovación
OAuth en pruebas separadas; la ruta nueva de correo no tiene aceptación real en
esta fecha. La lógica OAuth no cambió. Requiere revinculación de cuenta; no se
alteraron credenciales ni se transfirió la cuenta a otro proveedor. No se certifica
recepción futura de correos o resúmenes completos mientras persista el rechazo.

Límites efectivos comprobados: gateway solo autoriza exec, memory_search,
memory_get y obsidian_note_propose; no ofrece búsqueda web/browser. El perfil
lector no autoriza escritura del calendario. P2 permanece sin fuente accesible:
no hay conectores ficticios ni precios/ofertas inventados. Reservas, pedidos,
pagos y cancelaciones no se ejecutan. La integración conversacional aporta datos
a las herramientas existentes; la calidad de una respuesta humana por WhatsApp
no se certifica por contratos o por estado de conexión.


## Gmail recuperado — 2026-12-10

Consentimiento Google completado por el usuario mediante gog existente, cliente
original y perfil aislado, exclusivamente Gmail readonly. Token nuevo validado
con Google y lectura Gmail desde CT101. Se actualizó el refresh token dentro de
`/etc/karen/integrations.cred` mediante systemd-creds con clave host; iCloud y el
cliente OAuth se conservaron. Sin credenciales en Git o documentación.

Backup cifrado: `/var/lib/karen/backups/gmail-reauth-20261210T222328895833Z`.
El primer intento de aplicación abortó antes de modificar credenciales por un
campo de ordenación SQL incorrecto. El segundo verificó demasiado pronto el
montaje de credenciales y restauró el respaldo. La aplicación final esperó al
montaje y confirmó el token cargado. Se reinició únicamente el gateway para
cargar systemd credentials, incluida restauración del intento intermedio;
no se presenta como actualización sin interrupción. Los ocho cron se conservaron.

Aceptación como karen: health ok=true, fuentes calendario/correo disponibles,
cero fallos, cinco eventos y dos correos. Lectura conversacional real Gmail:
dos mensajes interpretados y calendario completo. WhatsApp linked/running/connected
true tras reconectar. Sin mensajes de prueba ni escrituras en correo/calendario.
Export temporal de token eliminado después de verificar la instalación; perfil
OAuth aislado conservado. Esto cierra el bloqueo invalid_grant observado, sin
atribuir su causa ni garantizar que Google nunca revoque tokens futuros.
