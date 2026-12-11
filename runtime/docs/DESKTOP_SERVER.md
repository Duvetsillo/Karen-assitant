# Desktop conectado al servidor — 2026-12-11

Desktop Pet 1.10.2 instalado y conectado a CT101. No sustituye el runtime servidor.
El modo `inferenceLocation=server` omite inspección, preparación y leases de los
modelos del PC. La selección efectiva del servidor sigue independiente del avatar.
El protocolo moderno usa `chat.startup` para suscribirse antes de recuperar
historial; conserva `chat.history` para gateways antiguos.

El acceso directo del escritorio inicia `pet/scripts/start-server-client.ps1`:
relay TCP exclusivamente en 127.0.0.1:18790, SSH con host conocido y comando fijo
hacia 127.0.0.1:18789 de CT101. Sin escucha pública, contraseñas ni shell generado.
Máximo ocho conexiones, timeout de inactividad 300 s. Requiere Node y la clave SSH
ya configurados; el relay termina al apagar Windows, no el servidor.

El dispositivo usa su credencial cifrada DPAPI. El token compartido usado durante
el emparejamiento fue retirado; la reconexión con identidad de dispositivo funcionó.
El gateway local anterior siguió ejecutándose. Solo se reinició la instancia Pet
abierta durante esta reparación. No se descargaron modelos ni se usó GPU del PC.

Verificación: 259 pruebas Vitest/45 archivos, typecheck, build, paquete NSIS y
prueba stdlib del relay correctos. Aplicación instalada: conexión real con scopes
operator.read/write; turno sintético nuevo «Responde únicamente OK.» recibido en
0,552 s; modelo efectivo qwen3.5:4b, sin selección manual. Este comando puede
resolverse sin inferencia y **no demuestra aceleración general del modelo**.
Voz física, reconexión tras reiniciar Windows y PC apagado no certificados.

Rollback: respaldos privados fechados `desktop-before-server-20261211` y
`desktop-before-upgrade-20261211` contienen configuración cifrada, acceso directo
y ejecutable/ASAR anteriores. Cerrar Pet antes de restaurar; no restaurar credenciales
en otra cuenta ni publicar esos respaldos. No detener el gateway local del usuario.
