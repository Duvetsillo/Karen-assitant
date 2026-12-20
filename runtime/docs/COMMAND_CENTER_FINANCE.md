# Centro de mando y finanzas de Karen

## Estado del primer incremento

El Centro de mando es una vista alternativa en `/command-center/` del observador
Neural. Reutiliza el flujo SSE `/events` de solo lectura. Los archivos estáticos
conservan la política de origen y CSP del observador. La vista muestra CPU, RAM,
modelo y estados de gateway/Ollama cuando están presentes en el contrato. Al
vencer la muestra o perder el flujo retira las lecturas. La topología expresa
los componentes lógicos del despliegue: seleccionar un nodo muestra lo que
realmente se puede observar. El trabajador RTX y la actividad individual de
Karen, Aqua y Rebecca todavía carecen de esa conexión.

El teclado y la navegación abren módulos. Consultas breves como «mis gastos»
o «mis servidores» seleccionan el panel por reglas locales. El micrófono se
solicita por acción explícita y dibuja su señal en la sesión local, sin grabar,
transmitir ni transcribir. Se detiene al cerrar, ocultar o cancelar la prueba.
La prueba usa loopback, o un origen seguro cuando se prepare el acceso remoto.
Voz bidireccional, progreso de investigación, agenda, correo, finanzas,
notificaciones, permisos, historial, dispositivos y automatizaciones requieren
sus contratos autorizados. Las vistas sin contrato muestran su estado vacío.
PET, Mindspace y WhatsApp conservan sus puntos de entrada.

El motor financiero es una vista previa independiente de Gmail y del scheduler.
Procesa un formato de avisos determinista de emisores reservados `.invalid`,
guarda los campos normalizados y la referencia de correo en SQLite cifrado
mediante Fernet y conserva evidencia alternativa para contradicciones. La clave
se recibe del llamante y no se almacena en el archivo. El módulo requiere la
biblioteca `cryptography` cuando se abre el registro cifrado. No instala
dependencias ni abre una base por sí solo.

El ensayo cubre consumos, compras internacionales, pagos de tarjetas,
transferencias, reembolsos, suscripciones, comisiones, intereses y facturas en
el formato sintético. Distingue pagos de tarjeta, separa DOP, USD y EUR y
genera un registro mensual parcial con bruto, devoluciones, neto y comisiones.
Agrupa bruto por banco, tarjeta (dentro del banco), tipo y comercio. Los
importes son decimales exactos. Los CSV y Markdown de vista previa contienen
totales agregados por moneda y se devuelven en memoria. El cálculo del
período vence el primer día de mes en `America/Santo_Domingo`; no hay cron ni
entrega activados. El prototipo carece de adaptadores reales, corrección
manual, exportación XLSX/PDF y conciliación con estados de cuenta.

## Integración y límites de acceso

| Componente existente | Uso |
| --- | --- |
| Observador Neural | Telemetría y fases del proxy sin textos de usuario. Conservar su alcance. Ningún dato financiero se publica en sus rutas SSE o estáticas. |
| Gmail de servidor | Reutilizar `GmailReader`, paginación acotada y OAuth de lectura. La autorización de Gmail abarca el buzón; Guardian y un filtro explícito de cuenta, etiqueta, remitente verificado y período deben limitar la ingestión efectiva. El remitente presentado por un correo solo no concede confianza. La cuenta, banco y período del primer piloto requieren autorización específica. |
| Guardian, SQLite y Core | Reutilizar sus políticas y auditoría de metadatos. Una política determinista habilitará capacidades distintas de lectura, corrección, eliminación, exportación y entrega. La tabla de finanzas será de ámbito restringido al Core con clave de servicio fuera de la base, rotación y restauración aislada comprobadas. |
| Hindsight y Compute Fabric | Dejar fuera los datos financieros identificables y los correos completos. Si se prueba extracción ambigua, usar datos mínimos en el modelo local del servidor tras autorización específica. Rebecca recibe solo los campos necesarios para conciliar. Aqua consume agregados o datos enmascarados bajo el alcance aprobado. |
| OpenClaw | Reutilizar el cron original para nuevas capacidades una vez autorizadas. Recibo persistente por mes y destino para evitar envíos repetidos. Probar falta de respuesta y consultar el recibo antes de reintentar. |
| Biblioteca de Karen | Prefijo autorizado `Finanzas/AAAA/MM/`. Aprobación para escritura y sobrescritura. Separar exportaciones sensibles del conocimiento compartido y de la réplica general. Usar metadatos en logs, sin importes, comercios, credenciales o identificadores completos. |

