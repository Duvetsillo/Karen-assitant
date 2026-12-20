# Auditoría de Karen en servidor · 2026-12-20

Instancias auditadas por SSH: nodo Karen y su CT101, y el stack Hindsight del CT101 distinto de Datacenter para el inventario de respaldos. Repositorio
canónico `Duvetsillo/Karen-assitant`, base local `b9d7d44`. GitHub partía de
`d9c0820`. Tras revisar el diff y probar la agenda, se publicaron `36d9930` y
`b9d7d44` por avance rápido. Los cambios locales de Mindspace se preservaron.
Los repositorios históricos Core y Pet coincidían con las puntas remotas de
sus ramas activas (`0182a16` y `f9d0f24`).

## Inventario observado

- PVE 9.3.1. Ryzen 3 3100 de 4 núcleos y 8 hilos, 32 018 MiB visibles y
  28 964 MiB disponibles en la muestra. Sensores k10temp de 45 y 46 °C.
- CT101 en Ubuntu 24.04, sin privilegios, 6 vCPU, 24 576 MiB de RAM, 1 024 MiB
  de swap configurada y 23 600 MiB de RAM disponible en la muestra. El cgroup
  leído dentro del CT mostró límites directos `max`; el inventario de recursos
  usa la configuración del nodo. Disco raíz de 24 GiB, 79% ocupado y 4,8 GiB
  libres. Los discos reportaron 34, 41 y 44 °C. El disco de 44 °C devolvió un
  estado de salida SMART no nulo aunque la evaluación general decía PASSED.
  Proxmox informa `karen-data` sin montar. CT101 carece de montajes
  adicionales declarados. La fuente ext4 configurada en fstab no resuelve
  actualmente. Se requiere verificar ese almacenamiento antes de
  ampliar modelos, logs o retención.
- OpenClaw 2026.9.5, Node 24.22.1 y Ollama servidor 0.40.16
  (cliente 0.40.19). Activos gateway, proxy, Ollama, Syncthing, Neural,
  broker Browser, tres Guardian y servicios de Mindspace y residentes.
  Gateway `18789`, Ollama `11434`, proxy `11435` y UI Syncthing
  `8384` escuchan en loopback. Neural escucha en `8766` y la sincronización
  en `22000` en interfaces no limitadas a loopback. Inventariar el alcance
  de red efectivo antes de ampliar acceso.
- OpenClaw usa autenticación por token y modelo principal Qwen 3.5 4B.
  `toolSearch=false`. Ollama tiene 2B (2,7 GB), 4B (3,3 GB) y 9B (6,6 GB).
  Paralelismo 1, máximo 2 residentes, keep-alive de 10 min y contexto global
  de 16 384. Al inicio `ollama ps` devolvió cero modelos residentes.
- Gateway, proxy y Guardian de Mindspace usan cuentas sin privilegios,
  `NoNewPrivileges=yes` y `ProtectSystem=strict`. Gateway y SQLite propios
  tienen modo 0600, el árbol de OpenClaw 0700. Las credenciales de los lectores
  llegan mediante systemd. Se inspeccionaron permisos y opciones concretas,
  sin volcar credenciales. Los servicios seleccionados marcaron cero
  reinicios en la muestra. La inspección no cubre reglas de red o todas las
  allowlists del sistema.
- OpenClaw SQLite está en WAL, esquema 17, y contiene cron, recibos, cola de
  entregas, auditoría, dispositivos y registros de backup. Guardian tiene
  `audit` y `claims` en SQLite con journal DELETE. Se enumeraron esquemas
  sin consultar cuerpos de mensajes. La zona de CT101 es `America/La_Paz`;
  la agenda y cron de Karen usan `America/Santo_Domingo`. La aplicación
  mantiene esta última como zona canónica.

## Clasificación por alcance comprobado

