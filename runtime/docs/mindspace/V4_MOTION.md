# Mindspace v4 — movimiento y ambiente

## Alcance y recuperación

Intervención local posterior a `6293047`. Sin rediseño de interfaz, cambios de
salas, coordenadas iniciales, velocidad (76 unidades/s), física o permisos.
No modificar servicios, integraciones o producción; sin push ni despliegue.
Renderizador: `v4-art.mjs`; controles: `v4.mjs`; física intacta: `v4-world.mjs`.
Mapa limpio y personajes ya estaban separados: no se retoca `residence-v4.png`.

Respaldo anterior: `.private/mindspace-v4-motion-before-20261211`, con manifiesto
SHA256 y archivos anteriores. Se conservan los cambios ajenos que muestra Git.

## Checkpoint 1 — caminata

Dayver usa atlas RGBA 4×4: filas abajo/izquierda/derecha/espalda y columnas
reposo/paso izquierdo/contacto/paso derecho. Identidad conservada: rizos, piel
morena, ropa negra y taza. Archivo existente `art/characters-v4.png`, sin rutas
nuevas en el servidor. Personajes fundadores siguen en su atlas de expresiones.
Imagen generada con herramienta integrada, tomando el sprite vigente como
referencia; no se redibuja el mapa. El vapor queda fuera del sprite para animarlo.

La animación avanza cada ocho unidades realmente recorridas, no por tecla pulsada.
Bloqueo contra pared no produce pasos en el sitio. Soltar teclado/táctil o perder
foco selecciona inmediatamente reposo en la última orientación. Escala uniforme
y anclaje de pies para evitar saltos de tamaño entre frames. Física reutilizada.

Ejecutar desde `runtime`:

```powershell
node --test qa/test_mindspace_v4.mjs
$env:KAREN_QA_PYTHON='C:\Users\Dayve\AppData\Local\Python\pythoncore-3.14-64\python.exe'
node qa/verify_mindspace_v4.cjs --walk-only
```

Abrir `/v4` en el servidor local existente (8784) y recargar. No abrir el HTML
por `file://`. Para reanudar, comprobar este checkpoint, Git y las pruebas antes
de continuar con ambiente. El generador se usó solo para preparar el asset;
la ejecución del navegador no llama modelos.

Verificado antes del ambiente: siete contratos Node correctos y navegador
Chromium con cuatro orientaciones reales, cambio de frame al recorrer distancia,
reposo inmediato al soltar y orientación conservada. Cero errores JS. Punto de
continuación funcional: seguir por los tres efectos ambientales, no repetir mapa.

## Checkpoint 2 — ambiente

Capa `world-ambient` separada del mapa y los personajes, sin capturar pulsaciones.
Tres familias: vapor anclado a la taza, cursores discretos en monitores de oficina/
Servidores/Rebecca y variaciones lentas de luces de racks. Son decoración, nunca
métricas reales o indicadores de ejecución. El mapa original permanece idéntico.

Actualización a ocho Hz en reposo y reutilización del frame de movimiento al
caminar. Sin timer ambiental al cerrar sesión, ocultar la pestaña o activar
movimiento reducido. Reduced-motion limpia la capa; los pasos funcionales siguen
disponibles. No peticiones adicionales a modelos, datos o servicios.

Verificación: ocho contratos Node y aceptación Chromium de capa separada,
variación lenta y pausa/limpieza al cambiar reduced-motion. Cero errores JS y
cero llamadas al modelo. Repetir con `node qa/verify_mindspace_v4.cjs --ambient-only`.
Siguiente: gestos/orientación de fundadoras y traslado solo ante señal confirmada.

## Cierre — fundadoras y verificación

Atlas de fundadoras ampliado a cuatro columnas y ocho filas: conserva los cuatro
tipos de expresión y añade perfil izquierdo, derecho, espalda y parpadeo neutral.
Se conservan peinados y atuendos; PNG RGBA nativo 887×1774, sin modificarlo con
conversores. Recortes con bordes enteros para dimensiones no divisibles por ocho.
Prompt de extensión: cuatro filas originales de expresiones, más perfiles reales
izquierdo/derecho/espalda y ojos cerrados; mismas identidades, escala, atuendos y
transparencia. Sin mapas, textos o nuevos personajes.

