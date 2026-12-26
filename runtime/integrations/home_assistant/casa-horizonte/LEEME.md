# Casa · Horizonte

Interfaz propia de Home Assistant, en `/casa-horizonte`. Sin dependencias.

- **Idea:** la línea del día. El sol marca la hora; encima van la lluvia y las citas. Cada cosa encendida es un sol pequeño.
- **Color:** fondo plano, claro de día y casi negro de noche según `sun.sun`. El amarillo solo significa «encendido» o «ahora».
- **Publicar cambios:** `sh publicar.sh` sube la versión; las pantallas la toman al recargar, sin reiniciar Home Assistant.
- **Editar el panel desde Home Assistant:** añade `?edit=1` a la dirección para recuperar la barra original.
- **Lavadora:** aparece sola en Balcón cuando existe la integración `midea`.
- **Nevera:** no se puede apagar desde aquí, a propósito.
