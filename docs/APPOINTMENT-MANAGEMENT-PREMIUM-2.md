# Appointment Management Premium 2.0 — Enterprise Compact

Integra ADI Smart Appointment Intelligence 2.0 y WhatsApp Business Cloud API (Meta).

## Ventana de la cita

`openAgendaAppointment` en `local/static/app.js`; estilos acotados a `.apx-dialog`. 780 px en escritorio, hasta el 88 % del alto, encabezado fijo y
un solo desplazamiento interno. Datos principales en cuadrícula; descripción, consentimiento y autorización plegados; comunicaciones de correo y WhatsApp
en una lista; historial con los tres últimos movimientos y opción de ver todos. «No asistió», «Cancelar cita» y «Eliminar cita» están en
«Más acciones» y conservan su confirmación. Los estados, permisos y reglas de la agenda no cambian.

## WhatsApp directo

`local/appointment_whatsapp.py`. Reutiliza `whatsapp_outbox`, el transporte, los webhooks y las autorizaciones existentes. **Sin migraciones.**

- Solo administración prepara y envía. Ninguna acción abre wa.me ni aplicaciones externas.
- Cada vez se consulta a Meta y solo se ofrecen plantillas APROBADAS, de utilidad, en español, con las tres variables `{{1}}` nombre, `{{2}}` código y
  `{{3}}` fecha, y los botones que corresponden. Orden: la propia (`pcdoctor_cita_<tipo>_v1`), la asignada al aviso equivalente y la general.
- Tipos: registrada, confirmacion, recordatorio, reprogramacion, enlace, reactivada, inasistencia, cancelacion. Si no hay plantilla, el envío se bloquea
  con un aviso. Las propuestas están en `template_definition`; **no se presentan solas a Meta**: es una decisión de administración.
- Exige celular válido y autorización (la de la cita o la de WhatsApp del cliente); la baja del cliente siempre prevalece.
- Un aviso por tipo y versión de la cita. El automático equivalente también cuenta como duplicado. Sin respuesta de Meta queda «incierto» y no se repite.
- «Aceptado por Meta» no es «Enviado», y «Entregado» o «Leído» solo llegan por el webhook firmado.
- Enlace de reagendamiento: nuevo, de un solo uso, anula los anteriores; el token viaja solo en el botón y no queda en la cola, la auditoría ni la pantalla.
  Si Meta rechaza el mensaje, el enlace se anula.

## Correo: «No se pudo preparar el mensaje»

Ese texto tapaba cualquier excepción. Causa reproducida: una dirección mal formada (por ejemplo `a@[dominio`) hace fallar la composición con `AttributeError`.
No se tuvo acceso al registro de producción, así que no consta cuál fue el motivo del caso informado. Ahora:

- la dirección se valida antes de enviar y al registrar o editar la cita;
- un fallo de la firma ya no impide el aviso: sale sin firma;
- cualquier otro fallo indica el paso (preparación, registro de la copia, envío) y el tipo, sin datos personales, y se puede reintentar.

Un canal que falla no impide usar el otro.

## ADI Smart Appointment Intelligence 2.0

Recomienda a partir de hechos registrados: cita vencida, inasistencia, enlace vigente, vencido o anulado, comunicación fallida, contacto incompleto, sin
autorización y plantilla sugerida. No cambia citas ni envía. ADI Executive Intelligence recibe los códigos de las citas que necesitan atención.

## Pruebas

`test_appointment_premium.py` (Meta y SMTP simulados) y `test_appointment_premium_ui.py` (Chromium a 1280, 768, 390 y 320 px).
