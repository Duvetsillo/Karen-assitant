# Chat neuronal: actividad real del modelo

Estado 2026-12-31: funciona en el PC con la RTX 2060 y está conectado a la Karen del
servidor (CT101). «Karen del servidor» es la opción inicial; los otros dos modelos
siguen siendo locales y sin su memoria.

## Abrir

```powershell
powershell -ExecutionPolicy Bypass -File runtime/neural_chat/start.ps1
```

Desde otra carpeta, usa la ruta completa de `start.ps1`. Abre
http://127.0.0.1:8790 (solo este equipo) cuando el servidor responde; si ya
estaba encendido, solo abre la página. Cerrar la ventana lo apaga.
Necesita Python con numpy y llama.cpp CUDA b13810 en
`C:/Tools/inference-engines/llamacpp-cuda` (`KAREN_LLAMA_DIR` lo cambia).
No hay paso de compilación ni dependencias web.

## Qué es real

`cb_eval` de llama.cpp entrega los tensores internos mientras se calcula cada token.

| Modelo | Punto | Se enciende cuando |
|---|---|---|
| Qwen3.5 4B (el archivo que usa Karen en Ollama) | 294.912 neuronas, 32 capas × 9.216 | Su valor en `ffn_swiglu` supera el percentil 99,5 habitual de su capa |
| LFM2.5 8B-A1B | 704 expertos, 22 capas × 32 | El modelo lo elige (`ffn_moe_topk`), 4 por capa |

- La media habitual tiene memoria de unos 48 tokens. Se dibujan hasta 200 neuronas
  por capa, las más fuertes; el contador incluye todas.
- Al leer la pregunta se muestra el último token de cada bloque de 256.
- Repasar muestra lo que encendió cada palabra de la última respuesta.
- Barras azules: capa en la gráfica. Ámbar: en el procesador.
- Pulso: una barra por token, tan alta como unidades encendió. Su color y el de las luces
  dicen qué hace el modelo: verde leer, violeta razonar, azul escribir, coral herramientas.
- La superficie brilla solo sobre las unidades encendidas bajo ese punto.
- Cada señal que viaja une dos unidades encendidas por el mismo token en capas seguidas,
  entre las dos más fuertes de cada una. No mide que una active a la otra.
- Es dibujo: la forma, los pliegues, las ramas, las fibras tenues, el lugar de cada punto
  (capas de delante a atrás), el apagado gradual, el recorrido de 0,2 s por las capas (orden
  real, frenado) y el brillo, igualado según la velocidad. Sin tokens no hay luces.
- No se observan atención, capas lineales recurrentes ni las dos primeras capas
  densas de LFM2.5. Una neurona encendida no equivale a un concepto.

## Karen del servidor

1. El mensaje viaja por SSH (`karen-local`) a `server/turno.mjs`, un ayudante que solo
   vive ese turno y lo entrega al gateway en `agent:main:main`: la misma conversación
   que WhatsApp, el pet y el panel de casa.
2. Karen prepara el turno como siempre: memoria, notas, documentos y herramientas.
3. Mientras dura, su proxy de inferencia ofrece cada cálculo por un socket local
   (`/var/lib/karen/neuronal/turno.sock`). El ayudante solo acepta los de un mensaje
   con el mismo texto; los demás siguen a Ollama.
4. Este motor calcula la respuesta con el texto exacto de Ollama (`_debug_render_only`)
   y devuelve texto o petición de herramienta. Lo que se ilumina es ese cálculo.
5. Al terminar suelta la gráfica y deja el modelo de Ollama cargado.

Si este lado no puede (imagen, fallo, desconexión), Karen usa Ollama y luego su ruta
de CPU, como siempre; el chat lo avisa con «Sin lectura» o «Lectura parcial». Si el PC
se apaga a mitad, Karen lo suelta a los 20 s. Las comprobaciones internas de una
búsqueda en internet también se iluminan, pero no salen como texto.

```powershell
python runtime/neural_chat/server/install.py            # revisa, no cambia nada
python runtime/neural_chat/server/install.py --apply    # instala o actualiza
python runtime/neural_chat/server/install.py --remove   # desconecta
```

El instalador edita el proxy **instalado**, que no coincide con ninguna rama, guarda un
respaldo en `/var/lib/karen/backups/neuronal-*`, espera a que Karen esté libre y
restaura si no arranca. Un despliegue posterior del proxy puede quitar el enlace: el
chat seguiría contestando, sin luces. Se repone con `--apply`.

## Convivencia con Karen

El motor carga su propia copia del modelo. Antes mira la memoria libre y pone en la
gráfica las capas que caben; el resto va al procesador. La suelta tras 45 s sin uso.
Si Karen carga su modelo mientras este chat responde, ambos superan los 6 GB y se
frenan: se observó una bajada de unos 50 a 23 t/s en este chat.

Con la Karen del servidor (una muestra): 14 s una pregunta sobre sus notas, 31 s la
agenda con una herramienta y 31 s una búsqueda en internet. Unos 6 s de cada turno son
el relevo de la gráfica. Un mensaje ajeno enviado durante un turno tardó 12 s.

## Mediciones (2026-12-31, una muestra por caso)

| Caso | Tokens/s |
|---|---:|
| 4B en gráfica, sin leer actividad (sonda) | 79 |
| 4B en gráfica, leyendo 32 capas (sonda) | 54 |
| 4B en el chat completo, gráfica libre | 47 a 50 |
| 4B en procesador, con Karen ocupando la gráfica | 11 a 14 |
| LFM2.5 8B-A1B, 17 capas en gráfica y 5 en procesador | 47 |

Comprobación de lectura: `silu(ffn_gate) * ffn_up` recalculado con numpy coincide con
lo leído en las 32 capas, con un error relativo máximo de 1,7e-7.

## Razonar

Con Razonar, el 4B puede dar vueltas sin acabar. A los 700 tokens se cierra el
razonamiento y contesta. El texto del razonamiento no se guarda.

## Seguridad y datos

Escucha en 127.0.0.1, valida Host y Origin y exige JSON. Las conversaciones están en
el almacenamiento del navegador; el servidor no escribe archivos ni registros. Con la Karen del servidor, el turno queda
también en el historial de ella. No se abre ningún puerto y la clave del gateway no sale
de CT101. `KAREN_NEURAL_SESSION` cambia la conversación para hacer pruebas.

## Pruebas

```powershell
cd runtime
python -m unittest qa.test_neural_chat qa.test_neural_link
node --test qa/test_neural_chat_web.mjs
```

## Límites

`llama_native.py` copia las estructuras de b13810: otra versión exige revisarlas.
Al cargar se comprueban los valores predeterminados y se rechaza si no cuadran.

## Vista (2027-01-01)

Holograma turquesa con relieve: pliegues que crecen en una malla de 240.680 triángulos,
surcos principales, cerebelo y tronco. Las luces se dibujan por delante de la superficie;
solo la distancia las atenúa. Rueda o más y menos acercan hasta entrar; «Ampliar» agranda
el panel. En la RTX 2060 la página se mantuvo a unos 180 fps con el modelo respondiendo y
el cerebro se redibuja a 40 como máximo en ese momento (60 en reposo). Sumó unos 60 MiB de
memoria gráfica en una comparación. Con dos modelos cargados a la vez (5,7 de 6 GB) la
animación llegó a congelarse mientras el texto seguía.
