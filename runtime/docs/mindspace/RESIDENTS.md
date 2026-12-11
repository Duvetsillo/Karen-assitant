# Habitantes de texto y Karen local — 2026-12-11

## Punto de reanudación: implementación

Karen Desktop Pet vuelve a conectarse al Gateway del PC, `127.0.0.1:18789`,
con inferencia «Este PC». OpenClaw tiene como predeterminado el modelo ya instalado
`ollama/qwen3.5:4b`. Falta aceptación conversacional real antes de declararlo listo.
La configuración anterior y el almacén cifrado están respaldados en
`.private/residents-before-20261211`; no contienen documentación publicable.

El nuevo endpoint `/mindspace/chat` comparte admisión y gestión de residencia con
el proxy CPU existente. Tiene una credencial distinta que no autoriza sus otras
rutas. Solo admite agente fundador, texto e historial user/assistant acotados.
Las identidades se leen de un manifiesto administrativo; no llegan del navegador.
Fija Qwen 3.5 4B, cuatro hilos, CPU, contexto 8192, 256 tokens y una llamada.
No usa el router de personalidad Karen, su recuperación personal ni herramientas.
Guardian sigue auditando y aplicando cancelación/STOP. Autonomía desactivada.

Fuentes copiadas privadamente, sin modificar las aplicaciones originales:

- Karen: SOUL.md e IDENTITY.md vigentes del workspace del servidor.
- Rebecca: `personality()` y `emotionInstruction` del repositorio vigente;
  sarcasmo 88 y expresividad 85 del perfil real. Sin exportar recuerdos del usuario.
- Aqua: contexto original de `electron/gateway.ts` de Aqua 4.0.0. Es una identidad
  breve de interfaz; no existe un prompt independiente con toda la excentricidad
  solicitada. No se presenta como una migración de capacidades completas.

Voces, herramientas, bases privadas y automatizaciones siguen en sus aplicaciones.
El historial nuevo de Mindspace será independiente y persistente. No se sincroniza
automáticamente con los historiales originales.

## Comprobación y siguiente paso

Desde `runtime`: `python -m unittest qa.test_mindspace qa.test_mindspace_residents`.
38 pruebas descubiertas: 36 correctas, dos omitidas por condiciones preexistentes.
Incluye identidad separada, inyección de roles/argumentos, credenciales distintas,
salida de herramientas bloqueada y admisión sin inferencias simultáneas.

Pendiente: instalar copia revisada en CT101, comprobar usuarios/ACL/límites,
probar cada habitante real, persistencia, STOP y conexión desde navegador.
El backup previo del proxy vivo está en `/var/backups/mindspace-before-20261211`.
No reemplazar su archivo completo con la versión del repo: tiene ajustes manuales.
Solo insertar el despacho de la nueva ruta, validando el hash original.

## Reversión

No restaurar configuraciones completas encima de cambios posteriores. En PC,
volver a los valores de conexión previos conservados en el respaldo privado.
La configuración de modelos local tiene su copia previa independiente.
Para retirar el incremento de código, revertir su commit, conservando los cambios
ajenos que siguen sin confirmar. La reversión operativa del despliegue se documentará
con los resultados de instalación; todavía no se afirma instalado.
