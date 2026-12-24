# Herramientas diarias — 2026-12-24

Estado: implementado y probado en desarrollo. Sin instalar.

## Barra rápida

`Ctrl+Alt+J` o el menú de la bandeja. Aparece en la pantalla del cursor y se
cierra con Esc, con el mismo atajo o al cambiar de ventana. Usa la conversación
y el modelo del Pet. Si otra aplicación ocupa el atajo, Diagnóstico lo indica y
queda el menú. Su ventana solo accede a los canales de `quickChannels` en
`electron/main.ts`; no alcanza ajustes, credenciales ni capturas.

## Texto copiado

El portapapeles se lee únicamente al pulsar **Usar texto copiado**. Se muestra
una vista previa antes de resumir, traducir, corregir, explicar o preguntar.
Límite: 12 000 caracteres, con aviso si se recorta. El texto viaja marcado como
contenido, no se interpreta como orden local y no se archiva en Karen Core. Sí
queda en la sesión de OpenClaw, como cualquier mensaje.

## Recordatorios

Se escriben o dictan en cualquier entrada de Karen, también sin conexión:
«recuérdame en 20 minutos…», «mañana a las 9 a. m.», «el lunes a las 8»,
«el 15 de enero a las 10 a. m.», «pon un temporizador de 10 minutos»,
«mis recordatorios», «cancela el temporizador». Una hora sin a. m./p. m. usa la
próxima que tenga sentido y la confirmación muestra cuál. Si falta la hora,
Karen la pide. No hay recordatorios repetidos.

Guardados en `reminders.json` del perfil (máximo 100, hasta un año). Suenan con
Karen abierta; los vencidos aparecen al volver. El aviso combina notificación de
Windows y tarjeta en la mascota con **Listo** y **En 10 min**. Gaming,
No molestar y Windows bloqueado quitan el sonido y la voz, no el aviso.

## Conversación

Títulos, listas, tablas, citas, negritas y código con botón de copia, sin
interpretar HTML ni cargar imágenes. Los enlaces muestran la dirección completa
y piden confirmación. `Ctrl+F` busca en los mensajes cargados (hasta 100), sin
distinguir acentos; `/historial` sigue siendo la vía para lo archivado.

## Pruebas

`npm test` y `npm run test:daily`. La segunda abre la app con perfil temporal,
Gateway simulado y portapapeles sustituido. Falta comprobar con la app instalada:
pulsación física del atajo, notificación de Windows, dictado y un modelo real.
