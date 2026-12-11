# Creación aprobada de eventos — 2026-12-11

Instalado en CT101: `karen-calendar-guardian.service`, identidad independiente
`karen-calendar-writer`, código root en `/opt/karen-calendar`, socket Unix
`/run/karen-calendar/broker.sock`. La herramienta `calendar_event_propose` está
visible en el catálogo nativo de OpenClaw. Solo Karen UID 1000 y root acceden al
protocolo: Karen propone; únicamente root inspecciona y aprueba el hash exacto.
No hay aprobación mediante instrucciones del modelo o de documentos.

Evento limitado a calendario real por nombre único, título, inicio/fin ISO con
offset explícito y duración máxima de un día. Sin invitados, recurrencia, URLs,
edición o borrado. El hash vincula identidad, acción, destino y contenido completo;
caduca a los cinco minutos y se consume antes de acceder a CalDAV. Ante resultado
incierto no se reintenta. Seis propuestas por ventana; ejecución serializada.
El PUT exige `If-None-Match: *` y solo HTTP 201 confirma creación. El destino debe
ser HTTPS/443 de iCloud. No depende del PC ni de inferencia para autorizar.

Reutiliza la autoridad determinista de notas en una instalación separada. El
servicio de notas existente no se sustituyó. Credencial systemd cifrada dedicada
`/etc/karen/icloud-calendar.cred`, solo account/password de iCloud; sin secretos
Gmail. No hay credenciales en el plugin, documentación o respuestas del modelo.
Filesystem restringido, sin capacidades, home/dispositivos privados y RAM 128 MiB.
La red permite HTTPS/DNS: no hay firewall por dominio a nivel de kernel. La cuenta
iCloud conserva autoridad del proveedor; el control create-only reside en código
root del broker y la condición HTTP, no en un scope CalDAV de creación exclusiva.

## Operación administrativa

Desde una sesión root autorizada de CT101, preparar JSON en stdin y usar:

```sh
cd /opt/karen-calendar/runtime
/opt/karen-tools/venv/bin/python -B -m mindspace.note_guardian --socket /run/karen-calendar/broker.sock request < solicitud.json
```

Inspección: `{"operation":"inspect","id":"UUID"}`. Revisar calendario, título,
fechas y zona del contenido; aprobar únicamente esos datos con
`{"operation":"approve","id":"UUID","fingerprint":"HASH_INSPECCIONADO"}`.
No proporcionar esta sesión administrativa al agente. El resultado de propuesta
`written=false` significa pendiente, nunca evento creado. La UI de aprobación
en navegador/Pet todavía no está integrada.

Parada externa: crear `/var/lib/karen-calendar-writer/STOP` como administrador o
`systemctl stop karen-calendar-guardian`. El agente no puede revertirla. Auditoría
en ese directorio: decisiones y hashes, sin cuerpos/secretos; propuestas contienen
datos del evento y están protegidas por directorio 0700.

## Evidencia y límites

16 pruebas Linux correctas, incluidas expiración, hash, identidad, consumo único,
parada, fallo incierto y condición HTTP. 630 pruebas runtime Windows correctas
(11 omitidas); las dos pruebas adicionales de paralelismo pasan en suite dirigida
de 62. Servicio real activo, plugin → socket comprobado como karen, autoaprobación
y hash erróneo rechazados. Lectura real de nueve calendarios con la identidad y
credencial dedicadas. Catálogo nativo confirma herramienta. Cero eventos creados.
La creación real en iCloud requiere una solicitud concreta aprobada y sigue
**pendiente de aceptación**; no se fabricó una cita personal para aparentar cierre.

Despliegue aditivo con respaldo `/var/lib/karen/backups/calendar-20261211T052827Z`.
No reinició gateway, inferencia ni cron. Rollback: detener/deshabilitar solo este
servicio y retirar su entrada/plugin/herramienta de la configuración preservando
otros cambios posteriores. No restaurar el JSON completo si hubo cambios nuevos.
Conservar auditoría; no borrar credenciales, bases o usuarios automáticamente.
