# Browser Companion — fase2, checkpoint de continuidad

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
