"""PC-DOCTOR Privacy Center 2.0 · motor de ADI Privacy Guard 2.0 para la página pública, WhatsApp y el panel de Seguridad.

Reutiliza lo existente: privacy_rights_requests (solicitudes de derechos), privacy_audit_events (auditoría), whatsapp_consents
(BAJA/STOP), whatsapp_handoff (atención humana) y la conexión oficial de WhatsApp. Añade (migración 149) versiones públicas de la
política, el estado del aviso por contacto, los eventos del aviso y las preferencias de comunicación.

Reglas que este módulo hace cumplir:
- El aviso automático por WhatsApp está APAGADO por defecto. «prueba» solo escribe al número de prueba autorizado; «activo» exige
  una versión publicada con revisión jurídica y la confirmación expresa de administración.
- Solo se responde a un mensaje entrante (ventana de 24 h abierta por el cliente). Nunca hay envíos masivos desde aquí.
- Leer el aviso, no responder o elegir «Continuar atención» NO es consentimiento (y menos publicitario): solo se registran como
  eventos. Los consentimientos específicos se registran aparte, con fuente obligatoria; nunca se presumen.
- Los números se guardan como huella con clave y enmascarados; nada personal viaja en URL, logs ni mensajes de error.
"""
import hashlib
import json
import re
from datetime import timedelta
from pathlib import Path

import adi_privacy_guard as guard

ROOT = Path(__file__).resolve().parent
BASE_PATH = ROOT / 'data' / 'privacy-center-base.json'
LEGACY_VERSION = {'version': '1.1', 'title': 'Aviso de privacidad', 'published_at': '2026-11-22', 'material': 0,
                  'changes': 'Aviso de privacidad anterior (citas, órdenes, PQRS, chat y avisos por WhatsApp).', 'legacy': True}
MODE_KEY = 'privacy_center:whatsapp_notice'
MODES = {'apagado': 'Apagado', 'prueba': 'Solo número de prueba', 'activo': 'Activo para clientes'}
TABLES = ('privacy_center_versions', 'privacy_contact_state', 'privacy_notice_events', 'privacy_communication_preferences')
PURPOSE = 'Informar la política de privacidad al titular'
LEGAL_BASIS = 'Deber de información al titular (LOPDP)'
BUTTONS = (('priv_info', 'Consultar privacidad'), ('priv_continue', 'Continuar atención'), ('priv_human', 'Hablar con un asesor'))
CHOICES = {'priv_info': 'consultar', 'priv_continue': 'continuar', 'priv_human': 'asesor', 'kw_privacy': 'privacidad', 'kw_mydata': 'mis_datos'}
CHOICE_LABELS = {'consultar': 'Consultar privacidad', 'continuar': 'Continuar atención (no es consentimiento publicitario)',
                 'asesor': 'Hablar con un asesor', 'privacidad': 'Palabra PRIVACIDAD', 'mis_datos': 'Palabra MIS DATOS'}
EVENT_LABELS = {'enviado': 'Enviado', 'entregado': 'Entregado', 'leido': 'Leído (no es consentimiento)', 'respuesta': 'Respuesta',
                'fallido': 'Fallido', 'omitido': 'Omitido'}
PURPOSES = {'avisos_servicio': 'Avisos del servicio', 'publicidad': 'Comunicaciones publicitarias'}
DECISIONS = {'aceptado': 'Aceptado', 'rechazado': 'Rechazado', 'revocado': 'Revocado'}
SOURCES = {'presencial': 'En el local', 'telefono': 'Llamada', 'mensaje': 'Mensaje escrito', 'formulario': 'Formulario firmado',
           'baja': 'BAJA/STOP del cliente', 'solicitud': 'Solicitud de privacidad'}
KW_PRIVACY = re.compile(r'^(?:privacidad|politica de privacidad|aviso de privacidad)[.!?]*$')
KW_MYDATA = re.compile(r'^(?:mis datos|mis datos personales)[.!?]*$')
VERSION_RE = re.compile(r'^[0-9]{1,3}(?:\.[0-9]{1,3}){0,2}$')
EMAIL_RE = re.compile(r'^[^@\s<>]{1,64}@[^@\s<>]{1,190}\.[^@\s<>]{2,24}$')
SECTION_ID = re.compile(r'^[a-z][a-z0-9-]{1,30}$')
ICONS = ('shield', 'lock', 'tool', 'chat', 'spark', 'user', 'bell', 'inbox')
MAX_CONTENT = 60000
SECRET_PHRASE = re.compile(r'(?i)\b(contraseñ[ao]|clave|password|pin|otp|c[oó]digo(?: de (?:verificaci[oó]n|seguridad))?)\s+(?:es|era|ser[ií]a|:|=)?\s*[:=]?\s*\S+')


def scrub(text):
    """Minimización: enmascara contraseñas, códigos y tarjetas que alguien escriba por error en un texto libre."""
    return SECRET_PHRASE.sub(lambda m: m.group(1) + ' [dato protegido]', guard.minimize_text(text, keep_emails=True))


class CenterError(ValueError):
    def __init__(self, message, status=400, fields=None):
        super().__init__(message)
        self.status = status
        self.fields = fields or {}


# ---- Utilidades ----------------------------------------------------------------------------------------------------------------------
def ready(c):
    try:
        names = {r[0] for r in c.execute("SELECT name FROM sqlite_master WHERE type='table' AND name IN (?,?,?,?)", TABLES).fetchall()}
    except Exception:
        return False
    return names == set(TABLES)


def _require_ready(c):
    if not ready(c):
        raise CenterError('El Centro de Privacidad necesita la migración 149. Aplícala desde Sistema tras crear un respaldo.', 409)


def _admin(user):
    user = guard.as_user(user)
    if not user or user.get('role') != 'administrador':
        raise CenterError('Solo administración gestiona el Centro de Privacidad.', 403)
    return user


def recipient_hash(number):
    """Huella estable del número (con la sal del servidor): permite reconocer al contacto sin guardar el número en claro."""
    return guard.ip_hash('wa-privacy:' + re.sub(r'\D', '', str(number or '')))


def mask(number):
    digits = re.sub(r'\D', '', str(number or ''))
    return ('•••• ' + digits[-4:]) if len(digits) >= 4 else '••••'


def privacy_url():
    import smart_links
    return smart_links.public_base_url() + '/privacidad'


def _version_key(text):
    return tuple(int(p) for p in str(text).split('.')) + (0,) * (3 - len(str(text).split('.')))


def _flag(value):
    return 1 if value is True or str(value).strip().lower() in ('1', 'true', 'si', 'sí', 'on') else 0


# ---- Contenido y versiones -----------------------------------------------------------------------------------------------------------
def base_content():
    data = json.loads(BASE_PATH.read_text(encoding='utf-8'))
    return validate_content({k: data[k] for k in ('lead', 'whatsapp_summary', 'sections', 'faq')}), data


