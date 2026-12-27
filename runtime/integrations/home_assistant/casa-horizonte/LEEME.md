# Casa · Horizonte

Interfaz propia de Home Assistant, en `/casa-horizonte`. Sin dependencias.

- **Idea:** la línea del día. El sol marca la hora; encima van la lluvia y las citas. Cada cosa encendida es un sol pequeño.
- **Color:** el fondo es el cielo según la altura real del sol; los paneles son cristal. El amarillo solo significa «encendido» o «ahora».
- **Sistema:** cada máquina es un cuerpo con anillos de procesador y memoria y sus servicios como lunas (ver `../homelab`).
- **Publicar cambios:** `sh publicar.sh` sube la versión; las pantallas la toman al recargar, sin reiniciar Home Assistant.
- **Editar el panel desde Home Assistant:** añade `?edit=1` a la dirección para recuperar la barra original.
- **Lavadora:** aparece sola en Balcón cuando existe la integración `midea`.
- **Nevera:** no se puede apagar desde aquí, a propósito.

## Estética actual (27 dic 2026)

Fondo casi negro y tarjetas en cuadrícula, inspirado en capturas que eligió el dueño. Las fotos de bosque y lago quedan solo en la portada, fundidas según la altura del sol. Color con sentido: lo encendido se llena de color, verde va bien, ámbar avisa.

- **Lo suyo:** su PC es un tacómetro (aguja, gráfica; luces de cambio, procesador) con botón de arranque si está apagada, y Karen deja una frase en la portada según la hora y lo que pasa.
- **Ventanas:** cada aparato enseña sus últimas 24 horas; cada máquina, sus discos y servicios.
- **Sin inventar:** lo que no llega se dice («Sin conexión»), no se rellena. Nada de datos personales aquí: `/local/` se sirve sin iniciar sesión.
