# Enrutamiento por exigencia y residencia CPU

Código del incremento: `f452092`. Instalado por hashes; una sola inferencia por
el proxy. La fase distribuida completa sigue abierta.

## Estado

Instalado y activo tras autorización expresa del usuario para reiniciar Ollama
cuando estuviera libre. El gateway conservó PID 277. Ollama pasó a PID 2275;
los reinicios posteriores afectaron solo al proxy. Dos modelos residentes y una
inferencia admitida por el proxy. La ampliación por exigencia de tarea fue pedida
expresamente por el usuario durante la aceptación.

La primera aceptación detectó que el helper medía el cgroup del proxy (512 MB),
no el del backend. Eso desactivaba la ruta 4B y reducía keep-alive del 9B. Se
corrigió a `/sys/fs/cgroup/system.slice/ollama.service` y sus ancestros. Prueba
de regresión con cgroups temporales verifica que el límite del proxy no se usa
para presupuestar inferencia. No se declara resuelto solo por un mock: después
se verificó selección 4B real en el gateway.

## Selección automática activa por exigencia

| Petición | Selección |
| --- | --- |
| OK exacto u hora | Nivel 0, sin LLM |
| Saludos, agradecimientos y despedidas breves | 4B |
| Resume este texto: … | 4B si cabe en el perfil y no exige precisión sensible |
| Reformula/reescribe este texto: … | 4B, con conservación de números |
| Traduce al inglés/español: … | 4B, con conservación de números |
| Explica brevemente/en una frase… | 4B en la categoría acotada |
| Correo/calendario/servidores/HA, herramientas | 9B, contexto y schemas completos |
| Diagnóstico, programación, arquitectura, contexto amplio o ambiguo | 9B |
| Perfil pequeño no disponible, RAM insuficiente o resultado inválido | 9B; escala una vez por error verificable |

Reglas locales, no clasificador LLM. Registro de capacidades, perfiles, límites
de tokens 128/384/2048 y deadlines; memoria y disponibilidad verificadas antes de
usar el opcional. Acciones con tools usan 9B y temperatura cero para reducir
variabilidad. Las continuaciones de tools mantienen el perfil completo.
No se instalaron modelos nuevos ni se promovió un 0,5–2B inexistente.

La selección ligera es deliberadamente acotada: una petición que no coincide
con reglas, formato JSON, multimodalidad, historial de tools o límites de contexto
conserva la ruta 9B. No se recorta historia para forzar el modelo pequeño.

Seis controles reales de CPU pasaron antes de promover los perfiles. Resumen,
reescritura y traducción conservaron los hechos/números de las entradas sintéticas;
la explicación breve pasó el caso de fotosíntesis. Son aceptación limitada, no
certificación de toda tarea posible. Datos:
[LIGHT_PROFILES_2026-12-04.jsonl](LIGHT_PROFILES_2026-12-04.jsonl).

Evaluación operativa temporal autenticada (`X-Karen-Evaluate-Profile`) usó la
misma cola de producción; se deshabilitó al promover perfiles. Sin ese modo,
la cabecera devuelve 403. No se convirtió texto del modelo en autorización.

## Aceptación productiva del perfil de saludo

Después de corregir el ámbito de memoria: saludo inicial 42,999 s; continuaciones
5,516 y 8,031 s. Entrada inicial 1417 tokens frente a los 4294 del caso 9B anterior.
Los cuatro archivos permanecen completos. Primer saludo incluye 9,353 s de carga
y 30,389 s de prefill. No afirmar 1–5 s en frío.

Cambio a 9B para health real: 68,718 s; saludo posterior con historial de tools,
7,093 s, correctamente en la ruta completa. La intercalación no es gratuita:
el 9B procesó parte del historial añadido por 4B, aunque siguiera residente.
No extrapolar la mejora de saludos a las herramientas.

Ambos residentes: 6737341970 + 3661616904 bytes reportados por Ollama. Disponible
en CT: 12660206592 bytes. Swap 4096 bytes antes/después, sin incremento en esta
secuencia. CPU acumulada del CT: 137,24 s durante el saludo de 43 s, unos 3,19
núcleos medios; incluye todo el CT, no un pico aislado del modelo.
Datos: [GREETING_DEPLOYED_2026-12-04.jsonl](GREETING_DEPLOYED_2026-12-04.jsonl).

La primera prueba conjunta de resumen/traducción/herramienta no pasó su criterio
exacto de herramienta. Se conserva en
[TASK_ROUTING_DEPLOYED_2026-12-04.jsonl](TASK_ROUTING_DEPLOYED_2026-12-04.jsonl).
Una solicitud explícita de exec y espera del JSON sí respondió OK en 53,731 s.
Se configuró temperatura cero para solicitudes de tools reconocidas y se repite
aceptación final. Una repetición correcta no certifica fiabilidad semántica global.

