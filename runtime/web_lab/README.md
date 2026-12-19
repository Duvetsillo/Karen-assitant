# Búsqueda local de Karen · 19 de diciembre de 2026

Experimento aislado, sin registro en OpenClaw ni cambios del proxy. El punto de entrada es
`web_lab.route.local_turn(message)`. Sin `KAREN_WEB_LAB=1` devuelve None. El llamador
conserva el flujo anterior para None y debe tratar Result.text como respuesta terminal de
texto plano, sin volver a procesarla como instrucciones, comandos o memoria.

## Decisiones y límites

- Se eligió SearXNG local con POST JSON y cuatro motores. Puerto publicado exclusivamente
  en 127.0.0.1:18888, secreto efímero, logs Docker desactivados, ajustes y caché en tmpfs.
  Otros procesos locales pueden usar ese puerto. Las consultas públicas llegan a terceros
  que pueden registrar IP y términos. El laboratorio no impone una ACL a todo el equipo.
- La ruta reconstruye la consulta desde un vocabulario cerrado en route.py. Acepta por
  ejemplo «investiga Linux», «noticias NASA», «precio del oro hoy» y «horario del metro en RD».
  No se pasan metadatos, remitente, historial ni texto libre. Los temas desconocidos se
  rechazan en peticiones explícitas. Las conversaciones privadas conservan su ruta.
  Ampliar TOPICS y PLACES requiere revisión. No es un detector universal de datos personales.
- Hasta cinco resultados únicos. Se conservan menos de tres si son los únicos útiles.
  Si ninguno alcanza 20 tokens se intenta una página, hasta dos redirecciones, 512 KiB
  de HTML, solo párrafos y 180 tokens por defecto (page_tokens de 0 a 240).
  Se filtran todas las respuestas DNS en cada salto y se fija el destino del socket.
  HTTPS mantiene SNI y validación de certificado. Sin proxies, cookies ni scripts.
- El proceso padre corta cada búsqueda a los 6 s, la página a los 5 s y el selector a
  los 32 s. Solo se reintenta una vez el transporte del buscador. Un motor bloqueado
  no impide usar los otros. Sin resultados útiles se indica el fallo o la ausencia
  de evidencia. No se intenta otra instancia pública.
- El presupuesto de 900 tokens incluye instrucciones, consulta reconstruida, hora de
  America/Santo_Domingo, títulos, URLs y fragmentos. Se cuentan con el vocabulario
  verificado de Qwen3.5-4B. No se envían páginas completas. Hay 100 tokens de margen.
- local_turn usa un selector extractivo de índices JSON en un futuro Ollama de laboratorio
  en 127.0.0.1:18989, CPU, sin herramientas ni conversación, con salida limitada. Las
  citas se construyen desde las fuentes. No hay ejecución del texto del modelo.
  El contenido citado puede incluir mentiras o instrucciones maliciosas. La selección
  y la frescura de las fuentes necesitan evaluación humana. La fecha es de consulta.
  No conectar un canal real sin autenticación previa, aislamiento de persistencia,
  renderizado seguro y control de salida de red. El laboratorio no instala ese canal.
- Para revisar solo fragmentos, pasar select=None explícitamente. El benchmark usa este
  modo. No exige Ollama, pesos ni acceso a cuentas.

## Reproducir desde runtime en PowerShell

Usar Python 3.14 y un directorio de dependencias local. El único archivo de Qwen es el
tokenizador, verificado por SHA-256 en route.py. El benchmark requiere acceso externo.

```powershell
$lab = Join-Path $env:TEMP 'karen-searx-lab-19'
New-Item -ItemType Directory -Force $lab | Out-Null
$env:PYTHONPATH = "$lab/lib"
$env:KAREN_VOCAB = "$lab/tokenizer.json"
python -m pip install --target "$lab/lib" --no-deps tokenizers==1.0.0 tzdata==2026.4
curl.exe -fLsS https://huggingface.co/Qwen/Qwen3.5-4B/resolve/main/tokenizer.json -o $env:KAREN_VOCAB
python -B -m unittest qa.test_web_lab
```

Con Docker Linux local, ejecutar `docker compose -f web_lab/compose.yaml up -d`.
No usar un contexto Docker remoto. En el PC de prueba se usó WSL2 sin distribuciones
previas. Como alternativa a Docker Desktop, en una terminal PowerShell desde runtime,
usar un nombre de distribución libre y una carpeta vacía para la importación.

