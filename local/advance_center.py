"""ADI Financial Management 5.0 · ADI Advance Payments 5.0: centro de anticipos y devoluciones autorizadas.

Regla de negocio confirmada por administración (02/12/2026): el anticipo NO se factura al recibirlo; se entrega un recibo interno. La
factura se emite cuando el cliente completa el pago y cruza los anticipos (venta $50, abono $20 → recibo; paga $30 → factura de $50).

- Los anticipos siguen registrándose en su proforma (`proformas.add_advance`, con su límite, idempotencia y registro bancario).
- Estado derivado, nunca editable: pendiente de confirmación (transferencia sin verificar), disponible, aplicado (la proforma ya tiene
  factura emitida), devuelto parcial o total, revertido (anulado).
- Devoluciones: solo administración, con motivo y confirmación; atómicas (la base impide devolver más que el saldo, también con
  solicitudes simultáneas); en efectivo salen como egreso de la caja abierta; no se modifican ni se eliminan.
- Importes en centavos enteros. Si la tabla de devoluciones no está aplicada, todo funciona como antes y las devoluciones no se ofrecen.
"""
import re
import sqlite3

import banking
import cash_sessions

STATES = {'pendiente': 'Pendiente de confirmación', 'disponible': 'Disponible', 'aplicado': 'Aplicado a la factura',
          'devuelto_parcial': 'Devuelto parcialmente', 'devuelto_total': 'Devuelto totalmente', 'revertido': 'Revertido (anulado)'}
REFUND_METHODS = {'efectivo': 'Efectivo', 'transferencia': 'Transferencia', 'deposito': 'Depósito'}
EMITTED = ('pendiente', 'enviado', 'autorizado')


class AdvanceError(Exception):
    def __init__(self, message, status=400, fields=None):
        super().__init__(message)
        self.status, self.fields = status, fields or {}


