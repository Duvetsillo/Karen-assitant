# Obsidian en Hindsight — migración verificada

## Resultado — 2026-12-12

542 notas completas migradas al banco privado obsidian, con 2586 fragmentos para
búsqueda. Instantánea preparada a las 21:36:59 UTC del 2026-12-12; último documento
verificado a las 22:00:38 UTC. Total UTF-8 original: 2045032 bytes. No se modificaron
originales, permisos, NoteGuardian o sincronización. No se activó una sincronización
continua con Hindsight: nuevas notas o cambios posteriores requieren otro incremento.

El índice autorizado aportó 554 notas. Cinco estaban vacías y siete coincidieron
con patrones de posibles credenciales: no se copiaron. El listado privado está en
/var/lib/hindsight-migration/exclusions.json, sin valores de secretos. Otras dos notas
Markdown estaban fuera del índice: una ruta sensible y un archivo con codificación
no admitida por el índice UTF-8. No se recodificó con pérdida ni se eludió la política.
No se considera que todos los archivos del vault estén migrados.

El usuario eligió mantener adjuntos en Obsidian. Imágenes, audio, vídeo y otros
archivos permanecen allí; se conservaron los enlaces originales dentro del Markdown.
No se afirma haber interpretado contenido multimedia. Tampoco se importaron ajustes,
plugins, ejecutables, archivos ocultos o credenciales.

Abrir https://192.168.100.115:19443, seleccionar el banco obsidian y consultar
Documents o buscar recuerdos. La interfaz mostró los 542 documentos. Las notas son
documentos de fuente, no hechos verificados ni nuevas instrucciones para agentes.

## Cómo se realizó

Banco chunks con embeddings multilingües locales, sin extracción Qwen por nota,
observaciones ni consolidación automática. Se preservan Markdown completo, YAML,
referencias y fecha de modificación; autor no inferido. Fuente original cotejada
contra el índice; notas cambiadas o fuera de sus reglas se rechazan.

Snapshot privado fuera del vault, ledger SQLite y UUID de revisión idempotentes.
Una operación asíncrona a la vez. Cada copia se marcó verificada solo al recuperar
original_text de Hindsight, cotejar SHA256 y comprobar origen. La herramienta ahora
comprueba además todos los metadatos, incluidas fechas. Una corrupción detiene la
migración. Reintentar después de perder un ACK conserva el UUID y no duplica notas.

Lectura de obsidian: solo Karen y administrador. Aqua/Rebecca siguen sin acceso a
esta bóveda privada; su banco y shared mantienen sus permisos anteriores.
El importador tuvo una credencial exclusiva con máximo 72 horas y rutas acotadas;
se revocó al completar el trabajo. No se le entregó clave administrativa.

Ejecutó como hindsight-importer, sin shell, con credencial systemd, TLS validado,
128 MiB y 25% de un núcleo. Sin acceso al vault o índice durante transferencia:
solo leyó snapshots. La unidad quedó inactiva/deshabilitada, resultado success.
No hay procesos de migración pendientes. No se alteraron inferencia, WhatsApp o
horarios de Karen. El trabajo y los datos no dependen del PC principal.

## Verificación

- 27 contratos locales correctos: corpus temporal, texto largo/CRLF, referencias,
  deduplicación, ACK perdido, fecha corrupta, secretos, permisos y caducidad.
- Canario real: contenido y metadatos idénticos, luego eliminado.
- Reinicio real del importador tras 91 documentos; terminó con 542 IDs únicos.
- SHA256 del conjunto de IDs de origen y destino idéntico:
  4203d1ebcadffb28a48f633cf87233a9a89ea1b7bba463e5f13fc7099040ba37.
- Checksum de contenido cotejado para cada una de las 542 notas durante la copia.
- Cinco búsquedas reales: encontraron la nota esperada, origen y fechas correctos.
  Es una prueba de recuperación, no una evaluación general de precisión.
- Chromium: banco obsidian visible con 542 documentos, cero errores JavaScript.
- Hindsight no tuvo reinicios ni OOM durante la migración. Muestreo posterior:
  API/UI 1,234 GiB; PostgreSQL 200,6 MiB. Importador observado alrededor de 11 MiB;
  último tramo tras el reinicio consumió 14,819 segundos CPU, no toda la CPU del
  backend de embeddings. No se activó GPU del PC o servidor.

Respaldo posterior: backups/20261213T002815Z.dump (UTC; todavía 2026-12-12 en la
zona local), 11515870 bytes. Restaurado en base aislada con conteos iguales:
542 documentos/2586 fragmentos Obsidian, más los datos Karen y QA previos intactos.
Se eliminó solo la base temporal de restauración. No se repitió la ingesta para
probar recuperación. El backup sigue en el mismo SSD; copia cifrada independiente
es pendiente del despliegue original.

Evidencia sin contenido privado: [obsidian-migration-20261212.json](evidence/obsidian-migration-20261212.json).

## Continuidad y retirada

Estado privado: /var/lib/hindsight-migration/progress.json y migration.sqlite,
snapshots inmutables y exclusiones. Código: hindsight_memory.migration,
bulk_protocol y bulk_gateway. El ledger final registra verified=542, blocked=12;
sin pending, submitted o error. No borrar estos datos para repetir una operación.

Otra importación requiere preparación y aprobación del alcance, renovar credencial
acotada y habilitar explícitamente la unidad; no reutilizar claves administrativas
ni ampliar carpetas porque una nota las mencione. Retomar por UUID y cotejar fuentes
actualizadas; no reemplazar documentos o bases originales. No habilitar watchers
ni extracción masiva LLM como efecto lateral.

Para retirar el incremento, mantener importador deshabilitado y credencial revocada.
Los originales siguen en Obsidian y el banco importado persiste. Borrar el banco
sería una acción destructiva separada; no se hace al retirar código. Memoria anterior
permanece activa. Sin push; cambios ajenos conservados.
