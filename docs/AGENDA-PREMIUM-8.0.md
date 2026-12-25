# Agenda de Citas Premium 8.0 · Enterprise Booking

Rediseño de las dos ventanas de agendamiento: «Nueva cita» del personal y el portal público `/citas`. Se conservan:

- el logo de PC-DOCTOR S.A., los permisos y la base de datos;
- todas las validaciones y reglas de negocio de cada formulario;
- los datos que se envían al servidor.

Las imágenes de referencia del pedido no llegaron. El diseño sigue la especificación escrita y su paleta:

| Uso | Color |
|---|---|
| Fondo | #071121 |
| Paneles | #0D1B30 |
| Campos | #091526 |
| Bordes | #304967 |
| Azul principal | #1265F5 |
| Verde disponible | #34D399 |
| Rosado ADI | #FF75B8 |
| Texto principal | #F8FAFC |
| Texto secundario | #A5B4CC |

## Componentes compartidos (`local/static/booking-premium.js`)

Cada componente se monta sobre el control real del formulario. El componente solo es una forma visual de elegir el dato y se mantiene sincronizado con el control. Si el validador señala el dato, el foco va al componente.

- **Tipo de equipo en tarjetas:**
  - tarjetas para Portátil, PC de escritorio, Impresora, Consolas, All-in-One y Tablet;
  - una tarjeta más, «Otros equipos», que muestra la lista completa del catálogo.
- **Calendario:**
  - mes con flechas y navegación por teclado;
  - días fuera del rango permitido deshabilitados (público desde mañana, personal desde hoy, hasta 90 días);
  - los cierres configurados en el horario de atención aparecen tachados.
- **Horarios en botones:**
  - agrupados en mañana, tarde y noche, con el número de horarios libres;
  - los horarios ocupados se ven deshabilitados y rayados.
- **Botones reutilizables** (`.bk-btn`, `.bk-btn-primary`, `.bk-btn-secondary`):
  - 46 px de alto con icono;
  - estados hover, pulsado, deshabilitado, procesando, error y foco de teclado.

## Horarios y disponibilidad

- Nueva función `appointments.busy_slots`: horas del horario de atención sin técnico libre para la duración pedida.
  - Usa las mismas reglas que los horarios libres: duración sumada de todos los servicios, horario comercial, feriados, horarios especiales, horario de cada técnico y margen entre citas.
  - Devuelve **solo la hora**, nunca quién ni por qué.
- `/api/public/appointments/availability` y `/api/appointments/availability` añaden `busy`.
- La reserva se sigue validando en el servidor al registrar. Si otra persona toma el mismo horario, se responde 409 («Ese horario acaba de ocuparse») y la lista de horarios se actualiza.
- Todo se calcula en la zona horaria America/Guayaquil.

## Portal público

- **«✨ Ayuda de ADI»** en la parte superior derecha.
  - Abre el asistente con una pregunta sugerida según el paso: servicio, horarios o cómo agendar.
  - No envía nada sola: la persona decide.
- **Cuatro pasos:**
  - Tus datos;
  - Tu equipo, con tarjetas;
  - Fecha y hora, con calendario y horarios en dos columnas; en el móvil, una sola columna;
  - Confirmación, con «Corregir» en cada dato para volver al paso donde se escribió.
- **«Consultar horarios de atención»:** sección desplegable con el estado actual (abierto o cerrado y la próxima apertura) a la vista.
  - Dentro están la atención presencial, las solicitudes en línea, los cierres y la atención virtual de ADI.
  - Todo sale de la configuración real.
  - Siguen visibles WhatsApp, el aviso de privacidad y el contacto.
- **Pantalla final:** además del código, el estado real («Confirmada» o «Solicitada»), la fecha y la hora, muestra:
  - el equipo y el servicio;
  - la dirección del establecimiento (la misma del seguimiento impreso);
  - **Agregar al calendario**: archivo .ics generado en el navegador;
  - **Escribir por WhatsApp**: abre WhatsApp con el código. No se envía nada automáticamente.
- Se corrigió la franja blanca que aparecía al final de la página.

## «Nueva cita» (personal)

- **Dos columnas:**
  - izquierda (64 %): Datos del cliente (buscador, identificación con autocompletado, nombre, teléfono y correo) y Equipo y servicio (tarjetas de equipo, marca, modelo, servicios por categoría con duración, descripción y autorización);
  - derecha (36 %): Fecha y hora (calendario y horarios en botones) y Resumen.
- **Resumen inteligente:** servicio, equipo, fecha, hora de inicio, hora de finalización, duración estimada e indicador de disponibilidad. Se actualiza con cada cambio.
- Encabezado y acciones «Cancelar» y «Registrar cita» siempre visibles; cada columna se desplaza por separado.
- En pantallas de menos de 900 px, una sola columna.

## Integraciones

No se cambiaron las integraciones de WhatsApp Business, correo, notificaciones internas ni recordatorios.

Google Calendar sigue pendiente de una autorización aparte. Por ahora la persona puede agregar la cita a su propio calendario con el archivo .ics.

## Pruebas

`test_agenda_premium_80` (12 pruebas):

- horarios ocupados: no se cruzan con los libres y aparecen al ocupar a todos los técnicos;
- las respuestas de disponibilidad solo contienen horas;
- portal a 1366, 1920, 390 y 320 px:
  - las tarjetas, el calendario y los botones cambian el dato real;
  - «Otros equipos» abre la lista completa;
  - «Corregir» funciona;
  - los horarios están en un desplegable;
  - no hay desplazamiento horizontal;
- la ayuda de ADI abre el asistente sin enviar nada;
- «Nueva cita» a 1366, 1920 y 390 px:
  - dos columnas (64/36) o una en el móvil;
  - acciones visibles;
  - el resumen se actualiza;
  - registrar una cita crea exactamente una.
