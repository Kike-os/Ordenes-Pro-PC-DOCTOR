"""Envío del Smart Link de seguimiento mediante WhatsApp Business (Meta Cloud API).

- Plantilla UTILITY con botón URL dinámico sobre el slug corto `/seguimiento/{{1}}`.
- El token del enlace NUNCA se guarda en whatsapp_outbox (solo viaja en el parámetro del botón).
- Requiere autorización vigente del cliente (whatsapp_consents) y un enlace de seguimiento activo.
- El envío es inmediato (como proformas): no depende de la cola automática de avisos de estado.
- En pruebas, `whatsapp_business.TRANSPORT` simula Meta; no hay envíos reales.
"""
import os
import re
from datetime import timedelta

import phones
import smart_links
import whatsapp_business as wa

EVENT = 'seguimiento_enlace'
NAME = 'pcdoctor_envio_seguimiento_v1'
HEADER = 'SEGUIMIENTO DE REPARACIÓN'
BODY = ('Hola {{1}}, el seguimiento de tu orden {{2}} de PC-DOCTOR S.A. está disponible. '
        'Usa el botón para consultar el avance de tu servicio técnico.')
BUTTON = 'Ver seguimiento'
SERVICE = 'seguimiento-reparacion'


class SmartLinkWhatsAppError(Exception):
    def __init__(self, message, status=400):
        super().__init__(message)
        self.status = status


def template_definition(base):
    path = base.rstrip('/') + '/' + smart_links.slug_for(SERVICE) + '/'
    return {
        'name': NAME,
        'category': 'UTILITY',
        'language': 'es',
        'parameter_format': 'POSITIONAL',
        'components': [
            {'type': 'HEADER', 'format': 'TEXT', 'text': HEADER},
            {'type': 'BODY', 'text': BODY, 'example': {'body_text': [['Ana Pérez', 'OR-000123']]}},
            {'type': 'BUTTONS', 'buttons': [{
                'type': 'URL',
                'text': BUTTON,
                'url': path + '{{1}}',
                'example': [path + 'ejemplo_ficticio_de_token_privado_0001'],
            }]},
        ],
    }


def compatible(template, base):
    components = template.get('components') or []
    if (template.get('category') != 'UTILITY'
            or template.get('parameter_format', 'POSITIONAL') != 'POSITIONAL'
            or not re.fullmatch(r'es(?:_[A-Z]{2})?', template.get('language', ''))
            or sorted(p['type'] for p in components) != ['BODY', 'BUTTONS', 'HEADER']):
        return False
    parts = {p['type']: p for p in components}
    header, body = parts['HEADER'], parts['BODY'].get('text', '')
    buttons = parts['BUTTONS'].get('buttons') or []
    expected_url = base.rstrip('/') + '/' + smart_links.slug_for(SERVICE) + '/{{1}}'
    return (header.get('format') == 'TEXT' and '{{' not in header.get('text', '')
            and re.findall(r'{{(.*?)}}', body) == ['1', '2']
            and re.search(r'\b(?:hola|estimad[oa])[^{}\n]{0,30}\{\{1\}\}', body, re.IGNORECASE) is not None
            and re.search(r'\borden[^{}\n]{0,40}\{\{2\}\}', body, re.IGNORECASE) is not None
            and len(buttons) == 1 and buttons[0].get('type') == 'URL'
            and buttons[0].get('url') == expected_url
            and (buttons[0].get('text') or '').strip())


def audit_template(base, env=None, submit=False):
    env = os.environ if env is None else env
    cfg = wa.config(env)
    if not (wa.ready(env) and cfg['waba']):
        return 'sin_configuracion', None, 'Falta configurar la cuenta de WhatsApp Business en el servidor.'
    preferred = env.get('WHATSAPP_SEGUIMIENTO_TEMPLATE', '').strip() or NAME
    path = cfg['waba'] + '/message_templates'
    query = {'fields': 'name,status,language,category,components,parameter_format', 'limit': 100}
    matches, cursors = [], set()
    while True:
        code, result = wa.call('GET', path, env, query=query)
        if code != 200 or not isinstance(result.get('data'), list):
            return 'sin_verificar', None, 'No se pudo consultar la aprobación de la plantilla en Meta.'
        for template in result['data']:
            text = ' '.join(p.get('text', '') for p in template.get('components') or [])
            name = template.get('name', '')
            if name in (NAME, preferred) or 'seguimiento' in (name + ' ' + text).lower():
                matches.append(template)
        paging = result.get('paging') or {}
        if not paging.get('next'):
            break
        cursor = (paging.get('cursors') or {}).get('after')
        if not cursor or cursor in cursors:
            return 'sin_verificar', None, 'Meta no devolvió el catálogo completo de plantillas.'
        cursors.add(cursor)
        query['after'] = cursor
    approved = [t for t in matches if t.get('status') == 'APPROVED' and compatible(t, base)]
    if approved:
        approved.sort(key=lambda t: (t['name'] != preferred, t['name'], t['language'] != 'es', t['language']))
        return 'aprobada', approved[0], 'Plantilla aprobada por Meta.'
    if any(t.get('status') == 'PENDING' and compatible(t, base) for t in matches):
        return 'pendiente', None, 'La plantilla de seguimiento está pendiente de aprobación por Meta.'
    if matches:
        statuses = ', '.join(sorted({str(t.get('status') or 'SIN ESTADO') for t in matches}))
        return 'no_disponible', None, 'No hay una plantilla de seguimiento aprobada y compatible. Estado en Meta: ' + statuses + '.'
    if submit:
        code, result = wa.call('POST', path, env, template_definition(base))
        if 200 <= code < 300 and result.get('id'):
            return 'presentada', None, 'Plantilla presentada a Meta. Estado: %s.' % (result.get('status') or 'por verificar')
        return 'sin_verificar', None, 'Meta no confirmó el registro de la plantilla (HTTP %d).' % code
    return 'no_disponible', None, 'Meta no tiene registrada una plantilla para el seguimiento de reparación.'


