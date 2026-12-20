# JARVIS IV · conversación personal e inventario autorizado

Base local `969a7ee` y tres commits de JARVIS III sin publicar. Este
incremento amplía el Core, Guardian, PET y las dos vistas existentes.

## Uso desde PET

El build de PET usa el puente de conversación si el operador configura
`KAREN_PERSONAL_CORE_PORT` y `KAREN_PERSONAL_CORE_TOKEN_FILE` en el
proceso principal. El destino es **loopback**, con el Core local o un
transporte privado previamente autorizado. La credencial del operador
permanece en un archivo local y en el proceso principal de Electron.
No se entrega al renderer. `KAREN_COMMAND_CENTER_PORT` indica un
Command Center accesible por loopback. PET abre solo esa ruta fija.

| Frase | Resultado |
| --- | --- |
| «¿Qué dispositivos están conectados?» | Muestra las observaciones vigentes del operador, sin crear proyecto. |
| «Muéstrame el estado del equipo» | Cuenta proyectos y pendientes, y comprueba el estado del ejecutor. |
| «Muéstrame qué están haciendo las demás» | Usa la actividad que Guardian confirma. |
| «Investiga la capacidad del servidor y prepara un informe» | Selecciona el plan, guarda las dependencias e intenta enviar el proyecto al ejecutor habilitado. Una petición sin tema solicita el dato faltante. |
| «Dile a Aqua que investigue la capacidad del servidor» | Delega a Aqua y reserva la síntesis para Karen. «Pídele a Rebecca» usa a Rebecca. |
| «Estado del último trabajo» y «Resultado del último trabajo» | Recupera el estado y la entrega desde el mismo Core. |
| «Cancela el proyecto UUID» | Registra la cancelación de tareas pendientes por Guardian. |
| «Abre Command Center» | Abre la ruta local configurada. |

El usuario autoriza cada trabajo con su orden explícita. El servidor
asigna el UUID de turno al proyecto y usa un identificador fijo para el
alta. Repetir ese mismo turno no crea otro proyecto. El recibo distingue
un plan persistido de un trabajo enviado. Un fallo del puente no reenvía
la solicitud por OpenClaw. Las conversaciones fuera del conjunto de
órdenes continúan por la ruta original del PET. La agenda y el correo
conservan sus canales y permisos previos. Finanzas reales y control de
la PC carecen todavía de un nuevo alcance en este puente.

## Inventario y fronteras

La CLI `mindspace.discover_proxmox` consulta un LXC explícito mediante un
perfil SSH autorizado. Usa `pct status` y, cuando el invitado responde
como activo, `hostname -I` dentro de ese invitado. No abre puertos,
sondea rangos ni invoca órdenes producidas por el modelo.

```powershell
python -m mindspace.discover_proxmox --ssh-profile karen-local --guest 101 --core-port PORT --operator-file RUTA
```

Se guarda el identificador estable, tipo, procedencia SSH, estado,
última observación y dirección en SQLite. La observación caduca y no
concede control. Sala de trabajo muestra el detalle al operador. Neural
y Command Center reciben solo cantidades por estado mediante la
credencial de lectura existente. La dirección, el nombre y el UUID
quedan fuera de ese canal. El navegador abre el panel de dispositivos
al preguntar por los conectados. [Plan y catálogo previos](PERSONAL_INTELLIGENCE.md)

## Qué se verificó

- **PET nativo.** Perfil temporal con voz y micrófono desactivados.
  Se consultó un CT real, se creó una delegación desde el chat, se
  recuperó el estado y se canceló el trabajo. El Core de esa prueba
  registró la tarea, sin residentes de inferencia conectados. La
  consulta directa no generó un proyecto.
- **Inventario real.** CT101 apareció activo con una dirección observada
  mediante SSH autorizado. El alta aislada tardó 1,86 s en la primera
  prueba. Edge mostró el conteo agregado en Command Center.
- **Inferencia real.** El contrato de conversación en CT101 confirmó la
  orden en 14 ms. Aqua, Rebecca y Karen completaron la investigación
  en 70,509 s y el resultado se recuperó por el mismo contrato. Tiempos
  de ejecución 14,052 s, 22,493 s y 29,460 s. Tokens de entrada/salida
  251/39, 549/87 y 1045/57. Los PID de producción se conservaron. La
  prueba usó Core, Guardian y SQLite temporales, con identidades y
  proxy residentes existentes. No inició sesión en canales personales.
- **Voz local.** Los workers existentes de Kokoro y faster-whisper
  ejecutaron audio sintético en memoria, en CPU. Segunda medición
  fría 2,849 s de síntesis y 4,013 s de transcripción. Segunda frase
  con workers calientes 0,652 s y 1,941 s. La primera delegación se
  transcribió como «dile agua que investigue». El reconocedor de
  intención acepta esa variante solo en el patrón de delegación.
  No se midió una conversación física ni su latencia extremo a extremo.
- **RTX.** El worker identificó `shell_busy` como señal específica.
  Sin proceso de juego o streaming observado en la muestra. VRAM
  5 210/6 144 MiB libre y utilización del 0 %. Conservó el bloqueo.
  La lectura distingue Direct3D exclusivo, presentación y ventana que
  cubre el monitor, sin divulgar títulos ni desactivar protecciones.
  La sesión física sigue aplazada. [Estados oficiales de Win32](https://learn.microsoft.com/en-us/windows/win32/api/shellapi/ne-shellapi-query_user_notification_state)
- **Regresión.** 753 casos Python, 11 omitidos y cero fallos. Validación
  dirigida de la variante de voz posterior al cambio, 269 pruebas PET,
  build nativo, 13 contratos V4 y 9 pruebas del worker RTX.

## Siguiente aceptación pendiente

No se desplegó el puente en los servicios de producción ni se hizo push.
Quedan por enlazar WhatsApp, el PET instalado y el Core de producción.
La prueba de voz física, la autorización específica de fuentes bancarias
en Gmail, el descubrimiento de UniFi, NAS y Home Assistant con
credenciales existentes y el control reversible de dispositivos requieren
pruebas propias. No se ha verificado el reparto de CPU/RTX, ejecución
activa durante juego, liberación de VRAM ni recuperación con la PC
desconectada. Se conservan abiertos `karen-data` y la recuperación integral.
