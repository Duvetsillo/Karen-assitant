# Migración documental Obsidian a Hindsight — 2026-12-12

Autorización: migrar la bóveda existente. El usuario eligió conservar adjuntos en
Obsidian y mantener referencias, sin procesamiento multimedia. Los originales,
NoteGuardian, sincronización y carpetas autorizadas no se modifican.

Banco documental privado obsidian, modo chunks, embeddings locales y sin extracción
de hechos, observaciones o consolidación. Evita miles de llamadas Qwen y conserva
Markdown completo, YAML, enlaces y fecha de modificación. No se presenta como una
extracción semántica completa ni se inventan entidades para el grafo.
Lectura por Karen/administrador; Aqua/Rebecca sin acceso a estas notas privadas.
Importer temporal limitado exclusivamente a ese banco; no posee clave administrativa.

El snapshot se prepara desde el índice ya autorizado del servidor, cotejando hash
contra el archivo. Solo Markdown UTF-8, sin enlaces de filesystem, rutas ocultas,
secretos detectados o archivos fuera del índice. Rechazos se registran sin copiar su
contenido. La orden de migrar toda la bóveda no concede acceso a credenciales.

Cada nota obtiene ID de revisión y UUID estables; ledger SQLite propio y snapshots
privados fuera del vault. Una operación asíncrona a la vez. La copia solo se marca
verificada después de comparar original_text y procedencia del documento almacenado.
Una desconexión reanuda el mismo UUID; datos corruptos detienen el trabajo.

Código: hindsight_memory.migration, bulk_protocol y bulk_gateway. Contratos iniciales:
nueve pruebas correctas, con vaults temporales, ACK perdido, contenido largo/CRLF,
referencias, secretos, permisos y caducidad. Transferencia real todavía pendiente.

Reanudación prevista en CT101 Karen: /var/lib/hindsight-migration/progress.json.
Unidad karen-hindsight-obsidian-import: solo procesa el snapshot explícito, no observa
ni ingiere notas nuevas automáticamente. STOP en ese directorio pausa el trabajo.
No retirar bancos ni datos para reiniciar. Los adjuntos siguen en la bóveda.

Al terminar: verificar conteos, checksums, búsquedas y aislamiento; crear y restaurar
backup aislado; registrar resultados y exclusiones reales aquí. No afirmar migración
completa mientras haya documentos pendientes, errores o exclusiones sin explicar.

## Checkpoint de transferencia real

Snapshot autorizado: 554 notas del índice existente. Se prepararon 542 documentos;
siete notas quedaron excluidas por posibles credenciales y cinco por contenido vacío.
No se copiaron sus contenidos al staging o Hindsight. Listado privado de exclusiones:
/var/lib/hindsight-migration/exclusions.json. Las dos notas Markdown fuera del índice
vigente conservan la exclusión original; no se amplía ese ámbito automáticamente.

Canario real con CRLF y referencias: original_text idéntico y procedencia correcta;
canario eliminado antes de transferir notas reales. Banco obsidian en modo chunks,
observaciones desactivadas, credencial limitada con 72 horas de vigencia. Lectura
solo por Karen/administrador, sin permiso de otros habitantes sobre esta bóveda.

La unidad ejecuta como hindsight-importer sin shell, 128 MiB y 25% de un núcleo,
sin acceso directo al vault ni al índice; procesa snapshots privados. Credencial
systemd, TLS validado y una operación asíncrona a la vez. Originales sin cambios.
El estado se ubicó fuera del directorio privado del Core para no ampliar permisos
ajenos. Se probaron 26 contratos locales y un reinicio real del importador después
de 91 documentos verificados; el UUID estable permite continuar sin duplicados.
Transferencia todavía en curso: leer progress.json para el conteo vigente.
