"""Smart Payment Delivery 4.0 — condiciones de pago, cuentas autorizadas y comprobantes del cliente por presupuesto.

No hay un segundo administrador bancario ni una segunda contabilidad: las cuentas son las de `bank_accounts`, los archivos van a
`payment_files`, y el dinero solo entra por `equipment.add_payment` + `banking.transfer_action` cuando administración lo confirma.
Recibir un comprobante no acredita nada. El estado del pago se calcula siempre a partir de los registros reales y es independiente
del estado del presupuesto y del de la reparación. Todo importe se maneja en centavos enteros."""
import hashlib
import re
from datetime import date, datetime, timedelta
from email import policy
from email.parser import BytesParser

import banking
import quotes

MODES = {'sin_anticipo': 'Sin anticipo', 'porcentaje': 'Porcentaje del total', 'importe': 'Importe fijo', 'total': 'Pago total'}
STATES = {'sin_anticipo': 'Sin anticipo requerido', 'pendiente': 'Pendiente de anticipo', 'comprobante_recibido': 'Comprobante recibido', 'en_validacion': 'En validación',
          'parcial': 'Pago parcial confirmado', 'anticipo_confirmado': 'Anticipo confirmado', 'total_confirmado': 'Pago total confirmado', 'comprobante_rechazado': 'Comprobante rechazado'}
PROOF_STATUS = {'recibido': 'Comprobante recibido', 'validacion': 'En validación', 'confirmado': 'Pago confirmado', 'rechazado': 'Comprobante rechazado'}
FILE_TYPES = {'image/jpeg': b'\xff\xd8\xff', 'image/png': b'\x89PNG\r\n\x1a\n', 'application/pdf': b'%PDF-'}
EXTENSIONS = {'image/jpeg': 'jpg', 'image/png': 'png', 'application/pdf': 'pdf'}
FILE_LIMIT = 3 * 1024 * 1024
BODY_LIMIT = FILE_LIMIT + 60000
MAX_OPEN = 5
PAY_DAYS = 60   # el enlace de un presupuesto aprobado sirve para pagar durante este plazo
REMINDER_KEY = 'payment_reminder_days'
ADVANCE_TEXT = (
    'Para continuar con el servicio técnico solicitado o proceder con la adquisición de los repuestos correspondientes, es necesario realizar la aprobación del presupuesto y efectuar el depósito o anticipo indicado.',
    'Una vez realizada la transferencia, deberá adjuntar el comprobante de pago mediante el enlace proporcionado.',
    'Nuestro departamento administrativo verificará la transacción y, una vez confirmado el pago requerido, se autorizará la continuación del servicio.',
    'Agradecemos su confianza en PC-DOCTOR S.A.')
TABLES = ('payment_terms', 'payment_terms_accounts', 'payment_terms_events', 'payment_proofs', 'payment_exceptions')


class PaymentError(ValueError):
    def __init__(self, message, status=400, fields=None):
        super().__init__(message)
        self.status, self.fields = status, fields or {}


def installed(c):
    """La migración 141 se aplica desde Sistema: mientras no exista, todo sigue como antes."""
    return c.execute("SELECT COUNT(*) FROM sqlite_master WHERE type='table' AND name IN (%s)" % ','.join('?' * len(TABLES)), TABLES).fetchone()[0] == len(TABLES)


def stamp(now):
    return now.isoformat(timespec='seconds')


def text(value, limit):
    return re.sub(r'\s+', ' ', str(value or '')).strip()[:limit]


def usd(cents):
    return quotes.usd(cents)


# ---- Condiciones -------------------------------------------------------------------------------------------------------------------

def terms(c, kind, doc_id):
    if not installed(c):
        return None
    row = c.execute('SELECT * FROM payment_terms WHERE doc_kind=? AND doc_id=?', (kind, doc_id)).fetchone()
    return dict(row) if row else None


def event(c, terms_id, name, detail, now, user=None, actor=''):
    c.execute('INSERT INTO payment_terms_events(terms_id,event,detail,actor_id,actor,created_at) VALUES (?,?,?,?,?,?)',
              (terms_id, name, detail[:600], user['id'] if user else None, user['name'] if user else actor, stamp(now)))


def usable_accounts(c):
    """Cuentas que se pueden ofrecer: activas y verificadas por administración en el catálogo central."""
    return [a for a in banking.listing(c, True) if a['verified']]


def accounts(c, kind, doc_id):
    """Cuentas elegidas para el documento que HOY siguen activas y verificadas, la principal primero."""
    found = terms(c, kind, doc_id)
    if not found:
        return []
    rows = c.execute('SELECT b.*,t.is_main FROM payment_terms_accounts t JOIN bank_accounts b ON b.id=t.account_id WHERE t.terms_id=? AND b.active=1 AND b.verified=1 '
                     'ORDER BY t.is_main DESC,t.position', (found['id'],)).fetchall()
    out = [dict(banking.public(r), is_main=bool(r['is_main'])) for r in rows]
    if out and not any(a['is_main'] for a in out):
        out[0]['is_main'] = True   # la principal se desactivó: la siguiente autorizada ocupa su lugar
    return out


def _ids(value):
    parts = [p for p in str(value or '').split(',') if p.strip()]
    if any(not p.strip().isdigit() for p in parts):
        raise PaymentError('Selección de cuentas no válida.', fields={'accounts': 'Selección no válida.'})
    return list(dict.fromkeys(int(p) for p in parts))


def _parse(data):
    """(modo, puntos básicos, centavos) validados. Los porcentajes admiten dos decimales; sin números flotantes."""
    mode = str(data.get('mode', 'sin_anticipo') or 'sin_anticipo')
    if mode not in MODES:
        raise PaymentError('Elige la modalidad de pago.', fields={'mode': 'Modalidad no válida.'})
    percent = amount = 0
    if mode == 'porcentaje':
        raw = str(data.get('percent', '') or '').strip().replace(',', '.').rstrip('%').strip()
        if not re.fullmatch(r'\d{1,3}(\.\d{1,2})?', raw):
            raise PaymentError('Indica el porcentaje (de 1 a 99).', fields={'percent': 'Porcentaje no válido.'})
        whole, _, part = raw.partition('.')
        percent = int(whole) * 100 + int((part + '00')[:2])
        if not 100 <= percent < 10000:
            raise PaymentError('El porcentaje va de 1 a 99. Para el 100 % elige «Pago total».', fields={'percent': 'De 1 a 99.'})
    elif mode == 'importe':
        import equipment
        amount = equipment.cents_of(data.get('amount', ''))
        if amount is None:
            raise PaymentError('Indica el importe del anticipo.', fields={'amount': 'Importe no válido.'})
    return mode, percent, amount


