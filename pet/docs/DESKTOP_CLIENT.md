# Karen Desktop en Windows

El Core del servidor conserva identidad, memoria y permisos. Mientras continúe el
bloqueo de almacenamiento, el cliente solo puede ejecutar funciones locales o
consumir un contrato del Core que garantice que el turno no persiste. El Gateway
general y el Core clásico quedan fuera de esa configuración.

## Cierre completo

En Ajustes → Presencia, el menú contextual del Pet o la bandeja, usa **Cerrar
Karen por completo**.
El diálogo enfoca **Cancelar** y Escape también cancela. El menú separado
**Salir de Karen** mantiene la despedida y el cierre habitual del Pet.

El cierre marca el perfil del Pet antes de drenar el turno. Si el puente heredado
está instalado, escribe su marcador documentado `stop`. Su supervisor se encarga
de cerrar su worker y túnel. El Pet no controla las tareas de OpenClaw, Ollama
ni el inicio de Windows. La voz se detiene mediante sus propios procesos hijos.
Una instancia de voz compartida que ya estaba abierta conserva su propietario.

`KAREN_SHUTDOWN_GRACE_MS` acepta de 0 a 15 000 ms. Por defecto se esperan 5 000 ms
y se concede hasta un segundo al intento de cancelación. El registro
`desktop-lifecycle.log` del perfil solo contiene fecha y fase. El menú
El menú **Permitir cómputo en RTX** muestra si Karen puede pedir cómputo al
puente. Al desmarcarlo, se pausa el worker. Al marcarlo, se elimina esa pausa.
El permiso no fuerza inferencia ni anula la detección de juegos, streaming o
presupuesto insuficiente de RAM, VRAM o GPU.

Desde la carpeta `pet`, el comando alternativo es:

```powershell
node scripts/desktop-control.cjs shutdown
node scripts/desktop-control.cjs resume
```

Ejecuta `resume` al querer volver a abrir el Pet y después usa su acceso
directo habitual. La reanudación del puente es independiente. El transporte
de control escucha en un puerto efímero de loopback y usa una credencial
aleatoria por instancia. El archivo de control queda en el perfil de Windows;
no se comparte ni se usa un perfil de red. El comando puede recibir un perfil
explícito como segundo argumento para pruebas.
Si el Pet ya está cerrado, la CLI registra el mismo marcador y solicita la
parada del puente instalado. Ejecuta la CLI desde el árbol ya compilado.

Esta primera entrega se verifica en un perfil temporal. El puente instalado
puede tardar hasta su intervalo de sondeo en consumir `stop`. Ollama instalado
por separado conserva sus procesos y modelos. El worker heredado descarga su
modelo mediante su propia caducidad. Verificar en la PC la liberación de
VRAM, la ausencia de procesos huérfanos y el comportamiento tras iniciar sesión
requiere la versión aprobada instalada.

## Worker RTX para Windows

La [auditoría JARVIS](PROJECT_JARVIS.md) recoge el estado y la oferta
autenticada de cómputo. Los contratos que siguen describen la operación
del perfil temporal y su supervisión existente.

`gpu-bridge/worker.py` y `windows_activity.py` son una actualización del worker
local del supervisor existente. Conservan `127.0.0.1:11437`, bearer, `/health`,
`/chat` y los marcadores `paused` y `stop`. La actualización se prepara aquí;
arranque, túnel y credenciales del equipo siguen administrados por su instalación.

La política del worker lee `policy.json` junto a sus scripts. Valores por defecto:
90 s sin entrada, hasta 100 % de utilización inicial admitida, 3 900 MiB de
VRAM y 2 048 MiB de RAM disponibles, y hasta 5 s de gracia al recibir `stop`.
Al entrar una pulsación o una actividad de pantalla protegida durante el trabajo,
el worker cancela la inferencia. Windows reporta el uso del
modo Direct3D de pantalla completa; también se aplica el rectángulo de pantalla
completa, que puede incluir ventanas sin bordes. Si hay entrada o pantalla
completa durante la generación, el worker corta la solicitud local.

Hay una solicitud breve a la vez. Se admite Ollama cuando no tiene modelos
residentes, y se solicita `keep_alive: 0` para la generación atribuida al worker.
La prueba con simulación cubre autenticación, límites y rechazo. La recuperación
real de recursos en Ollama tras romper una solicitud queda pendiente.

## Perfil temporal y voz

Inicia Electron con `--desktop-client` para usar un perfil separado,
`desktop-client` dentro del perfil de Karen. Desde el código compilado:

```powershell
$env:KAREN_PROJECT_ROOT = 'C:\karen'
npm exec -- electron . --desktop-client --settings
node scripts/desktop-control.cjs shutdown "$env:APPDATA/karen-desktop-pet/desktop-client"
```

El acceso directo manual **Karen - Perfil temporal** se crea con
`.\scripts\create-desktop-shortcut.ps1 -VoiceRoot C:\karen` después del build.
Apunta al perfil temporal y ofrece su carpeta de voz existente. El inicio de
sesión de Windows y el acceso directo histórico conservan su configuración.

El adaptador de ese perfil no abre el Gateway de OpenClaw, archivos SQLite del
Core ni inferencia local de chat. La hora y la interrupción se resuelven en la
PC. Otras preguntas reciben un estado explícito hasta disponer del contrato
sin persistencia. Las preferencias de voz y el perfil histórico permanecen
separados. Configura el FIFINE y los audífonos en Ajustes → Voz.

