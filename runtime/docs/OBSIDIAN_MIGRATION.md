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

Reanudación prevista en CT101 Karen: /var/lib/karen/hindsight-migration/progress.json.
Unidad karen-hindsight-obsidian-import: solo procesa el snapshot explícito, no observa
ni ingiere notas nuevas automáticamente. STOP en ese directorio pausa el trabajo.
No retirar bancos ni datos para reiniciar. Los adjuntos siguen en la bóveda.

Al terminar: verificar conteos, checksums, búsquedas y aislamiento; crear y restaurar
backup aislado; registrar resultados y exclusiones reales aquí. No afirmar migración
completa mientras haya documentos pendientes, errores o exclusiones sin explicar.