def save_terms(c, kind, doc_id, data, user, now):
    """Guarda la modalidad y las cuentas (solo administración). Tras la aprobación del cliente la modalidad no cambia: solo las cuentas."""
    if user['role'] != 'administrador':
        raise PaymentError('Solo administración define las condiciones de pago.', 403)
    if not installed(c):
        raise PaymentError('Aplica la migración 141 desde Sistema para usar las condiciones de pago.', 503)
    mode, percent, amount = _parse(data)
    chosen = _ids(data.get('accounts', ''))
    allowed = {a['id'] for a in usable_accounts(c)}
    if any(i not in allowed for i in chosen):
        raise PaymentError('Solo se ofrecen cuentas activas y verificadas.', 409, {'accounts': 'Cuenta no autorizada.'})
    main = str(data.get('main', '') or '')
    main = int(main) if main.isdigit() and int(main) in chosen else (chosen[0] if chosen else 0)
    if kind == 'presupuesto':
        quote = quotes.get(c, doc_id)
        if quote['status'] in ('rechazado', 'cancelado'):
            raise PaymentError('Este presupuesto ya no admite condiciones de pago.', 409)
        if mode == 'importe':
            items = quotes.items_of(c, doc_id)
            total = quotes.totals(items, quote['tax_rate_bp'], quote['discount_bp'])['quoted']
            if amount > total and quote['status'] not in quotes.DECIDED:
                raise PaymentError('El anticipo supera el total cotizado (%s).' % usd(total), fields={'amount': 'Supera el total.'})
        if mode != 'sin_anticipo' and not chosen:
            raise PaymentError('Elige al menos una cuenta para recibir el anticipo.', fields={'accounts': 'Elige una cuenta.'})
        decided = quote['status'] in quotes.DECIDED
    else:
        if not c.execute("SELECT 1 FROM proformas WHERE id=? AND status NOT IN ('cancelada','reemplazada')", (doc_id,)).fetchone():
            raise PaymentError('Proforma no disponible.', 404)
        mode, percent, amount, decided = 'sin_anticipo', 0, 0, False   # la proforma conserva sus anticipos de siempre: aquí solo se eligen cuentas
    before = terms(c, kind, doc_id)
    if decided:
        kept = (before['mode'], before['percent_bp'], before['amount_cents']) if before else ('sin_anticipo', 0, 0)
        if kept != (mode, percent, amount):
            raise PaymentError('El cliente ya decidió este presupuesto: la modalidad no cambia. Si corresponde, registra una excepción o crea otra versión.', 409, {'mode': 'Ya decidido.'})
    if before:
        tid = before['id']
        c.execute('UPDATE payment_terms SET mode=?,percent_bp=?,amount_cents=?,updated_by=?,updated_at=? WHERE id=?', (mode, percent, amount, user['id'], stamp(now), tid))
    else:
        tid = c.execute('INSERT INTO payment_terms(doc_kind,doc_id,mode,percent_bp,amount_cents,updated_by,updated_at) VALUES (?,?,?,?,?,?,?)', (kind, doc_id, mode, percent, amount, user['id'], stamp(now))).lastrowid
    c.execute('DELETE FROM payment_terms_accounts WHERE terms_id=?', (tid,))
    for n, account_id in enumerate(chosen):
        c.execute('INSERT INTO payment_terms_accounts(terms_id,account_id,position,is_main) VALUES (?,?,?,?)', (tid, account_id, n, 1 if account_id == main else 0))
    detail = '%s%s. Cuentas: %s.' % (MODES[mode], (' %s %%' % _pct(percent)) if percent else (' ' + usd(amount)) if amount else '',
                                     ', '.join(banking.label(banking.get(c, i), True) for i in chosen) or 'ninguna')
    event(c, tid, 'condiciones', detail, now, user)
    if kind == 'presupuesto':
        quotes.event(c, doc_id, 'condiciones_pago', 'Condiciones de pago: ' + detail, now, user)
    return tid


