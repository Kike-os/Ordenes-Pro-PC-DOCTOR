# Smart Link Center 4.1 — Clean URL Enterprise Edition

Dirección visible del seguimiento: **`https://ordenes-pro.ecuadorpcdoctor.com/seguimiento`**, sin códigos en la barra del navegador.

## Cómo funciona

1. El cliente abre su enlace seguro: el QR del comprobante, WhatsApp Business, Mail Pro o un PDF. El enlace sigue llevando el
   identificador seguro de 128 bits, porque es la credencial de acceso.
2. Si quien abre el enlace es un navegador, el servidor canjea ese identificador por una **sesión de seguimiento** y responde
   `303 → /seguimiento`. La sesión es la cookie `pcdoctor_seg`: HttpOnly, Secure en HTTPS, `SameSite=Lax`, `Path=/seguimiento` y 30 días.
   El navegador termina exactamente en `/seguimiento`.
3. `GET /seguimiento`:
   - Con una sesión de seguimiento válida y la sesión protegida del portal vigente (15 minutos), muestra la ficha verificada con la
     salud de batería, el informe, el historial y las finanzas.
   - Con una sesión de seguimiento válida pero sin la verificación vigente, muestra el seguimiento público. En ese caso, «Ver mi seguimiento
     completo» envía un formulario `POST /seguimiento` y pide los últimos 4 dígitos sin salir de `/seguimiento`.
   - Sin sesión, o con un enlace revocado, pide el **número de orden y los últimos 4 dígitos**. El mensaje de error es siempre el mismo y
     no revela si la orden existe. Los intentos están limitados por IP (20 por hora) y por orden (6 cada 15 minutos, el mismo contador del portal).
4. Al verificar la identidad se abre la misma sesión del portal (`pcdoctor_portal`, `SameSite=Strict`, 15 minutos), con una copia en
   `/seguimiento` y otra en la ruta interna `/s/<token>/cuenta`. La segunda permite que sigan funcionando la actualización de la ficha,
   los PDF y los pagos.

## Compatibilidad

- Siguen funcionando `/s/<token>`, `/seguimiento/<token>`, `/seguimiento-reparacion/<token>`, `/s/<token>/cuenta/seguimiento`,
  `/estado-de-cuenta/<token>?ir=seguimiento` y los QR ya impresos. Al abrirlos en un navegador terminan en `/seguimiento`.
- Las peticiones que no son navegación (fetch, imágenes QR o de barras, archivos, huella `/estado`, integraciones) no cambian.
- La actualización automática toma la ruta de la huella del atributo `data-state` de la página, no de la dirección.
- Open Graph genérico del servicio en el HTML inicial de `/seguimiento`. No incluye datos de la orden ni el token.

## Enlaces emitidos

WhatsApp Business, Mail Pro, los QR y los PDF siguen emitiendo el enlace seguro con identificador. Sin él, el cliente tendría que escribir
su número de orden y sus 4 dígitos cada vez. Al abrirlo, la dirección final del navegador es `/seguimiento`. Las plantillas aprobadas por
Meta no se modificaron.

## Límites conocidos

- La sesión de seguimiento recuerda **una orden por navegador**: la última que se abrió. Si el cliente abre el enlace de otra orden,
  esa pasa a ser la vigente.
- Si el navegador bloquea las cookies, `/seguimiento` pide el número de orden y los 4 dígitos.
- Las páginas de estado de cuenta, pagos y documentos (`/s/<token>/cuenta…`) conservan su ruta actual. Esta versión solo limpia la
  dirección del seguimiento.

## Pruebas

`local/tests/test_clean_tracking.py`: servidor HTTP real, base temporal y datos ficticios. Cubre la redirección de los enlaces
históricos, los atributos de la cookie, la verificación sin salir de `/seguimiento`, la ficha verificada, la consulta sin sesión,
los errores genéricos, el límite de intentos, el enlace revocado, el origen ajeno y el comportamiento sin navegador.
