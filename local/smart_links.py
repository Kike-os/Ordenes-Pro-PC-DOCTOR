"""Smart Link Center — enlaces públicos descriptivos, cortos y seguros.

Los controladores existentes siguen autorizando. Las rutas largas y legadas
permanecen válidas; las nuevas emisiones usan el slug canónico corto.
"""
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
TOKEN_PART = r'[A-Za-z0-9_-]+'

# Identidad interna del servicio → (título público, descripción pública).
SERVICES = {
    'seguimiento-reparacion': ('Seguimiento de Reparación', 'Consulta el avance de tu servicio técnico.'),
    'ticket-digital': ('Ticket Digital de Seguimiento', 'Consulta el ticket digital de tu servicio técnico.'),
    'seguimiento-repuestos': ('Seguimiento de Repuestos', 'Consulta el estado de los repuestos de tu reparación.'),
    'presupuesto': ('Presupuesto de Servicio Técnico', 'Revisa tu presupuesto desde el portal oficial.'),
    'proforma': ('Proforma Comercial', 'Consulta tu proforma y las opciones disponibles.'),
    'estado-de-cuenta': ('Estado de Cuenta', 'Verifica tu identidad para consultar tu estado de cuenta.'),
    'garantia': ('Garantía del Servicio', 'Consulta la información de garantía autorizada para tu reparación.'),
    'factura-electronica': ('Factura Electrónica', 'Accede a tu documento por el portal protegido.'),
    'cita-tecnica': ('Confirmación de Cita', 'Consulta las opciones disponibles para tu cita.'),
    'comprobante-entrega': ('Comprobante de Entrega', 'Consulta el comprobante de tu servicio.'),
    'condiciones-servicio': ('Condiciones de Servicio', 'Consulta las condiciones de recepción y servicios.'),
    'autorizacion': ('Autorización de Servicio Técnico', 'Revisa la solicitud de autorización de forma segura.'),
    'informe-tecnico': ('Informe Técnico', 'Verifica tu identidad para consultar el informe autorizado.'),
    'diagnostico-tecnico': ('Diagnóstico Técnico', 'Consulta la información técnica autorizada.'),
    'recibo-pago': ('Recibo de Pago', 'Consulta tu recibo desde el portal protegido.'),
    'comprobantes': ('Comprobantes', 'Consulta los documentos disponibles en el portal protegido.'),
    'licencias': ('Entrega de Licencias', 'Verifica tu identidad para acceder a la entrega.'),
    'mantenimiento': ('Mantenimiento Preventivo', 'Consulta las opciones de mantenimiento de tu equipo.'),
    'consentimiento-privacidad': ('Consentimiento de Privacidad', 'Decide de forma segura sobre el acceso a tu información.'),
}

# Slug corto canónico emitido en enlaces nuevos (compatible con los largos ya enviados).
SHORT = {
    'seguimiento-reparacion': 'seguimiento',
    'ticket-digital': 'ticket',
    'seguimiento-repuestos': 'repuestos',
    'presupuesto': 'presupuesto',
    'proforma': 'proforma',
    'estado-de-cuenta': 'cuenta',
    'garantia': 'garantia',
    'factura-electronica': 'factura',
    'cita-tecnica': 'cita',
    'comprobante-entrega': 'entrega',
    'condiciones-servicio': 'condiciones',
    'autorizacion': 'autorizacion',
    'informe-tecnico': 'informe',
    'diagnostico-tecnico': 'diagnostico',
    'recibo-pago': 'recibo',
    'comprobantes': 'comprobantes',
    'licencias': 'licencias',
    'mantenimiento': 'mantenimiento',
    'consentimiento-privacidad': 'consentimiento',
}

