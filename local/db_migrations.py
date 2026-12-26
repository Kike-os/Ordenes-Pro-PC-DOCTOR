"""Migraciones pendientes de la base central, aplicadas por administración desde Sistema (1.5.317).

En producción Vercel no ejecuta `migrate()`. Este módulo permite aplicar desde el propio servidor (que ya tiene las credenciales de la
base) SOLO migraciones aditivas: cada sentencia debe ser `CREATE TABLE IF NOT EXISTS` o `CREATE [UNIQUE] INDEX IF NOT EXISTS`, o un
trigger que únicamente BLOQUEA cambios (`SELECT RAISE(ABORT,…)`) en una tabla creada por la misma migración. Cualquier
otra (ALTER, UPDATE, DELETE, DROP, INSERT…) se rechaza y debe aplicarse a mano con respaldo. Antes de aplicar se exige un respaldo
correcto y verificado de las últimas 24 horas; se cuentan las filas de todas las tablas antes y después, y ninguna puede perder filas.
Cada migración va en su propia transacción con su registro en `migrations`: si falla, no queda a medias. Todo queda en la auditoría."""
import re
from datetime import datetime, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parent
BACKUP_HOURS = 24
ALLOWED = re.compile(r'^CREATE\s+(?:TABLE|(?:UNIQUE\s+)?INDEX)\s+IF\s+NOT\s+EXISTS\s+[A-Za-z_][A-Za-z0-9_]*\b', re.I | re.S)
TABLE = re.compile(r'^CREATE\s+TABLE\s+IF\s+NOT\s+EXISTS\s+([A-Za-z_][A-Za-z0-9_]*)\b', re.I)
# Protección: antes de modificar o borrar, abortar con un texto fijo. Sin otras sentencias, subconsultas ni funciones: no puede escribir datos.
GUARD = re.compile(r"^CREATE\s+TRIGGER\s+IF\s+NOT\s+EXISTS\s+[A-Za-z_][A-Za-z0-9_]*\s+BEFORE\s+(?:DELETE|UPDATE(?:\s+OF\s+[A-Za-z0-9_, ]+?)?)\s+ON\s+([A-Za-z_][A-Za-z0-9_]*)"
                   r"(?:\s+WHEN\s+((?:'[^']*'|[A-Za-z0-9_.,()<>=! ])+?))?\s+BEGIN\s+SELECT\s+RAISE\s*\(\s*ABORT\s*,\s*'[^']*'\s*\)$", re.I)
NAME = re.compile(r'^\d{3}_[a-z0-9_]+\.sql$')
# Tablas que el propio sistema vacía mientras funciona (caducidades): pueden perder filas sin que la migración tenga que ver.
VOLATILE = {'sessions', 'attempts', 'login_attempt_events', 'order_checks', 'reset_tokens', 'wa_identity_state', 'trusted_devices', 'second_step_challenges'}


class MigrationError(Exception):
    def __init__(self, message, status=400):
        super().__init__(message)
        self.status = status


def _statements(sql):
    """Sentencias sin comentarios, separadas por «;» fuera de comillas. None si el texto no se puede leer de forma segura.
    El resultado depende solo del texto: se memoriza por contenido (las 149+ migraciones se analizaban en cada consulta de la campana,
    1–3 s por consulta). Devuelve una copia para que nadie altere la memoria."""
    cached = _statements_cached(sql)
    return None if cached is None else list(cached)


@__import__('functools').lru_cache(maxsize=1024)
def _statements_cached(sql):
    parts = _statements_raw(sql)
    return None if parts is None else tuple(parts)


