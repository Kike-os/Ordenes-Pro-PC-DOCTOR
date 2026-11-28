"""Descriptive public links. Existing handlers remain responsible for authorization."""
from html import escape
import re
from urllib.parse import urlsplit

from reception import public_base_url

SITE = 'PC-DOCTOR S.A.'
TRACKING = r'[A-Za-z0-9_-]{22}'
DOCUMENT = r'[A-Za-z0-9_-]{30,80}'
AUTHORIZATION = r'[A-Za-z0-9_-]{20,80}'
TERMS = r'[a-f0-9]{32}'
ORDER_DOCUMENT = r'[0-9]{1,9}'

# The label is public and applies equally to every customer of the service.
SERVICES = {
    'seguimiento-reparacion': ('Seguimiento de Reparación', 'Consulta el avance de tu servicio técnico.'),
    'ticket-digital': ('Ticket Digital de Seguimiento', 'Consulta el ticket digital de tu servicio técnico.'),
    'seguimiento-repuestos': ('Seguimiento de Repuestos', 'Consulta el estado de los repuestos de tu reparación.'),
    'presupuesto': ('Presupuesto de Servicio Técnico', 'Revisa tu presupuesto desde el portal oficial.'),
    'proforma': ('Proforma Comercial', 'Consulta tu proforma y las opciones disponibles.'),
    'estado-de-cuenta': ('Estado de Cuenta', 'Verifica tu identidad para consultar tu estado de cuenta.'),
    'garantia': ('Garantía del Servicio', 'Consulta la información de garantía autorizada para tu reparación.'),
    'factura-electronica': ('Factura Electrónica', 'Accede a tu documento por el portal protegido.'),
    'cita-tecnica': ('Cita Técnica', 'Consulta las opciones disponibles para tu cita.'),
    'comprobante-entrega': ('Comprobante de Entrega', 'Consulta el comprobante de tu servicio.'),
    'condiciones-servicio': ('Condiciones de Servicio', 'Consulta las condiciones de recepción y servicios.'),
    'autorizacion': ('Autorización de Servicio', 'Revisa la solicitud de autorización de forma segura.'),
    'informe-tecnico': ('Informe Técnico', 'Verifica tu identidad para consultar el informe autorizado.'),
    'diagnostico-tecnico': ('Diagnóstico Técnico', 'Consulta la información técnica autorizada.'),
    'recibo-pago': ('Recibo de Pago', 'Consulta tu recibo desde el portal protegido.'),
    'comprobantes': ('Comprobantes', 'Consulta los documentos disponibles en el portal protegido.'),
    'licencias': ('Entrega de Licencias', 'Verifica tu identidad para acceder a la entrega.'),
    'mantenimiento': ('Mantenimiento Preventivo', 'Consulta las opciones de mantenimiento de tu equipo.'),
}

_DIRECT = (
    ('seguimiento-reparacion', TRACKING, '/s/'),
    ('seguimiento-repuestos', TRACKING, '/s/'),
    ('ticket-digital', TRACKING, '/s/'),
    ('autorizacion', AUTHORIZATION + r'(?:/comprobante\.pdf)?', '/autorizar/'),
    ('cita-tecnica', AUTHORIZATION, '/reagendar/'),
    ('condiciones-servicio', TERMS + r'(?:\.pdf|/firmado\.pdf)?', '/conditions/'),
)
_PORTAL = {
    'estado-de-cuenta': '',
    'comprobantes': '',
    'comprobante-entrega': '/entrega.pdf',
    'informe-tecnico': '/informe',
    'diagnostico-tecnico': '/seguimiento',
    'garantia': '/seguimiento#cdi-replacement',
    'factura-electronica': '/factura/{document}.pdf',
    'recibo-pago': '/recibo/{document}.pdf',
}
_LEGACY = (
    ('seguimiento-reparacion', '/s/' + TRACKING),
    ('estado-de-cuenta', '/s/' + TRACKING + r'/cuenta(?:/estado\.pdf)?'),
    ('comprobante-entrega', '/s/' + TRACKING + r'/cuenta/entrega\.pdf'),
    ('factura-electronica', '/s/' + TRACKING + '/cuenta/factura/' + ORDER_DOCUMENT + r'\.pdf'),
    ('recibo-pago', '/s/' + TRACKING + '/cuenta/recibo/' + ORDER_DOCUMENT + r'\.pdf'),
    ('informe-tecnico', '/s/' + TRACKING + '/cuenta/informe'),
    ('diagnostico-tecnico', '/s/' + TRACKING + '/cuenta/seguimiento'),
    ('autorizacion', '/autorizar/' + AUTHORIZATION),
    ('cita-tecnica', '/reagendar(?:/' + AUTHORIZATION + ')?'),
    ('condiciones-servicio', '/conditions(?:/' + TERMS + ')?'),
    ('presupuesto', '/presupuesto/' + DOCUMENT),
    ('proforma', '/proforma/' + DOCUMENT),
    ('licencias', '/licencias/' + DOCUMENT),
    ('mantenimiento', r'/mantenimiento/[A-Za-z0-9_-]{40,60}'),
)


