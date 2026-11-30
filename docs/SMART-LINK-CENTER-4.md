# Smart Link Center 4.0 · ADI Smart Link Intelligence 4.0

Panel de la ficha de orden. Sustituye la presentación 3.0; conserva enlaces, tokens, QR impresos, permisos y rutas cortas y largas.

- Encabezado: la tarjeta plegable existente (título, subtítulo y estado). El enlace de seguimiento no caduca, por lo que su estado es Activo o Desactivado; «Caducado» se muestra en los enlaces que sí vencen, dentro del historial.
- Cuatro acciones: Ver seguimiento, Copiar enlace, WhatsApp Business (personal) y Estado de cuenta. En contenedores de hasta 400 px se ordenan dos por fila.
- «Historial y otros enlaces», plegado: generación y desactivación con confirmación, enlaces, envíos por WhatsApp Business y eventos.
- «Enlace protegido · Datos personales ocultos» solo aparece si todas las comprobaciones se ejecutaron y pasaron.

## ADI Smart Link Intelligence 4.0

`local/smart_link_intelligence.py` · `GET /api/orders/{id}/smart-link` (administración y técnicos). No devuelve tokens ni llama a Meta.

Comprueba enlace activo único, formato, vinculación con la orden, rutas corta/larga/histórica, generación del QR y ausencia de nombre, identificación, teléfono, correo, dirección, serie y falla en la página pública. Las incidencias se auditan una vez y abren una alerta en Privacy Guard si la migración 137 está aplicada.

El QR se valida generándolo con la ruta vigente; no se decodifica la imagen. Los valores de menos de cinco caracteres no se buscan en la página pública.

WhatsApp conserva la API de Meta, la plantilla aprobada, el consentimiento, la clave contra duplicados y el estado de entrega. Se añade la confirmación previa al envío.

Pruebas: `test_smart_link_center.py`, `test_smart_link_whatsapp.py`, `test_smart_links.py`.