def _order(c, oid):
    row = c.execute(
        "SELECT o.id,o.code,c.id client_id,c.name client_name,c.phone client_phone "
        "FROM orders o JOIN devices d ON d.id=o.device_id JOIN clients c ON c.id=d.client_id WHERE o.id=?",
        (oid,),
    ).fetchone()
    if not row:
        raise SmartLinkWhatsAppError('Orden no disponible.', 404)
    return dict(row)


def _active_link(c, oid):
    row = c.execute(
        "SELECT id,token,created_at FROM order_tracking_links "
        "WHERE order_id=? AND revoked_at='' ORDER BY id DESC LIMIT 1",
        (oid,),
    ).fetchone()
    return dict(row) if row else None


def _key(oid, link_id):
    return 'seguimiento:%d:%d' % (oid, link_id)


def _verified_phone(c, order):
    phone = phones.whatsapp(order['client_phone'])
    if order['client_id']:
        client = c.execute('SELECT phone FROM clients WHERE id=?', (order['client_id'],)).fetchone()
        if not client or phones.whatsapp(client['phone']) != phone:
            return '', 'Los datos de la ficha del cliente cambiaron. Verifica el celular en la orden.'
    if not phone:
        return '', 'El cliente necesita un celular válido para WhatsApp.'
    return phone, ''


def _recipient(c, order):
    phone, reason = _verified_phone(c, order)
    if reason:
        return phone, reason
    if wa.consent_state(c, phone, client_id=order['client_id'], scoped=True)['state'] != 'aceptado':
        return phone, 'Se requiere la autorización vigente de este cliente para recibir mensajes en este número.'
    return phone, ''


def history(c, oid):
    return [dict(row) for row in c.execute(
        "SELECT w.status,w.detail,w.error_code,w.attempts,w.recipient,w.template,w.template_lang,"
        "w.provider_id,w.created_at,w.sent_at,w.delivered_at,w.read_at,"
        "json_extract(w.params,'$[0]') client_name,json_extract(w.params,'$[1]') order_code,"
        "COALESCE(u.name,'') actor FROM whatsapp_outbox w LEFT JOIN users u ON u.id=w.created_by "
        "WHERE w.event=? AND w.order_id=? ORDER BY w.id DESC",
        (EVENT, oid),
    )]


def _delivery(row):
    if not row:
        return None
    return {
        'status': row['status'],
        'label': 'Error' if row['status'] == 'fallido' else wa.STATE_LABELS[row['status']],
        'detail': row['detail'],
        'retry': row['status'] == 'fallido' and not row['permanent'] and row['attempts'] < wa.MAX_TOTAL,
    }


def _preview(order, template):
    params = [' '.join((order['client_name'] or '').split())[:300] or 'Cliente', order['code']]
    parts = {p['type']: p for p in template['components']}
    body = re.sub(r'{{([12])}}', lambda match: params[int(match[1]) - 1], parts['BODY']['text'])
    button = ((parts.get('BUTTONS') or {}).get('buttons') or [{}])[0].get('text') or BUTTON
    return params, {'header': parts['HEADER']['text'], 'body': body, 'button': button}


def delivery_status(c, oid):
    link = _active_link(c, oid)
    if not link:
        return None
    return _delivery(c.execute(
        'SELECT * FROM whatsapp_outbox WHERE dedupe_key=?',
        (_key(oid, link['id']),),
    ).fetchone())


def register_consent(c, oid, data, user, now):
    order = _order(c, oid)
    phone, reason = _verified_phone(c, order)
    if reason or not order['client_id'] or data.get('phone') != phone:
        raise SmartLinkWhatsAppError(
            reason or 'Verifica el cliente y su celular registrado antes de guardar la autorización.',
            409,
        )
    try:
        return wa.client_consent(c, order['client_id'], user, data, now)
    except wa.WhatsAppError as error:
        raise SmartLinkWhatsAppError(str(error), error.status) from error


