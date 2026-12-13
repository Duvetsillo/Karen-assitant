# Karen Browser Companion — checkpoint 2026-12-13

Incremento local en desarrollo, sin despliegue ni push. Navegación real no activada.
Extensión MV3 en browser_companion/extension; servidor HTTPS loopback independiente
en browser_companion/server.py; panel /digital/. Sin nuevas dependencias.

Implementado: filtro local y validación servidor con política compartida, dominios
explícitos, rechazo privado/sensible, extracción limitada de búsquedas conocidas,
URLs sin parámetros/fragmentos, consentimiento, claves por dispositivo con alcance
y caducidad, cola200/TTL1–30d/lotes25, dedupe/reintento, STOP, corrección, eliminación,
hipótesis deterministas con evidencia y exportación revisable Hindsight.

Reutiliza EventBus, EventJournal, Guardian/Audit/Database y retain_item existentes.
Guardian se compone en el proceso de preview: no equivale a aislamiento productivo.
No se localizaron Life Observatory ni Universal Integration Registry; panel y
manifiesto acoplables, no registrados. No simular esas conexiones.
No se leen DOM, formularios, cookies, contenido de artículos, descargas o terceros.
WhatsApp, delegación e ingesta automática sin conectar en este incremento.

Pruebas iniciales:9 Python con SQLite/TLS reales temporales y13 Node de privacidad.
Son fuentes sintéticas, no navegación real. Pendiente: aceptación MV3 en navegador,
conectividad extensión/HTTPS, prueba de recuperación, medición y evaluación móvil.

Retomar desde runtime:

```powershell
python -m unittest qa.test_browser_companion
node --test qa/test_browser_privacy.mjs
python -m browser_companion.server --data-dir ../.private/browser-companion init
```

Para servir se requieren --cert-file y --key-file con certificado válido para
127.0.0.1. No desactivar validación TLS ni instalar confianza global como atajo.
Grant-device emite clave privada a archivo local, no a consola; el usuario luego
debe consentir en la extensión. No conceder permisos del perfil personal para QA.
El servidor no abre LAN ni llama modelos. README operativo se completará tras QA.
