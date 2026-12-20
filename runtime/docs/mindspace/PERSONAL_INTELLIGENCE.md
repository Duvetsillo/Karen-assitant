# JARVIS III · inteligencia personal en acción

Continuación del [plan maestro A–K](DISTRIBUTED_WORKSPACE.md) y del
[piloto de residentes](LIVE_AGENTS.md), base `ea79472`. Los cambios son
locales. Las pruebas en CT101 usaron bases temporales y conservaron PID
y configuración de producción.

## Operación disponible en la rama local

- En Sala de trabajo, **Pregunta o encargo** presenta una vista previa del
  alcance. Hay cinco niveles. Una consulta exacta de estado usa reglas y
  ningún modelo. Una petición sencilla usa Karen. Una segunda opinión
  delega a Aqua o Rebecca con síntesis de Karen. Una investigación con
  entregable activa la cadena Aqua–Rebecca–Karen. La reunión requiere una
  solicitud explícita. La vista previa no crea tareas. El operador confirma
  el proyecto y puede enviar las tareas pendientes al ejecutor por lotes.
- Core registra tiempo al primer texto, duración, caracteres de entrada y
  tokens que el puente informa. Si el proxy informa el límite de salida,
  Guardian envía la razón y se bloquea el reintento de ese mismo intento
  lógico. La respuesta incompleta no se archiva. Las interrupciones de
  transporte conservan su política de reintentos acotados.
- En **Dispositivos**, una observación explícita registra el nodo que
  ejecuta Core, con método, alcance, capacidades y última lectura. Se
  distingue observado, vencido y declarado sin comprobar. Una declaración
  de un dispositivo remoto queda con aprobación pendiente y no efectúa
  solicitudes de red. Guardian debe estar disponible para estas altas.
- **Integraciones** publica un catálogo con ámbito, capacidad y límites.
  Los adaptadores existentes se distinguen de una conexión verificada en
  la sesión. Consulta el catálogo en `mindspace/integrations.py`. Gmail,
  iCloud, WhatsApp, Obsidian, Hindsight, el navegador, Spotify, Windows,
  Proxmox y Home Assistant conservan los contratos de su canal. Contactos,
  recordatorios, compras, couriers, universidad, GitHub y dispositivos
  externos quedan con el alcance explícito del catálogo.
- Finanzas de prueba exporta XLSX con celdas numéricas, PDF de una página,
  CSV y Markdown. El PDF usa Pillow y se deriva de agregados. Los cuatro
  formatos requieren un ensayo sintético completo y credencial de
  operador. La plantilla guarda períodos, moneda y totales conciliados.
  Se excluyen referencias de correo y números de tarjeta. Gmail real está
  fuera de esta ruta. Antes del piloto real deben verificarse la cuenta,
  etiqueta, remitentes, período, extractos y custodia de claves.
- PET incorpora una entrada de Windows al acceso directo de Sala de
  trabajo desde su menú. El perfil y la voz del PET conservan su
  funcionamiento previo. El build de este checkout incluye el acceso,
  y el PET instalado no se actualizó en esta sesión.
- Command Center puede mostrar disponibilidad RTX, utilización y VRAM
  del worker si se configura `KAREN_WINDOWS_OBSERVER_FILE` y, opcionalmente,
  `KAREN_WINDOWS_OBSERVER_PORT`. El lector usa el enlace privado de
  loopback, selecciona métricas numéricas y retira muestras vencidas.
  La configuración permanece optativa y desactivada en producción.

## Evidencia y mediciones

| Ensayo | Resultado |
| --- | --- |
| CT101, solicitud planificada de nivel 3 | Dos ejecuciones reales con Aqua, Rebecca y Karen mediante el proxy residente Qwen 3.5 4B en CPU. Finalizaron en 67,501 s y 60,895 s, sin reintentos. El segundo ensayo encoló el proyecto completo de una vez. La sonda fija obtuvo 6 vCPU, 24 GiB y 4,73 GiB libres. Los tres agentes fueron observados activos, completaron un resultado cada uno y el nodo se revocó al finalizar. |
| Último ensayo CT101 | Aqua 6,910 s y 251/56 tokens de entrada/salida. Rebecca 19,147 s y 566/57 tokens. Karen 30,387 s y 1014/68 tokens. Tiempos al primer texto de 0,274 s, 12,338 s y 22,152 s. No se controló caché, carga ajena ni temperatura. Se validaron persistencia y terminación; queda una evaluación semántica independiente. |
| Nivel 0 | 40 solicitudes de estado en loopback Windows. Mediana 4,69 ms, percentil 95 de 16,66 ms y cero despachos de Guardian. |
| Descubrimiento autorizado | Core Windows observó su equipo por API local y lo mostró en Electron. El ensayo CT101 verificó la observación local del contenedor. No se hizo un barrido de la LAN. |
| GPU Windows | NVIDIA RTX 2060. Worker real informó 5 210/6 144 MiB libres, GPU al 0 % y rechazo de carga. La consulta Win32 devolvió `QUNS_BUSY` (2), que puede indicar pantalla completa o configuración de presentación. Sin juego y sin inferencia RTX en este ensayo. La captura de Command Center usó la muestra real local con el observador en un proceso aislado. [Estado Win32 de notificaciones](https://learn.microsoft.com/en-us/windows/win32/api/shellapi/ne-shellapi-query_user_notification_state) |
| Finanzas y escritorio | Ensayo sintético de DOP 100,00 frente a DOP 125,00. Se comprobaron las cuatro exportaciones por HTTP, celdas y estructura XLSX, y generación PDF. Electron verificó plan, proyecto, observación de equipo, descarga, reapertura, viewport estrecho y V4. No hubo acceso a correos reales. |
| PET | 269 pruebas TypeScript, build correcto y apertura y cierre en perfil nativo temporal sin abrir la base protegida. La prueba de voz física conserva su aceptación pendiente. |
| Regresión | 751 casos Python en 98,284 s, 11 omitidos y cero fallos. Trece contratos Node de navegación V4 correctos. |

## Diagnóstico de Aqua

Los registros del primer ensayo conservan `inference_unavailable`. El
contrato de aquella versión agrupaba en ese código la longitud excedida,
errores de transporte y salidas incompletas. No quedó registrada la causa
específica ni el número de tokens del fallo. Longitud, tiempo, validación,
contexto, formato y complejidad no pudieron aislarse retrospectivamente.
El contrato nuevo diferencia un límite de salida de una interrupción y
evita repetir sin cambios una respuesta que ya alcanzó ese límite. El
proxy de producción conserva su configuración anterior.

## Dependencias pendientes

- El enlace privado y el reparto CPU/RTX todavía requieren una prueba
  física coordinada. Durante carga y juego se medirán utilización,
  memoria antes y después, revocación, continuidad con la PC desconectada
  y recuperación del préstamo tras regresar. El estado Win32 ocupado no
  acredita un juego ni memoria liberada.
- Quedan por integrar comandos de proyecto directamente en conversación
  PET, continuidad desde OpenClaw/WhatsApp, voz bidireccional física,
  paneles de datos personales, y observación de red más allá del nodo
  local autorizado. Los resúmenes existentes conservan su canal.
- Las capturas y las pruebas se hicieron con los lanzadores del checkout y
  servicios temporales. El despliegue, el piloto bancario, `karen-data`
  y la restauración integral requieren sus validaciones independientes.

Verificación real del plan en CT101 desde `runtime/`:

```powershell
python qa/verify_executor_ct101.py --personal
```
