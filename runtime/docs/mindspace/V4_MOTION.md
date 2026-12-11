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