# Alias públicos adicionales → servicio interno (rutas ya emitidas o nombres cortos).
_ALIASES = {
    'seguimiento-reparacion': 'seguimiento-reparacion',
    'seguimiento': 'seguimiento-reparacion',
    'ticket-digital': 'ticket-digital',
    'ticket': 'ticket-digital',
    'seguimiento-repuestos': 'seguimiento-repuestos',
    'repuestos': 'seguimiento-repuestos',
    'presupuesto': 'presupuesto',
    'proforma': 'proforma',
    'estado-de-cuenta': 'estado-de-cuenta',
    'cuenta': 'estado-de-cuenta',
    'estado-cuenta': 'estado-de-cuenta',
    'garantia': 'garantia',
    'factura-electronica': 'factura-electronica',
    'factura': 'factura-electronica',
    'cita-tecnica': 'cita-tecnica',
    'cita': 'cita-tecnica',
    'comprobante-entrega': 'comprobante-entrega',
    'entrega': 'comprobante-entrega',
    'condiciones-servicio': 'condiciones-servicio',
    'condiciones': 'condiciones-servicio',
    'autorizacion': 'autorizacion',
    'informe-tecnico': 'informe-tecnico',
    'informe': 'informe-tecnico',
    'diagnostico-tecnico': 'diagnostico-tecnico',
    'diagnostico': 'diagnostico-tecnico',
    'recibo-pago': 'recibo-pago',
    'recibo': 'recibo-pago',
    'comprobantes': 'comprobantes',
    'licencias': 'licencias',
    'mantenimiento': 'mantenimiento',
    'consentimiento-privacidad': 'consentimiento-privacidad',
    'consentimiento': 'consentimiento-privacidad',
}

# Etiqueta del botón en correo / WhatsApp / UI.
_ACTIONS = {
    'seguimiento-reparacion': 'Ver seguimiento',
    'ticket-digital': 'Ver ticket digital',
    'seguimiento-repuestos': 'Ver repuestos',
    'presupuesto': 'Revisar presupuesto',
    'proforma': 'Consultar proforma',
    'estado-de-cuenta': 'Ver estado de cuenta',
    'garantia': 'Consultar garantía',
    'factura-electronica': 'Ver factura electrónica',
    'cita-tecnica': 'Confirmar cita',
    'comprobante-entrega': 'Ver comprobante de entrega',
    'condiciones-servicio': 'Ver condiciones',
    'autorizacion': 'Revisar autorización',
    'informe-tecnico': 'Ver informe técnico',
    'diagnostico-tecnico': 'Ver diagnóstico',
    'recibo-pago': 'Ver recibo de pago',
    'comprobantes': 'Ver comprobantes',
    'licencias': 'Abrir entrega de licencias',
    'mantenimiento': 'Ver mantenimiento',
    'consentimiento-privacidad': 'Revisar consentimiento',
}

_DIRECT = (
    ('seguimiento-reparacion', TRACKING, '/s/'),
    ('seguimiento-repuestos', TRACKING, '/s/'),
    ('ticket-digital', TRACKING, '/s/'),
    ('autorizacion', AUTHORIZATION + r'(?:/comprobante\.pdf)?', '/autorizar/'),
    ('cita-tecnica', AUTHORIZATION, '/reagendar/'),
    ('condiciones-servicio', TERMS + r'(?:\.pdf|/firmado\.pdf)?', '/conditions/'),
    ('consentimiento-privacidad', AUTHORIZATION, '/consentimiento/'),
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
    ('estado-de-cuenta', '/s/' + TRACKING + r'/cuenta(?:/estado\.pdf|/pago/[0-9]{1,9})?'),
    ('comprobante-entrega', '/s/' + TRACKING + r'/cuenta/entrega\.pdf'),
    ('factura-electronica', '/s/' + TRACKING + '/cuenta/factura/' + ORDER_DOCUMENT + r'\.pdf'),
    ('recibo-pago', '/s/' + TRACKING + '/cuenta/recibo/' + ORDER_DOCUMENT + r'\.pdf'),
    ('informe-tecnico', '/s/' + TRACKING + '/cuenta/informe'),
    ('diagnostico-tecnico', '/s/' + TRACKING + '/cuenta/seguimiento'),
    ('autorizacion', '/autorizar/' + AUTHORIZATION),
    ('cita-tecnica', '/reagendar(?:/' + AUTHORIZATION + ')?'),
    ('condiciones-servicio', '/conditions(?:/' + TERMS + ')?'),
    ('presupuesto', '/presupuesto/' + DOCUMENT + '(?:/pago)?'),
    ('proforma', '/proforma/' + DOCUMENT),
    ('licencias', '/licencias/' + DOCUMENT),
    ('mantenimiento', r'/mantenimiento/[A-Za-z0-9_-]{40,60}'),
    ('consentimiento-privacidad', '/consentimiento/' + AUTHORIZATION),
)


