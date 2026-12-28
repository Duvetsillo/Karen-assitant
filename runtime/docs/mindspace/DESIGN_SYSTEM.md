# Diseño de Mindspace

## Cliente funcional de este incremento

Espacio de control tranquilo y legible: fondo `#0B0E14`, superficie `#111923`,
texto `#E6E6E6`, secundario `#B5BECC`, divisores `#344252`; Karen `#B9CFFF`,
Aqua `#FF00A8`, señal `#00E5FF`, Rebecca `#97E6CF`.
El atlas de Rebecca procede de su aplicación vigente.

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

## Residencia 2D — alcance vigente desde 2026-12-11

El usuario eligió 2D. No añadir Three.js, GLB/VRM, cámaras o primera persona.
Plano de seis habitaciones y chat como interfaz principal. Cada habitación muestra
habitantes seleccionables y disponibilidad real. Karen conserva cuerpo cristalino
celeste y rostro digital; Aqua, cresta, máscara, ópticas y techwear de Aqua 4.0;
Rebecca, cabello cian, chaqueta, ojos rojos y marcas de su atlas vigente.
Procedencia: `runtime/mindspace/web/portraits/README.md`.

Retratos estáticos, sin afirmar inferencia, escucha o voz. Una ubicación ambiental
no equivale a una tarea. Futuras poses/expresiones deben consumir eventos reales
del Bridge; sin inferencia por movimiento. Diseño móvil sin canvas continuo,
fuentes externas, dependencias nuevas o GPU servidor. La interacción básica
funciona aunque no se carguen imágenes.

Aqua 2.0 y animación completa siguen pendientes. Preservar los originales.
