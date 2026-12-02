"""ADI AutoCare Pro 6.0 · Fases 6 y 7: guardianes de versiones, respaldos y seguridad.

Solo leen registros que el sistema ya guarda. No ejecutan respaldos, restauraciones, publicaciones ni retrocesos; no consultan GitHub ni
Vercel (no hay credenciales autorizadas para ello en el servidor) y no afirman «sin vulnerabilidades» ni «sin riesgos»: informan cifras
con su fuente y lo que no se puede comprobar. Horas en America/Guayaquil. Sin datos personales, claves ni tokens.
"""
import json
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent
GYE = timezone(timedelta(hours=-5))  # America/Guayaquil (sin horario de verano)
RESTORE_DAYS = 7
BACKUP_MAX_HOURS = 26


def _parse(value):
    try:
        moment = datetime.fromisoformat(str(value))
    except ValueError:
        return None
    return moment if moment.tzinfo else moment.replace(tzinfo=GYE)


def _local(value):
    moment = _parse(value)
    return moment.astimezone(GYE).isoformat(timespec='seconds') if moment else ''


def _aware(now):
    return now if now.tzinfo else now.replace(tzinfo=GYE)


def crons():
    try:
        return json.loads((ROOT.parent / 'vercel.json').read_text(encoding='utf-8')).get('crons', [])
    except (OSError, ValueError):
        return []


def next_run(schedule, now):
    """Próxima ejecución de una programación diaria «M H * * *» (UTC en Vercel), en hora de Guayaquil. Otras formas: ''."""
    parts = str(schedule).split()
    if len(parts) != 5 or parts[2:] != ['*', '*', '*'] or not (parts[0].isdigit() and parts[1].isdigit()):
        return ''
    utc = _aware(now).astimezone(timezone.utc)
    at = utc.replace(hour=int(parts[1]), minute=int(parts[0]), second=0, microsecond=0)
    if at <= utc:
        at += timedelta(days=1)
    return at.astimezone(GYE).isoformat(timespec='seconds')


def backup(c, now):
    """Backup Guardian: último respaldo correcto y verificado, antigüedad, próxima copia programada, fallos recientes y última prueba
    de restauración aislada. Una copia solo se declara recuperable con una restauración de prueba correcta en los últimos 7 días."""
    import backups
    now = _aware(now)
    items = backups.runs(c)
    done = [i for i in items if i.get('kind') == 'respaldo' and i.get('status') == 'correcto']
    restores = [i for i in items if i.get('kind') == 'restauracion' and i.get('status') == 'correcto']
    week = now - timedelta(days=7)
    failed = [i for i in items if i.get('status') not in ('correcto', 'en_curso') and (_parse(i.get('finished_at') or i.get('started_at')) or now) >= week]
    last = done[0] if done else None
    restore = restores[0] if restores else None
    cloud = None
    try:
        cloud = json.loads((c.execute("SELECT value FROM system_state WHERE key='cloud_backup'").fetchone() or ['null'])[0])
    except (ValueError, TypeError):
        cloud = None
    at = (last.get('finished_at') if last else '') or (cloud.get('at') if cloud and cloud.get('ok') else '')
    moment = _parse(at)
    age = round((now - moment).total_seconds() / 3600, 1) if moment else None
    restore_at = _parse(restore.get('finished_at')) if restore else None
    recent_restore = bool(restore_at and now - restore_at <= timedelta(days=RESTORE_DAYS))
    verified = bool(last and last.get('verified')) or bool(cloud and cloud.get('ok') and not last)
    schedules = [next_run(job.get('schedule'), now) for job in crons() if 'backup' in str(job.get('path', ''))]
    upcoming = min((s for s in schedules if s), default='')
    if not moment:
        state, label = 'error', 'Sin respaldo correcto registrado'
    elif age > BACKUP_MAX_HOURS or failed and not verified:
        state, label = 'warning', 'Respaldo atrasado o con fallos recientes'
    elif verified and recent_restore:
        state, label = 'ok', 'Respaldo verificado y restauración de prueba reciente'
    else:
        state, label = 'warning', 'Respaldo verificado; falta una restauración de prueba reciente para declararlo recuperable'
    return {'state': state, 'label': label, 'last_at': _local(at), 'age_hours': age, 'verified': verified,
            'destination': (last or {}).get('destination', 'central' if cloud else ''), 'size_mb': round(((last or cloud or {}).get('bytes') or 0) / 1048576, 1),
            'recoverable': verified and recent_restore, 'restore_at': _local(restore.get('finished_at')) if restore else '',
            'restore_days': RESTORE_DAYS, 'failed_7d': len(failed), 'next_at': upcoming, 'max_hours': BACKUP_MAX_HOURS}