def validate_content(raw):
    """Contenido estructurado de la política. Solo texto: la página lo escapa al mostrarlo."""
    try:
        data = json.loads(raw) if isinstance(raw, str) else raw
    except ValueError:
        raise CenterError('El contenido no tiene un formato válido.', fields={'content': 'Formato JSON no válido.'})
    if not isinstance(data, dict) or not isinstance(data.get('sections'), list) or not data['sections']:
        raise CenterError('El contenido necesita al menos una sección.', fields={'content': 'Faltan las secciones.'})
    out = {'lead': guard.clean(data.get('lead'), 800), 'whatsapp_summary': guard.clean(data.get('whatsapp_summary'), 700),
           'sections': [], 'faq': []}
    if len(out['whatsapp_summary']) < 40:
        raise CenterError('Escribe el resumen que ADI enviará por WhatsApp.', fields={'content': 'Falta el resumen para WhatsApp.'})
    seen = set()
    for sec in data['sections'][:20]:
        if not isinstance(sec, dict):
            raise CenterError('Sección no válida.', fields={'content': 'Sección no válida.'})
        sid = str(sec.get('id', ''))
        title = guard.clean(sec.get('title'), 120)
        if not SECTION_ID.match(sid) or sid in seen or len(title) < 3:
            raise CenterError('Cada sección necesita un identificador único y un título.', fields={'content': 'Revisa los títulos de las secciones.'})
        seen.add(sid)
        out['sections'].append({'id': sid, 'icon': sec.get('icon') if sec.get('icon') in ICONS else 'shield', 'title': title,
                                'paragraphs': [guard.clean(p, 1500) for p in (sec.get('paragraphs') or [])[:12] if guard.clean(p, 1500)],
                                'items': [guard.clean(p, 600) for p in (sec.get('items') or [])[:20] if guard.clean(p, 600)]})
    for item in (data.get('faq') or [])[:20]:
        if isinstance(item, dict) and guard.clean(item.get('q'), 200) and guard.clean(item.get('a'), 800):
            out['faq'].append({'q': guard.clean(item.get('q'), 200), 'a': guard.clean(item.get('a'), 800)})
    if len(json.dumps(out, ensure_ascii=False)) > MAX_CONTENT:
        raise CenterError('El contenido es demasiado extenso.', fields={'content': 'Reduce el texto.'})
    return out


def _content_hash(content):
    return hashlib.sha256(json.dumps(content, ensure_ascii=False, sort_keys=True, separators=(',', ':')).encode('utf-8')).hexdigest()


def _version_row(row):
    data = dict(row)
    data['content'] = json.loads(data.pop('content_json'))
    data['material'] = bool(data['material'])
    data['requires_consent'] = bool(data['requires_consent'])
    return data


def current_version(c):
    """Versión publicada vigente (la última publicada) o None."""
    if not ready(c):
        return None
    row = c.execute("SELECT * FROM privacy_center_versions WHERE status='publicada' ORDER BY id DESC LIMIT 1").fetchone()
    return _version_row(row) if row else None


def public_view(c):
    """Lo que muestra /privacidad: la versión publicada o, sin ella, el borrador base claramente marcado."""
    current = current_version(c)
    if current:
        view = {'version': current['version'], 'title': current['title'], 'published_at': current['published_at'][:10],
                'draft': False, 'legal_review': current['legal_review'], 'content': current['content']}
    else:
        content, raw = base_content()
        view = {'version': raw['version'], 'title': raw['title'], 'published_at': '', 'draft': True, 'legal_review': 'pendiente',
                'draft_notice': raw['draft_notice'], 'content': content}
    view['history'] = history(c)
    return view


def history(c):
    rows = []
    if ready(c):
        rows = [{'version': r['version'], 'title': r['title'], 'changes': r['changes'], 'published_at': r['published_at'][:10],
                 'material': bool(r['material'])}
                for r in c.execute("SELECT version,title,changes,published_at,material FROM privacy_center_versions "
                                   "WHERE status='publicada' ORDER BY id DESC").fetchall()]
    return rows + [dict(LEGACY_VERSION)]


def list_versions(c):
    if not ready(c):
        return []
    return [_version_row(r) for r in c.execute('SELECT * FROM privacy_center_versions ORDER BY id DESC LIMIT 100').fetchall()]


def _version_fields(c, data, current_id=None):
    version = str(data.get('version', '')).strip()
    title = guard.clean(data.get('title'), 160)
    errors = {}
    if not VERSION_RE.match(version):
        errors['version'] = 'Usa un número de versión como 2.0 o 2.1.'
    elif c.execute('SELECT 1 FROM privacy_center_versions WHERE version=? AND id IS NOT ?', (version, current_id)).fetchone():
        errors['version'] = 'Esa versión ya existe.'
    else:
        latest = current_version(c)
        if latest and _version_key(version) <= _version_key(latest['version']):
            errors['version'] = 'Debe ser mayor que la versión vigente (%s).' % latest['version']
        elif not latest and _version_key(version) <= _version_key(LEGACY_VERSION['version']):
            errors['version'] = 'Debe ser mayor que el aviso anterior (1.1).'
    if len(title) < 3:
        errors['title'] = 'Escribe el título de la política.'
    changes = guard.clean(data.get('changes'), 1200, multiline=True)
    if len(changes) < 5:
        errors['changes'] = 'Resume los cambios de esta versión.'
    if errors:
        raise CenterError('Revisa los datos de la versión.', fields=errors)
    raw = data.get('content')
    content = validate_content(raw) if raw not in (None, '') else base_content()[0]
    review = data.get('legal_review') if data.get('legal_review') in ('pendiente', 'revisada') else 'pendiente'
    return version, title, changes, content, _flag(data.get('material')), _flag(data.get('requires_consent')), review


def create_draft(c, data, user, now):
    _require_ready(c)
    user = _admin(user)
    version, title, changes, content, material, consent, review = _version_fields(c, data)
    when = guard.stamp(now)
    cur = c.execute('INSERT INTO privacy_center_versions(version,title,changes,content_json,content_hash,material,requires_consent,legal_review,'
                    'status,created_by,created_at,updated_at) VALUES (?,?,?,?,?,?,?,?,?,?,?,?)',
                    (version, title, changes, json.dumps(content, ensure_ascii=False), _content_hash(content), material, consent, review,
                     'borrador', user['id'], when, when))
    guard.log_event(c, 'privacy_center_version_draft', actor_id=user['id'], detail='Borrador de la versión ' + version, now=now)
    return _version_row(c.execute('SELECT * FROM privacy_center_versions WHERE id=?', (cur.lastrowid,)).fetchone())


