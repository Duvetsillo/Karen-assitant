# Arquitectura de Mindspace

## Componente operativo de notas — 2026-12-06

El gateway existente carga un plugin local de propuestas por socket Unix. El
servicio separado NoteGuardian identifica al cliente por UID del kernel, requiere
aprobación root administrativa del hash exacto y crea solo en Karen Inbox. No
usa tokens de operador en agentes o shell. La réplica Syncthing comparte esas
notas con Obsidian; el índice de lectura existente las incorpora. Este servicio
no despliega el Core general ni amplía el puente de texto de Mindspace.
Protocolo, permisos, prueba real y límites en [OBSIDIAN_WRITE.md](OBSIDIAN_WRITE.md).

## Decisión de este incremento

Añadir un paquete Python estándar al repositorio canónico. No reemplazar Karen,
reconstruir Pet o introducir otro motor de inferencia. El renderer 3D es una fase
posterior; el cliente 2D no necesita Node, compilación ni bibliotecas nuevas.

```mermaid
flowchart LR
    Browser[Navegador 2D] -->|Token de operador, loopback| Core[Mindspace Core]
    Core --> World[(SQLite del mundo)]
    Core -->|Credencial interna distinta| Guardian[Guardian determinista]
    Guardian --> Audit[(SQLite de auditoría)]
    Latch[Parada administrativa externa] --> Guardian
    Guardian --> Text[Puente de texto limitado de Karen]
    Text --> Proxy[Proxy y admisión existentes]
    Proxy --> Ollama[Ollama CPU existente]
    Registry[Registro versionado] --> Core
```

Guardian se ejecuta como servicio separado. En producción necesita usuario de SO
propio, código inmutable y datos inaccesibles al Core; hay unidades propuestas sin
instalar. Las pruebas locales ejercitan servicios HTTP reales y transportes
sintéticos. La aceptación remota usa inferencia real, dentro de un proceso de
prueba temporal; no demuestra aislamiento entre usuarios Linux.

## Contratos implementados

- Registro fijo `registry.json`, schema 1: solo Karen, Aqua y Rebecca. Identidad y
  recursos no proceden de salidas del modelo. No existe API para registrar agentes,
  cambiar permisos, modelos, herramientas o políticas.
- Core: historial por identidad, ubicación visual, exportación, trabajos con UUID
  y deduplicación exacta. Un turno activo por identidad; máximo ocho trabajos.
  Reiniciar marca trabajos incompletos como `interrupted`, sin repetir inferencia.
- Guardian: `POST /dispatch` acepta exclusivamente `id`, `agent`, `text`, `history`.
  Historial solo user/assistant, 12 mensajes y 10000 caracteres; entrada 4000.
  Reclama el UUID en SQLite antes de inferir. Un UUID reclamado nunca se ejecuta
  de nuevo, incluso si el cliente perdió el resultado. El Core conserva el resultado
  para las repeticiones HTTP idénticas.
- Adaptador: `stream(history, text, cancel)` produce texto y métricas reales.
  Destino fijo `127.0.0.1:11435`, sin redirecciones, variables de proxy o URLs
  proporcionadas por el modelo. Originales SOUL/IDENTITY se cargan desde rutas
  administrativas al iniciar. No se copian a Git. Mensajes no cambian esas rutas.
- Eventos: `POST /api/message` es un **relevo solicitado por el operador**, no una
  conversación autónoma. Guardian autoriza; el mundo registra el sobre. Actor y
  destinatario fundadores, correlación UUID, TTL máximo 300 s, hops 0–2, seis
  intervenciones por correlación y seis eventos/minuto por actor. Deduplicación
  transaccional; respuesta `recorded:true, delivered:false`. No despierta agentes.
- `POST /api/presence` solo cambia ubicación visual. No afirma investigación,
  ejecución, movimiento físico ni trabajo del agente.
- Cancelación: marca durablemente solicitudes aún no iniciadas y cancela activas.
  El adaptador cierra el socket al cancelar o alcanzar su deadline. Un resultado
  tardío no convierte un trabajo cancelado en completado.

## Persistencia y recuperación

`world.sqlite` guarda trabajos, sobres y ubicaciones. `audit.sqlite` separado guarda
decisiones, hashes y tiempos, sin texto ni secretos. Esta separación no sustituye
ACL. No se consulta ni migra memoria personal original en este incremento.
`maintenance.py` usa SQLite backup e integrity_check; restaura solamente en una
carpeta nueva y con STOP activo. No hay migraciones destructivas ni modificaciones
de esquemas anteriores. Versión de esquema futura requiere revisión explícita.

## Reutilización y límites

Reutiliza `server_inference.Admission` y, en ejecución real, el proxy desplegado:
su enrutamiento, métricas, límites y modelos permanecen bajo su política existente.
No añade una llamada LLM clasificadora. Las solicitudes directas son prioridad 0;
no existe productor de fondo. La cola local no coordina llamadas que evaden el proxy.

El token compartido HTTP de OpenClaw concede autoridad amplia según la documentación
instalada. No se entrega al Core ni se usa como credencial de un habitante. Integrar
el runtime completo exige interceptar/autorizar cada herramienta y una identidad
de servicio restringida. Las herramientas y memorias originales siguen disponibles
en Karen original; no se presentan como disponibles en Mindspace.

Pendientes del protocolo Agent Bridge: disponibilidad real del runtime original,
memoria autorizada, voz, herramientas con aprobación exacta y consumo de eventos.
Se rechazan en vez de simularlos. Aqua/Rebecca requieren adaptadores de sus runtimes
conservados, no prompts reescritos. No se implementa todavía sesión grupal ni autonomía.
