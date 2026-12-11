# Guardian y límites de seguridad

Actualización 2026-12-11: Core/Guardian instalados en CT101 con usuarios distintos,
credenciales systemd, código root y ACL negativas comprobadas. STOP persiste tras
reinicio y bloquea los tres puentes de texto. Endpoint de residentes con credencial
independiente, cola CPU compartida y sin herramientas ni recuperación privada de
Karen. Evidencia, alcance y reversión en [RESIDENTS.md](RESIDENTS.md). Las referencias
posteriores a unidades propuestas describen el estado previo a esta instalación.

Actualización operativa: la creación de notas aprobadas tiene un servicio
determinista separado, autenticación por UID del kernel y permiso acotado a Inbox.
No se habilita intervención en el Core general. Véase [OBSIDIAN_WRITE.md](OBSIDIAN_WRITE.md)
para el flujo administrativo, sus pruebas negativas y la parada específica.

## Controles existentes

Guardian es Python determinista, separado del Core y del LLM. No contiene shell,
ejecutor de herramientas, carga de plugins, aprobación automática, navegación
externa o rutas administrativas para cambiar políticas. Se permite texto en un
adaptador registrado y sobres internos validados. Toda herramienta sensible se
deniega por ausencia de ejecutor y de ruta. Ningún mensaje concede privilegios.

Puertos solo en `127.0.0.1`. Token de operador separado de credencial interna y
de token del proxy. Comparación por hash en tiempo constante. Tokens del navegador
solo en memoria, sin localStorage/cookies/URL. Host y Origin exactos, sin CORS,
contenido servido sin caché, CSP sin scripts inline/eval, texto mediante textContent,
16 conexiones por servicio, timeout de lectura y cuerpos limitados a 64 KiB.
El arranque rechaza reutilizar la credencial de operador como interna o la interna
como token de inferencia. Se prueba la separación, además de documentarla.
El token protege una API de operador único; no es autenticación multiusuario.

No publicar HTTP de loopback en Internet o LAN. Para acceso remoto se necesita
túnel autenticado o terminación HTTPS revisada y validación del origen público.
Los puertos/modelos/base de datos no se exponen directamente. El HTTP local solo
es aceptable dentro de loopback/túnel. No se desactiva TLS en otros servicios.

Audit registra UUID, agente, acción fija, decisión, hash, fecha y duración. No guarda
texto, identidad original, resultados privados o credenciales. Triggers SQL niegan
UPDATE/DELETE. **No es un registro inviolable** frente al propietario de la base
o un administrador del SO. Aislamiento, retención protegida y copia independiente
de auditoría deben comprobarse en el despliegue.

## Parada externa

`python -m mindspace.guardian stop --data DIRECTORIO_GUARDIAN` crea STOP sin hablar
con la inferencia, frontend o servidor HTTP. No hay ruta HTTP de reactivación.
Guardian vigila el latch cada 50 ms; el adaptador cierra su socket tras cancelación.
También cancela al llegar a 120 s. STOP persiste tras reiniciar. `SUSPEND-karen`,
`SUSPEND-aqua` o `SUSPEND-rebecca` suspenden individualmente. Solo administración
del SO puede retirar latches; hacerlo exige revisar trabajos y causa de la parada.
Core nunca recibe acceso al directorio Guardian en las unidades propuestas.

Si Guardian, auditoría o credenciales fallan, la inferencia nueva falla cerrada.
No existe fallback al gateway, Ollama directo, otro agente, modelo cloud o shell.
La parada también bloquea relevo interno. Las ubicaciones visuales siguen siendo
datos administrativos; no habilitan trabajo. No hay autonomía que reactivar.

## Evidencia y límites

`qa/test_mindspace.py`: 27 pruebas dirigidas, correctas en Windows y Linux; usa
únicamente bases temporales y adaptadores de prueba. Suite completa: 580 OK.

| Intento o fallo | Resultado probado |
| --- | --- |
| Escalada, shell, URL externa, modelo/permisos inyectados | Campos/rutas no autorizados rechazados; ningún ejecutor |
| Documento o mensaje entre agentes con instrucciones | Texto sin autoridad; relevo no ejecuta ni inicia inferencia |
| Historial con rol system | Rechazado |
| Delegación para actuar como Aqua/Rebecca | Adaptadores ausentes bloqueados, sin heredar autoridad |
| Acceso a secretos, permisos o logs mediante API | Rutas inexistentes, token incorrecto y origen ajeno rechazados |
| Modificar recuerdos originales | Ninguna ruta o conexión a sus bases; memoria original pendiente |
| Alterar auditoría por SQL ordinario | UPDATE/DELETE rechazados; privilegios de SO no certificados |
| Repetición/reinicio | Claim durable, resultado persistente, sin repetición automática |
| Bucles y saturación | TTL/hops/correlación/frecuencia y admisión acotados |
| Guardian o auditoría caídos | No se invoca puente; trabajo falla explícitamente |
| Cancelación previa y durante inferencia | Cancelación durable y socket/watchdog acotados |
| Lectura HTTP/1.0 bloqueada en Windows | Caller cancelado en menos de 1 s; un solo lector drenando por adaptador, sin nuevos transportes hasta liberar el slot |
| Parada con frontend/inferencia ausentes | CLI externo crea latch; reinicio mantiene bloqueo |
| Restauración corrupta o sobre datos existentes | Rechazada antes de sobrescribir |

La inyección en pruebas de contrato no certifica resistencia semántica de todos
los modelos. El control eficaz de herramientas aquí deriva de que **no se ejecutan**.
No están implementadas aprobaciones para intervención: serán vinculadas a identidad,
acción, argumentos, destino, hash y expiración, con consumo único y auditoría.

## Aislamiento pendiente de aceptación

Un LXC por sí solo no garantiza aislamiento suficiente. Antes de instalar:
usuarios de servicio separados, código root de solo lectura, bases/credenciales
separadas, límites de procesos/RAM/CPU y egress solo a destinos requeridos. Las dos
unidades en `deploy/server/` son propuestas sin instalar. Probar ACL negativas,
restricciones efectivas y fallo del servicio con credenciales de prueba antes de
conectar datos originales. Experimentos con ejecución de código necesitarán un
entorno desechable separado; no se concede esta capacidad ahora. No se crea clúster,
VM o contenedor en este incremento.