def update_draft(c, vid, data, user, now):
    _require_ready(c)
    user = _admin(user)
    row = c.execute('SELECT * FROM privacy_center_versions WHERE id=?', (vid,)).fetchone()
    if not row:
        raise CenterError('Versión no encontrada.', 404)
    if row['status'] != 'borrador':
        raise CenterError('Una versión publicada no se modifica: crea una versión nueva.', 409)
    version, title, changes, content, material, consent, review = _version_fields(c, data, vid)
    c.execute('UPDATE privacy_center_versions SET version=?,title=?,changes=?,content_json=?,content_hash=?,material=?,requires_consent=?,'
              'legal_review=?,updated_at=? WHERE id=?',
              (version, title, changes, json.dumps(content, ensure_ascii=False), _content_hash(content), material, consent, review,
               guard.stamp(now), vid))
    guard.log_event(c, 'privacy_center_version_edited', actor_id=user['id'], detail='Borrador de la versión ' + version, now=now)
    return _version_row(c.execute('SELECT * FROM privacy_center_versions WHERE id=?', (vid,)).fetchone())


def publish(c, vid, data, user, now):
    """Publica un borrador. Las anteriores se conservan intactas (la vigente es la última publicada)."""
    _require_ready(c)
    user = _admin(user)
    if str(data.get('confirm', '')).strip().upper() != 'PUBLICAR':
        raise CenterError('Escribe PUBLICAR para confirmar la publicación.', fields={'confirm': 'Confirmación requerida.'})
    row = c.execute('SELECT * FROM privacy_center_versions WHERE id=?', (vid,)).fetchone()
    if not row:
        raise CenterError('Versión no encontrada.', 404)
    if row['status'] != 'borrador':
        raise CenterError('Esta versión ya está publicada.', 409)
    latest = current_version(c)
    if latest and _version_key(row['version']) <= _version_key(latest['version']):
        raise CenterError('La versión debe ser mayor que la vigente (%s).' % latest['version'], 409)
    when = guard.stamp(now)
    c.execute("UPDATE privacy_center_versions SET status='publicada',published_by=?,published_at=?,updated_at=? WHERE id=?",
              (user['id'], when, when, vid))
    guard.log_event(c, 'privacy_center_version_published', actor_id=user['id'],
                    detail='Versión %s publicada%s.' % (row['version'], ' (cambio material: se volverá a informar)' if row['material'] else ''), now=now)
    return _version_row(c.execute('SELECT * FROM privacy_center_versions WHERE id=?', (vid,)).fetchone())


# ---- Configuración de la automatización ---------------------------------------------------------------------------------------------
def mode(c):
    try:
        row = c.execute('SELECT value FROM system_state WHERE key=?', (MODE_KEY,)).fetchone()
    except Exception:
        return 'apagado'
    value = row[0] if row else 'apagado'
    return value if value in MODES else 'apagado'


def automation(c, env=None):
    import whatsapp_business as wa
    current = current_version(c)
    return {'mode': mode(c), 'mode_label': MODES[mode(c)], 'modes': MODES, 'migration_ready': ready(c),
            'published_version': current['version'] if current else '', 'legal_review': current['legal_review'] if current else '',
            'whatsapp_ready': bool(wa.ready(env)), 'test_number_masked': mask(wa.settings(c).get('test_number')) if wa.settings(c).get('test_number') else '',
            'bulk_sending': False}


def set_mode(c, data, user, now):
    _require_ready(c)
    user = _admin(user)
    value = str(data.get('mode', ''))
    if value not in MODES:
        raise CenterError('Modo no válido.', fields={'mode': 'Elige un modo.'})
    current = current_version(c)
    if value != 'apagado' and not current:
        raise CenterError('Publica primero una versión de la política.', 409, {'mode': 'No hay una versión publicada.'})
    if value == 'activo':
        if current['legal_review'] != 'revisada':
            raise CenterError('La versión vigente está pendiente de revisión jurídica: publica una versión revisada antes de activar el aviso a clientes.',
                              409, {'mode': 'Falta la revisión jurídica.'})
        if str(data.get('confirm', '')).strip().upper() != 'ACTIVAR':
            raise CenterError('Escribe ACTIVAR para autorizar el aviso automático a clientes.', fields={'confirm': 'Confirmación requerida.'})
    c.execute('INSERT INTO system_state(key,value) VALUES (?,?) ON CONFLICT(key) DO UPDATE SET value=excluded.value', (MODE_KEY, value))
    guard.log_event(c, 'privacy_center_mode', actor_id=user['id'], detail='Aviso de privacidad por WhatsApp: ' + MODES[value], now=now)
    return automation(c)


# ---- Contactos ------------------------------------------------------------------------------------------------------------------------
def find_client(c, number):
    import order_followups
    digits = re.sub(r'\D', '', str(number or ''))
    if len(digits) < 9:
        return None
    for row in c.execute("SELECT id,phone FROM clients WHERE phone LIKE ? ORDER BY id LIMIT 20", ('%' + digits[-9:],)).fetchall():
        if order_followups.ecuador_number(row['phone']) == digits:
            return row['id']
    return None


def _known_contact(c, number, client_id):
    if client_id:
        return True
    for sql in ("SELECT 1 FROM whatsapp_consents WHERE phone=? LIMIT 1",
                "SELECT 1 FROM whatsapp_adi_inbound WHERE sender=? AND status!='recibido' LIMIT 1"):
        try:
            if c.execute(sql, (number,)).fetchone():
                return True
        except Exception:
            continue
    return False


def _material_since(c, version):
    """¿Hay una versión material publicada después de la que se informó?"""
    row = c.execute("SELECT id FROM privacy_center_versions WHERE status='publicada' AND version=?", (version,)).fetchone()
    if not row:
        return True
    return bool(c.execute("SELECT 1 FROM privacy_center_versions WHERE status='publicada' AND material=1 AND id>?", (row['id'],)).fetchone())


def notice_text(kind, version):
    url = privacy_url()
    if kind == 'actualizacion':
        changes = guard.clean(version.get('changes'), 300)
        return ('*Actualizamos nuestra Política de Privacidad* (versión %s).\n\nSoy ADI, la asistente virtual de PC-DOCTOR S.A.\n\n'
                'Resumen de cambios: %s\n\nConsúltala aquí:\n%s\n\nPuedes continuar con tu atención o solicitar asistencia de un asesor.'
                % (version['version'], changes, url))
    return ('*¡Bienvenido a PC-DOCTOR S.A.!*\n\nSoy ADI, tu asistente virtual.\n\n🔒 Tu privacidad es importante para nosotros.\n\n'
            'Estamos comprometidos con la protección y el tratamiento responsable de tus datos personales. Utilizaremos la información '
            'necesaria para gestionar tus consultas y servicios técnicos.\n\nConsulta nuestra Política de Privacidad:\n%s\n\n'
            'Puedes continuar con tu atención o solicitar asistencia de un asesor.' % url)


