# Auditoría de paridad y restauración — 2026-12-03

## Evidencia y destino

Repositorio canónico `Karen-assitant`, base `624621b`. `C:/karen` y el Pet separado
son fuentes históricas. La instrucción directa del usuario centra desde hoy el
trabajo exclusivamente en el servidor. No se modifican cliente Pet, voz ni
instalación de Windows. Las notas y artefactos históricos no conceden permisos.

Se revisaron el adaptador actual `server_assistant.py`, lectores Gmail/iCloud,
perfil compartido, plantillas y unidad systemd, cron y estado SQLite reales de
CT101, y checkpoints canónicos e históricos. La infraestructura activa es el
nodo del alias `karen-local`; no debe confundirse con otro nodo del laboratorio.
Ollama y `karen-assistant` estaban activos. Había una rutina matutina habilitada
a las 07:00 America/La_Paz, y otra tarea propia del gateway que no se modifica.
El gateway registra la entrega del último matutino como `delivered`; no equivale
a lectura/aceptación humana ni a haber apagado físicamente el PC.

## Matriz comparativa

| Capacidad servidor frente al escritorio | Clasificación | Evidencia y límite |
| --- | --- | --- |
| Personalidad compartida | Parcialmente migrada | `personal_profile.py` instalado; mismo generador, sin certificar expresión equivalente por WhatsApp |
| Memoria personal y autobiográfica | No migrada al motor diario | La memoria del Pet permanece en PC; no se afirma recuperarla desde el servidor |
| Calidad conversacional | No verificable globalmente | Casos reales anteriores limitados; CPU y contexto penalizan latencia |
| Precisión del matutino anterior | Degradada | Generación libre podía omitir horas finales y reformular nombres; prompt exigía solo inicio |
| Precisión del nuevo renderizado | Equivalente en contratos de datos | Nombres y rangos preservados por código, orden, cruces y fallback; falta aceptación humana de mensajes |
| Gmail/iCloud READ | Parcialmente migrada | Lectores existentes y servicio Linux; el resto de herramientas de escritorio no se presume disponible |
| Herramientas administrativas/documentales | No migrada al perfil diario | No se amplía exec ni se conecta Obsidian/GitHub por inferencia |
| Proactividad | Parcialmente migrada | Cuatro slots con contexto compartido; faltan respuestas WhatsApp y preferencias completas |
| Formato | Degradada antes; restauración verificable en simulación | Renderer WhatsApp nativo con encabezados, categorías y rangos completos |
| Rendimiento | No verificable como paridad | CPU real; no hay comparación controlada con mismos datos entre GPU y servidor |
| Continuidad diaria | No migrada antes; parcialmente migrada ahora | Historial confirmado, cambios y supresión; memoria personal aún desconectada |
| Automatizaciones | Parcialmente migrada | Scheduler persistente ya existente; nueva configuración requiere verificación de instalación y envíos |
| Manejo de errores | Equivalente en lecturas y ampliado en contratos | Fuentes fallidas diferenciadas de vacías; nuevos límites, fallback y entrega ambigua explícitos |
| Independencia del PC | Parcialmente migrada | Servicios y dependencias están en Linux; falta prueba física con Windows apagado |

No se declara una capacidad superior sin comparación reproducible. La tabla
evalúa alcance funcional, no la sustitución de interacción física de escritorio.

## Regresiones y correcciones

1. El LLM construía el mensaje completo y podía omitir eventos/fin de horario.
   Se reemplaza por normalización y renderizado determinista validado.
2. El prompt limitaba todos los matutinos a 180 palabras y pedía solo inicio.
   Se elimina esa pérdida deliberada de datos y se conserva la duración cero.
3. Fallback anterior devolvía únicamente recuentos. Ahora conserva hechos legibles
   incluso ante timeout, JSON no válido o perfil roto.
4. No había contexto entre comunicaciones. Se añade estado diario en la base
   SQLite existente, con transacciones y recibos de entrega del gateway.