def resolve(path):
    """Return (service, existing path, redirect). Protected portal cookies stay on their original path."""
    slug, _, tail = path.removeprefix('/').partition('/')
    for service, pattern, target in _DIRECT:
        if slug == service and re.fullmatch(pattern, tail):
            return service, target + tail, False
    if slug in _PORTAL:
        suffix = _PORTAL[slug]
        pattern = '(' + TRACKING + ')' + ('/(' + ORDER_DOCUMENT + ')' if '{document}' in suffix else '')
        found = re.fullmatch(pattern, tail)
        if found:
            if found.lastindex == 2:
                suffix = suffix.format(document=found[2])
            return slug, '/s/' + found[1] + '/cuenta' + suffix, True
    for service, pattern in _LEGACY:
        if re.fullmatch(pattern, path):
            return service, path, False
    return '', path, False


def path_for(service, token, document=None):
    part = str(token)
    if not re.fullmatch(r'[A-Za-z0-9_-]+', part):
        raise ValueError('Identificador de enlace no válido.')
    if document is not None:
        part += '/' + str(document)
    path = '/' + service + '/' + part
    if service not in SERVICES or resolve(path)[0] != service:
        raise ValueError('Enlace público no válido para este servicio.')
    return path


def url(service, token, document=None):
    return public_base_url() + path_for(service, token, document)



_ACTIONS = {
    'seguimiento-reparacion': 'Consultar seguimiento de reparación',
    'presupuesto': 'Revisar mi presupuesto',
    'proforma': 'Ver mi proforma',
    'estado-de-cuenta': 'Consultar estado de cuenta',
    'factura-electronica': 'Descargar factura electrónica',
    'cita-tecnica': 'Reagendar mi cita',
    'informe-tecnico': 'Ver informe técnico',
    'autorizacion': 'Revisar la autorización',
    'recibo-pago': 'Descargar recibo de pago',
    'garantia': 'Consultar garantía',
}


def action_label(link):
    try:
        parsed = urlsplit(link)
        domain = urlsplit(public_base_url())
    except ValueError:
        return ''
    if parsed.scheme != 'https' or parsed.netloc != domain.netloc:
        return ''
    service, _, _ = resolve(parsed.path)
    return _ACTIONS.get(service, '')


def metadata(service):
    label, description = SERVICES[service]
    base = public_base_url()
    fields = {
        'title': f'{label} | {SITE}',
        'description': description,
        'image': f'{base}/static/link-previews/{service}.png',
        'image:width': '1200',
        'image:height': '630',
        'image:alt': f'{label} · {SITE}',
        'url': f'{base}/{service}',
        'type': 'website',
        'site_name': SITE,
        'locale': 'es_EC',
    }
    tags = '<meta name="robots" content="noindex,nofollow,noarchive">'
    tags += ''.join(f'<meta property="og:{key}" content="{escape(value, quote=True)}">' for key, value in fields.items())
    tags += '<meta name="twitter:card" content="summary_large_image">'
    return tags


