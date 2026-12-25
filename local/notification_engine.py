"""ADI Smart Notification Engine 3.0: reglas verificables sobre los avisos reales de `notifications`.

Clasifica (categoría y prioridad), detecta condiciones pendientes, evita duplicados y lleva el ciclo de vida de cada alerta operativa.
Leer un aviso es de cada persona y no resuelve nada: una alerta solo pasa a «resuelta» cuando su condición de origen desaparece, y queda en
el historial. No crea órdenes, citas ni mensajes, ni cambia registros de otros módulos."""
import json
import re
from datetime import datetime, timedelta

import appointments

CATEGORIES = {'orders': 'Órdenes de reparación', 'quotes': 'Presupuestos y aprobaciones', 'deliveries': 'Equipos pendientes de entrega', 'appointments': 'Citas', 'chat': 'Conversaciones',
              'whatsapp': 'WhatsApp Business', 'mail': 'Correo electrónico', 'payments': 'Facturación y pagos', 'licenses': 'Licencias', 'security': 'Seguridad', 'updates': 'Actualizaciones del sistema',
              'adi': 'Avisos de ADI', 'followups': 'Seguimientos y repuestos', 'system': 'Sistema y respaldos', 'inventory': 'Inventario', 'cash': 'Caja',
              'invoicing': 'Facturación electrónica', 'sales': 'Ventas', 'alerts': 'Otros avisos'}
PRIORITIES = ('critica', 'alta', 'media', 'baja')
CONFIRM_SECONDS = 90     # una alerta debe faltar en dos revisiones separadas: un fallo momentáneo de un módulo no la da por resuelta
HISTORY_DAYS = 90
SNAPSHOT = re.compile(r':(?:\d{4}-\d{2}-\d{2})(?::\d+)?$')
STAFF_ALERTS = {'alert:overdue', 'alert:waiting', 'alert:ready', 'alert:today', 'alert:requested', 'alert:quotes-waiting'}
PREFS = {'sound': True, 'silent': False, 'pinned': False, 'collapsed': False, 'open': False}
PREFS['live_min'] = False                       # Notification Center 6.0: barra en vivo minimizada
PREFS['desktop'] = False                        # notificaciones de escritorio (además requiere el permiso del navegador)
SOUNDS = ('info', 'payment', 'message', 'warning', 'critical', 'update')   # tipos de sonido que cada usuario puede silenciar


