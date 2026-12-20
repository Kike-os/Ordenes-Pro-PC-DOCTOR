"""Base remota libSQL/Turso por HTTP (protocolo Hrana) con la interfaz de sqlite3 que usa la aplicación.

Se activa solo cuando TURSO_DATABASE_URL está definido; sin esa variable la aplicación sigue usando
el archivo SQLite local. El dialecto SQL, las migraciones y los triggers no cambian.
"""
import base64
import http.client
import json
import os
import random
import re
import sqlite3
import threading
import time
from urllib.parse import urlsplit

TIMEOUT = 20
CHUNK = 100
# Segundos que una conexión HTTP puede quedar inactiva antes de reutilizarla. El servicio remoto cierra las conexiones keep-alive
# inactivas (en producción falló tras 7 y 12 s esperando al servidor de correo): pasado este plazo se abre una conexión nueva antes
# de enviar. Es seguro también dentro de una transacción, porque el «baton» identifica el flujo, no la conexión TCP.
IDLE_REUSE = 3.0
# Lecturas sueltas y primer envío de una transacción (no pueden duplicar una escritura): hasta tres intentos, con una pausa breve y
# conexión nueva en cada reintento, dentro de un plazo total menor que el límite de 30 s de la función en Vercel. Cada intento espera
# como mucho RETRY_TIMEOUT sin respuesta: una conexión medio cerrada no consume todo el plazo (INC-20261026-001 y 002).
RETRY_DEADLINE = 22.0
RETRY_TIMEOUT = 8.0
RETRY_PAUSES = (0.3, 1.0)
_pool = threading.local()
# Caché de consultas al catálogo (sqlite_master / pragma_table_info). Muchos módulos comprueban «¿existe la tabla X?» en cada
# petición y en Turso cada comprobación lee todo sqlite_master (~950 filas) y se factura como lecturas: en diciembre de 2026 eran más
# del 70 % de las filas leídas del mes. El esquema solo cambia con migraciones, así que el resultado se reutiliza durante
# SCHEMA_TTL segundos. Cualquier CREATE/DROP/ALTER o executescript de este proceso vacía la caché al instante; el plazo cubre
# migraciones aplicadas desde otra instancia. Dentro de una transacción no se usa ni se llena (podría revertirse).
SCHEMA_TTL = 300.0
_SCHEMA_SQL = re.compile(r'\b(sqlite_master|sqlite_schema|pragma_table_info|pragma_index_list)\b', re.I)
_DDL_HEADS = ('CREATE', 'DROP', 'ALTER')
_schema_cache = {}
_schema_lock = threading.Lock()


def clear_schema_cache():
    with _schema_lock:
        _schema_cache.clear()


def _schema_key(host, sql, head, parameters):
    if not head.startswith(('SELECT', 'WITH')) or not _SCHEMA_SQL.search(sql):
        return None
    try:
        return (host, sql, tuple(parameters) if not isinstance(parameters, dict) else tuple(sorted(parameters.items())))
    except TypeError:
        return None


def configured():
    return bool(os.getenv('TURSO_DATABASE_URL', '').strip())


def connect():
    return Connection(os.environ['TURSO_DATABASE_URL'].strip(), os.getenv('TURSO_AUTH_TOKEN', '').strip())


class Row:
    """Fila con acceso por posición o por nombre, como sqlite3.Row (el primer nombre repetido gana)."""
    __slots__ = ('_names', '_index', '_values')

    def __init__(self, names, index, values):
        self._names, self._index, self._values = names, index, values

    def keys(self):
        return list(self._names)

    def __getitem__(self, key):
        if isinstance(key, str):
            try:
                return self._values[self._index[key.lower()]]
            except KeyError:
                raise IndexError('No item with that key') from None
        return self._values[key]

    def __iter__(self):
        return iter(self._values)

    def __len__(self):
        return len(self._values)

    def __eq__(self, other):
        return isinstance(other, Row) and self._names == other._names and self._values == other._values

    def __hash__(self):
        return hash((self._names, self._values))

    def __repr__(self):
        return f'<Row {dict(zip(self._names, self._values))!r}>'


