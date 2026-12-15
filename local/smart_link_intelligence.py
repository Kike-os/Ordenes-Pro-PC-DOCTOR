"""ADI Smart Link Intelligence 4.0: validación en segundo plano del enlace de seguimiento de una orden.

Solo informa lo que comprueba con datos del servidor. No devuelve tokens, no llama a Meta y no modifica enlaces."""
import html
import re

import order_tracking
import smart_links

MODULE = 'ADI Smart Link Intelligence 4.0'
LABEL = 'Smart Link Center 4.0'
EVENTS = {
    'order_tracking_link_created': 'Enlace de seguimiento generado',
    'order_tracking_link_revoked': 'Enlace de seguimiento desactivado',
    'whatsapp_seguimiento_consent_aceptado': 'Autorización de WhatsApp registrada',
    'whatsapp_seguimiento_consent_rechazado': 'WhatsApp no autorizado por el cliente',
    'whatsapp_seguimiento_send_enviado': 'Enlace enviado por WhatsApp Business',
    'whatsapp_seguimiento_send_fallido': 'Envío por WhatsApp Business fallido',
    'smart_link_issue': 'Validación con incidencias',
}


FIELDS = (('name', 'el nombre del cliente'), ('identification', 'la cédula o RUC'), ('phone', 'el teléfono'), ('email', 'el correo'),
          ('address', 'la dirección'), ('serial', 'el número de serie'), ('problem', 'el texto de la falla registrada'))


def _private(c, oid):
    """Datos del cliente que nunca deben aparecer en la página pública: [(tipo legible, valor)]. El valor no sale de este módulo."""
    row = c.execute('SELECT cl.name,cl.identification,cl.phone,cl.email,cl.address,d.serial,o.problem FROM orders o '
                    'JOIN devices d ON d.id=o.device_id JOIN clients cl ON cl.id=d.client_id WHERE o.id=?', (oid,)).fetchone()
    if not row:
        return []
    return [(label, str(row[key]).strip()) for key, label in FIELDS if row[key] and len(str(row[key]).strip()) >= 5]


def _where(data, value):
    """Parte de la página donde aparece el dato (sin el dato): seguimiento con su fecha, equipo, archivos o repuestos."""
    import json
    needle = value.casefold()
    for update in (data or {}).get('updates') or []:
        if needle in html.unescape(' '.join(str(update.get(k) or '') for k in ('label', 'message'))).casefold():
            return 'un seguimiento visible para el cliente' + (' (%s)' % update['at'] if update.get('at') else '')
    if needle in str((data or {}).get('device') or '').casefold():
        return 'los datos del equipo'
    if needle in json.dumps((data or {}).get('files') or [], ensure_ascii=False).casefold():
        return 'el nombre o la descripción de un archivo visible'
    if needle in json.dumps((data or {}).get('parts') or [], ensure_ascii=False).casefold():
        return 'el seguimiento de repuestos'
    return 'otra sección de la página pública'


def _exposure_text(found):
    """Texto de la incidencia: qué tipo de dato y dónde, nunca el dato."""
    if not found:
        return 'La página pública podría mostrar datos del cliente.'
    parts = ['%s en %s' % (label, where) for label, where in found]
    return ('La página pública muestra ' + '; '.join(parts) + '. Edita ese contenido o márcalo como no visible para el cliente; '
            'si el dato no es personal (por ejemplo, una falla genérica), descarta la alerta con una nota.')


def _qr_ok(content):
    import segno
    return bool(segno.make_qr(content, error='m').symbol_size()[0])


def validate(c, oid):
    """Comprobaciones del enlace activo. Cada valor es True, False o None (no comprobado)."""
    rows = c.execute("SELECT id,order_id,token FROM order_tracking_links WHERE order_id=? AND revoked_at='' ORDER BY id DESC", (oid,)).fetchall()
    checks = {'single': None, 'format': None, 'bound': None, 'routes': None, 'qr': None, 'private': None}
    issues = []
    if not rows:
        return {'state': 'desactivado', 'checks': checks, 'issues': issues, 'link_id': None}
    token = rows[0]['token']

    def check(key, test, text):
        try:
            checks[key] = bool(test())
        except Exception as error:
            print('smart-link-check', key, type(error).__name__, flush=True)
            checks[key] = False
        if checks[key] is False:
            issues.append({'key': key, 'text': text})

    check('single', lambda: len(rows) == 1, 'La orden tiene más de un enlace activo.')
    check('format', lambda: re.fullmatch(smart_links.TRACKING, token), 'El identificador del enlace no es válido.')
    check('bound', lambda: order_tracking.lookup_id(c, token) == oid, 'El enlace no está vinculado a esta orden.')
    check('routes', lambda: smart_links.resolve(smart_links.path_for('seguimiento-reparacion', token))[:2] == ('seguimiento-reparacion', '/s/' + token)
          and smart_links.resolve('/seguimiento-reparacion/' + token)[1] == '/s/' + token
          and smart_links.resolve('/s/' + token)[0] == 'seguimiento-reparacion'
          and smart_links.url('seguimiento-reparacion', token).startswith('https://'), 'La ruta del enlace no se resuelve correctamente.')
    check('qr', lambda: order_tracking.legacy_url(token).endswith('/s/' + token) and _qr_ok(order_tracking.legacy_url(token)),
          'No se pudo generar el código QR del enlace.')

    found = []

    def private():
        data = order_tracking.lookup(c, token)
        page = html.unescape(order_tracking.public_page(data, token)).casefold()
        for label, value in _private(c, oid):
            if value.casefold() in page:
                found.append((label, _where(data, value)))
        return not found
    check('private', private, 'La página pública podría mostrar datos del cliente.')
    for item in issues:
        if item['key'] == 'private':
            item['text'] = _exposure_text(found)
    return {'state': 'activo', 'checks': checks, 'issues': issues, 'link_id': rows[0]['id']}


