# Préstamo opcional de recursos

El worker de Windows conserva el contrato de inferencia breve en
`/health` y `/chat`. La ejecución de fondo se prepara como
`POST /v1/jobs/transcribe` autenticado, deshabilitado por defecto. El servidor
mantendría su propia cola y usaría el túnel existente cuando el usuario lo
habilite. No hay cambios de servidor ni de su protocolo desplegado.

El operador habilita el worker de fondo con `transcription.json` junto al
worker. Contiene `enabled`, `voice_root` y `recognize_script` con rutas locales
de la instalación de voz. El PC acepta solo la acción de transcribir audio
PCM16 mono de 16 kHz en base64, con máximo de 12 segundos por bloque, y un ID
de 32 caracteres hexadecimales en minúscula. No admite rutas, programas,
modelos ni opciones enviados por el servidor.

Hay un único slot compartido. Una solicitud de chat activa el abandono de un
trabajo de fondo y obtiene 503 para el fallback existente. El fondo cede si
vuelve la actividad, se ocupa la pantalla o se solicita parar. El worker
limita el tiempo de cómputo del proceso hijo a 12 s. La caché en RAM retiene
hasta cuatro resultados por 120 s. Repetir ID y audio devuelve el mismo
resultado. Reutilizar el ID con audio distinto produce 409. Un intento
interrumpido puede volver a ejecutarse.

La prueba local real transcribió un WAV sintético en 4 959 ms y repitió su
resultado desde RAM en 0,59 ms. Esto mide dos recorridos distintos. Los tests
de loopback verifican autenticación, rechazo, prioridad y cancelación del
transporte simulado. La aceptación en el worker instalado y la comparación
con CT101 están pendientes. Véase el
[contrato de servidor](DESKTOP_CORE_CONTRACT.md).

El worker también completó una solicitud breve real a Ollama en loopback:
6 782 ms de extremo a extremo. Ollama informó 6 414 ms de carga, 319 ms para
17 tokens de entrada y 37 ms para 3 tokens de salida. El equipo pasó la
política de disponibilidad. Después, `/api/ps` informó cero modelos residentes.
La prueba no pasó por SSH ni por el Core.
