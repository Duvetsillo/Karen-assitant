# Modo de cómputo del propietario

## Estado

Implementado y desplegado en CT101 sobre archivos de producción verificados por
hash. Durante CS2 el modo persistente cambió a `auto` y Qwen 4B se descargó.
Tras cerrar el juego, el dueño volvió a `gpu`; Ollama 0.40.25 está disponible y
la inferencia por proxy volvió a responder. No se instaló ni cambió ningún modelo.

## Uso previsto

- `/karen auto`: ruta actual de CT101.
- `/karen cpu`: fuerza la ruta local de CT101 con `num_gpu: 0`.
- `/karen gpu`: una petición a `KAREN_PC_OLLAMA_URL`, por defecto
  `http://192.168.100.184:11434/api/chat`, con Qwen 3.5 4B, `think:false`,
  `keep_alive:"10m"` y contexto de 16384. Si la GPU no puede responder, la
  petición continúa en la CPU de CT101 (véase «Paso automático a CPU»). Para
  perfiles breves ya revisados, reutiliza el prompt ligero existente de Karen,
  sin herramientas. En tareas que requieren herramientas conserva sus schemas
  y reduce historial antiguo. El límite HTTP no sustituye el límite real de
  tokens: Ollama decide si la entrada cabe en contexto 16384 y, si no cabe, la
  petición pasa a CPU. El aviso conocido de overflow, cuando se pega como
  consulta de texto sin pedir una acción, usa el perfil resumido revisado; el
  turno original se restaura íntegro y una petición con acción conserva sus
  herramientas.
- El comando requiere el mismo chat privado y la verificación de propietario que
  el relay existente. El estado persistente usa una lista cerrada de tres modos;
  estado ausente o inválido equivale a `auto`.

## Seguridad y alcance

El broker conserva `SO_PEERCRED`. La dirección del PC queda limitada a IPv4
privada y puerto 11434. El estado vive en `/var/lib/karen/owner-compute-mode`,
con acceso restringido al grupo `karen`. No se usa `StateDirectory` de un
servicio `DynamicUser`, porque systemd lo ubica bajo `/var/lib/private`. La actualización no toca
tokens, configuración del gateway, canales, modelos, reglas de Guardian ni
Ollama. Se reinician relay, inferencia y asistente para cargar el comando.

Este Core instalado no tiene un detector de juegos conectado a su proxy.

## Paso automático a CPU

Desde el 2026-12-24, el modo GPU continúa por la ruta local existente, con la
petición original, cuando el PC no responde, el contexto no cabe o la inferencia
falla. La conexión al PC se limita a 3 s y cada lectura a 90 s. El plazo de CPU
no descuenta el tiempo gastado en la GPU. No hay segunda inferencia si la
respuesta de la GPU ya empezó a enviarse o si el cliente se desconectó.

Karen no avisa del cambio en el chat. Queda en el log de `karen-inference` como
`kind: gpu_fallback` con su motivo, y en la traza como `fallback: true` y
`backend: server-cpu`.

Mediciones en CT101 con una instancia temporal del proxy: con una dirección de PC
sin equipo respondió en 10,9 s; con unos 20.000 caracteres de entrada respondió
en 99,2 s. El tiempo de espera del gateway no se probó con esa duración.

El límite inicial de 4096 rechazaba los turnos reales de WhatsApp: el del
2026-12-24 a las 11:50 tenía 21.185 caracteres, pasó a CPU y tardó 177 s. Con
16384, el modelo ocupa 3.550.509.792 bytes, todos en VRAM. Una petición por el
proxy de producción con 5.405 tokens y 12 herramientas sintéticas respondió por
la RTX en 3,77 s. Respaldo previo a ese ajuste:
`/var/lib/karen/backups/gpu-context-20261224T160029Z`.

Despliegue solo de `server_inference_proxy.py`, con reinicio de `karen-inference`.
Respaldo: `/var/lib/karen/backups/gpu-fallback-20261224T154514Z`.

## Turno del usuario y conversación

OpenClaw añade tras el mensaje de WhatsApp un bloque interno con rol `user`,
delimitado por `<<<BEGIN_OPENCLAW_INTERNAL_CONTEXT>>>`. Hasta el 2026-12-24 el
recorte para la GPU conservaba ese bloque como último turno y descartaba el texto
del usuario, por lo que Karen solo saludaba. Ahora aparta el bloque, trabaja con
el turno real y lo repone al final.

