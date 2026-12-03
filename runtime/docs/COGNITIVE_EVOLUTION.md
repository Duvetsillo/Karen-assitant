# Evolución cognitiva de Karen — 2026-12-02

Continuación: comparación de perfiles, fallos observados, corrección, 468 pruebas
y paquete de instalación en [PERSONALITY_INSTALL_REVIEW.md](PERSONALITY_INSTALL_REVIEW.md).
El usuario autorizó la excepción para instalar el paquete revisado. Los cinco
archivos están instalados; ver aceptación y límites en la revisión enlazada.

Esta hoja de continuidad corresponde a la nueva directiva de identidad, memoria
personal y autonomía. Sus fases son independientes de la numeración histórica
de PERSONAL_AI_UPGRADE.md. El objetivo es ejecutar el núcleo en servidor, con el
PC como cliente opcional. No sustituye el sistema actual por otro stack.

## Fase 0: auditoría del estado vigente

Repositorio canónico: Karen-assitant, con `runtime/` y `pet/`. `C:/karen` es una
fuente histórica. El checkout canónico estaba limpio al comenzar; el Modelfile
sin seguimiento en la copia histórica se conservó sin publicar.

| Área | Evidencia existente | Diferencia frente a la directiva |
| --- | --- | --- |
| Servidor | OpenClaw/Node, adaptadores Python, Ollama CPU; ambos servicios respondieron `active` por SSH | El runtime Python completo y las capacidades del Pet no están migrados al servidor |
| Modelo | `/api/show`: qwen3.5:9b, Q4_K_M, capacidades completion/vision/tools/thinking | Compatibilidad declarada; no certifica análisis de fotografías ni rendimiento visual |
| Recursos | CT con 24576 MiB; muestra: 8411 usados, 16164 disponibles, swap 0 | Es una muestra, no un benchmark prolongado ni el presupuesto disponible para nuevas colas |
| Identidad | `personal_profile.py`, `karen_personality.py`; plantilla breve en `deploy/server/IDENTITY.md` | Perfil del escritorio y bootstrap del gateway eran independientes |
| Memoria | MemoryStore y ContextMemory: SQLite, FTS5, estados, versiones, relaciones y revisión de importaciones | No trasladada al gateway; faltan memoria visual/de hábitos y consolidación común |
| Aprendizaje personal | `personal_learning.py`: registro explícito de perfiles y observaciones con procedencia | No implementa investigación web general ni entrenamiento conversacional continuo |
| Planes y permisos | Plans, TaskEngine, aprobación por operación y lectores restringidos del servidor | Reutilizar; personalidad y texto externo no son autoridades de permisos |
| Eventos y trabajos | EventBus, journal, scheduler READ persistente; InferenceQueue en memoria con prioridad | No hay una cola cognitiva persistente P0–P4 común entre gateway y runtime |
| Voz | Kokoro ONNX opcional en `pet/python/fast_voice.py`; perfil de referencia separado en `voice_profile.py` | Voz de Windows; no hay aceptación de voz FRIDAY ni TTS de servidor verificados aquí |
| Expresión | Pet Electron/React/Pixi con estados y audio existentes | No se alteraron avatar, animaciones, audios ni instalación |
| Privacidad | Lectores de correo/calendario, redacción, loopback y allowlist documentados en SERVER_ASSISTANT.md | No equivalen a seguridad integral de todos los motores futuros |

La mezcla Kokoro encontrada es 85 % `ef_dora` y 15 % `af_bella`, velocidad 1,
pausa de oración 0,2 s y de cláusula 0,08 s. Es configuración del código opcional;
no demuestra qué voz está activa ni que la mezcla sea apropiada. El perfil de
voz de referencia tiene identidad y hash propios. Las comparaciones auditivas,
voces realmente disponibles y prosodia contextual quedan para la fase 9.

La API del modelo está limitada a loopback según la revisión posterior del
servidor. El endpoint LAN del adjunto no debe reabrirse para esta evolución.
No se usaron el HDD con errores ni el NUC. No se descargaron modelos ni se activó
inferencia en el PC. Se conservaron servicios, tareas y canales de entrega.

## Fase 1: primer incremento de identidad

Se amplía el perfil existente, sin crear otra base ni un servicio adicional:

- Catorce parámetros enteros 0–100 con los valores iniciales de la directiva.
  Son controles de estilo, no mediciones de inteligencia o conciencia.
- Identidad original, criterio propio y honestidad en un generador compartido,
  sin dependencia de un proveedor de modelos, biografía o datos personales.
- Cada valor modifica las instrucciones del modelo; las bandas baja/moderada/alta
  traducen su intensidad a indicaciones de lenguaje. El valor cero de humor o
  sarcasmo los desactiva. La respuesta de un LLM no es una garantía determinista.
- Los perfiles schema 1 existentes siguen siendo válidos. Los parámetros ausentes
  se completan en lectura; no se reescribe el archivo hasta una edición explícita.
  Guardado atómico y validación previa conservan el perfil válido ante errores.
- Desactivar sugerencias o sarcasmo en el cliente prevalece sobre los parámetros.
  Los ajustes anteriores de iniciativa, tono y expresividad se conservan.
- `server_assistant.briefing` utiliza el mismo generador en contexto `focused`:
  brevedad, seriedad, sin humor ni nuevas preguntas, conservando instrucciones de
  fuentes no confiables, redacción y ausencia de herramientas del resumen.
- `render-identity` exporta instrucciones para revisar el bootstrap del gateway.
  Exportar no instala ni modifica su workspace privado.