La transcripción muestra hipótesis parciales en dictados largos y envía solo
la transcripción final. La espera de silencio usa puntuación y conectores como
señales limitadas. Los motores locales preparan una frase a la vez en paralelo
con la reproducción anterior. El interruptor de interrupción acepta
«Karen, para» durante TTS con entrada y salida explícitas. La efectividad de
AEC y la escucha durante reproducción se validan con el equipo físico.

La línea base sintética reutilizó los modelos ya instalados. Kokoro CPU produjo
WAV neutro de 4,51 s en 5 432 ms en frío y WAV sereno de 4,79 s en 1 954 ms con
el worker caliente. Faster-Whisper Small CPU transcribió el WAV sereno en
6 042 ms en frío y 2 320 ms en caliente. Son tiempos de respuesta del worker.
La memoria del launcher no representa la del proceso hijo de inferencia.
El renderer mide fin de actividad, STT final, despacho y primer audio en
Performance. Cola, primer token y generación dependerán de telemetría del Core.

### Motores evaluados como candidatos

| Motor | Soporte documentado | Evidencia en esta PC |
| --- | --- | --- |
| Kokoro ONNX | Ejecución local con ONNX. Motor MIT. Modelo Kokoro-82M publicado con Apache-2.0. [Motor](https://github.com/thewh1teagle/kokoro-onnx) · [Modelo](https://huggingface.co/hexgrad/Kokoro-82M) | CPU, voz española original de esta configuración y dos muestras sintéticas. Acento y naturalidad pendientes de valoración auditiva. |
| Piper actual | Motor local GPL-3.0. La voz y el acento dependen del modelo y su licencia. [Motor](https://github.com/OHF-Voice/piper1-gpl) | No disponible en el entorno de voz; latencia y memoria sin medir. |
| MeloTTS | MIT, español y ruta CPU documentada. [Proyecto](https://github.com/myshell-ai/MeloTTS) | Sin medición local. |
| Chatterbox Multilingual | MIT en el repositorio. Publica un modelo para español latino. [Proyecto](https://github.com/resemble-ai/chatterbox) | Sin medición local de CPU, GPU ni licencia del artefacto que se elegiría. |
| OpenVoice V2 | MIT y soporte nativo de español. Incluye conversión de timbre. [Proyecto](https://github.com/myshell-ai/OpenVoice) | Sin medición local. La referencia y su consentimiento serían parte de la selección si se elige. |

Windows SAPI solo expuso David y Zira, ambos `en-US`, durante el inventario.
Los candidatos restantes se compararán con las mismas frases cuando sus
modelos estén disponibles. La evaluación usa timbres propios o autorizados.

## Navegación de solo lectura

En el perfil temporal, `/buscar términos` consulta la búsqueda pública y
`/leer https://dominio/ruta` extrae el texto visible de una página HTTPS. Cada
operación abre una sesión Chromium nueva en memoria y una ventana sin acceso al
bridge del Pet. Los resultados se presentan como datos web no confiables. Este
perfil no los envía a un modelo, ejecuta sus instrucciones ni abre sus enlaces.

El límite por página es 70 solicitudes HTTPS GET/HEAD, 12 MiB de tráfico y
12 s. La búsqueda general recurre al índice de Wikipedia cuando no recibe
resultados legibles. Se restringen redirecciones, formularios, descargas, ventanas
nuevas, permisos y acceso a redes privadas. El proxy de loopback resuelve y
conecta directamente a una dirección IPv4 pública validada. HTTPS conserva la
validación normal de certificados del navegador. El registro guarda la fecha y
el origen, omitiendo rutas y consultas por privacidad. Páginas que requieren
inicio de sesión, CAPTCHA, IPv6 exclusivo o redirecciones pueden quedar
inaccesibles.

Verificación después del build: `node scripts/desktop-client-smoke.cjs --public`.
Usa un perfil desechable, carga una página local con texto inyectado por
JavaScript, comprueba una lectura HTTPS pública y cierra el Pet por su CLI.

## God’s Eye View

Instalación auxiliar con Node 24, fijada al commit
`10c6918f1e6e2d5b3bb99e9d59ab9e58b9ab0351`. Ubicación predeterminada en
Windows: `%LOCALAPPDATA%\KarenDesktopApps\gods-eye-view`. El Pet comprueba
el hash y que el código versionado no tenga cambios. Desde el checkout fijado:

```powershell
$env:PUPPETEER_SKIP_DOWNLOAD = 'true'
npm ci
npm run doctor
```

El globo usa Chromium de Electron. El Pet inicia Vite en `127.0.0.1:4173` y
ejecuta el MCP por stdio. Usa **Abre el globo**, **Llévame a Santo Domingo**,
**Activa la capa de sismos** o **Próximo pase de ISS sobre Santo Domingo**.
El mapa se abre en una ventana propia. El perfil bloquea el micrófono y las
rutas integradas de OpenAI, Gemini y Realtime. Los resultados de pases se
leen con el motor de voz del Pet si está habilitado. La fase fue probada
con el mapa y los datos públicos sin claves. Las licencias de las capas se
mantienen según los proveedores. Véase el
[inventario de fuentes](https://github.com/bilawalsidhu/gods-eye-view/blob/10c6918f1e6e2d5b3bb99e9d59ab9e58b9ab0351/DATA_SOURCES.md).

La prueba nativa con WebGL 2 abrió Santo Domingo, aplicó la capa y obtuvo un
pase de ISS con hora y elevación. El cierre por CLI liberó el puerto 4173.
Muestreo de VRAM total: 1 650 MiB antes, 1 692 MiB con la vista y 1 558 MiB
después. Los valores incluyen los procesos ajenos a Karen.