def notice_payload(number, body):
    """Mensaje interactivo compatible con Meta: enlace en el cuerpo y tres botones de respuesta (máx. 3, títulos ≤ 20)."""
    return {'messaging_product': 'whatsapp', 'recipient_type': 'individual', 'to': number, 'type': 'interactive',
            'interactive': {'type': 'button', 'body': {'text': body[:1024]},
                            'action': {'buttons': [{'type': 'reply', 'reply': {'id': key, 'title': title}} for key, title in BUTTONS]}}}


def _event(c, h, client_id, version, kind, event, meta_id, now, detail='', related=''):
    cur = c.execute('INSERT OR IGNORE INTO privacy_notice_events(recipient_hash,channel,client_id,policy_version,notice_kind,event,meta_message_id,'
                    'related_message_id,purpose,legal_basis,detail,created_at) VALUES (?,?,?,?,?,?,?,?,?,?,?,?)',
                    (h, 'whatsapp', client_id, version, kind, event, meta_id, related, PURPOSE, LEGAL_BASIS, guard.clean(detail, 300), guard.stamp(now)))
    return cur.rowcount == 1


def due_notice(c, number, env=None):
    """Decide (sin enviar) si este contacto debe recibir el aviso: ('bienvenida'|'actualizacion', versión) o None."""
    if not ready(c):
        return None
    current_mode = mode(c)
    if current_mode == 'apagado':
        return None
    if current_mode == 'prueba':
        import whatsapp_business as wa
        test = re.sub(r'\D', '', str(wa.settings(c).get('test_number') or ''))
        if not test or test != re.sub(r'\D', '', str(number)):
            return None
    version = current_version(c)
    if not version:
        return None
    state = c.execute('SELECT * FROM privacy_contact_state WHERE recipient_hash=?', (recipient_hash(number),)).fetchone()
    if state and state['notified_version']:
        if state['notified_version'] == version['version'] or not _material_since(c, state['notified_version']):
            return None
        return 'actualizacion', version
    return 'bienvenida', version


def send_notice(c, number, now, env=None, call=None):
    """Envía el aviso si corresponde. Reserva primero (evita duplicados con mensajes simultáneos) y deshace la reserva si Meta falla.
    Devuelve {'body','provider','kind','version'} si se envió; None en otro caso."""
    import whatsapp_business as wa
    decision = due_notice(c, number, env)
    if not decision:
        return None
    kind, version = decision
    h = recipient_hash(number)
    client_id = find_client(c, number)
    when = guard.stamp(now)
    c.execute('BEGIN IMMEDIATE')
    state = c.execute('SELECT * FROM privacy_contact_state WHERE recipient_hash=?', (h,)).fetchone()
    if state and state['notified_version'] == version['version']:
        c.commit()
        return None
    previous = state['notified_version'] if state else ''
    previous_at = state['notified_at'] if state else ''
    if state:
        c.execute('UPDATE privacy_contact_state SET notified_version=?,notified_at=?,client_id=COALESCE(?,client_id),updated_at=? WHERE recipient_hash=?',
                  (version['version'], when, client_id, when, h))
    else:
        known = _known_contact(c, number, client_id)
        c.execute('INSERT INTO privacy_contact_state(recipient_hash,channel,phone_masked,client_id,contact_kind,first_seen_at,notified_version,'
                  'notified_at,updated_at) VALUES (?,?,?,?,?,?,?,?,?)',
                  (h, 'whatsapp', mask(number), client_id, 'existente' if known else 'nuevo', when, version['version'], when, when))
    if wa.monthly_outbound_count(c, now) >= wa.MAX_MONTHLY_WA_MESSAGES:
        c.execute('UPDATE privacy_contact_state SET notified_version=?,notified_at=? WHERE recipient_hash=?', (previous, previous_at, h))
        _event(c, h, client_id, version['version'], kind, 'omitido', None, now, 'Límite mensual de seguridad de WhatsApp alcanzado.')
        c.commit()
        return None
    c.commit()
    body = notice_text(kind, version)
    cfg = wa.config(env)
    code, result = (call or wa.call)('POST', '%s/messages' % cfg['phone_id'], env, notice_payload(number, body))
    provider = ''
    if code == 200 and isinstance(result, dict) and result.get('messages'):
        provider = str(result['messages'][0].get('id', '') or '')
    c.execute('BEGIN IMMEDIATE')
    if provider:
        _event(c, h, client_id, version['version'], kind, 'enviado', provider, now)
        guard.log_event(c, 'privacy_center_notice_sent', client_id=client_id, detail='Aviso de privacidad v%s (%s) a %s' % (version['version'], kind, mask(number)), now=now)
    else:
        detail = (wa.classify(code, result)[3] or 'Meta no aceptó el aviso.') if hasattr(wa, 'classify') else 'Meta no aceptó el aviso.'
        c.execute('UPDATE privacy_contact_state SET notified_version=?,notified_at=? WHERE recipient_hash=?', (previous, previous_at, h))
        _event(c, h, client_id, version['version'], kind, 'fallido', None, now, detail)
    c.commit()
    return {'body': body, 'provider': provider, 'kind': kind, 'version': version['version']} if provider else None


def privacy_answer(c):
    current = current_version(c)
    summary = current['content']['whatsapp_summary'] if current else base_content()[0]['whatsapp_summary']
    return ('Soy ADI, la asistente virtual de PC-DOCTOR S.A. Este es el resumen de nuestra Política de Privacidad%s:\n\n%s\n\n'
            'Puedes leerla completa aquí: %s\n\nSi tienes otra consulta, escríbela o pide hablar con un asesor.'
            % (' (versión %s)' % current['version'] if current else '', summary, privacy_url()))


MY_DATA_ANSWER = ('Soy ADI, la asistente virtual de PC-DOCTOR S.A. Las solicitudes sobre tus datos personales (acceso, rectificación, '
                  'eliminación, oposición u otras) las atiende personal autorizado después de verificar tu identidad, por eso no puedo '
                  'mostrarte datos por este chat. %s También puedes presentar tu solicitud en %s#solicitudes. '
                  'Nunca te pediremos contraseñas, códigos OTP ni datos bancarios.')