La aceptación final devolvió hechos correctos en los cuatro casos: resumen
74,979 s con fallback validado al 9B; traducción en continuación 5,839 s con 4B;
health real 29,877 s con 9B y continuación de tool; OK determinista 1,424 s.
El primer intento sin escalamiento había resumido con 4B en 42,457 s. No se
encadena por defecto: el caso de 74,979 s hizo dos llamadas al rechazarse/fallar el
perfil pequeño, como exige la política conservadora de validación.

El primer criterio del verificador exigía siempre `evaluated_summary`, de modo
que rechazó ese fallback permitido aunque los cuatro resultados fueran correctos.
Se corrigió el criterio y se reanalizó la misma evidencia, sin fingir otra ejecución.
Los archivos originales con el fallo se conservan:
[TASK_ROUTING_FINAL_2026-12-04.jsonl](TASK_ROUTING_FINAL_2026-12-04.jsonl) y
[TASK_ROUTING_VALIDATION_2026-12-04.json](TASK_ROUTING_VALIDATION_2026-12-04.json).
Correlación por ventana temporal, todavía no por ID de solicitud del canal.

## Diagnóstico adicional

El informe del gateway real muestra 12740 caracteres de sistema: 6238 de contexto
de proyecto y 6502 fuera de él. Añade 2534 caracteres de schemas de herramientas.
Los cuatro archivos están íntegros: AGENTS 2142, SOUL 119, IDENTITY 2919 y USER 89
caracteres. Las diferencias entre la suma de archivos y el contexto corresponden
a envoltorios/metadatos. No se publicaron sus contenidos ni datos personales.

Ollama está configurado con `OLLAMA_MAX_LOADED_MODELS=1`, `OLLAMA_NUM_PARALLEL=1`,
contexto 16384 y keep-alive de servicio 10 minutos, sustituible por petición.
Cambiar a 4B por cada saludo expulsaría al 9B; eso puede empeorar la siguiente
consulta compleja. Por ese motivo la promoción exige dos plazas de residencia y
memoria disponible, y no se activó usando la configuración anterior.

## Comparación reproducible

`qa/benchmark_greeting_context.py` reutilizó completos los cuatro archivos, sin
tools, con 5476 caracteres de sistema y aproximadamente 1398 tokens de entrada.
No son resúmenes nuevos de personalidad. Texto de las respuestas omitido por
privacidad; se conservan hashes y controles superficiales.

| Modelo | Primer saludo | Otros saludos en peticiones independientes |
| --- | --- | --- |
| Qwen3.5 4B instalado | 35,621 s | 23,289 / 23,798 s |
| Qwen3.5 9B instalado | 63,333 s | 41,643 / 45,159 s |

Datos: [GREETING_CONTEXT_2026-12-04.jsonl](GREETING_CONTEXT_2026-12-04.jsonl).
Los dos primeros casos produjeron textos con hashes iguales entre modelos. Los
seis terminaron sin truncamiento, respuestas acotadas y sin llamadas de tools ni
declaraciones obvias de acciones ejecutadas. No certifica calidad general,
herramientas, memoria, español amplio ni resistencia completa a inyección.

Una petición distinta puede volver a procesar el prefijo aunque el modelo siga
residente. No confundir modelo caliente con caché reutilizada ni extrapolar estas
mediciones a continuación conversacional o WhatsApp. No se alcanzó el objetivo
de 1–5 s en estas pruebas independientes.

## Contrato del perfil preparado

- Solo mensajes completos inequívocos: hola/buenos días/tardes/noches, puntuación
  sencilla y envoltorio temporal conocido. Otros textos conservan ruta original.
- Hasta ocho mensajes no sistémicos y 2000 caracteres de conversación. Conserva
  todos esos mensajes, sin truncarlos. Historial con tools, llamadas pendientes,
  imágenes o formato JSON solicitado mantiene el perfil original.
- Requiere un único sistema y presencia exacta de cada archivo de bootstrap en
  él. Si falta un archivo, difiere, supera límites o es symlink, vuelve a la ruta
  original. No aceptar sistemas de otros clientes como si fueran el gateway.
- Elimina schemas solo en este perfil sin herramientas. Conserva completos los
  cuatro archivos; sustituye el boilerplate operativo genérico de OpenClaw por
  una instrucción breve de saludo sin acciones. No es modo mínimo global.
- Respuesta 4B bufferizada y validada antes de entregarla al gateway. Si presenta
  tool_calls, truncamiento, vacío, exceso o afirmaciones obvias de acciones,
  descarta el resultado y escala una sola vez al 9B con el payload original.
- Si no hay memoria suficiente, modelo disponible o circuito saludable, conserva
  el 9B. No hay clasificador grande, descarga, shell nuevo ni permiso doméstico.
- Métricas numéricas de tamaños antes/después; nunca texto de archivos o mensajes.

Las confirmaciones de dominio permanecen en el gateway/registro de herramientas.
El perfil no es una puerta para ejecutar llamadas fabricadas por un modelo pequeño.

## Residencia: evidencia y límite importante

