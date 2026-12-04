# P2: descubrimiento de sincronización Obsidian

## Resultado: detener antes de configurar

El usuario exige soporte de carpetas anidadas y ordena detenerse si no existe.
La FAQ oficial indica que compartir una carpeta dentro de otra puede funcionar,
pero el anidamiento no está soportado, recomendado ni diseñado como función.
No se confundió posibilidad técnica con soporte. Se detuvo la implementación.

Fuentes primarias:
- [FAQ actual, carpetas anidadas](https://docs.syncthing.net/users/faq.html#am-i-able-to-nest-shared-folders-in-syncthing).
- [FAQ correspondiente al candidato Ubuntu 1.27.2](https://docs.syncthing.net/v1.27.2/users/faq.html#am-i-able-to-nest-shared-folders-in-syncthing).
- [Tipos de carpeta 1.27.2](https://docs.syncthing.net/v1.27.2/users/foldertypes.html).
- [Tipos de carpeta actuales](https://docs.syncthing.net/users/foldertypes.html).
- [Release oficial 2.1.7](https://github.com/syncthing/syncthing/releases/tag/v2.1.7).

Receive Only sí existe desde 0.14.50. No distribuye modificaciones locales, pero
no bloquea la escritura del proceso local ni elimina todo cambio en cada escaneo:
las modificaciones pueden persistir hasta Revert Local Changes o un cambio remoto,
que puede generar conflicto. La protección del sistema operativo sigue siendo
obligatoria para el objetivo solicitado; no está implementada en esta tarea.

## Descubrimiento real

| Elemento | Observación |
| --- | --- |
| PC | Windows 11 Home, versión 10.0.26200, build 26200 |
| Vault | Identificado mediante registro de Obsidian; ruta exacta y árbol solo en bitácora privada |
| Syncthing Windows | 2.1.7 instalado y ejecutándose; CLI y API local coinciden |
| Instancia Windows | Dos procesos padre/hijo; API activa confirma cero carpetas configuradas |
| GUI Windows | Configuración y listener TCP en 127.0.0.1:8384 |
| Karen | CT101 del host principal, Ubuntu 24.04 LTS Noble; no confundir con CT101 Docker antiguo |
| Syncthing CT Karen | No instalado; APT informa Installed: none |
| Candidato APT | 1.27.2~ds4-1ubuntu0.24.04.3 según caché local de Ubuntu; no se ejecutó apt update |
| Binario oficial | Última release consultada 2.1.7, con distribución oficial Windows/Linux; no descargada |
| Homelab antiguo | Dos hosts y sus catorce CT activos inspeccionados; sondas locales por nodo completadas |
| Reutilización | No se detectó ejecutable por PATH ni proceso Syncthing en esos CT; sin coincidencias Syncthing en Docker donde estaba disponible |

La búsqueda acotada no certifica inexistencia de binarios/configuraciones inactivos
fuera de PATH ni de instancias en equipos no inspeccionados. No se arrancaron CT/VM
ni se recorrieron archivos privados para buscarlas.

No existen Karen/ ni Inbox/ en la raíz inspeccionada. Existe una colección histórica
de documentación Karen; no se la convirtió en destino de escritura. Propuesta de
nombre, sin crear: Inbox/. Confirmación pendiente después de resolver el requisito
de soporte. No se diseñó ni implementó una alternativa a las carpetas anidadas.

## Carpetas, permisos y pruebas

| Carpeta solicitada | PC | Servidor | Estado |
| --- | --- | --- | --- |
| vault-completo | Send Only solicitado | Receive Only solicitado | No creada/configurada |
| karen-inbox | Send & Receive solicitado | Send & Receive solicitado | Nombre/rutas finales sin confirmar; no creada |

| Entregable | Resultado real |
| --- | --- |
| Backup completo | No ejecutado: la tarea se detuvo antes de instalar; sigue siendo requisito previo a reanudar |
| Permisos de Karen | Sin cambios; no hay vault montado/ACL ni garantía nueva de solo lectura |
| Ignore patterns | Ninguno aplicado |
| Simple File Versioning | No configurado |
| Vigilancia de conflictos | No instalada; sin notificaciones enviadas |
| PC a servidor, nota fuera de Inbox | No ejecutada por parada en fase 1 |
| Servidor a PC, nota en Inbox | No ejecutada por parada en fase 1 |
| Escritura prohibida en entorno de prueba | No ejecutada por parada en fase 1 |

No se instalaron paquetes, emparejaron dispositivos ni modificaron configuraciones
de Syncthing. La API local se consultó solo con GET y sin imprimir su clave.
Modelo, scheduler de resúmenes, runtime P0/P1, discos, router y puertos no cambiaron.
Solo se actualizó documentación técnica de P2 y su continuidad en Obsidian.

Pendientes: revisar el requisito de anidamiento con el usuario antes de continuar;
confirmar nombre dedicado; realizar y verificar backup completo antes de instalar;
después, si se autoriza un diseño compatible, ejecutar configuración, permisos,
alertas y las tres pruebas. El contenido que escribirá Karen permanece fuera de alcance.
