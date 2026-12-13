# Cerebro de memoria — operación y continuidad

## Estado comprobado — 2026-12-12

Acceso LAN: https://192.168.100.115:19443/brain/ con la misma clave del dashboard.
Es una vista adicional de solo lectura. La residencia pixel 2D, retratos y seis
salas actuales no fueron modificados. La memoria anterior continúa activa.
No se añadieron paquetes, modelos, servicios Docker o puertos públicos.

La silueta cerebral es una disposición gráfica determinista, no una anatomía real.
Cada punto representa una unidad existente; cada línea procede del grafo guardado
por Hindsight. Las conexiones pueden ser semánticas o temporales: no prueban una
relación causal ni convierten una nota en un hecho verificado. Máximo visible:
160 unidades y 600 aristas; las cifras superiores muestran el total del banco.
Buscar añade hasta ocho resultados fuera de esa muestra. El panel permite abrir
texto y procedencia bajo demanda. Fechas se presentan en la zona del navegador.

Obsidian contiene 542 documentos, 2586 unidades y 64933 relaciones guardadas.
Karen contiene cinco unidades de una fuente; Aqua, Rebecca y compartida están
vacíos. No se crean neuronas, recuerdos, reuniones o tareas ficticias para llenarlos.
La ingesta anterior conserva sus exclusiones y referencias a adjuntos originales.

## Actividad y rendimiento

Los pulsos nacen de lecturas/recuperaciones reales observadas por este gateway.
El contorno tiene un brillo ambiental identificado como tal. El botón permite
pausarlo; movimiento reducido detiene efectos. Un fallo de conexión detiene pulsos
y ambiente, sin inferencia adicional. La vista no observa todos los procesos de
los agentes ni afirma que estén pensando. Los eventos visibles son un buffer
volátil de 64 entradas, no el historial completo; reiniciar gateway lo vacía.
La auditoría existente sigue fuera del control de los agentes y no guarda consultas.

Canvas 2D local, capa estática y capa animada a máximo 30fps, escala de píxeles
limitada a1,5. Grafo en caché30s, eventos cada5s y estadísticas cada30s. Pestaña
oculta suspende animaciones y sondeos. No recarga el grafo en cada latido.
La búsqueda usa embeddings/reranking locales y recall low, máximo512 tokens;
rechaza bancos con análisis temporal generativo habilitado. No invoca reflect.

Medición HTTPS con CA validada: Obsidian/grafo511ms en la primera carga;
otros bancos36–54ms; detalle31ms; búsqueda319ms con tres resultados y procedencia.
Son muestras de esta LAN, no una promesa de latencia. Gateway16,43MiB/128MiB;
Hindsight1,248GiB/2,25GiB; PostgreSQL186,5–186,8MiB/512MiB;
Caddy11,46MiB/96MiB en las primeras tres muestras. CPU gateway0,01%,
Hindsight0,47–0,53%; PostgreSQL tuvo una muestra11,11%. No son picos de carga.
Evidencia agregada, sin notas: [neural-observatory-20261212.json](evidence/neural-observatory-20261212.json).

## Límite de seguridad y MCP

APIs /brain/api/overview, status, events y memory: GET autenticado.
/brain/api/search: POST con exactamente bank y query. Validación de banco,
UUID, tamaño, procedencia acotada y rechazo de consultas con posibles secretos.
Sin SQL libre, escritura, exportación del vault o credenciales en archivos web.
Clave solo en memoria de la pestaña; cerrar sesión borra detalles/resultados.
CSP restringida, sin dependencias web remotas. Banco y selección se limpian antes
de consultar otra fuente para no presentar datos anteriores como actuales.

/mcp/memory es un puente JSON MCP stateless de solo lectura; el MCP nativo
permanece deshabilitado. Una herramienta recall_memory, con banco explícito y
query limitada. No retain, reflect, escritura, herramientas administrativas o
ampliación de permisos. Protocolos2025-03-26/2025-06-18/2025-11-25; initialize,
notifications/initialized, ping, tools/list y tools/call. GET devuelve405:
no ofrece SSE. Origin no permitido403. No reemplaza una implementación OAuth.

Registro privado gateway-keys.json: mcp_clients, cada entrada con token dedicado,
banks explícitos y expires epoch. No reutilizar la clave del dashboard, upstream
ni clientes con escritura para un consumidor MCP. Toda conexión debe contar con
un alcance revisado; enviar notas a un cliente cloud implica una decisión separada.
Prueba real con clave efímera SOLO shared: initialize, listado, recall vacío real,
rechazo de Obsidian, rechazo fuera del puente y revocación final comprobados.
No hay clientes registrados (mcp_clients={}); Codex no fue configurado.
No se entregaron datos personales a servicios externos.

## Repetir comprobaciones

Desde runtime, usando el Python existente:

```powershell
python -m unittest qa.test_hindsight_brain qa.test_hindsight_memory qa.test_hindsight_migration
node --test qa/test_brain_layout.mjs
```

Resultado17 contratos Python y2 de geometría correctos. No precisan modelos.
Desde la raíz del repositorio, con Playwright ya instalado en pet:

```powershell
$env:HINDSIGHT_DASHBOARD_KEY_FILE = (Resolve-Path .private/hindsight-access/dashboard.key).Path
node runtime/qa/verify_brain_live.cjs
```

Solo lectura de datos autorizados. Verifica escritorio1440x1000 y móvil390x844:
login,542 documentos, detalle por teclado/tacto, tres resultados reales, banco
vacío, ausencia de desbordamiento y errores JS, pausa ambiental, movimiento
reducido, desconexión simulada mediante interceptación local y limpieza al salir.
No exporta notas ni screenshots. No se probó un iPhone físico. La caída completa
del servidor no fue provocada; el caso offline del navegador usa respuesta503 local.

## Despliegue aplicado y reversión

Nodo de servicios, CT101192.168.100.115, /opt/karen-hindsight. Se copiaron brain.py,
mcp_readonly.py, gateway.py y brain_web; Caddy añade rutas /brain* y /mcp/memory.
El registro privado añade brain_key a partir de la clave del dashboard existente.
Se reiniciaron únicamente gateway y web; PostgreSQL/Hindsight y el nodo Karen
no se reiniciaron ni cambiaron. Las fuentes previas coincidían con Git antes de
copiar. La release final está cotejada por SHA256 en brain-release.json privado.

Respaldo previo raíz, modo0700:
/opt/karen-hindsight/backups/brain-20261213T014054Z (fecha UTC).
Incluye gateway.py, Caddyfile y gateway-keys.json anteriores. Para retirar esta
intervención, confirmar primero que esos tres archivos no tienen cambios nuevos,
restaurarlos con shutil.copy2, devolver gateway-keys.json a propietario1000:1000
y modo0600 y reiniciar solo gateway/web con docker compose restart gateway web.
No restaurar configuraciones antiguas sobre cambios posteriores. Los módulos
aditivos pueden quedar inactivos en disco; no borrar bases, bancos o vault.
Volver al dashboard original simplemente abriendo / no modifica nada.

## Pendientes reales

- Conectar clientes MCP concretos solo después de revisar banco, destinatario y duración.
- Backup cifrado independiente del SSD, corpus temporal/contradicciones y comparaciónAB
  de la memoria siguen pendientes del despliegue anterior.
- No hay sincronización continua nueva ni extracción masiva Qwen de Obsidian.
- Integración del observatorio dentro de la residencia y navegación completa del
  grafo son propuestas futuras; no se alteraron tus cambios locales para incluirlas.
- Sin push. La documentación y las pruebas permiten retomar sin repetir la ingesta.
