# Project JARVIS · Karen Desktop y Compute Fabric

La evolución compartida del PET y Living Mindspace continúa en el
[plan maestro distribuido](../../runtime/docs/mindspace/DISTRIBUTED_WORKSPACE.md).
Incluye el protocolo persistente probado y las dependencias pendientes del
piloto de cómputo, eventos y clientes.

## Auditoría focalizada · 2026-12-20

Se integraron en la rama local `codex/jarvis-desktop` el servidor publicado
en `4d2415b` y el último perfil de escritorio publicado en `8f58ec0`.
Los checkouts con cambios de Mindspace y de identidad del escritorio se
mantuvieron aparte. La carpeta `pet/` de este repositorio contiene la
aplicación Electron, React, PixiJS y TypeScript. El PET del portafolio queda
fuera de esta integración.

| Área | Evidencia y límite |
| --- | --- |
| Escritorio | Existen ventana flotante, arrastre, escala, bandeja, ajustes, vista de conversación, arranque optativo en el perfil normal, y ocultación ante pantalla completa. En la prueba nativa, Electron abrió el perfil temporal, contestó a una operación local y cerró sus interfaces por CLI autenticada. La transparencia ajustable por el usuario, el panel JARVIS y las pruebas físicas de juegos siguen pendientes. |
| Animación | Pixi usa el modelo y animaciones aprobados, estados de voz y audio, salida y retorno. El renderer suspende Pixi al ocultar el PET. Los eventos de investigación, permiso y delegación reales del Core aún no alimentan el perfil temporal. |
| Voz | Se conservan dictado progresivo, síntesis local por fragmentos, interrupción opcional, selección de dispositivos y controles de sesión. Las 26 pruebas de voz verificaron contratos; el smoke de esta entrega desactivó la voz y el caso auditivo humano sigue pendiente. |
| Core y Mindspace | El cliente normal tiene un transporte autenticado y reconexión. La ejecución verificada del perfil temporal mostró estado desconectado y no abrió la base protegida. CT101 respondió en una comprobación de solo lectura: gateway, proxy y Ollama activos. El alcance efímero autenticado para turnos, los eventos del Core y la continuidad con WhatsApp y Mindspace siguen pendientes. |
| Investigación | Ya existen comandos locales de búsqueda y lectura HTTPS en Chromium. La prueba nativa de esta entrega verificó un documento sintético con texto hostil aislado del bridge. La búsqueda pública se verificó en la entrega anterior del perfil. Persistencia, delegación y citas del Core siguen pendientes. |
| Captura y Windows | El cliente tiene selección de fuente y aprobación explícita para acciones de pantalla. No se capturó pantalla, audio ni aplicaciones personales en esta auditoría. Falta aceptación física del consentimiento, exclusiones y revocación. |

### Windows e inferencia

Windows 11 Home 26200, Ryzen 5 5500 de 6 núcleos/12 hilos, aproximadamente
15,9 GiB de RAM visible (7,3 GiB libres en la primera muestra) y 81,8 GiB libres
en C:. RTX 2060 de 6 144 MiB, driver 621.01. En la primera muestra, el sistema
reportó 1 815 MiB usados, GPU 0% y 38,50 °C. Son métricas del sistema; el
consumo atribuible al PET y el impacto sobre FPS siguen por medir. Los modelos
Windows Qwen 2B y 4B tienen los mismos IDs observados en CT101. El 9B no estaba
instalado en Windows y no se descargó.

Ollama Windows 0.40.25 tenía inicialmente Gemma 3 1B residente en GPU. Su
listener se observó en la dirección comodín IPv6; esta comprobación no prueba
alcance de red ni publicación a Internet. Verificar bind y alcance efectivo
antes de conectar los nodos. El worker nuevo escucha exclusivamente en
127.0.0.1. No se cambiaron Ollama, firewall, servicios de arranque ni túneles.

El worker temporal rechazó una carga real por pantalla completa aun con
GPU libre. No se forzó la ejecución del modelo. Por tanto, esta entrega
carece de comparación TTFT/tokens/s CPU-RTX y de prueba física de descarga
de modelos con Gaming. La sonda del servidor y el ensayo RTX aislado anterior
usan condiciones distintas. Véanse [línea base CT101](../../runtime/docs/SERVER_AUDIT_2026-12-20.md)
y [ensayo anterior](DESKTOP_BRIDGE_JOBS.md).

## Incremento B · Oferta autenticada de cómputo

El worker conserva `/health`, `/chat` y la transcripción optativa. El nuevo
`GET /v1/status` usa el mismo bearer, HTTP loopback y `Cache-Control: no-store`.
Expone versión, estado de admisión, motivo, ocupación y métricas limitadas a
RAM, GPU, VRAM, temperatura, motores de vídeo y señales de escritorio.
Los nombres de procesos, títulos, archivos, entradas y capturas quedan fuera
del payload. El lector de servidor solo se conecta a 127.0.0.1 con un puerto
explícito, rechaza redirecciones y respuestas incompatibles y calcula el
vencimiento desde el inicio local de la consulta, como máximo 10 s. Todavía
no se conectó al proxy ni existe un sondeo periódico.

