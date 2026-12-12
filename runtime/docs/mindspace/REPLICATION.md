# Réplica PC y servidor autoritativo

## Contrato

Se sincronizan conversaciones Mindspace por UUID y campos tipados, nunca archivos
SQLite abiertos. El servidor conserva la autoridad sobre respuestas, estados,
presencia, Guardian e inferencia. Cada agente mantiene su historial separado.
La base PC usa replica_jobs, outbox y páginas de sincronización, esquema versión 1;
rechaza bases de otras aplicaciones. No guarda credenciales en tablas.

La API GET /api/replica?offset=0&limit=25 exige el token de operador existente,
valida parámetros y devuelve una página de conversaciones con hash. La lectura
condicional evita transmitir páginas iguales. No acepta SQL ni destinos externos,
no incluye archivos, índices, auditorías, notas, permisos o configuraciones.
No modifica el esquema o registros de la base del servidor.

La outbox PC persiste un mensaje explícito del usuario antes de enviarlo. Reintenta
el mismo UUID si se pierde la respuesta; World.submit existente impide repetir la
inferencia. Conflictos de contenido quedan separados, sin sobrescribir el servidor.
Karen se despacha antes de otros mensajes pendientes; las respuestas en curso no
se abortan. Cola máxima 32; lotes limitados y sincronización cada 15 segundos,
sin llamadas LLM para sincronizar. La paginación vuelve a comprobar hashes para
converger ante cambios concurrentes; no propaga borrados administrativos.

Sin conexión, el historial queda consultable y los agentes aparecen desconectados,
sin trabajos ni reuniones inventadas. Los mensajes ya aceptados conservan su estado
En cola, sin respuesta sintética. La UI deshabilita nuevos envíos hasta recuperar
la señal del servidor. Un STOP local evita reenvíos y cancela mensajes no enviados;
el STOP remoto sigue siendo el control autoritativo. Si la red falla no se afirma
que el servidor se haya detenido. No hay reactivación desde agentes.

## Ejecución PC

Desde la raíz canónica:

```powershell
& .\pet\scripts\start-mindspace-desktop.ps1
```

Usa el relay SSH existente, con host key verificada y destino fijo. Abre
http://127.0.0.1:8788/v4 y la clave privada en
runtime/.private/mindspace-desktop/operator.key. El token del servidor permanece
separado, fuera del navegador y de Git. Biblioteca/Obsidian reutilizan el índice
y ámbitos existentes del PC; no reindexan ni crean carpetas autorizadas.
Las vistas 8780/8784/8786 y el Pet conservan sus datos originales.

Karen PC puede abrirse con pet/scripts/start-local-client.ps1: valida Ollama local,
recupera únicamente la tarea Gateway existente si falta y conserva el perfil.
No conecta con cloud o CT101 como fallback ni cambia modelos, credenciales o tareas.

## Límites de esta sincronización

No es una fusión de todas las bases de Karen. Memoria clásica, sesiones OpenClaw,
voces, planes y bases privadas Aqua/Rebecca conservan sus formatos originales.
La portabilidad de recuerdos existente requiere revisión/hash y promoción explícita;
no se elimina ese control por sincronizar conversaciones. Obsidian conserva su
sincronización bidireccional previa y sus aprobaciones de escritura. La réplica no
concede herramientas ni acceso a memorias de otros agentes.

## Pruebas y recuperación

qa.test_mindspace_replication: siete pruebas con dos bases temporales y HTTP real,
inferencia sintética. Cubre desconexión/reinicio, ACK perdido, exactamente una
ejecución, cancelación/STOP, páginas condicionales, llegada desordenada, aislamiento
por agente, rechazo de base ajena y autenticación. El cierre de conexiones evita
dejar SQLite bloqueado en Windows.

Conservar el directorio privado PC y la outbox al actualizar. No reemplazar bases
ni perfiles por una copia del otro sistema. Para retirar la réplica, detener solo
el proceso mindspace.desktop; los datos del servidor y del Pet siguen intactos.
La ruta GET del servidor es aditiva y de lectura: retirarla no borra conversaciones.
La aceptación real, el commit instalado y sus límites se registran en TUNING_20261212.md.
