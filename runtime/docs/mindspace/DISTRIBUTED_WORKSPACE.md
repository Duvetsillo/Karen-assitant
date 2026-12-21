# Project JARVIS · trabajo distribuido y Living Mindspace

[Estabilización del Command Center](COMMAND_CENTER_STABILIZATION.md) registra
la auditoría de la ruta normal, el ajuste acotado y sus límites.

El [piloto enfocado de Compute Fabric](COMPUTE_FABRIC_PILOT.md) midió inferencia
real en RTX, liberación de VRAM durante WRC 7 y continuidad por CPU al perder
el enlace. La activación de producción y el ciclo eléctrico físico siguen
pendientes.

[Incremento IV](PERSONAL_INTEGRATION.md) conecta el chat de PET al Core
privado, añade consulta y cancelación, e incorpora inventario Proxmox de
solo lectura. Se conserva el orden A–K y el piloto RTX queda abierto.

[Incremento III](PERSONAL_INTELLIGENCE.md) incorpora planificación adaptativa,
inventario de nodo, exportaciones sintéticas y una proyección optativa de la RTX.
La cadena adaptativa en CT101 se verificó en aislamiento. El enlace multinodo
y las pruebas físicas de Windows siguen abiertos.

El [incremento II](LIVE_AGENTS.md) amplía el plan con un ejecutor CPU
revocable, reuniones reales ensayadas en CT101 y proyecciones de actividad.
La [Sala de trabajo](WORKSPACE_DESKTOP.md) está disponible como alternativa
local al mapa V4. Las observaciones y límites siguientes documentan el
primer incremento.

## Auditoría del 20 de diciembre de 2026

- CT101, inspeccionado por SSH en modo lectura, tiene 6 vCPU, 24 GiB de RAM
  asignada y 4,8 GiB libres en la raíz. Estaban activos el asistente,
  la admisión de inferencia, Ollama, Neural, Mindspace Core y Guardian.
  El estado de `karen-data` y la restauración integral siguen abiertos.
- CT101 también ejecuta `mindspace-meeting-runner`. El código instalado
  encadena chats de residentes con una agenda fija y conserva sus turnos en
  el estado del proceso. El servicio se inventarió sin iniciarle una ronda.
  Revisar su procedencia y reconciliarlo antes de integrar reuniones persistentes.
- Windows informó RTX 2060 con 6144 MiB de VRAM. La muestra puntual mostró
  1815 MiB en uso y GPU al 0 %. El PET ya ofrece un préstamo revocable y
  acotado en loopback. La asignación remota y la liberación física bajo juego
  requieren verificación aparte.
- La fuente canónica tiene cambios locales previos de Mindspace. Este trabajo
  usa el checkout aislado de JARVIS. El código reutiliza los tres IDs del
  registro, las credenciales de operador y Guardian, y SQLite de Mindspace.
  La autoridad del proyecto queda en la instancia de Core que aloje esa base.
- V4 conserva seis salas originales con entradas al pasillo: Karen, Aqua,
  Rebecca, Mi oficina, Servidores y Reuniones. La Biblioteca es la séptima
  sala, con acceso por el paso lateral. Aqua puede usar su sala personal como
  laboratorio y Rebecca la suya para conciliación. Se conserva el pasillo y
  el mobiliario. No hay una zona común de descanso independiente.
- La navegación existente limita los cruces a entradas y evita muebles.
  La ruta de residentes, la apertura de Servidores y las reuniones visuales
  dependen de evidencia validada por el cliente. El catálogo de Biblioteca y
  Hindsight en sombra tienen contratos separados. Las posiciones de trabajo
  continuas y el estado compartido entre clientes siguen pendientes.

## Incremento de la rama de desarrollo

Core expone `GET /api/project?id=<uuid>` y `POST /api/project` en su
interfaz autenticada de operador. No requiere un modelo residente. Solo se
autorizan comandos explícitos, y Guardian registra actor, acción, decisión y
huella sin guardar el contenido en auditoría. Los nombres lógicos de los
fundadores representan quién tiene asignado el trabajo. La credencial
autentica al operador, que actúa en su nombre. Los agentes y sus modelos
carecen de acceso a esta interfaz y de permisos nuevos.

| Acción | Contrato |
| --- | --- |
| `create` | Incluye objetivo y entre 1 y 12 tareas. El coordinador elige destinatario, contexto, entregable esperado, prioridad 1–3 y presupuesto 1–300 s por tarea. Las dependencias apuntan a tareas anteriores en la misma lista, lo que impide ciclos. |
| `claim` | Registra una reserva temporal del asignado cuando todas sus dependencias están completas. La reserva tiene fecha de caducidad y admite hasta tres intentos totales. |
| `finish` | Registra un resultado acotado si el asignado presenta la reserva vigente. Un resultado tardío o de una reserva reemplazada se rechaza. |
| `cancel` | El coordinador o el asignado puede cancelar trabajos pendientes, incluidos sus descendientes. Sigue disponible bajo STOP para invalidar reservas. |

