"""Payment & Balance Premium 4.0 · Refund & Credit Control: solicitud → aprobación o rechazo de devoluciones.

- Solicita el personal (técnico o administración); decide solo administración, con motivo obligatorio al rechazar.
- El importe nunca supera lo disponible del pago original: su valor menos las devoluciones aprobadas y las solicitudes pendientes de ese
  mismo pago. El servidor lo vuelve a comprobar al aprobar (dentro de la misma transacción).
- Aprobar registra una devolución NUEVA con `equipment.add_payment` (caja, recibo y saldo como cualquier devolución); el pago original
  no se modifica. Una devolución financiera no es una nota de crédito: si el pago tiene factura autorizada, se avisa para evaluarla aparte.
- Mientras la migración 146 no esté aplicada, nada cambia (la devolución directa de administración sigue igual)."""
import re

import equipment

STATUS = {'pendiente': 'Pendiente de aprobación', 'aprobada': 'Aprobada', 'rechazada': 'Rechazada', 'anulada': 'Anulada'}
KEY = re.compile(r'[A-Za-z0-9-]{16,64}')


class RefundError(Exception):
    def __init__(self, message, status=400, fields=None):
        super().__init__(message)
        self.status, self.fields = status, fields or {}


def installed(c):
    return bool(c.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='payment_refund_requests'").fetchone())


def code(row_id):
    return 'DV-%06d' % row_id


def _payment(c, order_id, payment_id):
    """El pago debe ser de este equipo o un pago general de su misma orden, no anulado y de tipo pago."""
    main = equipment.root(c, order_id)
    pay = c.execute('SELECT * FROM order_payments WHERE id=?', (payment_id,)).fetchone()
    if not main or not pay or (pay['order_id'], pay['scope']) not in ((order_id, 'equipo'), (main['id'], 'general')):
        raise RefundError('Pago no disponible para esta orden.', 404)
    if pay['voided_at'] or pay['kind'] != 'pago':
        raise RefundError('Solo se devuelve un pago vigente (no anulado ni devolución).', 409)
    return pay


def available(c, payment):
    used = c.execute("SELECT COALESCE(SUM(amount_cents),0) FROM payment_refund_requests WHERE payment_id=? AND status IN ('pendiente','aprobada')",
                     (payment['id'],)).fetchone()[0]
    return max(0, payment['amount_cents'] - used)


def _cents(value):
    text = str(value or '').strip()
    if not re.fullmatch(r'\d{1,7}([.,]\d{1,2})?', text):
        return None
    whole, _, frac = text.replace(',', '.').partition('.')
    return int(whole) * 100 + int((frac + '00')[:2])


def request(c, order_id, data, user, now):
    if user['role'] not in ('administrador', 'tecnico'):
        raise RefundError('Acceso no permitido.', 403)
    key = str(data.get('request_key', '')).strip()
    if key and not KEY.fullmatch(key):
        raise RefundError('Solicitud no válida. Recarga la página e inténtalo nuevamente.')
    if key:
        same = c.execute('SELECT * FROM payment_refund_requests WHERE request_key=?', (key,)).fetchone()
        if same:
            return dict(same, code=code(same['id']), duplicate=True)
    payment_id = str(data.get('payment_id', ''))
    if not payment_id.isdigit():
        raise RefundError('Elige el pago original.', fields={'payment_id': 'Pago obligatorio.'})
    pay = _payment(c, order_id, int(payment_id))
    cents = _cents(data.get('amount'))
    if not cents:
        raise RefundError('Indica un importe mayor que cero con hasta dos decimales.', fields={'amount': 'Importe no válido.'})
    left = available(c, pay)
    if cents > left:
        raise RefundError('La devolución supera lo disponible del pago original (%s).' % equipment.usd(left), fields={'amount': 'Importe no válido.'})
    method = str(data.get('method', '')).strip()
    if method not in equipment.METHODS:
        raise RefundError('Indica cómo se devolverá el dinero.', fields={'method': 'Forma de devolución obligatoria.'})
    reason = re.sub(r'\s+', ' ', str(data.get('reason', ''))).strip()
    if not 5 <= len(reason) <= 300:
        raise RefundError('Indica el motivo de la devolución (entre 5 y 300 caracteres).', fields={'reason': 'Motivo obligatorio.'})
    rid = c.execute('INSERT INTO payment_refund_requests(order_id,payment_id,amount_cents,method,reason,requested_by,requested_at,request_key) VALUES (?,?,?,?,?,?,?,?)',
                    (order_id, pay['id'], cents, method, reason, user['id'], now.isoformat(timespec='seconds'), key or None)).lastrowid
    return dict(c.execute('SELECT * FROM payment_refund_requests WHERE id=?', (rid,)).fetchone(), code=code(rid))


def decide(c, order_id, request_id, data, user, now):
    """Aprueba (registra la devolución) o rechaza con motivo. Solo administración; una solicitud decidida no vuelve a cambiar."""
    if user['role'] != 'administrador':
        raise RefundError('Solo administración aprueba o rechaza devoluciones.', 403)
    row = c.execute('SELECT * FROM payment_refund_requests WHERE id=? AND order_id=?', (request_id, order_id)).fetchone()
    if not row:
        raise RefundError('Solicitud no disponible.', 404)
    if row['status'] != 'pendiente':
        raise RefundError('Esta solicitud ya fue %s.' % STATUS[row['status']].lower(), 409)
    action, stamp = str(data.get('action', '')), now.isoformat(timespec='seconds')
    note = re.sub(r'\s+', ' ', str(data.get('reason', ''))).strip()
    if action == 'reject':
        if not 5 <= len(note) <= 300:
            raise RefundError('Indica el motivo del rechazo (entre 5 y 300 caracteres).', fields={'reason': 'Motivo obligatorio.'})
        done = c.execute("UPDATE payment_refund_requests SET status='rechazada',decided_by=?,decided_at=?,decision_reason=? WHERE id=? AND status='pendiente'",
                         (user['id'], stamp, note, row['id'])).rowcount
        if not done:
            raise RefundError('La solicitud cambió mientras tanto. Recarga la orden.', 409)
        return {'status': 'rechazada', 'code': code(row['id'])}
    if action != 'approve':
        raise RefundError('Acción no válida.')
    pay = _payment(c, order_id, row['payment_id'])
    # Se libera la propia solicitud del cálculo para comprobar de nuevo que no excede lo disponible del pago.
    others = c.execute("SELECT COALESCE(SUM(amount_cents),0) FROM payment_refund_requests WHERE payment_id=? AND status IN ('pendiente','aprobada') AND id<>?",
                       (pay['id'], row['id'])).fetchone()[0]
    if row['amount_cents'] > pay['amount_cents'] - others:
        raise RefundError('La devolución ya no cabe en lo disponible del pago original.', 409)
    status, payload = equipment.add_payment(c, order_id, {
        'kind': 'devolucion', 'scope': pay['scope'], 'amount': '%d,%02d' % divmod(row['amount_cents'], 100), 'method': row['method'],
        'note': ('Devolución %s aprobada. Motivo: %s' % (code(row['id']), row['reason']))[:300],
        'request_key': 'refund-request-%08d-ok' % row['id']}, user, now)
    if status >= 300:
        raise RefundError(payload.get('error') or 'No se pudo registrar la devolución.', status, payload.get('fields'))
    done = c.execute("UPDATE payment_refund_requests SET status='aprobada',decided_by=?,decided_at=?,decision_reason=?,refund_payment_id=? WHERE id=? AND status='pendiente'",
                     (user['id'], stamp, note, payload['id'], row['id'])).rowcount
    if not done:
        raise RefundError('La solicitud cambió mientras tanto. Recarga la orden.', 409)
    invoiced = c.execute("SELECT 1 FROM invoices WHERE source_kind='orden' AND source_id=? AND status='autorizado'", (order_id,)).fetchone() \
        if c.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='invoices'").fetchone() else None
    return {'status': 'aprobada', 'code': code(row['id']), 'refund_payment_id': payload['id'],
            'tax_note': 'La orden tiene una factura autorizada por el SRI: evalúa si corresponde una nota de crédito (es una operación aparte).' if invoiced else ''}


def listing(c, order_id):
    if not installed(c):
        return None
    rows = c.execute("SELECT r.*,COALESCE(a.name,'') requested_name,COALESCE(b.name,'') decided_name FROM payment_refund_requests r LEFT JOIN users a ON a.id=r.requested_by "
                     "LEFT JOIN users b ON b.id=r.decided_by WHERE r.order_id=? ORDER BY r.id DESC", (order_id,)).fetchall()
    return [dict(r, code=code(r['id']), status_label=STATUS[r['status']]) for r in rows]
