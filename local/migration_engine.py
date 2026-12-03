"""ADI Database Guardian 5.0 · Enterprise Autonomous Migration & Recovery Engine (v1.23.0).

Reutiliza lo existente sin duplicarlo:
  · db_migrations: análisis SQL (ADI SQL Intelligence), núcleo único de aplicación (bloqueo, transacción por migración, registro,
    verificación de estructura, libro y recuento de filas) y requisito de respaldo verificado.
  · db_guardian: bloqueo distribuido con caducidad, manifiesto de checksums, estado del esquema, integridad e incidencias/avisos.
  · backups / gdrive_backup: respaldos verificados.
Este módulo agrega la orquestación autónoma: cola con riesgo, versión autorizada y checksum, simulación aislada, protección financiera,
modos administrativos, historial de ejecuciones, límite de reintentos, recuperación tras interrupciones e informe técnico.

Cuándo se ejecuta sola: en las tareas programadas que ya existen (respaldo diario de las 02:00 de Ecuador y sus reintentos, y las dos
verificaciones de estabilidad). Vercel no ejecuta nada en la base al desplegar y el proyecto no tiene integración continua; nunca se ejecuta
desde solicitudes HTTP comunes ni en paralelo (bloqueo distribuido). Nada de esto envía datos fuera ni emite comprobantes."""
import json
import re
import sqlite3
import time
from datetime import datetime

import db_migrations as dbm

# Versionado centralizado de los componentes (se muestra en el panel y en el informe).
COMPONENTS = (
    ('ADI Auto Migration', '5.0', 'Detección, cola y aplicación autónoma en las tareas programadas'),
    ('ADI SQL Intelligence', '3.0', 'Riesgo por sentencia: bajo, medio, alto o crítico'),
    ('ADI Backup Guardian', '4.0', 'Respaldo correcto y verificado de las últimas 24 horas antes de aplicar'),
    ('ADI Auto Recovery', '3.0', 'Transacción por migración, cola detenida ante fallos, reintentos limitados y recuperación supervisada'),
    ('ADI Schema Guardian', '3.0', 'Estructura declarada frente a la real, duplicadas y modificadas'),
    ('ADI Financial Guardian', '2.0', 'Conteos y totales financieros idénticos antes y después'),
    ('ADI Integrity Engine', '4.0', 'quick_check, claves foráneas y tablas críticas'),
    ('ADI Migration Sandbox', '3.0', 'Simulación en una base aislada en memoria, solo con la estructura (sin datos)'),
    ('ADI Release Sync', '3.0', 'Solo migraciones del manifiesto publicado con su checksum'),
    ('ADI Audit Intelligence', '3.0', 'Historial de ejecuciones, cambios de modo y auditoría'),
)
MODES = {'automatico': 'Automático inteligente', 'supervisado': 'Supervisado', 'mantenimiento': 'Mantenimiento'}
DEFAULT_MODE = 'automatico'
MODE_KEY, MODE_LOG_KEY, RUNS_KEY, FAIL_KEY = 'migration_engine_mode', 'migration_engine_mode_log', 'migration_engine_runs', 'migration_engine_failures'
RUNS_KEEP, MODE_LOG_KEEP = 40, 40
MAX_AUTO_ATTEMPTS = 3          # tras 3 fallos de la misma migración, el motor deja de reintentarla sola (recuperación supervisada)
RUNNING_STALE_SECONDS = 600    # una ejecución «en curso» más antigua se marca interrumpida (las migraciones son transaccionales)
# Tablas y columnas de importe que el Financial Guardian compara antes y después (solo cantidades y sumas: ningún dato personal).
FINANCIAL_SUMS = (
    ('cash_sessions', None), ('cash_movements', 'amount_cents'), ('cash_session_closings', 'counted_cash_cents'), ('cash_adjustments', 'amount_cents'),
    ('advances', 'amount_cents'), ('advance_refunds', 'amount_cents'), ('credit_notes', 'total_cents'), ('invoices', 'total_cents'),
    ('invoice_payments', 'amount_cents'), ('invoice_sequences', None), ('order_payments', 'amount_cents'), ('payment_commitments', None),
    ('bank_transfers', 'amount_cents'), ('card_vouchers', 'amount_cents'), ('proformas', None), ('license_sales', None),
)


