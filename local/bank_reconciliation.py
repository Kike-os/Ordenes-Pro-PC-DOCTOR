"""ADI Financial Management 5.0 · Fase 6: conciliación bancaria por importación de extractos (CSV).

No hay conexión con ningún banco ni se simula una: administración descarga el extracto desde la banca en línea y lo importa aquí.
El servidor vuelve a leer el archivo (nunca confía en filas armadas por el navegador), detecta las columnas y los formatos usados en
Ecuador (1.234,56 o 1,234.56; fechas dd/mm/aaaa o aaaa-mm-dd) y guarda cada línea sin poder modificarla después. Para cada abono
sugiere la transferencia o el depósito registrado con el mismo importe, en la misma cuenta y en fechas cercanas (la referencia sube la
confianza). Conciliar reutiliza la verificación existente (banking.transfer_action «conciliar» y cash.reconcile): no se duplica.
Una línea puede quedar «no identificada» o «ignorada» (p. ej., comisión bancaria) siempre con motivo. Nada mueve dinero."""
import csv
import hashlib
import io
import json
import re
from datetime import date, datetime, timedelta

MAX_BYTES = 1_500_000
MAX_LINES = 5000
DATE_WINDOW_DAYS = 5
STATUS = {'pendiente': 'Pendiente', 'conciliada': 'Conciliada', 'no_identificada': 'No identificada', 'ignorada': 'Ignorada'}
FIELDS = {'date': 'Fecha', 'description': 'Descripción', 'reference': 'Referencia', 'amount': 'Monto (con signo)', 'debit': 'Débito', 'credit': 'Crédito',
          'balance': 'Saldo'}
KEYWORDS = {
    'date': ('fecha', 'f. contable', 'fecha contable', 'fecha transaccion', 'fecha transacción', 'date'),
    'description': ('descripcion', 'descripción', 'concepto', 'detalle', 'transaccion', 'transacción', 'movimiento', 'description'),
    'reference': ('referencia', 'documento', 'nro', 'número', 'numero', 'comprobante', 'no. doc', 'reference'),
    'debit': ('debito', 'débito', 'debe', 'cargo', 'retiro', 'egreso', 'debit'),
    'credit': ('credito', 'crédito', 'haber', 'abono', 'deposito', 'depósito', 'ingreso', 'credit'),
    'balance': ('saldo', 'balance'),
    'amount': ('monto', 'valor', 'importe', 'amount'),
}


class ReconError(Exception):
    def __init__(self, message, status=400, fields=None):
        super().__init__(message)
        self.status = status
        self.fields = fields or {}


