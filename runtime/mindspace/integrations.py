"""Capability catalogue. Repository evidence and a live connection are separate fields."""

# Evidence is dated in the operational notes. A client must query a trusted
# endpoint before upgrading any catalogue row to operational.
CATALOGUE = (
    ('gmail', 'Gmail', 'servidor', 'lector_existente', 'Lectura de mensajes', 'Sin nuevos permisos ni informe bancario'),
    ('icloud', 'iCloud Calendar', 'servidor', 'lector_existente', 'Lectura de agenda', 'Escritura mediante aprobación separada'),
    ('whatsapp', 'WhatsApp', 'openclaw', 'canal_existente', 'Conversación y resúmenes', 'Continuidad de proyectos pendiente'),
    ('obsidian', 'Obsidian', 'mindspace', 'lector_existente', 'Consulta del índice autorizado', 'Ámbitos del índice original'),
    ('browser', 'Navegador', 'servidor y PC', 'lector_existente', 'Contexto autorizado', 'Sin automatización web general'),
    ('contacts', 'Contactos', 'pendiente', 'sin_enlace', '—', 'Sin fuente de Karen configurada aquí'),
    ('reminders', 'Recordatorios', 'pendiente', 'sin_enlace', '—', 'Separados de los trabajos persistentes'),
    ('spotify', 'Spotify', 'pet', 'adaptador_existente', 'Presencia multimedia Windows', 'Cuenta y catálogo sin verificación'),
    ('purchases', 'Compras', 'pendiente', 'sin_enlace', '—', 'Pendiente un alcance de lectura'),
    ('couriers', 'Couriers', 'pendiente', 'sin_enlace', '—', 'Pendiente un alcance de lectura'),
    ('university', 'Universidad', 'pendiente', 'sin_enlace', '—', 'Pendiente una fuente autorizada'),
    ('windows', 'Windows y videojuegos', 'windows', 'adaptador_existente', 'Actividad local y admisión RTX', 'Sin préstamo multinodo verificado'),
    ('proxmox', 'Proxmox', 'runtime', 'lector_existente', 'Inventario de solo lectura', 'Lectura por SSH comprobada en el ensayo'),
    ('github', 'GitHub', 'desarrollo', 'sin_enlace', '—', 'El remoto Git no concede acceso al agente'),
    ('home-assistant', 'Home Assistant', 'runtime', 'adaptador_existente', 'Consulta según ámbitos configurados', 'Sin descubrimiento en este ensayo'),
    ('hindsight', 'Hindsight', 'servidor', 'lector_existente', 'Consulta aislada existente', 'Sin promoción de memorias nuevas'),
    ('devices', 'UniFi, NAS, Alexa, Fire TV, Apple y Bluetooth', 'pendiente', 'sin_enlace', 'Inventario declarativo',
     'Cada fuente necesita autorización antes del descubrimiento por red'),
)


def catalogue():
    keys = ('id', 'name', 'scope', 'evidence', 'capability', 'limit')
    return [{**dict(zip(keys, item, strict=True)), 'live': 'unverified'} for item in CATALOGUE]
