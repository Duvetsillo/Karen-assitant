# Revisión de privacidad del servidor — 2026-12-02

## Corregido y comprobado

- Cuentas Gmail retiradas del código y la documentación actual. El escritorio
  carga una allowlist privada, excluida de Git, o `KAREN_GMAIL_ACCOUNTS`;
  sin configuración no admite ninguna cuenta. Se conserva el selector existente.
- Ollama escucha solo en loopback. Conexión desde el PC al puerto del modelo
  rechazada; el cliente del asistente sigue usando SSH. Gateway también loopback.
- OAuth, Gmail y resumen local no siguen redirecciones ni proxies del entorno.
  CalDAV exige TLS y validación de certificado, sin proxies heredados.
- Se reutiliza la redacción de secretos del Core en correo, calendario y salida
  del resumen. No se devuelven URL internas ni UID de calendarios. Los errores
  de proveedores no imprimen respuestas ni valores recibidos.
- Credenciales del servidor permanecen cifradas con systemd y permisos privados.
  Eliminadas copias diagnósticas propias con contenido de correo/agenda;
  no se borraron conversaciones ni datos del usuario.
- Node 24.22.1 y dependencias corregidas, conservando runtime y conector oficial
  2026.9.5. Auditoría npm final: cero avisos en ambas instalaciones activas.
  No se deshabilitaron verificaciones de confianza del conector.
- Deshabilitada búsqueda semántica externa del gateway; inferencia Ollama local,
  sin fallback de nube. Se conservan las aprobaciones restrictivas de herramientas.

## Evidencia y límites

Suite runtime: **452 pruebas correctas**. Lecturas reales Gmail/iCloud disponibles
tras reiniciar; WhatsApp conectado con origen oficial `global`, sin error.
No se enviaron mensajes de prueba. La entrega programada y una prueba física con
el PC apagado siguen pendientes de aceptación.

Gitleaks 8.30.1, binario oficial y checksum comprobado, no detectó secretos con
sus reglas predeterminadas en las referencias locales del historial. Esto no
demuestra ausencia de toda información sensible ni cubre copias externas.
Las direcciones de cuenta conocidas ya no aparecen en archivos de texto
rastreados del árbol actual. El historial conserva direcciones personales y
metadatos de autor: el repositorio era público al revisar. Su visibilidad sigue
pendiente de la elección del propietario; no se reescribió el historial.
Los nuevos commits usan la dirección noreply del propietario, solo en este repo.

Los filtros reconocen patrones concretos; no garantizan detectar cualquier
secreto escrito en lenguaje natural. Leer correo/calendario requiere tráfico
a Google/Apple y la respuesta autorizada de WhatsApp sale a esa plataforma.
El texto externo sigue siendo datos no confiables y no se interpreta como shell.

## Mantenimiento del despliegue

`deploy/server/security-policy.json` fija las versiones verificadas. Aplicar
overrides y dependencias raíz en cada proyecto npm activo, incluido el proyecto
gestionado del conector oficial. Ejecutar después
`python3 prune_bundled_dependencies.py DEPLOYMENT` y `npm audit --omit=dev`.
El script valida las versiones raíz antes de retirar dos copias antiguas
empaquetadas por Baileys y actualiza locks para reflejar el árbol real.
Una instalación posterior puede reintroducirlas: repetir auditoría y aceptación.

No sustituir el conector por una ruta local: el runtime verifica su procedencia.
Si npm elimina el enlace al host del plugin, detener el servicio y ejecutar
el `doctor --fix --non-interactive` oficial desde una shell independiente;
reiniciar y comprobar conexión y auditorías. No omitir la verificación del payload.
Conservar respaldos privados del estado antes de mantener dependencias.

### Comprobación manual de mantenimiento

`deploy/server/audit_dependencies.py` comprueba sin modificar paquetes la versión
de Node, runtime/canal, dependencias raíz, ausencia de copias bundled antiguas y
las dos auditorías npm. Mantener `security-policy.json` junto al script y usar el
PATH del Node del servidor:

```sh
PATH=/opt/karen-node/bin:/usr/bin:/bin python3 /opt/karen-tools/audit_dependencies.py \
  --core /opt/karen-openclaw --channel RUTA_PROYECTO_NPM_OFICIAL_DEL_CANAL
```

Salida JSON limitada a checks y recuentos, sin respuestas brutas del registro ni
rutas privadas. Devuelve código distinto de cero si falla un check o el registro
no responde. No repara nada ni se ejecuta como tarea programada o herramienta del
modelo. Aceptación real: ambos proyectos activos correctos, sin avisos. Pruebas
de mantenimiento: siete correctas (cinco del auditor y dos de la poda), con datos
temporales, incluyendo reintroducción de bundle y errores sin filtración.

Arranque automático del contenedor y servicios Karen/Ollama comprobado como
habilitado. La rutina del servidor está habilitada y la anterior del PC sigue
deshabilitada. Esto verifica configuración; no sustituye un apagado físico del PC
ni acredita la entrega de un mensaje futuro.

En el adaptador desplegar también `karen_core2/__init__.py` y `privacy.py` como
archivos del Core de solo lectura. Los informes brutos, credenciales y datos
operativos personales se conservan fuera del repositorio y de esta nota.
