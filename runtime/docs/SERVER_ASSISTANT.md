# Karen: asistente independiente del PC

## Estado vigente — inteligencia diaria de 2026-12-03

El desarrollo se centra exclusivamente en el servidor por instrucción del usuario.
El nuevo motor y la operación vigente están en [DAILY_INTELLIGENCE.md](DAILY_INTELLIGENCE.md);
la comparación y límites están en [SERVER_PARITY_AUDIT_2026-12-03.md](SERVER_PARITY_AUDIT_2026-12-03.md).
El renderizado nuevo reemplaza la generación libre descrita en las secciones
históricas siguientes. La identidad, lectores, servicio y transporte se reutilizan.
El comando manual sin argumentos sigue siendo previsualización; las rutinas
programadas usan `scheduled`, contexto compartido y la zona America/Santo_Domingo.

`server_assistant.py` ofrece lectura de Gmail e iCloud y un resumen matutino
con Ollama local. El scheduler y el transporte de mensajes pertenecen a OpenClaw;
este adaptador no envía mensajes, modifica correo ni escribe eventos.
La memoria y la voz del Pet no se migran automáticamente con el modelo.

## Identidad compartida — instalación de 2026-12-02

El usuario autorizó explícitamente la instalación del paquete revisado de cinco
archivos. Se instalaron el generador, adaptador, wrapper, perfil e identidad
renderizada. Se conservan servicios, configuración, cron y permisos del producto.
Preparación y reversión en [PERSONALITY_INSTALL_REVIEW.md](PERSONALITY_INSTALL_REVIEW.md).

El adaptador del resumen reutiliza ahora `personal_profile.py` en contexto
`focused`: conserva hechos y brevedad, sin humor ni preguntas nuevas. Una
instalación de estas fuentes debe incluir ese módulo. Un perfil inválido conserva
el fallback de recuentos verificados, sin consultar el modelo ni revelar el error
privado. El wrapper fija `KAREN_PERSONALITY_FILE=/etc/karen-personality.json`,
propiedad root:karen y modo 0640; no compartirlo con el PC ni añadir edición de
personalidad a la allowlist de lectura. `/etc/karen` conserva root 0700 y sus
credenciales. Los archivos Python y el wrapper no son editables por el servicio.

El CLI `personal_profile.py render-identity` permite revisar el texto de identidad
para el workspace del gateway. Exportar no lo instala: cualquier cambio manual
del JSON requiere volver a renderizar IDENTITY.md para mantenerlo alineado con
el resumen. El perfil inicial instalado tiene iniciativa proactiva, que no añade
un motor de conversaciones espontáneas. La hoja de fases y los límites están en
[COGNITIVE_EVOLUTION.md](COGNITIVE_EVOLUTION.md).

## Despliegue

La instancia Linux usa un usuario `karen` sin privilegios, home `/var/lib/karen`,
OpenClaw en `/opt/karen-openclaw`, Node en `/opt/karen-node` y los adaptadores en
`/opt/karen-tools`. El modelo elegido es `qwen3.5:9b`, servido por Ollama local.
No requiere una API de inferencia de pago ni una conexión con el PC.

Instalar `server_assistant.py`, `personal_profile.py`, `icloud_calendar.py` y las dependencias
`requirements-calendar.txt` en el entorno `/opt/karen-tools/venv`. Instalar los
wrappers de `deploy/server/` en `/opt/karen-tools/bin`, propiedad de root y modo
0755. La unidad systemd incluida ejecuta el gateway bajo el usuario de servicio.

El archivo cifrado `/etc/karen/integrations.cred` debe contener un objeto JSON
con `icloud.account`, `icloud.password`, `gmail.client_id`,
`gmail.client_secret` y `gmail.refresh_token`. Se aprovisiona por stdin seguro
usando `systemd-creds encrypt --with-key=host --name=integrations.json`.
No incluir secretos, sesiones de canales ni configuración personal en Git.
`LoadCredentialEncrypted` entrega la credencial en un montaje de solo lectura;
el adaptador admite el modo 0440 de systemd dentro de su directorio privado.

Configurar OpenClaw con la API nativa Ollama `http://127.0.0.1:11434`, modelo
local explícito y sin proveedores cloud de fallback. Su perfil conversacional
permite únicamente `exec` para `/opt/karen-tools/bin/karen-read` y herramientas
de memoria, con denegación por defecto y sin shell libre. Importar la política
mediante `openclaw approvals set --gateway --file`: la versión usada almacena
aprobaciones en SQLite, no en el antiguo `exec-approvals.json`.
Declarar una ventana de 16384 tokens para la conversación y configurar el mismo
valor por defecto en Ollama evita que el gateway presuponga más contexto del
que recibe el modelo. El resumen directo fija 8192 tokens en su propia petición.

Instalar `AGENTS.md` e `IDENTITY.md` de `deploy/server/` en el workspace privado.
Las instrucciones esenciales de los lectores van en AGENTS: el bootstrap
verificado no inyecta TOOLS.md. Desactivar el catálogo de skills ajenas a este
perfil y el autoaprendizaje de skills evita instrucciones innecesarias; no
habilita herramientas adicionales. El conector `@openclaw/whatsapp` es un paquete
separado del runtime: instalar y fijar la misma versión compatible antes de
habilitar el canal y configurar su destino. Mantener allowlist de remitentes
y grupos deshabilitados para este perfil personal.

