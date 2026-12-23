"""WhatsApp Business Center 4.1 · ADI Smart Template Automation 4.1.

Punto único para preparar y enviar WhatsApp desde una cita, una orden o una proforma. La persona elige el TIPO de mensaje; el motor decide
la plantilla: la que corresponde a ese tipo, APROBADA por Meta en este momento, en español y con las variables exactas. Nadie elige
plantillas a mano. No crea una integración paralela: cada envío lo hace el módulo existente (cola, idempotencia, webhook y autorizaciones)."""
import hashlib
import json
import re

import appointment_whatsapp as aw
import phones
import proforma_whatsapp
import proformas
import smart_link_whatsapp as slw
import whatsapp_business as wa

MODULES = {'cita': 'Cita', 'orden': 'Orden de reparación', 'proforma': 'Proforma'}
NO_TEMPLATE = 'No existe una plantilla aprobada disponible para este tipo de mensaje.'
CONSENT = {'autorizado': 'Autorizado', 'sin_autorizacion': 'Sin autorización', 'revocada': 'Autorización revocada', 'pendiente': 'Pendiente de verificación'}
FOLLOW = 'seguimiento'
# Avisos de una orden que una persona puede enviar, y en qué estado de la orden son ciertos (vacío: en cualquiera).
ORDER_STATES = {'orden_registrada': ('pendiente',), 'diagnostico': ('diagnostico',), 'diagnostico_terminado': ('diagnostico', 'presupuesto', 'esperando_cliente', 'esperando_repuesto', 'reparacion', 'pruebas'),
                'esperando_cliente': ('esperando_cliente',), 'esperando_repuesto': ('esperando_repuesto',), 'revision_recurrente': ('revision_recurrente',), 'reparacion_iniciada': ('reparacion',),
                'reparacion_finalizada': ('pruebas',), 'listo': ('listo', 'espera_entrega'), 'recordatorio_entrega': ('listo', 'espera_entrega'), 'entregado': ('entregado',),
                'presupuesto_pendiente': (), 'presupuesto_aprobado': (), 'presupuesto_rechazado': (), 'orden_cancelada': (), 'prorroga_retiro': ()}
PART_STAGE = {'repuesto_solicitado': ('confirmado', 'preparacion'), 'repuesto_enviado': ('transito',), 'repuesto_recibido': ('recibido',)}
CANCELLED = ('interrumpido',)


class CenterError(Exception):
    def __init__(self, message, status=400):
        super().__init__(message)
        self.status = status


def stamp_of(*parts):
    return hashlib.sha256(json.dumps(parts, ensure_ascii=False, sort_keys=True).encode()).hexdigest()[:24]


def show(template, params):
    """Texto real que recibirá el cliente. None si quedara alguna variable sin completar."""
    by = {str(p['type']).upper(): p for p in template['components']}
    if any(not str(p).strip() for p in params):
        return None
    body = re.sub(r'{{(\d+)}}', lambda m: params[int(m[1]) - 1] if int(m[1]) <= len(params) else m[0], by['BODY']['text'])
    if '{{' in body:
        return None
    return {'header': (by.get('HEADER') or {}).get('text', ''), 'body': body, 'footer': (by.get('FOOTER') or {}).get('text', ''),
            'buttons': [b.get('text', '') for b in (by.get('BUTTONS') or {}).get('buttons') or []]}


def consent_view(c, phone, client_id, alternative=False, contact_error=''):
    """Estado vigente de la autorización. Solo lectura: nunca la concede ni la cambia."""
    number = phone
    if not number or contact_error:
        return {'state': 'pendiente', 'label': CONSENT['pendiente'], 'text': contact_error or 'Falta un celular válido para comprobar la autorización.', 'ok': False}
    scoped = wa.consent_state(c, number, client_id=client_id, scoped=True)
    raw = wa.consent_state(c, number)
    if scoped['state'] == 'rechazado':
        return {'state': 'revocada', 'label': CONSENT['revocada'], 'text': 'El cliente pidió no recibir mensajes por WhatsApp. No se le envía nada.', 'ok': False}
    if scoped['state'] == 'aceptado':
        return {'state': 'autorizado', 'label': CONSENT['autorizado'], 'text': 'Registrada: ' + scoped.get('source_label', ''), 'ok': True, 'at': scoped.get('recorded_at', '')}
    if alternative:
        return {'state': 'autorizado', 'label': CONSENT['autorizado'], 'text': 'Autorizó las comunicaciones de su cita.', 'ok': True}
    if raw['state'] == 'aceptado':
        return {'state': 'pendiente', 'label': CONSENT['pendiente'], 'text': 'La autorización de este número pertenece a otra ficha. Verifícala con el cliente.', 'ok': False}
    return {'state': 'sin_autorizacion', 'label': CONSENT['sin_autorizacion'], 'text': 'El cliente no tiene registrada su autorización para recibir mensajes por WhatsApp.', 'ok': False}


