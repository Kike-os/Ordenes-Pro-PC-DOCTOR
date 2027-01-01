"""Entrar al Directo: turnos para que un seguidor participe por videollamada en la transmisión en vivo.

- Página pública (/directo), a la que lleva el código QR de la transmisión: nombre, ciudad y falla del equipo. Sin teléfono ni correo.
- Exige declarar mayoría de edad y aceptar que la imagen y la voz se transmiten en vivo.
- El seguidor consulta su turno con un identificador privado al azar; en la base solo queda su huella.
- Administración abre y cierra los turnos, acepta a UNA persona a la vez y la despide. El enlace de la videollamada solo se entrega a quien
  está aceptado en ese momento: nunca aparece en la página, en el QR ni en las respuestas de los demás.
- El código fuente no contiene el enlace (el repositorio es público): se guarda en system_state.
- Los turnos se borran a los 30 días."""
import hashlib
import json
import re
import secrets
import sqlite3
from datetime import datetime, timedelta
from urllib.parse import urlsplit

KEY = 'live_guests_settings'
KEEP_DAYS = 30
MAX_WAITING = 40
AWAY_SECONDS = 60      # sin consultar su turno durante este tiempo: «no está conectado»
TOUCH_SECONDS = 20     # no se escribe en la base en cada consulta
HOSTS = ('vmix.at', 'vmixcall.com', 'www.vmixcall.com', 'vdo.ninja')
CONTROL = re.compile(r'[\x00-\x1f\x7f<>]')
NOT_INSTALLED = 'Los turnos del directo se activan al aplicar la migración 155 desde Sistema.'


class LiveError(ValueError):
    def __init__(self, message, status=400, fields=None):
        super().__init__(message)
        self.status, self.fields = status, fields or {}


def stamp(now):
    return now.isoformat(timespec='seconds')


def _hash(value):
    return hashlib.sha256(str(value).encode()).hexdigest()


def _clean(value, limit):
    return re.sub(r'\s+', ' ', CONTROL.sub(' ', str(value or ''))).strip()[:limit]


def installed(c):
    try:
        c.execute('SELECT 1 FROM live_guests LIMIT 1').fetchone()
        return True
    except sqlite3.Error:
        return False


def settings(c):
    row = c.execute('SELECT value FROM system_state WHERE key=?', (KEY,)).fetchone()
    data = {'open': False, 'link': ''}
    if row:
        try:
            saved = json.loads(row['value'])
            data.update(open=saved.get('open') is True, link=str(saved.get('link') or ''))
        except (ValueError, TypeError, AttributeError):
            pass
    return data


def _save(c, data):
    c.execute('INSERT INTO system_state(key,value) VALUES (?,?) ON CONFLICT(key) DO UPDATE SET value=excluded.value', (KEY, json.dumps(data)))


def check_link(value):
    """Solo enlaces https de los servicios de videollamada conocidos."""
    link = str(value or '').strip()
    try:
        parts = urlsplit(link)
        port = parts.port
    except ValueError:
        parts, port = None, None
    if (not parts or len(link) > 300 or re.search(r'[\s<>"\'\\]', link) or parts.scheme != 'https' or parts.username or parts.password
            or port or (parts.hostname or '') not in HOSTS or not (parts.path.strip('/') or parts.query)):
        raise LiveError('Pega el enlace completo de vMix Call (https://vmix.at/…).', 400, {'link': 'Enlace no válido.'})
    return link


# ---- Seguidor -----------------------------------------------------------------------------------------------------------------
def _waiting(c):
    return c.execute("SELECT COUNT(*) FROM live_guests WHERE status='esperando'").fetchone()[0]


def is_open(c):
    return installed(c) and settings(c)['open']


def join(c, data, now):
    if not is_open(c):
        raise LiveError('En este momento no estamos recibiendo seguidores en el directo.', 409)
    request = str(data.get('request_key') or '')
    token = str(data.get('token') or '')
    if not re.fullmatch(r'[A-Za-z0-9_-]{20,100}', request) or not re.fullmatch(r'[A-Za-z0-9_-]{40,100}', token):
        raise LiveError('Recarga la página e inténtalo de nuevo.')
    name, city, issue = _clean(data.get('name'), 60), _clean(data.get('city'), 60), _clean(data.get('issue'), 200)
    fields = {}
    if len(name) < 2:
        fields['name'] = 'Escribe tu nombre.'
    if len(city) < 2:
        fields['city'] = 'Escribe tu ciudad.'
    if len(issue) < 5:
        fields['issue'] = 'Cuéntanos qué falla tiene tu equipo.'
    if data.get('adult') is not True:
        fields['adult'] = 'Solo pueden participar personas mayores de 18 años.'
    if data.get('consent') is not True:
        fields['consent'] = 'Necesitamos tu autorización para mostrarte en vivo.'
    if fields:
        raise LiveError('Revisa los datos marcados.', 400, fields)
    previous = c.execute('SELECT token_hash FROM live_guests WHERE request_hash=?', (_hash(request),)).fetchone()
    if previous:
        if not secrets.compare_digest(previous['token_hash'], _hash(token)):
            raise LiveError('Recarga la página e inténtalo de nuevo.')
        return view(c, token, now)
    if _waiting(c) >= MAX_WAITING:
        raise LiveError('La lista está llena. Inténtalo en unos minutos.', 409)
    purge(c, now)
    at = stamp(now)
    c.execute('INSERT INTO live_guests(token_hash,request_hash,name,city,issue,consent_at,created_at,seen_at) VALUES (?,?,?,?,?,?,?,?)',
              (_hash(token), _hash(request), name, city, issue, at, at, at))
    return view(c, token, now)


