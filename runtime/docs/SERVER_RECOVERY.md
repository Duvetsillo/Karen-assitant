# Recuperación de Karen en servidor

Referencias de partida: [auditoría en vivo](SERVER_AUDIT_2026-12-20.md),
[operación del servidor](SERVER_ASSISTANT.md), [Hindsight](HINDSIGHT.md) y
[protección del historial](BROWSER_HISTORY.md).

## Evidencia y criterio de salida

Los respaldos locales observados sirven para rollback puntual. La recuperación
integral requiere una copia fuera del SSD de CT101, con integridad comprobada
y restauración aislada. Ninguna tarea Proxmox para CT101 apareció en el
inventario. El almacenamiento `karen-data` estaba sin montar. Antes de usar
un destino, verificar su montaje real, capacidad, permisos y administración.
No escribir al directorio de un montaje ausente.

Identificar y respaldar en el orden acordado con el operador:

1. OpenClaw: estado SQLite consistente con WAL, identidades, configuración
   aplicable y trabajos pendientes. Mantener fuera del paquete de código los
   secretos y datos personales.
2. Guardian y Mindspace: bases, políticas efectivas, interruptores STOP,
   estado y registros de procesamiento necesarios para reconciliar acciones.
3. Obsidian: copia de la fuente autorizada, índice reconstruible y réplica.
   Syncthing puede replicar borrados y no sustituye una copia independiente.
4. Browser Companion y Hindsight: procedimientos de su host y manifest
   existentes. El snapshot Browser es consistente por SQLite y no ofrece
   atomicidad entre bases. Conservar revocaciones y STOP.
5. Credenciales: respaldos separados y cifrados con material de recuperación
   administrado fuera del repositorio y de los logs. Verificar acceso a la
   clave de recuperación y al destino antes del corte.

## Ensayo de restauración

- Empezar en una ubicación aislada y con espacio verificado. Identificar la
  versión del software, alcance del backup, época de revocaciones y base
  correspondiente a cada servicio.
- Verificar el manifiesto de integridad antes de abrir datos. Restaurar a un
  destino nuevo. Mantener desconectadas las integraciones externas,
  desactivados los cron y activos los bloqueos Guardian durante el ensayo.
- Abrir cada SQLite restaurada e inspeccionar `PRAGMA integrity_check`,
  esquema y metadatos mínimos esperados. En PostgreSQL, listar el dump y
  restaurarlo en una instancia aislada antes de certificar su recuperación.
  Reiniciar el entorno aislado y verificar que los estados se mantengan.
- Comparar cron, trabajos pendientes, permisos, identidad y última
  sincronización. Reconciliar entregas y acciones inciertas antes de
  habilitar canales. Una copia antigua no puede restaurar permisos revocados
  ni resucitar registros borrados sin el procedimiento de reconciliación.
- Registrar fecha, alcance, destino identificado sin credenciales, tamaño,
  integridad, punto recuperable y tiempo efectivo de recuperación. Aplicar
  retención únicamente tras aprobar y demostrar restauración. Un retorno a
  producción requiere aprobación independiente.

El contrato `qa.test_browser_backup` restaura un snapshot WAL en un segundo
árbol temporal, comprueba todos los hashes, los datos del punto de recuperación,
la política y el marcador STOP. El origen cambia después del respaldo para
comprobar que el restore recupera la versión anterior sin revertir el origen.
Los tres archivos del fixture son sintéticos. El procedimiento completo se
mantiene abierto hasta que haya destino independiente y ensayo integral.