class EngineError(Exception):
    def __init__(self, message, status=400):
        super().__init__(message)
        self.status = status


def _get(c, key, default):
    import db_guardian
    return db_guardian._get(c, key, default)


def _set(c, key, value):
    import db_guardian
    db_guardian._set(c, key, value)


def _stamp(now):
    return now.isoformat(timespec='seconds')


def _human(value):
    try:
        return datetime.fromisoformat(value).strftime('%d/%m/%Y %H:%M')
    except (TypeError, ValueError):
        return str(value or '—')


# ---- Modos administrativos (ADI Audit Intelligence) --------------------------------------------------------------------------------

def mode(c):
    data = _get(c, MODE_KEY, {})
    key = data.get('mode') if data.get('mode') in MODES else DEFAULT_MODE
    return {'mode': key, 'label': MODES[key], 'by': data.get('by', ''), 'at': data.get('at', ''), 'reason': data.get('reason', '')}


def set_mode(c, user, data, now):
    if not user or user['role'] != 'administrador':
        raise EngineError('Solo administración cambia el modo del motor de migraciones.', 403)
    new = str(data.get('mode', ''))
    if new not in MODES:
        raise EngineError('Modo no válido.')
    reason = re.sub(r'\s+', ' ', str(data.get('reason', '') or '')).strip()
    if not 10 <= len(reason) <= 300:
        raise EngineError('Indica el motivo del cambio (10 caracteres como mínimo).')
    before = mode(c)
    if before['mode'] == new:
        return before
    record = {'mode': new, 'by': user['name'], 'at': _stamp(now), 'reason': reason}
    _set(c, MODE_KEY, record)
    log = _get(c, MODE_LOG_KEY, [])
    log.insert(0, dict(record, before=before['mode']))
    _set(c, MODE_LOG_KEY, log[:MODE_LOG_KEEP])
    return mode(c)


# ---- Cola con riesgo, versión autorizada y checksum (SQL Intelligence + Release Sync + Schema Guardian) -----------------------------

def queue(c):
    import db_guardian as guard
    known = guard.manifest()
    fails = _get(c, FAIL_KEY, {})
    items, total, applied = dbm.pending(c)
    out = []
    for item in items:
        path = dbm.ROOT / 'migrations' / item['name']
        info = dbm.classify(path)
        authorized = known.get(item['name']) == guard.checksum(path)
        attempts = int(fails.get(item['name'], {}).get('count', 0))
        blockers = []
        if not authorized:
            blockers.append('No figura en el manifiesto publicado con este checksum: no procede de una versión autorizada.')
        if info['risk'] == 'critico':
            blockers.append('Riesgo crítico: procedimiento manual con respaldo; nunca se aplica desde la aplicación.')
        if attempts >= MAX_AUTO_ATTEMPTS:
            blockers.append('Falló %d veces: el motor ya no la reintenta solo (recuperación supervisada).' % attempts)
        out.append({'name': item['name'], 'risk': info['risk'], 'risk_label': dbm.RISK_LABELS[info['risk']], 'reason': info['reason'],
                    'financial': info['financial'], 'statements': info['statements'], 'authorized': authorized, 'attempts': attempts,
                    'last_error': fails.get(item['name'], {}).get('error', ''), 'blockers': blockers,
                    'auto': info['risk'] == 'bajo' and not blockers, 'supervised': info['risk'] in ('medio', 'alto') and not blockers})
    return {'items': out, 'total': total, 'applied': applied}