def decorate(markup, service):
    tags = metadata(service)
    if '</head>' in markup:
        return markup.replace('</head>', tags + '</head>', 1)
    return re.sub(r'<html\b[^>]*>', lambda match: match[0] + tags, markup, count=1, flags=re.I)


def service_page(service):
    label, description = SERVICES[service]
    return ('<!doctype html><html lang="es"><head><meta charset="utf-8">'
            '<meta name="viewport" content="width=device-width,initial-scale=1">'
            f'<title>{escape(label)} | {SITE}</title>'
            '<link rel="stylesheet" href="/static/design-tokens.css">'
            '<link rel="stylesheet" href="/static/smart-links.css"></head>'
            '<body><main class="smart-link-service"><img src="/static/logo-original.png" alt="PC-DOCTOR S.A.">'
            f'<p>Órdenes Pro</p><h1>{escape(label)}</h1><p>{escape(description)}</p>'
            '<p>Para acceder, abre el enlace completo que recibiste de PC-DOCTOR S.A.</p></main></body></html>')


def order_inventory(connection, order_id, now):
    """Order-scoped lifecycle metadata. Secret hashes and recipient fields are never selected."""
    available = {row[0] for row in connection.execute(
        "SELECT name FROM sqlite_master WHERE type='table' "
        "AND name IN ('quote_links','proforma_links','client_authorizations')")}
    records = []
    queries = {
        'quote_links': (
            'presupuesto',
            "SELECT q.code document,l.created_at,l.expires_at,l.revoked_at,l.verified_at accessed, "
            "CASE WHEN q.status='enviado' THEN '' ELSE q.status END state "
            "FROM quote_links l JOIN quotes q ON q.id=l.quote_id WHERE q.order_id=? ORDER BY l.id DESC LIMIT 20",
        ),
        'proforma_links': (
            'proforma',
            "SELECT p.code document,l.created_at,l.expires_at,l.revoked_at,l.viewed_at accessed, "
            "CASE WHEN p.status IN ('enviada','vista') THEN '' ELSE p.status END state "
            "FROM proforma_links l JOIN proformas p ON p.id=l.proforma_id WHERE p.order_id=? ORDER BY l.id DESC LIMIT 20",
        ),
        'client_authorizations': (
            'autorizacion',
            "SELECT '' document,created_at,expires_at,'' revoked_at,verified_at accessed, "
            "CASE WHEN status='pending' THEN '' ELSE status END state "
            "FROM client_authorizations WHERE order_id=? ORDER BY id DESC LIMIT 20",
        ),
    }
    states = {
        'signed': 'Registrada', 'rejected': 'Rechazada', 'revoked': 'Revocada',
        'expired': 'Caducada', 'locked': 'Bloqueada', 'aprobado': 'Aprobado', 'aprobada': 'Aprobada',
        'parcial': 'Aprobación parcial', 'rechazado': 'Rechazado', 'rechazada': 'Rechazada',
        'modificacion': 'En revisión', 'cancelado': 'Cancelado', 'cancelada': 'Cancelada',
        'borrador': 'Borrador', 'vencida': 'Caducada', 'convertida': 'Convertida', 'reemplazada': 'Reemplazada',
    }
    stamp = now.isoformat(timespec='seconds')
    for table, (service, query) in queries.items():
        if table not in available:
            continue
        for row in connection.execute(query, (order_id,)):
            status = ('Revocado' if row['revoked_at'] else
                      states.get(row['state'], 'Cerrado') if row['state'] else
                      'Caducado' if row['expires_at'] <= stamp else 'Activo')
            records.append({'service': SERVICES[service][0], 'document': row['document'],
                            'status': status, 'created_at': row['created_at'],
                            'expires_at': row['expires_at'], 'accessed': row['accessed']})
    return sorted(records, key=lambda item: item['created_at'], reverse=True)
