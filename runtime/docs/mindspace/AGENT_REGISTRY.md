# Auditoría y registro de fundadores — 2026-12-06

Actualización 2026-12-11: los tres fundadores tienen puente de texto independiente
instalado y probado en CT101 con Qwen 3.5 4B. No equivale a migrar sus voces,
herramientas o memorias originales. Aqua solo posee la identidad breve comprobada
en su interfaz. Fuentes, permisos y límites actuales: [RESIDENTS.md](RESIDENTS.md).

El registro ejecutable es `runtime/mindspace/registry.json`. IDs permanentes:
`karen`, `aqua`, `rebecca`. Modelos, representación y voz no definen la identidad.
Objetivos propuestos no se convierten en herramientas, permisos o automatizaciones.

La tabla siguiente conserva el sondeo histórico del 2026-12-06; el estado operativo
actual es el indicado arriba y en RESIDENTS.md.

| Inteligencia | Fuente localizada | Estado comprobado en el sondeo inicial |
| --- | --- | --- |
| Karen | `C:/Users/Dayve/Documents/GitHub/Karen-assitant` HEAD inicial `8b389da`; `C:/karen` histórico | Servidor CT101 accesible; Ollama, proxy, asistente, Neural Core y réplica activos. 103 pruebas de servidor iniciales correctas. Puente Mindspace limitado verificado con inferencia real |
| Aqua | `C:/Users/Dayve/Desktop/NEW AI`, producto 4.0.0; sin Git utilizable en esa raíz | Código e instrucciones/README inspeccionados. Endpoint local esperado de su servidor no disponible en el sondeo; no se inició aplicación ni se cambió perfil. Adaptador Mindspace pendiente |
| Rebecca | `C:/Users/Dayve/Documents/ChatGPT/Rebecca`, HEAD `74677e9`, limpio | Fuente vigente localizada y diferenciada de la copia de traspaso. Backend local 4781 no respondió al sondeo. No se inició ni modificó; adaptador pendiente |
| Rebecca histórica | `Desktop/Rebecca-Traspaso/proyecto`, HEAD `8f2ae02`, cambios ajenos | Copia antigua, personalidad y código difieren. No usar para reemplazar la fuente vigente; no alterar sus archivos |

## Capacidades originales inspeccionadas

**Karen:** OpenClaw/Node coordina gateway, canales y cron; Python lee Gmail/iCloud,
contexto diario y perfil compartido; proxy Python con admisión/modelos CPU y réplica
Obsidian FTS5 de lectura. Memoria clásica Windows, voz/Pet y capacidades servidor
no son automáticamente equivalentes. No se modifica ningún contrato existente.
Las rutinas 07:00, 13:00, 15:00 y 23:30 `America/Santo_Domingo` continúan bajo su
configuración existente, sin crear cron nuevo o enviar mensajes de aceptación.

**Aqua:** Electron/React/TypeScript, Canvas 2D y OpenClaw. Sesión original
`agent:<agente>:aqua-desktop`; wrapper identifica a Aqua, sin un sistema de agentes
independiente comprobado. Historial pertenece al gateway; perfil `aqua-desktop`,
voz/recursos de Karen reutilizables, herramientas bajo permisos del gateway,
tareas/notas/recordatorios/Pomodoro locales, percepción con consentimiento y
despedida/apagado confirmado. README 4.0 describe cresta, máscara, ópticas y glitch
para traslados; PRODUCT-AQUA contiene dirección anterior turquesa/coral. La fuente
actual prevalece para describir implementación. Esas capacidades no están portadas
a Mindspace ni se presume disponible el antiguo proveedor cloud del gateway.

**Rebecca:** Electron/React, Node 24, Express y SQLite. El prompt actual la identifica
como Rebecca de Cyberpunk: Edgerunners, directa, leal, impulsiva y mordaz, con
sarcasmo/expresividad configurables y `emotion.mjs`. Conservarlo; no sustituirlo
por la personalidad genérica del traspaso. Chat Ollama NDJSON/cancelación, memoria
manual, herramientas de recursos/procesos/archivos con grants, voz Kokoro/Piper/
Qwen3-TTS/SAPI, Whisper, avatar/atlas, alertas y PWA están en su fuente/documentación.
No se ejecutó su suite, micrófono, voz o aplicación en esta tarea. Sus datos y
credenciales no se copiaron ni importaron. El futuro puente requiere modo local
forzado y herramientas sin vía directa que eluda Guardian.

## Inventario de infraestructura actual

Host Karen: Ryzen 3 3100, 4 núcleos/8 hilos, 32018 MiB visibles. CT101 Ubuntu,
**6 vCPU actuales**, 24576 MiB RAM, rootfs local-lvm de 24 GiB, unos 5,2 GiB libres
al inspeccionar, LXC sin privilegios. Ollama en loopback con qwen3.5:2b/4b/9b
instalados y ningún modelo residente al inicio. No se confirmó GPU dedicada.
No se cambia cuota, afinidad, red, modelos o residencia.

Segundo nodo `friday-datacenter` accesible e inventariado en lectura; varios CT
activos, incluido Ollama separado. No se crea clúster ni se usa como nuevo motor.
No se encontraron runtimes Aqua/Rebecca en las rutas acotadas inspeccionadas del
host Karen. No es una búsqueda exhaustiva de todos los discos/contenedores.

CT101 reside en SSD FORESEE; SMART global PASSED, reasignados y CRC cero en la
lectura realizada. Pruebas solo en almacenamiento temporal de ese rootfs. El disco
movies con historial SMART FAILED y errores E/S sigue excluido para memorias y
backups; sus 64 MiB montados no prueban salud. No se escribe en ningún HDD.

## Protección inicial

Referencia Git local `backup/mindspace-20261206` apunta a `8b389da`. Checkpoint de
documentos y diff ajeno en `.private/mindspace-baseline-20261206`, fuera de Git.
No se modificaron Aqua/Rebecca, datos de usuario o servicios instalados. No se
afirma haber restaurado integralmente el servidor ni probado apagado físico del PC.
La modificación previa de `install_inference.py` y JSONL ajenos se conservan sin
incluirlos en el incremento.