class Cursor:
    def __init__(self, result=None):
        result = result or {}
        names = tuple(col['name'] for col in result.get('cols', ()))
        index = {}
        for position, name in enumerate(names):
            index.setdefault(name.lower(), position)
        self.description = tuple((name, None, None, None, None, None, None) for name in names) or None
        self._rows = [Row(names, index, tuple(_decode(value) for value in row)) for row in result.get('rows', ())]
        self._next = 0
        self.rowcount = -1 if names else result.get('affected_row_count', -1)
        rowid = result.get('last_insert_rowid')
        self.lastrowid = int(rowid) if rowid is not None else None

    def fetchone(self):
        if self._next >= len(self._rows):
            return None
        self._next += 1
        return self._rows[self._next - 1]

    def fetchall(self):
        rows, self._next = self._rows[self._next:], len(self._rows)
        return rows

    def __iter__(self):
        return self

    def __next__(self):
        row = self.fetchone()
        if row is None:
            raise StopIteration
        return row


class Connection:
    """Reproduce las transacciones implícitas de sqlite3: BEGIN antes de escribir y commit() explícito.

    Las lecturas fuera de transacción no conservan estado en el servidor. Una transacción ocupa un
    flujo Hrana hasta commit/rollback; cerrar ese flujo sin confirmar descarta los cambios.
    """

    def __init__(self, url, token):
        parts = urlsplit(url)
        self._secure = parts.scheme not in ('http', 'ws')
        self._host = parts.netloc
        self._token = token
        self._baton = None
        self.in_transaction = False

    def execute(self, sql, parameters=()):
        head = sql.lstrip()[:20].upper()
        if head.startswith('PRAGMA FOREIGN_KEYS'):
            return Cursor()  # Se aplica al abrir cada transacción; el servidor ya lo activa por defecto.
        if head.startswith(_DDL_HEADS):
            clear_schema_cache()
            self._ddl = True
        key = None if self.in_transaction else _schema_key(self._host, sql, head, parameters)
        if key is not None:
            with _schema_lock:
                hit = _schema_cache.get(key)
            if hit and time.monotonic() - hit[0] < SCHEMA_TTL:
                return Cursor(hit[1])
        statement = _statement(sql, parameters)
        if key is not None:
            result = self._send([{'type': 'execute', 'stmt': statement}, {'type': 'close'}])[0]
            with _schema_lock:
                _schema_cache[key] = (time.monotonic(), result)
            return Cursor(result)
        if self.in_transaction:
            cursor = Cursor(self._send([{'type': 'execute', 'stmt': statement}])[0])
            if head.startswith(('COMMIT', 'ROLLBACK', 'END')):
                self._release()
            return cursor
        if head.startswith('BEGIN'):
            self._begin(sql)
            return Cursor()
        if head.startswith(('INSERT', 'UPDATE', 'DELETE', 'REPLACE')):
            return Cursor(self._begin('BEGIN', statement))
        return Cursor(self._send([{'type': 'execute', 'stmt': statement}, {'type': 'close'}])[0])

    def executemany(self, sql, rows):
        rows = list(rows)
        if rows and not self.in_transaction:
            self._begin('BEGIN')
        cursor = Cursor()
        for start in range(0, len(rows), CHUNK):
            for result in self._send([{'type': 'execute', 'stmt': _statement(sql, row)} for row in rows[start:start + CHUNK]]):
                cursor = Cursor(result)
        return cursor

    def executescript(self, script):
        clear_schema_cache()
        if self.in_transaction:
            self.commit()
        # Cerrar el flujo descarta cualquier transacción que el script haya dejado abierta al fallar.
        try:
            self._send([{'type': 'sequence', 'sql': script}, {'type': 'close'}])
        finally:
            clear_schema_cache()
        return Cursor()

    def commit(self):
        self._finish('COMMIT')

    def rollback(self):
        self._finish('ROLLBACK')

    def close(self):
        if self._baton:
            try:
                self._send([{'type': 'close'}])
            except sqlite3.Error:
                pass
        self._release()

    def __enter__(self):
        return self

    def __exit__(self, kind, error, trace):
        try:
            if kind is None:
                self.commit()
            else:
                self.close()
        finally:
            self._release()
        return False

    def _begin(self, begin, statement=None):
        steps = [{'stmt': {'sql': 'PRAGMA foreign_keys=ON'}}, {'stmt': {'sql': begin}}]
        if statement:
            steps.append({'condition': {'type': 'ok', 'step': 1}, 'stmt': statement})
        # El flujo queda abierto desde el envío: si falla la sentencia, la transacción sigue pendiente de rollback.
        # El primer envío de una transacción nueva (todavía sin baton) sí puede repetirse si la conexión estaba cortada: nada se confirma
        # sin COMMIT y un flujo huérfano se descarta en el servidor. Las peticiones posteriores de la transacción nunca se repiten.
        fresh = self._baton is None
        self.in_transaction = True
        try:
            result = self._send([{'type': 'batch', 'batch': {'steps': steps}}], retry=fresh)[0]
            errors = [error for error in result['step_errors'][:2] if error]
        except sqlite3.Error:
            self.close()
            raise
        if errors:
            self.close()
            raise _error(errors[0])
        if statement and result['step_errors'][2]:
            raise _error(result['step_errors'][2])
        return result['step_results'][-1] if statement else None

    def _finish(self, sql):
        if not self.in_transaction:
            return
        try:
            self._send([{'type': 'execute', 'stmt': {'sql': sql}}, {'type': 'close'}])
        finally:
            self._release()

    def _release(self):
        self._baton = None
        self.in_transaction = False
        if getattr(self, '_ddl', False):  # una transacción con DDL terminó: lo leído mientras tanto puede estar desfasado
            self._ddl = False
            clear_schema_cache()

    def _send(self, requests, retry=None):
        body = {'requests': requests}
        if self._baton:
            body['baton'] = self._baton
        if retry is None:
            retry = not self._baton and not self.in_transaction
        try:
            payload = _post(self._secure, self._host, self._token, body, retry=retry)
        except sqlite3.OperationalError as error:
            # Sin respuesta dentro de una transacción: el servidor la descarta. La conexión queda libre (sin baton) y el error indica
            # qué operación falló (verbo y tabla, sin valores) para poder diagnosticarlo.
            error.operation = _operation(requests)
            if self._baton:
                self._release()
            raise
        self._baton = payload.get('baton')
        if payload.get('base_url'):
            parts = urlsplit(payload['base_url'])
            self._secure, self._host = parts.scheme != 'http', parts.netloc
        results = []
        for item in payload['results']:
            if item['type'] != 'ok':
                error = _error(item['error'])
                # Turso descartó la transacción porque su flujo quedó inactivo: la conexión se libera para que la siguiente operación
                # empiece limpia (si no, cada sentencia posterior seguiría fallando con el flujo caducado).
                if re.search(r'idle for too long|stream (?:not found|expired)|STREAM_EXPIRED', str(item['error']), re.I):
                    error.operation = _operation(requests)
                    self._release()
                raise error
            response = item['response']
            if response['type'] != 'close':
                results.append(response.get('result'))
        return results


