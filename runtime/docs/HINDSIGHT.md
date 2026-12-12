# Hindsight — instalación en sombra y continuidad

## Alcance y estado — 2026-12-12

Nuevo motor optativo. MemoryStore, OpenClaw, memoria Mindspace y NoteGuardian
conservan autoridad. No hay sustitución ni ingesta automática de conversaciones.
La habilitación de producción depende de extracción y recuperación medidas.

Fuentes oficiales consultadas: [repositorio](https://github.com/hindsightai/hindsight),
[instalación](https://hindsight.ai/oss/developer/installation),
[configuración](https://hindsight.ai/oss/developer/configuration).
Versión elegida: 1.3.2, publicada el 2026-12-10. Registrar digest instalado antes
de cerrar la aceptación; no actualizar automáticamente a latest.

## Auditoría y primer checkpoint

Nodo de servicios: Proxmox 192.168.100.241, CT101 Docker sin privilegios,
192.168.100.115, dos vCPU, 4960 MiB RAM; disponibles 3506 MiB antes del incremento.
No confundir con CT101 Karen del nodo 192.168.100.242, IP 192.168.100.41.
Raíz Docker sobre local-lvm de SSD Lexar 512 GB, no el disco SATA secundario.
SMART SSD: PASSED, cero sectores reasignados, CRC=0, temperatura 48 °C.
Espacio inicial en raíz del guest: 16 GiB disponibles. Otros contenedores siguen
en ejecución; no se han reconfigurado. No clúster ni reinicio de Proxmox.

PostgreSQL pg17/pgvector separado, sin puerto publicado, datos bind persistentes
en /opt/karen-hindsight/postgres. Imágenes/configuración en compose.yaml; límites
RAM/CPU explícitos. Embeddings multilingües CPU locales; reranking RRF, sin otro
modelo generativo. Red propia 172.30.45.0/24. Tras precarga de embeddings se debe
cerrar salida de red y fijar HF_HUB_OFFLINE=1; aceptación todavía pendiente.

Ollama se conserva en loopback. SSH LAN con usuario dedicado hindsight-link,
sin shell, clave exclusiva y destino permitido 127.0.0.1:11435. Servicio de enlace
sin privilegios en Docker guest. No se deposita una clave root en Hindsight.
Ruta aditiva /hindsight/api/chat dentro del proxy existente: credencial exclusiva,
Qwen 3.5 4B, formato estructurado conservado, CPU, contexto 16384, salida limitada,
prioridad 4 en la misma cola de Karen. No cambia el routing de las demás rutas.
El Gateway principal no se reinició. Respaldo previo del proxy en
/var/backups/karen-hindsight/server_inference_proxy.py; no restaurarlo encima de
cambios posteriores sin comparar.

Concurrencia global LLM=1; un slot de worker, retain asíncrono, recall low/512 tokens,
reflect hasta dos iteraciones y 768 tokens. Observaciones, auto consolidación,
refresco mental y MCP inicialmente deshabilitados. No hay pensamientos de fondo.

## Bancos y frontera de permisos

Cuatro bancos previstos: karen, aqua, rebecca, shared. Las credenciales de agentes
solo acceden a su banco y leen shared; solo administrador publica en shared.
La API original usa una clave administrativa interna, nunca entregada a agentes.
Gateway determinista expone únicamente retain/recall/reflect con presupuestos fijos.
No permite SQL, modificar configuración, crear bancos o abrir rutas administrativas.
Dashboard administrativo detrás de HTTPS LAN y clave propia; sin registro en proxy
público existente. Certificado CA local requiere confianza explícita en clientes.

Registros de ingesta requieren revisión, ID, autor, procedencia, fecha con zona y
contenido limitado. Deduplicación SHA256 y UUID de operación asíncrona determinista.
Patrones de secretos se rechazan antes de transmitir. El filtro no sustituye la
revisión humana de datos sensibles. Correcciones no se promueven automáticamente a
hechos; preservar origen y revisión. No copiar vaults completos ni índices privados.

## Pruebas y siguiente paso

Cuatro contratos locales correctos: deduplicación/procedencia/correcciones, rechazo
de secretos y registros sin revisión/fecha, límites CPU y esquema, bloqueo de acceso
cruzado antes de contactar upstream. Compose validado en guest. Proxy nuevo compila
y está instalado; descarga de imagen en curso. No declarar instalado el servicio
Hindsight hasta probar salud, operaciones, bancos, reinicio y restauración.

Reanudar: revisar /opt/karen-hindsight/pull.log, espacio y estado de descarga.
Levantar solo este proyecto Compose; habilitar enlace restringido una vez creada su
red. Verificar acceso real al LLM, extracción sintética en español, procedencia,
negaciones/fechas, recall/reflect, aislamiento y consumo. Mantener memoria actual.

## Respaldo y reversión

backup.sh genera pg_dump custom y hash sin detener PostgreSQL. Verificar restauración
en base aislada antes de habilitar timer. No borrar backups automáticamente. Un
backup en el mismo SSD no protege contra fallo físico; destino independiente sano
sigue pendiente hasta verificarse.

Reversión: detener exclusivamente el proyecto Compose karen-hindsight sin -v,
conservar datos/model-cache/backups/credenciales y deshabilitar su enlace/timer.
Retirar solo las cuatro líneas del despacho /hindsight/api/chat y el drop-in
95-hindsight.conf cuando la cola de inferencia esté vacía; reiniciar solo el proxy.
No restaurar bases anteriores. Memoria y canales originales no dependen de este stack.
