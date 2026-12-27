# Puente del panel de casa con Karen

`puente.mjs` corre en el servidor de Karen (servicio `karen-casa`) y une el chat del panel de Home Assistant con su conversación principal.

- Solo atiende a la dirección de Home Assistant, con llave, por TLS 1.3 con certificado propio, y solo al usuario autorizado. La integración `karen` comprueba el usuario también antes de enviar nada.
- No abre puertos a internet ni hace otra cosa que preguntar y devolver la respuesta. Las aprobaciones de Karen (correo, agenda) siguen igual.
- El estado de la casa solo acompaña a preguntas sobre la casa; en las demás confundía al modelo.
- La configuración (`/etc/karen-casa/config.json`) y el certificado viven solo en los servidores. En Home Assistant: `.storage/karen-connection.json` (`transport: pinned-tls`) y `.storage/karen-casa.pem`.
- Comprobar el canal sin enviar mensajes: `node puente.mjs --probar`.