def _statements_raw(sql):
    out, cur, quote, i = [], [], '', 0
    while i < len(sql):
        ch = sql[i]
        if quote:
            cur.append(ch)
            if ch == quote:
                if i + 1 < len(sql) and sql[i + 1] == quote:  # comilla escapada ('')
                    cur.append(sql[i + 1])
                    i += 1
                else:
                    quote = ''
        elif ch in ("'", '"'):
            quote = ch
            cur.append(ch)
        elif sql.startswith('--', i):
            j = sql.find('\n', i)
            i = len(sql) if j < 0 else j
            continue
        elif sql.startswith('/*', i):
            j = sql.find('*/', i + 2)
            if j < 0:
                return None
            i = j + 2
            continue
        elif ch == ';':
            out.append(''.join(cur).strip())
            cur = []
        else:
            cur.append(ch)
        i += 1
    if quote:
        return None
    out.append(''.join(cur).strip())
    return [part for part in out if part]


# ---- ADI SQL Intelligence 3.0 · clasificación por riesgo real -------------------------------------------------------------------------
# bajo: solo crea objetos nuevos (tablas, índices, vistas) o protecciones que únicamente RECHAZAN escrituras en una tabla creada por la
#   misma migración, con condiciones de solo lectura. No puede cambiar ni borrar datos existentes: se aplica sola (modo automático).
# medio: cambia la estructura existente sin borrar (ADD COLUMN, triggers sobre tablas existentes, datos iniciales en tablas no financieras,
#   CREATE sin IF NOT EXISTS): requiere aprobación de administración, simulación y respaldo.
# alto: escribe datos financieros o modifica comportamiento con triggers que escriben, o quita índices/vistas/triggers: aprobación expresa.
# crítico: borra o renombra (DROP TABLE, DELETE, DROP/RENAME COLUMN), PRAGMA, ATTACH, VACUUM, transacciones propias: nunca desde la
#   aplicación; procedimiento manual con respaldo.
RISK_ORDER = ('bajo', 'medio', 'alto', 'critico')
RISK_LABELS = {'bajo': 'Bajo', 'medio': 'Medio', 'alto': 'Alto', 'critico': 'Crítico'}
FINANCIAL = {'payment_refund_requests', 'cash_sessions', 'cash_movements', 'cash_session_closings', 'cash_counts', 'cash_adjustments', 'cash_session_reopenings', 'cash_settings',
             'advances', 'advance_refunds', 'credit_notes', 'credit_note_items', 'invoices', 'invoice_items', 'invoice_payments', 'invoice_sequences',
             'order_payments', 'payment_commitments', 'bank_transfers', 'bank_accounts', 'card_vouchers', 'financial_rates', 'financial_movements',
             'proformas', 'quotes', 'license_sales'}
WRITES = re.compile(r'\b(INSERT|UPDATE|DELETE|REPLACE|DROP|ALTER|CREATE|ATTACH|DETACH|PRAGMA|VACUUM|REINDEX|load_extension)\b', re.I)
TRIGGER = re.compile(r"^CREATE\s+TRIGGER\s+(IF\s+NOT\s+EXISTS\s+)?([A-Za-z_][A-Za-z0-9_]*)\s+(BEFORE|AFTER|INSTEAD\s+OF)\s+(INSERT|DELETE|UPDATE(?:\s+OF\s+[A-Za-z0-9_, ]+?)?)"
                     r"\s+ON\s+([A-Za-z_][A-Za-z0-9_]*)(?:\s+FOR\s+EACH\s+ROW)?(?:\s+WHEN\s+(.+?))?\s+BEGIN\s+(.*)\s+END$", re.I | re.S)
RAISE_ONLY = re.compile(r"^SELECT\s+RAISE\s*\(\s*(ABORT|FAIL)\s*,\s*'(?:[^']|'')*'\s*\)$", re.I)
VIEW = re.compile(r'^CREATE\s+(?:TEMP(?:ORARY)?\s+)?VIEW\s+(IF\s+NOT\s+EXISTS\s+)?([A-Za-z_][A-Za-z0-9_]*)\s+AS\s+(SELECT\b.*)$', re.I | re.S)
ADD_COLUMN = re.compile(r'^ALTER\s+TABLE\s+([A-Za-z_][A-Za-z0-9_]*)\s+ADD\s+(?:COLUMN\s+)?([A-Za-z_][A-Za-z0-9_]*)\b(.*)$', re.I | re.S)
INSERT = re.compile(r'^INSERT\s+(?:OR\s+(IGNORE|REPLACE|ABORT|FAIL|ROLLBACK)\s+)?INTO\s+([A-Za-z_][A-Za-z0-9_]*)\b', re.I)
UPDATE = re.compile(r'^UPDATE\s+(?:OR\s+\w+\s+)?([A-Za-z_][A-Za-z0-9_]*)\b', re.I)
DROP_SOFT = re.compile(r'^DROP\s+(INDEX|VIEW|TRIGGER)\s+(?:IF\s+EXISTS\s+)?([A-Za-z_][A-Za-z0-9_]*)', re.I)