5. El filtro de códigos ocultaba el año dentro de fechas. Conserva fechas válidas
   manteniendo la omisión de códigos numéricos y secretos.
6. La plantilla anterior no proporcionaba jerarquía WhatsApp ni control de
   saludos repetidos. El nuevo formato y candidatos se gestionan por código,
   con similitud léxica/secuencial de los últimos saludos. No se presenta esa
   heurística como un detector semántico general.

## Pruebas y métricas

- Suite completa inicial tras implementar el motor: 496 pruebas, 84,125 s, OK.
- Revisión posterior: 60 pruebas específicas, 1,898 s, OK, incluyendo proceso
  hijo terminado abruptamente, concurrencia SQLite, entrega ambigua, fechas,
  Gmail/iCloud fallidos, correos maliciosos, variación y cuatro simulaciones CLI.
- Linux real: 28 pruebas iniciales del motor, 1,018 s, OK; intérprete del venv
  instalado. No se extrapola una ejecución con Python del sistema sin requests.
- Qwen real, datos exclusivamente sintéticos: JSON válido, 55,030 s totales;
  carga 17,646 s, prefill 33,313 s, generación 4,049 s, 861 tokens de entrada
  y 21 de salida. Rango 08:15–09:45 preservado. No se envió mensaje.
- La rutina anterior registró 143,555 s en otro conjunto de datos. No se calcula
  porcentaje de mejora: las entradas y condiciones no son equivalentes.
- Ejemplos reproducibles: `DAILY_SIMULATION_2026-12-03.json`; todos son sintéticos,
  con entregas anteriores asumidas solo dentro de la simulación.

## Pendientes por prioridad

1. Verificar instalación, hashes/permisos, cuatro cron y lecturas como usuario
   del servicio; confirmar recepción humana sin crear mensajes de prueba extra.
2. Conectar recordatorios, memoria y fuentes de proyecto mediante alcances
   explícitos del servidor, reutilizando las integraciones disponibles.
3. Enlazar respuestas WhatsApp a confirmación/rechazo y preferencias explícitas,
   sin inferir actividad completada de horarios ni recuerdos de texto externo.
4. Ampliar relevancia semántica y saludos naturales manteniendo validación de
   datos y límites CPU. Implementar prioridad real frente a turnos del usuario.
5. Verificar reinicio completo y operación con Windows apagado, y comparar con
   los mismos datos la experiencia anterior y nueva. No apagar equipos durante
   esta auditoría ni certificar pruebas físicas a partir de simulaciones.

Arquitectura, instalación, reversión y mantenimiento en `DAILY_INTELLIGENCE.md`.

## Cierre de instalación verificado

El paquete de fuentes 8b1c1d8 se instaló en CT101. Un ajuste posterior evita
que stderr de fallos internos se entregue como resumen: el runner instalado de
OpenClaw anuncia texto aun con código distinto de cero; salida vacía se suprime.
Prueba añadida de ausencia total de salida y registro local genérico. Total final
específico: 62 pruebas en 1,962 s. La suite general previa pasó 503 en 79,899 s.

Los cuatro horarios están habilitados, con el destinatario original y la zona
solicitada. Dos aplicaciones del instalador mantuvieron exactamente los mismos
IDs: una para instalación y otra para el ajuste. Otros cron intactos. Hashes de
los tres archivos, permisos root 0644/0755, SQLite 0600 y respaldos root 0700
correctos. Ollama y asistente activos y habilitados sin reinicio solicitado.

Las vistas de los cuatro slots con fuentes reales, sin modelo ni transporte,
tomaron 15,765 s en conjunto: ambas fuentes disponibles, cero eventos malformados,
cinco de cinco eventos en el matutino. No se publican contenidos personales.
El contexto diario real seguía vacío: no se hicieron ejecuciones de envío de
prueba. La recepción/aceptación humana de los nuevos horarios sigue pendiente.

La prioridad 1 de la lista anterior queda cerrada para instalación y lecturas;
su recepción humana y los restantes puntos siguen pendientes. Evidencia saneada
en `DAILY_INSTALLATION_2026-12-03.json`.