def _automatic_names(items):
    """Prefijo de la cola que el motor puede aplicar solo: en orden, se detiene en la primera que no sea de riesgo bajo (dependencias)."""
    names = []
    for item in items:
        if not item['auto']:
            break
        names.append(item['name'])
    return names


# ---- ADI Migration Sandbox 3.0 -------------------------------------------------------------------------------------------------------

def sandbox(c, names):
    """Simula las migraciones en una base aislada EN MEMORIA que solo tiene la estructura actual (sin filas: ningún dato de clientes sale de
    la base ni se copia). Detecta errores de sintaxis, dependencias ausentes, objetos duplicados y columnas inexistentes antes de tocar la base
    real. No prueba los datos: eso lo cubren el recuento de filas y el Financial Guardian."""
    began = time.monotonic()
    mem = sqlite3.connect(':memory:')
    replayed, skipped = 0, []
    try:
        rows = c.execute("SELECT type,name,sql FROM sqlite_master WHERE sql IS NOT NULL AND name NOT LIKE 'sqlite_%' AND name NOT LIKE 'libsql_%' "
                         "AND name NOT LIKE '_litestream%' AND name NOT LIKE '_cf_%' ORDER BY CASE type WHEN 'table' THEN 0 WHEN 'index' THEN 1 WHEN 'view' THEN 2 ELSE 3 END").fetchall()
        for kind, name, sql in rows:
            try:
                mem.execute(sql)
                replayed += 1
            except sqlite3.Error:
                skipped.append(name)  # objetos propios del proveedor o virtuales que el motor local no reproduce
        if c.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='migrations'").fetchone() is None:
            mem.execute('CREATE TABLE IF NOT EXISTS migrations(name TEXT PRIMARY KEY)')
        results = []
        for name in names:
            started = time.monotonic()
            try:
                mem.executescript('BEGIN;\n' + (dbm.ROOT / 'migrations' / name).read_text(encoding='utf-8') + '\nCOMMIT;')
                results.append({'name': name, 'ok': True, 'error': '', 'ms': round((time.monotonic() - started) * 1000)})
            except sqlite3.Error as error:
                try:
                    mem.rollback()
                except sqlite3.Error:
                    pass
                results.append({'name': name, 'ok': False, 'error': (type(error).__name__ + ': ' + re.sub(r'\s+', ' ', str(error)))[:220],
                                'ms': round((time.monotonic() - started) * 1000)})
                break  # las siguientes dependen de esta
    finally:
        mem.close()
    return {'ok': bool(results) and all(r['ok'] for r in results) and len(results) == len(names), 'results': results, 'objects': replayed,
            'skipped': skipped[:20], 'ms': round((time.monotonic() - began) * 1000)}


# ---- ADI Financial Guardian 2.0 ------------------------------------------------------------------------------------------------------

def financial_snapshot(c):
    """Conteo y suma de importes de las tablas financieras presentes (solo cantidades)."""
    tables = {r[0] for r in c.execute("SELECT name FROM sqlite_master WHERE type='table'")}
    out = {}
    for table, column in FINANCIAL_SUMS:
        if table not in tables:
            continue
        cols = {r[1] for r in c.execute('PRAGMA table_info("%s")' % table)}
        if column and column in cols:
            row = c.execute('SELECT COUNT(*),COALESCE(SUM("%s"),0) FROM "%s"' % (column, table)).fetchone()
            out[table] = {'count': int(row[0]), 'sum': int(row[1])}
        else:
            out[table] = {'count': int(c.execute('SELECT COUNT(*) FROM "%s"' % table).fetchone()[0]), 'sum': None}
    return out


def financial_compare(before, after):
    """Diferencias: una migración nunca debe cambiar filas ni importes financieros existentes (las tablas nuevas no cuentan)."""
    changes = []
    for table, b in before.items():
        a = after.get(table)
        if a is None:
            changes.append('%s ya no existe' % table)
        elif a['count'] != b['count'] or a['sum'] != b['sum']:
            changes.append('%s: %d → %d filas%s' % (table, b['count'], a['count'], (' · importes %s → %s' % (b['sum'], a['sum'])) if a['sum'] != b['sum'] else ''))
    return changes


