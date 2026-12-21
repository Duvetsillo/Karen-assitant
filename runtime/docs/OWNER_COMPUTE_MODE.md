# Modo de cómputo del propietario

## Estado

Implementado y desplegado en CT101 sobre archivos de producción verificados por
hash. Se usaron preflight, respaldo privado y rollback automático. El modo sigue
en `auto`; no se cambió ningún modelo ni se reinició Ollama.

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
privada y puerto 11434. El estado vive en `/var/lib/karen/owner-compute-mode`,
con acceso restringido al grupo `karen`. No se usa `StateDirectory` de un
servicio `DynamicUser`, porque systemd lo ubica bajo `/var/lib/private`. La actualización no toca
tokens, configuración del gateway, canales, modelos, reglas de Guardian ni
Ollama. Se reinician relay, inferencia y asistente para cargar el comando.

Este Core instalado no tiene un detector de juegos conectado a su proxy. Por eso
el modo GPU solicitado continúa sin bloqueo automático y no puede prometer un
aviso de juego hasta integrar ese estado por un puente ya autorizado. No se
inventó un puente. La prueba local de enrutamiento no demuestra ejecución CUDA.

## Evidencia

Preflight y verificación posterior: los tres servicios activos, cola libre,
hashes desplegados coincidentes, directorio `karen:karen` modo `2770`, acceso de
lectura del usuario de inferencia y plugin presente durante el inicio del
asistente. El estado sigue `auto`. Pruebas con transportes simulados: 16 Python
y 6 Node correctas; compilación y diff-check correctos. No se enviaron mensajes
WhatsApp ni se ejecutó inferencia GPU real. La evidencia GPU anterior aportada
por el propietario no se repitió.

Respaldo productivo: `/var/lib/karen/backups/owner-compute-mode-20261221T180906963560Z`.

El publicador valida hashes actuales exactos y hace rollback si falla una
comprobación. Rollback manual: `python runtime/deploy/server/publish_owner_compute.py
--rollback <directorio-de-respaldo>`. No usar `publish_inference.py --upgrade`:
su lista de hashes no incluía el proxy personalizado instalado.