def _strip_strings(text):
    return re.sub(r"'(?:[^']|'')*'", "''", text or '')


def _grouped(parts):
    """Une las sentencias internas de cada CREATE TRIGGER … BEGIN …; …; END (el separador «;» las había partido)."""
    out, i = [], 0
    while i < len(parts):
        stmt = parts[i]
        if re.match(r'^CREATE\s+(?:TEMP(?:ORARY)?\s+)?TRIGGER\b', stmt, re.I):
            body = [stmt]
            while body[-1].upper() != 'END' and not re.search(r'\bEND$', body[-1], re.I) and i + 1 < len(parts):
                i += 1
                body.append(parts[i])
            out.append(' ; '.join(body) if body[-1].upper() != 'END' else ' ; '.join(body[:-1]) + ' ; END')
        else:
            out.append(stmt)
        i += 1
    return out


def _statement_risk(stmt, created):
    """(riesgo, motivo) de una sentencia. «created» = tablas creadas antes en la misma migración."""
    flat = ' '.join(stmt.split())
    words = ' '.join(flat.split()[:3])
    table = TABLE.match(flat)
    if table:
        created.add(table[1].lower())
        return 'bajo', 'crea la tabla %s si no existe' % table[1]
    if ALLOWED.match(flat):
        return 'bajo', 'crea un índice si no existe'
    if re.match(r'^CREATE\s+(?:TABLE|(?:UNIQUE\s+)?INDEX)\b', flat, re.I):
        return 'medio', '«%s…» sin IF NOT EXISTS: falla si el objeto ya existe' % words
    view = VIEW.match(flat)
    if view:
        if WRITES.search(_strip_strings(view[3])):
            return 'critico', 'la vista %s contiene instrucciones que no son de lectura' % view[2]
        return ('bajo', 'crea la vista de solo lectura %s' % view[2]) if view[1] else ('medio', 'vista %s sin IF NOT EXISTS' % view[2])
    trig = TRIGGER.match(' '.join(stmt.replace(' ; ', '; ').split()))
    if re.match(r'^CREATE\s+(?:TEMP(?:ORARY)?\s+)?TRIGGER\b', flat, re.I):
        if not trig:
            return 'critico', 'trigger incompleto o con una forma que no se puede analizar con seguridad'
        exists, name, when, event, target, cond, body = trig[1], trig[2], trig[3].upper(), trig[4].upper(), trig[5].lower(), trig[6] or '', trig[7]
        actions = _statements(body) or []  # «;» dentro de un texto entre comillas no separa acciones
        reads_only = not WRITES.search(_strip_strings(cond))
        if all(RAISE_ONLY.match(' '.join(a.split())) for a in actions) and actions and when == 'BEFORE' and reads_only:
            if not exists:
                return 'medio', 'trigger %s sin IF NOT EXISTS' % name
            if target in created:
                return 'bajo', 'protección %s: solo rechaza %s inválidos en la tabla nueva %s (condición de solo lectura)' % (name, event.split()[0].lower(), target)
            return 'medio', 'protección %s sobre la tabla existente %s: puede bloquear operaciones actuales' % (name, target)
        if any(WRITES.search(_strip_strings(a)) for a in actions) or not reads_only:
            return 'alto', 'el trigger %s escribe datos o contiene instrucciones que no son de lectura' % name
        return 'medio', 'trigger %s (%s %s) con acciones distintas de rechazar' % (name, when.lower(), event.split()[0].lower())
    add = ADD_COLUMN.match(flat)
    if add:
        tail = add[3].upper()
        if 'PRIMARY KEY' in tail or 'UNIQUE' in tail:
            return 'critico', 'ADD COLUMN %s.%s con PRIMARY KEY o UNIQUE no es compatible con SQLite' % (add[1], add[2])
        return ('alto' if add[1].lower() in FINANCIAL else 'medio'), 'agrega la columna %s.%s (no borra datos)' % (add[1], add[2])
    ins = INSERT.match(flat)
    if ins:
        target = ins[2].lower()
        if target in created and (ins[1] or '').upper() in ('', 'IGNORE'):
            return 'bajo', 'datos iniciales en la tabla nueva %s' % ins[2]
        if (ins[1] or '').upper() == 'REPLACE':
            return 'alto', 'INSERT OR REPLACE en %s puede sustituir filas existentes' % ins[2]
        return ('alto' if target in FINANCIAL else 'medio'), 'inserta filas en la tabla existente %s' % ins[2]
    upd = UPDATE.match(flat)
    if upd:
        if not re.search(r'\bWHERE\b', _strip_strings(flat), re.I):
            return 'critico', 'UPDATE sin WHERE en %s: cambia todas las filas' % upd[1]
        return ('alto' if upd[1].lower() in FINANCIAL else 'medio'), 'actualiza filas de %s' % upd[1]
    drop = DROP_SOFT.match(flat)
    if drop:
        return 'alto', 'quita %s %s' % (drop[1].lower(), drop[2])
    return 'critico', 'contiene «%s…»: puede borrar, renombrar o alterar datos o el motor (DROP TABLE, DELETE, RENAME, PRAGMA, ATTACH…)' % words


