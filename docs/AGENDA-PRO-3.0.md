# Agenda Pro 3.0

Mejoras de la Agenda de Citas, a partir de la propuesta del 25/12/2026. Se conservan los colores, el logo, los permisos y todas las funciones existentes: vistas, filtros, feriados, recordatorios, control de choques y conversión de cita en orden.

## F1 · Próxima cita

- Franja bajo el encabezado con la siguiente cita activa (pendiente, confirmada o reprogramada) y su cliente, día y hora, servicio, equipo y estado.
- Cuenta regresiva con la hora del servidor, actualizada cada 30 s: «En 40 min», «En 3 h», «En 26 h», «En 2 días» o «En curso · termina en 20 min».
  - Amarilla a menos de 1 hora.
  - Verde a 15 minutos o menos, con un pulso suave que no aparece si el equipo tiene activado el movimiento reducido.
- Botones:
  - **Abrir cita**;
  - **WhatsApp**: solo administración. Abre WhatsApp Business Center con la vista previa y nunca envía nada solo.
- La misma cita aparece resaltada con la etiqueta «Próxima» en las vistas Lista, Día y Semana.

## F2 · Horarios libres y feriados

- **Horarios libres**:
  - muestra la disponibilidad real de hoy o mañana con la misma regla que «Nueva cita» (`/api/appointments/availability`): horario de atención, feriados, técnicos y citas ya reservadas;
  - tiene un selector de servicio, porque la duración cambia los horarios;
  - al pulsar una hora se abre «Nueva cita» con el servicio, la fecha y la hora ya cargados. El servidor vuelve a validarlos al guardar.
- **Feriados en panel compacto**:
  - se puede plegar; plegado muestra «Próximo: …»;
  - se abre solo si hay un feriado en los próximos 14 días;
  - las tarjetas son más pequeñas, con el estado debajo del nombre.

## F3 · Diseño y calendario lateral

- Las vistas Lista, Día, Semana y Mes llevan icono. Los iconos se ocultan en pantallas de 420 px o menos.
- **Calendario lateral desplegable** (botón «Calendario»):
  - cerrado al entrar; recuerda en el equipo si se dejó abierto (`localStorage`, solo la preferencia);
  - marca los días con citas y su número (sin contar las canceladas), los feriados y el día de hoy;
  - al pulsar un día se abre su vista;
  - va a la derecha en escritorio y encima del listado en tableta y móvil;
  - se cierra con Escape y devuelve el foco al botón.

## F4 · Historial del cliente y aviso de ADI

- **Historial del cliente** en la ficha de la cita:
  - muestra las 5 órdenes más recientes y el total, con enlace a cada orden y a la ficha del cliente;
  - solo aparece si la cita está vinculada a un cliente o si su identificación corresponde a un único cliente registrado. Nunca se busca por teléfono ni por nombre.
- **Aviso de ADI 15 minutos antes** de cada cita activa, en el centro de notificaciones:
  - incluye sonido, cliente, servicio, hora y «Ver cita»;
  - la clave incluye la hora, así que una cita reprogramada vuelve a avisar;
  - como el resto del centro de avisos, solo lo ve administración.

## Archivos

- `local/static/app.js`:
  - Agenda: próxima cita, horarios libres, feriados plegables, calendario lateral e iconos;
  - «Nueva cita» acepta servicio, fecha y hora precargados;
  - historial en la ficha de la cita.
- `local/static/app.css`: estilos de F1 a F4, limitados a la Agenda y a la ficha de la cita.
- `local/appointments.py`: `client_history()` y el campo `client_history` en el detalle de la cita.
- `local/notifications.py`: aviso «ADI · Cita en N minutos».
- `local/tests/test_agenda_pro_30.py`: pruebas nuevas en Chromium con datos ficticios.

Sin migraciones.

## Pendiente

- **Google Calendar:** requiere conectar una cuenta de Google y enviar datos de las citas a un servicio externo. Necesita una autorización específica.
- **Confirmación y reprogramación por WhatsApp:** depende de que Meta apruebe las plantillas `pcdoctor_cita_*_v1`, que siguen pendientes de presentar.
