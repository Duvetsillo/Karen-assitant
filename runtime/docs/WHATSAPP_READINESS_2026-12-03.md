# Recuperación del canal y preparación matutina — 2026-12-03

## Incidente observado

El usuario pidió un mensaje de prueba y después retiró esa petición, priorizando
eficiencia y recepción matutina. Los intentos devolvieron `No active WhatsApp Web
listener`; el gateway informó `OUTBOUND_DELIVERY_QUEUED`. Un error de envío no
demuestra ausencia de cola: se inspeccionó antes de reintentar o recuperar canal.

Había dos entradas de esa prueba, ambas pendientes, sin comienzo de dispatch.
Se verificó su texto específico y se retiraron usando la API instalada
`moveToFailed`, como usuario del servicio. No se modificaron otras entregas.
Comprobación final: cero entradas de prueba pendientes. No se enviaron nuevas
pruebas después de la cancelación y no existe recepción humana confirmada.

El canal estaba vinculado y el servicio activo, pero sus reintentos fallaban con
`file_lock_timeout` / «Another process owns this WhatsApp connection». El sidecar
de bloqueo de la cuenta existente era un archivo regular vacío, con 10,19 horas
de antigüedad, sin descriptor propietario en ningún proceso y con flock adquirible.
El SDK conserva locks sin metadatos porque no puede acreditar su propietario;
por ello la reconexión automática no avanzaba.

## Recuperación verificada

Se comprobó ruta, tipo, tamaño, antigüedad e inode, se adquirió exclusión y se
preservó ese archivo inválido en respaldo privado 0600 antes de retirarlo de su
ubicación de lock. No se tocaron credenciales, vinculaciones ni permisos del
producto. No se reinició ni detuvo el servicio y no se pidió otro QR.

El reintento normal del gateway recuperó la conexión. El lock nuevo contiene
metadatos JSON válidos y PID propietario vivo. Dos consultas posteriores al
gateway confirmaron WhatsApp vinculado, running y connected, sin último error.
Ollama y asistente permanecen activos y habilitados. La operación es evidencia de
esta incidencia concreta: no autoriza retirar automáticamente locks desconocidos
ni locks con propietario vivo o actividad no explicada.

## Matutino y eficiencia

Tarea matutina habilitada y próxima ejecución verificada:
**2026-12-04 07:00:00 -04:00, America/Santo_Domingo**. Mantiene el identificador,
destinatario y entrega `announce` por WhatsApp. Los otros tres horarios también
siguen activos, sin duplicación de IDs.

Código de eficiencia publicado en **8012c8e** e instalado por hash. Los cron no
incluyen `--cognitive`: selección, datos y formato se resuelven por código y no
ocupan la cola de Ollama. Previsualización real del mismo modo programado en
SQLite temporal, sin transporte: **6,011 s**, cinco eventos íntegros, fuentes sin
fallos y cero solicitudes de modelo. 63 pruebas específicas correctas.

Esto acredita preparación de configuración, fuentes y conexión actual, no la
recepción de una ejecución futura. Sigue pendiente confirmar el mensaje de las
07:00 y la prueba física con Windows apagado. No se creó un monitor nuevo ni una
segunda rutina matutina. Estado diario, cron y cola del gateway siguen siendo
los mecanismos persistentes existentes.

## Recuperación WhatsApp — 2026-12-06, 23:22 -04:00

Canal vinculado pero detenido con desconexión terminal 405. Doce intentos
fallaron entre 01:55 y 02:00; el monitor omitía reinicios. El matutino de
07:00 ejecutó correctamente su comando, pero la entrega quedó `not-delivered`
por `No active WhatsApp Web listener`. Incidente anterior al cambio solo 4B.
Recuperación mediante RPC existente `channels.start` para whatsapp/default:
`linked/running/connected=true`, `healthy`, `ready`, sin último error.
Sin reinicio de procesos, QR, modificación de credenciales o envíos de prueba.
Los cinco cron existentes siguen habilitados; matutino siguiente 2026-12-07
07:00 America/Santo_Domingo. Recepción humana y ejecución futura pendientes.
No se afirma causa definitiva del 405: las consultas actuales de versiones
Baileys/Web devolvieron revisiones diferentes; el canal reconectó sin parche.


## Saludo WhatsApp y nombre — 2026-12-06

Corregido USER.md privado del servidor: nombre preferido Dayver. No se publica
el perfil personal en Git. Respaldo privado dayver-greeting-20261206-233530.
El saludo de 23:23 tardó 291,047 s de extremo a extremo: 287,159 s en proxy,
280,100 s de prefill, 11.124 tokens y 55 mensajes. Envío WhatsApp 360 ms.
La cabecera directa `[WhatsApp +numero +1m fecha GMT-4] +numero: Hola` no se
reconocía. Parser acotado ahora exige número coincidente en cabecera/cuerpo;
citas, grupos, cabeceras desconocidas y solicitudes mixtas no toman el atajo.
22 pruebas de inferencia OK. Proxy real con formato WhatsApp e historial largo
sintéticos: 0,0049 s, cero tokens de modelo. No es medición WhatsApp de extremo
a extremo; siguiente saludo humano pendiente. Solo 4B conservado y canal healthy.
Preguntas generales aún pueden necesitar prefill largo: este cambio resuelve
la ruta de saludos, no acredita una mejora general de latencia.
