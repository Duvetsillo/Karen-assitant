# PROJECT MINDSPACE — punto de continuación

Fecha: 2026-12-06. Repositorio canónico: `Karen-assitant`, paquete `runtime/mindspace`.
Estado: **incremento funcional en desarrollo; fases completas no aceptadas**.
No instalado en producción. No reemplaza Karen, Aqua, Rebecca, Pet o sus memorias.

## Implementado y comprobado

Incremento de continuación — Obsidian: el usuario solicita lectura y escritura
desde el servidor. `mindspace/notes.py` prepara creación exclusiva de Markdown en
un directorio dedicado mediante descriptor Linux; UUID como nombre, sin rutas
arbitrarias, sobrescritura o seguimiento de enlaces. Reutiliza el filtro de secretos
de server_knowledge. No está expuesto como herramienta ni desplegado. Un fallo E/S
puede dejar un archivo parcial que exige inspección, nunca reintento automático.
29 contratos Linux correctos; Windows 27 correctos y dos pruebas Linux omitidas.
Evidencia: `../MINDSPACE_NOTES_LINUX_2026-12-06.jsonl`.

Prioridad nueva: completar vínculo de escritura Obsidian y verificar sincronización
de una carpeta dedicada. La réplica actual Receive Only continúa sin cambios.
No se considera escritura disponible en el vault por pasar pruebas temporales.
Faltan autorización exacta por nota en Guardian, ACL y prueba real servidor/Obsidian.

- Registro versionado con IDs estables de tres fundadores y seis habitaciones.
- Estado SQLite, historial separado, idempotencia, recuperación sin replay y
  ubicaciones visuales persistentes. Backup/restauración aislada verificable.
- Guardian determinista separado, texto limitado, denegación de herramientas,
  auditoría, presupuestos, cancelación y parada externa persistente. Bus validado
  y auditado de relevo del operador; no simula entrega ni autonomía.
- Cliente 2D autenticado en loopback, móvil, historial/exportación y controles de
  parada. Navegación visual no implica trabajo real. Sin dependencias nuevas.
- Puente opcional Karen: inferencia real en CT101 vía proxy y archivos de identidad
  existentes. Es **parcial**: no memoria operativa, voz, herramientas o canales.

## Integraciones y fases pendientes

Aqua localizada en NEW AI, sin runtime servidor integrado. Rebecca vigente en
Documents/ChatGPT/Rebecca (`74677e9`), distinta del traspaso antiguo. Ambas aparecen
desconectadas y conservan sus fuentes. No se crean prompts sustitutos ni agentes
adicionales. Memoria personal/colectiva, Obsidian en Mindspace, grupos, herramientas
con aprobación exacta, Resource Manager, 3D/avatares/Aqua 2.0, voz, scheduler y
autonomía están pendientes. No hay credenciales de intervención o cron nuevo.

## Evidencia

- Línea base inicial: 103 pruebas de servidor OK. Cierre final: **580 pruebas
  completas OK en 88,068 s**, incluidas 27 de Mindspace. Linux: las mismas 27
  correctas en bases temporales y systemd-analyze verify de ambas unidades exit 0.
  Esto valida contratos/sintaxis, no ACL efectivas o instalación.
- Inferencia real: Ollama 56,097 s (TTFT 49,099 s); Mindspace HTTP/Guardian/proxy
  46,764 s (TTFT 38,438 s; 5,179 tokens/s), segunda muestra caliente. No demuestra
  mejora. Gateway embedded aislado exacto OK 5,664 s. JSONL y límites en PERFORMANCE.
- Historial/parada persistidos en aceptación; cuatro PID originales conservados;
  sin descarga, instalación o envío WhatsApp. PC físicamente apagado no verificado.
- Chromium escritorio 1440×960 y emulación móvil 390×844: acceso, error de clave,
  seis habitaciones/tres habitantes, ubicación guardada, offline bloqueado,
  foco, parada, exportación y salida sin errores JS/overflow. No es Safari físico.
- Revalidación del transporte final: Ollama 49,992 s (TTFT 37,582 s), Mindspace
  47,450 s (TTFT 38,736 s; 5,190 tokens/s), embedded exacto 4,284 s. Sin mejora
  comparable declarada. Fuentes/condiciones completas en PERFORMANCE y JSONL.
- Chat y cancelación del navegador comprobados con **transporte sintético de QA**;
  HTML malicioso se muestra como texto. La inferencia remota anterior sí es real.
- Una única skill global `mindspace-engineering` creada y validada con el validador
  instalado de skill-creator. Ruta `C:/Users/Dayve/.codex/skills/mindspace-engineering`;
  sin copias de la skill en otros repositorios ni promesa de recarga en esta sesión.

## Decisiones y riesgos vigentes

OpenClaw HTTP con token compartido concede autoridad de operador: no usarlo como
puente entre habitantes sin nueva restricción real de herramientas. Reutilizar
proxy/admisión, no modelo/clasificador adicional. Prioridad directa 0, cero fondo.
Credenciales y archivos originales fuera de Git. Arrancar con credenciales iguales
de operador/interna o interna/inferencia está bloqueado y probado. Guardian y Core requieren usuarios
distintos/ACL para producción; unidades propuestas todavía no instaladas ni
aceptadas. Un LXC no constituye por sí solo frontera suficiente.

CT101 tiene 6 vCPU actuales, 24 GiB RAM y unos 5,2 GiB libres. Rootfs SSD inspeccionado;
movies averiado excluido de memorias/backups. No hacer cambios de infraestructura
o usar GPU Windows por inferencia del roadmap.

## Siguiente acción y bloqueos reales

Continuar por adaptadores server-only de Aqua/Rebecca e interceptación individual
de herramientas/memoria de Karen, con bases temporales y perfiles originales.
Verificar aislamiento y paridad antes de producción. Falta aceptación física,
medición WhatsApp comparable y recursos 3D/imagen Aqua 2.0 no adjunta aquí.
Ningún bloqueo requiere sustituir una inteligencia por una personalidad inventada.

Primer commit funcional publicado: `45832d0`. El cierre añade credenciales separadas,
validación Linux y documentación; consultar Git para su hash final.
Checkpoint anterior local: `backup/mindspace-20261206`, documentos/diff ajeno en
`.private/mindspace-baseline-20261206`. Conservar `install_inference.py` y JSONL
ajenos. Leer este archivo, estado/diff y documentos específicos al reanudar;
no repetir el inventario completo.
