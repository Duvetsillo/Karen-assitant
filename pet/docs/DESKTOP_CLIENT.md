# Karen Desktop en Windows

El Core del servidor conserva identidad, memoria y permisos. Mientras continúe el
bloqueo de almacenamiento, el cliente solo puede ejecutar funciones locales o
consumir un contrato del Core que garantice que el turno no persiste. El Gateway
general y el Core clásico quedan fuera de esa configuración.

## Cierre completo

En el menú contextual del Pet o de la bandeja, usa **Cerrar Karen por completo**.
El diálogo enfoca **Cancelar** y Escape también cancela. El menú separado
**Salir de Karen** mantiene la despedida y el cierre habitual del Pet.

El cierre marca el perfil del Pet antes de drenar el turno. Si el puente heredado
está instalado, escribe su marcador documentado `stop`. Su supervisor se encarga
de cerrar su worker y túnel. El Pet no controla las tareas de OpenClaw, Ollama
ni el inicio de Windows. La voz se detiene mediante sus propios procesos hijos.
Una instancia de voz compartida que ya estaba abierta conserva su propietario.

`KAREN_SHUTDOWN_GRACE_MS` acepta de 0 a 15 000 ms. Por defecto se esperan 5 000 ms
y se concede hasta un segundo al intento de cancelación. El registro
`desktop-lifecycle.log` del perfil solo contiene fecha y fase. El menú
**No prestar GPU** escribe el marcador `paused` del puente sin reanudar una parada.

Desde la carpeta `pet`, el comando alternativo es:

```powershell
node scripts/desktop-control.cjs shutdown
node scripts/desktop-control.cjs resume
```

Ejecuta `resume` al querer volver a abrir el Pet y después usa su acceso
directo habitual. La reanudación del puente es independiente. El transporte
de control escucha en un puerto efímero de loopback y usa una credencial
aleatoria por instancia. El archivo de control queda en el perfil de Windows;
no se comparte ni se usa un perfil de red. El comando puede recibir un perfil
explícito como segundo argumento para pruebas.

Esta primera entrega se verifica en un perfil temporal. El puente instalado
puede tardar hasta su intervalo de sondeo en consumir `stop`. Ollama instalado
por separado conserva sus procesos y modelos. El worker heredado descarga su
modelo mediante su propia caducidad. Verificar en la PC la liberación de
VRAM, la ausencia de procesos huérfanos y el comportamiento tras iniciar sesión
requiere la versión aprobada instalada.
