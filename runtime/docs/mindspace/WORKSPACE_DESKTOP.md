# Sala de trabajo de Karen

Alternativa de escritorio para proyectos y actividad, basada en el esquema de
Biblioteca, Laboratorio, Oficina y Reuniones. El mapa de puestos habituales es
conceptual. Mindspace V4 conserva el recorrido de la residencia y abre desde
la navegación. El estado de inferencia y el de las tareas aparecen separados.

El acceso directo `Karen - Sala de trabajo` ejecuta Electron del checkout con
una ventana propia. Se usa el Core y Guardian existentes, en loopback, con
datos locales en `%LOCALAPPDATA%/KarenWorkspace/mindspace`. El token se limita
al proceso principal y se adjunta a solicitudes API de esa ventana. Solo se
permite navegar entre las vistas del Core. La ventana detiene únicamente el
Core local que inició cuando se cierra. No se añadió inicio automático ni
conexión a CT101 a esta vista de escritorio.

Desde `pet/`, `scripts/install-mindspace-workspace-shortcut.ps1` crea el
acceso en el escritorio de Windows sin reemplazar un acceso distinto. Para
usar la vista web bajo un Core ya iniciado, abre `/workspace` e introduce
la credencial de operador correspondiente.

El operador puede crear tareas, reservarlas, guardar resultados y cancelarlas.
El ensayo financiero reutiliza el libro sintético y registra tres entregas
persistentes. Incluye comparación por mes, gráfico y descarga de texto. La
lectura en voz alta aparece cuando existe una voz española local. La prueba
nativa verificó gráfico, descarga, navegación a V4, columna sin desbordamiento
a 445 px y persistencia tras cerrar y volver a abrir la ventana. La voz
local no estaba disponible en la ventana de prueba.

La verificación reproducible es `node pet/scripts/verify-mindspace-workspace.cjs`
desde la raíz. Usa un perfil temporal y el registro financiero de prueba.
La medición Electron después de abrir V4 informó 40 268 KiB privados del
proceso principal, 154 940 KiB del de GPU, 13 432 KiB de utilidad y 87 244 KiB
del renderizador. Estas cifras no corresponden a VRAM. No se midió impacto
en juegos. El esquema es una vista doméstica y de coordinación mientras
que la ejecución distribuida requiere sus propios permisos y pruebas.
