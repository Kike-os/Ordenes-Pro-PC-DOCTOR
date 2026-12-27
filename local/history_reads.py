"""Historial Inteligente Premium 6.0: movimientos del historial pendientes de leer, por usuario y orden.

Reglas:
- Solo cuenta lo que el usuario todavía no leyó: los movimientos posteriores al último que vio en el panel del historial.
- Los movimientos anteriores a la instalación cuentan como leídos (línea base guardada en `system_state` la primera vez): nunca se
  notifican como novedades.
- Las acciones del propio usuario no le generan pendientes.
- Una orden entregada no tiene pendientes para nadie. Si se reabre, solo cuentan los movimientos posteriores a su última entrega.
  Cada equipo de una orden con varios equipos es su propia orden: en una entrega parcial, los equipos pendientes siguen activos.
- Leer solo guarda el último evento leído (nunca uno posterior al cargado en el panel). El historial no se modifica ni se borra.
Sin la tabla `order_history_reads` (migración 154 sin aplicar), todo responde «no disponible» y el historial funciona igual."""
import sqlite3

BASELINE_KEY = 'history_reads_baseline'


def _missing(error):
    return 'no such table' in str(error).lower() or 'order_history_reads' in str(error).lower()


def available(c):
    try:
        c.execute('SELECT 1 FROM order_history_reads LIMIT 1').fetchone()
        return True
    except sqlite3.Error as error:
        if _missing(error):
            return False
        raise


def baseline(c):
    """Último evento existente cuando se empezó a contar (se fija una sola vez). Lo anterior cuenta como leído."""
    row = c.execute('SELECT value FROM system_state WHERE key=?', (BASELINE_KEY,)).fetchone()
    if row:
        try:
            return int(row[0])
        except (TypeError, ValueError):
            return 0
    top = c.execute('SELECT COALESCE(MAX(id),0) FROM order_history').fetchone()[0]
    c.execute('INSERT OR IGNORE INTO system_state(key,value) VALUES (?,?)', (BASELINE_KEY, str(int(top))))
    row = c.execute('SELECT value FROM system_state WHERE key=?', (BASELINE_KEY,)).fetchone()
    return int(row[0])


def _delivered_label(c):
    row = c.execute("SELECT label FROM statuses WHERE code='entregado'").fetchone()
    return row[0] if row else 'Entregado'


# Pendiente = posterior a la línea base, a lo leído por el usuario y a la última entrega; no hecho por el propio usuario; orden no entregada.
UNREAD = ("FROM order_history h JOIN orders o ON o.id=h.order_id LEFT JOIN order_history_reads r ON r.order_id=h.order_id AND r.user_id=? "
          "WHERE o.status!='entregado' AND h.id>? AND h.id>COALESCE(r.last_event_id,0) AND COALESCE(h.actor_id,0)!=? "
          "AND h.id>COALESCE((SELECT MAX(d.id) FROM order_history d WHERE d.order_id=h.order_id AND d.status_label=?),0)")


def counts(c, user_id, order_ids):
    """{order_id: pendientes} para las órdenes indicadas; None si la migración no está aplicada."""
    ids = sorted({int(x) for x in order_ids})
    if not ids:
        return {}
    if not available(c):
        return None
    base, label = baseline(c), _delivered_label(c)
    out = {oid: 0 for oid in ids}
    marks = ','.join('?' for _ in ids)
    for row in c.execute('SELECT h.order_id,COUNT(*) ' + UNREAD + ' AND h.order_id IN (' + marks + ') GROUP BY h.order_id', (user_id, base, user_id, label, *ids)):
        out[row[0]] = row[1]
    return out


def state(c, user_id, order_id):
    """Estado del historial de una orden para el panel: total, pendientes (y cuáles), último leído y si la orden está entregada."""
    total = c.execute('SELECT COUNT(*) FROM order_history WHERE order_id=?', (order_id,)).fetchone()[0]
    delivered = (c.execute('SELECT status FROM orders WHERE id=?', (order_id,)).fetchone() or ['']) [0] == 'entregado'
    if not available(c):
        return {'available': False, 'total': total, 'unread': 0, 'unread_ids': [], 'last_read_id': 0, 'read_at': '', 'delivered': delivered}
    base, label = baseline(c), _delivered_label(c)
    ids = [row[0] for row in c.execute('SELECT h.id ' + UNREAD + ' AND h.order_id=? ORDER BY h.id', (user_id, base, user_id, label, order_id))]
    read = c.execute('SELECT last_event_id,read_at FROM order_history_reads WHERE user_id=? AND order_id=?', (user_id, order_id)).fetchone()
    return {'available': True, 'total': total, 'unread': len(ids), 'unread_ids': ids, 'last_read_id': read[0] if read else 0,
            'read_at': read[1] if read else '', 'delivered': delivered}


class ReadError(ValueError):
    def __init__(self, message, status=400):
        super().__init__(message)
        self.status = status


def mark(c, user_id, order_id, last_event_id, now):
    """Marca como leído hasta `last_event_id` (el último evento cargado en el panel). Nunca retrocede ni marca eventos posteriores."""
    try:
        last = int(last_event_id)
    except (TypeError, ValueError):
        raise ReadError('Movimiento inválido.')
    if not c.execute('SELECT 1 FROM orders WHERE id=?', (order_id,)).fetchone():
        raise ReadError('Orden no disponible.', 404)
    if last <= 0 or not c.execute('SELECT 1 FROM order_history WHERE id=? AND order_id=?', (last, order_id)).fetchone():
        raise ReadError('El movimiento no pertenece a esta orden.')
    if not available(c):
        raise ReadError('La lectura del historial se activa al aplicar la migración 154 desde Sistema.', 409)
    c.execute('INSERT INTO order_history_reads(user_id,order_id,last_event_id,read_at) VALUES (?,?,?,?) '
              'ON CONFLICT(user_id,order_id) DO UPDATE SET last_event_id=MAX(order_history_reads.last_event_id,excluded.last_event_id),read_at=excluded.read_at',
              (user_id, order_id, last, now.isoformat(timespec='seconds')))
    return state(c, user_id, order_id)