La admisión verifica escritorio interactivo, actividad de usuario, pantalla
completa, procesos de juegos, Sunshine/Moonlight, motores de vídeo, presupuesto
de RAM/VRAM y ausencia de modelos en Ollama antes de arrancar. Ante falta de
telemetría no ofrece cómputo. La presencia del proceso Sunshine es una señal
conservadora, incluso cuando no hay streaming. El trabajo activo vuelve a
comprobar las señales del escritorio y procesos. El marcador de pausa
conserva el control manual existente. La liberación real de VRAM después de
una cancelación sigue pendiente.

La enumeración Win32 nativa tardó **3,76 ms** de mediana frente a **304,18 ms**
de `tasklist` (cinco muestras por método). El HTTP loopback autenticado,
incluida telemetría real Windows y NVIDIA con la admisión bloqueada, tardó
**62,72 ms** de mediana (58,58–92,18 ms, cinco muestras). La prueba observó
full screen, rechazo sin credencial y pausa en un directorio temporal.
Se usó una credencial efímera y puerto elegido por el sistema.
[Win32 y sesión interactiva](https://learn.microsoft.com/en-us/windows/win32/api/winuser/nf-winuser-getlastinputinfo) ·
[NVIDIA SMI](https://docs.nvidia.com/deploy/nvidia-smi/)

Para el piloto posterior, reutilizar el transporte privado existente con
SSH autenticado y verificación de host. Limitar ambos extremos a loopback.
Probar caducidad ante caída de túnel y rotación operativa de credenciales antes
de activar asignaciones. El bearer no se serializa en logs, memoria compartida
ni estado visual. El protocolo actual usa consulta efímera; heartbeat continuo,
alta/baja de nodos y revocación operativa por equipo siguen pendientes.

## Fases y aceptación

| Fase | Criterio de salida |
| --- | --- |
| A | Inventario y pruebas del perfil nativo con base protegida. Añadir medición atribuible de CPU, RAM, GPU y FPS en reposo, juego y streaming. |
| B | Oferta autenticada y caducidad verificada en loopback. Completar piloto de túnel, heartbeat y revocación; ejecutar una carga RTX sintética con el escritorio elegible. |
| C | Definir LOCAL por defecto, BALANCED con presupuesto, IDLE BOOST tras estabilidad y GAMING con veto. Verificar cancelación, liberación de VRAM y fallback en CT101. Respetar leases y reintento por trabajo, sin duplicar acciones externas. |
| D | Consumir estado verificado del Core y del computador, separar vista compacta y expandida. Los estados de permiso, tarea, desconexión y residentes requieren eventos reales. |
| E | Prueba de PTT, STT, TTS progresivo y cancelación con micrófono/altavoz físicos, español/inglés y eco. Percepción continua bajo consentimiento revocable. |
| F | Consultas con fuentes, progreso y cancelación observable, delegación a Aqua y Rebecca. Autoridad e idempotencia de tareas residen en el servidor. |
| G | Validar consentimiento, ventana seleccionada, OCR y herramientas estructuradas. Registrar alcance y validar revocación antes de exponer acciones. |
| H | Continuidad autorizada PET/WhatsApp/Mindspace. Seguir con memoria, cronología, proactividad y controles Guardian del plan maestro. Comprobar reinicio y reconciliación sin escritura de producción. |
| I | Validar PC físicamente apagada, reconexión, tareas persistentes en entorno aislado, duplicados, permisos, rendimiento en juegos, estado real de Mindspace y regresiones generales. Comparar calidad, latencia, carga y consumo con modelos instalados en ambos nodos. |

El almacenamiento `karen-data` y la copia integral independiente siguen
pendientes por decisión del operador. Este bloqueo permite trabajo reversible
y pruebas aisladas. La persistencia nueva, las migraciones y la activación
del túnel en producción quedan detrás de la recuperación y aprobaciones
correspondientes. Véase [plan maestro](../../runtime/docs/SERVER_EVOLUTION.md).

## Comprobaciones de la rama local

- Build, auditoría de fuentes, 269 pruebas TypeScript y 26 contratos de voz.
- Smoke Electron con perfil temporal, conexión explícitamente desconectada,
  base protegida sin crear, aislamiento Chromium y cierre autenticado.
- Nueve pruebas Python del puente, contrato de oferta en el runtime y diez
  pruebas Node de agenda/residentes.
- El runtime clásico espera `runtime/desktop-pet` en Windows. En el checkout
  aislado se recreó esa unión hacia `pet/` del mismo commit para cargar los
  esquemas versionados. La primera ejecución sin la unión falló por ausencia
  de esos esquemas. La unión se mantiene fuera de Git.
- Suite final del runtime: 730 casos, 11 omitidos y cero fallos en 94,523 s
  con la unión de compatibilidad aislada.
