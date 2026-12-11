# Recuperación de Karen en PC personal — 2026-12-11

## Checkpoint 1: diagnóstico y respuesta real

El equipo intervenido es Windows del usuario, no CT101. Pet 1.10.2 usa
ws://127.0.0.1:18789, autenticación local, inferencia local y conversación propia.
Gateway, tarea Windows y Ollama 11434 ya estaban activos. Los accesos directos
Pet/Servidor son distintos: no se ejecutó el de servidor ni se abrió SSH.

Los logs locales atribuyen el rechazo de esquema/herramientas a qwen2:0.5b,
elegido por el enrutamiento. /api/show confirma solo capability completion.
Ese modelo carecía de compat.supportsTools=false; gemma3:1b ya lo tenía.
Se añadió únicamente ese metadato en la configuración local OpenClaw, respaldada
en .private/local-recovery-20261211/openclaw.json. No se modificaron credenciales,
permisos globales, modelos instalados, cron ni configuración del servidor.

Aceptación: desde la interfaz habitual Pet se envió una prueba breve sin
herramientas y se recibió «Estoy lista. ¿Qué quieres que haga ahora?». El selector
confirmó ollama/gemma3:1b local. La prueba adicional manual de Qwen se interrumpió
por fallo de la herramienta UI; no se afirma aceptación conversacional de Qwen.
La ruta de modelos quedó Manual durante esa comprobación; el modelo observado
antes de interrumpirse era Gemma 3 1B. El resto del perfil sigue conservado.

Revertir el metadato exige retirar solo compat.supportsTools de qwen2:0.5b,
comparando primero con el respaldo para conservar cambios posteriores. Eso vuelve
a permitir el rechazo original si se usa Qwen con herramientas. No restaurar todo
el perfil ni borrar historiales. Los modelos sin tools no ejecutan herramientas;
no se amplían permisos por declarar capacidades.

## Siguiente fase

Biblioteca v4 separada, solo cambios locales sin despliegue/push. Recuperar
PROJECT_STATE, geometría v4-world, render por capas y fuentes autorizadas existentes.
No tocar Servidores/Reuniones. Fuente ausente debe mostrarse no conectada o sin acceso.