def backup(connection, path):
    """Copia el esquema y los datos remotos a un archivo SQLite local antes de migrar."""
    target = sqlite3.connect(path)
    try:
        connection.execute('BEGIN')
        objects = connection.execute("SELECT type,name,sql FROM sqlite_master WHERE sql IS NOT NULL AND name NOT LIKE 'sqlite_%' ORDER BY rowid").fetchall()
        tables = [item for item in objects if item['type'] == 'table']
        for table in tables:
            target.execute(table['sql'])
        for name in [table['name'] for table in tables] + ['sqlite_sequence']:
            quoted = '"' + name.replace('"', '""') + '"'
            if name == 'sqlite_sequence' and not connection.execute("SELECT 1 FROM sqlite_master WHERE name='sqlite_sequence'").fetchone():
                continue
            rows = [tuple(row) for row in connection.execute('SELECT * FROM ' + quoted)]
            if rows:
                target.executemany('INSERT INTO ' + quoted + ' VALUES (' + ','.join('?' for _ in rows[0]) + ')', rows)
        for item in objects:
            if item['type'] != 'table':
                target.execute(item['sql'])
        target.commit()
    finally:
        target.close()
        connection.rollback()


def _statement(sql, parameters):
    statement = {'sql': sql}
    if isinstance(parameters, dict):
        statement['named_args'] = [{'name': name, 'value': _encode(value)} for name, value in parameters.items()]
    elif parameters:
        statement['args'] = [_encode(value) for value in parameters]
    return statement


def _encode(value):
    if value is None:
        return {'type': 'null'}
    if isinstance(value, (bool, int)):
        return {'type': 'integer', 'value': str(int(value))}
    if isinstance(value, float):
        return {'type': 'float', 'value': value}
    if isinstance(value, str):
        return {'type': 'text', 'value': value}
    if isinstance(value, (bytes, bytearray, memoryview)):
        return {'type': 'blob', 'base64': base64.b64encode(bytes(value)).decode('ascii')}
    raise sqlite3.ProgrammingError(f'Tipo de parámetro no admitido: {type(value).__name__}')


def _decode(value):
    kind = value['type']
    if kind == 'null':
        return None
    if kind == 'integer':
        return int(value['value'])
    if kind == 'blob':
        data = value['base64']
        return base64.b64decode(data + '=' * (-len(data) % 4))
    return value['value']


