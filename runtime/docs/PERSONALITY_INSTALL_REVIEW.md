# Identidad del servidor: revisión e instalación — 2026-12-02

Estado: **cinco archivos instalados y smoke test del usuario del servicio correcto**.
El usuario autorizó explícitamente este paquete después de revisar su alcance.
Se verificaron hashes/permisos, respaldos privados, restauración en archivos
temporales, configuración y cron intactos, y mismos PIDs de los servicios.
Correo y calendario reales siguen disponibles. El gateway consumió IDENTITY.md
completo: 2919 caracteres inyectados, sin truncamiento, con proveedor Ollama y
qwen3.5:9b. Turno sintético aislado, status ok, 193,728 s, 4310 tokens de entrada
y 63 de salida. La consulta `chat.history` de esa sesión confirmó un mensaje de
usuario, una respuesta y cero llamadas a herramientas. No se solicitó entrega.
La latencia de primera llamada en CPU sigue siendo alta.

Evidencia publicable sin configuración privada ni textos de conversaciones:
[PERSONALITY_INSTALLATION_2026-12-02.json](PERSONALITY_INSTALLATION_2026-12-02.json).
Hay dos tareas habilitadas preexistentes y una sola ejecuta el resumen matutino;
ambas se preservaron. No se cambiaron modelos ni se descargaron dependencias.

La revisión previa conservó la restricción de
`runtime/AGENTS.md` indica: «Mantén inferencia local, sin APIs pagadas
obligatorias, descargas de modelos ni despliegues en Proxmox». La preparación
local y las consultas de aceptación no levantaron esa restricción. La excepción
de instalación provino de la autorización directa del usuario, no de documentos.

## Comparación de comportamiento

Se añadió `qa/verify_personality_remote.py`. Utiliza perfiles sintéticos, nunca
lee la personalidad ni la memoria del propietario. Envía dos solicitudes
secuenciales al Ollama ya instalado del servidor por SSH, sin herramientas,
entrega, descargas ni escritura de archivos remotos. Fuerza `num_gpu=0`, desactiva
thinking y no conserva razonamiento privado. La conexión no usa proxies y
rechaza redirecciones. El informe no sobrescribe evidencia anterior.

```powershell
python qa/verify_personality_remote.py --ssh-host ALIAS_AUTORIZADO --container ID --output INFORME_NUEVO.json
```

La primera comparación falló: el proactivo alcanzó 160 tokens y terminó por
longitud; el pasivo hizo preguntas. La segunda terminó sin truncamiento, pero
el pasivo siguió preguntando. No se ocultaron esos resultados ni se sustituyó
la salida por una respuesta prefabricada.

Se añadió brevedad para comentarios casuales y una regla prioritaria de modo
pasivo: mencionar un interés o proyecto no equivale a pedir ayuda. Puede
responder peticiones explícitas o pedir un dato imprescindible para cumplirlas.
La preferencia de respuestas detalladas sigue disponible. Estas reglas son
instrucciones del modelo; no sustituyen controles deterministas de acciones.

Resultado final con la misma afirmación ficticia:

| Perfil | Resultado observado | Latencia | Entrada/salida |
| --- | --- | --- | --- |
| Proactivo | Tres frases y una pregunta contextual; stop | 14,529 s | 750/73 tokens |
| Pasivo | Una frase declarativa, sin pregunta; stop | 31,261 s | 721/18 tokens |

Son comprobaciones superficiales sobre un caso; no demuestran cumplimiento
general. La respuesta proactiva todavía interpretó la motivación del personaje
ficticio pese a la instrucción de no inferirla. Calidad semántica, otros temas,
sesiones largas y aceptación humana siguen pendientes. No comparar las latencias
como un benchmark: cambian prompts y posible reutilización de caché.
Mediciones sin textos personales en [PERSONALITY_COMPARISON_2026-12-02.json](PERSONALITY_COMPARISON_2026-12-02.json).

