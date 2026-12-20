# JARVIS II · ejecución observable y revocable

## Arquitectura comprobada

```mermaid
flowchart LR
    W[Sala de trabajo] --> C[Mindspace Core]
    M[Mindspace V4] --> C
    C --> S[(Proyectos, reuniones y reservas en SQLite)]
    C --> E[Ejecutor optativo en Core]
    E --> G[Guardian autenticado]
    G --> R[Proxy de residentes existente]
    R --> O[Ollama CT101]
    C --> N[Neural con credencial de solo lectura]
    N --> D[Command Center]
```

El ejecutor sigue en la autoridad de Core. Actívalo con `--executor-node`
solo en el entorno autorizado que se vaya a verificar. Conserva una
inscripción local y un pulso de ocho segundos de vigencia. La cola y
los intentos sobreviven a un reinicio. Su ejecución de una solicitud por vez
usa el puente autenticado de Guardian y las identidades registradas de los
residentes. Las reservas de tarea tienen un límite total, no se prorrogan
por un pulso. Una pérdida del proceso permite retomar una reserva caducada.
Los fallos confirmados devuelven el intento y tienen ocho segundos de espera
antes de un nuevo intento. Los resultados tardíos quedan fuera del proyecto.

El operador decide qué tareas y resultados de dependencias se presentan a
los residentes mediante `POST /api/execution`. Guardian verifica cada
transición y el canal de texto mantiene su política sin herramientas. Para
revocar el nodo, `POST /api/execution/revoke` con la credencial de operador
conserva el bloqueo tras reinicio y solicita la cancelación en Guardian.
El STOP existente bloquea a los residentes. El ejecutor viene desactivado
de fábrica, también en la Sala de trabajo del escritorio.

La proyección espacial exige que el ID de la reserva coincida con el
despacho vivo de Guardian. V4 muestra contexto, proyecto y nodo. Karen puede
usar la Biblioteca, Aqua su laboratorio y Rebecca su oficina. Para las
reuniones se muestra únicamente el turno confirmado en la sala y el
desplazamiento usa el mapa existente. Los bloques conceptuales de la
Sala de trabajo no presentan una actividad simulada como una actividad viva.

Las reuniones persistentes definen un objetivo, de dos a tres participantes,
una agenda y entre 30 y 600 segundos desde la primera reserva. El proxy
residente admite hasta 256 tokens por turno y el protocolo de reuniones limita
cada participante a un intento. Las tareas encadenan las entregas previas,
sin conversación abierta. Una propuesta del modelo no constituye un acta.
El coordinador registra un resumen, decisiones y acciones mediante el
operador cuando las entregas están completas. El acta queda en SQLite.

La Biblioteca muestra entregas completadas con la credencial de operador
y etiqueta el ensayo financiero. Las bases originales y el índice de
Obsidian conservan sus ámbitos. Hindsight no recibe nuevas memorias.

Command Center puede recibir cantidades y atribución de agente/nodo
mediante el SSE de Neural. Core exige `--observer-token-file` y Neural el
mismo material de lectura mediante `KAREN_EXECUTION_OBSERVER_FILE` y,
si se configura otro puerto, `KAREN_EXECUTION_OBSERVER_PORT`. Es una
credencial distinta de la de operador y la de Guardian. El endpoint solo
entrega conteos, estado y recursos lógicos, sin cuerpos, resultados, títulos
ni identificadores de proyectos o tareas. El enlace se limita a loopback y
se retira cuando falla la lectura. El LAN SSE existente sigue sin permisos
de consulta de proyectos. PET y WhatsApp no consumen aún este protocolo.

## Evidencia real del 20 de diciembre

- CT101 respondió con Core, Guardian, OpenClaw, Neural, proxy residente y
  Ollama operativos. La sonda fija obtuvo 6 vCPU visibles, 24,0 GiB de RAM
  y 4,73 GiB libres en raíz. Consultas de solo lectura, sin instalar código
  ni reiniciar servicios.