| Componente | Clasificación | Evidencia y límite |
| --- | --- | --- |
| CT101, Ollama CPU y gateway | Operativo y verificado | Servicios, sockets y generación sintética sobre los tres modelos instalados. El trayecto desde la PC es SSH administrativo, sin uso de GPU remota. Aceptación con PC apagada pendiente. |
| Gmail e iCloud de lectura | Operativo y verificado | `karen-read health` en el contexto del usuario de servicio devolvió ambas fuentes disponibles. La prueba registró estados y recuentos. Quedan un correo relevante con referencia y evaluación funcional amplia. |
| WhatsApp y cron | Operativo y verificado para recibos registrados | 07:00, 13:00, 15:00 y 23:30 activos en hora de Santo Domingo, los cuatro últimos con `ok/delivered` y cero errores consecutivos. El aviso de correo marcó `ok/not-delivered`, cual no demuestra un fallo. Sin envío de prueba ni confirmación humana nueva. |
| Ruta `directAgendaRead` | Implementado, pendiente de validación real | Contratos de WhatsApp y agenda correctos localmente. El plugin está habilitado en el servidor, pero la opción directa no está presente y el lector instalado no expone ese subcomando. |
| Obsidian | Parcialmente implementado para la aceptación actual | Syncthing activo y API de salud HTTP 200. Índice SQLite con FTS5 y 583 notas registradas. Revalidar frescura y recuperación con referencia controlada, así como propuestas Guardian en el recorrido real. |
| Browser Companion | Parcialmente implementado | Broker activo y aceptación sintética previa documentada. Permiso de Edge personal y captura de extremo a extremo pendientes. |
| Mindspace | Parcialmente implementado | Núcleo y frontend responden en CT101. Autorización del broker verificada por HTTP 401 sin credenciales. Actividad real en UI y flujo de eventos pendientes. Los cambios preexistentes locales siguen fuera de esta entrega. |
| Guardian y residentes | Parcialmente implementado | Guardian y relay activos. Los contratos locales de Aqua y Rebecca pasan. No constan delegaciones recientes en la ventana de 24 h consultada y falta aceptación del recorrido completo. Conversaciones autónomas abiertas siguen fuera del alcance activo. |
| Contexto avanzado | Parcialmente implementado | Existen resúmenes, referencias, seguimiento y fuentes documentales. La cronología común, las relaciones de paquetes y la aceptación de conflicto de calendario siguen pendientes. |
| Carga de canal y reinicio controlado | Simulado en los escenarios aislados existentes | No hay aceptación física de WhatsApp bajo carga ni de recuperación completa del servidor para esta revisión. |
| Registro unificado de dispositivos personales | No implementado de extremo a extremo | Las identidades de OpenClaw y los clientes actuales no acreditan el registro de capacidades y revocación pedido para todo el ecosistema. |
| Almacenamiento `karen-data` | Defectuoso | Proxmox rechaza activarlo por ausencia de montaje. No se cambiaron discos, montajes ni red. |
| Backup y recuperación completos | Parcialmente implementado | Artefactos de rollback locales hasta 2026-12-19. Sin tarea Proxmox identificada para CT101, ni archivos CT101 en los almacenamientos de backup activos, ni registros en la tabla `backup_runs` de OpenClaw. En Datacenter, el timer Hindsight está habilitado y su servicio reportó éxito el 19 de diciembre. El dump de 10,6 MB coincide con su checksum y pg_restore pudo listar 231 entradas. Los cinco artefactos Browser coincidieron con el manifiesto. Falta copia independiente y restauración integral aislada. |

## Línea base de inferencia

Una petición por modelo, serial y sin modelo residente antes de cada llamada.
Entradas sintéticas iguales, CPU con 4 hilos, contexto 2048, temperatura 0,
máximo de 16 tokens, razonamiento desactivado y `keep_alive=0`. TTFT mide
hasta el primer fragmento de texto desde el cliente en loopback. La caché
de archivos del SO no se controló.

| Modelo | TTFT | Total | Carga Ollama | Tokens entrada/salida | Resultado |
| --- | ---: | ---: | ---: | ---: | --- |
| Qwen 3.5 2B | 7,502 s | 7,641 s | 7,109 s | 29/3 | Correcto |
| Qwen 3.5 4B | 4,643 s | 4,881 s | 3,840 s | 29/3 | Correcto |
| Qwen 3.5 9B | 18,837 s | 19,222 s | 17,396 s | 29/3 | Correcto |

Una suma correcta por modelo sirve como sonda de generación y carga. No
establece calidad relativa ni un orden de rutas. Se conserva el
[benchmark de seis rutas en la PC](TASK_ROUTING_BENCHMARK.md) como referencia
independiente. Allí, la agenda sintética determinista tardó 0,167 ms frente a
12,51 s del recorrido 4B de referencia. El tiempo de iCloud en CT101 y la
latencia WhatsApp no forman parte de esa comparación.

Referencias operativas
[Proxmox VE y LXC](https://github.com/proxmox/pve-docs/blob/master/pct.adoc),
[Ollama API](https://docs.ollama.com/api) y
[OpenClaw con Ollama](https://docs.openclaw.ai/providers/ollama/setup).

## Primer incremento de estabilidad

El diagnóstico ahora muestra los horarios de la declaración cron cuando el
esquema los ofrece, separa la disponibilidad de cron y almacenamiento y
agrupa diez comprobaciones en una llamada systemd. El lector sigue en
modo SQLite de solo lectura. Se ejecutó por stdin en CT101 y confirmó diez
servicios activos, los cinco horarios conocidos y 5 081 149 440 bytes libres
en el sistema de archivos de OpenClaw. No se instaló.

Comparación en CT101, cinco ejecuciones alternadas por versión, proceso
completo y salida descartada. El diagnóstico anterior con cinco consultas
systemd tardó 56,64 ms de mediana (55,47–58,52 ms). El agrupado con diez
unidades tardó 44,28 ms (43,87–44,63 ms). No se midió RSS por versión.
Esta medición no representa latencia del canal ni de inferencia.

El ensayo de Browser restauró los datos del WAL, la política, el manifiesto y
STOP en otro árbol temporal. El seguimiento matutino recuperó avisos pendientes
y usa recibos confirmados para evitar repetir el mismo estado; la aceptación
fue con SQLite e integraciones sintéticas, sin mensajes externos.

- Suite Python de referencia antes de los cambios: 725 casos, 11 omitidos y
  un fallo preexistente en seguimiento matutino. Versión final: 728 casos,
  11 omitidos y cero fallos en 95,105 s.
- Agenda y residentes: 10 pruebas Node correctas. Las ramas previas
  `codex/busqueda-local` y `codex/router-previo` se verificaron y publicaron
  en GitHub, sin incorporarlas a main ni instalarlas.
- Cambios publicados: auditoría `30c804a`, diagnóstico `a1e8681` y
  `5301080`, restauración Browser `cd33669` y seguimiento `a64b2d8`.
  La [guía de recuperación](SERVER_RECOVERY.md) recoge la validación restante.

La fase 1 sigue abierta por el destino independiente, la restauración
integral y la aceptación pendiente de cambios sensibles en servidor.