# ---- Motor de resolución -------------------------------------------------------------------------------------------------------------

def resolve_event(event, templates, cfg):
    """Plantilla de un aviso de orden: la asignada a ese aviso (o la general, solo si es la que ese aviso tiene asignada en la configuración)."""
    ev, group = cfg['events'][event], wa.EVENTS[event][1]
    name = ev['template'] or (cfg['general_template'] if group not in ('pago', 'licencia') else '')
    lang = (ev['lang'] if ev['template'] else '') or cfg['general_lang'] or 'es'
    if not name:
        return None
    for t in templates:
        if t.get('name') == name and t.get('language') == lang and t.get('status') == 'APPROVED' and aw.compatible(t, 'confirmacion', '', ordered=False):
            return t
    return None


def why_order(c, order, event, part):
    """Por qué este aviso no sería cierto ahora ('' si lo es)."""
    group = wa.EVENTS[event][1]
    if group == 'pago':
        return '' if wa.money_fact(c, event, order['id']) else ('La orden no tiene un pago confirmado.' if event == 'pago_confirmado' else 'La orden no tiene saldo pendiente.')
    if group == 'licencia':
        return '' if wa.license_fact(c, event, order['id']) else ('La orden no tiene licencias entregadas.' if event == 'licencia_entregada' else 'Ninguna licencia de la orden vence en 30 días o menos.')
    if group == 'repuesto':
        return '' if part and part['stage'] in PART_STAGE.get(event, ()) else 'El pedido de repuesto no está en esa etapa.'
    if event == 'presupuesto_pendiente':
        return '' if wa._quote_pending(c, order['id']) else 'La orden no tiene un presupuesto pendiente de respuesta.'
    if event in ('presupuesto_aprobado', 'presupuesto_rechazado'):
        row = c.execute("SELECT status FROM quotes WHERE order_id=? AND deleted_at='' AND status NOT IN ('borrador','cancelado') ORDER BY version DESC,id DESC LIMIT 1", (order['id'],)).fetchone()
        wanted = ('aprobado', 'parcial') if event.endswith('aprobado') else ('rechazado',)
        return '' if row and row['status'] in wanted else 'El último presupuesto no tiene esa decisión.'
    if event == 'orden_cancelada':
        import order_cancellations
        cur = order_cancellations.current(c, order['id'])
        return '' if cur and cur['state'] in ('cancelada', 'cerrada') else 'La orden no tiene una cancelación vigente.'
    if event == 'prorroga_retiro':
        return '' if wa.subject(c, event, order['id']) else 'La orden no tiene una prórroga vigente.'
    states = ORDER_STATES.get(event)
    return '' if states and order['status'] in states else 'No corresponde al estado actual de la orden.'


def order_events():
    return [k for k in ORDER_STATES if k in wa.EVENTS] + [k for k in PART_STAGE if k in wa.EVENTS] + [k for k, v in wa.EVENTS.items() if v[1] in ('pago', 'licencia')]


def order_key(order, event, now):
    return 'manual:%d:%s:%s' % (order['id'], event, now.strftime('%Y%m%d'))


def latest_part(c, oid):
    row = c.execute("SELECT id,stage FROM order_part_requests WHERE order_id=? AND situation!='cancelado' ORDER BY id DESC LIMIT 1", (oid,)).fetchone()
    return dict(row) if row else None