La previsualización solo demuestra cifrado por registro y reapertura con la
clave. El recuento de filas y las fechas del contenedor cifrado no quedan
ocultos. Para datos reales, custodiar las claves fuera de Git y de los logs,
proteger base, WAL y copias, verificar permisos de lectura y evaluar retención
y borrado. Full PAN, CVV, PIN y OTP se descartan antes de cualquier persistencia
o inferencia. El motor no tendrá capacidades de pago o transferencia.

Referencias de los contratos [lectura Gmail](https://developers.google.com/workspace/gmail/api/auth/scopes),
[paginación Gmail](https://developers.google.com/workspace/gmail/api/reference/rest/v1/users.messages/list),
[cifrado autenticado de Fernet](https://cryptography.io/en/latest/fernet/) y
[registro de datos sensibles](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet).

## Fases y criterios de aceptación

1. Incorporar la vista alternativa y validar telemetría, navegación,
   desconexión, consentimiento y responsive con un observador de prueba.
   Aprobar un adaptador por formato y período, con ejemplos redactados.
2. Ingestar con `gmail.readonly` y alcance explícito de Guardian. Verificar
   esquemas de correo y procedencia, registrar fuente original mediante
   referencia opaca y evitar cuerpos completos. Una coincidencia exacta de
   fuente o referencia verificada permite deduplicar. Parecido de importe,
   fechas y comercio crea un candidato para revisión; debe admitir compras
   genuinamente repetidas. No crear transacciones a partir de un resumen
   que carezca de líneas verificables.
3. Conciliar notificaciones, comercios, plataformas, reembolsos y extractos.
   Implementar cambios auditados y revocación; incluir fecha del cargo,
   fecha de liquidación, últimos cuatro dígitos, tipo local/internacional,
   moneda e importe de liquidación comprobados, categoría, estado, confianza
   y fechas de corte/vencimiento cuando estén documentadas. Un cambio de
   autorización puede suspender consultas y entregas. No reconstruir la
   historia sin una ventana explícita ni calcular FX, saldos o cargos ausentes.
4. Añadir clasificación aprobada, conciliación asistida por Rebecca, alertas
   de posibles duplicados y tendencias con cobertura comparable. Consultas
   por período, tarjeta, comercio y categoría desde el Core. Exportar XLSX,
   PDF, CSV y Markdown a la ubicación aprobada. Los textos externos se
   exportan como datos protegidos contra fórmulas y markup. Verificar
   apertura de los archivos, controles de acceso, borrado y recuperación.
5. Preparar el informe mensual anterior y la entrega WhatsApp aprobada
   después de probar deduplicación, cambio de año, formatos y cobertura real.
   Presentar informe parcial mientras falte conciliación de extractos.
6. Conectar navegación contextual al estado autorizado del Core: eventos de
   investigación, residentes, permisos, agenda, correo, memoria, red,
   capacidad y tareas. Consumir eventos tipados con caducidad. Los controles
   de dispositivos requieren acciones Guardian explícitas. Añadir voz
   bidireccional y cancelación reutilizando los contratos JARVIS, con
   verificación física y opt-in revocable.

La preparación del piloto mantiene el bloqueo de `karen-data` y de
recuperación integral. No se instaló el nuevo código en producción ni se
procesaron datos financieros reales. Para publicar la vista más adelante,
incluir `command_center/` en el paquete revisado del observador y probar
rollback, acceso y ausencia de rutas financieras públicas.

## Verificación · 2026-12-20

- 735 casos Python en 94,015 s, 11 omitidos y cero fallos. Diez pruebas Node
  de agenda y residentes correctas. Cinco contratos financieros cubren
  parser, cifrado, reapertura, deduplicación, contradicciones, totales y
  cambio de año en la zona configurada.
- Edge con observador de prueba: topología con selección, navegación de
  texto, modo compacto, expiración de métricas, permiso de micrófono
  simulado, visualización y apagado. Revisión de capturas a 1366 y 390 px.
- En CT101 se leyó una muestra real del observador existente por SSH.
  Esquema 1, backend conectado, gateway accesible, Ollama conectado y
  métricas de CPU/RAM presentes. La nueva ruta no se instaló allí.
- Commits de implementación: finanzas `1ec5965` y Centro de mando `db7be99`.
  Rama de trabajo local `codex/jarvis-desktop`.