def service_for_slug(slug):
    """Map a public path segment (short or long) to the internal service key."""
    return _ALIASES.get(str(slug or '').strip('/'), '')


def slug_for(service):
    """Canonical short slug used when emitting a new link."""
    if service not in SERVICES:
        raise ValueError('Servicio de enlace no válido.')
    return SHORT[service]


def resolve(path):
    """Return (service, existing path, redirect). Protected portal cookies stay on their original path."""
    raw = str(path or '')
    slug, _, tail = raw.removeprefix('/').partition('/')
    service = service_for_slug(slug)
    if service:
        for name, pattern, target in _DIRECT:
            if name == service and re.fullmatch(pattern, tail):
                return service, target + tail, False
        if service in _PORTAL:
            suffix = _PORTAL[service]
            pattern = '(' + TRACKING + ')' + ('/(' + ORDER_DOCUMENT + ')' if '{document}' in suffix else '')
            found = re.fullmatch(pattern, tail)
            if found:
                if found.lastindex == 2:
                    suffix = suffix.format(document=found[2])
                return service, '/s/' + found[1] + '/cuenta' + suffix, True
        # Rutas nativas ya existentes con el mismo slug corto o largo (presupuesto, proforma, …).
        if service in {'presupuesto', 'proforma', 'licencias', 'mantenimiento'}:
            native = '/' + SHORT[service] + '/' + tail
            if any(re.fullmatch(pattern, native) for name, pattern in _LEGACY if name == service):
                return service, native if slug == SHORT[service] else '/' + service + '/' + tail if False else native, False
            # También aceptar el slug largo histórico si difiere del corto.
            long_path = '/' + service + '/' + tail
            if service != SHORT[service] and any(re.fullmatch(pattern, long_path) for name, pattern in _LEGACY if name == service):
                return service, long_path, False
            # presupuesto/proforma/licencias usan DOCUMENT; mantenimiento usa su propio patrón.
            if service == 'mantenimiento' and re.fullmatch(r'[A-Za-z0-9_-]{40,60}', tail):
                return service, '/' + SHORT[service] + '/' + tail, False
            if service != 'mantenimiento' and re.fullmatch(DOCUMENT, tail):
                return service, '/' + SHORT[service] + '/' + tail, False
    for name, pattern in _LEGACY:
        if re.fullmatch(pattern, raw):
            return name, raw, False
    return '', raw, False


# Smart Link Center 4.1 — dirección limpia del seguimiento. Los enlaces con token (QR, WhatsApp, correo, PDF) se canjean por una
# sesión protegida y el navegador queda exactamente en CLEAN_PATH. Los enlaces históricos siguen funcionando.
CLEAN_PATH = '/seguimiento'
CLEAN_COOKIE = 'pcdoctor_seg'
CLEAN_DAYS = 30


def clean_url():
    """Dirección visible del seguimiento (sin códigos): https://<dominio>/seguimiento."""
    return public_base_url() + CLEAN_PATH


def path_for(service, token, document=None):
    part = str(token)
    if not re.fullmatch(TOKEN_PART, part):
        raise ValueError('Identificador de enlace no válido.')
    if document is not None:
        doc = str(document)
        if not re.fullmatch(r'[A-Za-z0-9_-]+', doc):
            raise ValueError('Identificador de documento no válido.')
        part += '/' + doc
    path = '/' + slug_for(service) + '/' + part
    if resolve(path)[0] != service:
        raise ValueError('Enlace público no válido para este servicio.')
    return path


def url(service, token, document=None):
    return public_base_url() + path_for(service, token, document)


# Presupuesto con dirección descriptiva (v1.24.1): /presupuesto/<número de orden>/<identificador seguro>[/pago|/documento.pdf|…].
# El número de orden solo informa a qué orden pertenece; la seguridad sigue en el identificador, y el servidor comprueba que ambos
# correspondan (si no, el enlace no abre nada). Los enlaces históricos /presupuesto/<identificador> siguen funcionando.
ORDER_CODE = r'PCD-[0-9]{8}-[0-9]{4,7}'
QUOTE_ALIAS = re.compile(r'/presupuesto/(' + ORDER_CODE + r')/([A-Za-z0-9_-]{30,80})(/.*)?')