def refunds_ready(c):
    return bool(c.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='advance_refunds'").fetchone())


def refunded_sql(c, alias='a'):
    """Expresión SQL con lo devuelto de cada anticipo (0 si la tabla aún no está aplicada)."""
    return ('(SELECT COALESCE(SUM(r.amount_cents),0) FROM advance_refunds r WHERE r.advance_id=%s.id)' % alias) if refunds_ready(c) else '0'


def _applied_sql(alias='a'):
    return ("EXISTS (SELECT 1 FROM invoices i WHERE i.source_kind='proforma' AND i.source_id=%s.proforma_id AND i.status IN ('pendiente','enviado','autorizado'))" % alias)


def _state(row):
    if row['voided_at']:
        return 'revertido'
    if row['refunded'] >= row['amount_cents']:
        return 'devuelto_total'
    if row['applied']:
        return 'aplicado'
    if row['transfer_status'] == 'pendiente':
        return 'pendiente'
    return 'devuelto_parcial' if row['refunded'] else 'disponible'


def listing(c, f):
    """Anticipos con su estado, saldo disponible y totales. Filtros: q (cliente, código o proforma), state."""
    refunded = refunded_sql(c)
    q = str(f.get('q', '') or '').strip().lower()[:60]
    where, args = [], []
    if q:
        where.append("(lower(a.code) LIKE ? OR lower(COALESCE(k.name,'')) LIKE ? OR lower(COALESCE(p.code,'')) LIKE ?)")
        args += ['%' + q + '%'] * 3
    rows = c.execute('SELECT a.id,a.code,a.amount_cents,a.method,a.reference,a.paid_at,a.voided_at,a.void_reason,a.proforma_id,a.client_id,COALESCE(k.name,\'\') client,'
                     "COALESCE(p.code,'') proforma," + refunded + ' refunded,' + _applied_sql() + ' applied,'
                     '(SELECT t.status FROM bank_transfers t WHERE t.advance_id=a.id ORDER BY t.id DESC LIMIT 1) transfer_status '
                     'FROM advances a LEFT JOIN clients k ON k.id=a.client_id LEFT JOIN proformas p ON p.id=a.proforma_id'
                     + (' WHERE ' + ' AND '.join(where) if where else '') + ' ORDER BY a.id DESC LIMIT 500', args).fetchall()
    items, totals = [], {key: {'count': 0, 'cents': 0} for key in STATES}
    want = str(f.get('state', '') or '')
    for r in rows:
        state = _state(r)
        balance = 0 if state in ('revertido', 'aplicado') else r['amount_cents'] - r['refunded']
        totals[state]['count'] += 1
        totals[state]['cents'] += balance if state in ('disponible', 'devuelto_parcial', 'pendiente') else r['amount_cents'] - (r['refunded'] if state != 'revertido' else 0)
        if want and want != state:
            continue
        items.append({'id': r['id'], 'code': r['code'], 'client': r['client'], 'client_id': r['client_id'], 'proforma': r['proforma'], 'proforma_id': r['proforma_id'],
                      'amount_cents': r['amount_cents'], 'refunded_cents': r['refunded'], 'balance_cents': balance, 'method': r['method'], 'reference': r['reference'],
                      'paid_at': r['paid_at'], 'state': state, 'state_label': STATES[state], 'void_reason': r['void_reason'],
                      'can_refund': refunds_ready(c) and state in ('disponible', 'devuelto_parcial', 'pendiente') and balance > 0})
    available = sum(v['cents'] for k, v in totals.items() if k in ('disponible', 'devuelto_parcial'))
    return {'items': items, 'totals': totals, 'available_cents': available, 'states': STATES, 'refund_methods': REFUND_METHODS,
            'refunds_ready': refunds_ready(c), 'rule': 'El anticipo no se factura al recibirlo: se cruza con la factura cuando el cliente completa el pago.'}


def refunds_of(c, advance_id):
    if not refunds_ready(c):
        return []
    return [dict(r) for r in c.execute("SELECT r.code,r.amount_cents,r.method,r.reference,r.reason,r.created_at,COALESCE(u.name,'') authorized "
                                       'FROM advance_refunds r LEFT JOIN users u ON u.id=r.authorized_by WHERE r.advance_id=? ORDER BY r.id', (advance_id,))]


def refund(c, user, data, now):
    """Devolución autorizada (parcial o total) de un anticipo que todavía no se aplicó a una factura."""
    if user['role'] != 'administrador':
        raise AdvanceError('Solo administración autoriza devoluciones de anticipos.', 403)
    if not refunds_ready(c):
        raise AdvanceError('Las devoluciones de anticipos requieren aplicar la migración 142 desde Sistema.', 409)
    if str(data.get('confirm', '')) != '1':
        raise AdvanceError('Confirma la devolución después de revisarla.', 400)
    key = str(data.get('request_key', '') or '').strip()
    if key:
        if not re.fullmatch(r'[A-Za-z0-9-]{16,64}', key):
            raise AdvanceError('Solicitud no válida. Recarga la página.', 400)
        same = c.execute('SELECT id,code FROM advance_refunds WHERE request_key=?', (key,)).fetchone()
        if same:
            return {'id': same['id'], 'code': same['code'], 'repeated': True}
    aid = str(data.get('advance_id', ''))
    row = c.execute('SELECT a.*,' + refunded_sql(c) + ' refunded,' + _applied_sql() + " applied,COALESCE(k.name,'') client FROM advances a LEFT JOIN clients k ON k.id=a.client_id WHERE a.id=?",
                    (int(aid),)).fetchone() if aid.isdigit() else None
    if not row:
        raise AdvanceError('Anticipo no disponible.', 404)
    if row['voided_at']:
        raise AdvanceError('El anticipo está anulado: no tiene saldo para devolver.', 409)
    if row['applied']:
        raise AdvanceError('El anticipo ya se aplicó a una factura emitida: la devolución se hace con una nota de crédito.', 409)
    balance = row['amount_cents'] - row['refunded']
    try:
        amount = cash_sessions.cents_of(data.get('amount', ''))
    except cash_sessions.CashError as error:
        raise AdvanceError(str(error), 400, error.fields)
    if amount > balance:
        raise AdvanceError('La devolución supera el saldo del anticipo (%s).' % cash_sessions.usd(balance), 400, {'amount': 'Mayor que el saldo.'})
    method = str(data.get('method', ''))
    if method not in REFUND_METHODS:
        raise AdvanceError('Elige cómo se devuelve el dinero.', 400, {'method': 'Forma no válida.'})
    reason = re.sub(r'\s+', ' ', str(data.get('reason', '') or '')).strip()
    if not 10 <= len(reason) <= 300:
        raise AdvanceError('Indica el motivo de la devolución (10 caracteres como mínimo).', 400, {'reason': 'Motivo obligatorio.'})
    reference = re.sub(r'\s+', ' ', str(data.get('reference', '') or '')).strip()[:60]
    account_id, movement = None, None
    if method != 'efectivo':
        try:
            account_id = banking.get(c, data.get('bank_account_id'), active=True)['id']
        except banking.BankError:
            raise AdvanceError('Elige la cuenta desde la que se devuelve.', 400, {'bank_account_id': 'Cuenta no disponible.'})
        if len(reference) < 3:
            raise AdvanceError('Indica la referencia de la transferencia o el depósito.', 400, {'reference': 'Referencia obligatoria.'})
    nid, code = banking.next_code(c, 'advance_refunds', 'DA')
    if method == 'efectivo':
        session = cash_sessions.current_for(c, user)
        if not session:
            raise AdvanceError('Abre tu caja para devolver en efectivo.', 409)
        try:
            movement, _ = cash_sessions.add_movement(c, user, {'session_id': session, 'direction': 'egreso', 'kind': 'devolucion', 'method': 'efectivo',
                                                              'amount': '%d.%02d' % divmod(amount, 100), 'concept': ('Devolución de anticipo %s (%s)' % (row['code'], code))[:200],
                                                              'beneficiary': (row['client'] or 'Cliente')[:160], 'document': row['code'], 'note': reason[:300]}, now)
        except cash_sessions.CashError as error:
            raise AdvanceError(str(error), error.status, error.fields)
    try:
        # Una sola sentencia: inserta solo si el anticipo sigue vigente y el importe cabe en su saldo en ese instante (dos solicitudes
        # simultáneas no pueden devolver juntas más que el anticipo). Si no inserta, se deshace todo, incluido el egreso de caja.
        done = c.execute('INSERT INTO advance_refunds(id,code,advance_id,amount_cents,method,bank_account_id,reference,reason,cash_movement_id,authorized_by,request_key,created_at) '
                         "SELECT ?,?,a.id,?,?,?,?,?,?,?,?,? FROM advances a WHERE a.id=? AND a.voided_at='' "
                         'AND ? <= a.amount_cents-(SELECT COALESCE(SUM(r.amount_cents),0) FROM advance_refunds r WHERE r.advance_id=a.id)',
                         (nid, code, amount, method, account_id, reference, reason, movement, user['id'], key or None, now.isoformat(timespec='seconds'), row['id'], amount)).rowcount
    except sqlite3.IntegrityError:
        raise AdvanceError('Esta devolución ya se registró o cambió mientras se guardaba. Recarga la página.', 409)
    if done != 1:
        raise AdvanceError('La devolución supera el saldo del anticipo.', 409)
    if row['proforma_id']:
        import proformas
        proformas.event(c, row['proforma_id'], 'anticipo_devuelto', 'Devolución %s del anticipo %s: %s en %s. Motivo: %s' % (
            code, row['code'], cash_sessions.usd(amount), REFUND_METHODS[method].lower(), reason), now, user)
    return {'id': nid, 'code': code, 'balance_cents': balance - amount, 'cash_movement_id': movement}
