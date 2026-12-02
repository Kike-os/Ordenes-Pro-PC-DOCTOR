"""License Management Pro 5.0 · Fase 5: avisos de WhatsApp de Licencias Pro mediante la integración oficial existente (Centro de WhatsApp).

Reutiliza la cola `whatsapp_outbox`, el consentimiento por cliente y número, la plantilla que administración asigna a cada aviso
(Configuración → Integraciones → WhatsApp Business), el control de duplicados, los reintentos y el historial. El operador no elige
plantilla: el aviso usa la asignada y, si no hay una aprobada, no se envía. Nunca abre WhatsApp Web ni ventanas externas.

Sin migraciones: la referencia de la venta o la licencia va en `source` («lic-venta:<id>» o «lic-unidad:<id>»). Cada aviso se
comprueba con los datos actuales al prepararlo y otra vez justo antes de enviarlo (si ya no es cierto, no sale).
Los mensajes nunca incluyen claves, seriales, cuentas ni enlaces de entrega.
"""
import json
from datetime import date

import licenses
import whatsapp_business as wa

SALE, UNIT = 'lic-venta', 'lic-unidad'
# código: (tipo de referencia, condición legible para la interfaz)
KINDS = {
    'licencia_compra': (SALE, 'La venta tiene el pago completo confirmado.'),
    'licencia_deposito': (SALE, 'La venta tiene saldo pendiente.'),
    'licencia_entrega_venta': (SALE, 'La venta está entregada.'),
    'licencia_activada': (UNIT, 'La licencia está entregada y activada.'),
    'licencia_recordatorio': (UNIT, 'La licencia vence en 30 días o menos y no se renovó.'),
    'licencia_vencida': (UNIT, 'La licencia venció y no se renovó.'),
}
SOON_DAYS = 30


def source_for(kind, ref_id):
    return '%s:%d' % (kind, int(ref_id))


def _parse(source):
    kind, _, ref = str(source or '').partition(':')
    return (kind, int(ref)) if kind in (SALE, UNIT) and ref.isdigit() else (None, None)


def _day(value):
    try:
        return date.fromisoformat(str(value)[:10]).strftime('%d/%m/%Y')
    except ValueError:
        return ''


def _sale_info(c, event, sale_id):
    row = c.execute("SELECT s.id,s.code,s.client_id,s.payment_status,s.delivery_status,s.total_cents,cl.name,COALESCE(cl.phone,'') phone,"
                    "(SELECT COALESCE(SUM(p.amount_cents),0) FROM license_sale_payments p WHERE p.sale_id=s.id AND p.status='confirmado') paid "
                    "FROM license_sales s JOIN clients cl ON cl.id=s.client_id WHERE s.id=?", (sale_id,)).fetchone()
    if not row or 'cancelado' in (row['payment_status'], row['delivery_status']):
        return None
    balance = max(row['total_cents'] - row['paid'], 0)
    names = [r['product_name'] for r in c.execute('SELECT product_name,quantity FROM license_sale_items WHERE sale_id=? ORDER BY id', (sale_id,))]
    products = ', '.join(names)[:110] or 'licencias'
    if event == 'licencia_compra':
        if row['payment_status'] != 'pagado' or balance:
            return None
        detail, variant = products, ''
    elif event == 'licencia_deposito':
        if not balance:
            return None
        detail, variant = licenses.usd(balance), str(balance)
    elif event == 'licencia_entrega_venta':
        if row['delivery_status'] != 'entregado':
            return None
        detail, variant = products, ''
    else:
        return None
    return {'phone': row['phone'], 'client_id': row['client_id'], 'name': row['name'], 'ref': row['code'], 'order_id': None, 'detalle': detail, 'variant': variant}


def _unit_info(c, event, unit_id, today):
    row = c.execute("SELECT u.id,u.code,u.client_id,u.status,u.activated,u.expires_at,u.renewed_to,i.name product,cl.name,COALESCE(cl.phone,'') phone "
                    "FROM license_units u JOIN catalog_items i ON i.id=u.product_id JOIN clients cl ON cl.id=u.client_id WHERE u.id=?", (unit_id,)).fetchone()
    if not row or row['status'] != 'entregada':
        return None
    info = {'phone': row['phone'], 'client_id': row['client_id'], 'name': row['name'], 'ref': row['code'], 'order_id': None, 'detalle': row['product'][:110]}
    if event == 'licencia_activada':
        return dict(info, variant='') if row['activated'] else None
    if row['renewed_to'] or not row['expires_at']:
        return None
    try:
        left = (date.fromisoformat(row['expires_at'][:10]) - today).days
    except ValueError:
        return None
    if event == 'licencia_recordatorio' and 0 <= left <= SOON_DAYS or event == 'licencia_vencida' and left < 0:
        return dict(info, cuando=_day(row['expires_at']), variant=row['expires_at'][:10])
    return None


