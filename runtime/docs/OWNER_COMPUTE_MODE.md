# Modo de cómputo del propietario

## Estado

Implementación preparada sobre el código instalado de CT101. El despliegue usa
preflight de solo lectura, hashes exactos, respaldo y rollback. El modo inicial
es `auto`; no se cambia ningún modelo ni se reinicia Ollama.

## Uso previsto

- `/karen auto`: ruta actual de CT101.
- `/karen cpu`: fuerza la ruta local de CT101 con `num_gpu: 0`.
- `/karen gpu`: una petición a `KAREN_PC_OLLAMA_URL`, por defecto
  `http://192.168.100.184:11434/api/chat`, con Qwen 3.5 4B, `think:false`,
  `keep_alive:"10m"` y contexto de 4096. No hay fallback silencioso.
- El comando requiere el mismo chat privado y la verificación de propietario que
  el relay existente. El estado persistente usa una lista cerrada de tres modos;
  estado ausente o inválido equivale a `auto`.

## Seguridad y alcance

El broker conserva `SO_PEERCRED`. La dirección del PC queda limitada a IPv4
privada y puerto 11434. El servicio del relay crea un `StateDirectory` compartido
con el grupo `karen`; la inferencia solo lee el estado. La actualización no toca
tokens, configuración del gateway, canales, modelos, reglas de Guardian ni
Ollama. Se reinician relay, inferencia y asistente para cargar el comando.

Este Core instalado no tiene un detector de juegos conectado a su proxy. Por eso
el modo GPU solicitado continúa sin bloqueo automático y no puede prometer un
aviso de juego hasta integrar ese estado por un puente ya autorizado. No se
inventó un puente. La prueba local de enrutamiento no demuestra ejecución CUDA.

## Evidencia

Preflight remoto de solo lectura: los tres servicios estaban activos, la cola
estaba libre y el modo persistente era `auto`. Pruebas locales con transportes
simulados: 16 pruebas Python y 6 Node correctas; compilación y diff-check
correctos. No se enviaron mensajes WhatsApp ni se ejecutó inferencia GPU real.
La evidencia previa de GPU proporcionada por el propietario no se repitió.

Para publicar: `python runtime/deploy/server/publish_owner_compute.py --apply`.
El publicador valida hashes instalados exactos, hace copia privada y restaura
archivos ante fallos. No usar `publish_inference.py --upgrade`: el instalador
existente rechaza la versión personalizada activa en CT101.
