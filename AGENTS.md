# Continuidad de Karen

- Desde 2026-12-03, el usuario establece que el desarrollo de Karen se dirige
  exclusivamente a la instancia del servidor. No modificar ni instalar cambios
  en el escritorio o Pet salvo petición expresa. El repositorio local sirve como
  fuente versionada, pruebas y preparación de despliegues del servidor.

- Trabaja en este repositorio: `Duvetsillo/Karen-assitant`. Para el alcance vigente
  prioriza el asistente del servidor; `pet/` conserva la interfaz de escritorio.
- Haz commits por cambios concretos y probados, con mensajes claros, y push
  durante el trabajo. No uses commits vacíos ni alteres fechas para sumar actividad.
- El usuario pidió documentar siempre el avance en Obsidian. La bóveda actual
  está registrada en `%APPDATA%/obsidian/obsidian.json`; verifica su ruta antes
  de escribir. La colección existente es `Karen Asistant/Desktop Pet`.
- Tras cada fase, actualiza su bitácora y navegación con cambios, motivo,
  pruebas reales, commits/push, instalación, límites y siguiente tarea.
  Conserva las notas históricas y distingue evidencia de hipótesis.
- Mantén también `KAREN_PROGRESS.md` y la documentación operativa del código.
  No confundas compilar con instalar ni pruebas sintéticas con aceptación física.
- No publiques ajustes personales, perfiles, audios, bases de datos, modelos,
  credenciales ni respaldos privados en Git. Evita duplicarlos en la bitácora.

- Desde 2026-11-26, integra y publica aquí los avances: `pet/` y `runtime/`.
  `C:/karen` y su repositorio Pet separado son fuentes históricas; no son el
  destino de nuevas entregas. Mantén cambios propios de ambos árboles al integrar.
  Usa `runtime/docs/HANDOFF.md`, `CURRENT_STATE.md`, `ROADMAP.md` y KAREN_PROGRESS.md.
- Interoperabilidad desde runtime: qa/verify_core_interop.py,
  qa/verify_metadata_interop.py y qa/verify_music_interop.py localizan ../pet.
