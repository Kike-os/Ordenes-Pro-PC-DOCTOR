# Smart Link Intelligence 1.0

Candidata de Órdenes Pro v1.6.11 sobre v1.6.10, compilación `94a584d`. La generación se concentra en `local/smart_links.py`. El servidor HTTP y WSGI aplican el mismo catálogo.

## Rutas y compatibilidad

| Servicio | Ruta descriptiva | Controlador existente |
| --- | --- | --- |
| Seguimiento de reparación, repuestos y ticket digital de seguimiento | `/seguimiento-reparacion/{token}`, `/seguimiento-repuestos/{token}`, `/ticket-digital/{token}` | `/s/{token}` |
| Estado de cuenta y comprobantes | `/estado-de-cuenta/{token}`, `/comprobantes/{token}` | `/s/{token}/cuenta` |
| Diagnóstico y garantía autorizados | `/diagnostico-tecnico/{token}`, `/garantia/{token}` | `/s/{token}/cuenta/seguimiento` |
| Informe técnico | `/informe-tecnico/{token}` | `/s/{token}/cuenta/informe` |
| Factura, recibo y entrega | `/factura-electronica/{token}/{documento}`, `/recibo-pago/{token}/{documento}`, `/comprobante-entrega/{token}` | PDFs existentes del estado de cuenta |
| Presupuesto y proforma | `/presupuesto/{token}`, `/proforma/{token}` | Rutas y formularios existentes |
| Autorización | `/autorizacion/{token}` | `/autorizar/{token}` |
| Reagendamiento | `/cita-tecnica/{token}` | `/reagendar/{token}` |
| Condiciones de servicio | `/condiciones-servicio/{version}` | `/conditions/{version}` |
| Licencias y mantenimiento | `/licencias/{token}`, `/mantenimiento/{token}` | Rutas existentes |

El portal redirige a la ruta que corresponde a la cookie original. La verificación, caducidad, pertenencia de cada documento, sesiones, revocación y límites de intentos se aplican en los controladores vigentes. Los formularios y QR históricos conservan sus rutas y los tokens previamente emitidos. Las páginas de seguimiento usan el mismo sondeo con ambos nombres. El comprobante de recepción sigue disponible mediante los flujos internos y de correo existentes.

## Privacidad y comunicaciones

Las respuestas HTML declaradas en el catálogo incluyen Open Graph, tarjeta de imagen y directivas de no indexación en el documento original. La URL de los metadatos apunta a la página genérica del servicio. El catálogo y sus 18 PNG de 1200 × 630 no dependen del token, el documento, la cuenta ni el estado de la reparación. El generador usa el logotipo original y los tokens corporativos. Los archivos institucionales se sirven sin caché privada. Solo las imágenes genéricas usan caché pública.

Mail Pro conserva una alternativa de enlace directo. Los botones descriptivos se eligen para enlaces HTTPS reconocidos del origen configurado. La plantilla de proformas de Meta mantiene su ruta y parámetros aprobados. En la ficha de Órdenes de Reparación, abre Smart Link Center. El panel permite abrir, copiar, preparar una comunicación por WhatsApp y preparar un correo del seguimiento sin enviar automáticamente. Muestra el estado y las fechas reales que existen para presupuestos, proformas y autorizaciones de la orden. Las huellas de tokens antiguos no se reconstruyen; la gestión de esos enlaces usa los flujos de origen. ADI usa el enlace generado de la orden y, en avisos de pago, el estado de cuenta cuando está habilitado.

Las pruebas de correo usan la plantilla HTML real. La vista previa de WhatsApp se generó con una plantilla ficticia basada en el formato existente. Las capturas corresponden a las vistas previas locales, con datos ficticios y sin envíos.

## Verificación local

Las pruebas de Smart Link verificaron los 18 servicios, el HTML inicial, las imágenes, el enlace de correo, los QR históricos, la revocación, la cookie del portal y la pertenencia del recibo. Chromium comprobó las 18 páginas descriptivas en 320, 390, 768 y 1280 px, con tema oscuro y claro explícito y movimiento reducido. Las 144 combinaciones conservaron un contraste mínimo de 4,5:1 en títulos y texto y se mostraron sin desplazamiento horizontal.

La regresión de la ficha de órdenes verificó la apertura por teclado de Smart Link Center y los destinos de las acciones de WhatsApp y correo con una base temporal y datos ficticios.

## Reversión

No se requieren migraciones ni cambios en los tokens almacenados. Para revertir el código sin romper enlaces descriptivos que ya se hayan enviado, se conserva el adaptador de rutas de `smart_links.py` o se redirigen los alias a sus controladores existentes antes de retirar esta versión. Las rutas históricas siguen disponibles.