def inbound(c, number, msg, text, now):
    """Respuestas a los botones del aviso y palabras PRIVACIDAD / MIS DATOS. Devuelve None si el mensaje no es de privacidad.
    {'answer': texto o None, 'human': bool, 'reason': motivo de la derivación}. Registra la respuesta como evento (idempotente)."""
    if not ready(c):
        return None
    import whatsapp_identity
    choice_key = ''
    interactive = msg.get('interactive') if isinstance(msg, dict) else None
    if isinstance(interactive, dict) and interactive.get('type') == 'button_reply':
        choice_key = str((interactive.get('button_reply') or {}).get('id', ''))
    if choice_key not in CHOICES:
        folded = whatsapp_identity.fold(text)
        choice_key = 'kw_privacy' if KW_PRIVACY.match(folded) else 'kw_mydata' if KW_MYDATA.match(folded) else ''
    if not choice_key:
        return None
    choice = CHOICES[choice_key]
    h = recipient_hash(number)
    state = c.execute('SELECT * FROM privacy_contact_state WHERE recipient_hash=?', (h,)).fetchone()
    current = current_version(c)
    related = str(((msg.get('context') or {}) if isinstance(msg, dict) else {}).get('id', '') or '')
    kind = 'consulta' if choice_key.startswith('kw_') else ('actualizacion' if state and state['contact_kind'] == 'existente' else 'bienvenida')
    c.execute('BEGIN IMMEDIATE')
    _event(c, h, state['client_id'] if state else find_client(c, number), (state['notified_version'] if state else '') or (current['version'] if current else ''),
           kind, 'respuesta', str(msg.get('id', '')) or None, now, CHOICE_LABELS[choice], related)
    if state:
        c.execute('UPDATE privacy_contact_state SET last_choice=?,last_choice_at=?,updated_at=? WHERE recipient_hash=?',
                  (choice, guard.stamp(now), guard.stamp(now), h))
    c.commit()
    if choice in ('consultar', 'privacidad'):
        return {'answer': privacy_answer(c), 'human': False, 'reason': ''}
    if choice == 'continuar':
        return {'answer': 'Perfecto, continuemos con tu atención. Cuéntame en qué te puedo ayudar.', 'human': False, 'reason': ''}
    if choice == 'asesor':
        return {'answer': None, 'human': True, 'reason': 'Solicitud desde el aviso de privacidad'}
    return {'answer': None, 'human': True, 'reason': 'Solicitud sobre datos personales (MIS DATOS): verificar identidad', 'my_data': True}


def status(c, st, now):
    """Estados de Meta para el aviso (entregado, leído, fallido) como eventos independientes. Idempotente ante reintentos."""
    if not ready(c) or not isinstance(st, dict):
        return 0
    provider = str(st.get('id') or '')
    new = {'delivered': 'entregado', 'read': 'leido', 'failed': 'fallido', 'sent': 'enviado'}.get(str(st.get('status', '')))
    if not provider or not new or new == 'enviado':
        return 0
    sent = c.execute("SELECT * FROM privacy_notice_events WHERE meta_message_id=? AND event='enviado'", (provider,)).fetchone()
    if not sent:
        return 0
    detail = ''
    if new == 'fallido':
        err = (st.get('errors') or [{}])[0]
        detail = 'Meta informó que no pudo entregarlo (%s).' % guard.clean(err.get('code', ''), 12)
    elif new == 'leido':
        detail = 'Leído: no constituye consentimiento.'
    return 1 if _event(c, sent['recipient_hash'], sent['client_id'], sent['policy_version'], sent['notice_kind'], new, provider, now, detail) else 0


# ---- Preferencias y consentimientos específicos ----------------------------------------------------------------------------------
def _latest_preference(c, h, purpose):
    return c.execute('SELECT * FROM privacy_communication_preferences WHERE recipient_hash=? AND purpose=? ORDER BY id DESC LIMIT 1', (h, purpose)).fetchone()


def record_optout(c, number, now):
    """BAJA/STOP: revoca avisos y publicidad en el registro de preferencias (whatsapp_consents ya registra la baja)."""
    if not ready(c):
        return 0
    h = recipient_hash(number)
    current = current_version(c)
    added = 0
    for purpose in PURPOSES:
        last = _latest_preference(c, h, purpose)
        if last and last['decision'] in ('rechazado', 'revocado'):
            continue
        c.execute('INSERT INTO privacy_communication_preferences(recipient_hash,phone_masked,client_id,channel,purpose,decision,source,policy_version,'
                  'legal_basis,detail,recorded_at) VALUES (?,?,?,?,?,?,?,?,?,?,?)',
                  (h, mask(number), find_client(c, number), 'whatsapp', purpose, 'revocado', 'baja', current['version'] if current else '',
                   'Retiro del consentimiento por el titular', 'El cliente escribió BAJA/STOP por WhatsApp.', guard.stamp(now)))
        added += 1
    return added


def record_preference(c, data, user, now):
    """Consentimiento específico registrado por el personal con su fuente. Nunca se presume ni se deduce del silencio."""
    _require_ready(c)
    user = guard.as_user(user)
    if not user or user.get('role') not in ('administrador', 'tecnico'):
        raise CenterError('Acceso no permitido.', 403)
    import order_followups
    try:
        client_id = int(str(data.get('client_id', '')))
    except ValueError:
        raise CenterError('Elige un cliente.', fields={'client_id': 'Cliente no válido.'})
    client = c.execute('SELECT id,phone FROM clients WHERE id=?', (client_id,)).fetchone()
    number = order_followups.ecuador_number(client['phone']) if client else ''
    errors = {}
    if not client:
        errors['client_id'] = 'Cliente no disponible.'
    elif not number:
        errors['client_id'] = 'El cliente no tiene un celular válido para WhatsApp.'
    purpose, decision, source = data.get('purpose'), data.get('decision'), data.get('source')
    if purpose not in PURPOSES:
        errors['purpose'] = 'Elige la finalidad.'
    if decision not in DECISIONS:
        errors['decision'] = 'Elige la decisión del cliente.'
    if source not in SOURCES or source == 'baja':
        errors['source'] = 'Indica cómo expresó el cliente su decisión.'
    detail = scrub(guard.clean(data.get('detail'), 300))
    if decision == 'aceptado' and len(detail) < 5:
        errors['detail'] = 'Describe la evidencia de la autorización (p. ej., formulario firmado y fecha).'
    if errors:
        raise CenterError('Revisa la preferencia.', fields=errors)
    current = current_version(c)
    h = recipient_hash(number)
    c.execute('INSERT INTO privacy_communication_preferences(recipient_hash,phone_masked,client_id,channel,purpose,decision,source,policy_version,'
              'legal_basis,detail,recorded_at,actor_id) VALUES (?,?,?,?,?,?,?,?,?,?,?,?)',
              (h, mask(number), client_id, 'whatsapp', purpose, decision, source, current['version'] if current else '',
               'Consentimiento específico del titular' if decision == 'aceptado' else 'Decisión del titular', detail, guard.stamp(now), user['id']))
    guard.log_event(c, 'privacy_center_preference', client_id=client_id, actor_id=user['id'],
                    detail='%s: %s (%s)' % (PURPOSES[purpose], DECISIONS[decision], SOURCES[source]), now=now)
    return preference_state(c, number)