def installed(c):
    return bool(c.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='notification_alerts'").fetchone())


def stamp(now):
    return now.isoformat(timespec='seconds')


# ---- Clasificación -------------------------------------------------------------------------------------------------------------------

def category(item):
    key, href, icon = item.get('key', ''), item.get('href', ''), item.get('icon', '')
    head = key.split(':', 1)[0]
    name = key.split(':')[1] if key.startswith('alert:') and ':' in key else ''
    if name in ('ready', 'stay-overdue') or head == 'ready':
        return 'deliveries'
    if name in ('waiting', 'quotes-waiting') or head in ('quote', 'proforma') or icon == 'budget':
        return 'quotes'
    if name.startswith('inventory'):
        return 'inventory'
    if name.startswith('cash'):
        return 'cash'
    if name.startswith('invoice'):
        return 'invoicing'
    if name.startswith('sales'):
        return 'sales'
    if name in ('login-failures', 'privacy-alerts'):
        return 'security'
    if name == 'whatsapp-failed':
        return 'whatsapp'
    if name in ('chats', 'advisor') or head == 'pqrs' or href.startswith('#live'):
        return 'chat'
    if name.startswith('licens') or href.startswith('#licenses'):
        return 'licenses'
    if name in ('today', 'requested', 'appointment-mail') or head == 'appointment' or href.startswith('#appointments'):
        return 'appointments'
    if name == 'accounts' or head in ('privacy', 'security'):
        return 'security'
    if head in ('mail', 'mailquota', 'maildelivery'):
        return 'mail'
    if head in ('version', 'update', 'release'):
        return 'updates'
    if head == 'autocare':
        return 'adi'
    if head in ('storage', 'backup', 'guardian'):
        return 'system'
    if re.search(r'(^|:)(payment|pago|transfer|voucher|cash)', key) or href.startswith('#cash') or icon == 'payment':
        return 'payments'
    if head == 'maintenance' or head.startswith('part') or name in ('part-notices', 'maintenance-answers') or head == 'followup':
        return 'followups'
    if head in ('event', 'order') or name == 'overdue' or href.startswith('#orders'):
        return 'orders'
    return 'alerts'


def priority(item):
    """Prioridad por reglas fijas: crítica (riesgo de datos o fallo), alta (advertencia de situación), media (advertencia puntual) y baja."""
    key, kind = item.get('key', ''), item.get('kind', '')
    if kind in ('error', 'danger') or key.startswith(('storage:', 'backup:failed', 'backup:late', 'guardian:schema', 'guardian:inc')):
        return 'critica'
    if kind == 'warning':
        return 'alta' if item.get('group') == 'alert' else 'media'
    return 'media' if item.get('group') == 'alert' and kind != 'success' and not item.get('quiet') else 'baja'


def base(key):
    """Identidad estable de una alerta: sin el día ni la cantidad, que solo indican su situación actual."""
    return SNAPSHOT.sub('', key)


def audience(item):
    name = base(item['key'])
    if name in STAFF_ALERTS:
        return 'personal'
    return 'correo' if item['key'].startswith(('mail', 'maildelivery')) else 'administrador'


def classify(items):
    """Añade categoría, prioridad y estado, y quita claves repetidas (el primero se conserva). No elimina avisos distintos."""
    seen, out = set(), []
    for item in items:
        if item['key'] in seen:
            continue
        seen.add(item['key'])
        item['category'], item['priority'] = category(item), priority(item)
        item['operational'] = item.get('group') == 'alert'
        out.append(item)
    return out


# ---- Detección adicional -------------------------------------------------------------------------------------------------------------

def detect(c, user, now, alert, plural):
    """Condiciones reales que antes no se avisaban: presupuestos sin respuesta y comunicaciones fallidas."""
    old = stamp(now - timedelta(hours=48))
    week = stamp(now - timedelta(days=7))
    n = c.execute("SELECT COUNT(*) FROM quotes q WHERE q.deleted_at='' AND q.status='enviado' AND q.sent_at<? AND q.sent_at!=''", (old,)).fetchone()[0]
    alert('quotes-waiting', n, 'budget', 'warning', plural(n, 'presupuesto sin respuesta del cliente', 'presupuestos sin respuesta del cliente'), 'Enviados hace más de 48 horas.', '#notices?vista=pendientes&modulo=quotes')
    if user['role'] == 'administrador':
        n = c.execute("SELECT COUNT(*) FROM whatsapp_outbox WHERE status='fallido' AND updated_at>=?", (week,)).fetchone()[0]
        alert('whatsapp-failed', n, 'message', 'warning', plural(n, 'mensaje de WhatsApp fallido', 'mensajes de WhatsApp fallidos'), 'Últimos 7 días, según Meta.', '#settings?tab=integrations')
        n = c.execute("SELECT COUNT(*) FROM appointment_mail m JOIN appointments a ON a.id=m.appointment_id AND a.deleted_at IS NULL AND m.generation=a.generation WHERE m.result='failed' AND m.created_at>=?", (week,)).fetchone()[0]
        alert('appointment-mail', n, 'calendar', 'warning', plural(n, 'correo de cita fallido', 'correos de citas fallidos'), 'Abre la cita y reintenta el envío.', '#appointments')


# ---- Ciclo de vida -------------------------------------------------------------------------------------------------------------------

def sync(c, items, user, now, mail_access):
    """Actualiza las alertas con lo que ve administración (la vista más completa). Escribe solo si algo cambió. Devuelve cuántas resolvió."""
    if user['role'] != 'administrador' or not installed(c):
        return 0
    current = {}
    for item in items:
        if item.get('operational'):
            current.setdefault(base(item['key']), item)
    rows = {r['base']: dict(r) for r in c.execute("SELECT * FROM notification_alerts WHERE resolved_at=''")}
    at, resolved = stamp(now), 0
    # ADI Privacy Guard: el historial guarda el texto minimizado (sin correos completos ni datos sensibles).
    from adi_privacy_guard import minimize_text
    for item in current.values():
        item['_title'], item['_detail'] = minimize_text(item['title'])[:200], minimize_text(item.get('detail') or '')[:300]
    for name, item in current.items():
        row = rows.get(name)
        if not row:
            c.execute('INSERT OR IGNORE INTO notification_alerts(base,audience,category,priority,title,detail,href,first_seen,last_seen) VALUES (?,?,?,?,?,?,?,?,?)',
                      (name[:120], audience(item), item['category'], item['priority'], item['_title'], item['_detail'], item.get('href', '')[:200], at, at))
        elif row['missing_since'] or row['title'] != item['_title'] or row['priority'] != item['priority']:
            c.execute("UPDATE notification_alerts SET title=?,detail=?,priority=?,last_seen=?,missing_since='' WHERE id=? AND resolved_at=''",
                      (item['_title'], item['_detail'], item['priority'], at, row['id']))
    for item in current.values():
        item.pop('_title', None)
        item.pop('_detail', None)
    for name, row in rows.items():
        if name in current or (row['audience'] == 'correo' and not mail_access):
            continue
        if not row['missing_since']:
            c.execute("UPDATE notification_alerts SET missing_since=? WHERE id=? AND resolved_at=''", (at, row['id']))
        elif datetime.fromisoformat(row['missing_since']) + timedelta(seconds=CONFIRM_SECONDS) <= now:
            resolved += c.execute("UPDATE notification_alerts SET resolved_at=? WHERE id=? AND resolved_at=''", (row['missing_since'], row['id'])).rowcount
    return resolved


def resolved(c, user, now, mail_access, limit=300):
    """Alertas resueltas que esta persona podía ver, de la más reciente a la más antigua."""
    if not installed(c):
        return []
    allowed = ['personal'] + (['administrador'] if user['role'] == 'administrador' else []) + (['correo'] if mail_access else [])
    since = stamp(now - timedelta(days=HISTORY_DAYS))
    return [{'key': 'resolved:%d' % r['id'], 'title': r['title'], 'detail': r['detail'], 'category': r['category'], 'priority': r['priority'], 'href': r['href'], 'at': r['resolved_at'],
             'first_seen': r['first_seen'], 'resolved_at': r['resolved_at'], 'group': 'resolved', 'read': True, 'hideable': False, 'kind': 'success', 'icon': 'check'}
            for r in c.execute("SELECT * FROM notification_alerts WHERE resolved_at!='' AND resolved_at>=? AND audience IN (%s) ORDER BY resolved_at DESC,id DESC LIMIT ?" % ','.join('?' * len(allowed)), (since, *allowed, limit))]


# ---- Preferencias --------------------------------------------------------------------------------------------------------------------

def clean_prefs(raw):
    out = {key: raw.get(key) is True if key in raw else value for key, value in PREFS.items()}
    folded = raw.get('folded')
    out['folded'] = sorted({str(k) for k in folded if str(k) in CATEGORIES}) if isinstance(folded, list) else []
    volume = raw.get('volume')
    out['volume'] = max(0, min(100, int(volume))) if isinstance(volume, (int, float)) and not isinstance(volume, bool) else 70
    mute = raw.get('mute')
    out['mute'] = sorted({str(k) for k in mute if str(k) in SOUNDS}) if isinstance(mute, list) else []
    return out


def prefs(c, user):
    row = c.execute('SELECT value FROM system_state WHERE key=?', ('notice_prefs:%d' % user['id'],)).fetchone()
    try:
        raw = json.loads(row['value']) if row else {}
    except ValueError:
        raw = {}
    return clean_prefs(raw if isinstance(raw, dict) else {}) if row else None


def save_prefs(c, user, text):
    try:
        raw = json.loads(str(text or '{}')[:4000])
    except ValueError:
        raw = None
    if not isinstance(raw, dict):
        return None
    clean = clean_prefs(raw)
    c.execute('INSERT INTO system_state(key,value) VALUES (?,?) ON CONFLICT(key) DO UPDATE SET value=excluded.value', ('notice_prefs:%d' % user['id'], json.dumps(clean)))
    return clean
