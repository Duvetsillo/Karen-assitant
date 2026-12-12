# Hindsight — instalación en sombra y continuidad

## INTERRUPCIÓN POR CORTE ELÉCTRICO — 2026-12-12

El usuario pidió frenar, guardar y apagar su PC. No continuar trabajos ni reiniciar
servidores hasta una nueva sesión. Este bloque prevalece sobre checkpoints previos.

Comprobado antes del corte: Hindsight 1.3.2 y PostgreSQL pg17/pgvector en Docker del
nodo de servicios (CT101, 192.168.100.115). Dashboard HTTPS LAN:
https://192.168.100.115:19443. Acceso privado y CA en el checkout, directorio ignorado
.private/hindsight-access; no copiar sus claves a documentación o Git.
Cuatro bancos karen/aqua/rebecca/shared y banco QA separado. API administrativa y
PostgreSQL sin puertos LAN; gateway por agente, compartido de escritura administrativa.
Red de datos interna; solo web tiene red frontal. Embeddings multilingües CPU con
caché persistente y HF_HUB_OFFLINE=1. Imágenes fijadas por digest en Compose.

Retain Qwen3.5:4b real: cuatro hechos sintéticos correctos, negación conservada;
cuatro consultas encontraron la evidencia esperada (79–118 ms). Ingesta asíncrona
unos 110 s. Reflect final correcto y fundamentado en 174,504 s, tras ajustar fuentes
fact_types world/experience, exclude_mental_models=true y cuatro iteraciones base
(low las reduce a dos). No habilitar reflect automático: coste CPU alto.
Fecha del evento recuperable en texto; campos temporales estructurados vacíos en QA.
Muestra pequeña: no equivale a precisión general o aprobación de producción.

Persistencia tras recrear stack verificada. Backup custom restaurado en base aislada,
cuatro filas iguales; base temporal eliminada. Timer diario de backup activo a las
03:20 America/Santo_Domingo, sin inferencia. Backup en mismo SSD: no cubre fallo físico.
Corrección y eliminación reales verificadas en banco temporal chunks, sin LLM.
Dashboard y grafo visibles en Chromium: cuatro recuerdos, API graph 200, cero errores
JS; upstream conserva un aviso Unauthorized de la petición anterior al login.
Seis comprobaciones HTTPS con CA validada: acceso propio/compartido, bloqueo cruzado,
rechazo de secretos y API administrativa no accesible con token de agente.

Primera ingesta real incremental: UNA sección técnica de Obsidian, ya indexada y
revisada, en banco Karen; origen y fecha preservados. Recuerdo reportado por fuente,
no autoridad ni permiso. Última verificación: mismo UUID al reintentar, fuente sin
modificación, cuatro resultados con procedencia correcta y evidencia OpenClaw.
Sin escanear/reindexar vault ni modificar NoteGuardian. Resto de memorias sin migrar.
Cliente CLI y exportación revisada en hindsight_memory; originales siguen activos.

Consumo observado: API ~963 MiB en reposo, ~1,29 GiB durante QA; PostgreSQL ~37–51
MiB, gateway ~17 MiB, web ~12 MiB. Ollama informa size_vram=0 y contexto16384.
Última muestra CPU de procesos fue en reposo (0%); picos de carga pendientes de resumir
desde /opt/karen-hindsight/metrics.jsonl. No afirmar pico CPU de inferencia sin medir.

Pendiente al retomar: comprobar alimentación/SSD y salud tras el corte real; NO es
el mismo ensayo que recrear contenedores. Detener monitor propio creando
/opt/karen-hindsight/metrics.stop si sigue activo. Revisar acceptance.json,
reflect-retry.json, crud-result.json y restore-result.json en ese directorio.
En Karen: /var/lib/karen/hindsight-review/verified-result.json confirma última ingesta.
Crear backup posterior a esa ingesta, verificar servicios y documentos finales.
MCP evaluado pero deshabilitado: clave nativa es administrativa; no darla a Codex o
agentes. Falta puente MCP con alcance equivalente antes de registrarlo.
No se sustituyó memoria productiva ni habilitó ingesta automática. No push.

Últimas pruebas locales: 16 contratos iniciales correctos; tras adaptador Obsidian,
10 pruebas Hindsight/Biblioteca correctas. Cambios finales de configuración y etiqueta
administrativa aún requieren cierre de regresión. Preservar cambios ajenos de retratos,
mapa y estilos sin commit. Reversión básica al final de este documento; comparar proxy
vivo antes de retirar solo el hook, nunca restaurar todo encima de cambios nuevos.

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
