# Inferencia CPU y Obsidian — 2026-12-05

## Incidente real

La ventana de journal del 5 de diciembre registra recepción a 01:17:42.541 y
envío terminado a 01:26:02.203, UTC−04:00: **499,662 segundos**. El reporte
inicial de 540 segundos procede de horas redondeadas, no del cronómetro.

Dos llamadas 9B: timeout a 300,110 s y reintento de 190,544 s. Este último
recibió 11 502 tokens, con 8192 reutilizados, 150,794 s de prompt evaluation,
187,112 s hasta contenido visible y 3,431 s de generación para 12 tokens.
La admisión fue inmediata: 0,017 ms en ambos registros. No aparecen pares
de ejecución de herramientas en esta ventana; no se atribuye el incidente a
Gmail, calendario, Obsidian ni a una clasificación LLM que no existe.

La causa demostrada es el coste del contexto en CPU y el timeout/reintento.
La muestra no permite separar todos los segundos internos de Ollama ni probar
contención en ese instante. Benchmark independiente: ocho hilos empeoran mucho
los tres modelos. El CT tiene actualmente **6 vCPU y 24 GiB**, frente a las
4 vCPU reportadas al pedir la tarea. No se cambiaron esos recursos.

Evidencia sanitizada: [WHATSAPP_LATENCY_2026-12-05.json](WHATSAPP_LATENCY_2026-12-05.json).
`server_latency.summarize` correlaciona tiempos de journal, detecta pares de
herramientas y exporta exclusivamente campos permitidos. La correlación entre
gateway y proxy es temporal; no se inventa un ID común.

## Implementación

- Se conserva OpenClaw como autoridad de herramientas y canales. El proxy usa
  reglas locales, sin clasificador LLM. Saludo exacto, reloj y ACK no infieren.
- 2B: respuestas sociales acotadas. **No se promovió para hechos**: falló la
  definición de RAM y añadió afirmaciones incorrectas. Aritmética entera limitada
  y seis siglas comunes responden por código, sin inferencia. 4B: otros textos
  triviales, conversación breve, resumen,
  traducción y consulta Obsidian. 9B: análisis abstracto complejo y ruta general
  con herramientas o contexto que no cumple contratos de texto breve.
- Perfiles de texto verifican los cuatro archivos de bootstrap contra el prompt
  del gateway. Conservan completos SOUL, IDENTITY y USER; sustituyen AGENTS
  operativo por un contrato sin herramientas. No se modifica el workspace ni
  se trunca la personalidad. Historial conversacional se conserva; aritmética
  y consultas explícitas al vault pueden aislar el turno autosuficiente. Saludos
  inmediatos tienen tres variantes naturales. En perfiles de texto se retiran
  únicamente envolturas de transporte marcadas y timestamps reconocidos; se
  conservan acentos, mayúsculas, números y contenido original de la petición.
  La ruta general conserva el transporte completo.
- Contextos: 4096 en 2B y texto trivial 4B; 8192 en otros perfiles de texto
  4B/9B; 16384 en ruta general.
  Salida: social/saludo 128, texto ordinario 384, análisis 768, general 2048.
  Cuatro hilos, una inferencia admitida y hasta dos modelos cargados.
- Thinking desactivado en texto sencillo y tools. Análisis abstracto solo lo
  activa ante demostración o petición paso a paso. Los demás contratos conservan
  la opción del cliente. No hay descarga ni proveedor remoto obligatorio.
- Retención finita: 4B hasta 15 minutos; 2B y 9B cinco minutos; cinco minutos
  si falta margen de memoria. Clientes directos Ollama pueden cambiar residencia
  y eluden la admisión del proxy. No existe coordinación global de esos clientes.
- Una salida de texto inválida puede escalar una vez. Obsidian **no** escala a
  9B solo por una cita o resumen inválido: las citas se forman por código y, si
  falla el resumen, se muestran extractos atribuidos, acotados y sin acciones.
- Trace registra recepción UTC, modelo, motivo, contexto, salida, llamadas,
  construcción del perfil, recuperación, cola, carga, prefill, TTFT interno y
  visible, throughput y consumo informado por Ollama. No registra contenidos.
  Los contadores exactos de reasoning quedan nulos si Ollama no los ofrece;
  caracteres de thinking nunca se presentan como tokens.

## Réplica e índice

El registro local de Obsidian y la API de Syncthing identificaron el vault real.
Windows ya tenía dos IDs sobre la misma carpeta, compartidos con iPhone; no se
eliminaron ni se alteraron sus tipos o pares existentes. Se añadió CT101 a la
carpeta `Obsidian`, sin carpetas compartidas anidadas ni Inbox de escritura.

Antes de configurar se creó un ZIP verificado de 4484 archivos y un respaldo
de la configuración Syncthing fuera del repositorio y del vault. Syncthing 1.27.2
se instaló en CT101. APT añadió recomendaciones innecesarias; se retiraron
exactamente las 107 nuevas, comprobando que no se retiraban paquetes previos.

