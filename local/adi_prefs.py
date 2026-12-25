"""ADI Assistant Premium 8.0 · fase 6: preferencias del asistente administrativo por usuario.

Se guardan en `system_state` (clave `adi_prefs:<id de usuario>`), sin migraciones. Solo ajustes de presentación y comportamiento del
asistente: no dan permisos, no activan el micrófono ni envían mensajes. Cada campo se valida contra una lista cerrada.
"""
import json

import adi_modes

LAYOUTS = ('compact', 'normal', 'wide', 'full')
PERIODS = ('hoy', 'semana', 'mes')
CARD_LIMITS = (3, 4, 5, 8)
DEFAULTS = {'mode': 'personal', 'auto': False, 'layout': 'normal', 'alerts_on_open': True, 'alert_check': True, 'sound': True,
            'voice_replies': False, 'card_limit': 4, 'summary_period': 'hoy'}
BOOLS = ('auto', 'alerts_on_open', 'alert_check', 'sound', 'voice_replies')


def key(user_id):
    return 'adi_prefs:%d' % int(user_id)


def clean(raw, base=None):
    """Valores válidos de raw sobre base (o los predeterminados). Lo desconocido o inválido se ignora."""
    out = dict(base or DEFAULTS)
    if not isinstance(raw, dict):
        return out
    for name in BOOLS:
        if isinstance(raw.get(name), bool):
            out[name] = raw[name]
    if raw.get('mode') in adi_modes.MODES:
        out['mode'] = raw['mode']
    if raw.get('layout') in LAYOUTS:
        out['layout'] = raw['layout']
    if raw.get('summary_period') in PERIODS:
        out['summary_period'] = raw['summary_period']
    limit = raw.get('card_limit')
    if isinstance(limit, str) and limit.isdigit():
        limit = int(limit)
    if isinstance(limit, int) and not isinstance(limit, bool) and limit in CARD_LIMITS:
        out['card_limit'] = limit
    return out


def load(c, user_id):
    row = c.execute('SELECT value FROM system_state WHERE key=?', (key(user_id),)).fetchone()
    if not row:
        return dict(DEFAULTS), False
    try:
        return clean(json.loads(row['value'] or '{}')), True
    except (ValueError, TypeError):
        return dict(DEFAULTS), False


def save(c, user_id, raw):
    current, _ = load(c, user_id)
    data = clean(raw, current)
    c.execute('INSERT INTO system_state(key,value) VALUES (?,?) ON CONFLICT(key) DO UPDATE SET value=excluded.value',
              (key(user_id), json.dumps(data, ensure_ascii=False, sort_keys=True)))
    return data


def reset(c, user_id):
    c.execute('DELETE FROM system_state WHERE key=?', (key(user_id),))
    return dict(DEFAULTS)


def payload(c, user_id):
    data, stored = load(c, user_id)
    return {'prefs': data, 'stored': stored, 'defaults': DEFAULTS, 'modes': [[k, adi_modes.MODES[k]['label']] for k in adi_modes.ORDER],
            'layouts': list(LAYOUTS), 'periods': list(PERIODS), 'card_limits': list(CARD_LIMITS)}