El historial y las herramientas se conservan mientras la petición completa no
supere 36.000 caracteres. Por encima, se usa el perfil breve si aplica y se recorta
el historial. Prueba por el gateway real, sin envío a WhatsApp: cinco turnos por la
RTX, con entre 5.573 y 7.530 tokens de entrada, y Karen recordó lo dicho antes.
Respaldos previos: `/var/lib/karen/backups/gpu-carrier-20261224T161142Z` y
`/var/lib/karen/backups/gpu-history-20261224T161228Z`.

## Notas y memoria en cada turno

En modo GPU, el proxy consulta `/var/lib/karen/knowledge/index.sqlite` antes de
llamar al modelo y añade al mensaje, solo en esa petición, los fragmentos que
coinciden. El índice reúne la réplica de Obsidian y la memoria de Karen
(`MEMORY.md` y `memory/*.md`, bajo el prefijo `Memoria de Karen/`). Se excluyen las
notas con posibles credenciales, las carpetas ocultas y la narrativa generada
(`DREAMS.md`, `memory/dreaming`).

La búsqueda es por palabras, no por significado. Un turno sin tema conocido no
añade nada. Las preguntas sobre proyectos incluyen el registro completo y nombrar
un proyecto añade su ficha. Los turnos automáticos no se modifican. La ruta CPU
mantiene su consulta anterior, que solo se activa con palabras como «obsidian».
Hindsight añade hasta dos notas halladas por significado; véase [HINDSIGHT](HINDSIGHT.md).

Respaldo: `/var/lib/karen/backups/vault-context-20261224T161937Z`.

## Guardar recuerdos

El plugin `integrations/openclaw-memory-note`, instalado en `/opt/karen-memory-note`,
ofrece `memory_note`: añade una línea a `memory/AAAA-MM-DD.md`. El modelo solo elige el
texto; no puede cambiar la ruta, editar ni borrar. Límites: 400 caracteres por nota y
40 notas por día. Rechaza textos con posibles credenciales, aunque el modelo los
reformule. El filtro es conservador y no puede garantizar que detecte todas.

En modo GPU, si el mensaje empieza por «recuerda que», «anota», «apunta», «memoriza» o
«no olvides que», el proxy deja solo esa herramienta. Con todas disponibles, Qwen 4B
buscaba recuerdos en vez de guardar. En CPU depende de que el modelo la elija.

Si el dueño no pidió guardar nada, `memory_note` solo propone. El plugin detecta además
frases personales duraderas y añade «¿Lo guardo?» a la respuesta de WhatsApp, con las
palabras literales del dueño. Solo un «sí» claro del dueño, antes de una hora, escribe la
nota; cualquier otra respuesta la descarta. No pregunta lo que ya consta en su perfil o
memoria. Requiere `hooks.allowConversationAccess` en la entrada del plugin.

Se desactivó `compaction.memoryFlush`: exige escritura general, que Karen no tiene, y
solo creaba notas vacías. El proxy también separa el bloque que antepone
`karen-pre-recall`, que impedía consultar las notas en mensajes con «recuerda».

Respaldos en `/var/lib/karen/backups/`: `memory-note-20261224T172404Z` (configuración e
instrucciones), `memory-request-*` y `memory-filter-20261224T173012Z`.

## Metas semanales

`server_goals.py`, instalado como `/opt/karen-tools/avisos/metas.py`, pregunta al dueño los
domingos a las 18:00. El plugin `integrations/openclaw-goals` apunta la respuesta sin pasar
por el modelo: líneas con el número de la meta o, si es texto libre, tras un «sí». Acepta
respuestas durante 48 horas. «Mis metas» devuelve el avance. Las metas y el avance están en
`/var/lib/karen/avisos/metas*.json`, fuera del repositorio.

## Escribir correos

`integrations/openclaw-mail` ofrece `mail_draft`: el modelo redacta y el programa muestra el
borrador exacto por WhatsApp. Solo «envíalo», del dueño y antes de 30 minutos, lo manda.
`server_mail_compose.py` obtiene la dirección de lo que escribió el dueño o de un correo real.
`server_mail_send.py` corre como `karen-mail-send`, con otro usuario y una credencial propia que
solo permite `gmail.send`; no reintenta y admite 20 correos al día. `KAREN_MAIL_ONLY_SELF=1`
limita el destino a la propia cuenta. En modo CPU no hay guía para elegir la herramienta.

## Evidencia