def classify(path):
    """ADI SQL Intelligence: riesgo de la migración = el mayor de sus sentencias, con el detalle de cada una."""
    if not NAME.fullmatch(path.name):
        return {'risk': 'critico', 'reason': 'Nombre de archivo no reconocido.', 'statements': [], 'financial': False}
    parts = _statements(path.read_text(encoding='utf-8'))
    if not parts:
        return {'risk': 'critico', 'reason': 'No se pudo leer la migración de forma segura.' if parts is None else 'La migración está vacía.', 'statements': [], 'financial': False}
    created, items = set(), []
    for stmt in _grouped(parts):
        risk, why = _statement_risk(stmt, created)
        items.append({'risk': risk, 'reason': why, 'sql': ' '.join(stmt.split())[:160]})
    worst = max(items, key=lambda x: RISK_ORDER.index(x['risk']))
    touched = {t.lower() for t in re.findall(r'\b(?:ON|INTO|UPDATE|TABLE|FROM)\s+([A-Za-z_][A-Za-z0-9_]*)', ' '.join(i['sql'] for i in items), re.I)}
    guards = sum(1 for i in items if i['reason'].startswith('protección'))
    if worst['risk'] == 'bajo':
        reason = '%d sentencia(s): solo crea tablas o índices nuevos%s.' % (len(items) - guards, (' y %d protección(es) contra cambios' % guards) if guards else '')
    else:
        reason = worst['reason'][:1].upper() + worst['reason'][1:] + '.'
    return {'risk': worst['risk'], 'reason': reason, 'statements': items, 'financial': bool(touched & FINANCIAL)}


def check(path):
    """(es_aditiva, motivo): aditiva = riesgo bajo según ADI SQL Intelligence (se aplica sola o desde Sistema sin más trámite)."""
    info = classify(path)
    if info['risk'] == 'bajo':
        return True, info['reason']
    return False, info['reason'] + (' Requiere aprobación de administración.' if info['risk'] in ('medio', 'alto') else ' Debe aplicarse a mano con respaldo.')


