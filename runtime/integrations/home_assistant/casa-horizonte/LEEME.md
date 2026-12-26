# Casa · Horizonte

Interfaz propia de Home Assistant, en `/casa-horizonte`. Sin dependencias.

- **Idea:** la línea del día. El sol marca la hora; encima van la lluvia y las citas. Cada cosa encendida es un sol pequeño.
- **Color:** el fondo es el cielo según la altura real del sol; los paneles son cristal. El amarillo solo significa «encendido» o «ahora».
- **Sistema:** cada máquina es un cuerpo con anillos de procesador y memoria y sus servicios como lunas (ver `../homelab`).
- **Publicar cambios:** `sh publicar.sh` sube la versión; las pantallas la toman al recargar, sin reiniciar Home Assistant.
- **Editar el panel desde Home Assistant:** añade `?edit=1` a la dirección para recuperar la barra original.
- **Lavadora:** aparece sola en Balcón cuando existe la integración `midea`.
- **Nevera:** no se puede apagar desde aquí, a propósito.

## Estética actual (26 dic 2026)

Sustituye al cielo claro, que cansaba la vista. Siempre oscura: foto de bosque de día (`dia.webp`) y de lago de noche (`noche.webp`), fundidas según la altura del sol. Ámbar para lo encendido, azul para agua y memoria, verde para lo que va bien. Los controles son fichas con icono. La lavadora solo muestra tiempo restante si está lavando: parada, Midea da una hora sin sentido.