Servicio dedicado `karen-syncthing`, usuario separado, GUI loopback, pares LAN
estáticos, descubrimiento global/relay/NAT desactivados y Receive Only. Réplica:
`/srv/karen-vault`; índice derivado: `/var/lib/karen/knowledge/index.sqlite`.
La unidad limita sincronización a 50 % de una CPU y 384 MiB. Versionado simple,
cinco versiones. Se excluyen configuración Obsidian, Git, carpetas privadas y
nombres sensibles; el indexador además rechaza credenciales y propiedades privadas.
Estos filtros son defensa en profundidad; no certifican detectar todo secreto
arbitrario escrito en prosa. No se habilitó escritura de Karen en notas.

Karen tiene grupo de lectura y el servicio recibe `ReadOnlyPaths` sobre la
réplica. Comprobaciones reales: lectura permitida, raíz no escribible y cero
Markdown con escritura de grupo/otros. Syncthing conserva su usuario escritor.
Receive Only por sí solo no sustituye estos permisos.

FTS5/BM25 busca título, contenido, propiedades YAML planas, tags y enlaces.
Fragmentación por encabezado, límite 1400 caracteres, cuatro fuentes y presupuesto
4800 caracteres de datos; un salto acotado por wikilinks o enlaces Markdown
relativos. URLs externas no se siguen. Versión del parser invalida/reconstruye
solo el índice derivado cuando cambia el algoritmo. Metadatos de modificación
UTC y advertencias de propiedades potencialmente contradictorias entre notas
con igual título. El modelo debe señalar evidencia insuficiente; no se infiere
vigencia solo por fecha. YAML queda como datos y nunca se evalúa como código.

Escaneo de Markdown cada 15 segundos, hashes para cambios y detección de borrado;
transacciones SQLite y caché persistente invalidada en cada escaneo. No existen
embeddings, base vectorial ni servicio adicional de recuperación. Cambios nuevos
pueden tardar hasta un ciclo, además del tiempo de sincronización.

`needs_vault` reconoce las seis consultas personales solicitadas, antes de tools.
La recuperación no corre para saludos ni charla corriente. Las fuentes se rotulan
como conocimiento Obsidian, separado de memoria personal, historial y herramientas.
No se promueven documentos a recuerdos, permisos o hechos ejecutados localmente.
La falta de fuente o evidencia se comunica sin inventar una respuesta personal.

## Validación y estado

Primera revisión instalada: réplica idle, 4401 archivos, cero pendientes, cero
errores y cero cambios locales; 520 Markdown, 488 notas indexadas. Correo e iCloud
health OK, WhatsApp conectado sin error. Cinco cron habilitados y conservados:
dreaming 03:00, matutino 07:00, resúmenes 13:00/15:00 y aviso 23:30, todos con
`America/Santo_Domingo`. No se enviaron mensajes de prueba desde Codex.

Índice temporal real Linux: actualización y eliminación correctas; dos notas
relacionadas por wikilink recuperadas; búsqueda 4,811 ms. Las cuatro consultas
al índice real devolvieron entre tres y cuatro fuentes. Esto prueba recuperación,
no exactitud semántica general de las respuestas.

Primera aceptación del gateway, previa a la segunda optimización de bootstrap:
saludo 1,461 s, trivial 22,923 s, conversación 43,987 s, análisis 198,055 s.
La consulta Obsidian falló a 303,070 s por la escalada de reparación de cita.
Se conserva el fallo y se corrigió esa política; no se oculta dentro de promedios.
La comprobación inicial de aritmética exigía solo `5`, aunque la pregunta permitía
una frase; se corrigió el criterio de formato, sin afirmar que eso mejora latencia.

Aceptación posterior, con el mismo texto en los casos comparables y sin entrega:

| Caso gateway | Primera revisión | Revisión corregida | Condición |
| --- | ---: | ---: | --- |
| Hola | 1,461 s | 1,410 s | Cero inferencia y cero recuperación |
| 2 + 3 | 22,923 s | 1,362 s | Ahora aritmética por código |
| Definición RAM | 23,082 s, falló calidad | 1,401 s, correcta | Ahora definición por código |
| Conversación breve | 43,987 s | 28,589 s fría; 14,618 s reutilizando 883 tokens | Distinguir frío de caché |
| Análisis distribuido | 198,055 s | 67,139 s | 4298 a 918 tokens; una llamada 9B |
| Consulta Obsidian | Timeout 303,070 s | 73,056 s | Una llamada 4B, citas correctas |
| Varias notas | Timeout 301,950 s | 97,469 s | Una llamada 4B, citas correctas |

2B social real: 16,001 s frío. Su papel queda limitado por calidad, aunque
la selección automática de los tres modelos se comprobó en registros del proxy.
Estas muestras tienen n=1 por condición y no certifican percentiles de producción.
Los cambios posteriores de metadatos y saludos tuvieron smoke real de los tres
caminos inmediatos y verificación dirigida; las comparaciones se conservan con
su versión y entrada, sin mezclar todos los casos en un promedio.

