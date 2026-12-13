# Karen Browser Companion — incremento local verificado

Estado actual posterior: [fase2 productiva](BROWSER_COMPANION_PHASE2.md).
Este documento conserva la evidencia del piloto inicial; sus pendientes de
despliegue y aislamiento se resolvieron parcialmente en la fase2 enlazada.

Fecha:2026-12-13. Checkpoint inicial:e3e9582. Sin push ni despliegue.
No instalado en perfiles personales ni activada navegación real.

## Alcance y evidencia

Extensión ManifestV3 Chrome/Edge preparada; aceptación real en Chromium de prueba,
con el manifest del producto sin modificar y perfil temporal. Captura manual de URL,
título y búsqueda identificable, revisión previa y selección explícita; conexión
HTTPS real con dispositivo autorizado. Panel /digital/ para recuperar fuentes,
ver temas/hipótesis/proyectos autorizados, permisos, sincronización, corregir y borrar.

Historial opcional desde activación y marcadores seleccionados tienen código y
controles, pero su aprobación de permisos y temporizador no se aceptaron en un
perfil real. activeTab requiere invocar la extensión desde la barra del navegador;
esa interacción física aún no se probó. Descargas, contenido de artículos, lectura
DOM, investigación delegada y WhatsApp no conectados. No presentarlos como terminados.

Se reutilizan EventBus/EventJournal, Guardian/Audit/Database y el validador retain_item
existentes. Se añaden temas digital.activity.synced/deleted, solo metadatos, sin texto.
El bus y Guardian son instancias LOCALES del preview; no están conectados a las
instancias productivas. La composición en un proceso no acredita aislamiento OS.

No se localizaron Life Observatory o Universal Integration Registry en runtime/pet
inspeccionados. Se entrega panel acoplable y descriptor integration.json, sin inventar
registro o conexión. Hindsight: propuesta con reviewed=false usando el contrato
existente; no ingesta, recall contextual o consolidación automáticos. El importador
existente puede recibir un lote aprobado por separado; nunca usar una clave de
administrador en la extensión. La memoria productiva anterior queda intacta.

## Privacidad y límites

- Pausa por defecto y tras reinicio sin clave de sesión. Mostrar alcance de dominios,
  fuentes y caducidad antes de consentir; comprobar que no cambió al confirmar.
- Dispositivo provisionado por administración: UUID, origen exacto, hash de clave,
  dominios públicos exactos, fuentes autorizadas y caducidad de7 días. Máximo16.
- Clave del dispositivo solo en chrome.storage.session; operador distinto. Ajustes
  y cola en storage.local, acceso restringido a contextos de confianza. No storage.sync.
- No content scripts, scripting, cookies, webRequest, debugger, formularios o teclas
  de páginas. incognito=not_allowed y validación adicional de indicadores privados.
- Todos los parámetros y fragmentos URL descartados. Consulta separada solo para
  buscadores conocidos. Rutas/títulos/consultas filtrados; dominios de correo,
  autenticación y financieros conocidos excluidos. Lista positiva explícita además.
- Los filtros conservadores no prueban ausencia universal de secretos. Autorizar
  sitios públicos, revisar la vista previa y no ampliar ámbitos a sitios privados.
- Cola200 registros; lotes25; ventana de historial100 filas por5minutos. Si llega
  al límite, pausa para no ocultar pérdidas. No infiere por visita.
- Retención local1–30d (7 por defecto), servidor14d por defecto y máximo30.
  Limpieza servidor cada60s y en lecturas/ingesta; cliente al despertar/usar.
  Un navegador apagado no puede ejecutar limpieza hasta su siguiente activación.
- Servidor máximo5000 registros y6 lotes/dispositivo/minuto. Análisis limitado a
 500 fuentes recientes; recuperación paginada50, SQL parametrizado y sin SQL libre.
- UUID idempotente, dedupe por dispositivo/tipo/URL/consulta/día. Conflictos no
  sobrescriben. Tombstones31d impiden restaurar eliminados con reintentos antiguos.
- Corrección no verifica hechos. Borrado afecta al Companion, no al historial o
  marcadores originales. Copias que el usuario exporte/apruebe fuera de este almacén
  requieren eliminación coordinada posterior; no se declara borrado global.
