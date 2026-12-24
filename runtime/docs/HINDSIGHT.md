# Hindsight — estado verificado y operación

## Lectura en el chat y sincronización — 2026-12-24

**Lectura, desplegada.** En modo GPU, cada mensaje con tema consulta también el banco
`obsidian` con la clave de lectura de Karen (`96-hindsight-recall.conf`). Solo se usan
resultados con similitud de 0,45 o más cuyo hash coincide con la nota actual del índice
local; las versiones viejas se descartan. Si Hindsight no responde en 1,5 s, Karen sigue
sin él y lo reintenta pasado un minuto.

**Sincronización, activa.** `karen-hindsight-sync.timer` ejecuta una ronda cada cinco
minutos: sube notas nuevas o cambiadas, las verifica por hash y borra la versión
anterior. No escribe en Obsidian. Se detiene sin borrar nada si faltan de golpe más de
25 notas y del 10 %. Estado en `/var/lib/hindsight-migration/sync-status.json`.
No detecta cambios hechos a mano en el banco `obsidian`.

La identidad `obsidian-sync` solo lee, sube y borra en ese banco; el usuario autorizó
su clave permanente (`/etc/karen-hindsight/sync.key`). Para retirarla: deshabilitar el
timer, quitarla de `gateway-keys.json` y reiniciar la pasarela.

Primera ronda: 184 subidas, 26 versiones viejas borradas, 0 fallos, 700 notas en 375 s.
Respaldos en el servidor Docker: `backups/20261224T165048Z.dump` y
`backups/sync-20261224T165052Z`.

## Copia semanal de las notas de Karen en la PC

La tarea de Windows «Karen - Copia semanal a Obsidian» se ejecuta los domingos a las
10:00, o al volver a estar disponible la PC. Lee por SSH `MEMORY.md` y `memory/*.md` y copia lo nuevo o
cambiado en `Karen Asistant/Memoria del servidor`. No borra, no sobrescribe ediciones
del usuario y omite notas vacías o con posibles credenciales. No incluye
`DREAMS.md` ni `memory/dreaming`, que son narrativa generada.

Código en `deploy/desktop/mirror_karen_memory.py`, instalado en
`C:\Tools\karen-memory-mirror`. Historial y versiones anteriores en
`Documents\Respaldos\karen-memoria`. El índice de Karen guarda una sola vez las copias
idénticas.

## Estado — 2026-12-12

Hindsight 1.3.2 funciona en sombra, con PostgreSQL pg17/pgvector y embeddings
multilingües CPU. No reemplaza MemoryStore, OpenClaw, las conversaciones Mindspace ni
NoteGuardian. No hay ingesta automática, reflect automático o consolidación activa.
El cliente optativo permite importar lotes revisados y consultar cada banco.
La adopción automática sigue pendiente de calidad y rendimiento suficientes.

Dashboard: https://192.168.100.115:19443. Dashboard y grafo verificados en Chromium.
Clave local del administrador: .private/hindsight-access/dashboard.key, fuera de Git.
CA: .private/hindsight-access/root-ca.crt. HTTPS privado usa una CA local; el navegador
necesita confiar en ella para evitar el aviso. No se modificó la confianza global
del PC. Los clientes Python validan certificado con esa CA, sin verify=False.