def pending(c):
    files = sorted(p for p in (ROOT / 'migrations').glob('*.sql'))
    applied = {row[0] for row in c.execute('SELECT name FROM migrations')}
    out = []
    for p in files:
        if p.name in applied:
            continue
        ok, why = check(p)
        out.append({'name': p.name, 'additive': ok, 'reason': why})
    return out, len(files), len(applied)


def _backup(c, now):
    import backups as bk
    good = bk.last_good(c)
    if not good or not good.get('finished_at'):
        return None, 'No hay ningún respaldo correcto y verificado.'
    try:
        moment = datetime.fromisoformat(good['finished_at'])
    except ValueError:
        return None, 'No se pudo leer la fecha del último respaldo verificado.'
    if moment.tzinfo is None or now.tzinfo is None:
        moment, ref = moment.replace(tzinfo=None), now.replace(tzinfo=None)
    else:
        ref = now
    info = {'finished_at': good['finished_at'], 'destination': good.get('destination', ''), 'file': good.get('file', '')}
    if ref - moment > timedelta(hours=BACKUP_HOURS):
        return info, 'El último respaldo verificado tiene más de %d horas.' % BACKUP_HOURS
    return info, ''


def status(c, now):
    items, total, applied = pending(c)
    backup, problem = _backup(c, now)
    applicable = []
    for item in items:  # en orden: se detiene en la primera que no sea aditiva
        if not item['additive']:
            break
        applicable.append(item['name'])
    return {'pending': items, 'total': total, 'applied': applied, 'applicable': applicable, 'backup': backup, 'backup_problem': problem,
            'backup_hours': BACKUP_HOURS, 'ready': bool(applicable) and not problem}


INTERNAL = ('sqlite_', 'libsql_', '_litestream', '_cf_', '_turso')


def _counts(c):
    """Filas por tabla. Excluye las tablas internas del motor o del proveedor (Turso/libSQL) y cuenta por grupos; si un grupo falla,
    cuenta tabla por tabla y omite solo la que no se pueda leer (queda en «unreadable»)."""
    import sqlite3
    tables = [row[0] for row in c.execute("SELECT name FROM sqlite_master WHERE type='table' ORDER BY name")
              if re.fullmatch(r'[A-Za-z_][A-Za-z0-9_]*', row[0]) and not row[0].lower().startswith(INTERNAL)]
    out, unreadable = {}, []
    for start in range(0, len(tables), 25):
        group = tables[start:start + 25]
        try:
            out.update({row[0]: int(row[1]) for row in c.execute(' UNION ALL '.join("SELECT '%s',COUNT(*) FROM \"%s\"" % (t, t) for t in group))})
        except sqlite3.Error:
            for t in group:
                try:
                    out[t] = int(c.execute('SELECT COUNT(*) FROM "%s"' % t).fetchone()[0])
                except sqlite3.Error:
                    unreadable.append(t)
    out['__unreadable__'] = unreadable
    return out


def apply(c, user, now, confirm):
    if not user or user['role'] != 'administrador':
        raise MigrationError('Solo administración aplica migraciones.', 403)
    if str(confirm or '').strip().upper() != 'APLICAR':
        raise MigrationError('Escribe APLICAR para confirmar.')
    info = status(c, now)
    if info['backup_problem']:
        raise MigrationError(info['backup_problem'] + ' Crea primero un respaldo completo en Configuración → Respaldos y vuelve a intentarlo.', 409)
    if not info['applicable']:
        blocked = next((i for i in info['pending'] if not i['additive']), None)
        raise MigrationError(('No hay migraciones aplicables desde aquí. ' + blocked['name'] + ': ' + blocked['reason']) if blocked else 'No hay migraciones pendientes.', 409)
    info_user = {k: user[k] for k in user.keys()} if hasattr(user, 'keys') else {}
    owner = str(info_user.get('username') or info_user.get('name') or 'administración')
    return apply_names(c, info['applicable'], owner, now)