# ---- Historial de ejecuciones y recuperación -----------------------------------------------------------------------------------------

def runs(c):
    return _get(c, RUNS_KEY, [])


QUIET = ('suspendida', 'pendiente_aprobacion', 'requiere_aprobacion', 'sin_respaldo', 'omitida')


def _save_run(c, record):
    items = [r for r in runs(c) if r.get('id') != record['id']]
    # La misma situación repetida en cada tarea programada (esperando aprobación, sin respaldo…) no llena el historial: se actualiza.
    if items and record.get('result') in QUIET and items[0].get('result') == record['result'] and items[0].get('pending') == record.get('pending') \
            and items[0].get('trigger') == record.get('trigger'):
        record = dict(record, id=items[0]['id'], repeats=int(items[0].get('repeats', 1)) + 1, first_at=items[0].get('first_at', items[0].get('started_at')))
        items = items[1:]
    items.insert(0, record)
    _set(c, RUNS_KEY, items[:RUNS_KEEP])
    c.commit()


def _recover_interrupted(c, now):
    """Una ejecución que quedó «en curso» (reinicio de la instancia, tiempo agotado) se marca interrumpida. Las migraciones son
    transaccionales: no quedan a medias; el Schema Guardian lo confirma con la estructura real."""
    items, changed = runs(c), False
    for r in items:
        if r.get('result') == 'en_curso' and time.time() - float(r.get('epoch', 0)) > RUNNING_STALE_SECONDS:
            r.update(result='interrumpida', finished_at=_stamp(now), detail='La ejecución no terminó (reinicio o tiempo agotado). Ninguna migración queda a '
                     'medias: cada una es una transacción. Se retoma en la siguiente ejecución.')
            changed = True
    if changed:
        _set(c, RUNS_KEY, items)
        c.commit()


def _fail(c, name, error, now):
    fails = _get(c, FAIL_KEY, {})
    entry = fails.get(name, {'count': 0})
    entry.update(count=int(entry.get('count', 0)) + 1, error=str(error)[:300], at=_stamp(now))
    fails[name] = entry
    _set(c, FAIL_KEY, fails)
    return entry['count']


def reset_failures(c, user, name, now):
    """Recuperación supervisada: administración revisa el error y permite que el motor vuelva a intentarlo."""
    if not user or user['role'] != 'administrador':
        raise EngineError('Solo administración habilita un nuevo intento.', 403)
    fails = _get(c, FAIL_KEY, {})
    if name not in fails:
        raise EngineError('Esa migración no tiene fallos registrados.', 404)
    fails.pop(name)
    _set(c, FAIL_KEY, fails)
    return True


# ---- Ejecución (ADI Auto Migration 5.0) ----------------------------------------------------------------------------------------------