def history(c, where, args, user):
    """Historial con estados reales. Los detalles técnicos solo viajan para administración."""
    out = []
    for r in c.execute("SELECT w.*,COALESCE(u.name,'') actor FROM whatsapp_outbox w LEFT JOIN users u ON u.id=w.created_by WHERE " + where + ' ORDER BY w.id DESC LIMIT 60', args):
        info = wa.item(c, r)
        label = aw.state_label(r) if str(r['event']).startswith(wa.APPOINTMENT_DIRECT) and r['status'] == 'enviado' else 'Cancelado' if r['status'] == 'omitido' and r['reason_kind'] in CANCELLED else wa.STATE_LABELS[r['status']]
        direct = r['source'] == aw.SOURCE or r['event'] in wa.LINK_EVENTS
        row = {'id': r['id'], 'label': info['label'], 'status': r['status'], 'status_label': label, 'detail': r['detail'], 'created_at': r['created_at'], 'updated_at': r['updated_at'], 'actor': r['actor'] or 'Sistema',
               'recipient': info['recipient'], 'attempts': r['attempts'], 'sent_at': r['sent_at'], 'delivered_at': r['delivered_at'], 'read_at': r['read_at'], 'can_retry': False if direct else info['can_retry']}
        if user['role'] == 'administrador':
            row['technical'] = {'template': r['template'], 'language': r['template_lang'], 'params': info['params'], 'message_id': r['provider_id'], 'error_code': r['error_code'], 'reason': r['reason_kind']}
        out.append(row)
    return out


# ---- Adaptadores: la misma forma para cada módulo -------------------------------------------------------------------------------------

def entry(kind, label, why, state, detail, template, params, phone, dup='', delivery=None, extra=''):
    """Un tipo de mensaje ya resuelto. `blocked` explica por qué no se puede enviar; la vista previa se muestra aunque falte autorización."""
    preview = show(template, params) if template else None
    blocked = why or (detail if state != 'verificado' else NO_TEMPLATE if not template else 'Faltan datos para completar el mensaje.' if not preview else dup)
    return {'kind': kind, 'label': label, 'applies': not why, 'blocked': blocked, 'available': bool(template), 'preview': preview, 'delivery': delivery,
            'mark': stamp_of(kind, phone, template['name'], template['language'], params, extra) if template and preview else '', '_template': template}


def _cita(c, aid, now, base, user, found, env):
    if user['role'] != 'administrador':
        raise CenterError('Solo administración envía mensajes de WhatsApp desde la cita.', 403)
    row = aw.get(c, aid)
    state, templates, detail = found
    cfg = wa.settings(c)
    phone, reason = aw.recipient(c, row)
    kinds = []
    for kind, (label, *_) in aw.KINDS.items():
        why = aw.applies(c, row, kind, now)
        options = aw.options(kind, templates, cfg, base) if state == 'verificado' else []
        template = options[0] if options else None
        dup, own = aw.duplicate(c, row, kind, now) if not why else ('', None)
        kinds.append(entry(kind, label, why, state, detail, template, aw.params_for(row, kind, template) if template else [], phone, dup, aw.delivery(own), row['generation']))
    return {'title': row['public_code'], 'client': row['customer_name'], 'phone': phone, 'reason': reason, 'kinds': kinds, 'recommended': aw.recommended(c, row, now),
            'consent': consent_view(c, phone, row['client_id'], bool(row['communications_consent'])),
            'register': {'path': '/api/clients/%d/whatsapp/consent' % row['client_id'], 'phone': phone} if row['client_id'] and phone else None,
            'history': history(c, 'w.appointment_id=?', (row['id'],), user), '_row': row}


