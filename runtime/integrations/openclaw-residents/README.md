# Consultas explícitas a residentes

Este adaptador prepara los comandos privados `/aqua <tema>` y `/rebecca <tema>`. Solo acepta la conversación directa autorizada del propietario. Envía exclusivamente el texto explícito a Guardian; no accede a contactos, contexto anterior, memoria ni herramientas. El UUID del trabajo permite verificar que la respuesta fue de la residente solicitada.

Pruebas: contratos Node y Python, más una consulta sintética por residente a través del Guardian real. No se registró el plugin en producción ni se probó WhatsApp de extremo a extremo. El servicio de prueba quedó deshabilitado. La consulta en lenguaje natural que se refiere al turno anterior es un cambio separado.