def run(c, now, trigger, user=None, names=None, risks=('bajo',)):
    """Una ejecución completa. trigger: 'programada', 'manual' (panel) o 'supervisada' (aprobación de una migración de riesgo medio/alto).
    Devuelve el registro guardado en el historial. Nunca lanza por un fallo de migración: lo registra, detiene la cola y avisa."""
    import db_guardian as guard
    import versioning
    _recover_interrupted(c, now)
    current = mode(c)
    q = queue(c)
    version = versioning.load()['releases'][0]['version']
    record = {'id': now.strftime('%Y%m%d%H%M%S') + '-%03d' % (int(time.time() * 1000) % 1000), 'trigger': trigger, 'mode': current['mode'],
              'started_at': _stamp(now), 'epoch': time.time(), 'version': version, 'executor': (user['name'] if user else 'Tarea programada del servidor'),
              'pending': [i['name'] for i in q['items']], 'applied': [], 'verified': [], 'steps': [], 'result': 'en_curso', 'detail': '', 'duration_ms': 0}
    began = time.monotonic()

    def step(name, ok, detail):
        record['steps'].append({'step': name, 'ok': ok, 'detail': detail, 'at_ms': round((time.monotonic() - began) * 1000)})

    def finish(result, detail):
        record.update(result=result, detail=detail, finished_at=_stamp(now), duration_ms=round((time.monotonic() - began) * 1000))
        record.pop('epoch', None)
        _save_run(c, record)
        return record

    if not q['items']:
        return {'result': 'sin_pendientes', 'detail': 'No hay migraciones pendientes.', 'pending': [], 'applied': []}  # no llena el historial
    if trigger == 'programada' and current['mode'] == 'mantenimiento':
        return finish('suspendida', 'Modo mantenimiento: no se aplican migraciones nuevas hasta que administración lo cambie.')
    if trigger == 'programada' and current['mode'] == 'supervisado':
        return finish('pendiente_aprobacion', 'Modo supervisado: %d migración(es) esperan la aprobación de administración en Sistema.' % len(q['items']))
    if names is None:
        names = _automatic_names(q['items'])
        if not names:
            first = q['items'][0]
            why = first['blockers'][0] if first['blockers'] else ('Riesgo %s: requiere aprobación de administración.' % first['risk_label'].lower())
            step('Clasificación de riesgo (SQL Intelligence)', False, first['name'] + ': ' + why)
            return finish('requiere_aprobacion', first['name'] + ': ' + why)
    step('Clasificación de riesgo (SQL Intelligence)', True, ', '.join('%s (%s)' % (i['name'], i['risk_label']) for i in q['items'] if i['name'] in names))
    # Release Sync + Schema Guardian: manifiesto publicado, sin duplicadas ni modificadas, esquema coherente.
    mig = guard.migrations(c)
    if mig['problems']:
        first = mig['problems'][0]
        step('Esquema y versión autorizada (Schema Guardian · Release Sync)', False, first['name'] + ': ' + first['problems'][0]['detail'])
        guard.incident(c, 'MIG-AUTO', 'Motor de migraciones detenido: ' + first['name'] + ' · ' + first['problems'][0]['detail'], now, status='intervencion')
        return finish('bloqueada', 'Esquema inconsistente: ' + first['name'] + '. Requiere revisión de administración.')
    step('Esquema y versión autorizada (Schema Guardian · Release Sync)', True, 'Manifiesto de la versión %s y checksums correctos.' % version)
    # Backup Guardian: respaldo correcto y verificado reciente.
    backup, problem = dbm._backup(c, now)
    record['backup'] = backup
    if problem:
        step('Respaldo verificado (Backup Guardian)', False, problem)
        guard.incident(c, 'MIG-AUTO', 'Migraciones pendientes sin aplicar: ' + problem, now, status='activa')
        return finish('sin_respaldo', problem + ' El motor lo intentará de nuevo después del próximo respaldo.')
    step('Respaldo verificado (Backup Guardian)', True, 'Respaldo del %s (%s).' % (_human(backup['finished_at']), {'gdrive': 'Google Drive', 'equipo': 'copia de la oficina'}.get(backup.get('destination'), backup.get('destination') or 'destino registrado')))
    # Migration Sandbox.
    sim = sandbox(c, names)
    record['sandbox'] = sim
    if not sim['ok']:
        bad = next((r for r in sim['results'] if not r['ok']), {'name': names[0], 'error': 'sin resultado'})
        count = _fail(c, bad['name'], 'Simulación: ' + bad['error'], now)
        step('Simulación aislada (Migration Sandbox)', False, bad['name'] + ': ' + bad['error'])
        guard.incident(c, 'MIG-AUTO', 'La simulación de %s falló (%s). No se tocó la base real.' % (bad['name'], bad['error'][:160]), now,
                       status='intervencion' if count >= MAX_AUTO_ATTEMPTS else 'activa')
        return finish('fallida', 'La simulación de %s falló: no se aplicó nada en la base real.' % bad['name'])
    step('Simulación aislada (Migration Sandbox)', True, '%d migración(es) simuladas sobre %d objetos en %d ms.' % (len(names), sim['objects'], sim['ms']))
    # Aplicación (núcleo único) con Financial Guardian.
    fin_before = financial_snapshot(c)
    record['update'] = {'phase': 'aplicando', 'names': names}
    _save_run(c, dict(record, epoch=record.get('epoch', time.time())))
    try:
        result = dbm.apply_names(c, names, record['executor'], now, risks=risks)
    except dbm.MigrationError as error:
        failed = getattr(error, 'migration', names[0])
        record['applied'] = getattr(error, 'done', [])
        count = _fail(c, failed, str(error), now) if error.status != 409 else 0
        step('Aplicación transaccional', False, str(error))
        if error.status == 409:  # otra ejecución en curso: no es un fallo de la migración
            return finish('omitida', str(error))
        guard.incident(c, 'MIG-AUTO', str(error)[:300], now, status='intervencion' if count >= MAX_AUTO_ATTEMPTS else 'activa')
        return finish('fallida', str(error) + ' Cola detenida; respaldo conservado. %s' % (
            'Recuperación supervisada: revisa el error y habilita un nuevo intento.' if count >= MAX_AUTO_ATTEMPTS else 'Se reintentará en la próxima ejecución (intento %d de %d).' % (count, MAX_AUTO_ATTEMPTS)))
    record.update(applied=result['applied'], verified=result['verified'], timings=result.get('timings', {}), lost=result['lost'])
    step('Aplicación transaccional', bool(result['applied']), 'Aplicadas: ' + (', '.join(result['applied']) or 'ninguna'))
    # Integrity Engine + Financial Guardian posteriores.
    fin_after = financial_snapshot(c)
    changes = financial_compare(fin_before, fin_after)
    record['financial'] = {'tables': len(fin_before), 'changes': changes}
    integ = guard.integrity(c)
    record['integrity'] = {'ok': bool(integ.get('ok')), 'quick_check': integ.get('quick_check', ''), 'foreign_keys': integ.get('foreign_keys', ''),
                           'schema': [s['name'] for s in integ.get('schema', [])]}
    step('Integridad posterior (Integrity Engine)', bool(integ.get('ok')), 'quick_check: %s · claves foráneas: %s' % (integ.get('quick_check', '—'), integ.get('foreign_keys', '—')))
    step('Registros financieros (Financial Guardian)', not changes, 'Sin cambios en %d tablas financieras.' % len(fin_before) if not changes else '; '.join(changes))
    fails = _get(c, FAIL_KEY, {})
    for name in result['applied']:
        fails.pop(name, None)
    _set(c, FAIL_KEY, fails)
    if changes or result['lost']:
        guard.incident(c, 'MIG-FIN', 'Tras aplicar %s cambiaron datos existentes: %s' % (', '.join(result['applied']), '; '.join(changes + ['filas perdidas en ' + t for t in result['lost']])[:240]),
                       now, status='intervencion')
        return finish('revision', 'Migraciones aplicadas, pero cambiaron datos existentes: requiere revisión (no se restaura nada automáticamente).')
    if len(result['verified']) < len(names):
        guard.incident(c, 'MIG-AUTO', 'Aplicada sin verificación completa: ' + ', '.join(n for n in names if n not in result['verified']), now, status='intervencion')
        return finish('revision', 'Alguna migración no quedó verificada: la cola se detuvo para revisión.')
    guard.incident(c, 'MIG-AUTO', 'Migraciones aplicadas y verificadas.', now, status='resuelta', action='Aplicadas y verificadas: ' + ', '.join(result['applied']))
    rest = len(q['items']) - len(result['applied'])
    return finish('correcta', 'Aplicadas y verificadas: %s.%s' % (', '.join(result['applied']), (' Quedan %d que requieren aprobación.' % rest) if rest else ''))