def _orden(c, oid, now, base, user, found, env):
    if user['role'] not in ('administrador', 'tecnico'):
        raise CenterError('Acceso no permitido.', 403)
    order = wa._order(c, oid)
    if not order:
        raise CenterError('Orden no disponible.', 404)
    order = dict(order)
    state, templates, detail = found
    cfg = wa.settings(c)
    phone = wa.number_for(order['phone'])
    part, kinds = latest_part(c, oid), []
    # Enlace de seguimiento: módulo propio (token solo en el botón).
    info = slw.prepare(c, oid, now, base, env, found=found)
    link_order = slw._order(c, oid)
    tstate, template, tdetail = slw.audit_template(base, env, found=found)
    params = [' '.join((link_order['client_name'] or '').split())[:300] or 'Cliente', link_order['code']]
    delivery = info['delivery']
    kinds.append(entry(FOLLOW, 'Seguimiento de reparación', '' if info['link']['active'] else 'La orden no tiene un enlace de seguimiento activo.', state, detail, template, params, phone,
                       '' if not delivery or delivery['retry'] else 'Este enlace ya se envió.' if delivery['status'] in aw.ALIVE else delivery['detail'], delivery, info['link']['masked']))
    for event in order_events():
        why = why_order(c, order, event, part)
        template = resolve_event(event, templates, cfg) if state == 'verificado' else None
        subject = wa.subject(c, event, oid, part['id'] if part and wa.EVENTS[event][1] == 'repuesto' else None) if not why else None
        message = wa.compose(event, subject, cfg) if subject else None
        own = c.execute('SELECT 1 FROM whatsapp_outbox WHERE dedupe_key=?', (order_key(order, event, now),)).fetchone() if not why else None
        dup = 'Este aviso ya se registró hoy para la orden.' if own else wa._repeated(c, event, oid, None, now) if not why else ''
        kinds.append(entry(event, wa.EVENTS[event][0], why, state, detail, template, message['params'] if message else [], phone, dup, None, order['status']))
    ready = next((k['kind'] for k in kinds if k['applies'] and not k['blocked']), FOLLOW)
    consent = consent_view(c, phone, order['client_id'])
    return {'title': order['code'], 'client': order['client'], 'phone': phone, 'reason': '' if phone else 'El cliente no tiene un celular válido para WhatsApp.', 'kinds': kinds, 'recommended': ready, 'consent': consent,
            'register': {'path': '/api/orders/%d/whatsapp/consent' % oid, 'phone': phone} if phone else None, 'history': history(c, 'w.order_id=?', (oid,), user), '_row': order, '_part': part}


def _proforma(c, pid, token, now, base, user, found, env):
    if user['role'] not in ('administrador', 'tecnico'):
        raise CenterError('Acceso no permitido.', 403)
    row, link = proforma_whatsapp._link(c, pid, token, now)
    info = proforma_whatsapp.prepare(c, pid, token, now, base, env, found=found)
    state, templates, detail = found
    tstate, template, tdetail = proforma_whatsapp.audit_template(base, env, found=found)
    phone, contact = proforma_whatsapp._verified_phone(c, row)
    params = proforma_whatsapp._preview(row, template)[0] if template else []
    delivery = info['delivery']
    dup = '' if not delivery or delivery['retry'] else 'Este enlace ya se envió.' if delivery['status'] in aw.ALIVE else delivery['detail']
    return {'title': row['code'], 'client': row['client_name'], 'phone': phone, 'reason': contact, 'recommended': 'proforma',
            'kinds': [entry('proforma', 'Envío de proforma', '', state, detail, template, params, phone, dup, delivery, link['id'])],
            'consent': consent_view(c, phone, row['client_id'], contact_error=contact),
            'register': {'path': '/api/proformas/%d' % pid, 'phone': phone, 'action': 'whatsapp_consent', 'token': True} if row['client_id'] and phone else None,
            'history': history(c, 'w.event=? AND w.dedupe_key LIKE ?', (wa.PROFORMA_EVENT, 'proforma:%d:%%' % pid), user), '_row': dict(row)}


def _context(c, module, ref, token, now, base, user, found, env):
    if module not in MODULES or not str(ref).isdigit():
        raise CenterError('Origen del mensaje no válido.')
    try:
        if module == 'cita':
            return _cita(c, int(ref), now, base, user, found, env)
        if module == 'orden':
            return _orden(c, int(ref), now, base, user, found, env)
        if not isinstance(token, str):
            raise CenterError('Enlace de proforma inválido.')
        return _proforma(c, int(ref), token, now, base, user, found, env)
    except (aw.AppointmentWhatsAppError, slw.SmartLinkWhatsAppError, proformas.ProformaError, wa.WhatsAppError) as error:
        raise CenterError(str(error), error.status)


def prepare(c, module, ref, now, base, user, token=None, env=None):
    """Todo lo que muestra la ventana. Sin plantillas a elegir, sin tokens y sin credenciales."""
    found = wa.template_catalog(env)
    ctx = _context(c, module, ref, token, now, base, user, found, env)
    consent = ctx['consent']
    ok = consent['ok'] and not ctx['reason']
    kinds = [{k: v for k, v in kind.items() if not k.startswith('_')} for kind in ctx['kinds']]
    for kind in kinds:
        kind['can_send'] = bool(ok and kind['applies'] and not kind['blocked'] and kind['mark'])
    return {'module': module, 'module_label': MODULES[module], 'title': ctx['title'], 'client': ctx['client'], 'recipient': '+' + ctx['phone'] if ctx['phone'] else '', 'reason': ctx['reason'],
            'consent': consent, 'register': dict(ctx['register'], sources={k: v for k, v in wa.CONSENT_SOURCES.items() if k != 'baja'}) if ctx['register'] else None, 'kinds': kinds, 'recommended': ctx['recommended'],
            'template_state': found[0], 'template_detail': '' if found[0] == 'verificado' else found[2], 'history': ctx['history']}


