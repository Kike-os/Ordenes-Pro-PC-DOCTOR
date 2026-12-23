"""Backup Center Premium 5.0 · estado de protección calculado por destino con datos reales (docs/RESPALDOS.md).

Nunca da un estado positivo sin un respaldo verificado reciente y nunca inventa porcentajes. Cada destino se evalúa por separado:
- Google Drive: respaldo diario del servidor (02:00), cifrado, subido y verificado.
- Copia local de la oficina: copia diaria verificada que hace el equipo de la oficina (03:00) e informa a la base central.

Estados (de peor a mejor): critical (rojo), partial (naranja), attention (amarillo), protected (verde) y unknown (gris)."""
from datetime import datetime, timedelta

import backups as bk

LOCAL_LATE_HOURS = 30          # la copia de la oficina es diaria (03:00) + margen
LOCAL_PARTIAL_DAYS = 3         # más de 3 días sin copia local: un destino requerido presenta problemas
RESTORE_LATE_DAYS = 8          # restauración de prueba semanal + margen
STATES = {
    'protected': ('Protegido', 'Todos los respaldos requeridos están vigentes y verificados.'),
    'attention': ('Atención requerida', 'Hay un respaldo retrasado o una verificación pendiente.'),
    'partial': ('Protección parcial', 'Uno de los destinos requeridos presenta problemas.'),
    'critical': ('Estado crítico', 'No existe un respaldo recuperable vigente.'),
    'unknown': ('Sin verificar', 'No hay información suficiente para determinar el estado.'),
}
RANK = {'critical': 0, 'partial': 1, 'attention': 2, 'protected': 3}


def _dt(value):
    try:
        return datetime.fromisoformat(str(value))
    except (TypeError, ValueError):
        return None


def age_hours(run, moment):
    when = _dt((run or {}).get('finished_at') or (run or {}).get('started_at'))
    return (moment - when).total_seconds() / 3600 if when else None


def mask_email(value):
    value = str(value or '')
    if '@' not in value:
        return value[:2] + '***' if value else ''
    user, domain = value.split('@', 1)
    return (user[:2] if len(user) > 2 else user[:1]) + '***@' + domain


def evaluate(ov, moment=None, office_error=None):
    """ov: gdrive_backup.overview(c). Devuelve el estado global, el de cada destino y las incidencias (sin duplicados)."""
    moment = moment or bk.now()
    issues = []
    link = ov.get('link') or {}
    drive = ov.get('last_drive')
    local = ov.get('last_local')
    attempt = ov.get('last_attempt') or {}
    restore = ov.get('last_restore')

    # Google Drive
    d_age = age_hours(drive, moment)
    if not link and not drive:
        d_state, d_text = 'off', 'Sin conectar'
    elif link.get('status') == 'vencida':
        d_state, d_text = 'err', 'Conexión vencida'
        issues.append(('partial', 'drive_link', 'La conexión con Google Drive venció: hay que volver a conectarla.'))
    elif not drive:
        d_state, d_text = 'err', 'Sin respaldo verificado'
        issues.append(('partial', 'drive_none', 'Google Drive no tiene todavía un respaldo verificado.'))
    elif d_age > bk.LATE_HOURS:
        d_state, d_text = 'warn', 'Atrasado'
        issues.append(('partial' if d_age > 72 else 'attention', 'drive_late', 'El último respaldo verificado en Google Drive tiene %d horas.' % round(d_age)))
    else:
        d_state, d_text = 'ok', 'Vigente y verificado'
    if attempt.get('status') == 'error' and attempt.get('id') != (drive or {}).get('id'):
        issues.append(('attention', 'drive_failed', 'Falló el último intento en Google Drive: ' + (attempt.get('error') or 'sin detalle')[:160]))
    if attempt.get('status') == 'incompleto':
        issues.append(('attention', 'drive_incomplete', 'El último respaldo no es completo: ' + (attempt.get('error') or 'falta una parte')[:160]))

    # Copia local de la oficina
    l_age = age_hours(local, moment)
    if not local:
        l_state, l_text = 'off', 'Sin copias registradas'
        issues.append(('partial', 'local_none', 'No consta ninguna copia local verificada de la oficina.'))
    elif l_age > LOCAL_PARTIAL_DAYS * 24:
        l_state, l_text = 'err', 'Desactualizada (%d días)' % (round(l_age) // 24)
        issues.append(('partial', 'local_stale', 'La copia local de la oficina no se actualiza desde el %s (%d días). Revisa el equipo de la oficina.'
                       % (str(local.get('finished_at', ''))[:10], round(l_age) // 24)))
    elif l_age > LOCAL_LATE_HOURS:
        l_state, l_text = 'warn', 'Atrasada'
        issues.append(('attention', 'local_late', 'La copia local de la oficina tiene %d horas.' % round(l_age)))
    else:
        l_state, l_text = 'ok', 'Vigente y verificada'
    if office_error and (not local or (office_error.get('at') or '') > (local.get('finished_at') or '')):
        issues.append(('attention', 'local_error', 'El equipo de la oficina informó un error el %s: %s' % (str(office_error.get('at', ''))[:16].replace('T', ' '), str(office_error.get('error', ''))[:160])))

    # Restauración de prueba (recuperación comprobada)
    r_age = age_hours(restore, moment) if restore and restore.get('status') == 'correcto' else None
    if r_age is None or r_age > RESTORE_LATE_DAYS * 24:
        issues.append(('attention', 'restore_pending', 'No hay una restauración de prueba correcta en los últimos %d días.' % RESTORE_LATE_DAYS))

    # Estado global
    current = [age for age in (d_age if d_state == 'ok' else None, l_age if l_state == 'ok' else None) if age is not None]
    any_good = drive or local
    if not any_good and not link:
        state = 'unknown'
    elif not current and not ((d_age is not None and d_age <= 72) or (l_age is not None and l_age <= 72)):
        state = 'critical'
        issues.insert(0, ('critical', 'no_current', 'No existe un respaldo recuperable vigente en ningún destino.'))
    else:
        worst = min((RANK[level] for level, _, _ in issues), default=RANK['protected'])
        state = {v: k for k, v in RANK.items()}[worst]
    seen, unique = set(), []
    for level, key, text in issues:
        if key not in seen:
            seen.add(key)
            unique.append({'level': level, 'key': key, 'text': text})
    label, meaning = STATES[state]
    return {'state': state, 'label': label, 'meaning': meaning, 'issues': unique,
            'destinations': {'gdrive': {'state': d_state, 'text': d_text, 'age_hours': d_age},
                             'equipo': {'state': l_state, 'text': l_text, 'age_hours': l_age}},
            'verification': {'restore_age_hours': r_age, 'state': 'ok' if r_age is not None and r_age <= RESTORE_LATE_DAYS * 24 else 'warn'},
            'available': sum(1 for s in (d_state, l_state) if s == 'ok'), 'checked_at': bk.stamp(moment)}