def scheduled(c, now, origin):
    """Punto de entrada de las tareas programadas: barato si no hay pendientes (una consulta) y nunca rompe la tarea que lo llama."""
    try:
        items, _, _ = dbm.pending(c)
        if not items:
            return {'result': 'sin_pendientes'}
        record = run(c, now, 'programada')
        record['origin'] = origin
        print('migration-engine', origin, record.get('result'), ','.join(record.get('applied', [])) or '-', flush=True)
        return record
    except Exception as error:  # la tarea que lo llama (respaldo, estabilidad) debe terminar igual
        try:
            c.rollback()
        except Exception:
            pass
        print('migration-engine error', type(error).__name__, flush=True)
        return {'result': 'error', 'detail': type(error).__name__}


def confirmed(text, name):
    """Confirmación escrita tolerante a lo que agrega el copiar y pegar (comillas, acentos graves, espacios, mayúsculas) pero exigente con el
    contenido: «APLICAR» y el número de 3 cifras de ESTA migración (o su nombre completo)."""
    clean = re.sub(r'\s+', ' ', re.sub(r'[`\'"«»“”‘’]', ' ', str(text or ''))).strip().upper()
    return clean in ('APLICAR ' + name.upper(), 'APLICAR ' + name[:3], 'APLICAR ' + name.upper().rsplit('.', 1)[0])