def _pct(bp):
    return ('%d' % (bp // 100)) if bp % 100 == 0 else '%d,%02d' % (bp // 100, bp % 100)


def copy_terms(c, source_id, target_id, user, now):
    """Una versión nueva conserva la modalidad y las cuentas de la anterior (nunca sus comprobantes ni sus excepciones)."""
    old = terms(c, 'presupuesto', source_id)
    if not old or terms(c, 'presupuesto', target_id):
        return
    tid = c.execute("INSERT INTO payment_terms(doc_kind,doc_id,mode,percent_bp,amount_cents,updated_by,updated_at) VALUES ('presupuesto',?,?,?,?,?,?)",
                    (target_id, old['mode'], old['percent_bp'], old['amount_cents'], user['id'] if user else old['updated_by'], stamp(now))).lastrowid
    c.execute('INSERT INTO payment_terms_accounts(terms_id,account_id,position,is_main) SELECT ?,account_id,position,is_main FROM payment_terms_accounts WHERE terms_id=?', (tid, old['id']))
    event(c, tid, 'copiadas', 'Condiciones tomadas de la versión anterior.', now, user, 'Sistema')


# ---- Cálculo (siempre en centavos enteros y a partir de registros reales) ----------------------------------------------------------

def required_cents(mode, percent_bp, amount_cents, total_cents):
    """Anticipo exigido sobre un total. El porcentaje se redondea al centavo (mitad hacia arriba) y nunca supera el total."""
    if total_cents <= 0 or mode == 'sin_anticipo':
        return 0
    if mode == 'total':
        return total_cents
    if mode == 'importe':
        return min(amount_cents, total_cents)
    return min((total_cents * percent_bp + 5000) // 10000, total_cents)


def confirmed_cents(c, order_id):
    """Abonos confirmados del equipo: los pagos vigentes menos las transferencias sin confirmar o rechazadas y los recargos de tarjeta."""
    import equipment
    money = equipment.money(c, order_id)
    waiting = c.execute("SELECT COALESCE(SUM(p.amount_cents),0) FROM order_payments p WHERE p.order_id=? AND p.scope='equipo' AND p.kind='pago' AND p.voided_at IS NULL "
                        "AND EXISTS(SELECT 1 FROM bank_transfers t WHERE t.payment_id=p.id AND t.status IN ('pendiente','rechazado'))", (order_id,)).fetchone()[0]
    waiting += c.execute("SELECT COALESCE(SUM(a.amount_cents),0) FROM order_payment_allocations a JOIN order_payments p ON p.id=a.payment_id WHERE a.order_id=? AND p.voided_at IS NULL "
                         "AND EXISTS(SELECT 1 FROM bank_transfers t WHERE t.payment_id=p.id AND t.status IN ('pendiente','rechazado'))", (order_id,)).fetchone()[0]
    return max(money['paid_cents'] - money['surcharge_cents'] - waiting, 0)


def _approved(c, order_id):
    """Presupuestos aprobados vigentes de la orden con su importe aprobado propio, del más antiguo al más reciente."""
    rows = {}
    for head in quotes.heads(c, order_id):
        for row in quotes.chain(c, head):
            if row['status'] in ('aprobado', 'parcial'):
                rows[row['id']] = row
    out = []
    for row in rows.values():
        net = quotes.totals(quotes.items_of(c, row['id']), row['tax_rate_bp'], row['discount_bp'])['approved']
        out.append((row['decided_at'] or '', row['id'], net))
    return sorted(out)


def _share(c, order_id):
    """Reparto de los abonos confirmados entre los presupuestos aprobados (mismo orden que el resumen de la orden) y lo que sobra."""
    left, shares = confirmed_cents(c, order_id), {}
    for _, quote_id, net in _approved(c, order_id):
        shares[quote_id] = min(left, net)
        left -= shares[quote_id]
    return shares, left


def proofs(c, quote_id, newest_first=True):
    if not installed(c):
        return []
    return [dict(r) for r in c.execute("SELECT p.*,f.name file_name,f.mime,f.size,COALESCE(u.name,'') reviewer,COALESCE(b.bank,'') bank FROM payment_proofs p JOIN payment_files f ON f.id=p.file_id "
                                       'LEFT JOIN users u ON u.id=p.reviewed_by LEFT JOIN bank_accounts b ON b.id=p.account_id WHERE p.quote_id=? ORDER BY p.id ' + ('DESC' if newest_first else ''), (quote_id,))]


def exception(c, quote_id):
    row = c.execute("SELECT e.*,COALESCE(u.name,'') actor FROM payment_exceptions e LEFT JOIN users u ON u.id=e.created_by WHERE e.quote_id=? ORDER BY e.id DESC LIMIT 1", (quote_id,)).fetchone() if installed(c) else None
    return dict(row) if row else None


def summary(c, quote):
    """Resumen económico del presupuesto: total, anticipo exigido, abonos confirmados, saldo y lo que falta para continuar."""
    found = terms(c, 'presupuesto', quote['id'])
    totals = quotes.totals(quotes.items_of(c, quote['id']), quote['tax_rate_bp'], quote['discount_bp'])
    approved = quote['status'] in ('aprobado', 'parcial')
    total = totals['approved'] if approved else totals['quoted']
    shares, left = _share(c, quote['order_id'])
    confirmed = shares.get(quote['id'], 0) if approved else min(left, total)
    mode = found['mode'] if found else 'sin_anticipo'
    required = required_cents(mode, found['percent_bp'], found['amount_cents'], total) if found else 0
    rows = proofs(c, quote['id'])
    active = [p for p in rows if p['status'] in ('recibido', 'validacion')]
    if total > 0 and confirmed >= total:
        state = 'total_confirmado'
    elif required and confirmed >= required:
        state = 'anticipo_confirmado'
    elif any(p['status'] == 'validacion' for p in active):
        state = 'en_validacion'
    elif active:
        state = 'comprobante_recibido'
    elif rows and rows[0]['status'] == 'rechazado':
        state = 'comprobante_rechazado'
    elif confirmed:
        state = 'parcial'
    else:
        state = 'pendiente' if required else 'sin_anticipo'
    waived = exception(c, quote['id'])
    return {'configured': bool(found), 'mode': mode, 'mode_label': MODES[mode], 'percent': _pct(found['percent_bp']) if found and found['percent_bp'] else '',
            'amount_cents': found['amount_cents'] if found else 0, 'total_cents': total, 'required_cents': required, 'confirmed_cents': confirmed,
            'balance_cents': max(total - confirmed, 0), 'missing_cents': max(required - confirmed, 0), 'state': state, 'state_label': STATES[state],
            'exception': {'reason': waived['reason'], 'actor': waived['actor'], 'at': waived['created_at']} if waived else None,
            'held': bool(found and found['held_at'] and not found['released_at']), 'uploads_closed': bool(found and found['uploads_closed'])}


def message(s):
    """Párrafos para el cliente según su situación real. Nunca pide un importe que ya está confirmado."""
    intro, upload, check, thanks = ADVANCE_TEXT
    if s['total_cents'] and s['confirmed_cents'] >= s['total_cents']:
        return ['Su pago total está confirmado. No necesita realizar ninguna transferencia adicional por este presupuesto.', thanks]
    if s['required_cents'] and not s['missing_cents']:
        return ['El anticipo requerido está confirmado: no necesita transferir nada más para continuar con el servicio.',
                'El saldo de %s se cancela al finalizar el servicio.' % usd(s['balance_cents']), thanks]
    if not s['required_cents']:
        return ['Este presupuesto no requiere anticipo. Para continuar con el servicio técnico solicitado es necesario realizar la aprobación del presupuesto.',
                'Si desea realizar un pago por transferencia o depósito, puede utilizar las cuentas indicadas y adjuntar el comprobante mediante el enlace proporcionado. Nuestro departamento administrativo verificará la transacción.', thanks]
    if s['confirmed_cents']:
        return ['Tenemos confirmados abonos por %s. Para continuar con el servicio técnico solicitado o proceder con la adquisición de los repuestos correspondientes, resta efectuar %s.' % (usd(s['confirmed_cents']), usd(s['missing_cents'])),
                upload, check, thanks]
    if s['mode'] == 'total':
        return [intro.replace('el depósito o anticipo indicado', 'el pago total indicado'), upload, check, thanks]
    return [intro, upload, check, thanks]


def public_state(c, quote):
    """Lo que ve el personal en el presupuesto (los datos de los comprobantes, solo administración los abre)."""
    s = summary(c, quote)
    found = terms(c, 'presupuesto', quote['id'])
    chosen = accounts(c, 'presupuesto', quote['id'])
    events = [dict(r) for r in c.execute('SELECT event,detail,actor,created_at FROM payment_terms_events WHERE terms_id=? ORDER BY id DESC LIMIT 30', (found['id'],))] if found else []
    return dict(s, installed=installed(c), modes=MODES, accounts=chosen, message=message(s), events=events, can_remind=False if not found else _can_remind(c, quote, s, found),
                proofs=[proof_public(c, p) for p in proofs(c, quote['id'])])


# ---- Retención de la continuación ---------------------------------------------------------------------------------------------------

def _met(c, quote_id):
    s = summary(c, quotes.get(c, quote_id))
    return not s['missing_cents'] or bool(s['exception'])


def on_decision(c, quote_id, status, now):
    """Al aprobar con anticipo pendiente, la continuación queda retenida hasta confirmar el pago o autorizar una excepción."""
    found = terms(c, 'presupuesto', quote_id)
    if not found or found['mode'] == 'sin_anticipo' or status not in ('aprobado', 'parcial') or _met(c, quote_id):
        return
    c.execute("UPDATE payment_terms SET held_at=?,released_at='' WHERE id=?", (stamp(now), found['id']))
    event(c, found['id'], 'retenido', 'Presupuesto aprobado: la continuación espera la confirmación del pago requerido.', now, actor='Sistema')


def held(c, order_id):
    """Presupuestos aprobados y vigentes de la orden con el pago requerido sin confirmar."""
    if not installed(c):
        return []
    rows = c.execute("SELECT q.id,q.code FROM payment_terms t JOIN quotes q ON q.id=t.doc_id WHERE t.doc_kind='presupuesto' AND q.order_id=? AND q.status IN ('aprobado','parcial') "
                     "AND t.held_at!='' AND t.released_at=''", (order_id,)).fetchall()
    if not rows:
        return []
    live = {quote_id for _, quote_id, _ in _approved(c, order_id)}
    return [dict(r) for r in rows if r['id'] in live]


def order_missing(c, order_id):
    """Centavos de anticipo que faltan por confirmar en los presupuestos retenidos de la orden (0 si no hay)."""
    return sum(s['missing_cents'] for s in (summary(c, quotes.get(c, row['id'])) for row in held(c, order_id)) if not s['exception'])


def block_message(c, order_id):
    """Motivo por el que todavía no se puede iniciar el trabajo, o ''."""
    rows = held(c, order_id)
    if not rows:
        return ''
    return 'El presupuesto %s requiere un pago que aún no está confirmado. Confírmalo o registra una excepción administrativa en el presupuesto antes de continuar.' % ', '.join(r['code'] for r in rows)


def refresh(c, order_id, now, user=None):
    """Tras un pago confirmado o una excepción: libera lo que ya cumple y, si no queda nada retenido, habilita continuar."""
    freed = []
    for row in held(c, order_id):
        if _met(c, row['id']):
            found = terms(c, 'presupuesto', row['id'])
            c.execute('UPDATE payment_terms SET released_at=? WHERE id=?', (stamp(now), found['id']))
            event(c, found['id'], 'liberado', 'Continuación del servicio autorizada.', now, user, 'Sistema')
            freed.append(row)
    if freed and not held(c, order_id) and not quotes.pending_codes(c, order_id):
        quote = quotes.get(c, freed[-1]['id'])
        quotes.sync_order(c, quote, quote['status'], now)
    return [row['code'] for row in freed]


def after_payment(c, order_id, now, user=None):
    """Punto de enganche tras registrar o confirmar un pago por cualquier vía. Nunca impide el registro del pago."""
    try:
        return refresh(c, order_id, now, user)
    except Exception as error:
        print('payment-delivery', type(error).__name__, flush=True)
        return []


def authorize_exception(c, quote, reason, user, now):
    if user['role'] != 'administrador':
        raise PaymentError('Solo administración autoriza una excepción.', 403)
    reason = text(reason, 400)
    if len(reason) < 10:
        raise PaymentError('Indica el motivo de la excepción (al menos 10 caracteres).', fields={'reason': 'Motivo obligatorio.'})
    s = summary(c, quote)
    if not s['missing_cents']:
        raise PaymentError('Este presupuesto no tiene un pago pendiente que exceptuar.', 409)
    if s['exception']:
        raise PaymentError('Este presupuesto ya tiene una excepción autorizada.', 409)
    if quote['status'] not in ('aprobado', 'parcial'):
        raise PaymentError('La excepción se autoriza después de que el cliente apruebe el presupuesto.', 409)
    c.execute('INSERT INTO payment_exceptions(quote_id,reason,required_cents,confirmed_cents,created_by,created_at) VALUES (?,?,?,?,?,?)',
              (quote['id'], reason, s['required_cents'], s['confirmed_cents'], user['id'], stamp(now)))
    detail = 'Continuación autorizada por excepción con %s pendientes de %s. Motivo: %s' % (usd(s['missing_cents']), usd(s['required_cents']), reason)
    event(c, terms(c, 'presupuesto', quote['id'])['id'], 'excepcion', detail, now, user)
    quotes.event(c, quote['id'], 'excepcion_pago', detail, now, user)
    return refresh(c, quote['order_id'], now, user)


# ---- Comprobantes del cliente -------------------------------------------------------------------------------------------------------

def link_usable(c, quote, link, now):
    """El enlace sirve para pagar si es el último emitido, no agotó sus intentos y el presupuesto aprobado sigue vigente y abierto."""
    if quote['status'] not in ('aprobado', 'parcial') or link['failed'] >= quotes.MAX_FAILED or quote['deleted_at']:
        return False
    last = c.execute('SELECT MAX(id) FROM quote_links WHERE quote_id=?', (quote['id'],)).fetchone()[0]
    if link['id'] != last or quotes.newer(c, quote):
        return False
    moment = datetime.fromisoformat(quote['decided_at']) if quote['decided_at'] else now
    return moment + timedelta(days=PAY_DAYS) >= now


def can_upload(c, quote):
    found = terms(c, 'presupuesto', quote['id'])
    return bool(found and quote['status'] in ('aprobado', 'parcial') and not found['uploads_closed'] and accounts(c, 'presupuesto', quote['id']) and summary(c, quote)['balance_cents'] > 0)


def parse_form(content_type, raw):
    """Campos y archivo de un formulario multipart (sin guardar nada en disco)."""
    if not str(content_type or '').lower().startswith('multipart/form-data') or '\n' in content_type or '\r' in content_type:
        raise PaymentError('Formulario no válido.')
    parsed = BytesParser(policy=policy.HTTP).parsebytes(b'Content-Type: ' + content_type.encode('latin-1', 'replace') + b'\r\n\r\n' + raw)
    if not parsed.is_multipart():
        raise PaymentError('Formulario no válido.')
    fields, upload = {}, None
    for n, part in enumerate(parsed.iter_parts()):
        if n > 20:
            raise PaymentError('Formulario no válido.')
        name = part.get_param('name', header='content-disposition')
        filename = part.get_filename()
        content = part.get_payload(decode=True) or b''
        if filename is not None:
            if name == 'file' and content:
                upload = (filename, content)
        elif name:
            fields[name] = content.decode('utf-8', 'replace')[:1000]
    return fields, upload


def check_file(content):
    """Tipo real del archivo por su contenido. Un PDF con guiones, acciones o archivos incrustados no se acepta."""
    if not content:
        raise PaymentError('Adjunta el comprobante.', fields={'file': 'Archivo obligatorio.'})
    if len(content) > FILE_LIMIT:
        raise PaymentError('El comprobante debe pesar hasta 3 MB.', fields={'file': 'Máximo 3 MB.'})
    mime = next((kind for kind, head in FILE_TYPES.items() if content.startswith(head)), '')
    if not mime or len(content) < 60:
        raise PaymentError('Solo se aceptan comprobantes JPG, PNG o PDF.', fields={'file': 'Formato no admitido.'})
    if mime == 'application/pdf' and (b'%%EOF' not in content[-2048:] or re.search(rb'/(JavaScript|JS|Launch|EmbeddedFile|OpenAction|RichMedia|XFA)\b', content)):
        raise PaymentError('El PDF contiene elementos no permitidos. Adjunta una imagen o un PDF simple.', fields={'file': 'PDF no admitido.'})
    return mime


def receive(c, quote, fields, upload, now):
    """Guarda el comprobante del cliente como «recibido». No registra ningún pago ni cambia el saldo. Devuelve (id, ya_estaba)."""
    import equipment
    if not can_upload(c, quote):
        raise PaymentError('Este presupuesto no admite comprobantes en este momento. Comunícate con PC-DOCTOR S.A.', 409)
    errors = {}
    amount = equipment.cents_of(fields.get('amount', ''))
    if amount is None:
        errors['amount'] = 'Indica el valor transferido.'
    reference = text(fields.get('reference', ''), 61)
    if not 3 <= len(reference) <= 60:
        errors['reference'] = 'Número de comprobante o referencia (3 a 60 caracteres).'
    options = {a['id'] for a in accounts(c, 'presupuesto', quote['id'])}
    account = str(fields.get('account', '') or '')
    account = int(account) if account.isdigit() and int(account) in options else 0
    if not account:
        errors['account'] = 'Elige la cuenta a la que transferiste.'
    try:
        paid = date.fromisoformat(str(fields.get('paid_on', '')))
        if paid > now.date() or paid < now.date() - timedelta(days=366):
            raise ValueError
    except ValueError:
        errors['paid_on'] = 'Indica la fecha real de la transferencia.'
        paid = None
    content, mime = upload[1] if upload else b'', ''
    try:
        mime = check_file(content)
    except PaymentError as error:
        errors.update(error.fields)
    if errors:
        raise PaymentError('Revisa los datos señalados.', fields=errors)
    sha = hashlib.sha256(content).hexdigest()
    same = c.execute("SELECT id FROM payment_proofs WHERE quote_id=? AND sha256=? AND status!='rechazado'", (quote['id'], sha)).fetchone()
    if same:
        return same['id'], True
    if c.execute("SELECT COUNT(*) FROM payment_proofs WHERE quote_id=? AND status IN ('recibido','validacion')", (quote['id'],)).fetchone()[0] >= MAX_OPEN:
        raise PaymentError('Ya recibimos varios comprobantes que están en revisión. Espera nuestra confirmación.', 409)
    other = c.execute("SELECT id,code FROM payment_proofs WHERE sha256=? AND status!='rechazado' ORDER BY id LIMIT 1", (sha,)).fetchone()
    nid = c.execute('SELECT COALESCE(MAX(id),0)+1 FROM payment_proofs').fetchone()[0]
    code = 'CP-%06d' % nid
    file_id = c.execute("INSERT INTO payment_files(kind,name,mime,size,sha256,data,created_by,created_at) VALUES ('transferencia',?,?,?,?,?,NULL,?)",
                        (code + '.' + EXTENSIONS[mime], mime, len(content), sha, content, stamp(now))).lastrowid
    c.execute('INSERT INTO payment_proofs(id,code,quote_id,order_id,file_id,sha256,account_id,amount_cents,reference,paid_on,note,duplicate_of,created_at) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)',
              (nid, code, quote['id'], quote['order_id'], file_id, sha, account, amount, reference, paid.isoformat(), text(fields.get('note', ''), 300), other['id'] if other else None, stamp(now)))
    detail = 'Comprobante %s recibido por %s. No acredita el pago: espera la verificación de administración.' % (code, usd(amount))
    event(c, terms(c, 'presupuesto', quote['id'])['id'], 'comprobante', detail, now, actor='Cliente')
    quotes.event(c, quote['id'], 'comprobante', detail, now, actor='Cliente')
    if other:
        try:
            import adi_privacy_guard
            adi_privacy_guard.raise_alert(c, 'comprobante_duplicado', 'media', 'Comprobante repetido en otro presupuesto', detail='%s coincide con %s.' % (code, other['code']), order_id=quote['order_id'], now=now, once=True)
        except Exception as error:
            print('payment-duplicate', type(error).__name__, flush=True)
    return nid, False


def get_proof(c, proof_id):
    row = c.execute("SELECT p.*,q.code quote_code FROM payment_proofs p JOIN quotes q ON q.id=p.quote_id WHERE p.id=?", (proof_id,)).fetchone() if installed(c) and str(proof_id).isdigit() else None
    if not row:
        raise PaymentError('Comprobante no disponible.', 404)
    return dict(row)


def proof_warnings(c, p):
    out = []
    if p['duplicate_of']:
        other = c.execute('SELECT code FROM payment_proofs WHERE id=?', (p['duplicate_of'],)).fetchone()
        out.append('El mismo archivo ya se recibió como %s.' % (other['code'] if other else 'otro comprobante'))
    for row in c.execute("SELECT code,status FROM bank_transfers WHERE bank_account_id=? AND lower(reference)=lower(?) AND status!='rechazado' AND id!=?", (p['account_id'] or 0, p['reference'], p['transfer_id'] or 0)):
        out.append('La referencia ya está registrada en %s (%s).' % (row['code'], banking.TRANSFER_STATUS[row['status']].lower()))
    for row in c.execute("SELECT code FROM payment_proofs WHERE id!=? AND lower(reference)=lower(?) AND COALESCE(account_id,0)=? AND status!='rechazado'", (p['id'], p['reference'], p['account_id'] or 0)):
        out.append('La misma referencia consta en %s.' % row['code'])
    return out


def proof_public(c, p):
    return {'id': p['id'], 'code': p['code'], 'quote_id': p['quote_id'], 'order_id': p['order_id'], 'amount_cents': p['amount_cents'], 'reference': p['reference'], 'paid_on': p['paid_on'], 'note': p['note'],
            'account_id': p['account_id'], 'bank': p.get('bank', ''), 'status': p['status'], 'status_label': PROOF_STATUS[p['status']], 'review_note': p['review_note'], 'reviewer': p.get('reviewer', ''),
            'reviewed_at': p['reviewed_at'], 'created_at': p['created_at'], 'mime': p.get('mime', ''), 'warnings': proof_warnings(c, p) if p['status'] in ('recibido', 'validacion') else []}


def review(c, proof_id, data, user, now):
    """Administración toma, confirma o rechaza un comprobante. Confirmar registra el pago UNA sola vez y lo vincula."""
    import equipment
    if user['role'] != 'administrador':
        raise PaymentError('Solo administración verifica comprobantes.', 403)
    p = get_proof(c, proof_id)
    action = str(data.get('action', ''))
    if p['status'] in ('confirmado', 'rechazado'):
        raise PaymentError('Este comprobante ya está %s.' % PROOF_STATUS[p['status']].lower(), 409)
    quote = quotes.get(c, p['quote_id'])
    tid = terms(c, 'presupuesto', quote['id'])['id']
    note = text(data.get('note', ''), 300)
    if action == 'validar':
        if p['status'] != 'recibido':
            raise PaymentError('Este comprobante ya está en validación.', 409)
        c.execute("UPDATE payment_proofs SET status='validacion',reviewed_by=?,reviewed_at=? WHERE id=?", (user['id'], stamp(now), p['id']))
        event(c, tid, 'validacion', p['code'] + ' en validación.', now, user)
        return {'status': 'validacion', 'released': []}
    if action == 'rechazar':
        if len(note) < 5:
            raise PaymentError('Indica el motivo del rechazo.', fields={'note': 'Motivo obligatorio.'})
        c.execute("UPDATE payment_proofs SET status='rechazado',review_note=?,reviewed_by=?,reviewed_at=? WHERE id=?", (note, user['id'], stamp(now), p['id']))
        event(c, tid, 'rechazado', '%s rechazado: %s' % (p['code'], note), now, user)
        quotes.event(c, quote['id'], 'comprobante_rechazado', '%s rechazado: %s' % (p['code'], note), now, user)
        return {'status': 'rechazado', 'released': []}
    if action != 'confirmar':
        raise PaymentError('Acción no válida.')
    cents = equipment.cents_of(data.get('amount', '')) if str(data.get('amount', '') or '').strip() else p['amount_cents']
    if cents is None:
        raise PaymentError('Indica el valor realmente recibido.', fields={'amount': 'Importe no válido.'})
    account = str(data.get('account_id', '') or p['account_id'] or '')
    reference = text(data.get('reference', '') or p['reference'], 61)
    try:
        account_row = banking.get(c, account, active=True)
    except banking.BankError:
        raise PaymentError('Elige la cuenta que recibió el dinero.', fields={'account_id': 'Cuenta no disponible.'})
    if c.execute("SELECT 1 FROM payment_proofs WHERE id!=? AND sha256=? AND status='confirmado'", (p['id'], p['sha256'])).fetchone():
        raise PaymentError('Este mismo comprobante ya se confirmó: no se acredita dos veces.', 409)
    key = 'spd4-comprobante-%08d' % p['id']
    waiting = {row['code'] for row in held(c, p['order_id'])}
    c.execute('SAVEPOINT payment_proof')
    try:
        existing = c.execute("SELECT * FROM bank_transfers WHERE bank_account_id=? AND lower(reference)=lower(?) AND status!='rechazado'", (account_row['id'], reference)).fetchone()
        if existing:
            # El personal ya registró esta misma transferencia en la orden: se vincula y se verifica, sin crear otro pago.
            pay = c.execute('SELECT * FROM order_payments WHERE id=?', (existing['payment_id'],)).fetchone() if existing['payment_id'] else None
            taken = c.execute('SELECT 1 FROM payment_proofs WHERE payment_id=?', (existing['payment_id'] or 0,)).fetchone()
            if not pay or pay['voided_at'] or pay['order_id'] != p['order_id'] or pay['scope'] != 'equipo' or taken or existing['amount_cents'] != cents:
                raise PaymentError('Esa referencia ya está registrada en otra operación (%s): no se acredita dos veces.' % existing['code'], 409, {'reference': 'Referencia repetida.'})
            payment_id, transfer_id, state = pay['id'], existing['id'], existing['status']
        else:
            status, out = equipment.add_payment(c, p['order_id'], {'method': 'transferencia', 'amount': '%d.%02d' % divmod(cents, 100), 'bank_account_id': str(account_row['id']), 'reference': reference,
                                                                   'paid_at': p['paid_on'], 'request_key': key, 'note': 'Comprobante %s del presupuesto %s' % (p['code'], p['quote_code'])}, user, now, proof_file=p['file_id'])
            if status not in (200, 201):
                raise PaymentError(out.get('error', 'No se pudo registrar el pago.'), status, out.get('fields'))
            payment_id = out['id']
            row = c.execute('SELECT id,status FROM bank_transfers WHERE payment_id=?', (payment_id,)).fetchone()
            transfer_id, state = row['id'], row['status']
        if state == 'pendiente':
            banking.transfer_action(c, transfer_id, 'confirmar', note or 'Verificado con el comprobante ' + p['code'], user, now)
        c.execute("UPDATE payment_proofs SET status='confirmado',review_note=?,reviewed_by=?,reviewed_at=?,payment_id=?,transfer_id=? WHERE id=?", (note, user['id'], stamp(now), payment_id, transfer_id, p['id']))
    except banking.BankError as error:
        c.execute('ROLLBACK TO payment_proof')
        c.execute('RELEASE payment_proof')
        raise PaymentError(str(error), error.status, error.fields)
    except PaymentError:
        c.execute('ROLLBACK TO payment_proof')
        c.execute('RELEASE payment_proof')
        raise
    c.execute('RELEASE payment_proof')
    detail = 'Pago de %s confirmado con el comprobante %s.' % (usd(cents), p['code'])
    event(c, tid, 'confirmado', detail, now, user)
    quotes.event(c, quote['id'], 'pago_confirmado', detail, now, user)
    refresh(c, p['order_id'], now, user)
    released = sorted(waiting - {row['code'] for row in held(c, p['order_id'])})
    return {'status': 'confirmado', 'payment_id': payment_id, 'transfer_id': transfer_id, 'amount_cents': cents, 'released': released}


def proof_file(c, proof_id, user):
    if user['role'] != 'administrador':
        raise PaymentError('Comprobante no disponible.', 404)
    p = get_proof(c, proof_id)
    f = c.execute('SELECT name,mime,data FROM payment_files WHERE id=?', (p['file_id'],)).fetchone()
    return f['name'], f['mime'], bytes(f['data']), p


def set_uploads(c, quote, closed, user, now):
    """Cierra o reabre la recepción de comprobantes del presupuesto (el enlace deja de admitirlos al instante)."""
    if user['role'] != 'administrador':
        raise PaymentError('Solo administración cierra la recepción de comprobantes.', 403)
    found = terms(c, 'presupuesto', quote['id'])
    if not found:
        raise PaymentError('Este presupuesto no tiene condiciones de pago.', 409)
    c.execute('UPDATE payment_terms SET uploads_closed=? WHERE id=?', (1 if closed else 0, found['id']))
    event(c, found['id'], 'recepcion', 'Recepción de comprobantes ' + ('cerrada.' if closed else 'abierta.'), now, user)


# ---- Recordatorios y ADI Payment Intelligence ---------------------------------------------------------------------------------------

def reminder_days(c):
    row = c.execute('SELECT value FROM system_state WHERE key=?', (REMINDER_KEY,)).fetchone()
    return int(row['value']) if row and str(row['value']).isdigit() else 0


def set_reminder_days(c, value, user):
    if user['role'] != 'administrador':
        raise PaymentError('Solo administración configura los recordatorios.', 403)
    if not str(value).isdigit() or int(value) not in (0, 1, 2, 3, 5, 7, 15):
        raise PaymentError('Elige un plazo de la lista.', fields={'days': 'Plazo no válido.'})
    c.execute('INSERT INTO system_state(key,value) VALUES (?,?) ON CONFLICT(key) DO UPDATE SET value=excluded.value', (REMINDER_KEY, str(int(value))))


def _can_remind(c, quote, s, found, now=None):
    """Solo se recuerda lo que de verdad falta: aprobado, sin comprobante en revisión, sin excepción y sin otro aviso reciente."""
    days = reminder_days(c)
    if not days or quote['status'] not in ('aprobado', 'parcial') or not s['missing_cents'] or s['exception'] or s['state'] in ('comprobante_recibido', 'en_validacion'):
        return False
    if now is None:
        from reception import reception_now
        now = reception_now()
    since = found['reminded_at'] or quote['decided_at'] or found['updated_at']
    return datetime.fromisoformat(since) + timedelta(days=days) <= now


def mark_reminded(c, quote, user, now):
    found = terms(c, 'presupuesto', quote['id'])
    if not found or not _can_remind(c, quote, summary(c, quote), found, now):
        raise PaymentError('No corresponde un recordatorio: ya se avisó, hay un comprobante en revisión o no falta ningún pago.', 409)
    c.execute('UPDATE payment_terms SET reminded_at=? WHERE id=?', (stamp(now), found['id']))
    event(c, found['id'], 'recordatorio', 'Recordatorio de pago solicitado.', now, user)


def intelligence(c, now):
    """ADI Payment Intelligence 4.0: hechos registrados. No acredita pagos ni envía nada por sí sola."""
    out = {'installed': installed(c), 'reminder_days': 0, 'pending_advance': [], 'proofs': [], 'duplicates': [], 'reminders': [], 'mail_issues': [], 'authorizations': []}
    if not out['installed']:
        return out
    out['reminder_days'] = reminder_days(c)
    for row in c.execute("SELECT p.*,q.code quote_code,o.code order_code,f.mime,f.name file_name,COALESCE(b.bank,'') bank,'' reviewer FROM payment_proofs p JOIN quotes q ON q.id=p.quote_id JOIN orders o ON o.id=p.order_id "
                         "JOIN payment_files f ON f.id=p.file_id LEFT JOIN bank_accounts b ON b.id=p.account_id WHERE p.status IN ('recibido','validacion') ORDER BY p.created_at LIMIT 200").fetchall():
        item = dict(proof_public(c, dict(row)), quote_code=row['quote_code'], order_code=row['order_code'])
        out['proofs'].append(item)
        if item['warnings']:
            out['duplicates'].append(item)
    for row in c.execute("SELECT q.*,t.id terms_id FROM payment_terms t JOIN quotes q ON q.id=t.doc_id WHERE t.doc_kind='presupuesto' AND q.deleted_at='' AND q.status IN ('enviado','aprobado','parcial') ORDER BY q.id DESC LIMIT 300").fetchall():
        quote = dict(row)
        if quotes.mail_state(c, quote['id']) == 'failed':
            out['mail_issues'].append({'quote_id': quote['id'], 'order_id': quote['order_id'], 'code': quote['code']})
        if quote['status'] == 'enviado':
            continue
        found, s = terms(c, 'presupuesto', quote['id']), summary(c, quote)
        if not s['missing_cents'] or s['exception'] or quotes.newer(c, quote):
            continue
        item = {'quote_id': quote['id'], 'order_id': quote['order_id'], 'code': quote['code'], 'required_cents': s['required_cents'], 'confirmed_cents': s['confirmed_cents'],
                'missing_cents': s['missing_cents'], 'balance_cents': s['balance_cents'], 'state_label': s['state_label'], 'decided_at': quote['decided_at']}
        out['pending_advance'].append(item)
        if s['held']:
            out['authorizations'].append(item)
        if _can_remind(c, quote, s, found, now):
            out['reminders'].append(item)
    return out


def client_notice(c, proof_id, client):
    """Aviso al cliente de la decisión tomada sobre su comprobante: (asunto, cuerpo). Sin datos bancarios ni motivos internos."""
    p = get_proof(c, proof_id)
    s = summary(c, quotes.get(c, p['quote_id']))
    if p['status'] == 'confirmado':
        paid = c.execute('SELECT amount_cents FROM order_payments WHERE id=?', (p['payment_id'],)).fetchone()[0]
        state = ['Confirmamos el pago de %s correspondiente al presupuesto N.º %s.' % (usd(paid), p['quote_code']),
                 'Con este pago está confirmado el total del presupuesto.' if not s['balance_cents'] else
                 'El pago requerido está confirmado y se autoriza la continuación del servicio. Saldo: %s.' % usd(s['balance_cents']) if not s['missing_cents'] else
                 'Para continuar con el servicio resta confirmar %s.' % usd(s['missing_cents'])]
        subject = 'Pago confirmado'
    else:
        state = ['No pudimos validar el comprobante %s del presupuesto N.º %s.' % (p['code'], p['quote_code']), 'Motivo: ' + p['review_note'].rstrip('.') + '.',
                 'Puede adjuntar otro comprobante desde el enlace de su presupuesto o comunicarse con nosotros.']
        subject = 'Comprobante por corregir'
    parts = ['Estimado/a %s:' % client, *state, 'PC-DOCTOR S.A. nunca solicita contraseñas bancarias ni códigos de seguridad.', 'Atentamente,', 'Departamento Administrativo', 'PC-DOCTOR S.A.']
    return 'PC-DOCTOR S.A. | %s · Presupuesto N.º %s' % (subject, p['quote_code']), '\n\n'.join(parts)


# ---- Textos para el correo ----------------------------------------------------------------------------------------------------------

def mail_parts(c, quote, pay_url=''):
    """Bloques del correo (los entiende mailing.blocks): resumen económico, mensaje y cuentas. [] si no hay condiciones definidas."""
    s = summary(c, quote)
    chosen = accounts(c, 'presupuesto', quote['id'])
    if not s['configured'] or (s['mode'] == 'sin_anticipo' and not chosen):
        return []
    facts = ['Total del presupuesto: ' + usd(s['total_cents'])]
    if s['required_cents']:
        label = 'Pago total requerido' if s['mode'] == 'total' else 'Anticipo requerido' + (' (%s %%)' % s['percent'] if s['percent'] else '')
        facts.append(label + ': ' + usd(s['required_cents']))
    if s['confirmed_cents']:
        facts.append('Abonos confirmados: ' + usd(s['confirmed_cents']))
    if s['missing_cents']:
        facts.append('Falta para continuar: ' + usd(s['missing_cents']))
    facts += ['Saldo: ' + usd(s['balance_cents']), 'Estado del pago: ' + s['state_label']]
    out = ['\n'.join(facts), *message(s)]
    if s['balance_cents']:
        for a in chosen:
            out.append('\n'.join(['Cuenta principal: ' + a['bank'] if a['is_main'] and len(chosen) > 1 else 'Entidad: ' + a['bank'], 'Tipo de cuenta: ' + a['type_label'], 'Número: ' + a['number'],
                                  'Titular: ' + a['holder'], 'Identificación: ' + a['holder_id']]))
        if pay_url:
            out.append('[Adjuntar comprobante](%s)' % pay_url)
        out.append('PC-DOCTOR S.A. nunca solicita contraseñas bancarias ni códigos de seguridad.')
    return out