Fuentes oficiales: [repositorio](https://github.com/hindsightai/hindsight),
[instalación](https://hindsight.ai/oss/developer/installation),
[configuración](https://hindsight.ai/oss/developer/configuration),
[MCP](https://hindsight.ai/oss/developer/mcp-server).
Versión publicada el 2026-12-10; imágenes fijadas por digest en
[compose.yaml](../deploy/hindsight/compose.yaml). Sin actualizaciones automáticas.

## Infraestructura y aislamiento

- Nodo de servicios: 192.168.100.241, CT101 Docker sin privilegios,
  IP 192.168.100.115, dos vCPU y 4960 MiB RAM. Instalación /opt/karen-hindsight.
- Nodo Karen: 192.168.100.242, CT101 192.168.100.41. No confundir ambos CT101.
- Datos PostgreSQL: /opt/karen-hindsight/postgres, SSD Lexar 512 GB/local-lvm.
  SMART antes y después del corte: PASSED, sectores reasignados=0, CRC=0, 48 °C.
  No se utilizó el disco SATA secundario. Espacio libre actual del guest: 8,2 GiB.
- Servicios db, hindsight, gateway y web activos. PostgreSQL healthy.
  Enlace karen-hindsight-link y timer karen-hindsight-backup activos/habilitados.
- Solo web publica 192.168.100.115:19443. API y PostgreSQL no publican puertos.
  No se añadió NAT, regla de router, dominio público o clúster.
- Red de datos Docker interna 172.30.45.0/24; web tiene además red frontal.
  Caché de modelos persistente, HF_HUB_OFFLINE=1. CPU y RAM limitadas por servicio.
- Ollama permanece en loopback. Enlace SSH entre servidores, con clave dedicada,
  usuario remoto sin shell hindsight-link y PermitOpen 127.0.0.1:11435 únicamente.
  Servicio local hindsight-tunnel sin privilegios, credencial systemd y host key fija.
  No depende del PC ni deposita claves root en Hindsight.
- Gateway principal, routing, modelos instalados, WhatsApp, agenda y horarios intactos.
  Se reinició solo el proxy para añadir la ruta de memoria, no OpenClaw.

Los nodos no se reiniciaron durante la interrupción eléctrica: uptime posterior
19 horas y seis días respectivamente. Servicios y datos seguían disponibles al
retomar. Esto demuestra continuidad durante la interrupción del cliente; no es una
prueba de recuperación tras apagado eléctrico abrupto de esos nodos.

## Inferencia y permisos

Ruta aditiva /hindsight/api/chat en el proxy de Karen, con credencial exclusiva.
Solo Qwen 3.5 4B, salida JSON/esquema conservada, texto, CPU y contexto 16384.
Ollama /api/ps confirmó size_vram=0. No se descargaron nuevos modelos generativos.
Los embeddings locales paraphrase-multilingual-MiniLM-L12-v2 usan CPU;
trust_remote_code=false. Reranking RRF, sin otro modelo generativo.

Una inferencia de memoria concurrente, un slot worker. Prioridad 4 dentro de la
misma admisión de Karen; conversaciones pendientes de usuario pasan primero.
Una llamada ya iniciada no se interrumpe: retain puede ocupar CPU unos 110 segundos.
Por eso no se habilita ingesta automática. Sin llamadas LLM para sincronizar o animar.
Retain asíncrono, chunk 1000 caracteres y salida máxima 1536 tokens. Recall low,
512 tokens; recuperación temporal automática deshabilitada para evitar otra llamada.
Reflect: base de cuatro iteraciones, low reduce a dos; hechos world/experience,
sin buscar observaciones/mental models deshabilitados, contexto máximo 8192,
respuesta solicitada de 512 tokens, límite global 768. Observaciones y consolidación
automática deshabilitadas globalmente y por banco; refrescos automáticos apagados.

| Banco | Escritura | Lectura | Recuerdos actuales |
|---|---|---|---:|
| karen | Karen / administrador | Karen / administrador | 5 |
| aqua | Aqua / administrador | Aqua / administrador | 0 |
| rebecca | Rebecca / administrador | Rebecca / administrador | 0 |
| shared | Solo administrador | Los tres agentes / administrador | 0 |
| obsidian | Administrador; importador temporal ya revocado | Karen / administrador | 2586 fragmentos, 542 notas |

QA se conserva separado en qa-hindsight-20261212: cuatro hechos sintéticos.
Ninguna identidad de agente posee la clave administrativa upstream. El proxy de
memoria expone solo retain/recall/reflect con presupuestos fijos. Dashboard es acceso
administrativo; no dar su clave ni la clave upstream a agentes o modelos.
Auditoría de gateway en logs Docker: actor, banco, acción, estado, duración y UUID;
no consultas, contenido, credenciales o cabeceras. Rotación 10 MiB por archivo, tres
archivos. Agentes sin socket Docker o rutas para modificar esos registros.

## Ingesta incremental y Obsidian

Migración documental posterior verificada: 542 notas en banco privado obsidian,
siete excluidas por posibles credenciales y cinco vacías. Adjuntos conservados por
elección del usuario. Sin extracción LLM por nota; importador cerrado y credencial
revocada. Resultados y backup restaurado: [OBSIDIAN_MIGRATION.md](OBSIDIAN_MIGRATION.md).

Registros: ID, autor, origen, fecha con zona, contenido y reviewed=true. Estado
source_reported, nunca hecho verificado por repetición. Hash de revisión exacta y
UUID idempotente; operaciones separadas por banco, conservando UUID Karen previos.
Revisar antes de enviar: filtro de patrones de secretos complementa la revisión,
no detecta todos los datos privados posibles. No ingerir credenciales o archivos de
configuración. No se copian SQLite abiertos ni todo el vault.

Primera ingesta real: una sección técnica ya indexada del proyecto Karen en Obsidian,
revisada antes de enviar al banco Karen. Conservó origen y fecha; produjo cinco
hechos. Recall encontró evidencia OpenClaw y metadatos de procedencia correctos.
Reintento devolvió el mismo UUID; comparación antes/después confirmó fuente intacta.
No se cambió NoteGuardian ni se escribieron notas. Exportador exige entrada ya
indexada, hash actual coincidente, ruta permitida y salida fuera del vault.
No refresca índices, descubre carpetas nuevas o amplía permisos. Los comentarios
anteriores de esa fuente siguen siendo datos reportados, no políticas operativas.

CLI en runtime (para un cliente autorizado con su propia credencial):

```powershell
python -m hindsight_memory.client --token-file RUTA_CLAVE --ca-file RUTA_CA --bank karen recall "Consulta"
python -m hindsight_memory.client --token-file RUTA_CLAVE --ca-file RUTA_CA --bank karen import RUTA_JSONL
```

import solo valida/vista previa; --apply envía el lote. Máximo diez registros,
128000 bytes por archivo y 2400 caracteres por registro. Revisar todo el lote antes
del primer envío. Para reflect cambiar recall por reflect; su coste actual es alto.
No hay fallback cloud ni SDK adicional. Código listo también para otros clientes,
pero no se conectó automáticamente a todas las sesiones o chats Mindspace.
En CT101 Karen: módulo en /opt/karen-tools/hindsight_memory; clave exclusiva y CA
bajo /etc/karen-hindsight, revisión bajo /var/lib/karen/hindsight-review.

## Pruebas, rendimiento y límites

- 22 contratos locales correctos: límites CPU/esquema, deduplicación por banco,
  procedencia/fechas, secretos, auditoría sin payload, autenticación/aislamiento,
  fuente Obsidian obsoleta/no autorizada, Biblioteca y residentes existentes.
- Servicio real: retain asíncrono, reintento idempotente, recall y reflect con Qwen4B.
  Extracción sintética: cuatro hechos fieles, cero adiciones observadas, negación
  conservada. Cuatro preguntas encontraron la evidencia esperada. Muestra pequeña;
  cada respuesta recuperó varios hechos: no es precisión@1 ni una evaluación general.
- Retain: ACK 37 ms y finalización 110,47 s. Recall: 79–118 ms. Reflect final correcto
  y fundamentado: 174,504 s. No habilitar reflect automático con este hardware.
- Fecha de evento conservada en texto, pero campos temporales estructurados vacíos
  en ese corpus: calidad temporal pendiente antes de promoción automática.
- Primer reflect falló: low reducía dos iteraciones a una, sin recuperación.
  Otro intento buscó observaciones inexistentes. Corregidos presupuesto y fuentes;
  el resultado final ejecutó recall y citó evidencia. No se alteró el modelo para ello.
- HTTPS validado con CA, acceso de los tres clientes, bloqueo de otro banco, lectura
  compartida, escritura compartida rechazada y patrones de secretos rechazados.
  Tras retomar, Karen devuelve datos propios; Aqua/Rebecca vacíos, sin filtración.
- Dashboard y grafo reales: cuatro nodos sintéticos y API graph 200. Sin errores JS.
  Upstream muestra un aviso Unauthorized causado por una consulta anterior al login;
  después del login las peticiones protegidas devuelven 200. No se ocultó ese aviso.
- Corrección y eliminación reales en banco temporal chunks, sin llamada LLM. Banco
  de prueba CRUD eliminado. Son pruebas CRUD, no otra evaluación de extracción.
- Persistencia tras recrear todo este stack, datos/modelos offline y recuperación
  comprobadas. No se apagó Proxmox para provocar una pérdida de energía.

Recursos reales, 302 muestras entre 20:35 y 21:07 UTC:

| Contenedor | Pico RAM MiB | CPU mediana / pico (% de un núcleo) |
|---|---:|---:|
| Hindsight API + UI | 1424,4 | 0,48 / 99,95 |
| PostgreSQL | 69,0 | 0,15 / 13,18 |
| Gateway | 17,4 | 0,01 / 13,06 |
| Web TLS | 17,7 | 0,00 / 7,02 |

Picos por contenedor no son simultáneos. Monitor temporal detenido al retomar.
Antes: guest usado 1453 MiB, disponible 3506, swap 0. Después: usado 2447 MiB,
disponible 2512, swap 89 MiB. Otros servicios seguían activos; no es un AB causal.
La referencia FTS sintética del harness no representa latencia productiva anterior.
Falta comparación controlada con memoria vigente y corpus amplio. No se afirma una
mejora de velocidad o precisión respecto a ella. CPU de inferencia bajo carga no se
muestreó; última muestra en reposo fue 0%. Qwen residente: 3661616904 bytes, VRAM=0.

## Backups, recuperación y reversión

Backup diario a las 03:20 America/Santo_Domingo, con hasta cinco minutos de dispersión.
pg_dump custom, hash y pg_restore --list; sin inferencia o parada del servidor.
Sin borrado automático de backups. Último: backups/20261212T210800Z.dump.
Restaurado en base aislada y comparado por banco: Karen=5 y QA=4, nueve filas iguales.
Se eliminó solo la base temporal de restauración. Credenciales, CA y claves SSH se
conservan aparte con permisos restrictivos; el dump no reemplaza su recuperación.
Backup en mismo SSD: falta copia cifrada a un destino físico independiente sano.

Comandos en el Docker guest, no en Proxmox:

```sh
cd /opt/karen-hindsight
docker compose ps
systemctl is-active karen-hindsight-link karen-hindsight-backup.timer
sh backup.sh
```

Restaurar primero en otra base nueva con createdb y pg_restore --no-owner. Comparar
conteos/procedencia y operaciones, no sobrescribir la base viva como prueba.
Detener solo este proyecto con docker compose down, sin -v, para retirarlo.
Conservar postgres, model-cache, tls, backups y credenciales. Deshabilitar únicamente
sus unidades link/backup. En Karen, retirar solo el despacho /hindsight/api/chat y
el drop-in 95-hindsight.conf cuando no haya inferencia activa; reiniciar solo proxy.
Comparar fuente viva con respaldo /var/backups/karen-hindsight antes de editar;
no restaurar un archivo viejo encima de cambios posteriores. Originales no dependen
de este stack. No hay push.

## MCP y siguientes acciones

MCP nativo está deshabilitado; prueba autenticada initialize devuelve 404.
Su clave nativa abarca todos los bancos. Evaluación: no entregarla a Codex u otros
clientes por comodidad. El nuevo puente acotado /mcp/memory está probado y mantiene
cero clientes registrados; véase [NEURAL_OBSERVATORY.md](NEURAL_OBSERVATORY.md).
No se modificó configuración MCP de Codex ni hooks Obsidian.

Pendientes: corpus amplio y fechas/contradicciones; AB controlado con memoria actual;
medición CPU de inferencia en carga; ventana de ingesta que no demore al usuario;
copia cifrada independiente; conexión automática de clientes solo tras aceptación.
La memoria actual sigue operativa durante estos trabajos.