def approve(c, user, data, now):
    """Aprobación supervisada de UNA migración de riesgo medio o alto: confirmación escrita con su nombre, simulación y respaldo."""
    if not user or user['role'] != 'administrador':
        raise EngineError('Solo administración aprueba migraciones.', 403)
    name = str(data.get('name', ''))
    q = queue(c)
    if not q['items']:
        raise EngineError('No hay migraciones pendientes.', 409)
    item = next((i for i in q['items'] if i['name'] == name), None)
    if not item:
        raise EngineError('Esa migración no está pendiente.', 404)
    if q['items'][0]['name'] != name:
        raise EngineError('Aplica antes las anteriores: %s va primero (el orden respeta las dependencias).' % q['items'][0]['name'], 409)
    if item['blockers']:
        raise EngineError(item['blockers'][0], 409)
    if not confirmed(data.get('confirm', ''), name):
        raise EngineError('Escribe APLICAR seguido del número de la migración (por ejemplo, APLICAR %s) para confirmar.' % name[:3])
    if current_running(c):
        raise EngineError('Hay una ejecución en curso: espera a que termine.', 409)
    return run(c, now, 'supervisada' if item['risk'] != 'bajo' else 'manual', user=user, names=[name], risks=(item['risk'],))


def run_now(c, user, data, now):
    """«Ejecutar ahora» desde el panel: mismas validaciones que la tarea programada (en cualquier modo salvo mantenimiento)."""
    if not user or user['role'] != 'administrador':
        raise EngineError('Solo administración ejecuta el motor de migraciones.', 403)
    if str(data.get('confirm', '')).strip().upper() != 'APLICAR':
        raise EngineError('Escribe APLICAR para confirmar.')
    if mode(c)['mode'] == 'mantenimiento':
        raise EngineError('El motor está en modo mantenimiento: cámbialo antes de ejecutar.', 409)
    if current_running(c):
        raise EngineError('Hay una ejecución en curso: espera a que termine.', 409)
    return run(c, now, 'manual', user=user)


def current_running(c):
    return next((r for r in runs(c) if r.get('result') == 'en_curso' and time.time() - float(r.get('epoch', 0)) <= RUNNING_STALE_SECONDS), None)


# ---- Estado para el panel e informe técnico ------------------------------------------------------------------------------------------

