# Permanencia en taller y control de retiro

Mide cuánto tiempo lleva cada equipo en el taller frente a un plazo administrativo.

## Cálculo

- Cuenta días naturales desde la fecha de ingreso registrada (`received_at`; si falta, la de creación) en la hora de Ecuador.
- El contador se detiene únicamente con el estado «Entregado» y queda fijo en el tiempo total. Si la entrega se revierte, vuelve a contar desde el ingreso original.
- Se calcula siempre en el servidor (`local/stay.py`) con las fechas guardadas; el navegador solo refresca los días cada minuto con esa misma fecha.

## Niveles (por defecto)

| Días | Nivel |
|------|-------|
| 0–59 | Dentro del plazo |
| 60–74 | Recordatorio preventivo |
| 75–89 | Próximo al vencimiento |
| 90 o más | Plazo administrativo vencido |

Administración puede cambiar el plazo (15 a 730 días) y los dos tramos previos desde el detalle de cualquier orden, «Configurar plazo». El cambio queda auditado y solo afecta al cálculo: no modifica órdenes.

## Dónde se ve

- **Órdenes**: columna «Permanencia en taller» con días transcurridos, días restantes o excedidos, barra de avance e icono del nivel.
- **Detalle de la orden**: tarjeta con ingreso, plazo, tiempo transcurrido y, si se entregó, fecha de entrega, tiempo total, días sobre el plazo y quién registró la entrega.
- **Centro de Actividad**: alerta cuando hay equipos sin retirar que superaron el plazo.
- **Informe PDF**: `/api/orders/<id>/stay.pdf` («Informe de permanencia»).

## Límites deliberados

- Superar el plazo solo genera avisos. El sistema no cambia el estado de la orden ni dispone del equipo (reciclaje, remate, desecho o transferencia): cualquier decisión es administrativa y manual.
- No se aplican cargos ni procedimientos de forma retroactiva, ni se atribuye al cliente la aceptación de condiciones en borrador.
- Revertir una entrega registrada es una operación exclusiva de administración y queda en la auditoría (`delivery_reverted`) y en el historial de la orden.

## Avisos por correo al cliente

- **Apagados por defecto.** Los activa administración desde «Configurar plazo», donde antes se ve cuántas órdenes recibirían un aviso y cuáles.
- Un aviso por orden y etapa: a los 60, 75, 85 y 90 días con el plazo por defecto (los dos tramos, cinco días antes del plazo y el día del plazo). Nunca se repite una etapa ni se envía una anterior a otra ya enviada.
- Se suspenden en cuanto la orden queda «Entregado». Solo se envían a clientes con un correo válido.
- El texto es informativo: recuerda desde cuándo está el equipo e invita a coordinar el retiro. No anuncia cargos, sanciones ni decisiones sobre el equipo.
- Cada envío queda en la tabla `stay_reminders` (orden, etapa, destinatario, resultado, identificador del mensaje y fecha), en el historial de la orden y en la tarjeta de permanencia del detalle.
- Envío: al cargar el inicio, como mucho cada diez minutos, entre las 08:00 y las 19:00, en tandas de tres (`stay_reminders_tick`), o con «Enviar avisos pendientes ahora».

## Filtro, indicador y proceso programado

- **Órdenes**: `#orders?stay=overdue` muestra solo las órdenes sin entregar que superaron el plazo (etiqueta «Plazo de permanencia vencido»); la alerta del Centro de Actividad enlaza a ese filtro.
- **Centro de Control Técnico**: indicador «Permanencia vencida» con su detalle de órdenes.
- **Proceso programado**: Vercel llama una vez al día (09:00 de Ecuador) a `/api/cron/reminders`, que ejecuta el mismo envío periódico de avisos de mantenimiento y de permanencia. No envía nada mientras estén apagados. Si se define `CRON_SECRET` en Vercel, solo responde a la llamada autenticada de la plataforma.

## Permanencia en taller 4.0 (Enterprise Premium Compact)

