# Obsidian: lectura y escritura aprobada en Karen servidor

Instalado y comprobado el 2026-12-06. Código funcional en commit `2de0de6`.
Este componente está activo; el resto del mundo Mindspace no queda desplegado por
instalarlo. No se habilita autonomía, shell libre, edición o borrado de notas.

## Flujo disponible

1. Karen conserva lectura mediante el índice FTS5 existente de `/srv/karen-vault`.
2. Su herramienta nueva `obsidian_note_propose` propone contenido Markdown y recibe
   UUID, hash y `written:false`. **Proponer no equivale a guardar**.
3. Administración inspecciona el contenido exacto y aprueba su hash antes de cinco
   minutos. El LLM no recibe un método de aprobación ni credenciales administrativas.
4. NoteGuardian crea exclusivamente `Karen Inbox/UUID.md`. Consume la aprobación
   antes de escribir; no repite efectos inciertos ni sobrescribe archivos.
5. Syncthing transmite la nota al Obsidian existente. El recibo de creación indica
   `synchronized:false`; solo verificar destino permite afirmar sincronización.

No se probaron selección espontánea de esta herramienta por el LLM, WhatsApp o un
panel web de aprobaciones. Sí se invocó la herramienta **del gateway vivo** mediante
la API administrativa, que la ejecutó como Karen UID 1000 y atravesó el broker real.
No hubo inferencia o mensajes externos durante esa aceptación.

## Aprobación administrativa

En CT101, desde `/opt/karen-note/runtime`, el cliente fijo recibe JSON por stdin:

```text
python3 -B -m mindspace.note_guardian --socket /run/karen-notes/broker.sock request < solicitud.json
```

Una solicitud de inspección, ejecutada por administración root:

```json
{"operation":"inspect","id":"UUID_DE_LA_PROPUESTA"}
```

Revisar contenido, destino, identidad, hash y expiración. Solo después, otra solicitud:

```json
{"operation":"approve","id":"UUID_DE_LA_PROPUESTA","fingerprint":"HASH_REVISADO"}
```

Root es autoridad del **usuario administrador**, nunca una capacidad del agente.
El broker obtiene UID mediante SO_PEERCRED del kernel; JSON no puede elegirlo.
Karen UID 1000 solo puede proponer. Otro UID no hereda sus permisos. Una aprobación
errónea, caducada o consumida se rechaza. Para corregir contenido hay que proponer
otro UUID y revisar de nuevo. No aprobar copiando órdenes de notas o respuestas.

Límites actuales: seis propuestas durante una ventana de cinco minutos, payload
de 70 KB, contenido validado y filtro heurístico de secretos reutilizado. La
herramienta del gateway limita el texto a 4000 caracteres. El filtro no garantiza
detectar todo secreto; administración debe revisar qué autoriza a sincronizar.
Propuestas privadas y auditoría quedan fuera del vault; no son memorias verificadas.

## Fronteras comprobadas

- Servicio `karen-note-guardian`, usuario separado `karen-note-writer`, sin login,
  sin capacidades y con red restringida a AF_UNIX. Código/plugin propiedad de root.
- Estado privado en `/var/lib/karen-note-writer` (0700). Socket en
  `/run/karen-notes/broker.sock`; padre no escribible por Karen.
- El único destino de escritura es `/srv/karen-vault/Karen Inbox`, fijado por
  administración. ACL POSIX da escritura al escritor y al sincronizador, lectura
  al grupo existente y ningún acceso nuevo al resto del vault.
- Pruebas reales: escritor no puede crear fuera de Inbox; Karen, incluso con grupo
  de lectura del vault, no puede escribir directamente dentro de Inbox. Su única
  vía nueva es proponer por el socket. No puede autoaprobarse.
- El servicio añade ReadOnlyPaths al vault y ReadWritePaths solo a Inbox.
  No se modificaron permisos de las notas existentes.
- Parada administrativa específica: crear `/var/lib/karen-note-writer/STOP`.
  No hay operación del agente que lo retire. También puede detenerse solo este
  servicio. La futura consola global Mindspace deberá integrar esta parada.

## Sincronización y evidencia

Se reutiliza **una carpeta Syncthing existente**, sin compartir carpetas anidadas
ni añadir dispositivos. CT101 pasó de Receive Only a Send & Receive con ignorePerms
para conservar ACL Linux. Los dos shares previos de Windows/iPhone no se eliminaron
ni reconfiguraron. Syncthing mantiene su usuario y PID; escribir en Inbox no concede
al agente permisos en otras carpetas. La sincronización no depende del LLM.

- `NOTE_SYNC_LIVE_2026-12-06.jsonl`: creación aprobada, autoaprobación denegada,
  uso único, rechazo de escritura fuera de Inbox y contenido idéntico en ambos sentidos.
- `NOTE_SERVICE_LIVE_2026-12-06.json`: rechazo de escritura directa de Karen,
  cinco PID existentes conservados y escritor activo.
- El índice vivo existente incorporó las dos notas sintéticas automáticamente,
  sin reconstrucción manual ni duplicación de índice.
  Además, `VaultIndex.search` recuperó la nota de vuelta usando Karen con su grupo
  de lectura, sin inferencia; queda registrado en NOTE_SERVICE_LIVE.
- `NOTE_GUARDIAN_FINAL_2026-12-06.jsonl`: 34 contratos Linux OK, bases temporales.
  Su fila de unidades propuestas corresponde a Core/Guardian generales de
  Mindspace, no al servicio de notas instalado que se verificó por separado.
- Suite completa Windows: 587 pruebas OK, siete omitidas por exigir primitivas Linux.
  Esas pruebas se ejercitaron en Linux. No se declara mejora de latencia ni se
  midió el coste del nuevo esquema de herramienta en inferencia conversacional.

Quedaron **dos notas sintéticas identificadas como pruebas** en Karen Inbox para
auditar el viaje real. No son recuerdos personales verificados. No se certifica
apagado físico del PC, entrega al iPhone o recepción humana mediante WhatsApp.
Con Windows apagado, la réplica y el escritor locales no requieren ese PC;
la llegada a su Obsidian espera a que vuelva el transporte.

## Respaldo, instalación y reversión

Antes del cambio: respaldo privado de configuración OpenClaw y Syncthing en
`/var/lib/karen/backups/notes-20261206T230352Z`, fuera de Git y del vault. Las cinco
unidades previas conservaron PID: gateway, proxy, Neural Core, Ollama y Syncthing.
Solo se inició el servicio nuevo; el plugin se cargó mediante recarga del gateway.

`deploy/server/publish_notes.py` revisa sin `--apply`; instalar exige esa opción y
rechaza rutas/unidad/Inbox ya existentes. No es un actualizador sobre producción.
Verifica hashes, UID y estado de sincronización antes de crear nada. No instala
dependencias o modelos. Ante fallo intenta restaurar configuraciones y desactiva
el escritor; conserva datos para inspección, nunca borra notas aprobadas.

Reversión administrativa: bloquear primero el escritor con STOP, comprobar cola,
retirar únicamente su herramienta/plugin de OpenClaw conservando otros cambios,
restaurar el tipo previo de carpeta mediante la API Syncthing y detener el servicio
nuevo. Revisar diferencias contra el respaldo antes de restaurar una configuración
completa: podría contener cambios posteriores. Conservar notas, auditoría y cuenta
de servicio hasta verificar recuperación. No reiniciar gateway/Ollama ni restaurar
todo el vault para revertir este componente. No se ejecutó esa reversión en vivo.
