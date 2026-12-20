# Evolución del servidor Karen

## Contratos de arquitectura

```mermaid
flowchart LR
    Canal[WhatsApp] --> Gateway[OpenClaw]
    Gateway --> Lectores[Lectores deterministas]
    Gateway --> Proxy[Proxy de inferencia existente]
    Proxy --> Ollama[Ollama CPU en CT101]
    Proxy -. aceleración autorizada y opcional .-> PC[PC]
    Lectores --> Datos[Gmail, iCloud, SQLite y réplica de Obsidian]
    Gateway --> Guardian[Guardian]
    Guardian --> Residentes[Aqua y Rebecca]
    Guardian --> Mundo[Mindspace]
```

OpenClaw conserva canales, herramientas y scheduler. El proxy existente
admite peticiones LLM y administra recursos. Guardian gobierna acciones con
políticas deterministas. Los adaptadores consultan fuentes bajo su alcance
vigente. Cada fuente externa se procesa como datos. Se conserva
`America/Santo_Domingo` como zona de la aplicación.

## Escritorio y Compute Fabric

[Project JARVIS](../../pet/docs/PROJECT_JARVIS.md) es una línea activa de
trabajo reversible en paralelo con el plan del servidor. Primero inventario
y protocolo de cómputo; después un piloto efímero y aislado. El servidor
conserva el control de tareas y el retorno por CPU. El operador pospuso el
montaje de karen-data y el backup integral. Ambos siguen pendientes y
bloquean migraciones o persistencia nueva en producción.

## Centro de mando y finanzas

El [plan de Centro de mando y finanzas](COMMAND_CENTER_FINANCE.md) incorpora
una vista alternativa del observador y un registro financiero de pruebas aisladas. Los dos reutilizan servicios existentes según su alcance.
Los datos financieros reales requieren autorización de fuente y período,
controles Guardian y recuperación independiente. La capa de escritorio,
Compute Fabric y las fases del servidor continúan en paralelo.

## Fases y criterio de salida

| Fase | Incremento y criterio |
| --- | --- |
| 0. Auditoría | [Inventario, bloqueos y línea base](SERVER_AUDIT_2026-12-20.md). La verificación de copia independiente y recuperación integral sigue abierta. |
| 1. Estabilidad | Visibilidad de disco, cron, servicios y reinicios con el diagnóstico existente. Plan de recuperación y validación de destino independiente antes de migraciones o despliegues. Prueba de restauración sintética para los componentes de persistencia existentes. |
| 2. Núcleo e inferencia | Medir por ruta en CT101, registrar ID de solicitud y tiempos donde la integración lo permita. Priorizar agenda determinista y probar sus límites sin escritura. Luego revisar concurrencia, timeouts y cancelación en la admisión existente. Comparar 2B/4B/9B con calidad y recursos; probar degradación a CPU y pérdida opcional de PC. |
| 3. Memoria y contexto | Reutilizar SQLite/FTS5, fuentes documentales y contratos de memoria existentes. Normalizar cronología con procedencia, permisos, retención y confianza. Validar contradicción, eliminación, decisiones previas, correo con referencia, conflicto y paquete con agenda. Embeddings solo tras comparación controlada. |
| 4. Proactividad | Mantener los cuatro cron existentes. Probar relevancia, novedad, quiet hours y deduplicación con recibos sintéticos. Registrar sugerencia, aprobación y ejecución como estados distintos. |
| 5. Residentes y Guardian | Contrastar identidades vigentes. Validar delegación, revisión de pendientes, revocación y cancelación con trabajo acotado. Cubrir contenido externo hostil y límites deterministas antes de habilitar interacción autónoma. |
| 6. Mindspace y dispositivos | Mostrar estado real con eventos y reconexión, conservar habitaciones y dirección 2D. Inventariar capacidades y permisos por dispositivo. Registrar evidencia de compatibilidad y autenticación antes de incorporar nuevas fuentes. |
| 7. Aceptación | Integrar reinicio, restauración, PC apagada, degradación de fuentes y carga controlada por WhatsApp. Guardar resultados separados por pruebas sintéticas, servicio real y aceptación humana. |

El montaje defectuoso y la falta de copia independiente verificable hacen
que la preparación de recuperación de la fase 1 preceda cualquier cambio
persistente en producción. Las pruebas locales y la observabilidad de solo
lectura pueden avanzar con datos temporales. Las activaciones de fuentes,
cambios sensibles y escrituras de producción requieren el alcance y la
aprobación definidos por el operador.