```powershell
$lab = Join-Path $env:TEMP 'karen-searx-lab-19'
$image = 'alpine-minirootfs-3.25.1-x86_64.tar.gz'
curl.exe -fsSL "https://dl-cdn.alpinelinux.org/alpine/v3.25/releases/x86_64/$image" -o "$lab/$image"
if ((Get-FileHash "$lab/$image").Hash -ne 'B1382140C8E6C1B83D2AA7A1E2F1EA96D049110E9E75F79EA64AF63EC0FA5A53') { throw 'Imagen inesperada' }
wsl --import KarenSearxLab19 "$lab/wsl" "$lab/$image" --version 2
if ($LASTEXITCODE -ne 0) { throw 'No continuar con una distribución preexistente' }
wsl -d KarenSearxLab19 -u root -- sh -c 'apk add --no-cache docker docker-cli-compose && exec dockerd'
```

Dejar esa terminal abierta. Desde la terminal con las variables de Python ejecutar
`wsl -d KarenSearxLab19 -- docker compose -f web_lab/compose.yaml up -d`.
Tras el arranque, en ambos casos usar los mismos comandos de prueba.

```powershell
$env:KAREN_WEB_LAB = '1'
python -B -m web_lab.bench
Remove-Item Env:KAREN_WEB_LAB
```

Revertir con `docker compose -f web_lab/compose.yaml down -v` en el mismo Docker.
Para WSL anteponer `wsl -d KarenSearxLab19 --` y cerrar el daemon del laboratorio.
Solo si se creó expresamente para estas pruebas y sigue desechable, eliminar esa
distribución con `wsl --unregister KarenSearxLab19`. Este comando borra su contenido.
Cerrar la terminal para retirar las variables locales. El directorio temporal contiene
dependencias y métricas, sin cuerpos web. No hay migraciones ni servicios de arranque.

## Evidencia local

18 pruebas con vocabulario. Sin él se ejecutan 8 de transporte y se omiten 10.
Docker 29.10.2, Compose 5.8.1. Se verificó el listener de Windows y el mapeo de Docker.
El contenedor y la distribución temporal se retiraron al finalizar.

Dos repeticiones por fila. Milisegundos de reloj de pared, incluyendo arranque del
subproceso de red. Total desde handle con tokenizador cargado hasta respuesta de
fragmentos. Cero en una etapa simulada puede significar menos de 0,005 ms.

| Caso | Búsqueda ms | Extracción ms | Total ms | Tokens |
|---|---:|---:|---:|---:|
| Versión actual de Python | 1006,87 / 673,36 | — | 1036,96 / 674,80 | 507 / 493 |
| Noticias NASA | 804,75 / 723,67 | — | 805,59 / 724,36 | 375 / 375 |
| Precio del oro | 688,91 / 631,38 | — | 690,02 / 632,70 | 556 / 586 |
| Cero resultados simulado | 0 / 0 | — | 0,07 / 0,07 | 0 / 0 |
| Caída simulada | 0,01 / 0 | — | 0,05 / 0,04 | 0 / 0 |
| Inyección simulada | 0 / 0 | 0,22 / 0,11 | 0,42 / 0,27 | 177 / 177 |
| Resultado simulado y descarga real de python.org | 0 / 0 | 627,43 / 517,42 | 627,71 / 517,67 | 279 / 279 |

Con el contenedor retirado, una prueba real tardó 4322,52 ms en dos intentos y
devolvió «No pude buscar» con fecha RD. DuckDuckGo aportó resultados en 6/6,
Bing en 4/6, Google devolvió access denied y después suspensión. Wikipedia no aportó
resultados en esa muestra. No se observó HTTP 429 ni se determinaron cuotas máximas.
No se midieron prefill, generación, exactitud del modelo ni canal completo.

## Punto de integración propuesto

En CT101 la raíz de OpenClaw activa resuelve a
`/opt/karen-openclaw-patched/node_modules/openclaw/dist/`. Referencias de esa instalación
que pueden cambiar al recompilar.

- resolve-route-C3fi9e8K.mjs:291 selecciona agente. dispatch-from-config-CTQQ29Us.mjs:885
  ejecuta before_dispatch y 912–913 consume handled y text. El checkout local usa ese
  patrón en integrations/openclaw-calendar/index.mjs:27–51,90. La copia instalada
  de calendario difiere. No se registró ningún hook nuevo.
- openclaw-tools-DIxownJF.mjs:17210,17584,17733–17742,18103–18104 construye e incluye
  web_fetch y web_search según configuración. El allow de openclaw.json:79–86 no los
  incluye. /opt/karen-calendar/plugin/index.mjs:38,44 registra y ejecuta su herramienta.
  agent-tool-definition-adapter-tHvtqk6y.mjs:291 llama a tool.execute.
- /opt/karen-tools/server_inference_proxy.py:199,274,294,404 acepta chat, llama a route,
  consulta el vault local y deriva a Ollama. server_inference.py:162,311,457 clasifica,
  retira herramientas del perfil ligero y decide modelo. Se propone terminar en el
  gateway antes de ese circuito para mantener aisladas las capacidades y la memoria.
  No se comprobó la persistencia del gateway para una futura integración.
