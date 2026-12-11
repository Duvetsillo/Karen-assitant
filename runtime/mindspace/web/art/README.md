# Arte v4: recreación de la referencia

Autoridad visual: imagen proporcionada por el usuario el 2026-12-11. El usuario
rechazó la primera interpretación geométrica y confirmó recrear su imagen con
personajes móviles separados. La paleta/iluminación de esa referencia prevalecen
en esta superficie sobre el DESIGN.md del cliente Tkinter, que no se modifica.

Generado con la herramienta integrada `image_gen`, sin API de pago incorporada
al producto. Copias finales en este directorio, sin depender de rutas temporales.
No se editaron PNG con Python; solo se comprobaron dimensiones/transparencia.

| Archivo | Formato | Contenido |
| --- | --- | --- |
| residence-v4.png | 1536×1024 RGB | Escenario recreado, sin personas ni bocadillos |
| characters-v4.png | 1536×1024 RGBA, 4×4 | Dayver: abajo/izquierda/derecha/espalda; reposo y tres frames de paso |
| expressions-v4.png | 887×1774 RGBA, 4×8 | Karen suelto/Karen recogido/Aqua/Rebecca; expresiones, perfiles, espalda y parpadeo |

El mapa y los personajes se dibujan en canvases distintos. Los rectángulos de
textura se determinan leyendo alpha una sola vez. Pies anclados a coordenadas
del mundo; colisiones calibradas a puertas, mesas, estanterías, sillas y racks.
No se usa la captura original con personajes incrustados como fondo jugable.
El escenario contiene los letreros/muebles; las señales de admisión son overlays
deterministas. Si los recursos fallan se informa y se impide caminar a ciegas.

Actualización de movimiento: Dayver conserva identidad, ropa y taza; atlas
direccional generado tomando el sprite vigente como referencia. Prompt: lámina
4×4, filas frente/perfil izquierdo/perfil derecho/espalda; columnas reposo, paso
izquierdo, contacto y paso derecho; pies alineados, escala constante, sin vapor
incrustado, sin mapa y transparencia real. Los sprites de las fundadoras continúan
en `expressions-v4.png`. El mapa no se regenera. Detalle: `V4_MOTION.md`.

Las cuatro filas de expresión se complementan con izquierda/derecha/espalda/
parpadeo. Se recortan con límites de píxel redondeados; no se redimensionó el PNG
mediante herramientas de edición. Gestos, luces y vapor son ambientales; los
traslados solo consumen cambios confirmados, nunca tareas inventadas.

## Prompts aplicados

1. **Escenario:** recrear fielmente la referencia Mindspace como capa de entorno
   1536×1024, misma composición, proporciones, pixel art detallado, iluminación,
   sombras, mobiliario y paleta. Conservar KAREN/AQUA/REBECCA arriba y DAYVER/
   SERVIDORES/REUNIONES abajo, pasillo central, libros, plantas, lámparas,
   herramientas y monitores. Oficina con PC y dos monitores; racks en ambas
   paredes laterales con entrada/paso despejados; mesa al fondo. Quitar las cuatro
   figuras y bocadillo, reconstruir suelo/alfombras. Sin UI, estadísticas o personas.
2. **Sprites base:** lámina RGBA transparente 1536×1024, cuatro columnas por dos
   filas, celdas 384×512. Columnas: Dayver moreno, rizos, ropa negra, taza; Karen
   castaña con recogido y ropa roja/oscura; Aqua pelo cian y ropa violeta/negra;
   Rebecca pelo plateado y ropa azul/negra. Fila neutral y fila caminando, cuerpos
   completos separados, escala/identidad estables, pies a y440 de cada celda,
   pixel art de la referencia. Sin texto, fondos, recuadros o líneas de cuadrícula.
3. **Variantes/expresiones:** usar la referencia y la lámina base para otra RGBA
   1536×1024, cuatro columnas por cuatro filas, celdas 384×256, cuerpos de unos
   200px con pies a y230. Columnas: Karen con cabello castaño suelto a hombros/
   pecho sin coleta; Karen con coleta; Aqua; Rebecca. Filas neutral, feliz,
   curiosa con cabeza inclinada y concentración/mano al mentón. Conservar cara,
   atuendo, escala y calidad pixelada; transparencia, sin texto/bocadillos/fondo.

## Apariencia, actividad y expresión

`v4-visuals.mjs` valida preferencias locales de cada fundadora: pixel art,
holograma y monocromo. Karen admite recogido/suelto. El modo holograma/monocromo
es una transformación de render, sin modificar los PNG originales ni identidad.
Preferencias bajo `mindspace.v4.visual.v1` en el navegador, sin datos personales,
credenciales, modelos, permisos o sincronización con producción.

Pose automática concentrada solo con tarea individual o colaboración confirmadas.
Sin trabajo, neutral. La interfaz distingue actividad, pose y expresión elegida.
Una selección «feliz» es apariencia del usuario, no un hecho emocional almacenado.
No hay señal emocional conectada de los agentes actuales: se indica explícitamente.
El usuario puede cambiar estilos sin crear trabajos ni abrir Servidores.
La animación del paso respeta reduced-motion; en reposo no hay inferencia ni bucle
continuo de pensamiento. No se modifican prompts, memorias, voces o funciones.