Evidencia real CT101 → PC: la inferencia por proxy devolvió `RTX lista` con
Qwen 3.5 4B, HTTP 200, 5.408 s total, 5.083 s carga, 267 ms prefill, 51 ms
generación y 4 tokens. Tras reutilizar el perfil breve revisado, otra petición
desde CT101, con la identidad existente de Karen y definiciones de herramientas
sintéticas grandes, respondió por el PC en 6.267 s y 30 tokens. Ollama reportó 2.990 MiB
en VRAM de 2.990 MiB de tamaño del modelo, contexto 4096. Prueba sin benchmark
y sin comandos `curl`, `ollama` o `nvidia-smi`. Tras aislar la clasificación del
último turno de un historial largo con 12 ciclos de herramientas, la prueba real
respondió HTTP 200 en 794 ms y 47 tokens; la VRAM siguió en 2.990 MiB. Después
se envió el texto exacto del aviso de contexto al proxy con un historial de 5
mensajes, dos bloques de sistema y 32 schemas de herramientas sintéticos grandes;
respondió HTTP 200 en 7.593 s. Antes del ajuste, CT101 registró
solicitudes GPU fallidas con 33.5–33.9k caracteres de historial y `gpu_unavailable`;
el endpoint privado y Qwen 4B estaban disponibles. Se añadió recorte de historial
GPU y una respuesta de error legible. La misma frase exacta del rechazo de
contexto se volvió a enviar por proxy con dos bloques de sistema, formato JSON,
`tool_choice:required`, historial y 32 schemas sintéticos grandes; respondió
HTTP 200 en 3.931 s. Tests locales: 11 pruebas del modo GPU OK.
Servicios inference, resident-relay y assistant activos; estado `gpu`.

Prueba de CS2: proceso activo, actividad 3D del juego de 13–23% en muestras
iniciales. Antes de descargar, `llama-server` reportaba ~3.682 MiB dedicados y
CS2 ~1.361 MiB; después, `llama-server` dejó de aparecer en el contador y
`/api/ps` ya no listó Qwen 4B. Esto confirma liberación observable del modelo.
El proxy de CT101 no tiene detector de juegos conectado, por lo que el cambio a
`auto` se hizo manualmente mediante el relay autorizado. No se enviaron mensajes
de WhatsApp. Después del juego, prueba real de CT101 → RTX con respuesta
`Karen lista.` en 6.576 s; Ollama `/api/ps` mostró 2.990 MiB en VRAM de 2.990 MiB
del Qwen 3.5 4B. Karen PET está abierta y se creó `C:\Users\Dayve\Desktop\Karen PET.lnk`.

Respaldo anterior: `/var/lib/karen/backups/owner-compute-mode-20261221T180906963560Z`.
Respaldo del ajuste final de contexto: `/var/lib/karen/backups/owner-compute-mode-20261221T203502273248Z`.

El publicador valida hashes actuales exactos y hace rollback si falla una
comprobación. Rollback manual: `python runtime/deploy/server/publish_owner_compute.py
--rollback <directorio-de-respaldo>`. No usar `publish_inference.py --upgrade`:
su lista de hashes no incluía el proxy personalizado instalado.

## Corrección del aviso de contexto GPU

Los registros sanitizados mostraron rechazos `gpu_unavailable` con 18.640,
20.242 y 33.899 caracteres de mensajes; dos casos tenían 3 mensajes y cero
resultados de herramientas. La causa es un overflow real en Ollama: el proxy
fija `num_ctx=4096`, y la compactación histórica preserva el sistema y schemas.
La prueba sintética previa no representó el encuadre corto que el dueño usa al
pegar el aviso. Cambio local: ese aviso exacto se clasifica como resumen de
texto sin herramientas; el texto original se restituye y cualquier petición con
acción conserva el paquete operativo. 13 pruebas del modo GPU pasan. El nuevo
despliegue y WhatsApp real todavía requieren verificación independiente.

Despliegue controlado posterior: 2026-12-21 21:26 UTC; respaldo
`/var/lib/karen/backups/owner-compute-mode-20261221T212639971887Z`. Servicios
`karen-inference`, `karen-resident-relay` y `karen-assistant` activos; modo GPU
conservado. Verificación real desde CT101 al proxy con el texto del aviso,
bootstraps de producción y schema sintético grande: HTTP 200, request ID
`1eed7499-96d4-439d-9f96-97798d64fef6`, `backend=pc-gpu`, Qwen 4B, 9.831 ms,
56 tokens de salida a 57,88 tok/s. Ollama PC reportó el Qwen 4B con 3.135.273.696
bytes de VRAM y contexto 4096. Esta es una inferencia real por proxy, no una
prueba de WhatsApp. Tras el despliegue no se generó un mensaje entrante nuevo;
no se afirma un round-trip de WhatsApp.

25 pruebas dirigidas de owner mode, queue e installer pasaron. La suite
`test_server_inference` conserva fallos ajenos a este cambio: 2 expectativas de
política incompatibles con la implementación actual y 1 error por módulo
`karen_gpu_optional` ausente en el checkout Windows. No se desplegó un cambio a
esa ruta.
