# Diseño de Mindspace

## Cliente funcional de este incremento

Espacio de control tranquilo y legible: fondo `#0B0E14`, superficie `#111923`,
texto `#E6E6E6`, secundario `#B5BECC`, divisores `#344252`; Karen `#B9CFFF`,
Aqua `#FF00A8`, señal `#00E5FF`, Rebecca provisional `#FFB580`.
La identidad visual definitiva de Rebecca debe derivarse de su aplicación vigente.

Tipografía del sistema local para no descargar fuentes; cuerpo 16 px, línea 1,55,
títulos de 26–44 px. Tres zonas: habitantes, plano de seis habitaciones, conversación.
En móvil se apilan sin cargar otro bundle. Habitaciones son ubicaciones persistentes
del mundo, claramente etiquetadas como visuales, sin fingir investigación o trabajo.

Controles de 44 px o más, labels visibles, foco cian, navegación por teclado y
reduced-motion. Actualizar datos no destruye el foco de habitaciones/habitantes.
Texto externo siempre como texto, nunca HTML del modelo. La clave solo vive en la
sesión de página; cerrar sesión limpia historial mostrado y el borrador.

Verificado Chromium 1440×960 y emulación móvil 390×844: seis habitaciones, tres
habitantes, sin overflow ni errores JS. Acceso incorrecto, habitación persistida,
botón desconectado, foco mantenido entre sondeos, parada, exportación y salida
comprobados. No equivale a WCAG completo o a Safari/iPhone físico.
La ruta de envío/cancelación y el escape de HTML se comprobaron con transporte
sintético de QA, fuera del producto. La prueba remota de inferencia es independiente.

## Dirección del mundo 3D — pendiente

Residencia original de arquitectura futurista, ventanales, iluminación ambiental
sin copiar escenarios cinematográficos. Sala central compartida, estudio sereno
de Karen, laboratorio fucsia/cian de Aqua, taller derivado de Rebecca, archivo y
centro de control. El mapa de ubicaciones actual será el contrato del renderer.

Renderer cliente opcional y carga diferida; reutilizar Three.js ya presente antes
de añadir motores. Perfil móvil con densidad/pixel ratio/FPS acotados; render pausado
al ocultarse, movimiento reducido y alternativa 2D siempre disponible. No hay FPS
prometido ni render servidor implementado.

Avatares GLB/VRM optimizados, LOD y animaciones deterministas de idle, caminar,
sentarse, escuchar, procesar, hablar, esperar aprobación, suspensión/error/offline.
Una animación ambiental no se presenta como tarea real. Estados y expresiones
proceden de eventos reales del Bridge; ningún LLM decide cada fotograma. Voz/lip-sync
requieren audio real y un rig comprobado. Ningún avatar final se entrega aquí.