def prepare(c, oid, now, base, env=None):
    order = _order(c, oid)
    link = _active_link(c, oid)
    phone, reason = _recipient(c, order) if link else ('', 'La orden no tiene un enlace de seguimiento activo.')
    if link and not reason:
        phone, reason = _recipient(c, order)
    elif link:
        phone, contact_error = _verified_phone(c, order)
        if contact_error and not reason:
            reason = contact_error
    state, template, template_detail = audit_template(base, env)
    delivery = None
    if link:
        delivery = _delivery(c.execute(
            'SELECT * FROM whatsapp_outbox WHERE dedupe_key=?',
            (_key(oid, link['id']),),
        ).fetchone())
    valid_phone, contact_error = _verified_phone(c, order)
    consent = None
    if order['client_id'] and valid_phone and not contact_error:
        consent = {
            'state': wa.consent_state(c, valid_phone, client_id=order['client_id'], scoped=True)['state'],
            'sources': {key: value for key, value in wa.CONSENT_SOURCES.items() if key != 'baja'},
        }
    present = smart_links.present(smart_links.url(SERVICE, link['token'])) if link else {}
    return {
        'recipient': '+' + phone if phone else '',
        'reason': reason if link else 'La orden no tiene un enlace de seguimiento activo.',
        'template_state': state,
        'template_detail': template_detail,
        'template': template['name'] if template else '',
        'language': template['language'] if template else '',
        'preview': _preview(order, template or template_definition(base))[1],
        'delivery': delivery,
        'consent': consent,
        'link': {
            'active': bool(link),
            'label': present.get('label') or 'Seguimiento de Reparación',
            'slug': present.get('slug') or smart_links.slug_for(SERVICE),
            'masked': present.get('masked') or '',
            'action': present.get('action') or BUTTON,
        },
        'history': history(c, oid),
    }


def send(c, oid, data, user, now, base, env=None):
    state, template, detail = audit_template(base, env)
    c.commit()
    c.execute('BEGIN IMMEDIATE')
    order = _order(c, oid)
    link = _active_link(c, oid)
    if not link:
        raise SmartLinkWhatsAppError('La orden no tiene un enlace de seguimiento activo.', 409)
    key = _key(oid, link['id'])
    existing = c.execute('SELECT * FROM whatsapp_outbox WHERE dedupe_key=?', (key,)).fetchone()
    if existing and not _delivery(existing)['retry']:
        return _delivery(existing)
    phone, reason = _recipient(c, order)
    if reason:
        raise SmartLinkWhatsAppError(reason, 409)
    if state != 'aprobada':
        raise SmartLinkWhatsAppError(detail, 409)
    if (data.get('recipient'), data.get('template'), data.get('language')) != (
        '+' + phone, template['name'], template['language'],
    ):
        raise SmartLinkWhatsAppError(
            'El destinatario o la plantilla cambió. Actualiza la vista previa antes de enviar.',
            409,
        )
    if existing and existing['recipient'] != phone:
        raise SmartLinkWhatsAppError(
            'El número cambió desde el primer intento. Genera un enlace nuevo después de verificar al cliente.',
            409,
        )
    if c.execute(
        "SELECT 1 FROM whatsapp_outbox WHERE event=? AND order_id=? AND dedupe_key<>? "
        "AND (status IN ('pendiente','enviando') OR reason_kind='incierto')",
        (EVENT, oid, key),
    ).fetchone():
        raise SmartLinkWhatsAppError(
            'Hay un envío anterior sin confirmación. Revisa el historial antes de enviar otro enlace.',
            409,
        )
    if wa.monthly_outbound_count(c, now) >= wa.MAX_MONTHLY_WA_MESSAGES:
        raise SmartLinkWhatsAppError('Se alcanzó el límite mensual de mensajes de WhatsApp.', 409)
    params, preview = _preview(order, template)
    outbox = wa.reserve_seguimiento(c, key, phone, order, template, params, preview, user, now, existing)
    c.commit()
    return _delivery(wa.send_seguimiento(c, outbox, link['token'], now, env))


if __name__ == '__main__':
    import argparse
    from reception import public_base_url

    parser = argparse.ArgumentParser(description='Audita la plantilla de seguimiento Smart Link en Meta.')
    parser.add_argument('--presentar', action='store_true', help='Presenta la plantilla solo si no hay una equivalente.')
    args = parser.parse_args()
    state, template, detail = audit_template(public_base_url(), submit=args.presentar)
    print(detail, ('%s (%s)' % (template['name'], template['language'])) if template else '')
    raise SystemExit(0 if state in ('aprobada', 'presentada') else 1)