def _error(error):
    message = error.get('message', 'Error de base de datos').removeprefix('SQLite error: ')
    kind = sqlite3.IntegrityError if str(error.get('code', '')).startswith('SQLITE_CONSTRAINT') else sqlite3.OperationalError
    return kind(message)


def _operation(requests):
    """Resumen de la sentencia de una petición para los registros: verbo y tabla, nunca valores ni parámetros."""
    for request in requests:
        sql = (request.get('stmt') or {}).get('sql') or request.get('sql') or ''
        steps = (request.get('batch') or {}).get('steps') or []
        if steps:
            sql = next((step['stmt']['sql'] for step in steps if not re.match(r'\s*(PRAGMA|BEGIN)', step['stmt']['sql'], re.I)), steps[-1]['stmt']['sql'])
        found = re.match(r'\s*(INSERT(?:\s+OR\s+\w+)?\s+INTO|UPDATE|DELETE\s+FROM|SELECT|REPLACE\s+INTO|COMMIT|ROLLBACK|BEGIN\w*)\s*("?[\w]+"?)?', sql, re.I)
        if found:
            verb = re.sub(r'\s+', ' ', found[1].upper())
            table = (found[2] or '').strip('"') if not verb.startswith(('SELECT', 'COMMIT', 'ROLLBACK', 'BEGIN')) else ''
            if verb == 'SELECT':
                source = re.search(r'\bFROM\s+("?\w+"?)', sql, re.I)
                table = source[1].strip('"') if source else ''
            return (verb + ' ' + table).strip()
        if request.get('type') == 'close':
            return 'CLOSE'
    return ''


def _post(secure, host, token, body, retry):
    connections = _pool.__dict__.setdefault('connections', {})
    used = _pool.__dict__.setdefault('used', {})
    headers = {'Content-Type': 'application/json'}
    if token:
        headers['Authorization'] = 'Bearer ' + token
    data = json.dumps(body).encode('utf-8')
    key = (secure, host)
    started = time.monotonic()
    attempts = 1 + len(RETRY_PAUSES) if retry else 1
    for attempt in range(1, attempts + 1):
        left = RETRY_DEADLINE - (time.monotonic() - started)
        connection = connections.get(key)
        # Inactividad medida con los dos relojes: si la función estuvo congelada entre peticiones, el reloj monotónico puede no avanzar
        # y una conexión que el servidor ya cerró parecería recién usada.
        last = used.get(key, (0.0, 0.0))
        if connection is not None and max(time.monotonic() - last[0], time.time() - last[1]) > IDLE_REUSE:
            # Inactiva demasiado tiempo: el servidor pudo cerrarla. Se abre otra antes de enviar (no es un reintento).
            connection.close()
            connections.pop(key, None)
            connection = None
        if connection is None:
            kind = http.client.HTTPSConnection if secure else http.client.HTTPConnection
            connection = connections[key] = kind(host, timeout=TIMEOUT)
        # Las peticiones que no se repiten conservan el plazo completo; las que sí, un plazo por intento para que quepa el reintento.
        limit = min(RETRY_TIMEOUT, max(left, 1.0)) if retry else TIMEOUT
        connection.timeout = limit
        if connection.sock is not None:
            connection.sock.settimeout(limit)
        last_try = attempt == attempts
        try:
            connection.request('POST', '/v2/pipeline', body=data, headers=headers)
            response = connection.getresponse()
            raw = response.read()
        except (OSError, http.client.HTTPException) as error:
            connection.close()
            connections.pop(key, None)
            # Solo se reintenta lo que no puede duplicar una escritura: lecturas sueltas y el primer envío de una transacción.
            if not last_try and _pause(attempt, started):
                continue
            raise sqlite3.OperationalError('No se pudo contactar la base de datos remota.') from error
        used[key] = (time.monotonic(), time.time())
        if response.status in (502, 503, 504) and not last_try and _pause(attempt, started):
            continue
        if response.status != 200:
            raise sqlite3.OperationalError(f'La base de datos remota respondió HTTP {response.status}.')
        return json.loads(raw)


def _pause(attempt, started):
    """Pausa antes del reintento `attempt`+1. False si ya no queda plazo para otro intento útil (se informa el error)."""
    pause = RETRY_PAUSES[attempt - 1] * (0.75 + random.random() / 2)  # jitter: instancias distintas no reintentan a la vez
    if RETRY_DEADLINE - (time.monotonic() - started) - pause < 2.0:
        return False
    time.sleep(pause)
    return True
