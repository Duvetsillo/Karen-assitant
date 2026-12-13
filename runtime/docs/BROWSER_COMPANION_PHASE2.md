# Browser Companion — fase2, checkpoint de continuidad

Actualización posterior: [historial completo0.3.0](BROWSER_HISTORY.md). El usuario
autorizó todo el período disponible; dispositivo Edge preparado, aún sin activar
permiso del navegador. Las secciones inferiores conservan checkpoints anteriores.

## Entrega parcial verificada — siguiente paso: consentimiento Edge

Estado actual: backend LAN desplegado; historial personal SIN activar y paquete
Edge0.2.0 listo. Commits3352fa2 y4523d7e, más el incremento de broker/documentación.
No push. Las secciones inferiores son checkpoints históricos de esta misma fase.

### Funcionamiento comprobado

- Panel: **https://192.168.100.115:19443/browser/digital/**, clave del dashboard
  Hindsight existente. No publica puertos nuevos ni requiere la PC para consultar
  metadatos ya sincronizados.
- Fuente canónica SQLite; Guardian UID independiente y política root. Fixture
  sintético HTTPS: consentimiento previo obligatorio, reintento deduplicado,
  URL sin parámetros, dominio ajeno bloqueado. Contexto personal no incluye QA.
- Documento asíncrono real en Hindsight confirmado retained; tras revocar,
  registros canónicos0 y documento404. Se retiraron únicamente credencial,
  inventario y ledger vacíos del dispositivo desechable. Auditoría/revocación
  conservadas. Nunca se leyó historial personal.
- Reinicio real de browser/guardian conservó registro y referencia documental;
  detener Guardian bloqueó consultas; STOP externo bloqueó consultas y se retiró
  solo el latch creado por la prueba. Primer ensayo esperaba demasiado pronto
  tras arrancar Guardian y recibió503; se repitió con comprobación de disponibilidad
  previa y pasó. No se confundió503 transitorio con prueba del latch.
- Servidor Karen192.168.100.41: servicio nuevo `karen-browser-read`, UID986,
  credencial dedicada vía systemd, CA verificada,64MiB/10%CPU. Consulta real LAN
  devolvió la fuente QA etiquetada. Prueba administrativa root, NO mensaje entrante.
  Un proceso hijo UIDkaren con identidad falsificada fue rechazado por SO_PEERCRED.
- Plugin nativo `/opt/karen-plugins/browser-context`: herramienta restringida al
  contexto directo main/WhatsApp/remitente configurado; comando `/investigacion`.
  Plugin activado; health devuelveok y WhatsApp linked/running/connectedtrue tras
  reinicio controlado. Falta probar una consulta entrante auténtica; si el SDK no
  transmite procedencia exigida se bloquea, nunca se sustituye por texto del modelo.
  El Gateway y sus plugins son parte de la base de confianza; no se alteró su perfil
  previo de herramientas full. La comprobación de PID no equivale a aislar código
  malicioso que ya estuviera ejecutándose dentro del propio Gateway.
- Resúmenes existentes: máximo una sugerencia técnica recurrente por tema/día,
  solo desde hint protegido/fresco, sin títulos ni URLs; dedupe por entrega real,
  excluida de23:30. Sin nuevo cron ni mensajes de prueba. Verificación sintética
  y resumen real construido sin actividad autorizada: no añade contenido ficticio.
  Parche de4 zonas con hash previo, conserva parches manuales del servidor.
- Pruebas finales: **69 Python dirigidas y21 Node**, correctas. Incluyen memoria,
  permisos/caducidad, presupuesto filtrado por dispositivo antes de LIMIT200,
  broker, snapshotWAL y36 regresiones de resúmenes tras cambiar ese componente.
  Chromium temporal con manifest0.2.0 real verificó consentimiento/manual/HTTPS,
  pausa, desconexión, reinicios, corrección, eliminación y revocación sin erroresJS.
  Retrospectiva probada con APIs simuladas; no historia real de Edge aún.

