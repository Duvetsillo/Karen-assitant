# Piloto Compute Fabric · CT101 y RTX 2060

Fecha de medición: 2026-12-20. La autoridad sigue en CT101. El piloto usó
Ollama y `qwen3.5:4b` ya instalados en Windows, un worker temporal autenticado
en loopback y un túnel SSH inverso a un socket privado de CT101. El servicio
de producción y el marcador `stop` anterior quedaron intactos.

## Evidencia física

| Ensayo | Medición |
| --- | --- |
| Inferencia corta desde CT101 | Respuesta `42`. Ida y vuelta de 6,779 s, primer texto a 6,541 s y 85,72 tokens/s sobre 3 tokens de salida. |
| Inferencia sostenida desde CT101 | 126 tokens a 80,60 tokens/s, primer texto a 3,662 s e ida y vuelta de 5,408 s. La tasa mide la generación de Ollama y la ida y vuelta incluye preparación y carga. |
| WRC 7 abierto durante inferencia | El modelo tenía 2.924 MiB asignados y quedaban 1.359 MiB libres. La entrega de Windows se interrumpió. El modelo pasó a 0 MiB y la VRAM libre volvió a 5.024 MiB, la misma lectura inicial de ese ensayo. CT101 completó la consulta por CPU en 0,475 s. |
| Corte del túnel privado | CT101 vio la oferta antes del corte y perdió acceso al cerrarse el túnel. El residente en CPU respondió en 0,476 s. Una repetición con un número distinto registró 61 tokens de `qwen3.5:4b` en 26,578 s, con una respuesta completa que no reprodujo el número solicitado. Windows permaneció encendido. |

Las mediciones de VRAM total/libre proceden de `nvidia-smi`. Los MiB del
modelo se obtuvieron de Ollama `/api/ps`. El primer texto se mide dentro del
worker. La respuesta al proxy sigue validándose completa antes de entregarse.
Los turnos del ensayo contienen texto de prueba y las inferencias son reales. La suite del runtime ejecutó 757 pruebas con 11 omitidas y la del worker ejecutó 9. El contrato HTTP del proxy verificó la selección de RTX y la continuidad por CPU con respuestas controladas en ambas rutas.

## `shell_busy` y protección

`SHQueryUserNotificationState` devolvió `QUNS_BUSY` (2) durante períodos sin
actividad. Windows documenta esa señal para aplicaciones a pantalla completa
o ajustes de presentación. La API devuelve un estado de sesión y carece de
PID o título. El estado persistió con una ventana normal en primer plano y
al ocultar temporalmente la superposición de NVIDIA. La señal desapareció en
una transición de WRC 7 y volvió a aparecer en una observación posterior.
En un episodio distinto se identificó una ventana de Edge cubriendo el monitor. Al minimizarla, la señal geométrica desapareció sin cerrar el navegador. Queda abierta la identificación de la causa exacta de `shell_busy`.
El worker sigue rechazando la oferta mientras Windows lo reporte.

El worker consulta el escritorio y los procesos durante la inferencia, corta
la conexión a Ollama al perder admisión o enlace y solicita `keep_alive: 0`.
También conserva el bloqueo por STOP, pausa, streaming, actividad reciente,
uso de vídeo, recursos insuficientes y modelos ajenos residentes.

## Enrutamiento y activación

El proxy admite el enlace solo con `KAREN_WINDOWS_COMPUTE=1` y una credencial
`gpu_token` de systemd. Usa una oferta autenticada vigente y conserva el
camino CPU ante ausencia, rechazo o respuesta inválida. La selección inicial
solo admite frases sociales y conversación genérica de un vocabulario
explícito. Se envía un turno canónico y una instrucción breve de Karen. El
perfil personal, las preferencias, la memoria, el historial y las herramientas
permanecen en CT101. Las repeticiones del proxy completo contra la GPU real
esperaron la admisión y expiraron por actividad o pantalla completa. La ruta
directa de piloto sí obtuvo las mediciones físicas anteriores.

Reproducir desde `runtime/` con el acceso de mantenimiento ya configurado:

```powershell
python qa/verify_compute_fabric.py --wait 120 --benchmark
python qa/verify_compute_fabric.py --wait 120 --staged-proxy
python qa/verify_compute_fabric.py --wait 14 --cut 5 --fallback
```

La opción `--interrupt-game` requiere una ruta autorizada a `WRC7.exe` y abre
el juego de prueba cuando se ha medido el modelo en la GPU. El comando deja
el juego abierto para verificar la liberación con el proceso activo.

Pendientes: confirmar la causa de `shell_busy`, verificar apagado y encendido
físicos con recuperación remota comprobada, y autorizar por separado la
activación persistente en Windows y CT101. La NIC Ethernet no figuró entre
los dispositivos habilitados para despertar Windows en la consulta realizada.

## Activación controlada de producción

Se habilitó el ejecutor `ct101` en Mindspace Core con Guardian y las tres
identidades configuradas. Se actualizó el paquete del Core con respaldo de
código y copia SQLite consistente en `/var/backups/karen-core-gtrlwfdy`.
El primer intento restauró el servicio por incompatibilidad de versión.
Tras actualizar el paquete se reinició Guardian para cargar sus rutas actuales.
Ambos servicios quedaron activos. El ejecutor es `server_only`.

Una investigación de RAM y almacenamiento iniciada por `/api/personal/turn`
terminó en producción con Aqua, Rebecca y Karen. Las tres reservas registraron
`ct101`, con duraciones de 10,08, 20,99 y 28,43 s. El resultado quedó en Core.
La prueba aislada de reunión también completó tres turnos.

El acceso RTX conserva el túnel SSH existente, inicio de Windows mediante
Karen GPU Bridge y el umbral de vídeo de 5 %. El proxy instalado admite turnos
canónicos elegibles y mantiene la ruta CPU. La comprobación posterior de GPU
no completó una inferencia por `ollama_busy`, `resource_budget` y un modelo
Gemma residente. Se preservaron esos controles. El piloto anterior sí midió
inferencia física. Quedan pendientes la validación automática del proxy de
producción con GPU, reinicio físico de Windows y verificación de accesos directos,
proyecciones y WhatsApp instalados. El canal WhatsApp no se habilitó sin un
adaptador verificado. Para rollback, restaurar el paquete respaldado y retirar
el override `50-karen-executor.conf` mediante systemd tras revisar trabajos activos.

## Validación posterior

CT101 completó Qwen 4B en Windows en 7,235 s, a 81,31 tokens/s.
Una segunda prueba observó 3.066.067.680 bytes de VRAM asignados al modelo
mientras CT101 generaba 126 tokens en 5,122 s. Ollama informó el modelo
completamente en VRAM. La cola existente del proxy y el bloqueo único del
worker serializan las inferencias. El soporte opcional 2B está preparado y
probado en contratos locales, pendiente de despliegue.

Durante la actualización del worker, la política del entorno rechazó iniciar
Karen GPU Bridge. Se restauró el archivo anterior del worker. El inicio de
Windows y la recuperación del túnel requieren intervención autorizada.
Core, Guardian y el proxy de CT101 siguen activos. La prueba de RTX anterior
se realizó antes de detener el worker. WhatsApp e interfaces siguen pendientes.
