# Seguimiento de Órdenes 8.0 · Enterprise Compact

Versión: v1.30.38. No incluye migraciones ni modifica órdenes, pagos, presupuestos ni historial. La imagen de referencia no llegó: el diseño sigue el texto del pedido y el estilo oscuro compacto de los módulos anteriores.

## Qué había (auditoría)

- Tabla de 6 columnas. El estado técnico, el saldo y el presupuesto iban juntos en la columna «Estado».
- La barra de etapas tenía 4 tramos: Recibido, En proceso, Listo y Entregado. Esperar un repuesto o una incidencia no se distinguían.
- Los contadores eran pequeñas píldoras al lado de las fases. «Entregadas con saldo» solo aparecía si había alguna. «Entregadas hoy» mostraba todas las entregadas, no solo las de hoy.
- El buscador no encontraba por el código del equipo.
- El presupuesto solo se gestionaba en la ventana del presupuesto o desde la orden.

Ya funcionaba bien, y se conserva:
- sincronización cada 30 s;
- repintado solo de las filas que cambian;
- pausa del movimiento automático al usar la tabla;
- equipos múltiples con su estado general;
- prioridad;
- historial;
- QR;
- ticket;
- menú «Más» en pantallas pequeñas.

## Qué cambia

**Indicadores:** cuatro tarjetas siempre visibles, cada una con su total real y un filtro al pulsarla:
- Órdenes activas.
- Listas para entregar.
- Entregadas hoy: solo las entregadas en la fecha del taller, en Ecuador. Usa la nueva vista `phase=hoy`.
- Entregadas con saldo, con el importe por cobrar.

**Barra en una línea:**
- Activas, Entregadas y Todas, con su contador;
- buscador por cliente, teléfono, orden, serie, modelo y **código de equipo**;
- filtros avanzados.

**Siete columnas:**
1. Orden y equipo.
2. Cliente.
3. Estado técnico.
4. Presupuesto y pago.
5. Último movimiento.
6. Técnico.
7. Acciones.

**Estado técnico:**
- La insignia de estado va con cinco segmentos de 6 px: Recepción, Diagnóstico, Reparación, Pruebas y calidad, y Listo para entregar.
- Un segmento se marca como completado solo si el historial lo registra. Si quedó atrás sin registro, aparece rayado.
- El segmento vigente toma el color de la situación:
  - azul para recepción;
  - celeste para diagnóstico;
  - violeta para reparación;
  - naranja para esperar un repuesto;
  - turquesa para pruebas;
  - verde para listo o entregado;
  - rojo para una incidencia (falla recurrente).
- Al cambiar de etapa, los segmentos hacen una animación breve.
- La información emergente dice en qué etapa va: «Etapa n de 5 · …».
- Esta columna no muestra importes.

**Presupuesto y pago:** un botón con dos líneas.
- Primera línea, el presupuesto: Crear presupuesto, Borrador sin enviar, Pendiente de aprobación, Revisión solicitada, Presupuesto aprobado, Aprobado parcialmente o Presupuesto rechazado.
- Segunda línea, el saldo: Pagado, Abono $… · saldo $…, Saldo pendiente $…, Saldo a favor o Sin cargos registrados.
- Los importes salen de la misma fuente que el detalle de la orden.

**Panel lateral Presupuestos Premium 7.0**, que se abre al pulsar la columna anterior:
- estado y código del presupuesto, fecha de envío y de decisión;
- detalle de servicios, repuestos y productos;
- subtotal, IVA, total y aprobado;
- total, abonado y pendiente, con la barra de avance de pago (el mismo componente del detalle de la orden);
- anticipos de proformas vinculadas, que se cobran aparte;
- **Registrar abono**, que abre el diálogo de pago existente, con su confirmación y sus permisos;
- historial de pagos y de aprobaciones;
- **WhatsApp**, que abre el compositor con la plantilla «Presupuesto pendiente». Nunca envía solo. Igual que antes, es solo para administración y mientras el presupuesto espera la decisión del cliente;
- **Copiar enlace** de seguimiento. Pide confirmación antes de crearlo si no existe;
- **Ver PDF** y **Descargar PDF**;
- abrir o editar el presupuesto completo.

Se cierra con Escape, con el botón ✕ o pulsando fuera.

**Prioridad y equipos:**
- La prioridad alta tiene una línea lateral ámbar y una bandera; la urgente, una línea roja.
- Los equipos múltiples se muestran como «Equipo 1/2», junto al estado general de la orden (por ejemplo, entrega parcial).

**Acciones:**
- Ver, Historial con su contador, QR, Imprimir y «Más» (elipsis) en pantallas pequeñas. «Más» incluye también «Presupuesto y pago».
- Todos tienen descripción emergente, nombre accesible y foco visible.

**Tiempo real:**
- Las filas con movimientos nuevos se resaltan unos segundos.
- Mientras se usa la tabla, los cambios esperan y se aplican al soltarla, sin saltos ni recargas.

**Responsive:**
- A 1366×768 se ven 4 órdenes.
- En tableta, el técnico pasa bajo el cliente y las acciones secundarias van al menú «Más».
- En móvil, cada orden es una tarjeta.
- No hay desplazamiento horizontal de 1920 a 320 px.

## Archivos

- `local/tracking_board.py`: etapas `steps` y su color, la vista `hoy`, búsqueda por `d.code`, `device_code` y `quote.id`. Se conserva `stages`, que usan otros módulos.
- `local/static/app.js`: tabla de siete columnas, indicadores, barra, `trk8Steps`, `trk8Money` y `quoteDrawer`. Además, `paymentDialog` acepta `done` para refrescar el panel.
- `local/static/app.css`: bloque «Seguimiento de Órdenes 8.0», acotado a `.trk8` y `dialog.qp7-drawer`.
- `local/tests/test_tracking_premium_80.py`: pruebas con datos ficticios.

## Pruebas

Las pruebas usan una base temporal con datos ficticios y comprueban:
- las etapas, con su evidencia y su color, y la vista «Entregadas hoy»;
- los cuatro indicadores y sus filtros;
- la barra en una línea;
- las siete columnas;
- los segmentos de 6 px;
- la bandera de prioridad y «Equipo 1/2»;
- los estados de presupuesto y pago;
- el panel lateral: detalle, totales, PDF, WhatsApp según su regla, abono e historial;
- el historial de la fila;
- la navegación con teclado;
- que no haya desbordamiento en seis anchos ni errores de consola;
- que no cambien órdenes ni presupuestos.

Las capturas están en `respaldos-ordenes-pro/capturas/seguimiento-80/`.