### Consumo observado, no benchmark de carga

Tras retirar fixture, contexto vacío:26,16/32,40/20,59ms en3 consultas TLS desde
servicios. Docker: browser21,12MiB/0,01%CPU; Guardian17,59MiB/0,01%; gateway17,36MiB/
0,01%. Broker Karen: MemoryCurrent13025280bytes, CPUUsageNSec157716000 acumulados.
SQLite canónica61440bytes. Mediciones puntuales en reposo; no prueban rendimiento
con historial personal ni calidad de recomendaciones sobre hábitos reales.

### Edge preparado, autorización pendiente

Carpeta fuente: `runtime/browser_companion/extension/`.
Paquete local: `.private/releases/browser-companion-edge-0.2.0.zip` y carpeta igual
sin.zip. SHA256 E0B979F5E8D87F5BE5F3FC2CC81D33117E61812B80BD06F35084751E034251B0.
ID estable `ogaafgekcaegnpncbkgcnljaablmhfld`, derivado de clave PÚBLICA del manifest;
no es credencial. [Pasos Edge](../browser_companion/extension/INSTALL_EDGE.md).
No instalado en perfil habitual ni provisionado dispositivo personal. Política
actual devicesvacío. Se solicitó período/dominios/retención/memoria explícitos;
no interpretar ausencia de respuesta como autorización. Tras aprobar, provisionar
clave por dispositivo/origen exacto en política root y emparejar vía popup. Nunca
usar clave maestra de dashboard. Chrome necesita dispositivo propio. Firefox e iOS
siguen evaluaciones documentales, no acceso global ni paquetes aceptados.

### Respaldos y reversión selectiva

Servicios: `/opt/karen-hindsight/backups/browser-phase2-final-20261213T153156Z`.
Backup periódico existente ampliado con snapshots SQLite de datos/consentimiento/
auditoría/política, rootonly, integrity_check y manifesthashes; sin modificar timer.
Ejecutado real: backup service Resultsuccess/ExecMainStatus0; dumpPG verificado con
pg_restore--list y snapshot `/opt/karen-hindsight/backups/20261213T153556Z.browser`.
Copias en mismo servidor; recuperación fuera del host todavía sin comprobar.
Cada SQLite es consistente; el conjunto PG/SQLite no es una transacción distribuida.

Karen: copia de configuración previa al plugin
`/var/backups/karen-browser/20261213T152621Z/openclaw.json`; diario previo al parche
`/var/backups/karen-browser/20261213T153104Z/server_daily.py`. No restaurar configuración
entera si hay cambios posteriores: retirar solo entrada/ruta de browser-context,
restaurar solo4 zonas de daily tras comparar, y detener únicamente karen-browser-read.
Conservar datos y credenciales privadas para recuperación administrada.