Ollama directo, mismo cálculo mínimo: 2B/4B/9B calientes 0,168/0,313/0,517 s.
Ocho hilos tardaron 19,462/25,856/29,454 s; cuatro hilos mantienen mejor equilibrio
de carga/prefill frente a seis. No confundir generación de dos tokens con
throughput sostenido de una respuesta normal. Retenciones de 60 s/5 min se
compararon sin esperar una caducidad de cinco minutos; el estado final muestra
2B y 4B residentes y 9B ya ausente, sin descarga forzada ni reinicio de Ollama.

Recuperación en consultas reales: 128,345 y 26,283 ms; el prefill consumió
50,311 y 58,241 s. La búsqueda temporal aislada midió 4–5 ms. Saludos, aritmética
y charla no ejecutaron recuperación (`memory_ms=0`). Las consultas RAG no cumplen
un objetivo de respuesta menor de veinte segundos; el coste principal sigue en
prefill/generación CPU. La charla caliente quedó por debajo de veinte segundos;
la fría no.

Prueba de independencia: se pausó **solo la réplica Syncthing del CT**, se ejecutó
la consulta completa por gateway y se restauró el estado en `finally`. Respondió
en 98,485 s, con citas, sin fallback de extractos y sin consultar el PC para el
vault. No se apagó Windows ni se detuvo ningún proceso suyo. La copia puede
consultarse sin transporte de sincronización; los cambios nuevos requieren que
algún dispositivo fuente vuelva a sincronizar.

Regresión final: **553 pruebas Python correctas**, 84,901 s; 30 pruebas dirigidas
posteriores, compilación Python y smoke instalado correctos. Lectores Gmail/iCloud
reales OK; WhatsApp conectado y cron conservados. No apareció un nuevo mensaje
entrante de WhatsApp durante la aceptación; su latencia posterior queda pendiente.
No existe `/etc/karen-infrastructure.json` actualmente: no se certifican HA ni
consultas Proxmox desde Karen. Para conectarlas hacen falta configuración, tokens
READ separados y CA/transporte seguro; SSH administrativo operativo no prueba eso.

Los contadores exactos de razonamiento y correlación gateway/proxy/herramientas
siguen limitados por lo que expone la versión instalada. No se inventaron
duraciones o tokens. Personalidad y voz no se regeneraron; aceptación física
de voz/Pet y recepción de rutinas siguen siendo pruebas humanas distintas.

El apagado físico de Windows y la recepción humana no se sustituyen por pruebas
de transporte, lectura local o ausencia de rutas Windows en las unidades.

Evidencia: `KNOWLEDGE_LIVE_RETRY_2026-12-05.jsonl` conserva los fallos iniciales;
`KNOWLEDGE_FINAL_2026-12-05.jsonl`, `KNOWLEDGE_ACCEPTED_2026-12-05.jsonl`,
`KNOWLEDGE_OFFLINE_2026-12-05.jsonl` y `KNOWLEDGE_FINAL_SMOKE_2026-12-05.jsonl`
contienen las verificaciones posteriores. `KNOWLEDGE_ACCEPTANCE_2026-12-05.jsonl`
conserva el fallo real de RAM. `KNOWLEDGE_DEPLOYED_2026-12-05.json` registra
unidades, hashes y residencia, sin credenciales. Respaldos privados en el servidor;
el último upgrade se guardó bajo `knowledge-20261205T063022271284Z`.

## Operación y reversión

`pair_knowledge.py` usa el share existente, el registro Obsidian y APIs locales;
requiere backup verificado antes de `--apply`. Nunca publica claves. El servicio
Syncthing y sus credenciales permanecen en el servidor, fuera de Git.

`publish_knowledge.py --vault /srv/karen-vault` revisa hashes e inactividad;
`--apply` respalda módulos/configuración y reinicia exclusivamente el proxy.
Restaura archivos si falla readiness. Conserva Ollama, gateway, cron y permisos.
No ejecutar restauraciones copiando configuraciones viejas sobre cambios posteriores.
Conservar siempre el respaldo devuelto y verificar hashes antes de revertir.

Para reproducir sin entrega: `python qa/verify_server_knowledge_live.py --index
--gateway --output RESULTADO_NUEVO.jsonl` desde runtime. `--direct` compara
los tres modelos, hilos 4/6/8 y keep-alive 60 s/5 min. Sus peticiones no compiten
deliberadamente con otra inferencia ya activa, pero clientes directos pueden
coincidir después de esa comprobación; comparar siempre condiciones observadas.

Referencias primarias: [Ollama chat y métricas](https://docs.ollama.com/api/chat),
[tipos de carpeta Syncthing](https://docs.syncthing.net/users/foldertypes.html),
[API de configuración](https://docs.syncthing.net/rest/config.html).
