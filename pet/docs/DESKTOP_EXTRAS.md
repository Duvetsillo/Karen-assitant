# Opciones de escritorio para aprobación

Cada opción tiene su aprobación y aceptación por separado. El perfil
temporal funciona sin estas opciones.

| Opción | Alcance inicial | Aceptación |
| --- | --- | --- |
| Inbox por voz o atajo | El Pet prepara un borrador volátil con texto y destino visible. NoteGuardian presenta la autorización del usuario por documento. El Core comprueba de nuevo la autorización y crea una nota nueva en Karen Inbox. | Cancelar deja cero archivos. Una aprobación crea una nota nueva, incluso con título repetido. La ruta, el contenido y la autorización se prueban con un vault temporal. La creación real espera al desbloqueo de almacenamiento. |
| Resumen de sesión | Comando explícito que resume commits del proyecto desde el inicio de sesión y enlaza informes de Codex que el usuario ya haya seleccionado. El paso siguiente se toma de la tarea pendiente documentada. | Identifica rama, hashes y procedencia. Si faltan informes o una tarea, refleja esa ausencia. Funciona con datos Git y documentos de prueba. |
| Contexto de aplicación | El usuario elige ejecutables autorizados. Un atajo explícito obtiene el nombre de la aplicación en primer plano. El permiso es revocable y los datos viven en memoria durante la interacción. | Una app excluida entrega cero contexto. Revocar invalida la observación activa. Probar con nombres de procesos sintéticos y dos aplicaciones de Windows. |
| Alertas | Contrato de servidor para salud, espacio y disponibilidad en homelab, avisos del NHC y sismos de USGS. Campos mínimos: identificador de fuente, hora, vigencia, zona, severidad, enlace y deduplicador. | Inyección de avisos repetidos, caducados, actualizados y retirados en un transporte simulado. Cooldown por fuente y severidad. El escritorio solo muestra alertas recibidas del Core autorizado. |
| Recomendaciones | Desactivadas inicialmente. Una sugerencia breve de una fuente autorizada, con procedencia, razón verificable y acción opcional. Corregir o descartar se limita a esa regla y esa fuente. | Una fuente revocada deja de originar sugerencias. No se infieren estados personales. Se verifican la deduplicación, el silencio tras descartar y las etiquetas de procedencia. |

La vista previa del Inbox y los demás datos recibidos carecen de autoridad
para aprobar herramientas. Las opciones que escriban requieren que siga
vigente el permiso en el momento de la operación.