def release(c, now, build=None):
    """Release Monitor: versión instalada, cambios preparados sin publicar, compilación desplegada y comparación con la versión pública."""
    import versioning
    try:
        registry = versioning.load()
    except versioning.RegistryError:
        return {'state': 'error', 'label': 'No se pudo leer el registro de versiones', 'installed': '', 'pending_changes': 0}
    top = registry['releases'][0] if registry.get('releases') else {}
    unreleased = registry.get('unreleased') or {}
    pending = sum(len(v) for v in unreleased.values()) if isinstance(unreleased, dict) else len(unreleased)
    try:
        public = json.loads((c.execute("SELECT value FROM system_state WHERE key='public_version_check'").fetchone() or ['{}'])[0]) or {}
    except (ValueError, TypeError):
        public = {}
    build = build or {}
    if public.get('state') == 'error':
        state, label = 'warning', 'No se pudo comparar con la versión pública'
    elif public.get('latest') and public.get('latest') != top.get('version') and public.get('state') != 'updated':
        state, label = 'warning', 'Hay una versión publicada distinta de la instalada'
    else:
        state, label = 'ok', 'Versión instalada registrada' + (' · cambios preparados sin publicar' if pending else '')
    return {'state': state, 'label': label, 'installed': top.get('version', ''), 'date': top.get('date', ''), 'authorized_by': top.get('authorized_by', ''),
            'summary': top.get('summary', ''), 'pending_changes': pending, 'commit': build.get('commit', ''), 'branch': build.get('branch', ''),
            'environment': build.get('environment', ''), 'public_latest': public.get('latest', ''), 'public_checked_at': _local(public.get('at', '')) if public.get('at') else '',
            'remote': 'GitHub y Vercel no se consultan desde el servidor: no hay credenciales autorizadas para ello. La publicación y los retrocesos requieren autorización administrativa.'}


def security(c, now):
    """Security Guardian: sesiones vigentes, cuentas de administración activas, intentos de acceso fallidos y bloqueos de las últimas
    24 horas, y alertas de Privacy Guard. No es un escáner de vulnerabilidades y no lo aparenta."""
    def safe(sql, args=()):
        try:
            return c.execute(sql, args).fetchone()[0]
        except Exception:
            return None
    epoch = int(time.time())
    day = epoch - 86400
    failed = safe("SELECT COUNT(*) FROM login_attempt_events WHERE result='failed' AND created_at>=?", (day,))
    limited = safe("SELECT COUNT(*) FROM login_attempt_events WHERE result='limited' AND created_at>=?", (day,))
    ips = safe("SELECT COUNT(DISTINCT ip_hash) FROM login_attempt_events WHERE result IN ('failed','limited') AND created_at>=?", (day,))
    data = {'sessions': safe('SELECT COUNT(*) FROM sessions WHERE expires>?', (epoch,)),
            'admins': safe("SELECT COUNT(*) FROM users WHERE role='administrador' AND active=1"),
            'failed_24h': failed, 'limited_24h': limited, 'sources_24h': ips,
            'privacy_alerts': safe("SELECT COUNT(*) FROM privacy_security_alerts WHERE status IN ('open','acknowledged')"),
            'scanner': 'No hay un escáner de vulnerabilidades configurado: este resumen no certifica la ausencia de vulnerabilidades.'}
    if not data['admins']:
        state, label = 'error', 'No hay una cuenta de administración activa'
    elif (limited or 0) > 0 or (failed or 0) >= 20 or data['privacy_alerts']:
        state, label = 'warning', 'Accesos bloqueados, intentos fallidos frecuentes o alertas de privacidad abiertas'
    else:
        state, label = 'ok', 'Sin indicios de accesos sospechosos en las últimas 24 horas'
    return dict(data, state=state, label=label)


def overview(c, now, build=None):
    return {'backup': backup(c, now), 'release': release(c, now, build), 'security': security(c, now), 'timezone': 'America/Guayaquil'}