def quote_url(token, order_code=None, tail=None):
    """Enlace público del presupuesto con el número de orden visible; sin número válido, el enlace histórico."""
    if order_code and re.fullmatch(ORDER_CODE, str(order_code)) and re.fullmatch(r'[A-Za-z0-9_-]{30,80}', str(token)):
        return public_base_url() + '/presupuesto/' + str(order_code) + '/' + str(token) + ('/' + tail if tail else '')
    return url('presupuesto', token, tail)


def split_quote_alias(path):
    """(número de orden, identificador, resto) de una dirección descriptiva de presupuesto, o None."""
    found = QUOTE_ALIAS.fullmatch(str(path or ''))
    return (found[1], found[2], found[3] or '') if found else None


def action_label(link):
    info = present(link)
    return info['action'] if info else ''


def mask_path(path):
    """Ruta pública con el token ofuscado para pantallas internas."""
    service, _, _ = resolve(path)
    if not service:
        return path
    slug = SHORT[service]
    _, _, tail = path.removeprefix('/').partition('/')
    if not tail:
        return '/' + slug
    pieces = tail.split('/')
    masked = []
    for index, piece in enumerate(pieces):
        if re.fullmatch(ORDER_DOCUMENT, piece) and index == len(pieces) - 1 and service in {'factura-electronica', 'recibo-pago'}:
            masked.append(piece)
        elif re.fullmatch(TOKEN_PART, piece):
            masked.append('••••••••')
        else:
            masked.append(piece)
    return '/' + slug + '/' + '/'.join(masked)


def present(link):
    """Metadatos de presentación profesional. No sustituye la URL real al copiar o abrir."""
    try:
        parsed = urlsplit(str(link or '').strip())
    except ValueError:
        return {}
    path = parsed.path if parsed.scheme else str(link or '').strip()
    if parsed.scheme:
        try:
            domain = urlsplit(public_base_url())
        except ValueError:
            return {}
        if parsed.scheme != 'https' or parsed.netloc != domain.netloc:
            return {}
    service, _, _ = resolve(path)
    if not service:
        return {}
    label, description = SERVICES[service]
    full = link if parsed.scheme else public_base_url() + path
    return {
        'service': service,
        'slug': SHORT[service],
        'label': label,
        'description': description,
        'action': _ACTIONS.get(service, 'Abrir enlace seguro'),
        'url': full,
        'path': path if path.startswith('/') else '/' + path,
        'masked': mask_path(path if path.startswith('/') else path),
    }


def share_text(link, *, intro=None):
    """Texto listo para WhatsApp o correo con título profesional y URL corta segura."""
    info = present(link)
    if not info:
        return str(link or '')
    lines = [f'{SITE} — {info["label"]}', '']
    lines.append(intro or info['description'])
    lines += ['', f'{info["action"]}:', info['url']]
    return '\n'.join(lines)


def metadata(service):
    label, description = SERVICES[service]
    base = public_base_url()
    slug = SHORT[service]
    fields = {
        'title': f'{label} | {SITE}',
        'description': description,
        'image': f'{base}/static/link-previews/{service}.png',
        'image:width': '1200',
        'image:height': '630',
        'image:alt': f'{label} · {SITE}',
        'url': f'{base}/{slug}',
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


def catalog():
    """Catálogo público de presentación para la interfaz interna (sin secretos)."""
    return [
        {
            'service': service,
            'slug': SHORT[service],
            'label': label,
            'description': description,
            'action': _ACTIONS.get(service, 'Abrir enlace seguro'),
        }
        for service, (label, description) in SERVICES.items()
    ]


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
                            'expires_at': row['expires_at'], 'accessed': row['accessed'],
                            'slug': SHORT[service], 'action': _ACTIONS.get(service, 'Abrir enlace seguro')})
    return sorted(records, key=lambda item: item['created_at'], reverse=True)