Reposo: parpadeo breve cada 7,5 s y oscilación inferior a medio grado. Al acercarse
Dayver en la misma sala, miran hacia él; el giro es visual, no trabajo. Todo gesto
automático desaparece con reduced-motion. La vista previa de apariencia conserva
las expresiones elegidas sin animación continua.

La señal disponible de cambio de ubicación es la proyección ya existente de un
trabajo vivo/colaboración confirmada por Core y Guardian. Solo personajes
configurados y con fuente fiable siguen esos cambios. Rutas deterministas por
puertas y pasillo, usando `movePlayer` y sus colisiones sin tocar su código.
Cambiar la tarea cancela/replanifica el trayecto; desconexión detiene el traslado.
Sin evento verificado no se genera movimiento entre salas. No hay simulación de
investigaciones, trabajos o reuniones. Reduced-motion calcula la misma ruta
validada sin animar su recorrido. Las pruebas de transferencia usan solo QA local.

Verificación final: once contratos Node correctos y trece grupos Chromium/CDP
correctos, incluido teclado y táctil en cuatro direcciones, reposo conservando
orientación, colisiones, entrada/salida de Servidores, traslado confirmado por
puertas, proximidad, desconectadas inmóviles, capa ambiental y reduced-motion.
Cero errores JavaScript y cero llamadas al modelo. Fondo, física y código de
servidor comparados por SHA256 con el respaldo: idénticos. Un único Dayver
dibujado por frame, sin personajes incrustados ni duplicados nuevos en el fondo.

Se abrió también la instancia real de `/v4` y se verificó carga de assets/capas,
un Dayver y las tres fundadoras desconectadas. El control remoto del visor IAB no
produjo desplazamiento sostenido; las pruebas completas de teclado/táctil se
ejecutaron en Chromium automatizado con Playwright/CDP. iPhone físico no probado.
Capturas/resultados locales en `.private/mindspace-v4-qa`; sin tokens en informes.

## Cómo verlo y retomar

Recargar `http://127.0.0.1:8784/v4`. Flechas/WASD o mantener los botones táctiles.
Los efectos son deliberadamente discretos: vapor cerca de la taza, cursores y
luces de racks. No desactivar la preferencia del sistema para probar: si está en
movimiento reducido, el ambiente permanece quieto por diseño.

Comandos completos desde runtime: `node --test qa/test_mindspace_v4.mjs` y
`node qa/verify_mindspace_v4.cjs` con el mismo `KAREN_QA_PYTHON` del checkpoint 1.
Checkpoints locales: caminata `1ec5424`, ambiente `a2c3e41`; cierre en el commit
posterior que contiene este documento. Sin push, despliegues o servicios nuevos.

## Revertir exclusivamente esta intervención

No usar reset, clean ni restaurar todo el repositorio: los cambios previos del
usuario siguen sin commit. Si no se han editado después, restaurar solo:

- `runtime/mindspace/web/v4-art.mjs` y `v4.mjs` desde el respaldo de esta tarea.
- `runtime/mindspace/web/art/characters-v4.png` y `expressions-v4.png` desde él.
- `runtime/qa/verify_mindspace_v4.cjs` desde él.
- `runtime/mindspace/web/v4.css`, `web/art/README.md`,
  `runtime/qa/test_mindspace_v4.mjs` y `runtime/docs/mindspace/V4.md` desde Git
  `6293047` (estaban limpios al comenzar; conservar cualquier edición posterior).
- `PROJECT_STATE.md` desde su copia en el respaldo, que incluye los cambios
  previos del usuario, o retirar únicamente el párrafo nuevo de movimiento.

`V4_MOTION.md` puede conservarse como registro histórico. Recargar la página al
restaurar. Los tres commits de esta intervención también admiten reversión en
orden inverso, pero si Git avisa de cambios locales, detenerse y combinar los
archivos; no forzar ni descartar los cambios del usuario.