def preference_state(c, number):
    h = recipient_hash(number)
    out = {}
    for purpose, label in PURPOSES.items():
        row = _latest_preference(c, h, purpose) if ready(c) else None
        out[purpose] = {'label': label, 'decision': row['decision'] if row else 'sin_registro',
                        'decision_label': DECISIONS.get(row['decision'], '') if row else 'Sin registro (no se presume)',
                        'recorded_at': row['recorded_at'] if row else ''}
    return out


def advertising_allowed(c, number):
    """Solo un «aceptado» explícito y vigente habilita publicidad. Silencio, lectura o «Continuar atención» no cuentan."""
    if not ready(c):
        return False
    row = _latest_preference(c, recipient_hash(number), 'publicidad')
    return bool(row and row['decision'] == 'aceptado')


# ---- Solicitudes públicas -----------------------------------------------------------------------------------------------------------
def public_request(c, data, now, ip=''):
    """Solicitud de derechos desde /privacidad. Reutiliza privacy_rights_requests. Respuestas genéricas: no revela si existe un cliente."""
    if str(data.get('website', '')).strip():
        return {'ok': True, 'code': ''}  # trampa para robots: no se guarda nada
    name = guard.clean(data.get('name'), 120)
    email = guard.clean(data.get('email'), 190)
    rtype = data.get('request_type')
    description = scrub(guard.clean(data.get('description'), 2000, multiline=True))
    errors = {}
    if len(name) < 3:
        errors['name'] = 'Escribe tu nombre.'
    if not EMAIL_RE.match(email):
        errors['email'] = 'Escribe un correo válido para responderte.'
    if rtype not in guard.RIGHTS:
        errors['request_type'] = 'Elige el tipo de solicitud.'
    if len(description) < 10:
        errors['description'] = 'Describe tu solicitud (mínimo 10 caracteres).'
    if str(data.get('accept', '')).lower() not in ('true', '1', 'si', 'sí'):
        errors['accept'] = 'Confirma que leíste cómo tratamos esta solicitud.'
    if errors:
        raise CenterError('Revisa los datos del formulario.', fields=errors)
    when = guard.stamp(now)
    prefix = 'ARCO-%d-' % now.year
    last = c.execute("SELECT MAX(CAST(substr(code,?) AS INTEGER)) FROM privacy_rights_requests WHERE code LIKE ?",
                     (len(prefix) + 1, prefix + '%')).fetchone()[0] or 0
    code = '%s%04d' % (prefix, last + 1)
    c.execute('INSERT INTO privacy_rights_requests(code,request_type,status,requester_name,requester_email,description,due_at,created_at,updated_at) '
              'VALUES (?,?,?,?,?,?,?,?,?)',
              (code, rtype, 'received', name, email, '[Formulario público /privacidad] ' + description,
               (now + timedelta(days=15)).date().isoformat(), when, when))
    guard.log_event(c, 'privacy_center_public_request', detail=code + ' · ' + guard.RIGHTS[rtype], ip=ip, now=now)
    return {'ok': True, 'code': code}


# ---- Panel administrativo -----------------------------------------------------------------------------------------------------------
def dashboard(c, now, env=None):
    base = {'ready': ready(c), 'automation': automation(c, env), 'event_labels': EVENT_LABELS, 'choice_labels': CHOICE_LABELS,
            'purposes': PURPOSES, 'decisions': DECISIONS, 'sources': {k: v for k, v in SOURCES.items() if k != 'baja'},
            'rights': guard.RIGHTS, 'history': history(c)}
    if not base['ready']:
        return base
    current = current_version(c)
    since = guard.stamp(now - timedelta(days=30))
    one = lambda sql, *a: c.execute(sql, a).fetchone()[0]
    events = {r['event']: r['n'] for r in c.execute('SELECT event,COUNT(*) n FROM privacy_notice_events WHERE created_at>=? GROUP BY event', (since,)).fetchall()}
    choices = {r['detail']: r['n'] for r in c.execute("SELECT detail,COUNT(*) n FROM privacy_notice_events WHERE event='respuesta' AND created_at>=? GROUP BY detail", (since,)).fetchall()}
    latest_pref = ('SELECT p.purpose,p.decision,p.source FROM privacy_communication_preferences p WHERE p.id IN '
                   '(SELECT MAX(id) FROM privacy_communication_preferences GROUP BY recipient_hash,purpose)')
    prefs = c.execute(latest_pref).fetchall()
    base.update({
        'current': {k: current[k] for k in ('id', 'version', 'title', 'published_at', 'material', 'legal_review')} if current else None,
        'kpis': {
            'contacts': one('SELECT COUNT(*) FROM privacy_contact_state'),
            'new_contacts': one("SELECT COUNT(*) FROM privacy_contact_state WHERE contact_kind='nuevo'"),
            'informed_current': one('SELECT COUNT(*) FROM privacy_contact_state WHERE notified_version=?', (current['version'] if current else '\x00')),
            'outdated': one("SELECT COUNT(*) FROM privacy_contact_state WHERE notified_version!='' AND notified_version!=?", (current['version'] if current else '\x00')),
            'sent_30d': events.get('enviado', 0), 'delivered_30d': events.get('entregado', 0), 'read_30d': events.get('leido', 0),
            'responses_30d': events.get('respuesta', 0), 'failed_30d': events.get('fallido', 0) + events.get('omitido', 0),
            'optouts': sum(1 for p in prefs if p['source'] == 'baja' and p['purpose'] == 'avisos_servicio'),
            'advertising_ok': sum(1 for p in prefs if p['purpose'] == 'publicidad' and p['decision'] == 'aceptado'),
            'open_requests': one("SELECT COUNT(*) FROM privacy_rights_requests WHERE status NOT IN ('closed','rejected','answered')"),
            'public_requests': one("SELECT COUNT(*) FROM privacy_rights_requests WHERE description LIKE '[Formulario público /privacidad]%'"),
        },
        'choices_30d': choices,
        'versions': list_versions(c),
        'base_content': base_content()[0],
        'requests': guard.list_rights_requests(c, 60),
        'request_statuses': guard.RIGHT_STATUSES,
        'audit': [dict(r) for r in c.execute("SELECT e.event_type,e.detail,e.created_at,u.username actor FROM privacy_audit_events e "
                                             "LEFT JOIN users u ON u.id=e.actor_id WHERE e.event_type LIKE 'privacy_center%' ORDER BY e.id DESC LIMIT 40").fetchall()],
    })
    return base