def _record(c, oid, result, now):
    """Asienta cada conjunto de incidencias una sola vez por enlace y avisa a Privacy Guard."""
    import time
    if not result['issues']:
        return
    keys = ','.join(sorted(item['key'] for item in result['issues']))
    state = 'smart-link:%d:%s' % (result['link_id'], keys)
    if c.execute('SELECT 1 FROM system_state WHERE key=?', (state,)).fetchone():
        return
    c.execute('INSERT INTO system_state(key,value) VALUES (?,?)', (state, now.isoformat(timespec='seconds')))
    c.execute('INSERT INTO audit(user_id,action,entity_id,created_at) VALUES (NULL,?,?,?)', ('smart_link_issue', oid, int(time.time())))
    import adi_privacy_guard
    exposed = any(item['key'] == 'private' for item in result['issues'])
    adi_privacy_guard.raise_alert(c, 'smart_link_exposure' if exposed else 'smart_link_invalid', 'high' if exposed else 'medium',
                                  'Enlace de seguimiento con incidencias', detail=' '.join(item['text'] for item in result['issues']),
                                  order_id=oid, meta={'link_id': result['link_id']}, now=now)


def _mask(phone):
    digits = re.sub(r'\D', '', str(phone or ''))
    return '•••• ' + digits[-4:] if len(digits) >= 4 else ''


def report(c, oid, now):
    import whatsapp_business as wa
    import smart_link_whatsapp
    result = validate(c, oid)
    _record(c, oid, result, now)
    checks = result['checks']
    links = []
    for row in c.execute('SELECT t.id,t.created_at,t.revoked_at,COALESCE(a.name,\'\') created_by,COALESCE(b.name,\'\') revoked_by FROM order_tracking_links t '
                         'LEFT JOIN users a ON a.id=t.created_by LEFT JOIN users b ON b.id=t.revoked_by WHERE t.order_id=? ORDER BY t.id DESC LIMIT 30', (oid,)):
        links.append(dict(row, service='Seguimiento de reparación', document='', status='Desactivado' if row['revoked_at'] else 'Activo'))
    others = [dict(item, created_by='', revoked_at='', revoked_by='') for item in smart_links.order_inventory(c, oid, now)]
    marks = ','.join('?' for _ in EVENTS)
    events = [{'label': EVENTS[row['action']], 'at': row['created_at'], 'actor': row['actor']} for row in c.execute(
        "SELECT a.action,a.created_at,COALESCE(u.name,'Sistema') actor FROM audit a LEFT JOIN users u ON u.id=a.user_id "
        'WHERE a.entity_id=? AND a.action IN (' + marks + ') ORDER BY a.id DESC LIMIT 40', (oid, *EVENTS))]
    sends = [{'status': row['status'], 'label': wa.STATE_LABELS.get(row['status'], row['status']), 'detail': row['detail'], 'recipient': _mask(row['recipient']),
              'created_at': row['created_at'], 'sent_at': row['sent_at'], 'delivered_at': row['delivered_at'], 'read_at': row['read_at'],
              'actor': row['actor'], 'attempts': row['attempts']} for row in smart_link_whatsapp.history(c, oid)[:30]]
    return {
        'module': MODULE, 'state': result['state'], 'checks': checks, 'issues': result['issues'],
        # Solo se confirma cuando todas las comprobaciones se ejecutaron y pasaron.
        'protected': result['state'] == 'activo' and all(value is True for value in checks.values()),
        'whatsapp': {'configured': bool(wa.ready()), 'last': sends[0] if sends else None},
        'links': links + others, 'events': events, 'sends': sends,
    }