Cada operación lleva `id`, `project`, `action`, `actor` y `recipient`.
`create` lleva `objective` y `tasks`. Cada tarea lleva `id`, `agent`,
`context`, `expected`, `depends_on`, `priority` y `seconds`. Las demás
operaciones llevan `task`, y `finish` incluye `claim` y `result`.

La transacción registra el cambio y su evento ordenado conjuntamente. Un
reintento idéntico responde 200 sin añadir otro evento. Reutilizar el ID con
otro contenido o intentar una transición incompatible responde 409. Guardian
responde 403 cuando aplica STOP o suspensión, y Core devuelve 503 si Guardian
no está disponible. La lectura autenticada sigue disponible para diagnóstico.
El reinicio conserva tareas y resultados. Una reserva caducada aparece como
interrumpida o agotada. Reanudar exige una nueva orden explícita.

Las reservas registran coordinación. No prueban que un proceso esté
ejecutándose, ni pueden detener uno externo. El estado queda fuera de las
animaciones hasta que un ejecutor autenticado confirme actividad y se pruebe
la revocación. Contextos y resultados se guardan como texto en SQLite, con
acceso de operador. Mantener los datos personales y financieros reales fuera
de esta ruta hasta que tengan su almacenamiento y política de acceso propios.
Las tablas son aditivas y siguen la copia SQLite existente de Mindspace.

## Verificación del incremento

- Suite completa del runtime: 739 casos en 95,500 s, 11 omitidos y cero
  fallos. Se usó la unión local existente para los esquemas del PET.
- 64 casos Python dirigidos, 2 omitidos y cero fallos. Pruebas de Core y
  Guardian por HTTP real en loopback con SQLite temporal. Se rechazaron
  credencial incorrecta, asignación suspendida, dependencias sin resolver,
  reserva concurrente, resultado tardío y cuarto intento. STOP bloqueó
  una entrega y permitió cancelar la cadena.
- El libro financiero cifrado procesó avisos sintéticos en memoria. El
  ensayo coordinó conciliación de Rebecca, análisis de Aqua y síntesis
  de Karen mediante adaptadores de prueba deterministas. La reapertura del
  Core entre etapas recuperó el historial y la dependencia. Se verificaron
  la deduplicación y la variación de DOP 25,00. Sin modelos ni cuentas reales.
- 12 contratos Node v4 comprobaron entradas de las seis salas, Biblioteca,
  muebles, traslados y separación entre trabajo acreditado y ambiente.
  Las pruebas Node verifican lógica de movimiento. Quedan por medir FPS,
  CPU, RAM y red de la experiencia integrada con el ejecutor.
- Sonda Windows en loopback, 30 pares de alta y consulta con una tarea,
  sin inferencia: mediana de 11,22 ms por par, percentil 95 de 30,35 ms y
  cuerpo de respuesta medio de 489 bytes por consulta. CPU del proceso
  combinado 312,50 ms en 397,75 ms de reloj. Medición del contrato local,
  previa a la integración del cliente 2D.

## Secuencia del plan maestro

| Fase | Siguiente resultado verificable |
| --- | --- |
| A · Auditoría | Inventario focalizado realizado. Reconciliar revisión desplegada y repositorio para el piloto. |
| B · Estado y protocolo | Alta, consulta, transiciones y cancelación de trabajo persistente probadas. Añadir permisos por actividad y alcance de lectura antes del acceso directo por agentes. |
| C · Ejecución | Piloto de ejecutor acotado con credencial y revocación propias. Demostrar trabajo en CT101 con PC apagada y transferencia segura al caducar la reserva del PC. |
| D · Eventos compartidos | Consumir cursor duradero con reconexión y proyecciones autorizadas. Confirmar el mismo ID en PET, Mindspace y Command Center. |
| E–F · Residencia viva | Reutilizar puertas y colisiones de V4. Persistir posiciones validadas y vincular traslados y animaciones con actividad confirmada por el ejecutor. Medir render visible y oculto. |
| G · Reuniones | Reusar el puente de residentes tras reconciliar el piloto instalado. Añadir agenda, tiempo, presupuesto, documentos, decisiones y resumen persistente. La ejecución sigue independiente del movimiento. |
| H · Biblioteca | Catálogo autorizado para resultados, Obsidian y Hindsight con procedencia, confianza y vigencia. Comprobar aislamiento entre agentes y retención. |
| I · Interfaces | Solicitud desde PET, gráficos en Command Center, voz y entrega WhatsApp bajo permisos existentes. Probar cierre de la vista sin interrumpir el trabajo. |
| J · Cómputo y autonomía | Oferta RTX verificada en el piloto. Liberación física con WRC 7 y caída del enlace probadas. Pendientes streaming, apagado físico y activación persistente. Limitar autonomía a reglas acotadas. Mantener conversaciones autónomas abiertas deshabilitadas. |
| K · Aceptación | Ejecutar el escenario sintético completo entre interfaces y nodos, restablecer un entorno aislado y medir el impacto sobre juegos. Conservar pendientes de almacenamiento y recuperación. |

El incremento está preparado y probado fuera de producción. La aceptación
integral desde PET, con gráficos, voz, biblioteca y reuniones, y la
recuperación tras reinicio de CT101 siguen pendientes.