def status(c, module, ref, now, user, token=None):
    """Solo el historial (sondeo): no consulta plantillas."""
    if module == 'cita' and user['role'] == 'administrador':
        return history(c, 'w.appointment_id=?', (int(ref),), user)
    if module == 'orden' and user['role'] in ('administrador', 'tecnico'):
        return history(c, 'w.order_id=?', (int(ref),), user)
    if module == 'proforma' and user['role'] in ('administrador', 'tecnico'):
        return history(c, 'w.event=? AND w.dedupe_key LIKE ?', (wa.PROFORMA_EVENT, 'proforma:%d:%%' % int(ref)), user)
    raise CenterError('Acceso no permitido.', 403)


def send(c, module, ref, data, user, now, base, env=None):
    """Envío confirmado. Vuelve a resolver plantilla, variables y autorización; si algo cambió desde la vista previa, no envía."""
    c.commit()
    found = wa.template_catalog(env)
    token, kind = data.get('token'), str(data.get('kind', ''))
    ctx = _context(c, module, ref, token, now, base, user, found, env)
    chosen = next((k for k in ctx['kinds'] if k['kind'] == kind), None)
    if not chosen:
        raise CenterError('Tipo de mensaje no válido.')
    if not ctx['consent']['ok'] or ctx['reason']:
        raise CenterError(ctx['reason'] or ctx['consent']['text'], 409)
    if chosen['blocked']:
        raise CenterError(chosen['blocked'], 409)
    if data.get('recipient') != '+' + ctx['phone'] or data.get('mark') != chosen['mark']:
        raise CenterError('El destinatario o el mensaje cambió. Revisa la vista previa actualizada antes de enviar.', 409)
    template = chosen['_template']
    request = {'kind': kind, 'recipient': '+' + ctx['phone'], 'template': template['name'], 'language': template['language']}
    try:
        if module == 'cita':
            return aw.send(c, int(ref), request, user, now, base, env, found=found)
        if module == 'proforma':
            return proforma_whatsapp.send(c, int(ref), token, request, user, now, base, env, found=found)
        if kind == FOLLOW:
            return slw.send(c, int(ref), request, user, now, base, env, found=found)
        return _send_event(c, ctx, kind, template, user, now, env)
    except (aw.AppointmentWhatsAppError, slw.SmartLinkWhatsAppError, proformas.ProformaError, wa.WhatsAppError) as error:
        raise CenterError(str(error), error.status)


def _send_event(c, ctx, event, template, user, now, env):
    order, part = ctx['_row'], ctx.get('_part')
    c.execute('BEGIN IMMEDIATE')
    cfg = wa.settings(c)
    subject = wa.subject(c, event, order['id'], part['id'] if part and wa.EVENTS[event][1] == 'repuesto' else None)
    message = wa.compose(event, subject, cfg) if subject else None
    if not message or (message['template'], message['lang']) != (template['name'], template['language']):
        raise CenterError('El destinatario o el mensaje cambió. Revisa la vista previa actualizada antes de enviar.', 409)
    nid = wa.enqueue(c, event, order_key(order, event, now), now, order_id=order['id'], part_request_id=part['id'] if part and wa.EVENTS[event][1] == 'repuesto' else None, source='manual', actor=user['id'], manual=True, env=env)
    if not nid:
        row = c.execute('SELECT * FROM whatsapp_outbox WHERE dedupe_key=?', (order_key(order, event, now),)).fetchone()
        raise CenterError(row['detail'] if row and row['status'] == 'omitido' else 'Este aviso ya se registró hoy para la orden.', 409)
    c.commit()
    rows = wa.process(c, now, [nid], env=env)
    row = rows[0] if rows else dict(c.execute('SELECT * FROM whatsapp_outbox WHERE id=?', (nid,)).fetchone())
    return {'id': row['id'], 'status': row['status'], 'label': 'Error' if row['status'] == 'fallido' else wa.STATE_LABELS[row['status']], 'detail': row['detail'], 'retry': False}
