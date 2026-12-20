# Contrato propuesto del escritorio con el Core

## Identidad, memoria y bloqueo

El Core es dueño de identidad y memoria. El perfil `--desktop-client` funciona
en memoria local temporal, con preferencias de la interfaz guardadas aparte.
Para abrir un transporte al Core durante un incidente se requiere un alcance
servidor verificable de solo lectura. El cliente consulta capacidades por el
canal existente autenticado. Si el alcance falta, cambia o caduca, el cliente
sigue en modo local.

La capacidad de sesión efímera debe cubrir chat, archivos, historial, hooks,
herramientas y retención. El Core rechaza operaciones mutantes incluso cuando
un resultado web solicita cambios. La observación y el estado de turno se
entregan por eventos autenticados con identificación y cancelación por turno.
El Core registra sus propios tiempos de recepción, cola, primer token y
generación. El cliente registra despacho, primer texto, TTS y entrega con su
propio reloj monotónico.

Las escrituras de memoria se habilitarían después de la confirmación expresa
de que el almacenamiento está estable y de una restauración de prueba del
backup separado del disco de producción. Las credenciales de lectura y
escritura tendrían alcances distintos. Una caché opcional sería de lectura,
identificada como copia con procedencia, caducidad y revisión del Core.

## Memoria histórica y backup

Se conservan las bases clásicas en sus ubicaciones. Para una migración futura,
crear snapshot de lectura, inventario y hashes. El Core analiza el paquete
mediante `inspect-import` y `review-import`. La fecha, procedencia y evidencia
se conservan como datos reportados; el usuario aprueba cada promoción y
resuelve conflictos. Una repetición conserva los duplicados existentes.
La prueba de rollback usa bases temporales y una restauración aislada.

El backup nocturno cifrado sería una operación del servidor con una copia
opcional hacia la PC mediante el canal privado existente. Separar la custodia
de claves del almacenamiento de copias. Reusar una herramienta de backup con
cifrado autenticado y verificar restauración, hashes y permisos sin montar
destructivamente ni declarar la copia válida por su sola existencia.

### Verificaciones antes de levantar el bloqueo

| Caso | Resultado exigido |
| --- | --- |
| Almacenamiento o backup sin confirmar | Quedan deshabilitados el nombre de sesión persistente, la credencial de escritura y el importador. |
| Pérdida de conexión antes del ACK | El cliente marca el estado como desconocido y conserva el identificador de intento para consultar, sin repetir una escritura. |
| Restauración del backup | El Core abre una base aislada y coteja esquema, conteo y hashes de comprobación antes de aceptar producción. |
| Historial clásico con conflictos | La exploración enumera origen, fecha y hash. Cancelar la revisión conserva las dos fuentes. Repetir una promoción aprobada no crea otro registro. |
| Revocación o incidente recurrente | El servidor retira la capacidad de escritura en el canal existente. Conserva la evidencia de operaciones confirmadas y el cliente vuelve a estado temporal. |

El primer cambio de estado requiere la confirmación expresa del usuario. El
documento, una respuesta de modelo o un estado de salud por sí solos no
autorizan abrir ese paso.

## Préstamo de recursos

El adaptador del servidor seguiría usando `/health` y `/chat` del túnel actual.
El PC puede rechazar de inmediato con 503. El servidor termina el turno
normal por CPU sin reintento del mismo préstamo. Para trabajo en segundo
plano, la propuesta inicial es transcripción por bloques PCM16 mono a 16 kHz
con ID estable y 12 s máximos de audio por bloque.

| Respuesta | Interpretación |
| --- | --- |
| 200 | Texto efímero con el mismo ID de trabajo. El servidor decide qué hacer con el resultado. |
| 400 | Entrada o presupuesto inválidos. |
| 403 | Credencial ausente o función deshabilitada. |
| 409 | Mismo ID con audio distinto dentro de la ventana de idempotencia. |
| 503 | PC ocupada, retirada, trabajo cancelado o resultado no disponible. El servidor retoma su programación de fondo. |

Un trabajo activo cede la PC al recuperar actividad y al recibir una
solicitud interactiva. No hay cola en el PC. El backend tendría un turno de
chat independiente de la cola de fondo y validaría idempotencia más allá de
la caducidad local. Embeddings y consolidación seguirían propuestos hasta
disponer de modelos locales autorizados, presupuestos y persistencia del
servidor verificada. Cualquier comparación con CPU de CT101 requiere una
medición aparte con la misma entrada, carga y versiones.
