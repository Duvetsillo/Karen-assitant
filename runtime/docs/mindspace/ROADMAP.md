# Roadmap de aceptación

- Fase 0, auditoría accesible: fuentes localizadas, cambios ajenos preservados,
  checkpoint y baseline CPU/gateway aislado. Pendientes: backup/restauración integral
  de servidor y pruebas físicas; no se confunden con respaldo del nuevo mundo.
- Fase 1, en curso: Core, registro, Guardian, persistencia, bus acotado, autenticación,
  actividad y puente de texto limitado. Falta integrar runtimes completos y verificar
  aislamiento de servicios antes de considerarla terminada.
- Fase 2, pendiente: permisos de memoria individual/colectiva/usuario y recuperación
  selectiva del índice Obsidian existente. Reutilizar MemoryStore/portabilidad,
  procedencia/confianza y promoción explícita; no copiar el vault. Sesiones de grupo,
  delegación acotada y Resource Manager requieren pruebas reales bajo carga.
- Fase 3, parcial: cliente 2D, estado, ubicación, historial, exportación y parada.
  Pendientes: HTTPS/identidad remota, aprobaciones exactas, edición/eliminación de
  memorias, configuración de recursos y aceptación Safari/iPhone/iPad.
- Fase 4, alcance actualizado 2026-12-11: residencia 2D, retratos originales
  incorporados y selección por habitación. Animación/poses y Aqua 2.0 pendientes.
  El usuario retiró 3D/primera persona del alcance. Sin inferencia ambiental.
- Fase 5, pendiente y desactivada: voces existentes, audio/cancelación/subtítulos,
  reuniones y scheduler por eventos. Autonomía solo tras seguridad aceptada; una
  inferencia de fondo, seis intervenciones, dos delegaciones, cinco minutos y
  presupuesto explícito. El usuario conserva prioridad y límites inmutables al LLM.
- Fase 6, pendiente: aislamiento efectivo, seguridad/integración/recuperación,
  comparación de rendimiento, despliegue revisado y prueba física PC apagado.

## Siguiente incremento concreto

Prioridad posterior cumplida: lectura existente y creación aprobada en Karen Inbox
desde el servidor, con Guardian, ACL y sincronización bidireccional real. No edición,
borrado o autonomía. Ver OBSIDIAN_WRITE.md. Continuar por adaptadores originales;
la futura consola administrativa deberá incorporar el flujo de aprobación de notas.

1. Preparar adaptadores del **runtime** de Aqua y Rebecca desde fuentes vigentes,
   conservando prompts, memoria, voces y datos. Verificar local-only, dependencias
   necesarias y herramientas sin bypass de Guardian. No arrancar las apps Windows
   como dependencia del servidor ni crear nuevos habitantes.
2. Resolver paridad de Karen: lectura autorizada de memoria/índice y herramientas
   interceptadas individualmente. Nunca entregar el token HTTP de operador de
   OpenClaw a los habitantes. El puente actual seguirá etiquetado como limitado.
3. Validar usuarios/ACL/unidades con credenciales y bases temporales en Linux,
   comparar bajo carga real y recién entonces preparar instalación permanente.

No habilitar herramientas sensibles, actividades autónomas, cron nuevo o canales
externos para demostrar funcionalidad. Las fases se cierran por criterios observados,
no por existencia de carpetas o documentación.