def list_events(c, *, event='', q='', limit=50, offset=0):
    if not ready(c):
        return {'items': [], 'total': 0}
    where, args = ['1=1'], []
    if event in EVENT_LABELS:
        where.append('e.event=?')
        args.append(event)
    if q:
        like = '%' + str(q)[:60].replace('%', '').replace('_', '') + '%'
        where.append('(cl.name LIKE ? OR s.phone_masked LIKE ? OR e.policy_version LIKE ? OR e.detail LIKE ?)')
        args += [like] * 4
    sql = (' FROM privacy_notice_events e LEFT JOIN privacy_contact_state s ON s.recipient_hash=e.recipient_hash '
           'LEFT JOIN clients cl ON cl.id=e.client_id WHERE ' + ' AND '.join(where))
    total = c.execute('SELECT COUNT(*)' + sql, args).fetchone()[0]
    rows = c.execute('SELECT e.id,e.event,e.notice_kind,e.policy_version,e.detail,e.created_at,e.purpose,e.legal_basis,s.phone_masked,'
                     's.contact_kind,cl.name client' + sql + ' ORDER BY e.id DESC LIMIT ? OFFSET ?',
                     args + [max(1, min(int(limit), 200)), max(0, int(offset))]).fetchall()
    return {'items': [dict(r, event_label=EVENT_LABELS.get(r['event'], r['event'])) for r in rows], 'total': total}


def list_preferences(c, *, purpose='', q='', limit=50):
    if not ready(c):
        return {'items': []}
    where, args = ['1=1'], []
    if purpose in PURPOSES:
        where.append('p.purpose=?')
        args.append(purpose)
    if q:
        like = '%' + str(q)[:60].replace('%', '').replace('_', '') + '%'
        where.append('(cl.name LIKE ? OR p.phone_masked LIKE ?)')
        args += [like, like]
    rows = c.execute('SELECT p.id,p.purpose,p.decision,p.source,p.policy_version,p.legal_basis,p.detail,p.recorded_at,p.phone_masked,cl.name client,'
                     'u.username actor FROM privacy_communication_preferences p LEFT JOIN clients cl ON cl.id=p.client_id '
                     'LEFT JOIN users u ON u.id=p.actor_id WHERE ' + ' AND '.join(where) + ' ORDER BY p.id DESC LIMIT ?',
                     args + [max(1, min(int(limit), 200))]).fetchall()
    return {'items': [dict(r, purpose_label=PURPOSES[r['purpose']], decision_label=DECISIONS[r['decision']],
                           source_label=SOURCES.get(r['source'], r['source'])) for r in rows]}


# ---- Página pública -------------------------------------------------------------------------------------------------------------------
ICON_PATHS = {
    'shield': 'M20 13c0 5-3.5 7.5-7.66 8.95a1 1 0 0 1-.67-.01C7.5 20.5 4 18 4 13V6a1 1 0 0 1 1-1c2 0 4.5-1.2 6.24-2.72a1.17 1.17 0 0 1 1.52 0C14.51 3.81 17 5 19 5a1 1 0 0 1 1 1z',
    'lock': 'M5 11h14v10H5z M8 11V7a4 4 0 0 1 8 0v4',
    'tool': 'M14.7 6.3a1 1 0 0 0 0 1.4l1.6 1.6a1 1 0 0 0 1.4 0l3.77-3.77a6 6 0 0 1-7.94 7.94l-6.91 6.91a2.12 2.12 0 0 1-3-3l6.91-6.91a6 6 0 0 1 7.94-7.94z',
    'chat': 'M21 15a2 2 0 0 1-2 2H7l-4 4V5a2 2 0 0 1 2-2h14a2 2 0 0 1 2 2z',
    'spark': 'M12 3l1.9 5.8L20 11l-6.1 2.2L12 19l-1.9-5.8L4 11l6.1-2.2z',
    'user': 'M19 21v-2a4 4 0 0 0-4-4H9a4 4 0 0 0-4 4v2 M12 11a4 4 0 1 0 0-8 4 4 0 0 0 0 8z',
    'bell': 'M6 8a6 6 0 0 1 12 0c0 7 3 9 3 9H3s3-2 3-9 M10.3 21a1.94 1.94 0 0 0 3.4 0',
    'inbox': 'M22 12h-6l-2 3h-4l-2-3H2 M5.45 5.11 2 12v6a2 2 0 0 0 2 2h16a2 2 0 0 0 2-2v-6l-3.45-6.89A2 2 0 0 0 16.76 4H7.24a2 2 0 0 0-1.79 1.11z',
    'history': 'M3 12a9 9 0 1 0 3-6.7L3 8 M3 3v5h5 M12 7v5l4 2',
    'help': 'M12 22a10 10 0 1 0 0-20 10 10 0 0 0 0 20z M9.1 9a3 3 0 0 1 5.8 1c0 2-3 3-3 3 M12 17h.01',
}


def _icon(name):
    from html import escape
    return ('<svg class="pc-icon" viewBox="0 0 24 24" aria-hidden="true" focusable="false"><path d="%s"/></svg>'
            % escape(ICON_PATHS.get(name, ICON_PATHS['shield']), quote=True))