def subject(c, event, source, today=None):
    """Datos del aviso si sigue siendo cierto con los datos actuales; None si no corresponde."""
    kind, ref = _parse(source)
    if event not in KINDS or KINDS[event][0] != kind:
        return None
    if kind == SALE:
        return _sale_info(c, event, ref)
    from reception import reception_now
    return _unit_info(c, event, ref, today or reception_now().date())


def _key(event, source, info):
    return ('lic:%s:%s:%s' % (event, source, info.get('variant', '')))[:120]


def options(c, kind, ref_id, now, env=None):
    """Avisos disponibles para una venta o una licencia, con vista previa, motivo si no se puede y el historial de lo enviado."""
    source = source_for(kind, ref_id)
    cfg = wa.settings(c)
    base = None
    events = []
    for code, (k, rule) in KINDS.items():
        if k != kind:
            continue
        info = subject(c, code, source, now.date())
        entry = {'code': code, 'label': wa.EVENTS[code][0], 'rule': rule, 'available': False, 'reason': '', 'preview': '', 'template': bool(cfg['events'][code]['template'])}
        if not info:
            entry['reason'] = 'No corresponde ahora: ' + rule[0].lower() + rule[1:]
        else:
            base = base or info
            msg = wa.compose(code, info, cfg)
            entry['preview'] = msg['preview']
            _, reason = wa.blockers(c, code, info, cfg, env)
            if not reason and c.execute('SELECT 1 FROM whatsapp_outbox WHERE dedupe_key=?', (_key(code, source, info),)).fetchone():
                reason = 'Este aviso ya se registró para el cliente; revisa el historial.'
            entry['reason'] = reason
            entry['available'] = not reason
        events.append(entry)
    if base is None:
        base = _contact(c, kind, ref_id)
    number = wa.number_for(base['phone']) if base else ''
    consent = wa.consent_state(c, number, client_id=base.get('client_id'), scoped=True) if base and number else {'state': 'sin_numero'}
    items = [wa.item(c, r, env) for r in c.execute('SELECT * FROM whatsapp_outbox WHERE source=? ORDER BY id DESC LIMIT 30', (source,))]
    return {'ready': wa.ready(env), 'number': wa._mask_phone(number), 'valid_number': bool(number), 'consent': consent, 'events': events, 'items': items}


def _contact(c, kind, ref_id):
    if kind == SALE:
        row = c.execute("SELECT s.client_id,COALESCE(cl.phone,'') phone FROM license_sales s JOIN clients cl ON cl.id=s.client_id WHERE s.id=?", (ref_id,)).fetchone()
    else:
        row = c.execute("SELECT u.client_id,COALESCE(cl.phone,'') phone FROM license_units u JOIN clients cl ON cl.id=u.client_id WHERE u.id=?", (ref_id,)).fetchone()
    return dict(row) if row else None


def send(c, user, now, kind, ref_id, event, confirmed, env=None):
    """Envío manual confirmado por el personal. Mismas reglas que el resto del Centro de WhatsApp; nada se envía sin consentimiento,
    sin plantilla aprobada asignada o si el aviso ya no es cierto."""
    if wa._role(user) != 'administrador':
        raise wa.WhatsAppError('Acceso no permitido.', 403)
    if event not in KINDS or KINDS[event][0] != kind:
        raise wa.WhatsAppError('Elige un aviso de esta venta o licencia.', 400)
    if confirmed is not True:
        raise wa.WhatsAppError('Confirma el envío después de revisar la vista previa.', 400)
    if not wa.ready(env):
        raise wa.WhatsAppError('WhatsApp Business no está configurado en el servidor.', 409)
    source = source_for(kind, ref_id)
    info = subject(c, event, source, now.date())
    if not info:
        raise wa.WhatsAppError('Este aviso no corresponde con los datos actuales.', 409)
    cfg = wa.settings(c)
    reason_kind, reason = wa.blockers(c, event, info, cfg, env)
    if reason:
        raise wa.WhatsAppError(reason, 409)
    msg = wa.compose(event, info, cfg)
    cur = c.execute('INSERT INTO whatsapp_outbox(dedupe_key,event,source,order_id,client_id,recipient,template,template_lang,params,preview,status,detail,reason_kind,'
                    'next_attempt_at,created_by,created_at,updated_at) VALUES (?,?,?,NULL,?,?,?,?,?,?,?,?,?,?,?,?,?) ON CONFLICT(dedupe_key) DO NOTHING',
                    (_key(event, source, info), event, source, info['client_id'], wa.number_for(info['phone']), msg['template'], msg['lang'],
                     json.dumps(msg['params'], ensure_ascii=False), msg['preview'], 'pendiente', '', '', wa.stamp(now), user['id'], wa.stamp(now), wa.stamp(now)))
    if not cur.rowcount:
        raise wa.WhatsAppError('Este aviso ya se registró para el cliente; revisa el historial.', 409)
    nid = cur.lastrowid
    c.commit()
    rows = wa.process(c, now, [nid], env=env)
    row = rows[0] if rows else c.execute('SELECT * FROM whatsapp_outbox WHERE id=?', (nid,)).fetchone()
    return wa.item(c, row, env)
