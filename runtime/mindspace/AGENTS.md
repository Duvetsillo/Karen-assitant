# Desarrollo de Mindspace

- Fuente de estado: `../docs/mindspace/PROJECT_STATE.md`. Leer solo documentos
  afectados y recuperar Git/Obsidian conforme al AGENTS del repositorio.
- Mantener paquete aditivo; no reemplazar fuentes, datos o funciones de Karen,
  Aqua o Rebecca. No introducir otros habitantes sin autorización administrativa.
- Guardian es determinista y separado. Ninguna salida del modelo concede permisos,
  modifica identidad, políticas, recursos, destinos o credenciales. No añadir shell,
  bypass del proxy o token OpenClaw compartido al puente de habitantes.
- Alcance vigente: residencia 2D, sin motores 3D. Autonomía, herramientas y voces
  pendientes no deben simularse. Una ubicación
  o animación ambiental nunca acredita trabajo. Mantener cliente 2D independiente.
- Pruebas: `python -m unittest qa.test_mindspace` desde runtime. Bases y voces de
  prueba temporales. Aceptación remota `qa/verify_mindspace_remote.py` no instala,
  descarga modelos ni envía mensajes. No usar bases originales para pruebas.
- Antes de intervención, aprobar aislamiento y autorización exacta por herramienta.
  Nuevas credenciales, destinos o despliegues necesitan alcance autorizado vigente.
- Documentar pruebas reales/sintéticas/aceptación física por separado, actualizar
  PROJECT_STATE y publicar solo archivos revisados del incremento.
