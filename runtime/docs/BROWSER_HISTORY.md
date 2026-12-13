# Browser Companion — historial completo disponible, versión0.3.0

## Estado comprobado — 2026-12-13

El usuario autorizó importar todo su historial anterior disponible hasta la fecha.
No volver a preguntar por el período. Las exclusiones de privacidad siguen vigentes.
Todavía no se leyó el perfil personal: falta cargar la extensión en Edge y aceptar
sus permisos desde la interfaz del navegador. Instalar dependencias por sí solo
no concede el permiso History ni recupera datos eliminados por Edge.

Servidor actualizado192.168.100.115, panel
https://192.168.100.115:19443/browser/digital/. No reinició PG/Hindsight, no cambió
modelos, proxy CPU, horarios o integraciones. Nuevo respaldo anterior al incremento:
`/opt/karen-hindsight/backups/browser-history-all-20261213T162042Z`.
El volumen existente tenía7,98GiB libres antes del cambio; no es una prueba SMART.
Cuota administrativa250000 registros; no se asigna esa cantidad en RAM al iniciar.

Dispositivo Edge individual provisionado,90 días, dominios `@public-filtered`,
fuentesmanual/history. Sin consentimiento activo ni acceso a marcadores. Clave
privada separada del dashboard, guardada en archivo root0600 del servidor y en
`.private/hindsight-access/edge-browser-companion.json` local, ignorado por Git.
La memoria Hindsight del dispositivo sigue siendo una opción separada del popup.

## Cambios funcionales

- Alcance público HTTPS explícito, mostrado en lenguaje claro. Sigue bloqueando
  correo, banca, localhost/LAN/intranet/Tailscale, credenciales y workspaces privados
  para captura automática. Sin formularios, cookies, contenido de páginas ni incógnito.
- Consentimiento vinculado por hash a origen, clave, dominios, fuentes, caducidad y
  retención. Cambiar el alcance lo invalida. Reconectar al mismo período conserva
  su límite histórico original, evitando rechazar pendientes antiguos autorizados.
- Más de5000 páginas: dividir el período por fechas observadas, con solapamiento
  de1ms y UUID de visita estable. Sin límite global de50000 visitas en el cliente.
  Cada paso revisa hasta1000 visitas y prepara hasta100 eventos, cola200/lotes25.
  El servidor mantiene una cuota explícita: si se alcanza, pausa y exige revisión.
- Si más de5000 páginas comparten el intervalo mínimo que puede separar la API,
  informa `paused_limit`, nunca historial completo. Conserva cursor sin URLs.
- Recuperación: backoff15s hasta15min; reintento manual posible, sin perder la cola.
  Rechazos de lote/cuota/autorización se muestran y pausan; no bucle silencioso.
- Conteo de cuota una vez por lote, duplicados confirmables incluso con cuota llena.
  Consultas/panel siguen limitados y paginados; no se carga el historial completo.
- Progreso sin URLs/títulos/consultas enviado al servidor: fechas, estado, contadores
  y ventanas. Siempre `browser_reported`, `complete_history_verified:false`.
  Revocar elimina ese progreso junto a los registros canónicos.
- CLI root `python -m browser_companion.admin`: origen exacto, clave propia, respaldo
  de política y emparejamiento0600. No imprime la clave ni activa captura.

La API soportada busca páginas por última visita y obtiene visitas por URL.
No promete historia borrada, perfiles ausentes ni retención ilimitada del navegador:
[documentación oficial History](https://developer.chrome.com/docs/extensions/reference/api/history).
Durante un trabajo se congela el extremo final; después continúa incrementalmente.
Retención actual del servidor:14 días desde recepción, incluso si la visita tiene80 días.

## Verificaciones

77 Python y28 Node correctos. Cubre autorización, privacidad, cuota, hash de alcance,
reanudación, ventanas, descartes, memoria y regresiones de resúmenes existentes.
`qa/verify_browser_companion.cjs`: manifestproducto0.3.0, perfil temporal, TLSfixture,
consentimiento, sincronización, pausa, caída/reinicio, corrección, borrado/revocación,
sin erroresJS. No se cambió confianza TLS global.

`qa/verify_browser_history_api.cjs`: API History real de Chromium con2 URLs públicas
sintéticas y1 URL excluida, sembradas solo en un perfil temporal. Dos visitas únicas,
dominio excluido filtrado antes de getVisits, captura del producto inactiva. El
fixture predeclara History; no prueba la aceptación de permisos del Edge personal.

Servidor real por HTTPS: visita sintética de80 días recibida con alcanceall,
reintento sin duplicado, dominio sensible bloqueado, progreso guardado sin afirmar
cobertura, consulta personal sin QA. Dispositivo sintético revocado/retirado;
auditorías conservadas. Ninguna prueba leyó historial personal ni llamó Ollama.

## Instalación y punto de reanudación

Paquete local `.private/releases/browser-companion-edge-0.3.0.zip`, SHA256:
`04207B2DB46821B15A182E35C39B03C83E66C9CDE3604330CB4CF35E0A52DE2D`.
Carpeta descomprimida de mismo nombre, o `runtime/browser_companion/extension/`.
IDestable `ogaafgekcaegnpncbkgcnljaablmhfld`.
[Pasos de Edge](../browser_companion/extension/INSTALL_EDGE.md).

Siguiente paso manual: Edge/extensions, cargar esa carpeta y aceptar permisos
del navegador. Después emparejar con clave individual, revisar alcance, elegir
Todo disponible y consentir. Validar progreso/contadores y procedencia reales en
el panel antes de afirmar importación terminada. No leer archivos internos History
ni desactivar avisos HTTPS para evitar el permiso.

Repetir pruebas solo si cambió código o hay un fallo nuevo. Reanudar con Gitstatus,
este archivo y el checkpoint Obsidian; conservar los cambios ajenos de retratos/
Mindspace. Publicación solicitada:26 commits acumulados más12 incrementos reales
de esta etapa; verificar remoto antes de declarar subidos. No commits vacíos.

## Reversión

Pausar/revocar desde extensión y panel. Conservar el historial original de Edge.
Detener solo browser/browser-guardian, comparar fuentes posteriores y restaurar
sus archivos/política del respaldo indicado. No revertir PG/Hindsight ni cambios
ajenos; la migración consent.grant_hash es aditiva. Al volver a una versión anterior,
revisar dispositivos/consentimientos: no reactivar alcances anulados por un rollback.
No restaurar datos borrados desde backups antiguos sin revisar revocaciones.