Se inició un backend Ollama temporal en loopback con modelos existentes y dos
plazas, sin cambiar ni reiniciar la instancia productiva. Ambos modelos estuvieron
residentes: 10398958874 bytes reportados en total. Con otro 9B productivo también
en memoria, el cgroup llegó a 20,39 GB anónimos y dejó 5,31 GB disponibles; swap
observado 65,50 MB. El backend temporal terminó y se comprobó que ya había salido
antes de intentar detenerlo. Nunca se emitió señal al proceso productivo.

La prueba temporal tardó 114,29 / 59,22 / 63,73 s: **no se usa como comparación de
rendimiento**. Se detectó inferencia productiva simultánea: proxy busy y slot del
runner is_processing; muestra de 201 ticks CPU en un segundo a 100 ticks/s.
Existe contención y la prueba además duplica un 9B que no estaría duplicado en la
política final. No afirmar mejora, ausencia de presión o aceptación sostenida.

Datos crudos: [DUAL_RESIDENCY_VERIFIED_2026-12-04.jsonl](DUAL_RESIDENCY_VERIFIED_2026-12-04.jsonl).
El nombre del archivo indica la comprobación de residencia, no certificación de
latencia. El primer intento se negó por una ruta de modelos no verificada; la
segunda ejecución usó `/var/lib/ollama/models`, obtenido de la unidad existente.
La versión final del verificador comprueba CPU productiva antes y durante la
prueba y detiene solo su propio backend si aparece actividad; no se repitió la
carga tras detectar competencia.

## Paquete y recuperación preparados

Revisión remota sin cambios; los paquetes autorizados ya se aplicaron. No repetir
aplicación para comprobar estado:

```powershell
python runtime/deploy/server/publish_inference.py --upgrade
```

Aplicación únicamente tras la excepción solicitada y en ventana sin inferencia:

```powershell
python runtime/deploy/server/publish_inference.py --upgrade --apply
```

Comprueba hashes anteriores exactos, rechaza overrides preexistentes y revisa cola
y CPU de los hijos de Ollama. Si hay actividad, devuelve `deferred/inference_active`
sin modificar archivos. No garantiza ausencia de una carrera con nuevas llegadas;
se necesita una ventana de mantenimiento acordada.

Crea un drop-in propiedad root con dos residentes y paralelismo uno por modelo,
actualiza los dos módulos y activa las variables del perfil en el archivo privado.
No cambia configuración, cron, canales ni permisos del gateway. Reinicia Ollama y
el proxy, verifica readiness y política. La cola del proxy sigue admitiendo una
inferencia total; clientes que llamen directamente a Ollama aún pueden saltarla.
Un límite por modelo no equivale a coordinación global de todos los clientes.

Respaldo privado 0700 con módulos y entorno anteriores; manifest de hashes.
Si falla la actualización, restaura archivos y política y reinicia solo esos dos
servicios. Rechaza restaurar sobre ediciones concurrentes. Hay prueba de fallo de
readiness con restauración exacta y systemd simulado; no se ha aplicado ni probado
rollback de este segundo paquete en producción.

La caché se pierde al reiniciar Ollama. Se midieron primer saludo y continuación,
herramienta, dos residentes y memoria/swap. La configuración restante del gateway
es idéntica al backup; correo/calendario disponibles y WhatsApp linked/running/
connected sin error. Cuatro rutinas activas en America/Santo_Domingo.
No se enviaron mensajes de prueba.

Última aplicación: backup privado
`/var/lib/karen/backups/inference-upgrade-20261204T155714Z`. Este último ajuste
reinició solo el proxy; Ollama conserva PID 2275 y gateway PID 277.
La restauración exacta de archivos se probó en temporal y systemd simulado.
Para revertir ese último ajuste, solo cuando se solicite restauración:

```powershell
Get-Content -Raw runtime/deploy/server/install_inference.py | ssh -T -o BatchMode=yes karen-local pct exec 101 -- python3 - --rollback-upgrade /var/lib/karen/backups/inference-upgrade-20261204T155714Z
```

El restaurador verifica hashes y no pisa cambios ajenos. No ejecutar snapshots
antiguos fuera de orden; el helper los rechazará si no coinciden. La restauración
productiva completa continúa pendiente. No se tocaron Pet ni infraestructura de HA.

## Verificación y continuidad

Regresión final de esta ampliación: 532 pruebas correctas en 81,350 s; 20 dirigidas
posteriores correctas, incluidos rechazo de actividad, rollback, ámbito de memoria,
selección por perfil y bloqueo de tools del modelo pequeño. Compilación y
diff --check correctos. Estado productivo de nodos/HA sigue en el informe anterior.

Documentación primaria consultada: [system prompt](https://docs.openclaw.ai/concepts/system-prompt),
[contexto](https://docs.openclaw.ai/concepts/context),
[política de tools](https://docs.openclaw.ai/gateway/config-tools/tool-policy).
`promptMode=minimal` es un modo interno de ejecución: no se inventó una opción
global ni se recortaron los archivos de identidad para imitarlo.