- La revisión técnica terminó cuatro trabajos con el modelo residente
  Qwen 3.5 4B en CPU, en 76,486 s. Karen coordinó y sintetizó, Aqua evaluó
  la capacidad y Rebecca documentó. Cada despacho se observó en el Core
  temporal. Duraciones por trabajo 22,498 s, 8,737 s, 15,536 s y 25,327 s.
  El primer ensayo, con entregables más extensos, agotó los intentos de
  Aqua y preservó la entrega de Karen. El segundo acotó los entregables.
- Una reunión real de Rebecca, Aqua y Karen sobre esa evidencia finalizó
  en 53,236 s por el mismo proxy. Turnos confirmados de 13,599 s, 12,086 s
  y 25,368 s. El operador de prueba registró el acta en el Core temporal.
  El nodo se revocó tras cada ensayo, los PID de servicio se conservaron
  y las bases temporales se cerraron.
- Windows reportó RTX 2060 con 6 144 MiB. El worker autenticado en loopback
  rechazó una carga bajo detección de pantalla completa. La muestra tenía
  5 210 MiB de VRAM libre, 0 % GPU y cero trabajos asignados. No se inició
  inferencia RTX ni se comprobó liberación real de VRAM.
- Electron verificó el acceso local, el ensayo financiero con reapertura,
  el gráfico, descarga y regreso a V4. El modo escritorio usa los datos
  locales y mantiene el acceso previo a Mindspace.
- Los contratos prueban la proyección V4, ruta a la Biblioteca sin cruzar
  muebles, suspensión, revocación, rechazo de credenciales del observador y
  lectura del archivo de resultados para el operador. Esa proyección y
  Command Center no están instalados en CT101.
- Suite completa de 744 casos Python, 11 omitidos, cero fallos en 96,516 s.
  Trece contratos Node de V4 aprobados. En Edge, Command Center renderizó la
  atribución Aqua/CT101 y conteos de un SSE de prueba.

Las sondas de hardware en CT101 fueron ejecutadas por el verificador con
operaciones fijas. Los residentes analizaron esa evidencia a través de
inferencia real. No se autorizó a los modelos ejecutar comandos ni consultar
integraciones personales. El ensayo heterogéneo queda pendiente.

Repetición de los ensayos aislados autorizados desde `runtime/`:

```powershell
python qa/verify_executor_ct101.py
python qa/verify_executor_ct101.py --meeting
```

## Preparación de los enlaces pendientes

| Área | Evidencia actual y siguiente prueba |
| --- | --- |
| Windows y Compute Fabric | El worker de PET ya ofrece Win32 de actividad y juegos, Sunshine/Moonlight, RAM y datos NVIDIA. El perfil probado de extremo a extremo es servidor CPU. Para BALANCED e IDLE BOOST, primero autorizar el transporte privado y su alcance de datos. GAMING debe impedir cesiones cuando el worker detecta uso y observar VRAM física. MANUAL requiere consentimiento por trabajo. Probar caída y recuperación del PC tras vincular ejecución, sin alterar los procesos del usuario. |
| Ambient Intelligence | Proxmox se inventarió por SSH, sin escrituras. Home Assistant conserva su integración y ámbitos existentes. El código Windows incluye nombre de proceso y actividad local. UniFi, NAS, Apple, Alexa y Fire TV quedan sin sondeo en esta fase. Para cada fuente, registrar identidad de dispositivo, procedencia y alcance comprobado antes de añadir controles. |
| Financial Intelligence | El lector Gmail y el parser sintético cifrado permanecen separados. Reusar deduplicación por referencia y revisión de contradicciones. Validar remitentes, cuenta, período, cobertura y custodia antes de usar datos bancarios. Prever exportadores XLSX/PDF además de CSV/Markdown, preservando decimales y moneda por separado. |
| Voz | El PET conserva su canal, detección e interrupciones documentados. La Sala de trabajo permite lectura con voz de sistema local si existe. La prueba del escritorio no dispuso de una voz española local. La aceptación de voz de Karen y entrega contextual conjunta con PET/WhatsApp requiere prueba física y autorización del destino. |
| Recuperación | Mantener `karen-data` y respaldo integral abiertos. El ensayo de Core temporal no demuestra reinicio del servidor físico, restauración completa ni continuidad con PC apagada. |