- Auditoría sin títulos, URLs, consultas o claves; append-only existente, journal
  rotado. secure_delete SQLite no garantiza borrado forense del SSD o backups.
- STOP externo funciona sin frontend/inferencia; no existe API para revertirlo.
  Guardian/auditoría fallidos bloquean captura. Revocación administrativa puede
  eliminar datos; la extensión avisa si no consigue confirmar revocación remota.
- Pausa detiene nuevos envíos. Una operación ya recibida por servidor puede haber
  finalizado; usar eliminación/revocación para retirar esos datos.

## Modelo contextual

Categorías deterministas iniciales: memoria, inferencia, desarrollo y hardware;
resto mediante palabras acotadas. Recurrencia observada: al menos3 días distintos.
Investigación posiblemente abandonada: más de14d sin señal y al menos2 días de
fuentes; no significa que el usuario haya abandonado un proyecto realmente.
Comparación de productos es hipótesis, nunca hecho de intención de compra.

Proyectos solo desde lista administrativa revisada (vacía inicialmente), con
asociación explícita o coincidencia de2 palabras y etiqueta de confirmar.
Recomendaciones referencian IDs existentes y explican reglas; no juzgan calidad
factual de artículos. Corpus sintético comprueba recurrencia, falta de evidencia,
antigüedad y coincidencias débiles/fuertes. Evaluación humana amplia pendiente.

## Ejecución reproducible sin datos privados

Desde la raíz canónica:

```powershell
node runtime/qa/verify_browser_companion.cjs
```

Reutiliza Playwright instalado en pet, Python existente y OpenSSL de Git para un
certificado temporal. Usa SPKI fijado de ESA clave solo en su navegador de prueba:
no ignora todos los certificados, no cambia confianza global ni usa datos reales.
Cliente del producto no desactiva TLS. El fixture inicia y detiene su servidor y
perfil propios; no deja un servicio disponible ni cambia el navegador del usuario.
Requiere libre el puerto8794 y no detiene al ocupante si ya está usado.

Desde runtime:

```powershell
python -m unittest qa.test_browser_companion qa.test_hindsight_brain qa.test_hindsight_memory qa.test_hindsight_migration
node --test qa/test_browser_privacy.mjs
python -m unittest qa.test_automation_policy qa.test_memory_engine qa.test_obsidian
```

Resultados:28 Python dirigidas,13 Node y50 regresiones existentes correctas.
Aceptación Chromium: sin consentimiento bloqueado, revisión de alcance, captura
manual seleccionada, URLs limpias, autenticación separada, panel, título HTML como
texto sin ejecución, ancho móvil390px, pausa, transporte fallido, recuperación del
servidor y base, reinicio de navegador con cola persistente y nuevo consentimiento,
corrección, propuesta no ingerida, eliminación y revocación. Cero errores JS.
No es aceptación de Chrome/Edge instalados, iPhone o toda la captura de historial.

## Instalación manual del piloto: requiere consentimiento

1. Elegir directorio privado fuera de Git; init crea configuración sin dispositivos:

```powershell
cd runtime
python -m browser_companion.server --data-dir ../.private/browser-companion init
```

2. En chrome://extensions o edge://extensions, habilitar modo desarrollador y cargar
   la carpeta runtime/browser_companion/extension. No se instala automáticamente.
   Permiso obligatorio de host limitado a HTTPS127.0.0.1; nunca todos los sitios.
   El código restringe el transporte al puerto8794. LAN es opcional y está deshabilitada
   visualmente mientras falte integración del servidor.
3. Obtener el ID que muestra el navegador y provisionar dominios públicos mínimos:

```powershell
python -m browser_companion.server --data-dir ../.private/browser-companion grant-device --extension-id ID_REAL --domain docs.python.org --scope manual
```

La clave aparece SOLO en pairing-UUID.json privado. No copiar a documentación.
4. Servir con certificado y clave existentes válidos para127.0.0.1 y de confianza
   para el navegador; no reutilizar claves TLS de producción ni saltar avisos:

```powershell
python -m browser_companion.server --data-dir ../.private/browser-companion serve --cert-file RUTA_CERTIFICADO --key-file RUTA_CLAVE
```

