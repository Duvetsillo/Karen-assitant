# Command Center · estabilización inicial

## Línea base del 21 de diciembre de 2026

El checkout partió de `fe60b76`. CT101 conserva OpenClaw, el proxy de
inferencia, Core, Guardian y Ollama. La ruta normal de WhatsApp pasa por
OpenClaw y el proxy; los comandos de residentes pasan por el relay y Core.
El túnel privado conecta el proxy con el worker de Windows. La CPU de CT101
sigue siendo el respaldo.

Los registros de la ruta normal mostraron `quality_preserving_default`,
prefill de 34–38 s y respuestas de 61–75 s en una muestra reciente.
El clasificador conservaba el contexto cuando el historial o las herramientas
excedían el perfil breve. La ruta RTX existente solo acepta turnos públicos
canónicos. El éxito de Mindspace no demuestra aceleración de WhatsApp.

## Cambio aplicado

Se reconoce un turno público exacto después de un historial largo. La ruta
opcional valida el bootstrap y envía al worker únicamente un texto canónico
de la lista permitida. Historial, preferencias y esquemas de herramientas
permanecen en CT101. Las consultas privadas, multimodales y continuaciones
de herramientas conservan su ruta original. Si Windows rechaza la solicitud,
se utiliza la ruta CPU. Esto amplía la cobertura de saludos sociales y unas
pocas conversaciones breves, sin habilitar la ejecución general de herramientas
en Windows.

Se reinició el worker bajo su supervisor existente. El estado pasó de
`user_active` a `resource_budget`. En la medición posterior había 599 MiB
libres de 6144 MiB, 19 % de uso y 1634 MiB de RAM libres. El límite configurado
requiere 3900 MiB libres. No se cerraron aplicaciones ni se alteraron límites.
Windows mostró un proceso CUDA de llama.cpp, sin medición por proceso de VRAM
disponible bajo WDDM. No se atribuye toda la memoria a ese proceso.

El ajuste de CT101 se instaló con respaldo en
`/var/backups/karen/gpu-public-turn-20261221-014637`. La reversión restaura
`windows_compute.py` y `server_inference_proxy.py` del respaldo y reinicia
`karen-inference`. Los archivos de producción contienen ajustes propios y
se modificaron de forma puntual.

## Verificación y pendientes

- Siete pruebas de la ruta Windows pasaron, con transporte y respuestas
  simulados. Cubren privacidad, historial largo y respaldo CPU.
- El helper se ejecutó en CT101 con un turno sintético y reconoció el perfil
  de conversación. Una petición real al proxy con datos sintéticos terminó
  en CPU en 5,73 s. No fue una prueba de entrega por WhatsApp.
- Falta verificar un mensaje normal de WhatsApp con VRAM suficiente,
  telemetría CUDA y la respuesta entregada. La ruta general con herramientas
  continúa en CT101. Una ampliación del contexto enviado a Windows requiere
  revisar la política de privacidad y la compatibilidad de herramientas.
- Quedan pendientes los demás casos de estabilización, los modos globales y
  las interfaces de las fases siguientes. El almacenamiento y la recuperación
  integral conservan su estado pendiente.