def apply_names(c, names, owner, now, risks=('bajo',)):
    """Núcleo único (panel, aprobación supervisada y motor automático): bloqueo distribuido, una transacción por migración con su
    registro, verificación posterior de la estructura, libro de migraciones y recuento de filas antes y después. Se detiene en la primera
    que falle o no quede verificada. «risks»: niveles de ADI SQL Intelligence permitidos en esta ejecución (se re-evalúa justo antes)."""
    import sqlite3
    import time
    import db_guardian as guard
    import versioning
    c.commit()  # libera la transacción de la petición: el recuento y las migraciones no retienen la base
    before = _counts(c)  # antes del bloqueo: la fila del bloqueo no cuenta como dato perdido
    if not guard.acquire(c, str(owner), now):
        held = guard.lock_info(c) or {}
        raise MigrationError('Ya hay una aplicación de migraciones en curso (%s, desde %s). Espera a que termine; no se ejecuta dos veces.' % (held.get('owner', '—'), held.get('at', '—')), 409)
    timings = {}
    try:
        done, verified = [], []
        version = versioning.load()['releases'][0]['version']
        for name in names:
            path = ROOT / 'migrations' / name
            if classify(path)['risk'] not in risks:  # se vuelve a comprobar justo antes de aplicar
                break
            if c.execute('SELECT 1 FROM migrations WHERE name=?', (name,)).fetchone():
                continue
            started = time.monotonic()
            try:
                c.executescript('BEGIN IMMEDIATE;\n' + path.read_text(encoding='utf-8') + "\nINSERT INTO migrations VALUES ('" + name.replace("'", "''") + "');\nCOMMIT;")
            except sqlite3.Error as error:
                try:
                    c.rollback()  # SQLite local deja abierta la transacción del script fallido: se descarta entera (Turso ya la descarta)
                except sqlite3.Error:
                    pass
                # Otra instancia pudo registrarla en el mismo instante: se comprueba antes de informar un fallo (nunca se repite a ciegas).
                if c.execute('SELECT 1 FROM migrations WHERE name=?', (name,)).fetchone():
                    continue
                # La transacción se descarta entera: la migración no queda a medias. Se informa el motivo real (sin datos ni credenciales).
                detail = re.sub(r'\s+', ' ', str(error))[:220]
                failure = MigrationError('La base de datos no aceptó ' + name + ' (' + type(error).__name__ + ': ' + detail + '). No se aplicó nada de esa migración.'
                                         + (' Antes se aplicaron: ' + ', '.join(done) + '.' if done else ''), 502)
                failure.migration, failure.done = name, list(done)
                raise failure from None
            ms = round((time.monotonic() - started) * 1000)
            timings[name] = ms
            # Verificación posterior: cada tabla, columna e índice declarado debe existir.
            item = next(i for i in guard.migrations(c)['items'] if i['name'] == name)
            good = item['state'] == 'verificada'
            if good:
                verified.append(name)
            try:
                c.execute('INSERT INTO migration_ledger(name,checksum,applied_at,duration_ms,result,version,executor,verified) VALUES (?,?,?,?,?,?,?,?)',
                          (name, guard.checksum(path), now.isoformat(timespec='seconds'), ms, 'aplicada y verificada' if good else 'aplicada · verificación: ' + item['state'],
                           version, str(owner)[:80], 1 if good else 0))
                c.commit()
            except sqlite3.Error:
                c.rollback()  # sin libro (migración 122 aún no aplicada): la migración ya quedó registrada en `migrations`
            done.append(name)
            if not good:
                break
    finally:
        guard.release(c)
    after = _counts(c)
    skipped = sorted(set(before.pop('__unreadable__', [])) | set(after.pop('__unreadable__', [])))
    lost = [t for t, n in before.items() if t not in VOLATILE and (t not in after or after[t] < n)]
    return {'applied': done, 'verified': verified, 'lost': lost, 'unreadable': skipped, 'tables_before': len(before), 'tables_after': len(after),
            'timings': timings, 'status': status(c, now)}
