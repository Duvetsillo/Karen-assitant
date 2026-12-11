# Ejecución, respaldo y despliegue

## Actualización operativa — 2026-12-11

Core/Guardian instalados en CT101 y tres identidades textuales verificadas.
Acceso, aislamiento comprobado, pruebas y reversión vigentes en
[RESIDENTS.md](RESIDENTS.md).

## Documento base previo a esta instalación

Las menciones siguientes a «no instalado» describen la entrega anterior.

## Estado

Fuentes verificadas en Windows y aceptación temporal CPU en CT101. **No instalado**.
Las unidades `mindspace-core.service` y `mindspace-guardian.service` son propuestas
para revisión; `systemd-analyze verify` pasó en CT101, sin demostrar aislamiento
efectivo. La aceptación remota no creó usuarios, puertos persistentes, cron,
contenedores, firewall, modelos o servicios. Tampoco publicó un sitio externo.

## Ejecución local de revisión

Desde `runtime/`, con Python existente y dos directorios privados separados:

```text
python -m mindspace.guardian serve --data DIRECTORIO_GUARDIAN --token-file CREDENCIAL_INTERNA
python -m mindspace.core --data DIRECTORIO_MUNDO --token-file CREDENCIAL_OPERADOR --guardian-token-file CREDENCIAL_INTERNA
```

Crear directorios y generar credenciales aleatorias distintas de al menos 32
caracteres fuera del repo. Aplicar permisos de propietario en Linux y ACL del
usuario en Windows. Los comandos no crean ni imprimen secretos. Abrir
`http://127.0.0.1:8780/` e introducir la credencial de operador. Por defecto las tres
integraciones aparecen desconectadas. No hay una respuesta de demostración.

Puente limitado opcional de Karen, **en servidor**, usando el proxy existente:

```text
python -m mindspace.guardian serve --data DIRECTORIO_GUARDIAN --token-file CREDENCIAL_INTERNA --proxy-token-file CREDENCIAL_PROXY --identity SOUL_ORIGINAL.md --identity IDENTITY_ORIGINAL.md
```

Las rutas son parámetros administrativos, nunca argumentos de un agente. No usar
token del gateway OpenClaw. La credencial proxy no llega al navegador ni al Core.
La copia administrativa de identidad debe corresponder a los originales vigentes;
no publicar USER.md, perfiles, secretos o notas. Esto no migra la memoria personal.

## Antes de instalar en producción

1. Revisar fuente/commit concreto, hashes y estado Git. Preservar cambios ajenos.
2. Verificar almacenamiento sano y espacio: CT101 tenía solo 5,2 GiB libres. No
   usar movies ni discos con errores para memorias o backups.
3. Completar aceptación de aislamiento con usuarios `mindspace-core` y
   `mindspace-guardian`, código root de solo lectura en `/opt/mindspace/runtime`,
   StateDirectory separados y LoadCredential. Guardian necesita solo su proxy
   token y SOUL/IDENTITY revisados. Core no debe leer datos/credenciales Guardian.
4. Validar unidades con systemd instalado, ACL negativas, límites efectivos,
   restart y parada con servicio colgado. Los valores 128 MiB, 64 tareas y 50% de
   CPU por servicio son límites conservadores propuestos; no medidas de consumo.
5. Mantener backend en loopback. Resolver acceso remoto con túnel autenticado o
   HTTPS, identidad y origen explícitos antes de ofrecer acceso LAN/iPhone/iPad.
   La versión actual solo admite su origen loopback exacto; no abrir el bind.
6. Crear backup verificable y plan de reversión. Comparar latencia con Karen bajo
   igual carga. No cambiar gateway, modelos, residencia, herramientas o cron.
7. Instalar solo el incremento aceptado; verificar canal original y recuperación
   después. No habilitar autonomía o herramientas sensibles como efecto lateral.

No existe instalador automático de producción en esta entrega. No se afirma que
las restricciones de las unidades ya estén activas o que el LXC sea una garantía
de seguridad. El proyecto no requiere clúster ni GPU del PC.

## Parada, respaldo y restauración

La parada externa no depende de frontend o inferencia:

```text
python -m mindspace.guardian stop --data DIRECTORIO_GUARDIAN
```

Esperar que no haya trabajos queued/running. Con STOP activo:

```text
python -m mindspace.maintenance backup --world WORLD.sqlite --audit AUDIT.sqlite --stop RUTA_STOP --destination CARPETA_NUEVA
python -m mindspace.maintenance restore --source CARPETA_BACKUP --destination OTRA_CARPETA_NUEVA
```

Backup SQLite consistente por base, integrity_check y SHA-256; no es snapshot de
todo Karen ni incluye credenciales. La restauración valida hashes/integridad antes
de crear destino, rechaza sobreescritura y deja STOP activo. Guardar backups privados
con ACL y copia independiente en almacenamiento sano; en Windows chmod no sustituye
ACL. Comprobada restauración aislada con datos sintéticos y rechazo por alteración.

Para revertir un futuro despliegue: parar solo servicios Mindspace, conservar sus
datos y auditoría, seleccionar versión anterior y comprobar compatibilidad del
schema en una copia. No restaurar bases antiguas encima de memorias nuevas ni
detener Karen para revertir un componente aditivo. No hay despliegue que revertir
en esta entrega. El checkpoint local anterior está documentado en el inventario.
