# Project MINDSPACE

Primer incremento funcional, 2026-12-06. Código aditivo en `runtime/mindspace/`.
Estado de aceptación y continuación: [PROJECT_STATE.md](PROJECT_STATE.md).

Actualización: [lectura y escritura aprobada de Obsidian](OBSIDIAN_WRITE.md)
instalada en el servidor, con carpeta dedicada, Guardian y sincronización real
comprobada. Esto no implica instalar el resto del mundo Mindspace.

Se puede ejecutar un mundo persistente con tres identidades registradas, seis
habitaciones 2D, historial separado, bus acotado, Guardian independiente y acceso
administrativo desde navegador. El puente opcional de Karen hace inferencia real
por el proxy existente y conserva sus archivos originales de identidad. Es un
canal de texto limitado: no integra automáticamente su memoria operativa, voz,
herramientas ni WhatsApp. Aqua y Rebecca permanecen desconectadas; no se crean
personalidades sustitutas ni respuestas de demostración en el producto.

No está instalado en producción. No se considera terminado el núcleo solicitado
ni la experiencia visual. Alcance vigente: 2D; 3D retirado por el usuario.
Retratos originales incorporados, sin voces o autonomía habilitada. El código
clásico, Pet, perfiles originales, gateway, cron y modelos existentes se conservan.

| Documento | Uso |
| --- | --- |
| [ARCHITECTURE.md](ARCHITECTURE.md) | Componentes, protocolo y límites |
| [SECURITY.md](SECURITY.md) | Fronteras, controles comprobados y pendientes |
| [AGENT_REGISTRY.md](AGENT_REGISTRY.md) | Inventario e identidades originales |
| [PERFORMANCE.md](PERFORMANCE.md) | Mediciones reales, condiciones y límites |
| [DEPLOYMENT.md](DEPLOYMENT.md) | Ejecución, instalación pendiente, respaldo y restauración |
| [DESIGN_SYSTEM.md](DESIGN_SYSTEM.md) | Cliente 2D y dirección del futuro mundo |
| [AQUA_DESIGN.md](AQUA_DESIGN.md) | Identidad visual original y rediseño solicitado |
| [ROADMAP.md](ROADMAP.md) | Fases, criterios y siguiente incremento |
| [CHANGELOG.md](CHANGELOG.md) | Cambios verificados |

Desde `runtime/`: `python -m unittest qa.test_mindspace`.
Aceptación real CPU, con permiso SSH ya configurado:
`python qa/verify_mindspace_remote.py --output RUTA_NUEVA.jsonl`.
No descarga modelos ni instala servicios. Usa mensajes sintéticos y bases temporales.

Contratos Linux sin inferencia ni datos originales:
`python qa/verify_mindspace_remote.py --contracts-only --output RUTA_NUEVA.jsonl`.
La skill reutilizable única está en
`C:/Users/Dayve/.codex/skills/mindspace-engineering/SKILL.md`; valida con
`quick_validate.py` de skill-creator. No se duplica en los proyectos de habitantes.