def render_page(view, company):
    """HTML de /privacidad. Todo el texto se escapa; no incluye datos personales, tokens ni identificadores de clientes."""
    from html import escape

    def fill(text):
        out = escape(text)
        for key in ('support_email', 'whatsapp', 'company'):
            out = out.replace('{{' + key + '}}', escape(company.get(key, '') or ''))
        return out

    content = view['content']
    sections = list(content['sections'])
    nav = [(s['id'], s['title'], s['icon']) for s in sections]
    if not any(s['id'] == 'solicitudes' for s in sections):
        nav.append(('solicitudes', 'Solicitudes de privacidad', 'inbox'))
    nav += [('historial', 'Historial de versiones', 'history'), ('preguntas', 'Preguntas frecuentes', 'help')]
    cards = []
    for index, sec in enumerate(sections, 1):
        body = ''.join('<p>' + fill(p) + '</p>' for p in sec['paragraphs'])
        if sec['items']:
            body += '<ul>' + ''.join('<li>' + fill(i) + '</li>' for i in sec['items']) + '</ul>'
        if sec['id'] == 'solicitudes':
            body += request_form()
        cards.append('<section class="pc-card" id="%s" aria-labelledby="%s-t"><h2 id="%s-t"><span class="pc-badge">%s</span>%s</h2>%s</section>'
                     % (escape(sec['id']), escape(sec['id']), escape(sec['id']), _icon(sec['icon']), fill(sec['title']), body))
    if not any(s['id'] == 'solicitudes' for s in sections):
        cards.append('<section class="pc-card" id="solicitudes" aria-labelledby="solicitudes-t"><h2 id="solicitudes-t"><span class="pc-badge">%s</span>'
                     'Solicitudes de privacidad</h2>%s</section>' % (_icon('inbox'), request_form()))
    def tags(h):
        vigente = (h.get('legacy') and view['draft']) or (not view['draft'] and not h.get('legacy') and h['version'] == view['version'])
        out = ' <em>Vigente</em>' if vigente else ' <em class="pc-tag-old">Anterior</em>'
        return out + (' <em class="pc-tag-material">Cambio material</em>' if h.get('material') else '')
    rows = ''.join('<li><div><strong>v%s</strong>%s<small>%s</small></div><p>%s%s</p></li>'
                   % (escape(h['version']), tags(h), escape(h['published_at']), escape(h['changes']),
                      ' <a href="/privacidad/v1.1">Consultar</a>' if h.get('legacy') else '')
                   for h in view['history'])
    cards.append('<section class="pc-card" id="historial" aria-labelledby="historial-t"><h2 id="historial-t"><span class="pc-badge">%s</span>'
                 'Historial de versiones de las políticas</h2><ol class="pc-history">%s</ol></section>' % (_icon('history'), rows))
    faq = ''.join('<details><summary>%s</summary><p>%s</p></details>' % (fill(f['q']), fill(f['a'])) for f in content['faq'])
    cards.append('<section class="pc-card" id="preguntas" aria-labelledby="preguntas-t"><h2 id="preguntas-t"><span class="pc-badge">%s</span>'
                 'Preguntas frecuentes</h2><div class="pc-faq">%s</div></section>' % (_icon('help'), faq))
    status = ('<p class="pc-draft" role="note"><strong>Borrador base · pendiente de revisión jurídica.</strong> %s</p>' % escape(view.get('draft_notice', ''))
              if view['draft'] else
              ('<p class="pc-draft" role="note"><strong>Pendiente de revisión jurídica.</strong> Esta versión está publicada para información y puede ajustarse tras la revisión legal.</p>'
               if view['legal_review'] != 'revisada' else ''))
    version_line = ('Versión %s · %s' % (escape(view['version']), 'Borrador' if view['draft'] else 'Vigente desde ' + escape(view['published_at'])))
    wa_digits = re.sub(r'\D', '', company.get('whatsapp', '') or '')
    adi = ('<aside class="pc-adi" aria-label="Asistente ADI"><span class="pc-adi-orb" aria-hidden="true"></span><div><strong>¿Dudas sobre tu privacidad?</strong>'
           '<p>ADI, nuestra asistente virtual, te responde con esta política. Escribe <b>PRIVACIDAD</b> o <b>MIS DATOS</b> por WhatsApp.</p></div>%s</aside>'
           % (('<a class="pc-button" href="https://wa.me/%s?text=PRIVACIDAD" rel="noopener noreferrer" target="_blank">Escribir a ADI</a>' % wa_digits) if wa_digits else ''))
    return ('<!doctype html><html lang="es"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">'
            '<meta name="theme-color" content="#060d19"><meta name="referrer" content="no-referrer"><meta name="description" content="Centro de Privacidad de PC-DOCTOR S.A.">'
            '<meta property="og:title" content="Centro de Privacidad | PC-DOCTOR S.A."><meta property="og:description" content="Cómo protegemos tus datos personales.">'
            '<meta property="og:type" content="website"><title>Centro de Privacidad | PC-DOCTOR S.A.</title>'
            '<link rel="icon" href="/favicon.ico?v=2" sizes="48x48"><link rel="apple-touch-icon" sizes="180x180" href="/static/apple-touch-icon.png?v=2">'
            '<link rel="stylesheet" href="/static/privacy-center.css?v=2.0"><script src="/static/privacy-center.js?v=2.0" defer></script></head>'
            '<body data-page="privacy-center"><a class="pc-skip" href="#contenido">Saltar al contenido</a>'
            '<header class="pc-top"><a class="pc-brand" href="/privacidad"><img src="/static/logo-original.png" alt="Logotipo oficial PC-DOCTOR" width="2826" height="2049"></a>'
            '<div class="pc-top-text"><span class="pc-eyebrow">PC-DOCTOR S.A. · ADI Privacy Guard 2.0</span><h1>Centro de Privacidad</h1>'
            '<p class="pc-version">%s</p></div><button type="button" class="pc-theme" aria-pressed="false" aria-label="Cambiar a modo claro">'
            '<svg class="pc-icon" viewBox="0 0 24 24" aria-hidden="true"><path d="M12 3a6 6 0 0 0 9 9 9 9 0 1 1-9-9z"/></svg></button></header>'
            '<div class="pc-layout"><nav class="pc-nav" aria-label="Secciones del Centro de Privacidad">%s</nav>'
            '<main id="contenido" class="pc-main" tabindex="-1"><p class="pc-lead">%s</p>%s%s%s</main></div>'
            '<footer class="pc-footer">%s · WhatsApp %s · %s</footer><div class="pc-toasts" role="status" aria-live="polite"></div></body></html>'
            % (version_line, ''.join('<a href="#%s">%s<span>%s</span></a>' % (escape(i), _icon(ic), fill(t)) for i, t, ic in nav),
               fill(content['lead']), status, adi, ''.join(cards), escape(company.get('name', '') or 'PC-DOCTOR S.A.'),
               escape(company.get('whatsapp', '') or ''), escape(company.get('support_email', '') or '')))


def request_form():
    from html import escape
    options = ''.join('<option value="%s">%s</option>' % (escape(k), escape(v)) for k, v in guard.RIGHTS.items())
    return ('<form class="pc-form" id="privacy-request" novalidate>'
            '<div class="pc-field"><label for="pr-name">Nombre completo</label><input id="pr-name" name="name" autocomplete="name" maxlength="120" required></div>'
            '<div class="pc-field"><label for="pr-email">Correo para responderte</label><input id="pr-email" name="email" type="email" autocomplete="email" maxlength="190" required></div>'
            '<div class="pc-field"><label for="pr-type">Tipo de solicitud</label><select id="pr-type" name="request_type" required><option value="">Elige una opción</option>%s</select></div>'
            '<div class="pc-field pc-wide"><label for="pr-desc">Describe tu solicitud</label><textarea id="pr-desc" name="description" rows="4" maxlength="2000" required '
            'aria-describedby="pr-desc-help"></textarea><small id="pr-desc-help">No escribas contraseñas, códigos OTP, datos bancarios ni números de documentos completos.</small></div>'
            '<div class="pc-hp" aria-hidden="true"><label for="pr-web">Sitio web</label><input id="pr-web" name="website" tabindex="-1" autocomplete="off"></div>'
            '<label class="pc-check pc-wide"><input type="checkbox" name="accept" required> Entiendo que usarán estos datos solo para atender mi solicitud y que podrán contactarme para verificar mi identidad.</label>'
            '<div class="pc-actions pc-wide"><button type="submit" class="pc-button">Enviar solicitud</button><p class="pc-form-status" role="status" aria-live="polite"></p></div>'
            '</form>') % options
