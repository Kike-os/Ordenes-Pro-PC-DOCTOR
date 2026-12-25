"""Notification Center Premium 6.0: avisos de los módulos que antes no notificaban (inventario, caja, facturación electrónica, ventas y seguridad).

Solo lectura: cuenta situaciones reales registradas en cada módulo y las entrega al mismo `alert()` de `notifications.build`, que les da clave estable
(día y cantidad), lectura por persona y ciclo de vida (una alerta se resuelve cuando la causa desaparece, no al leerla). Cada fuente es independiente: si
una tabla todavía no existe en una instalación (migración pendiente) esa fuente se omite sin afectar a las demás. Nunca crea, cambia ni envía nada."""
from datetime import timedelta

CASH_OPEN_HOURS = 14          # una caja abierta más de un turno largo probablemente quedó sin cerrar
INVOICE_WAIT_HOURS = 2        # una factura enviada al SRI que sigue sin autorización pasado este tiempo requiere revisión
LOGIN_WINDOW_MINUTES = 60
LOGIN_FAILED_LIMIT = 10       # intentos fallidos en la ventana que se consideran actividad sospechosa


def _iso(moment):
    return moment.isoformat(timespec='seconds')


def _count(c, sql, args=()):
    return c.execute(sql, args).fetchone()[0] or 0


def _safe(run):
    try:
        run()
    except Exception as error:  # tabla o columna ausente en esta instalación: la fuente se omite
        print('fuente de avisos', run.__name__, type(error).__name__, flush=True)


def detect(c, user, now, alert, plural):
    """Añade las alertas de los módulos administrativos. Solo administración (datos financieros y de seguridad)."""
    if user['role'] != 'administrador':
        return

    def inventory_low():
        import inventory
        n = inventory.alert_count(c)
        alert('inventory-low', n, 'status', 'warning', plural(n, 'artículo con existencia baja', 'artículos con existencia baja'),
              'Agotados o por debajo del mínimo configurado.', '#inventory')

    def cash_open():
        n = _count(c, "SELECT COUNT(*) FROM cash_sessions WHERE status IN ('abierta','arqueo') AND opened_at<?", (_iso(now - timedelta(hours=CASH_OPEN_HOURS)),))
        alert('cash-open', n, 'payment', 'warning', plural(n, 'caja abierta desde hace más de %d horas' % CASH_OPEN_HOURS, 'cajas abiertas desde hace más de %d horas' % CASH_OPEN_HOURS),
              'Revisa el cierre del turno en Caja.', '#cash')

    def cash_difference():
        n = _count(c, "SELECT COUNT(*) FROM cash_session_closings WHERE difference_cents<>0 AND closed_at>=?", (_iso(now - timedelta(days=7)),))
        alert('cash-difference', n, 'payment', 'warning', plural(n, 'cierre de caja con diferencia', 'cierres de caja con diferencia'), 'Últimos 7 días. Revisa el motivo registrado.', '#cash')

    def invoices_rejected():
        n = _count(c, "SELECT COUNT(*) FROM invoices WHERE status='rechazado' AND updated_at>=?", (_iso(now - timedelta(days=30)),))
        alert('invoice-rejected', n, 'alert', 'error', plural(n, 'factura rechazada por el SRI', 'facturas rechazadas por el SRI'), 'Últimos 30 días. Revisa el motivo y corrige el comprobante.', '#invoicing')

    def invoices_waiting():
        n = _count(c, "SELECT COUNT(*) FROM invoices WHERE status IN ('pendiente','enviado') AND emitted_at<>'' AND emitted_at<?", (_iso(now - timedelta(hours=INVOICE_WAIT_HOURS)),))
        alert('invoice-waiting', n, 'alert', 'warning', plural(n, 'factura sin autorización del SRI', 'facturas sin autorización del SRI'),
              'Enviadas hace más de %d horas.' % INVOICE_WAIT_HOURS, '#invoicing')

    def azur_errors():
        n = _count(c, "SELECT COUNT(DISTINCT invoice_id) FROM azur_operations a WHERE a.result='error' AND a.created_at>=? AND NOT EXISTS "
                      "(SELECT 1 FROM azur_operations b WHERE b.invoice_id=a.invoice_id AND b.result='ok' AND b.id>a.id)", (_iso(now - timedelta(days=7)),))
        alert('invoice-provider', n, 'alert', 'warning', plural(n, 'comprobante con error en AZUR', 'comprobantes con error en AZUR'), 'Últimos 7 días, sin un reintento correcto posterior.', '#invoicing')

    def sales_overdue():
        n = _count(c, "SELECT COUNT(*) FROM sales_requests WHERE status IN ('solicitado','pedido_proveedor') AND expected_at<>'' AND expected_at<?", (now.date().isoformat(),))
        alert('sales-overdue', n, 'status', 'warning', plural(n, 'pedido de venta atrasado', 'pedidos de venta atrasados'), 'La fecha prevista de llegada ya pasó.', '#sales')

    def login_failures():
        n = _count(c, "SELECT COUNT(*) FROM login_attempt_events WHERE result IN ('failed','limited') AND created_at>=?", (int((now - timedelta(minutes=LOGIN_WINDOW_MINUTES)).timestamp()),))   # segundos Unix
        alert('login-failures', n if n >= LOGIN_FAILED_LIMIT else 0, 'alert', 'warning', plural(n, 'intento de acceso fallido en la última hora', 'intentos de acceso fallidos en la última hora'),
              'Posible actividad sospechosa. Revisa la seguridad de las cuentas.', '#settings?tab=security')

    def privacy_alerts():
        n = _count(c, "SELECT COUNT(*) FROM privacy_security_alerts WHERE status IN ('open','acknowledged')")
        alert('privacy-alerts', n, 'alert', 'warning', plural(n, 'alerta de privacidad abierta', 'alertas de privacidad abiertas'), 'Privacy Guard: revisa y resuelve cada caso.', '#settings?tab=privacy')

    for source in (inventory_low, cash_open, cash_difference, invoices_rejected, invoices_waiting, azur_errors, sales_overdue, login_failures, privacy_alerts):
        _safe(source)