def overview(c, now):
    import db_guardian as guard
    _recover_interrupted(c, now)
    q = queue(c)
    backup, problem = dbm._backup(c, now)
    history = runs(c)
    lock = guard.lock_info(c)
    last = history[0] if history else None
    fails = _get(c, FAIL_KEY, {})
    return {'components': [{'name': n, 'version': v, 'role': r} for n, v, r in COMPONENTS], 'mode': mode(c), 'modes': MODES,
            'mode_log': _get(c, MODE_LOG_KEY, [])[:10], 'queue': q['items'], 'total': q['total'], 'applied': q['applied'],
            'automatic': _automatic_names(q['items']), 'backup': backup, 'backup_problem': problem, 'backup_hours': dbm.BACKUP_HOURS,
            'runs': history[:20], 'last_run': last, 'running': current_running(c), 'lock': lock, 'failures': fails,
            'max_attempts': MAX_AUTO_ATTEMPTS, 'schedule': ['02:00 · respaldo diario y aplicación', '04:00 y 07:00 · reintentos del respaldo',
                                                                 '01:00 y 17:00 · verificaciones de estabilidad'],
            'risk_labels': dbm.RISK_LABELS, 'checked_at': _stamp(now)}


def report(c, now):
    """Informe técnico descargable (texto): sin datos de clientes, credenciales ni tokens."""
    import db_guardian as guard
    import versioning
    o = overview(c, now)
    integ = guard.integrity(c)
    fin = financial_snapshot(c)
    lines = ['ÓRDENES PRO · PC-DOCTOR S.A.', 'Informe técnico · ADI Database Guardian 5.0', 'Generado: %s (hora de Ecuador)' % _stamp(now),
             'Versión instalada: %s' % versioning.load()['releases'][0]['version'], '', 'COMPONENTES']
    lines += ['  %s %s · %s' % (x['name'], x['version'], x['role']) for x in o['components']]
    lines += ['', 'MODO: %s%s' % (o['mode']['label'], (' · cambiado por %s el %s: %s' % (o['mode']['by'], o['mode']['at'], o['mode']['reason'])) if o['mode']['by'] else ' (predeterminado)'),
              '', 'MIGRACIONES: %d de %d registradas' % (o['applied'], o['total'])]
    if o['queue']:
        lines.append('Cola:')
        for i in o['queue']:
            lines.append('  %s · riesgo %s%s · %s%s' % (i['name'], i['risk_label'], ' · financiera' if i['financial'] else '', i['reason'],
                                                        (' · BLOQUEADA: ' + i['blockers'][0]) if i['blockers'] else (' · automática' if i['auto'] else ' · requiere aprobación')))
    else:
        lines.append('Cola: sin pendientes.')
    lines += ['', 'RESPALDO: ' + ('%s · %s' % (o['backup']['finished_at'], o['backup'].get('destination', '')) if o['backup'] else 'sin respaldo verificado') +
              ((' · ' + o['backup_problem']) if o['backup_problem'] else ''),
              '', 'INTEGRIDAD: quick_check %s · claves foráneas %s · esquema %s' % (integ.get('quick_check', '—'), integ.get('foreign_keys', '—'),
                                                                                    'correcto' if not integ.get('schema') else ', '.join(s['name'] for s in integ['schema'])),
              '', 'FINANCIAL GUARDIAN (conteos y sumas actuales; solo cantidades):']
    lines += ['  %s: %d filas%s' % (t, v['count'], (' · importe %d centavos' % v['sum']) if v['sum'] is not None else '') for t, v in fin.items()]
    lines += ['', 'EJECUCIONES (más recientes):']
    for r in o['runs'][:15]:
        lines.append('  %s · %s · %s · %s · %d ms · %s' % (r.get('started_at', ''), r.get('trigger', ''), r.get('result', ''), ', '.join(r.get('applied', [])) or '—',
                                                         r.get('duration_ms', 0), r.get('detail', '')[:160]))
    if not o['runs']:
        lines.append('  Sin ejecuciones registradas.')
    return '\n'.join(lines) + '\n'
