# Karen Neural Core

Instalado en CT101 el 2026-12-04. Acceso LAN: http://192.168.100.41:8766/.
Interfaz independiente; Tkinter y Pet conservados. Inspiración visual:
https://github.com/AbhishekSharma55/llm-illustration, sin dependencia de ese código.

## Operación

`karen-neural.service` sirve HTML, CSS, Three.js compilado y `/events` por SSE.
Solo observa: no ofrece chat, herramientas, prompts ni API de control en la LAN.
HTTP sin autenticación destinado exclusivamente a una LAN confiable; no publicar
en Internet. Rechaza clientes públicos, Host/Origin ajenos y CORS. No cambia red,
firewall, credenciales, gateway, cron ni Ollama. Ollama/proxy siguen en loopback.
El listener admite renovaciones DHCP; la URL cambia si cambia la dirección del CT.

Una muestra compartida cada 500 ms lee el feed autenticado del proxy existente;
recursos y `/api/ps` cada cinco segundos. CPU/RAM indican la vista real del SO o
cgroup; no son recursos agregados de Proxmox. Tokens/s y latencia pertenecen a la
última petición terminada, no a una estimación instantánea. Sin dato se muestra —.
Gateway accesible significa puerto TCP disponible, no salud de todos sus canales.

Render exclusivamente cliente: 150 nodos/24 FPS en móvil o equipo limitado;
280/30 FPS en el resto, pixel ratio acotado, sin postprocesado. Ocultar la página
cierra SSE y suspende requestAnimationFrame; movimiento reducido evita giro y
pulsos. El observador no hace llamadas de inferencia.

## Contrato para futuros clientes/Pet

`GET /neural/snapshot?after=N` en el proxy requiere su Bearer existente.
Schema 1: epoch, cursor, reset_required, events, active y last. Buffer volátil de
128 eventos; reinicio cambia epoch. IDs monótonos por época; resync de snapshot
al conectar y dedupe por ID, sin prometer reproducción completa tras una caída.
SSE LAN `event: snapshot` añade backend, sampled_at y telemetry. No contiene
prompts, respuestas, herramientas/argumentos ni credenciales. La web también emite
`karen:neural` dentro de la página. Pet puede consumir SSE desde su proceso principal.

Estados: idle, routing, processing, generating, memory, tools y error. Generación
agrupada a máximo cuatro pulsos/s por petición. Memoria carece de fuente activa en
el servidor actual. Herramientas refleja resultados reales recibidos por el proxy,
no inicio/fin de ejecución en gateway. No inferir ejecución desde una propuesta
del modelo. HA/servidores permanecen desconectados sin credenciales/adaptadores.

## Compilar e instalar

En `runtime/neural_web`: `npm ci --no-audit --no-fund`, `npm run build`.
En `runtime`: `python deploy/server/publish_neural.py --bind 192.168.100.41`
revisa; añadir `--apply` instala con el transporte SSH/pct existente, hashes,
backup privado, escritura atómica y rollback. Rechaza un proxy no revisado y exige
reposo si cambia ese código. Actualizar estáticos no espera ni interrumpe inferencia.
Solo reinicia el proxy si cambió su código; nunca gateway u Ollama.
La actualización de inferencia exige que su módulo de eventos esté instalado.
Reaplicación y reinicio del observador verificados. Servicio enabled y CT onboot=1.

## Evidencia de aceptación

- Build esbuild y compilación Python correctos; suite completa: 539 pruebas OK.
- Gateway real, sesión de aceptación sin entrega: 17+26 devolvió 43 en 36,162 s.
  Trace: 34884,15 ms, 3 tokens, 6,852 tokens/s. El feed registró routing,
  processing, generating e idle; el navegador recibió actividad real.
- Segunda consulta al proxy instalado: secuencia 1–12 correcta, 38 tokens,
  15,895 s. Navegador recibió selección/procesamiento y 14 pulsos de generación.
- Offline/online reales del contexto Chromium, datos borrados y reconexión OK.
  Reinicio real de karen-neural recuperó SSE; otros tres servicios conservaron PID.
- Chromium PC, emulación iPhone 390x844 e iPad 820x1180: sin errores JS ni overflow;
  arrastre, teclado, centrar, pausa y reduced-motion comprobados. Handler de
  visibilidad probado con evento controlado; no equivale a prueba física Safari.
- WhatsApp configured/linked/running/connected sin último error; lectores health
  OK con credenciales systemd existentes. Cron listado: cinco tareas, sin cambios.
- Observador con tres vistas: 0,294% de un núcleo durante 10 s y 12578816 bytes
  de RAM. Muestra acotada; no acredita una mejora de latencia de inferencia.

Pendiente: Safari/dispositivos físicos, reinicio completo del CT/host y fuentes
operativas de memoria, ciclo de herramientas, HA y servidores. No se reinició
infraestructura ni se ampliaron permisos para cubrir esas pruebas.

## Ajuste a referencia visual — 2026-12-04

Sustituida la malla superficial regular por volumen irregular: 28 % de nodos
interiores, conexiones locales y cuerdas largas. PC: 280 nodos/3351 conexiones;
móvil: 150/1209. Nodos y red blancos, tres ramificaciones de pulsos rojizos durante
generación real. Se conservan colores de otros estados, límites de FPS y suspensión.
Registro inferior de seis filas con hora/estado/modelo; agrupa eventos recibidos,
sin prompts, respuestas ni actividad inventada. La rotación ambiental es decorativa.

Build y tres pruebas de geometría correctos; 15 pruebas Python dirigidas correctas.
Vista PC 1440 y tamaños 390/820 sin overflow ni errores JS. Pausa/centrar correctos.
Consulta real por el proxy: secuencia 1–12 correcta, 38 tokens, 15,868 s. Web mostró
generación, destellos rojizos, 14 eventos agrupados y retorno a reposo. Actualización
instalada por hashes mientras una inferencia anterior seguía activa, sin reiniciar
proxy, gateway u Ollama. No se repitió la suite completa de 539 por cambios gráficos.