def _find(c, token):
    if not re.fullmatch(r'[A-Za-z0-9_-]{40,100}', str(token or '')) or not installed(c):
        return None
    return c.execute('SELECT * FROM live_guests WHERE token_hash=?', (_hash(token),)).fetchone()


def _age(value, now):
    try:
        return (now - datetime.fromisoformat(value)).total_seconds()
    except (ValueError, TypeError):
        return 10 ** 9


def view(c, token, now):
    """Turno del seguidor. El enlace de la videollamada solo sale mientras está aceptado."""
    row = _find(c, token)
    if not row:
        raise LiveError('Turno no disponible.', 404)
    if row['status'] in ('esperando', 'aceptado') and _age(row['seen_at'], now) >= TOUCH_SECONDS:
        c.execute('UPDATE live_guests SET seen_at=? WHERE id=?', (stamp(now), row['id']))
    out = {'status': row['status'], 'name': row['name']}
    if row['status'] == 'esperando':
        out['ahead'] = c.execute("SELECT COUNT(*) FROM live_guests WHERE status='esperando' AND id<?", (row['id'],)).fetchone()[0]
    elif row['status'] == 'aceptado':
        out['link'] = settings(c)['link']
    return out


def leave(c, token, now):
    row = _find(c, token)
    if not row:
        raise LiveError('Turno no disponible.', 404)
    c.execute("UPDATE live_guests SET status='retirado',closed_at=? WHERE id=? AND status IN ('esperando','aceptado')", (stamp(now), row['id']))
    return {'status': 'retirado'}


# ---- Administración -----------------------------------------------------------------------------------------------------------
def _admin(user):
    if user['role'] != 'administrador':
        raise LiveError('Acceso no permitido.', 403)


def purge(c, now):
    c.execute('DELETE FROM live_guests WHERE created_at<?', (stamp(now - timedelta(days=KEEP_DAYS)),))


def panel(c, user, now):
    _admin(user)
    if not installed(c):
        return {'installed': False, 'message': NOT_INSTALLED}
    config = settings(c)
    rows = []
    for row in c.execute("SELECT id,name,city,issue,status,created_at,seen_at,accepted_at FROM live_guests WHERE status IN ('esperando','aceptado') ORDER BY status,id LIMIT 60"):
        item = dict(row)
        item['online'] = _age(item.pop('seen_at'), now) < AWAY_SECONDS
        rows.append(item)
    done = [dict(r) for r in c.execute("SELECT id,name,city,issue,status,closed_at FROM live_guests WHERE status IN ('atendido','descartado','retirado') ORDER BY closed_at DESC,id DESC LIMIT 15")]
    return {'installed': True, 'open': config['open'], 'link': config['link'], 'current': next((r for r in rows if r['status'] == 'aceptado'), None),
            'waiting': [r for r in rows if r['status'] == 'esperando'], 'done': done}


def act(c, user, data, now):
    _admin(user)
    if not installed(c):
        raise LiveError(NOT_INSTALLED, 409)
    action, config, at = str(data.get('action') or ''), settings(c), stamp(now)
    if action == 'link':
        config['link'] = check_link(data.get('link'))
        _save(c, config)
    elif action == 'open':
        if not config['link']:
            raise LiveError('Primero guarda el enlace de la videollamada.', 409)
        config['open'] = True
        _save(c, config)
    elif action == 'close':
        config['open'] = False
        _save(c, config)
        c.execute("UPDATE live_guests SET status='descartado',closed_at=?,staff_id=? WHERE status='esperando'", (at, user['id']))
    elif action in ('accept', 'finish', 'discard'):
        number = str(data.get('id') or '')
        row = c.execute('SELECT id,status FROM live_guests WHERE id=?', (int(number),)).fetchone() if re.fullmatch(r'[0-9]{1,15}', number) else None
        if not row:
            raise LiveError('Ese turno ya no está disponible.', 404)
        if action == 'accept':
            if not config['link']:
                raise LiveError('Primero guarda el enlace de la videollamada.', 409)
            busy = c.execute("SELECT name FROM live_guests WHERE status='aceptado' AND id!=?", (row['id'],)).fetchone()
            if busy:
                raise LiveError('Primero termina con ' + busy['name'] + '.', 409)
            changed = c.execute("UPDATE live_guests SET status='aceptado',accepted_at=?,staff_id=? WHERE id=? AND status='esperando'", (at, user['id'], row['id']))
        elif action == 'finish':
            changed = c.execute("UPDATE live_guests SET status='atendido',closed_at=?,staff_id=? WHERE id=? AND status='aceptado'", (at, user['id'], row['id']))
        else:
            changed = c.execute("UPDATE live_guests SET status='descartado',closed_at=?,staff_id=? WHERE id=? AND status='esperando'", (at, user['id'], row['id']))
        if not changed.rowcount:
            raise LiveError('Ese turno ya cambió. Revisa la lista.', 409)
    else:
        raise LiveError('Acción no válida.')
    return panel(c, user, now)