Para restaurar datos de Browser, detener recolección con STOP externo y restaurar
consentimientos/política antes de permitir consultas. Revisar revocaciones/borrados
posteriores al backup; una copia antigua no debe reautorizar un dispositivo ni
reintroducir recuerdos eliminados. No abrir el bancoBrowser mediante claves genéricas.
Para retirar la capa, detener solo browser/browser-guardian, quitar rutas /browser/*
y /browser-memory/* y sus overrides tras comparar respaldos; preservar PG/Hindsight.
No aplicar gitreset, no copiar runtime completo ni retratos ajenos a servidores.

### Pendientes reales

1. Consentimiento y permisos Edge, provisión individual, historial real y calibración
   de precisión/recurrencia; límites parciales siempre visibles. Una búsqueda aislada
   nunca se convierte en preferencia confirmada.
2. Consulta WhatsApp entrante auténtica y selección efectiva de herramienta por Karen.
3. Contexto cruzado soporta hechos verificados con procedencia, pero conectores vivos
   Gmail/calendario/WhatsApp/Obsidian/GitHub no alimentan automáticamente esa lista.
4. Delegación aprobada a Aqua/Rebecca y recomendaciones espontáneas fuera de resúmenes:
   no implementadas. No se les concede acceso directo al historial ni se envía nada.
5. Life Observatory/Universal Registry no localizados en el alcance previo: panel
   y descriptor existentes, sin fingir registro en un servicio no identificado.
6. Restauración fuera del host, Firefox, Safari/iPhone/iPad reales pendientes.

Reanudar desde aquí, Gitstatus y Obsidian; no repetir auditoría ni importar vault.
Comando final de comprobación local desde runtime:
`python -m unittest qa.test_browser_backup qa.test_browser_reader qa.test_browser_memory qa.test_browser_production qa.test_browser_companion qa.test_server_daily`
y `node --test qa/test_browser_reader.mjs qa/test_browser_history.mjs qa/test_browser_privacy.mjs`.

## Retrospectiva y memoria documental — 2026-12-13

Desplegado sobre la base3352fa2. Respaldo consistente:
`/opt/karen-hindsight/backups/browser-phase2-memory-20261213T152124Z`.
Incluye fuentes, configuración y snapshots SQLite de datos/consentimientos/auditoría.
PostgreSQL y Hindsight conservaron exactamente sus StartedAt.

Importación7/30/90/todo mediante history.search/getVisits; una identidad estable
por visita, frecuencia real, cursor local sin URLs, lotes25 y cola200. Máximo5000
páginas/50000 visitas; pausa visible al alcanzar límites. Retención por recepción.
Reinicio del navegador exige reintroducir clave y consentimiento. Los períodos
móviles pueden excluir pendientes antiguos al reconsentir; no se oculta ese rechazo.
Workspaces potencialmente privados (GitHub/Notion/Drive, etc.) solo admiten selección
manual; no rastreo automático. Nunca se abrió el perfil personal de Edge.

Banco Hindsight `browser`, chunks documentales, observaciones/consolidación/temporal
generativo desactivados. Muestra máxima20 recursos por dispositivo/díaUTC desde
últimos200 registros; SQLite mantiene los metadatos completos autorizados. Una
operación asíncrona pendiente; revisiones/generaciones durables evitan duplicados.
Identidad de memoria separada de fundador/administrador; no abre el banco mediante
las claves genéricas de Karen, Aqua o Rebecca. El contexto visible siempre pasa
por los registros canónicos y consentimiento; no recupera copias obsoletas.

Prueba real HTTPS con fixture sintético aislado: sincronización, reintento sin
duplicado, URL sin parámetros, dominio no autorizado bloqueado y documento
Hindsight confirmado retained/revisión1. Consulta normal personal devuelve0;
consulta explícita QABrowserIntegration devuelve1 marcado test_data. No son datos
personales ni prueba de historial real de Edge. Fixture temporal debe revocarse y
comprobar borrado antes de entregar. No se envió WhatsApp.

Pruebas locales:30 Python antes del ajuste adicional de caducidad;10 pruebas de
producción tras él;21 Node. Chromium con perfil desechable verificó consentimiento,
selección manual, HTTPS, pausa, recuperación, reinicio, corrección, eliminación y
revocación, sin errores de página. Fixture31–34MiB observado, no extrapolar a carga real.

Punto de continuación: broker/plugin nativo en archivos reader.py e
integrations/openclaw-browser todavía SIN desplegar ni aceptar. Continuar con
verificación de identidad del SDK, servicio separado, credencial dedicada y prueba
interservidor. Luego: borrado/reinicio/falloGuardian reales, paqueteEdge inactivo,
consentimiento explícito de período/dominios, y prueba de mensaje entrante real.
Ejecutar desde runtime:
`python -m unittest qa.test_browser_production qa.test_browser_memory qa.test_browser_companion`
y `node --test qa/test_browser_history.mjs qa/test_browser_privacy.mjs`.
`node qa/verify_browser_companion.cjs` usa exclusivamente certificados y perfil temporales.

## Base desplegada — 2026-12-13

Continuación de e3e9582/d4ec253. Desarrollo aún en curso, sin push.
Panel real: https://192.168.100.115:19443/browser/digital/ con clave existente del
dashboard, no clave de dispositivo. Certificado verificado contra CA guardada.
Cero dispositivos/registro personales activados. No se leyó historial de Edge.

Servidor servicios192.168.100.115, raíz /opt/karen-hindsight:
- browser:UID1111,128MiB/.25CPU,FSro,capdropALL,red Docker interna, sin puertos publicados.
- browser-guardian:UID1112,64MiB/.15CPU,FSro,capdropALL,sin red. SocketUnix de credenciales
  reales del kernel; soloUID1111. Consentimiento y auditoría propios, inaccesibles al
  proceso de datos. Política root:grupo1111 modo0440 montada ro. Latch externo root
  /browser-control/STOP y latch independiente /browser-security/STOP; no API de resume.
- Gateway y Caddy existentes enrutan /browser/*; misma autenticación de operador.
  Credencial de lectura Karen dedicada, guardada privada; Aqua/Rebecca no autorizadas.
- No se reiniciaron Hindsight/PostgreSQL ni servicios del nodo Karen.
- COMPOSE_FILE=compose.yaml:browser.compose.yaml en .env privada; no reemplaza base.

Respaldo previo: /opt/karen-hindsight/backups/browser-phase2-20261213T143453Z.
Incluye Caddyfile, gateway.py y .env. El primer preflight detectó dependencia notes.py
faltante en el paquete mínimo; se corrigió antes de reiniciar servicios. Comparación
previa de fuentes conserva diferencias reales; solo normaliza saltos CRLF/LF.

Verificado real: panel200/vacío, contexto200/vacío con clave específica, claves
Aqua/Rebecca403. Inspección Docker confirma usuarios, aislamiento, cero reinicios
inesperados y ausencia de puertos nuevos.26 pruebas dirigidas correctas (8 nuevas
más Browser Companion y Brain existentes); no se repitió todo el conjunto de91.

## Código y siguientes pasos

- authority.py reutiliza Guardian/Audit y protocolo Unix de NoteGuardian. No modifica
  NoteGuardian ni abre sus notas. El servicio HTTP no puede concederse permisos.
- production.py reutiliza almacén, EventBus y panel; gateway.py es proxy interno fijo.
- interest.py añade períodos Santo Domingo, categorías, procedencia, confianza
  heurística/vigencia, vínculos solo a hechos confirmados y relaciones hipotéticas.
- El SDK OpenClaw instalado confirma contexto de herramienta confiable con agentId,
  sessionKey, requesterSenderId y senderIsOwner. No derivar identidad del texto.

Pendiente: retrospectiva7/30/90/todo con consentimiento y retención por recepción;
frecuencia por visitas reales de API; memoria Hindsight documental con borrado
coordinado; broker nativo Karen restringido al PID Gateway/contexto autorizado;
resúmenes existentes sin nuevo cron; prueba de extremo a extremo; preparación Edge
y autorización explícita de permisos personales. No presentar esos puntos completos.
No crear perfiles ficticios ni ampliar acceso de otras fundadoras.

Para verificar base desde runtime:
python -m unittest qa.test_browser_production qa.test_browser_companion qa.test_hindsight_brain

Para operaciones reales, usar docker compose en la raíz existente. No redesplegar
archivos viejos de proxy/inferencia sobre parches manuales del servidor Karen.
Rollback: parar solo servicios nuevos; preservar datos. Revisar cambios posteriores
antes de restaurar tres archivos del respaldo y recrear gateway con compose base;
reiniciar web. No borrar bases, bancos o vault. No detener otros servicios.