def ready(c):
    return bool(c.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='bank_statement_lines'").fetchone())


def _need(c):
    if not ready(c):
        raise ReconError('La conciliación bancaria se activa al aplicar la migración 144 (el motor de migraciones la aplica solo; también '
                         'puedes pulsar «Ejecutar ahora» en Sistema).', 503)


def _admin(user):
    if not user or user['role'] != 'administrador':
        raise ReconError('Solo administración concilia extractos bancarios.', 403)


# ---- Lectura del CSV -----------------------------------------------------------------------------------------------------------------

def _norm(text):
    text = str(text or '').strip().lower()
    for a, b in (('á', 'a'), ('é', 'e'), ('í', 'i'), ('ó', 'o'), ('ú', 'u')):
        text = text.replace(a, b)
    return re.sub(r'\s+', ' ', text)


def money(text):
    """Centavos de un importe escrito como en los extractos: 1.234,56 · 1,234.56 · -12.50 · (12,50) · $ 15. None si no es un importe."""
    t = str(text or '').strip().replace('$', '').replace('USD', '').replace(' ', '').replace(' ', '')
    if not t:
        return None
    negative = t.startswith('(') and t.endswith(')') or t.startswith('-') or t.endswith('-')
    t = t.strip('()-+')
    if not re.fullmatch(r'[0-9.,]+', t) or not re.search(r'\d', t):
        return None
    if ',' in t and '.' in t:
        decimal = ',' if t.rfind(',') > t.rfind('.') else '.'
    elif ',' in t:
        decimal = ',' if len(t) - t.rfind(',') - 1 in (1, 2) else ''
    elif '.' in t:
        decimal = '.' if len(t) - t.rfind('.') - 1 in (1, 2) or t.count('.') == 1 and len(t) - t.rfind('.') - 1 != 3 else ''
    else:
        decimal = ''
    if decimal:
        whole, frac = t.rsplit(decimal, 1)
        whole = re.sub(r'[.,]', '', whole) or '0'
        cents = int(whole) * 100 + int((frac + '0')[:2])
    else:
        cents = int(re.sub(r'[.,]', '', t)) * 100
    return -cents if negative else cents


def day(text):
    t = str(text or '').strip()[:10]
    for fmt in ('%d/%m/%Y', '%d-%m-%Y', '%Y-%m-%d', '%Y/%m/%d', '%d/%m/%y', '%d-%m-%y', '%d.%m.%Y'):
        try:
            return datetime.strptime(t, fmt).date()
        except ValueError:
            continue
    return None


def _decode(raw):
    if isinstance(raw, str):
        return raw
    for enc in ('utf-8-sig', 'cp1252', 'latin-1'):
        try:
            return raw.decode(enc)
        except UnicodeDecodeError:
            continue
    raise ReconError('No se pudo leer el archivo como texto.')


BINARY_MARKS = ('PK\x03\x04', '%PDF', '\xd0\xcf\x11\xe0', 'ÐÏ\x11à')


def _rows(text):
    head = text.lstrip('\ufeff\ufffd')[:8]
    if any(head.startswith(mark) for mark in BINARY_MARKS):
        raise ReconError('Ese archivo es un Excel o un PDF. Desde el banco o desde Excel guárdalo como CSV (separado por comas o punto y coma) y vuelve a subirlo.')
    if '\x00' in text:
        # Extractos en UTF-16 (algunos bancos) leídos como texto: cada carácter llega con un nulo intercalado. Se quitan los nulos;
        # si casi todo eran nulos o queda ilegible, se pide el CSV en lugar de adivinar.
        if text.count('\x00') < len(text) // 4:
            raise ReconError('El archivo contiene datos binarios y no se puede leer como CSV. Expórtalo de nuevo como CSV.')
        text = text.replace('\x00', '')
    text = text.lstrip('\ufeff\ufffe\ufffd')
    sample = text[:4000]
    delim = max((';', ',', '\t', '|'), key=lambda d: sample.count(d))
    try:
        return [row for row in csv.reader(io.StringIO(text), delimiter=delim) if any(cell.strip() for cell in row)], delim
    except csv.Error:
        raise ReconError('No se pudo leer el extracto como CSV: revisa que sea un archivo de texto separado por comas, punto y coma o tabulaciones '
                         '(sin celdas con saltos de línea abiertos ni textos de más de 128 KB).')


def detect(headers):
    """Columna de cada campo según el encabezado (la primera que coincida)."""
    mapping = {}
    names = [_norm(h) for h in headers]
    for field in ('date', 'description', 'reference', 'debit', 'credit', 'balance', 'amount'):
        for i, name in enumerate(names):
            if i in mapping.values():
                continue
            if any(name == k or name.startswith(k + ' ') or k in name.split() or (len(k) > 5 and k in name) for k in KEYWORDS[field]):
                mapping[field] = i
                break
    return mapping


def parse(raw, mapping=None):
    """Encabezado, columnas detectadas y líneas con fecha e importe válidos; las filas que no se pueden leer se informan, no se inventan."""
    if raw is None or (len(raw) if not isinstance(raw, str) else len(raw.encode('utf-8'))) > MAX_BYTES:
        raise ReconError('El archivo supera %d KB o está vacío.' % (MAX_BYTES // 1000))
    rows, delim = _rows(_decode(raw))
    if not rows:
        raise ReconError('El archivo no tiene filas.')
    header_at = 0
    for i, row in enumerate(rows[:20]):  # algunos bancos ponen el nombre de la cuenta antes del encabezado
        found = detect(row)
        if 'date' in found and ('amount' in found or 'credit' in found or 'debit' in found):
            header_at = i
            break
    headers = [h.strip() for h in rows[header_at]]
    auto = detect(headers)
    used = {k: int(v) for k, v in (mapping or {}).items() if k in FIELDS and str(v).lstrip('-').isdigit() and 0 <= int(v) < len(headers)} if mapping else auto
    if 'date' not in used or not ('amount' in used or 'credit' in used or 'debit' in used):
        raise ReconError('No se encontraron las columnas de fecha e importe. Elige qué columna corresponde a cada dato.', 400,
                         {'mapping': 'Columnas sin identificar.'})
    lines, skipped = [], []
    for n, row in enumerate(rows[header_at + 1:], header_at + 2):
        cell = lambda key: row[used[key]].strip() if key in used and used[key] < len(row) else ''
        when = day(cell('date'))
        if 'amount' in used:
            amount = money(cell('amount'))
        else:
            credit, debit = money(cell('credit')) or 0, money(cell('debit')) or 0
            amount = abs(credit) - abs(debit) if (cell('credit') or cell('debit')) else None
        if when is None or not amount:
            if any(c.strip() for c in row):
                skipped.append(n)
            continue
        lines.append({'line_no': n, 'posted_on': when.isoformat(), 'description': re.sub(r'\s+', ' ', cell('description'))[:200],
                      'reference': re.sub(r'\s+', ' ', cell('reference'))[:60], 'amount_cents': amount, 'balance_cents': money(cell('balance')) if 'balance' in used else None})
        if len(lines) > MAX_LINES:
            raise ReconError('El extracto tiene más de %d movimientos: impórtalo por períodos más cortos.' % MAX_LINES)
    if not lines:
        raise ReconError('No se encontraron movimientos con fecha e importe válidos.', 400, {'mapping': 'Revisa las columnas.'})
    return {'headers': headers, 'mapping': used, 'detected': auto, 'delimiter': delim, 'lines': lines, 'skipped': skipped[:50], 'skipped_count': len(skipped),
            'period_from': min(l['posted_on'] for l in lines), 'period_to': max(l['posted_on'] for l in lines),
            'credits_cents': sum(l['amount_cents'] for l in lines if l['amount_cents'] > 0), 'debits_cents': -sum(l['amount_cents'] for l in lines if l['amount_cents'] < 0)}


def _mapping_of(data):
    raw = data.get('mapping') or ''
    if isinstance(raw, str) and raw.strip():
        try:
            raw = json.loads(raw)
        except ValueError:
            raise ReconError('Columnas no válidas.')
    return raw if isinstance(raw, dict) and raw else None


def _account(c, data):
    import banking
    try:
        return banking.get(c, data.get('bank_account_id'), active=False)
    except banking.BankError:
        raise ReconError('Elige la cuenta bancaria del extracto.', 400, {'bank_account_id': 'Cuenta no disponible.'})


def preview(c, user, data):
    _admin(user)
    _need(c)
    account = _account(c, data)
    info = parse(data.get('content'), _mapping_of(data))
    sha = hashlib.sha256(str(data.get('content')).encode('utf-8')).hexdigest()
    dup = c.execute('SELECT code,imported_at FROM bank_statements WHERE bank_account_id=? AND file_sha256=?', (account['id'], sha)).fetchone()
    return dict(info, lines=info['lines'][:30], total_lines=len(info['lines']), fields=FIELDS, duplicate=dict(dup) if dup else None)


def import_statement(c, user, data, now):
    _admin(user)
    _need(c)
    import banking
    key = str(data.get('request_key', '') or '').strip()
    if key:
        if not re.fullmatch(r'[A-Za-z0-9-]{16,64}', key):
            raise ReconError('Solicitud no válida. Recarga la página.')
        same = c.execute('SELECT id,code FROM bank_statements WHERE request_key=?', (key,)).fetchone()
        if same:
            return {'id': same['id'], 'code': same['code'], 'repeated': True}
    account = _account(c, data)
    info = parse(data.get('content'), _mapping_of(data))
    sha = hashlib.sha256(str(data.get('content')).encode('utf-8')).hexdigest()
    dup = c.execute('SELECT code FROM bank_statements WHERE bank_account_id=? AND file_sha256=?', (account['id'], sha)).fetchone()
    if dup:
        raise ReconError('Este mismo archivo ya se importó en esta cuenta (%s).' % dup['code'], 409)
    sid, code = banking.next_code(c, 'bank_statements', 'EXT')
    name = re.sub(r'[^\w .()-]', '', str(data.get('file_name', '') or ''))[:120]
    c.execute('INSERT INTO bank_statements(id,code,bank_account_id,file_name,file_sha256,period_from,period_to,lines,credits_cents,debits_cents,mapping,imported_by,imported_at,request_key) '
              'VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?)', (sid, code, account['id'], name, sha, info['period_from'], info['period_to'], len(info['lines']), info['credits_cents'],
                                                       info['debits_cents'], json.dumps(info['mapping']), user['id'], now.isoformat(timespec='seconds'), key or None))
    for l in info['lines']:
        c.execute('INSERT INTO bank_statement_lines(statement_id,line_no,posted_on,description,reference,amount_cents,balance_cents) VALUES (?,?,?,?,?,?,?)',
                  (sid, l['line_no'], l['posted_on'], l['description'], l['reference'], l['amount_cents'], l['balance_cents']))
    return {'id': sid, 'code': code, 'lines': len(info['lines']), 'skipped': info['skipped_count']}


# ---- Sugerencias -------------------------------------------------------------------------------------------------------------------

def _digits(text):
    return re.sub(r'\D', '', str(text or ''))


def _near(a, b):
    try:
        return abs((date.fromisoformat(str(a)[:10]) - date.fromisoformat(str(b)[:10])).days)
    except ValueError:
        return 999


def suggestions(c, line, account_id):
    """Candidatos para un ABONO: transferencias confirmadas y depósitos confirmados de la misma cuenta, mismo importe, ±5 días y sin
    conciliar con otra línea. «segura» = única coincidencia y con la referencia en la línea. Las pendientes de verificar se avisan aparte."""
    if line['amount_cents'] <= 0 or line['status'] != 'pendiente':
        return {'items': [], 'waiting': 0}
    low = (date.fromisoformat(line['posted_on']) - timedelta(days=DATE_WINDOW_DAYS)).isoformat()
    high = (date.fromisoformat(line['posted_on']) + timedelta(days=DATE_WINDOW_DAYS)).isoformat() + 'T99'
    text = _digits(line['reference']) + ' ' + _digits(line['description'])
    out = []
    for r in c.execute("SELECT t.id,t.code,t.reference,t.paid_at,t.payer,t.method,COALESCE(k.name,'') client FROM bank_transfers t LEFT JOIN clients k ON k.id=t.client_id "
                       "WHERE t.bank_account_id=? AND t.status='confirmado' AND t.amount_cents=? AND t.paid_at>=? AND t.paid_at<=? "
                       "AND NOT EXISTS (SELECT 1 FROM bank_statement_lines s WHERE s.match_kind='transferencia' AND s.match_id=t.id)",
                       (account_id, line['amount_cents'], low, high)):
        ref = _digits(r['reference'])
        score = (2 if len(ref) >= 4 and ref in text else 0) + (1 if _near(r['paid_at'], line['posted_on']) == 0 else 0)
        out.append({'kind': 'transferencia', 'id': r['id'], 'code': r['code'], 'label': '%s · %s · ref. %s · %s' % (
            r['code'], {'transferencia': 'Transferencia', 'deposito': 'Depósito'}.get(r['method'], r['method']), r['reference'], r['client'] or r['payer'] or 'sin cliente'),
            'date': str(r['paid_at'])[:10], 'score': score})
    for r in c.execute("SELECT d.id,d.voucher_number,d.deposit_date,d.closing_id FROM cash_deposits d WHERE d.bank_account_id=? AND d.status='depositado' AND d.amount_cents=? "
                       "AND d.deposit_date>=? AND d.deposit_date<=? AND NOT EXISTS (SELECT 1 FROM bank_statement_lines s WHERE s.match_kind='deposito' AND s.match_id=d.id)",
                       (account_id, line['amount_cents'], low, high)):
        ref = _digits(r['voucher_number'])
        score = (2 if len(ref) >= 4 and ref in text else 0) + (1 if _near(r['deposit_date'], line['posted_on']) == 0 else 0)
        out.append({'kind': 'deposito', 'id': r['id'], 'code': 'DEP-%06d' % r['id'], 'label': 'Depósito de caja DEP-%06d · comprobante %s' % (r['id'], r['voucher_number'] or '—'),
                    'date': str(r['deposit_date'])[:10], 'score': score})
    for lot in _datafast_lots(c, line).values():
        if lot['net_cents'] != line['amount_cents']:
            continue
        score = (2 if len(_digits(lot['lot'])) >= 3 and _digits(lot['lot']) in text else 0) + 1  # el neto exacto de un lote ya es una señal fuerte
        out.append({'kind': 'datafast', 'id': lot['lot'], 'code': 'Lote ' + lot['lot'], 'label': 'Liquidación DATAFAST · lote %s · %d voucher(s) · bruto %s · comisiones y retenciones %s' % (
            lot['lot'], len(lot['ids']), _usd(lot['gross_cents']), _usd(lot['gross_cents'] - lot['net_cents'])), 'date': lot['last_paid'][:10], 'score': score})
    out.sort(key=lambda x: (-x['score'], _near(x['date'], line['posted_on'])))
    waiting = c.execute("SELECT COUNT(*) FROM bank_transfers WHERE bank_account_id=? AND status='pendiente' AND amount_cents=? AND paid_at>=? AND paid_at<=?",
                        (account_id, line['amount_cents'], low, high)).fetchone()[0]
    for item in out:
        item['safe'] = len(out) == 1 and item['score'] >= 2
    return {'items': out[:5], 'waiting': waiting}


def _usd(cents):
    import banking
    return banking.money(cents)


def _datafast_lots(c, line):
    """Vouchers LIQUIDADOS (con neto registrado) y sin conciliar, agrupados por lote, pagados hasta 10 días antes del abono."""
    if not c.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='bank_line_vouchers'").fetchone():
        return {}
    low = (date.fromisoformat(line['posted_on']) - timedelta(days=10)).isoformat()
    lots = {}
    for r in c.execute("SELECT id,lot,amount_cents,net_cents,paid_at FROM card_vouchers v WHERE status='liquidada' AND net_cents IS NOT NULL AND paid_at>=? AND paid_at<=? "
                       "AND NOT EXISTS (SELECT 1 FROM bank_line_vouchers b WHERE b.voucher_id=v.id) ORDER BY id", (low, line['posted_on'] + 'T99')):
        g = lots.setdefault(r['lot'], {'lot': r['lot'], 'ids': [], 'net_cents': 0, 'gross_cents': 0, 'last_paid': ''})
        g['ids'].append(r['id'])
        g['net_cents'] += r['net_cents']
        g['gross_cents'] += r['amount_cents']
        g['last_paid'] = max(g['last_paid'], str(r['paid_at']))
    return lots


# ---- Consultas ---------------------------------------------------------------------------------------------------------------------

def listing(c):
    if not ready(c):
        return {'ready': False, 'statements': []}
    rows = c.execute("SELECT s.*,a.bank,a.number,COALESCE(u.name,'') imported_name,"
                     "(SELECT COUNT(*) FROM bank_statement_lines l WHERE l.statement_id=s.id AND l.status='conciliada') reconciled,"
                     "(SELECT COUNT(*) FROM bank_statement_lines l WHERE l.statement_id=s.id AND l.status='pendiente') pending,"
                     "(SELECT COUNT(*) FROM bank_statement_lines l WHERE l.statement_id=s.id AND l.status='no_identificada') unidentified "
                     "FROM bank_statements s JOIN bank_accounts a ON a.id=s.bank_account_id LEFT JOIN users u ON u.id=s.imported_by ORDER BY s.id DESC LIMIT 100").fetchall()
    import banking
    return {'ready': True, 'statements': [dict({k: r[k] for k in r.keys() if k not in ('file_sha256', 'mapping', 'request_key', 'number')},
                                                account=r['bank'] + ' · ' + banking.mask(r['number'])) for r in rows]}


def detail(c, statement_id, f):
    _need(c)
    s = c.execute("SELECT s.*,a.bank,a.number FROM bank_statements s JOIN bank_accounts a ON a.id=s.bank_account_id WHERE s.id=?",
                  (int(statement_id),)).fetchone() if str(statement_id).isdigit() else None
    if not s:
        raise ReconError('Extracto no encontrado.', 404)
    import banking
    where, args = ['l.statement_id=?'], [s['id']]
    state = str(f.get('status', '') or '')
    if state in STATUS:
        where.append('l.status=?')
        args.append(state)
    kind = str(f.get('kind', '') or '')
    if kind == 'abonos':
        where.append('l.amount_cents>0')
    elif kind == 'cargos':
        where.append('l.amount_cents<0')
    q = str(f.get('q', '') or '').strip()[:60]
    if q:
        where.append("(l.description LIKE ? OR l.reference LIKE ?)")
        args += ['%' + q + '%'] * 2
    lines = []
    for r in c.execute("SELECT l.*,COALESCE(u.name,'') resolved_name FROM bank_statement_lines l LEFT JOIN users u ON u.id=l.resolved_by WHERE " + ' AND '.join(where) +
                       ' ORDER BY l.posted_on,l.line_no LIMIT 500', args):
        item = {k: r[k] for k in r.keys()}
        item['status_label'] = STATUS[r['status']]
        if r['status'] == 'pendiente':
            item['suggestions'] = suggestions(c, r, s['bank_account_id'])
        elif r['match_kind'] == 'transferencia':
            t = c.execute('SELECT code,reference FROM bank_transfers WHERE id=?', (r['match_id'],)).fetchone()
            item['matched'] = ('%s · ref. %s' % (t['code'], t['reference'])) if t else '—'
        elif r['match_kind'] == 'deposito':
            item['matched'] = 'Depósito de caja DEP-%06d' % r['match_id']
        elif r['match_kind'] == 'datafast':
            item['matched'] = 'Liquidación DATAFAST · ' + r['note']
        lines.append(item)
    totals = {k: c.execute('SELECT COUNT(*),COALESCE(SUM(amount_cents),0) FROM bank_statement_lines WHERE statement_id=? AND status=?', (s['id'], k)).fetchone() for k in STATUS}
    return {'statement': dict({k: s[k] for k in s.keys() if k not in ('file_sha256', 'request_key', 'number')}, account=s['bank'] + ' · ' + banking.mask(s['number'])),
            'lines': lines, 'totals': {k: {'count': v[0], 'cents': v[1]} for k, v in totals.items()}, 'states': STATUS,
            'safe': sum(1 for l in lines if l.get('suggestions') and any(i['safe'] for i in l['suggestions']['items']))}


# ---- Resolución --------------------------------------------------------------------------------------------------------------------

def _line(c, line_id):
    row = c.execute('SELECT l.*,s.bank_account_id FROM bank_statement_lines l JOIN bank_statements s ON s.id=l.statement_id WHERE l.id=?',
                    (int(line_id),)).fetchone() if str(line_id).isdigit() else None
    if not row:
        raise ReconError('Línea del extracto no encontrada.', 404)
    return row


def _reconcile(c, user, line, kind, target_id, now):
    import banking
    import cash
    if line['status'] != 'pendiente':
        raise ReconError('Esta línea ya está %s.' % STATUS[line['status']].lower(), 409)
    if line['amount_cents'] <= 0:
        raise ReconError('Solo los abonos se concilian con transferencias o depósitos registrados.', 409)
    if kind == 'transferencia':
        t = c.execute('SELECT * FROM bank_transfers WHERE id=?', (int(target_id),)).fetchone() if str(target_id).isdigit() else None
        if not t or t['bank_account_id'] != line['bank_account_id'] or t['amount_cents'] != line['amount_cents']:
            raise ReconError('La transferencia no coincide con la línea (cuenta o importe).', 409)
        try:
            banking.transfer_action(c, t['id'], 'conciliar', 'Extracto bancario: línea %d del %s.' % (line['line_no'], line['posted_on']), user, now)
        except banking.BankError as error:
            raise ReconError(str(error), error.status)
    elif kind == 'deposito':
        d = c.execute('SELECT * FROM cash_deposits WHERE id=?', (int(target_id),)).fetchone() if str(target_id).isdigit() else None
        if not d or d['bank_account_id'] != line['bank_account_id'] or d['amount_cents'] != line['amount_cents']:
            raise ReconError('El depósito no coincide con la línea (cuenta o importe).', 409)
        try:
            cash.reconcile(c, user, d['id'], now)
        except cash.CashError as error:
            raise ReconError(str(error), error.status)
    elif kind == 'datafast':
        lot = _datafast_lots(c, line).get(str(target_id or ''))
        if not lot or lot['net_cents'] != line['amount_cents']:
            raise ReconError('El neto del lote no coincide con el abono (o el lote ya se concilió).', 409)
        import card_vouchers
        import sqlite3
        try:
            for vid in lot['ids']:
                c.execute('INSERT INTO bank_line_vouchers(line_id,voucher_id) VALUES (?,?)', (line['id'], vid))
                card_vouchers._event(c, vid, 'conciliado', 'Liquidación del lote %s conciliada con el extracto bancario (línea %d del %s).' % (lot['lot'], line['line_no'], line['posted_on']), user, now)
        except sqlite3.IntegrityError:
            raise ReconError('Algún voucher del lote ya se concilió con otra línea.', 409)
        done = c.execute("UPDATE bank_statement_lines SET status='conciliada',match_kind='datafast',match_id=NULL,note=?,resolved_by=?,resolved_at=? WHERE id=? AND status='pendiente'",
                         ('Lote %s · %d voucher(s) DATAFAST' % (lot['lot'], len(lot['ids'])), user['id'], now.isoformat(timespec='seconds'), line['id'])).rowcount
        if done != 1:
            raise ReconError('La línea cambió mientras se conciliaba. Recarga la página.', 409)
        return
    else:
        raise ReconError('Elige con qué se concilia.')
    import sqlite3
    try:
        done = c.execute("UPDATE bank_statement_lines SET status='conciliada',match_kind=?,match_id=?,resolved_by=?,resolved_at=? WHERE id=? AND status='pendiente'",
                         (kind, int(target_id), user['id'], now.isoformat(timespec='seconds'), line['id'])).rowcount
    except sqlite3.IntegrityError:
        raise ReconError('Ese movimiento ya se concilió con otra línea del extracto.', 409)
    if done != 1:
        raise ReconError('La línea cambió mientras se conciliaba. Recarga la página.', 409)


def resolve(c, user, data, now):
    _admin(user)
    _need(c)
    line = _line(c, data.get('line_id'))
    action = str(data.get('action', ''))
    note = re.sub(r'\s+', ' ', str(data.get('note', '') or '')).strip()[:300]
    if action == 'conciliar':
        _reconcile(c, user, line, str(data.get('kind', '')), data.get('target_id'), now)
    elif action in ('no_identificada', 'ignorada'):
        if line['status'] not in ('pendiente', 'no_identificada', 'ignorada'):
            raise ReconError('Una línea conciliada no cambia.', 409)
        if len(note) < 5:
            raise ReconError('Indica el motivo (5 caracteres como mínimo).', 400, {'note': 'Motivo obligatorio.'})
        c.execute('UPDATE bank_statement_lines SET status=?,note=?,resolved_by=?,resolved_at=? WHERE id=?', (action, note, user['id'], now.isoformat(timespec='seconds'), line['id']))
    elif action == 'reabrir':
        if line['status'] not in ('no_identificada', 'ignorada'):
            raise ReconError('Solo se reabre una línea no identificada o ignorada.', 409)
        c.execute("UPDATE bank_statement_lines SET status='pendiente',note=?,resolved_by=?,resolved_at=? WHERE id=?",
                  (('Reabierta: ' + note) if note else 'Reabierta', user['id'], now.isoformat(timespec='seconds'), line['id']))
    else:
        raise ReconError('Acción no válida.')
    return {'ok': True}


def reconcile_safe(c, user, data, now):
    """Concilia de una vez las líneas con UNA sola coincidencia y la referencia en el extracto. Requiere confirmación expresa."""
    _admin(user)
    _need(c)
    if str(data.get('confirm', '')) != '1':
        raise ReconError('Confirma la conciliación de las coincidencias seguras.')
    d = detail(c, data.get('statement_id'), {'status': 'pendiente', 'kind': 'abonos'})
    done = []
    for line in d['lines']:
        safe = [i for i in line['suggestions']['items'] if i['safe']]
        if len(safe) == 1:
            _reconcile(c, user, _line(c, line['id']), safe[0]['kind'], safe[0]['id'], now)
            done.append(line['id'])
    return {'reconciled': len(done)}


def statement_xlsx(c, statement_id):
    """Extracto con la resolución de cada línea (conciliada con qué, o el motivo), para el archivo contable."""
    import inventory_center
    d = detail(c, statement_id, {})
    s = d['statement']
    rows = [[l['posted_on'], l['description'], l['reference'], l['amount_cents'] / 100.0, l['status_label'], l.get('matched') or (l['note'] if l['status'] != 'pendiente' else ''),
             l.get('resolved_name') or '', l['resolved_at'][:16].replace('T', ' ') if l['resolved_at'] else ''] for l in d['lines']]
    return inventory_center.xlsx('Extracto ' + s['code'], ['Fecha', 'Descripción', 'Referencia', 'Importe (USD)', 'Estado', 'Conciliación o motivo', 'Resolvió', 'Fecha de resolución'], rows)