No hay controles gráficos nuevos. Estos parámetros afectan la generación de
texto; su conexión con frecuencia de intervenciones, voz y animaciones pertenece
a fases posteriores. No se confunde una instrucción de proactividad en un prompt
con un motor capaz de iniciar conversaciones sin una petición.

### Configuración y reversión

Desde `runtime/`, con un archivo explícito de prueba:

```powershell
python personal_profile.py --file RUTA_TEMPORAL show
python personal_profile.py --file RUTA_TEMPORAL set-trait serenity 95
python personal_profile.py --file RUTA_TEMPORAL set initiative proactive
python personal_profile.py --file RUTA_TEMPORAL render-identity
```

`KAREN_PERSONALITY_FILE` permite elegir el perfil privado; por defecto se conserva
`.private/personality.json`. No compartir el archivo operativo entre máquinas de
forma automática. No registrar el perfil personal en Git.

No hay migración SQL. Para volver al formato anterior, conservar las preferencias
previas y retirar solo `traits` del JSON después de respaldarlo; la versión vieja
rechaza campos desconocidos. La lectura nueva no modifica archivos antiguos.
La reversión del código debe hacerse junto con la del adaptador del resumen.

Una futura instalación del adaptador debe incluir también `personal_profile.py`.
El archivo exportado de identidad debe revisarse antes de sustituir la plantilla
privada. No habilitar comandos de edición del perfil en la allowlist de lectura.

## Verificación y límites

Pruebas focalizadas: 10 de personalidad y 25 del adaptador, correctas. Incluyen
compatibilidad, persistencia entre procesos CLI, parámetros inválidos, aislamiento
de defaults, controles anteriores, contexto sobrio y datos externos sin acceso
al perfil. Son contratos automatizados; no certifican resistencia general de un
LLM a prompt injection.

Aceptación real inicial del generador, con Qwen del servidor y un caso ficticio
de fotografía, sin herramientas ni entrega: 41,09 s; 614 tokens de entrada y 55
de salida, finalización `stop`. Produjo una pregunta contextual. Esa muestra no
certifica aprendizaje, memoria autobiográfica ni iniciativa espontánea, y no es
una comparación de calidad entre distintos valores del perfil.

Aceptación con el prompt final: 32,399 s, 708 tokens de entrada y 27 de salida,
finalización `stop` y una pregunta pertinente. No comparar las dos latencias como
un benchmark: los prompts son distintos y el modelo puede reutilizar caché.

Regresión final: `python -m unittest discover -s qa -p 'test_*.py'`, **464
pruebas correctas en 79,695 s**, Python 3.11. Python 3.11 carecía de `tzdata`;
el primer intento terminó con 440
pruebas y un error de importación de la zona horaria. La repetición reutiliza la
base horaria instalada en Python 3.14 mediante `PYTHONTZPATH` solo en el proceso
de prueba, sin instalar paquetes ni modificar configuración persistente.
`git diff --check` correcto. Implementación publicada en `d2d4715`.

**Instalación posterior autorizada:** el generador, adaptador, wrapper, perfil e
identidad renderizada se instalaron en servidor. La carga como usuario del
servicio y sus permisos están verificados, con respaldos privados y sin cambiar
configuración ni cron. La revisión enlazada conserva la aceptación del gateway.
La comparación directa del modelo y la aceptación del servicio son evidencias
distintas. Memoria personal y voz del Pet todavía no se migraron.

## Fases siguientes y criterios de cierre

| Fase nueva | Estado y siguiente incremento verificable |
| --- | --- |
| 0 — Auditoría | Inspección inicial y bootstrap comprobados; inventario vocal pendiente antes de fase 9 |
| 1 — Identidad | Base instalada con perfil compartido y comparación real de un caso; ampliar coherencia multitema y expresión en fase 9 |
| 2 — Memoria | Reutilizar MemoryStore/ContextMemory; llevar almacenamiento autorizado al servidor, con exportación, retención, borrado derivado y reinicio verificables |
| 3 — Conocimiento personal | Sesión Conóceme persistente y reanudable, preguntas basadas en recuerdos y relaciones con evidencia |
| 4 — Autonomía | Contexto explícito/desconocido, No molestar, candidatos con procedencia, cooldown y límites; comprobar intervención sin mensaje previo |
| 5 — Orquestación | Cola SQLite P0–P4 con leases, cancelación, recuperación y presupuestos; integrar gateway sin fallback al PC |
| 6 — Reflexión | Dream Cycle cancelable; guardar conclusiones/evidencia, nunca razonamiento privado ni promoción automática de hipótesis |
| 7 — Investigación | Alcances de fuentes revocables y revisión de identidades; ningún scraping indiscriminado ni nuevas conexiones implícitas |
| 8 — Visión | Probar primero el modelo instalado con imágenes sintéticas; luego cola P3, consentimiento, procedencia y borrado de derivados |
| 9 — Expresión | Auditar voces disponibles y comparar audio CPU; perfiles reales del TTS y aceptación humana antes de cambiar timbre |
| 10 — Karen Mind | Integrar secciones del Pet con datos reales del servidor y explicación de iniciativas; sin estadísticas ficticias |
| 11 — Validación | Matriz de los 24 comportamientos solicitados, recursos sostenidos, PC apagado y regresión de automatizaciones |

Aceptación del gateway instalado cerrada: identidad completa, turno sintético
sin herramientas ni entrega, servicios y configuración intactos. Siguiente
tarea: fase 2, llevar MemoryStore/ContextMemory al servidor con almacenamiento
autorizado, revisión, borrado y prueba de reinicio; conservar los límites del producto.
Conservar la rutina matutina única y sus permisos. La entrega real y el apagado
físico del PC siguen pendientes del despliegue anterior y no se certifican aquí.