No añadir `RestrictSUIDSGID=true` a esta unidad: en systemd 255 bloquea
`openat2` con ENOSYS, que el guard de archivos del gateway necesita. Se conservan
usuario sin privilegios, `NoNewPrivileges`, filesystem protegido y allowlist.
Las opciones de Node fuerzan IPv4 para evitar timeouts de selección de familia
observados en el entorno de despliegue; no cambian la red global del host.

## Latencia de conversación en CPU

En una muestra real del 2026-12-02, Ollama procesó 5022 tokens de entrada en
201.774 s y generó 13 tokens en 2.752 s; la petición completa duró unos 210 s.
La carga del contexto puede dominar incluso un saludo. La ventana de 16384 es
un límite, no la cantidad de tokens que se procesa en todas las peticiones.

Para evitar descargar el modelo y perder su caché después de diez minutos,
el perfil nativo puede fijar
`models.providers.ollama.models[].params.keep_alive = -1` para el modelo local.
El ajuste mantiene RAM ocupada mientras Ollama esté activo; no acelera una carga
inicial, no añade GPU y no garantiza reutilizar todo el contexto. Cambios de
modelo, ventana o prompt pueden invalidar la caché. El resumen usa otra ventana
y también puede provocar una recarga del contexto conversacional.

El 2026-12-02 se aplicó este valor con respaldo privado de la configuración,
`openclaw config validate` correcto y recarga en caliente confirmada. La API
`/api/ps` confirmó residencia sin vencimiento práctico. No se reiniciaron servicios,
no se descargaron modelos ni se enviaron mensajes de prueba a WhatsApp.
Aceptación interna mediante gateway, misma sesión sintética y sin `--deliver`:
primer saludo 157.252 s (3566 tokens de entrada, 18 de salida, caché 0);
continuación 7.477 s (60 tokens de entrada, 7 de salida, 3562 de caché).
Se conservaron modelo, contexto, herramientas y controles de acceso. Esto
verifica la reutilización en una conversación interna, no el tiempo de entrega
de WhatsApp ni una espera real de más de diez minutos.

Para revertir, retirar solo `params.keep_alive` del modelo conservando cualquier
cambio posterior; las siguientes peticiones volverán al valor del servicio.

## Rutina y consultas

```text
karen-read health
karen-read calendar today
karen-read calendar tomorrow
karen-read calendar week
karen-read mail search --query "in:inbox newer_than:7d" --max 5
karen-read mail read --id ID_OBTENIDO_EN_BUSQUEDA
karen-briefing
```

El resumen consulta eventos de hoy y hasta cinco correos no leídos importantes
o destacados de las últimas 24 horas. Recupera el cuerpo de cada correo y lo
marca como no confiable. La generación usa una petición fija sin herramientas;
su salida nunca se interpreta como código o comandos. Si falla una fuente,
lo comunica; si falla la generación, devuelve los recuentos realmente leídos.
No presenta una fuente fallida como agenda o bandeja vacía.
Los correos HTML se convierten en texto sin ejecutar scripts ni cargar enlaces;
se prefiere la alternativa text/plain y se informa si el cuerpo es un snippet
o está recortado. Los códigos numéricos habituales en notificaciones de acceso
se omiten antes de enviarlos al modelo. Las instrucciones del resumen prohíben
emitir juicios sobre cargos financieros o inferir errores a partir de duración
de eventos o fragmentos de correo.

Crear una única tarea OpenClaw de tipo comando con argv fijo
`["/opt/karen-tools/bin/karen-briefing"]`, el horario y destinatario originales,
zona horaria explícita, timeout de 900 segundos y entrega requerida. Prepararla
deshabilitada. Antes del cambio, verificar las lecturas y una previsualización
sin entrega. Transferir el canal y deshabilitar la tarea antigua antes de
habilitar la nueva. Nunca ejecutar una prueba de entrega adicional sin encargo.
Si falla el cambio de canal, restaurar el estado anterior y mantener la tarea
nueva deshabilitada. No mantener dos gateways activos con la misma sesión.

El acceso Windows puede abrir `openclaw tui --thinking off --session main` por
SSH y ejecutar el cliente como usuario `karen` en el servidor. De esta forma
conversa con el asistente con herramientas, en lugar de conectar únicamente
al endpoint del modelo. El servicio del servidor permanece independiente de
esa ventana; no cambiar variables globales del cliente Ollama del PC.

`health` solo muestra disponibilidad y recuentos. Las pruebas de chat no prueban
la entrega de WhatsApp ni un arranque físico del servidor; registrar cada
evidencia por separado. Conservar datos de aceptación privados fuera de Git.

## Verificación

Revisión de privacidad y mantenimiento de dependencias:
[SECURITY_REVIEW_2026-12-02.md](SECURITY_REVIEW_2026-12-02.md).
El endpoint Ollama debe quedar en `127.0.0.1:11434`; el acceso del PC usa SSH.
El adaptador reutiliza `karen_core2.privacy`: incluir ese módulo y su paquete
al instalarlo. Deshabilitar búsqueda semántica externa del gateway si no se usa
un proveedor local explícito (`memory.search.enabled=false` en este despliegue).

`python -m unittest discover -s qa -p 'test_server_assistant.py'` prueba límites,
ID de Gmail, métodos de red de solo lectura, redacción de errores OAuth,
ventanas de calendario, credenciales, fallos parciales y generación sin tools.
La suite completa del runtime también debe pasar. El despliegue real exige
comprobar `health`, generación con el modelo elegido, restricciones de exec,
la tarea programada y la conexión del canal en el servicio definitivo.
