# Habitantes de texto y Karen local — 2026-12-11

## Punto de reanudación: implementación

Karen Desktop Pet vuelve a conectarse al Gateway del PC, `127.0.0.1:18789`,
con inferencia «Este PC», conversación propia y selección automática. La prueba
real desde su interfaz recibió respuesta. El presupuesto observado era 2,68 GB de
RAM disponible y unos 4 GB de VRAM libre: el control existente rechazó 4B.
Se conservó ese control y se eligió automáticamente `gemma3:1b`, también fijado
como predeterminado local. Ollama confirmó ese modelo residente. Se registraron
los Qwen 3.5 2B/4B ya instalados; no se descargaron pesos ni se forzó su ejecución.
La configuración anterior y el almacén cifrado están respaldados en
`.private/residents-before-20261211`; no contienen documentación publicable.

El nuevo endpoint `/mindspace/chat` comparte admisión y gestión de residencia con
el proxy CPU existente. Tiene una credencial distinta que no autoriza sus otras
rutas. Solo admite agente fundador, texto e historial user/assistant acotados.
Las identidades se leen de un manifiesto administrativo; no llegan del navegador.
Fija Qwen 3.5 4B, cuatro hilos, CPU, contexto 8192, 256 tokens y una llamada.
No usa el router de personalidad Karen, su recuperación personal ni herramientas.
Guardian sigue auditando y aplicando cancelación/STOP. Autonomía desactivada.

Fuentes copiadas privadamente, sin modificar las aplicaciones originales:

- Karen: SOUL.md e IDENTITY.md vigentes del workspace del servidor.
- Rebecca: `personality()` y `emotionInstruction` del repositorio vigente;
  sarcasmo 88 y expresividad 85 del perfil real. Sin exportar recuerdos del usuario.
- Aqua: contexto original de `electron/gateway.ts` de Aqua 4.0.0. Es una identidad
  breve de interfaz; no existe un prompt independiente con toda la excentricidad
  solicitada. No se presenta como una migración de capacidades completas.

Voces, herramientas, bases privadas y automatizaciones siguen en sus aplicaciones.
El historial nuevo de Mindspace será independiente y persistente. No se sincroniza
automáticamente con los historiales originales.

## Instalación y acceso comprobados

CT101 tiene `mindspace-core` y `mindspace-guardian` habilitados y activos, con
usuarios distintos sin shell, código root, directorios de estado separados,
NoNewPrivileges, ProtectSystem=strict, límite de 128 MiB y cuota CPU 50% por servicio.
Solo escuchan en loopback. Guardian usa `PYTHONPATH=/opt/karen-tools` para reutilizar
Admission. El servidor HTTP permite reinicio después de TIME_WAIT, sin reuse_port.
La copia instalada excluye los cambios ajenos pendientes del árbol de trabajo.

El proxy vivo conserva sus modificaciones manuales: su única diferencia respecto
al respaldo es el despacho de cuatro líneas de `/mindspace/chat`. Un drop-in añade
la credencial exclusiva de residentes. `server_inference.py` conserva su SHA-256.
No se cambiaron WhatsApp, cron, calendarios, correo ni modelos del servidor.
El proxy se reinició tras comprobar cola vacía; Karen gateway permaneció activo.

En Windows, ejecutar desde la raíz canónica:

```powershell
& .\pet\scripts\start-mindspace.ps1
```

Abrir `http://127.0.0.1:8780/v4`. La clave está únicamente en
`.private/mindspace-server/operator.key` y en `/etc/mindspace/operator.token`.
El relay reutiliza SSH con host key verificada y destino fijo CT101/127.0.0.1:8780;
no interpreta mensajes ni lee credenciales. El preview anterior `8784/v4` continúa
independiente, con sus datos y sus agentes desconectados. La vista alternativa
del servidor sigue disponible en `http://127.0.0.1:8780/`.

La página de acceso del servidor abrió en el navegador. El acceso autenticado,
los tres turnos y los historiales se probaron por HTTP real; el inicio de sesión
manual del navegador con la nueva clave queda al usuario. No se expuso LAN/Internet.
El backend no depende de procesos del PC. No se apagó físicamente el PC ni se
probó iPhone; el acceso desde esos dispositivos todavía necesita transporte propio.

## Verificación

Desde `runtime`: `python -m unittest qa.test_mindspace qa.test_mindspace_residents`.
39 pruebas descubiertas: 37 correctas y dos omitidas en Windows; las 39 correctas
en Linux. Otras 26 pruebas del proxy/cola y dos del relay correctas.
Incluye recuperación del puerto en POSIX sin permitir compartir puerto en Windows,
identidad separada, inyección de roles/argumentos, credenciales distintas,
salida de herramientas bloqueada y admisión sin inferencias simultáneas.

Los tres habitantes respondieron en el servidor con su nombre propio. Medición
puntual de aceptación: Karen 27,34 s, Aqua 8,12 s y Rebecca 15,99 s, incluyendo
túnel/polling. No es comparación de rendimiento ni garantía. STOP bloqueó las tres
integraciones y persistió tras reinicio; solo administración retiró el latch de
prueba. Las tres conversaciones sobrevivieron. Credencial incorrecta y cruce de
credenciales operador/residente/proxy: HTTP 401. Core no pudo leer credencial
proxy ni auditoría; Guardian no pudo leer token operador ni secretos de inferencia.

Pendiente: voz y memorias originales en este canal, personalidad excéntrica completa
de Aqua, colaboración confirmada, aceptación humana e instalación móvil segura.
No hay autonomía ni herramientas externas habilitadas.
El backup previo del proxy vivo está en `/var/backups/mindspace-before-20261211`.
No reemplazar su archivo completo con la versión del repo: tiene ajustes manuales.
Solo insertar el despacho de la nueva ruta, validando el hash original.

## Reversión

No restaurar configuraciones completas encima de cambios posteriores. En PC,
volver a los valores de conexión previos conservados en el respaldo privado.
La configuración de modelos local tiene su copia previa independiente. La versión
anterior usaba un predeterminado cloud; no restaurarlo sin querer ese comportamiento.
Para retirar el incremento de código, revertir su commit, conservando los cambios
ajenos que siguen sin confirmar.

En CT101, `systemctl disable --now mindspace-core mindspace-guardian` retira el
servicio sin eliminar conversaciones/auditoría. Para desactivar también el endpoint,
renombrar solo `/etc/systemd/system/karen-inference.service.d/90-mindspace.conf`
con extensión `.disabled`, ejecutar daemon-reload y reiniciar únicamente
karen-inference cuando su cola esté vacía. Sin la variable de credencial el endpoint
falla cerrado. No sustituir el proxy entero por una copia antigua sobre cambios nuevos.
Mantener `/etc/mindspace` y `/var/lib/mindspace-*` privados para recuperación.

Para volver al Pet servidor: Motor=Servidor, Gateway=127.0.0.1:18790, autenticación
guardada y conversación compartida; iniciar `pet/scripts/start-server-client.ps1`.
La credencial de dispositivo anterior no se borró. El modelo local y los modelos
instalados no necesitan borrarse para cambiar de conexión.