**Indicador del listado.** Muestra el tiempo real en taller (`48 d 03 h`), el porcentaje del plazo consumido, una barra segmentada coloreada por los tramos configurados y, debajo, el nivel con «Restan N d» o «+N d vencido». El nivel y su color salen de «Configurar plazo» (Dentro del plazo, Recordatorio preventivo, Próximo al vencimiento, Plazo administrativo vencido; Entregado al cerrar). Antes la columna usaba la barra genérica de tiempo, que mostraba el tiempo **restante** y una etiqueta por porcentaje («Atención» con el 46 % restante), y esa etiqueta contradecía los tramos configurados. Todos los indicadores se recalculan con un solo temporizador por minuto. Ningún texto se recorta: el estado puede ocupar dos líneas.

**Panel informativo.** Se abre al pasar el ratón por el indicador o al pulsarlo, y se cierra con Escape, con la X o con un clic fuera. Solo muestra datos reales: ingreso, tiempo total, días transcurridos, restantes o excedidos, fecha límite (`deadline_at` del servidor, o la prórroga vigente), plazo consumido, estado, prórroga, última notificación y próxima notificación. Reutiliza las acciones existentes: ver historial, informe PDF y «Gestionar prórroga» (solo administración, abre la ficha).

**Próxima notificación** (`stay_reminders.schedule`, solo lectura). Puede ser programado (etapa y fecha), pendiente, completo, desactivado por administración, sin canal (el cliente no tiene correo válido), suspendido por prórroga o cancelado (la orden se entregó).

**Historial de avisos.** La tarjeta de la ficha muestra una línea de tiempo con la etapa, el canal, el destinatario, la fecha y el resultado. «Enviado» significa que el servidor aceptó el mensaje. «Entregado» o «Leído» aparecen solo si el seguimiento de correo (`mail_deliveries`) lo verificó. Si un aviso falló, se muestran el motivo y el botón «Reintentar» (solo administración).

**Reintento y envíos interrumpidos.**
- `POST /api/stay/reminders {action:'retry', order_id, stage}` reintenta un aviso fallido. Es solo para administración y tiene un límite de 20 reintentos por hora.
- El aviso se reserva antes de enviarlo: dos clics no envían dos correos, y un aviso ya enviado nunca se repite.
- No se reintenta si la orden ya se entregó, si hay una prórroga vigente o si el cliente no tiene correo válido. Cada reintento queda en la auditoría (`stay_reminder_retry`).
- Un aviso que queda «en proceso» más de 30 minutos pasa a «fallido» con el motivo y no se reenvía solo.

**Correo.** El aviso usa la plantilla institucional con estos datos:
- orden, equipo, estado de la orden, fecha de ingreso, tiempo en taller, fecha límite de retiro y etapa del aviso;
- el saldo pendiente, si existe;
- los botones «Consultar mi orden» (enlace de seguimiento activo) y «Coordinar el retiro» (WhatsApp corporativo).

El texto distingue un equipo listo de uno que sigue en reparación. Las etapas son: recordatorio preventivo, alerta de proximidad al vencimiento, último recordatorio y plazo vencido. Los correos de prórroga incluyen el plazo anterior, el nuevo plazo y los mismos botones. No cambian los días de envío, el horario, el interruptor de activación ni las plantillas de WhatsApp aprobadas por Meta.

**Inconsistencias documentadas, pendientes de autorización (no se cambiaron):**
- El vencimiento de `stay.compute` (ingreso + plazo × 24 h) y el de `order_extensions.original_due` (fecha de ingreso + plazo, día completo) pueden diferir hasta un día.
- Los avisos se envían igual si el equipo sigue en reparación o ya está listo. Solo cambia el texto.
- Los avisos de permanencia solo se envían por correo: no hay canal de WhatsApp (solo el evento de prórroga lo tiene).
- La cabecera de la plantilla común de correo no lleva logotipo (solo la tarjeta de firma). Cambiarla afectaría a otros módulos.
- No existe un botón «Notificar al cliente» por orden para la permanencia.