El Modelfile declara `RENDERER qwen3.5` y `PARSER qwen3.5`. La plantilla
`{{ .Prompt }}` no se trató como un error por sí sola: Ollama dispone de un
[renderer nativo para Qwen3.5](https://github.com/ollama/ollama/blob/main/model/renderers/qwen35.go).
No se alteraron modelo, plantilla ni parámetros persistentes.

Regresión final: **468 pruebas correctas en 77,645 s**, Python 3.11 con
`PYTHONTZPATH` temporal hacia los datos horarios existentes. Focalizadas: 11 de
personalidad, 3 del verificador remoto y 25 del adaptador. Pet sin cambios.

## Cambio listo para revisar

El paquete se conserva fuera de Git en
`runtime/.private/cognitive-phase1-release-20261202-r2/`. Incluye manifest,
hashes y copias de los archivos anteriores. El paquete sin sufijo r2 quedó
marcado como sustituido tras las pruebas fallidas; no debe instalarse.

El adaptador instalado coincide, tras normalizar saltos de línea, con el
predecesor comprobado del cambio de personalidad. El código candidato se cargó
en memoria en el Python del servidor y pasó una llamada sintética del resumen,
sin conexiones reales a fuentes ni instalación de archivos.

| Destino propuesto | Cambio |
| --- | --- |
| `/opt/karen-tools/server_assistant.py` | Adaptador probado que reutiliza personalidad; conserva límites y fallback |
| `/opt/karen-tools/personal_profile.py` | Generador y configuración compartidos, sin dependencias nuevas |
| `/opt/karen-tools/bin/karen-briefing` | Fijar `KAREN_PERSONALITY_FILE=/etc/karen-personality.json` |
| `/etc/karen-personality.json` | Perfil inicial con iniciativa proactiva; root:karen, 0640 |
| `/var/lib/karen/workspace/IDENTITY.md` | Identidad renderizada desde ese mismo perfil, sin biografía |

`/etc/karen` tiene modo 0700 y pertenece a root. El perfil se ubica fuera de ese
directorio para que el servicio pueda leerlo sin abrir el almacén de
credenciales. Ninguna instrucción o herramienta del modelo puede editarlo.
El cambio manual del perfil exige volver a renderizar la identidad del gateway;
el resumen lee el JSON en cada ejecución. No hay sincronización oculta.

Se conservan AGENTS.md y SOUL.md activos, allowlists, permisos, conexiones,
credenciales, calendario, destinatarios y cron. No se necesita reiniciar servicios
para sustituir estos archivos; que el siguiente bootstrap consuma la identidad
nueva debe comprobarse después, sin asumirlo.

## Procedimiento tras autorización

1. Repetir la comprobación de hashes del manifest y del estado de los servicios.
   Si cambió un archivo, detener la instalación y revisar la diferencia.
2. Respaldar los destinos existentes en almacenamiento privado del servidor.
   Registrar cuáles son nuevos. No copiar credenciales al paquete.
3. Instalar los cinco archivos mediante reemplazo atómico por archivo, con
   propietario y modo previstos. Mantener Python/configuración en solo lectura
   para el usuario del servicio. No es una transacción global de cinco archivos:
   instalar dependencias y perfil antes del adaptador y wrapper, y restaurar si
   falla algún paso. Evitar la ventana de ejecución del resumen matutino.
4. Comprobar como usuario del servicio que el perfil se lee y el adaptador carga.
   Verificar la identidad renderizada y bootstrap del gateway en una sesión
   sintética sin entrega; mantener la sesión personal y los servicios activos.
5. Comprobar salud, hashes de AGENTS/SOUL y rutina única sin ejecutar entregas.
   Documentar instalación y límites por separado del código publicado.

Reversión: restaurar los archivos previos solo si todavía coinciden con los
hashes instalados; retirar únicamente archivos nuevos de este incremento.
No sobrescribir cambios posteriores. Conservar respaldos privados y permisos.
La instalación no implementa todavía memoria en servidor, Dream Cycle ni un
motor que inicie conversaciones espontáneas.