5. Extensión: introducir clave de dispositivo, Ver alcance, revisar, marcar
   consentimiento y conectar. Panel https://127.0.0.1:8794/digital/ usa operator.key,
   NO la clave Hindsight ni la de dispositivo. Ambas claves son privadas.

El preview solo escucha loopback, sin fallback HTTP. El usuario debe completar
confianza TLS legítima antes de usar un perfil personal. No hay conexión productiva
LAN disponible en esta entrega. Para habilitar historial/marcadores añadir
explícitamente esos scopes al provisionar y conceder los permisos opcionales.
No renovar ámbitos automáticamente desde páginas, agentes o recomendaciones.

Detener sin inferencia:

```powershell
python -m browser_companion.server --data-dir ../.private/browser-companion stop
```

No hay reactivación desde el producto. Administrador revisa el STOP en disco.

## Consumo medido, sin promesas de producción

Fixture Windows Python3.14: servidor alrededor32MiB working set (30MiB inicial).
Primer flujo: aproximadamente0,05–0,06 segundos CPU adicionales; muestra breve,
no benchmark sostenido ni consumo total del navegador. No procesos LLM creados.

Almacén sintético500 registros/20 lotes:13,25–22,65ms por lote25, búsqueda de una
fuente6,76ms, CPUtotal0,266s, SQLite digital+audit290816bytes. Medición directa del
almacén, no de LAN ni hardware Ryzen. No extrapolar a Qwen o WhatsApp.
Evidencia: [browser-companion-20261213.json](evidence/browser-companion-20261213.json).

## Compatibilidad evaluada y pendientes

Chrome/Edge: MV3/API compartidas; Chromium probado. Portabilidad y aceptación en
los navegadores instalados pendientes: [Microsoft](https://learn.microsoft.com/en-us/microsoft-edge/extensions/developer-guide/port-chrome-extension).
[activeTab](https://developer.chrome.com/docs/extensions/develop/concepts/activeTab),
[permisos opcionales](https://developer.chrome.com/docs/extensions/reference/api/permissions),
[privado](https://developer.chrome.com/docs/extensions/reference/manifest/incognito).

Firefox: no se entrega paquete compatible todavía. Requiere variante de background,
revisar storage.setAccessLevel/session, API de permisos, origen moz-extension y
registro por dispositivo. No ampliar validación de orígenes con comodines.
[MDN background](https://developer.mozilla.org/en-US/docs/Mozilla/Add-ons/WebExtensions/manifest.json/background).

Safari iPhone/iPad: evaluación documental, no implementación ni pruebas físicas.
Empaquetado/app con Xcode y revisión de APIs/permisos por versión; distribución
puede requerir Apple Developer Program. El núcleo de escritorio no depende de ello.
No se promete historial global ni ejecución persistente móvil. Un siguiente piloto
viable es compartir URL/título de una página mediante Atajos y revisión explícita,
con endpoint LAN/TLS/autenticación individual aún por integrar; no es un atajo creado.
[Apple WebExtensions](https://developer.apple.com/documentation/safariservices/safari-web-extensions),
[compatibilidad](https://developer.apple.com/documentation/safariservices/assessing-your-safari-web-extension-s-browser-compatibility),
[entrada desde compartir](https://support.apple.com/en-lamr/guide/shortcuts/apd7644168e1/ios).

Pendientes antes de producción: identificar los servicios reales Life Observatory/
Universal Registry, montar este panel sin sustituirlos, Guardian separado con ACL y
credenciales propias, HTTPS LAN legítimo, permisos/historial/táctil real, memoria
Hindsight revisada con trazabilidad/borrado coordinado y cola de prioridad Karen.
Delegación exacta a Aqua/Rebecca y WhatsApp requiere esa integración y aprobaciones;
no enviar mensajes de prueba ni activar consolidación/inferencia automática ahora.

## Reversión y continuidad

Código aditivo; no se modificaron producción, WhatsApp, modelos, horarios, credenciales
existentes o residencias. Solo2 temas se añadieron a EventBus. Conservar cambios
ajenos de retratos y Mindspace sin commit. No hacer push.
Para retirar piloto: pausar/revocar en extensión, descargarla del navegador,
detener únicamente su proceso propio. Conservar el directorio privado si se quiere
recuperar datos; no borrar bases originales ni restaurar checkouts completos.
Los commits de este incremento pueden revertirse selectivamente tras revisar Git.
