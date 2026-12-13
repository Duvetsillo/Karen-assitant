# Instalación Edge — paquete0.3.0, todavía sin captura personal

1. Abre `edge://extensions`, activa modo desarrollador y elige **Cargar descomprimida**.
2. Selecciona esta carpeta (la que contiene manifest.json), no el ZIP.
3. Comprueba el ID `ogaafgekcaegnpncbkgcnljaablmhfld`. La clave pública del manifiesto
   estabiliza ese ID; no es una credencial para acceder al servidor.
4. Abre el popup. El estado inicial es **paused**, sin clave ni consentimiento.
   No autorices historial/marcadores hasta acordar período, dominios y retención.
   El usuario ya autorizó todo el historial disponible el2026-12-13; conservar esa
   autorización. El permiso del navegador sigue requiriendo su interacción directa.
5. Después de la autorización explícita, administración provisiona una clave propia
   para este dispositivo y este origen exacto. Nunca usar clave del dashboard.
6. Selecciona `https://192.168.100.115:19443`. Verifica HTTPS con la CA local legítima;
   no omitas avisos ni desactives validación. **Ver alcance antes de consentir** muestra
   dominios, fuentes, caducidad y días de retención en el servidor.
7. Elige retrospectiva (ninguna/7/30/90/todo) y, separadamente, memoria documental
   local. Marca consentimiento y conecta. Empieza en captura manual; el historial
   requiere además permiso opcional del navegador e **Iniciar período autorizado**.

Sin clave provisionada no se sincroniza nada. El paquete no lee formularios,
cookies, contraseñas ni contenido de páginas. Incógnito está deshabilitado.
Las exclusiones y filtros se aplican antes de transmitir; no capturan workspaces
potencialmente privados automáticamente. Las búsquedas con datos sensibles se
descartan y las URLs pierden parámetros y fragmentos (incluidos algunos IDs públicos).

**Pausa completa** detiene nuevas capturas y transmisiones. **Revocar** elimina los
registros canónicos; comprobar pendientes documentales hasta confirmar borrado
Hindsight. Quitar una exclusión no recupera datos eliminados. La extensión no borra
el historial original de Edge. Al reiniciar el navegador hay que reintroducir clave
y consentir de nuevo. El servidor conserva lo sincronizado aunque se apague la PC.

Revisión: `https://192.168.100.115:19443/browser/digital/`, clave del dashboard existente.
Chrome comparte MV3, pero requiere dispositivo/clave propios. Firefox/Safari aún
no son paquetes aceptados; no usar comodines de origen ni afirmar historial global iOS.

Para esta PC existe un emparejamiento privado preparado en
`.private/hindsight-access/edge-browser-companion.json` del repositorio. Usa su
campo `key` solo en la extensión, nunca en documentación, commits o URLs.
Selecciona **Todo lo disponible por la API**. La clave permite HTTPS público
filtrado; las exclusiones de privacidad y workspaces siguen activas. Memoria
documental es una opción separada del popup, desmarcada de inicio.

Historial antiguo puede haber sido eliminado por el navegador o no estar disponible
en este perfil. La extensión no recupera datos borrados ni accede al historial de
otras cuentas mediante archivos internos. Las ventanas completadas y descartes
son reportes del navegador; no acreditan cobertura de toda la vida digital.
