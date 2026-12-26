"""Caja por sesiones: apertura con conteo por denominaciones, ingresos y egresos, arqueo, cierre definitivo, fondo del siguiente turno,
revisión de diferencias, ajustes posteriores, historial y reportes (A4 y térmico de 80 mm).

Reglas que se aplican SIEMPRE en el servidor (la interfaz solo las refleja):
- Una sola sesión abierta (o en arqueo) por caja; si ya hay una, se devuelve esa y no se crea otra.
- Los cobros de órdenes, licencias y anticipos se leen de sus propias tablas y se vinculan a la sesión al registrarse: nunca se copian,
  así no se cuentan dos veces. La caja solo guarda sus propios ingresos y egresos.
- Efectivo esperado = fondo inicial + entradas en efectivo − salidas en efectivo. Diferencia = contado − esperado. Ningún ajuste automático.
- Transferencias y depósitos son dinero recibido solo cuando administración los confirma; las tarjetas, al liquidarse. Nada de eso se
  suma al efectivo del cajón.
- Un cierre se guarda como una foto inmutable; una corrección posterior es un ajuste aparte con su motivo.
- Todo en centavos enteros."""
import json
import re
import sqlite3
from datetime import datetime, timedelta

import banking

SHIFTS = ('Mañana', 'Tarde', 'Noche', 'Jornada completa')


def suggested_shift(now):
    """Turno que se propone al abrir la caja según la hora de Ecuador (el cajero puede cambiarlo): antes se preseleccionaba siempre «Mañana»,
    también en aperturas nocturnas. Los turnos ya registrados no se modifican."""
    return 'Mañana' if 5 <= now.hour < 12 else 'Tarde' if 12 <= now.hour < 18 else 'Noche'
STATUS = {'abierta': 'Caja abierta', 'arqueo': 'En proceso de arqueo', 'revision': 'Pendiente de revisión', 'cerrada': 'Cerrada correctamente',
          'cerrada_diferencia': 'Cerrada con diferencia', 'anulada': 'Anulada'}
OPEN = ('abierta', 'arqueo')
METHODS = {'efectivo': 'Efectivo', 'transferencia': 'Transferencia', 'deposito': 'Depósito', 'debito': 'Tarjeta de débito', 'credito': 'Tarjeta de crédito',
           'cheque': 'Cheque', 'otro': 'Otro'}
IN_KINDS = {'venta_directa': 'Venta directa', 'cobro_factura': 'Cobro de factura anterior', 'retencion_recibida': 'Retención recibida', 'otro_ingreso': 'Otro ingreso autorizado'}
OUT_KINDS = {'gasto_operativo': 'Gasto operativo', 'pago_proveedor': 'Pago a proveedor', 'devolucion': 'Devolución de dinero', 'reembolso': 'Reembolso autorizado',
             'nota_credito': 'Pago mediante nota de crédito', 'devolucion_anticipo': 'Devolución de anticipo', 'retencion': 'Retención aplicada',
             'retiro': 'Retiro de efectivo', 'salida_extraordinaria': 'Salida extraordinaria', 'gasto_menor': 'Gasto menor', 'deposito_banco': 'Depósito de efectivo en el banco',
             'otro_egreso': 'Otro egreso autorizado', 'cobertura_repuesto': 'Compra de repuestos — Cobertura PC-DOCTOR'}
# Egresos que solo nacen de su módulo (vinculados a su registro); no se eligen en el formulario manual de caja.
LINKED_OUT = ('cobertura_repuesto',)
# Egresos que solo administración puede registrar (autorización administrativa expresa).
ADMIN_OUT = ('reembolso', 'devolucion', 'devolucion_anticipo', 'retiro', 'salida_extraordinaria', 'nota_credito')
MAX_QTY = 100000
CLOSED_MESSAGE = 'La caja se encuentra cerrada. Debe abrir un turno de caja antes de registrar esta operación.'


class CashError(ValueError):
    def __init__(self, message, status=400, fields=None, extra=None):
        super().__init__(message)
        self.status, self.fields, self.extra = status, fields or {}, extra or {}


def stamp(now):
    return now.isoformat(timespec='seconds')


def usd(cents):
    sign = '-' if cents < 0 else ''
    cents = abs(cents)
    return sign + '$' + format(cents // 100, ',').replace(',', '.') + ',%02d' % (cents % 100)


def is_admin(user):
    return user['role'] == 'administrador'


def event(c, entity, entity_id, name, detail, user, now):
    c.execute('INSERT INTO payment_events(entity,entity_id,event,detail,actor_id,actor,created_at) VALUES (?,?,?,?,?,?,?)',
              (entity, entity_id, name, detail[:600], user['id'] if user else None, user['name'] if user else 'Sistema', stamp(now)))


def cents_of(value, field='amount', allow_zero=False):
    text = str(value if value is not None else '').strip().replace('$', '').replace(' ', '')
    if re.fullmatch(r'\d{1,3}(\.\d{3})+,\d{1,2}', text):
        text = text.replace('.', '')
    text = text.replace(',', '.')
    if not re.fullmatch(r'\d{1,8}(\.\d{1,2})?', text):
        raise CashError('Importe no válido.', 400, {field: 'Importe en USD con hasta dos decimales.'})
    whole, _, frac = text.partition('.')
    cents = int(whole) * 100 + int((frac + '00')[:2])
    if cents <= 0 and not allow_zero:
        raise CashError('El importe debe ser mayor que cero.', 400, {field: 'Importe mayor que cero.'})
    return cents


def _text(data, key, size, minimum=0, label='El texto', field=None):
    value = re.sub(r'\s+', ' ', str(data.get(key, '') or '')).strip()
    if len(value) > size:
        raise CashError('%s admite hasta %d caracteres.' % (label, size), 400, {field or key: 'Hasta %d caracteres.' % size})
    if minimum and len(value) < minimum:
        raise CashError('%s es obligatorio (al menos %d caracteres).' % (label, minimum), 400, {field or key: 'Obligatorio.'})
    return value


# ---- Cajas y denominaciones ------------------------------------------------------------------------------------------------

def registers(c, active_only=True):
    return [dict(r) for r in c.execute('SELECT id,name,active FROM cash_registers' + (' WHERE active=1' if active_only else '') + ' ORDER BY id')]


def save_register(c, data, user, now):
    if not is_admin(user):
        raise CashError('Solo administración configura las cajas.', 403)
    name = _text(data, 'name', 60, 3, 'El nombre de la caja')
    rid = str(data.get('id', '') or '')
    try:
        if rid.isdigit():
            active = 0 if str(data.get('active', '1')) in ('0', 'false') else 1
            if not active and c.execute("SELECT 1 FROM cash_sessions WHERE register_id=? AND status IN ('abierta','arqueo')", (int(rid),)).fetchone():
                raise CashError('Esa caja tiene una sesión abierta: ciérrala antes de desactivarla.', 409)
            c.execute('UPDATE cash_registers SET name=?,active=? WHERE id=?', (name, active, int(rid)))
            event(c, 'caja', int(rid), 'caja_editada', 'Caja: %s (%s).' % (name, 'activa' if active else 'inactiva'), user, now)
            return int(rid)
        new = c.execute('INSERT INTO cash_registers(name,created_at,created_by) VALUES (?,?,?)', (name, stamp(now), user['id'])).lastrowid
    except sqlite3.IntegrityError:
        raise CashError('Ya existe una caja con ese nombre.', 409, {'name': 'Nombre repetido.'})
    event(c, 'caja', new, 'caja_creada', 'Caja creada: %s.' % name, user, now)
    return new


def denominations(c, active_only=True):
    return [dict(r, label=('Moneda' if r['kind'] == 'moneda' else 'Billete') + ' de ' + usd(r['value_cents']))
            for r in c.execute('SELECT id,kind,value_cents,active,position FROM cash_denominations' + (' WHERE active=1' if active_only else '') + ' ORDER BY position')]


def set_denomination(c, data, user, now):
    if not is_admin(user):
        raise CashError('Solo administración configura las denominaciones.', 403)
    row = c.execute('SELECT * FROM cash_denominations WHERE id=?', (str(data.get('id', '')),)).fetchone() if str(data.get('id', '')).isdigit() else None
    if not row:
        raise CashError('Denominación no encontrada.', 404)
    active = 0 if str(data.get('active', '')) in ('0', 'false', '') else 1
    c.execute('UPDATE cash_denominations SET active=? WHERE id=?', (active, row['id']))
    event(c, 'caja', 0, 'denominacion', '%s de %s %s (los arqueos históricos no cambian).' % (row['kind'].capitalize(), usd(row['value_cents']), 'activada' if active else 'desactivada'), user, now)


# ---- Configuración general y tarjetas de las cajas ----------------------------------------------------------------------------------
def settings(c):
    """Configuración general de la caja; si la tabla aún no existe (base sin migrar), los valores de siempre."""
    try:
        row = c.execute('SELECT default_fund_cents,require_open,difference_limit_cents,updated_at FROM cash_settings WHERE id=1').fetchone()
    except sqlite3.OperationalError:
        row = None
    return {'default_fund_cents': row['default_fund_cents'] if row else 0, 'require_open': bool(row['require_open']) if row else False,
            'difference_limit_cents': row['difference_limit_cents'] if row else 0, 'updated_at': row['updated_at'] if row else ''}


def save_settings(c, data, user, now):
    if not is_admin(user):
        raise CashError('Solo administración cambia la configuración de caja.', 403)
    fund = cents_of(data.get('default_fund', '0') or '0', 'default_fund', allow_zero=True)
    limit = cents_of(data.get('difference_limit', '0') or '0', 'difference_limit', allow_zero=True)
    if limit > 1000000:
        raise CashError('El límite de diferencia no puede superar $10.000,00.', 400, {'difference_limit': 'Límite demasiado alto.'})
    require = 1 if str(data.get('require_open', '')) in ('1', 'true') else 0
    before = settings(c)
    c.execute('UPDATE cash_settings SET default_fund_cents=?,require_open=?,difference_limit_cents=?,updated_at=?,updated_by=? WHERE id=1', (fund, require, limit, stamp(now), user['id']))
    event(c, 'caja', 0, 'configuracion', 'Configuración de caja: fondo inicial predeterminado %s → %s; apertura obligatoria %s → %s; diferencia aceptada sin revisión %s → %s.' % (
        usd(before['default_fund_cents']), usd(fund), 'sí' if before['require_open'] else 'no', 'sí' if require else 'no', usd(before['difference_limit_cents']), usd(limit)), user, now)
    return settings(c)


def session_for_payment(c, user):
    """Sesión a la que se vincula un cobro. Con la apertura obligatoria activada, sin caja abierta no se registra el cobro."""
    session = current_for(c, user)
    if session is None and settings(c)['require_open']:
        raise CashError(CLOSED_MESSAGE, 409, {'cash': 'Caja cerrada.'}, {'cash_closed': True})
    return session


def register_cards(c):
    """Cajas con su estado operativo: turno abierto (cajero, turno y código), última apertura y último cierre."""
    out = []
    for r in registers(c, False):
        s = c.execute("SELECT s.*,u.name cashier FROM cash_sessions s LEFT JOIN users u ON u.id=s.cashier_id WHERE s.register_id=? AND s.status IN ('abierta','arqueo') ORDER BY s.id DESC LIMIT 1", (r['id'],)).fetchone()
        last_open = c.execute("SELECT MAX(opened_at) FROM cash_sessions WHERE register_id=? AND status!='anulada'", (r['id'],)).fetchone()[0]
        last_close = c.execute("SELECT MAX(k.closed_at) FROM cash_session_closings k JOIN cash_sessions s ON s.id=k.session_id WHERE s.register_id=?", (r['id'],)).fetchone()[0]
        out.append(dict(r, session={'id': s['id'], 'code': code_of(s), 'cashier': s['cashier'] or '', 'shift': s['shift'] if 'shift' in s.keys() else '', 'status': s['status']} if s else None,
                        last_opened=last_open or '', last_closed=last_close or ''))
    return out


def set_denominations(c, data, user, now):
    """Activa exactamente las denominaciones indicadas (al menos una). No borra ninguna: los arqueos guardan su propio valor."""
    if not is_admin(user):
        raise CashError('Solo administración configura las denominaciones.', 403)
    ids = {int(x) for x in re.split(r'[,\s]+', str(data.get('active_ids', '') or '')) if x.isdigit()}
    rows = c.execute('SELECT id,kind,value_cents,active FROM cash_denominations').fetchall()
    if not ids or not ids <= {r['id'] for r in rows}:
        raise CashError('Deja al menos una denominación activa.', 400, {'active_ids': 'Selecciona denominaciones válidas.'})
    changed = []
    for r in rows:
        active = 1 if r['id'] in ids else 0
        if active != r['active']:
            c.execute('UPDATE cash_denominations SET active=? WHERE id=?', (active, r['id']))
            changed.append('%s de %s %s' % (r['kind'], usd(r['value_cents']), 'activada' if active else 'desactivada'))
    if changed:
        event(c, 'caja', 0, 'denominacion', 'Denominaciones: ' + '; '.join(changed) + ' (los arqueos históricos no cambian).', user, now)
    return len(changed)


def config(c):
    used = set()  # denominaciones que aparecen en arqueos guardados (nunca se eliminan; solo se desactivan)
    for r in c.execute('SELECT counts FROM cash_counts'):
        try:
            used.update(x.get('id') for x in json.loads(r['counts'] or '[]') if isinstance(x, dict))
        except ValueError:
            pass
    verified = c.execute('SELECT COUNT(*) FROM bank_accounts WHERE active=1 AND verified=1').fetchone()[0]
    return {'registers': register_cards(c), 'denominations': [dict(d, used=d['id'] in used) for d in denominations(c, False)], 'settings': settings(c), 'accounts_verified': verified}


def count_of(c, raw):
    """Conteo por denominaciones: cantidades enteras de 0 a 100000. Guarda el valor de cada denominación con el conteo, así un cambio de
    configuración no altera los arqueos históricos."""
    try:
        items = json.loads(raw) if isinstance(raw, str) else (raw or [])
    except ValueError:
        raise CashError('Conteo no válido.', 400, {'counts': 'Conteo no válido.'})
    if not isinstance(items, list):
        raise CashError('Conteo no válido.', 400, {'counts': 'Conteo no válido.'})
    known = {r['id']: r for r in c.execute('SELECT * FROM cash_denominations')}
    out, seen, errors = [], set(), {}
    for item in items:
        did = item.get('id') if isinstance(item, dict) else None
        qty = str(item.get('qty', '') if isinstance(item, dict) else '').strip()
        if not isinstance(did, int) or did not in known or did in seen:
            raise CashError('Denominación no válida en el conteo.', 400, {'counts': 'Denominación no válida.'})
        seen.add(did)
        if qty == '':
            qty = '0'
        if not re.fullmatch(r'\d{1,6}', qty) or int(qty) > MAX_QTY:
            errors['qty_%d' % did] = 'Cantidad entera de 0 a %d.' % MAX_QTY
            continue
        d = known[did]
        if int(qty):
            out.append({'id': did, 'kind': d['kind'], 'value_cents': d['value_cents'], 'qty': int(qty), 'subtotal_cents': int(qty) * d['value_cents']})
    if errors:
        raise CashError('Revisa las cantidades: solo números enteros, sin negativos ni decimales.', 400, errors)
    coins = sum(r['subtotal_cents'] for r in out if r['kind'] == 'moneda')
    bills = sum(r['subtotal_cents'] for r in out if r['kind'] == 'billete')
    return {'rows': out, 'coins_cents': coins, 'bills_cents': bills, 'total_cents': coins + bills}


# ---- Sesiones -----------------------------------------------------------------------------------------------------------------

def _session(c, session_id):
    row = c.execute('SELECT * FROM cash_sessions WHERE id=?', (session_id,)).fetchone() if str(session_id).isdigit() else None
    if not row:
        raise CashError('Sesión de caja no encontrada.', 404)
    return row


def _can_see(user, row):
    return is_admin(user) or row['cashier_id'] == user['id']


def current_for(c, user):
    """Sesión abierta a la que se vinculan los cobros de esta persona: la suya o, si no tiene, la única caja abierta. None si no hay."""
    own = c.execute("SELECT id FROM cash_sessions WHERE cashier_id=? AND status IN ('abierta','arqueo') ORDER BY id DESC LIMIT 1", (user['id'],)).fetchone()
    if own:
        return own['id']
    rows = c.execute("SELECT id FROM cash_sessions WHERE status IN ('abierta','arqueo')").fetchall()
    return rows[0]['id'] if len(rows) == 1 else None


def pending_fund(c, register_id):
    """Fondo reservado por el último cierre de esta caja que todavía no recibió ninguna apertura."""
    row = c.execute("SELECT s.id,s.code,k.reserved_cents,k.delivered_by,u.name cashier FROM cash_sessions s JOIN cash_session_closings k ON k.session_id=s.id JOIN users u ON u.id=s.cashier_id "
                    "WHERE s.register_id=? AND s.status IN ('revision','cerrada','cerrada_diferencia') AND k.reserved_cents>0 "
                    "AND NOT EXISTS (SELECT 1 FROM cash_sessions n WHERE n.fund_from_session_id=s.id AND n.status!='anulada') ORDER BY s.id DESC LIMIT 1", (register_id,)).fetchone()
    return dict(row) if row else None


def open_session(c, user, data, now):
    """Abre una caja. Si esa caja ya está abierta, no crea otra (409 con la sesión existente)."""
    if user['role'] not in ('administrador', 'tecnico'):
        raise CashError('Tu cuenta no puede operar la caja.', 403)
    key = str(data.get('request_key', '') or '').strip()
    if key and not re.fullmatch(r'[A-Za-z0-9-]{16,64}', key):
        raise CashError('Solicitud no válida. Recarga la página.', 400)
    if key:
        same = c.execute('SELECT id,opened_by FROM cash_sessions WHERE request_key=?', (key,)).fetchone()
        if same:
            if same['opened_by'] != user['id']:
                raise CashError('Solicitud no válida. Recarga la página.', 409)
            return same['id']
    rid = str(data.get('register_id', '') or '')
    reg = c.execute('SELECT * FROM cash_registers WHERE id=? AND active=1', (rid,)).fetchone() if rid.isdigit() else None
    if not reg:
        raise CashError('Elige la caja.', 400, {'register_id': 'Caja no disponible.'})
    existing = c.execute("SELECT id,code FROM cash_sessions WHERE register_id=? AND status IN ('abierta','arqueo')", (reg['id'],)).fetchone()
    if existing:
        raise CashError('La %s ya está abierta (%s): continúa con esa sesión.' % (reg['name'], existing['code']), 409, extra={'session_id': existing['id']})
    shift = str(data.get('shift', ''))
    if shift not in SHIFTS:
        raise CashError('Elige el turno.', 400, {'shift': 'Turno no válido.'})
    cashier = user['id']
    if is_admin(user) and str(data.get('cashier_id', '')).isdigit():
        found = c.execute("SELECT id FROM users WHERE id=? AND active=1 AND role IN ('administrador','tecnico')", (int(data['cashier_id']),)).fetchone()
        if not found:
            raise CashError('Cajero no válido.', 400, {'cashier_id': 'Elige un usuario activo.'})
        cashier = found['id']
    count = count_of(c, data.get('counts', '[]'))
    note = _text(data, 'note', 300, 0, 'La observación')
    fund = pending_fund(c, reg['id'])
    if 'fund_from_session_id' in data and str(data['fund_from_session_id']) != (str(fund['id']) if fund else ''):
        raise CashError('Cambió la reserva de esta caja. Vuelve a abrir el formulario para revisarla.', 409)
    additional = cents_of(data.get('additional_fund') or '0', 'additional_fund', allow_zero=True)
    if additional and not is_admin(user):
        raise CashError('Solo administración autoriza un ingreso adicional en la apertura.', 403)
    expected = (fund['reserved_cents'] if fund else 0) + additional
    received_by = ''
    if fund:
        if str(data.get('fund_confirm', '')) not in ('1', 'true', 'on'):
            raise CashError('Confirma que recibiste el fondo de %s dejado por el cierre %s.' % (usd(fund['reserved_cents']), fund['code']), 400, {'fund_confirm': 'Confirma la recepción del fondo.'})
        received_by = _text(data, 'fund_received_by', 120, 5, 'El nombre de quien recibe el fondo')
    if (fund or additional) and count['total_cents'] != expected and len(note) < 10:
        raise CashError('El conteo (%s) no coincide con el efectivo esperado (%s): explica la diferencia en las observaciones.' % (usd(count['total_cents']), usd(expected)), 400, {'note': 'Explica la diferencia.'})
    sid = next_id(c, 'cash_sessions')
    code = 'CJ-%06d' % sid
    try:
        c.execute('INSERT INTO cash_sessions(id,code,register_id,shift,cashier_id,opened_by,opened_at,opening_cents,opening_note,fund_from_session_id,fund_expected_cents,fund_received_by,status,request_key) '
                  "VALUES (?,?,?,?,?,?,?,?,?,?,?,?,'abierta',?)",
                  (sid, code, reg['id'], shift, cashier, user['id'], stamp(now), count['total_cents'], note, fund['id'] if fund else None, fund['reserved_cents'] if fund else 0, received_by, key or None))
    except sqlite3.IntegrityError:
        existing = c.execute("SELECT id FROM cash_sessions WHERE register_id=? AND status IN ('abierta','arqueo')", (reg['id'],)).fetchone()
        raise CashError('Esa caja acaba de abrirse en otra sesión.', 409, extra={'session_id': existing['id'] if existing else None})
    c.execute('INSERT INTO cash_counts(session_id,stage,counts,coins_cents,bills_cents,total_cents,final,updated_at,updated_by) VALUES (?,?,?,?,?,?,1,?,?)',
              (sid, 'apertura', json.dumps(count['rows']), count['coins_cents'], count['bills_cents'], count['total_cents'], stamp(now), user['id']))
    event(c, 'sesion', sid, 'apertura', 'Caja %s abierta (%s, turno %s) con fondo inicial %s%s.' % (code, reg['name'], shift, usd(count['total_cents']),
          ('; recibe el fondo del cierre %s (%s), confirmado por %s' % (fund['code'], usd(fund['reserved_cents']), received_by)) if fund else ''), user, now)
    if additional:
        event(c, 'sesion', sid, 'apertura', 'Ingreso adicional de %s autorizado por %s e incluido en el fondo inicial.' % (usd(additional), user['name']), user, now)
    return sid


REOPEN_WINDOW_HOURS = 48


def _now():
    import reception
    return reception.reception_now()

CLOSED = ('revision', 'cerrada', 'cerrada_diferencia')


def reopen_ready(c):
    return bool(c.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='cash_session_reopenings'").fetchone())


def reopen_info(c, session_id):
    """Vínculos de reapertura de una sesión: «reopened_to» si su cierre se reabrió; «reopened_from» si es la continuación de otra."""
    if not reopen_ready(c):
        return {}
    q = ("SELECT r.reason,r.created_at,COALESCE(u.name,'') authorized,o.code from_code,n.code to_code,r.session_id,r.new_session_id FROM cash_session_reopenings r "
         "JOIN cash_sessions o ON o.id=r.session_id JOIN cash_sessions n ON n.id=r.new_session_id LEFT JOIN users u ON u.id=r.authorized_by WHERE r.%s=?")
    out = {}
    to = c.execute(q % 'session_id', (session_id,)).fetchone()
    if to:
        out['reopened_to'] = {'id': to['new_session_id'], 'code': to['to_code'], 'reason': to['reason'], 'at': to['created_at'], 'authorized': to['authorized']}
    came = c.execute(q % 'new_session_id', (session_id,)).fetchone()
    if came:
        out['reopened_from'] = {'id': came['session_id'], 'code': came['from_code'], 'reason': came['reason'], 'at': came['created_at'], 'authorized': came['authorized']}
    return out


def reopen_check(c, s, now):
    """Motivo por el que no se puede reabrir (texto) o '' si se puede. Solo el último cierre de su caja, reciente y una sola vez."""
    if not reopen_ready(c):
        return 'La reapertura se activa al aplicar la migración 143 desde Sistema (con respaldo previo).'
    if s['status'] not in CLOSED:
        return 'Solo se reabre una caja cerrada.'
    if c.execute('SELECT 1 FROM cash_session_reopenings WHERE session_id=?', (s['id'],)).fetchone():
        return 'Este cierre ya se reabrió una vez.'
    later = c.execute("SELECT code FROM cash_sessions WHERE register_id=? AND id>? AND status!='anulada' ORDER BY id LIMIT 1", (s['register_id'], s['id'])).fetchone()
    if later:
        return 'Solo se reabre el último cierre de la caja: después se abrió %s.' % later['code']
    closing = c.execute('SELECT closed_at FROM cash_session_closings WHERE session_id=?', (s['id'],)).fetchone()
    try:
        closed = datetime.fromisoformat(closing['closed_at']) if closing else None
    except ValueError:
        closed = None
    if closed is None or (now.replace(tzinfo=None) - closed.replace(tzinfo=None)).total_seconds() > REOPEN_WINDOW_HOURS * 3600:
        return 'Solo se reabre un cierre de las últimas %d horas; para uno anterior registra un ajuste posterior.' % REOPEN_WINDOW_HOURS
    return ''


def reopen(c, user, data, now):
    """Reapertura autorizada: el cierre original queda intacto (la base impide cambiarlo) y la caja continúa en una sesión nueva vinculada,
    con el mismo cajero y turno y como fondo inicial el efectivo que se reservó en el cajón. Motivo, autorización y fecha quedan registrados."""
    if not is_admin(user):
        raise CashError('Solo administración reabre una caja cerrada.', 403)
    key = str(data.get('request_key', '') or '').strip()
    if key and not re.fullmatch(r'[A-Za-z0-9-]{16,64}', key):
        raise CashError('Solicitud no válida. Recarga la página.', 400)
    if key and reopen_ready(c):
        same = c.execute('SELECT new_session_id FROM cash_session_reopenings WHERE request_key=?', (key,)).fetchone()
        if same:
            return {'session_id': same['new_session_id'], 'code': code_of(_session(c, same['new_session_id'])), 'repeated': True}
    s = _session(c, data.get('session_id'))
    why = reopen_check(c, s, now)
    if why:
        raise CashError(why, 409 if reopen_ready(c) else 503)
    reason = _text(data, 'reason', 300, 15, 'El motivo de la reapertura', 'reason')
    if str(data.get('confirm', '')) not in ('1', 'true', 'on'):
        raise CashError('Confirma expresamente la reapertura.', 400, {'confirm': 'Confirmación obligatoria.'})
    if c.execute("SELECT 1 FROM cash_sessions WHERE register_id=? AND status IN ('abierta','arqueo')", (s['register_id'],)).fetchone():
        raise CashError('Esa caja ya tiene una sesión abierta: continúa con ella.', 409)
    closing = c.execute('SELECT reserved_cents FROM cash_session_closings WHERE session_id=?', (s['id'],)).fetchone()
    fund = closing['reserved_cents'] if closing else 0
    sid = next_id(c, 'cash_sessions')
    code = 'CJ-%06d' % sid
    note = ('Reapertura de %s: %s' % (s['code'], reason))[:300]
    try:
        c.execute('INSERT INTO cash_sessions(id,code,register_id,shift,cashier_id,opened_by,opened_at,opening_cents,opening_note,fund_from_session_id,fund_expected_cents,fund_received_by,status,request_key) '
                  "VALUES (?,?,?,?,?,?,?,?,?,?,?,?,'abierta',NULL)",
                  (sid, code, s['register_id'], s['shift'], s['cashier_id'], user['id'], stamp(now), fund, note, s['id'] if fund else None, fund, user['name'] if fund else ''))
        c.execute('INSERT INTO cash_session_reopenings(session_id,new_session_id,reason,authorized_by,request_key,created_at) VALUES (?,?,?,?,?,?)',
                  (s['id'], sid, reason, user['id'], key or None, stamp(now)))
    except sqlite3.IntegrityError:
        raise CashError('La caja cambió mientras se reabría (otra apertura o reapertura). Recarga la página.', 409)
    c.execute('INSERT INTO cash_counts(session_id,stage,counts,coins_cents,bills_cents,total_cents,final,updated_at,updated_by) VALUES (?,?,?,?,?,?,1,?,?)',
              (sid, 'apertura', '[]', 0, 0, fund, stamp(now), user['id']))
    event(c, 'sesion', s['id'], 'reapertura', 'Cierre reabierto por %s: continúa en %s. Motivo: %s' % (user['name'], code, reason), user, now)
    event(c, 'sesion', sid, 'apertura', 'Reapertura de %s autorizada por %s, con fondo inicial %s (reservado en el cierre). Motivo: %s' % (s['code'], user['name'], usd(fund), reason), user, now)
    return {'session_id': sid, 'code': code}


def next_id(c, table):
    """Siguiente identificador de una tabla con AUTOINCREMENT (para numerar el documento al crearlo; las filas no se eliminan)."""
    seq = c.execute('SELECT seq FROM sqlite_sequence WHERE name=?', (table,)).fetchone()
    top = c.execute('SELECT COALESCE(MAX(id),0) FROM ' + table).fetchone()[0]
    return max(seq[0] if seq else 0, top) + 1


def code_of(row):
    return row['code']


def _links(vouchers, transfers, key):
    """Voucher y transferencia vinculados a un cobro (solo para mostrarlos; no cambian el estado ni los importes)."""
    v, t = vouchers.get(key), transfers.get(key)
    return {'voucher_id': v['id'] if v else None, 'voucher_code': v['code'] if v else '', 'voucher_status': v['status'] if v else '',
            'transfer_id': t['id'] if t else None, 'transfer_status': t['status'] if t else ''}


def _rows(c, session):
    """Todas las operaciones de la sesión con una referencia única cada una (sin duplicar cobros de otras tablas)."""
    sid = session['id']
    out = []
    accounts = {r['id']: r for r in c.execute('SELECT * FROM bank_accounts')}
    transfers = {}
    for t in c.execute('SELECT * FROM bank_transfers WHERE payment_id IN (SELECT id FROM order_payments WHERE cash_session_id=?) OR advance_id IN (SELECT id FROM advances WHERE cash_session_id=?)', (sid, sid)):
        transfers[('pago', t['payment_id']) if t['payment_id'] else ('anticipo', t['advance_id'])] = dict(t)
    vouchers = {}
    for v in c.execute('SELECT * FROM card_vouchers WHERE payment_id IN (SELECT id FROM order_payments WHERE cash_session_id=?) OR advance_id IN (SELECT id FROM advances WHERE cash_session_id=?)', (sid, sid)):
        vouchers[('pago', v['payment_id']) if v['payment_id'] else ('anticipo', v['advance_id'])] = dict(v)

    def settle(method, key):
        if method in ('efectivo',):
            return 'recibido', 'Recibido en efectivo'
        if method == 'cheque':
            return 'pendiente', 'Cheque pendiente de cobro'
        if method in ('transferencia', 'deposito'):
            t = transfers.get(key)
            state = t['status'] if t else 'sin_registro'
            return ('recibido', 'Confirmado por administración') if state in ('confirmado', 'conciliado') else ('pendiente', {'pendiente': 'Pendiente de verificar', 'rechazado': 'Rechazado',
                                                                                                                                 'sin_registro': 'Sin comprobante registrado'}[state])
        if method in ('debito', 'credito'):
            v = vouchers.get(key)
            if v and v['status'] == 'liquidada':
                return 'recibido', 'Liquidada'
            return 'pendiente', ('Voucher %s · %s' % (v['code'], v['status'].replace('_', ' '))) if v else 'Pendiente de voucher y liquidación'
        return 'pendiente', 'Método sin identificar: clasificar'

    for p in c.execute("SELECT p.*,o.code order_code,COALESCE(k.name,'') client,COALESCE(u.name,'') actor FROM order_payments p JOIN orders o ON o.id=p.order_id JOIN devices d ON d.id=o.device_id "
                       "LEFT JOIN clients k ON k.id=d.client_id LEFT JOIN users u ON u.id=p.created_by WHERE p.cash_session_id=? ORDER BY p.id", (sid,)):
        method = p['method_detail'] if p['method_detail'] in ('debito', 'credito', 'cheque') else ('credito' if p['method'] == 'tarjeta' else p['method'])
        if p['method'] == 'tarjeta' and not p['method_detail']:
            method = 'credito'
        refund = p['kind'] == 'devolucion'
        state, note = settle(method, ('pago', p['id']))
        if p['method'] == 'otro' and not p['method_detail']:
            state, note = 'pendiente', 'Método sin identificar: clasificar'
        acct = accounts.get(p['bank_account_id'])
        out.append({'ref': 'PAG-%d' % p['id'], 'source': 'orden', 'source_id': p['id'], 'at': p['paid_at'] or p['created_at'], 'direction': 'egreso' if refund else 'ingreso',
                    'kind': 'devolucion' if refund else 'cobro_orden', 'kind_label': 'Devolución de una orden' if refund else 'Cobro de orden de servicio', 'method': method,
                    'amount_cents': p['amount_cents'], 'document': p['order_code'], 'client': p['client'], 'actor': p['actor'], 'reference': p['reference'],
                    'bank': banking.label(acct) if acct else '', 'operation': p['operation_id'], 'voided': bool(p['voided_at']), 'state': 'anulado' if p['voided_at'] else state,
                    'state_label': 'Anulado: ' + p['void_reason'] if p['voided_at'] else note, 'order_id': p['order_id'], **_links(vouchers, transfers, ('pago', p['id']))})
    for p in c.execute("SELECT p.*,s.code sale_code,COALESCE(k.name,'') client,COALESCE(u.name,'') actor FROM license_sale_payments p JOIN license_sales s ON s.id=p.sale_id "
                       "LEFT JOIN clients k ON k.id=s.client_id LEFT JOIN users u ON u.id=p.created_by WHERE p.cash_session_id=? ORDER BY p.id", (sid,)):
        method = ((p['card_kind'] if 'card_kind' in p.keys() else '') or 'credito') if p['method'] == 'tarjeta' else p['method']  # crédito o débito, según el pago
        state, note = settle(method, ('licencia', p['id']))
        if p['method'] in ('transferencia', 'deposito') and p['status'] == 'confirmado':
            state, note = 'recibido', 'Confirmado en Licencias'
        out.append({'ref': 'LIC-%d' % p['id'], 'source': 'licencia', 'source_id': p['id'], 'at': p['created_at'], 'direction': 'ingreso', 'kind': 'venta_licencia',
                    'kind_label': 'Venta de licencias', 'method': method, 'amount_cents': p['amount_cents'], 'document': p['sale_code'], 'client': p['client'], 'actor': p['actor'],
                    'reference': p['reference'], 'bank': '', 'operation': '', 'voided': p['status'] == 'anulado', 'state': 'anulado' if p['status'] == 'anulado' else state,
                    'state_label': 'Anulado' if p['status'] == 'anulado' else note, 'sale_id': p['sale_id']})
    for a in c.execute("SELECT a.*,COALESCE(k.name,'') client,COALESCE(u.name,'') actor,COALESCE(f.code,'') proforma,COALESCE(f.client_name,'') payer FROM advances a LEFT JOIN clients k ON k.id=a.client_id "
                       "LEFT JOIN users u ON u.id=a.created_by LEFT JOIN proformas f ON f.id=a.proforma_id WHERE a.cash_session_id=? ORDER BY a.id", (sid,)):
        state, note = settle(a['method'], ('anticipo', a['id']))
        acct = accounts.get(a['bank_account_id'])
        out.append({'ref': a['code'], 'source': 'anticipo', 'source_id': a['id'], 'at': a['paid_at'], 'direction': 'ingreso', 'kind': 'anticipo', 'kind_label': 'Anticipo de cliente',
                    'method': a['method'], 'amount_cents': a['amount_cents'], 'document': a['proforma'], 'client': a['client'], 'actor': a['actor'], 'reference': a['reference'],
                    'bank': banking.label(acct) if acct else '', 'operation': a['operation_id'], 'voided': bool(a['voided_at']), 'state': 'anulado' if a['voided_at'] else state,
                    'state_label': 'Anulado: ' + a['void_reason'] if a['voided_at'] else note, 'proforma_id': a['proforma_id'], 'payer': a['payer'], **_links(vouchers, transfers, ('anticipo', a['id']))})
    for m in c.execute("SELECT m.*,COALESCE(k.name,'') client,COALESCE(u.name,'') actor FROM cash_movements m LEFT JOIN clients k ON k.id=m.client_id LEFT JOIN users u ON u.id=m.created_by "
                       "WHERE m.session_id=? ORDER BY m.id", (sid,)):
        acct = accounts.get(m['bank_account_id'])
        kinds = IN_KINDS if m['direction'] == 'ingreso' else OUT_KINDS
        if m['method'] == 'efectivo' or m['direction'] == 'egreso':
            state, note = 'recibido' if m['direction'] == 'ingreso' else 'pagado', 'Registrado en caja'
        else:
            state, note = 'pendiente', 'Por conciliar'
        if m['kind'] == 'retencion_recibida':
            state, note = 'documento', 'Comprobante de retención'
        out.append({'ref': 'CJM-%d' % m['id'], 'source': 'caja', 'source_id': m['id'], 'at': m['created_at'], 'direction': m['direction'], 'kind': m['kind'],
                    'kind_label': kinds.get(m['kind'], m['kind']), 'method': m['method'], 'amount_cents': m['amount_cents'], 'document': m['document'], 'concept': m['concept'],
                    'beneficiary': m['beneficiary'], 'client': m['client'], 'actor': m['actor'], 'reference': m['reference'], 'bank': banking.label(acct) if acct else '',
                    'authorized_by': m['authorized_by'], 'note': m['note'], 'has_file': bool(m['file_id']), 'operation': '', 'voided': bool(m['voided_at']),
                    'state': 'anulado' if m['voided_at'] else state, 'state_label': 'Anulado: ' + m['void_reason'] if m['voided_at'] else note})
    out.sort(key=lambda r: (r['at'], r['ref']))
    for r in out:
        r['method_label'] = METHODS.get(r['method'], r['method'])
    return out


def summary(c, session):
    """Totales calculados desde las operaciones registradas (nunca desde cifras de la interfaz)."""
    rows = _rows(c, session)
    live = [r for r in rows if not r['voided']]
    by_method = {m: {'in_cents': 0, 'out_cents': 0, 'count': 0} for m in METHODS}
    for r in live:
        if r['kind'] == 'retencion_recibida':
            continue
        slot = by_method[r['method']]
        slot['in_cents' if r['direction'] == 'ingreso' else 'out_cents'] += r['amount_cents']
        slot['count'] += 1
    cash_in, cash_out = by_method['efectivo']['in_cents'], by_method['efectivo']['out_cents']
    expected = session['opening_cents'] + cash_in - cash_out
    income = [r for r in live if r['direction'] == 'ingreso' and r['kind'] != 'retencion_recibida']
    outgo = [r for r in live if r['direction'] == 'egreso']
    received = sum(r['amount_cents'] for r in income if r['state'] == 'recibido')
    pending = [r for r in live if r['state'] == 'pendiente']
    groups = {}
    for r in income:
        groups.setdefault(r['kind'], {'label': r['kind_label'], 'cents': 0, 'count': 0})
        groups[r['kind']]['cents'] += r['amount_cents']
        groups[r['kind']]['count'] += 1
    out_groups = {}
    for r in outgo:
        out_groups.setdefault(r['kind'], {'label': r['kind_label'], 'cents': 0, 'count': 0})
        out_groups[r['kind']]['cents'] += r['amount_cents']
        out_groups[r['kind']]['count'] += 1
    vouchers = [dict(v) for v in c.execute('SELECT * FROM card_vouchers WHERE cash_session_id=? ORDER BY id', (session['id'],))]
    transfers = [dict(t, account=banking.label(c.execute('SELECT * FROM bank_accounts WHERE id=?', (t['bank_account_id'],)).fetchone(), masked=True))
                 for t in c.execute('SELECT * FROM bank_transfers WHERE payment_id IN (SELECT id FROM order_payments WHERE cash_session_id=?) OR advance_id IN (SELECT id FROM advances WHERE cash_session_id=?) ORDER BY id',
                                    (session['id'], session['id']))]
    adjustments = [dict(a) for a in c.execute("SELECT a.*,COALESCE(u.name,'') actor FROM cash_adjustments a LEFT JOIN users u ON u.id=a.created_by WHERE a.session_id=? ORDER BY a.id", (session['id'],))]
    cash = [r for r in live if r['method'] == 'efectivo' and r['kind'] != 'retencion_recibida']
    refunds = ('devolucion', 'devolucion_anticipo', 'reembolso', 'nota_credito')
    breakdown = {'opening_cents': session['opening_cents'],
                 'sales_cents': sum(r['amount_cents'] for r in cash if r['direction'] == 'ingreso' and r['kind'] != 'otro_ingreso'),
                 'other_in_cents': sum(r['amount_cents'] for r in cash if r['direction'] == 'ingreso' and r['kind'] == 'otro_ingreso'),
                 'out_cents': sum(r['amount_cents'] for r in cash if r['direction'] == 'egreso' and r['kind'] not in refunds),
                 'refunds_cents': sum(r['amount_cents'] for r in cash if r['direction'] == 'egreso' and r['kind'] in refunds)}
    breakdown['expected_cents'] = breakdown['opening_cents'] + breakdown['sales_cents'] + breakdown['other_in_cents'] - breakdown['out_cents'] - breakdown['refunds_cents']
    accounts = {}
    for t in transfers:
        slot = accounts.setdefault(t['account'], {'account': t['account'], 'transfer_cents': 0, 'deposit_cents': 0, 'count': 0})
        slot['deposit_cents' if t.get('method') == 'deposito' else 'transfer_cents'] += t['amount_cents']
        slot['count'] += 1
    collections = {'cash_cents': by_method['efectivo']['in_cents'], 'transfer_cents': by_method['transferencia']['in_cents'], 'deposit_cents': by_method['deposito']['in_cents'],
                   'card_cents': by_method['debito']['in_cents'] + by_method['credito']['in_cents'], 'datafast_cents': sum(v['amount_cents'] for v in vouchers if v['status'] not in ('rechazada', 'reversada')),
                   'other_cents': by_method['cheque']['in_cents'] + by_method['otro']['in_cents']}
    collections['total_cents'] = sum(v for k, v in collections.items() if k != 'datafast_cents')
    return {'rows': rows, 'by_method': by_method, 'opening_cents': session['opening_cents'], 'cash_breakdown': breakdown, 'by_account': list(accounts.values()), 'collections': collections, 'cash_in_cents': cash_in, 'cash_out_cents': cash_out, 'expected_cash_cents': expected,
            'income_cents': sum(r['amount_cents'] for r in income), 'outgo_cents': sum(r['amount_cents'] for r in outgo), 'received_cents': received,
            'pending_cents': sum(r['amount_cents'] for r in income if r['state'] == 'pendiente'), 'pending': [{'ref': r['ref'], 'label': r['kind_label'], 'state_label': r['state_label'],
                                                                                                                'amount_cents': r['amount_cents'], 'method_label': r['method_label']} for r in pending],
            'income_groups': groups, 'outgo_groups': out_groups, 'operations': len(live), 'vouchers': vouchers, 'transfers': transfers, 'adjustments': adjustments,
            'adjusted_cents': sum(a['amount_cents'] for a in adjustments), 'general': general_data(c, session, rows)}


def _window(session, closing):
    end = closing['closed_at'] if closing else '9999'
    return session['opened_at'], end


def general_data(c, session, rows):
    """DATOS GENERALES DEL CIERRE: solo transacciones reales del período de la sesión. Lo que el sistema todavía no registra (retenciones de
    clientes como módulo propio) sale de los registros de caja; nada se escribe a mano."""
    closing = c.execute('SELECT closed_at FROM cash_session_closings WHERE session_id=?', (session['id'],)).fetchone()
    start, end = _window(session, closing)
    live = [r for r in rows if not r['voided']]
    notes = c.execute("SELECT COUNT(*),COALESCE(SUM(total_cents),0) FROM credit_notes WHERE status='pendiente' AND emitted_at>=? AND emitted_at<=?", (start, end)).fetchone()
    invoices = c.execute("SELECT id,total_cents,discount_cents FROM invoices WHERE status IN ('pendiente','enviado','autorizado') AND emitted_at>=? AND emitted_at<=?", (start, end)).fetchall()
    credit = {r['invoice_id']: r['cents'] for r in c.execute("SELECT invoice_id,SUM(amount_cents) cents FROM invoice_payments WHERE method='credito' GROUP BY invoice_id")}
    voided = c.execute("SELECT COUNT(DISTINCT invoice_id) FROM credit_notes WHERE status='pendiente' AND scope='total' AND emitted_at>=? AND emitted_at<=?", (start, end)).fetchone()[0]
    from advance_center import refunded_sql
    net_advance = 'a.amount_cents-' + refunded_sql(c)
    applied = c.execute(
        'SELECT COUNT(*),COALESCE(SUM(' + net_advance + '),0) FROM advances a '
        'JOIN proformas f ON f.id=a.proforma_id JOIN invoices i ON i.id=f.invoice_id '
        "WHERE a.voided_at='' AND " + net_advance + ">0 AND i.status IN ('pendiente','enviado','autorizado') "
        'AND i.emitted_at>=? AND i.emitted_at<=?', (start, end),
    ).fetchone()
    recovered = [r for r in live if r['source'] == 'orden' and r['direction'] == 'ingreso' and c.execute(
        "SELECT 1 FROM invoices i JOIN order_payments p ON p.order_id=i.order_id WHERE p.id=? AND i.status IN ('pendiente','enviado','autorizado') AND i.emitted_at<=?", (r['source_id'], r['at'])).fetchone()]
    pick = lambda kinds, direction=None: [r for r in live if r['kind'] in kinds and (direction is None or r['direction'] == direction)]
    total_sales = sum(i['total_cents'] for i in invoices)
    credit_sales = sum(credit.get(i['id'], 0) for i in invoices)
    return [
        ('Notas de crédito', notes[0], notes[1]), ('Anticipos recibidos', len(pick(('anticipo',))), sum(r['amount_cents'] for r in pick(('anticipo',)))),
        ('Anticipos aplicados', applied[0], applied[1]), ('Ventas realizadas (facturas emitidas)', len(invoices), total_sales),
        ('Ventas al contado', len([i for i in invoices if not credit.get(i['id'])]), total_sales - credit_sales), ('Ventas a crédito', len([i for i in invoices if credit.get(i['id'])]), credit_sales),
        ('Facturas emitidas', len(invoices), total_sales), ('Facturas anuladas (nota de crédito total)', voided, None),
        ('Retenciones recibidas', len(pick(('retencion_recibida',))), sum(r['amount_cents'] for r in pick(('retencion_recibida',)))),
        ('Retenciones aplicadas', len(pick(('retencion',), 'egreso')), sum(r['amount_cents'] for r in pick(('retencion',), 'egreso'))),
        ('Cruces con facturas (anticipos aplicados)', applied[0], applied[1]), ('Cuentas por cobrar generadas', len([i for i in invoices if credit.get(i['id'])]), credit_sales),
        ('Cuentas por cobrar recuperadas', len(recovered), sum(r['amount_cents'] for r in recovered)),
        ('Devoluciones registradas', len(pick(('devolucion', 'devolucion_anticipo', 'reembolso'))), sum(r['amount_cents'] for r in pick(('devolucion', 'devolucion_anticipo', 'reembolso')))),
        ('Descuentos aplicados en facturas', len([i for i in invoices if i['discount_cents']]), sum(i['discount_cents'] for i in invoices)),
        ('Total de operaciones del período', len(live), None)]


def view(c, user, session_id):
    s = _session(c, session_id)
    if not _can_see(user, s):
        raise CashError('Solo puedes ver tu propia caja.', 403)
    reg = c.execute('SELECT name FROM cash_registers WHERE id=?', (s['register_id'],)).fetchone()
    names = {r['id']: r['name'] for r in c.execute('SELECT id,name FROM users')}
    counts = {r['stage']: dict(r, counts=json.loads(r['counts'])) for r in c.execute('SELECT * FROM cash_counts WHERE session_id=?', (s['id'],))}
    closing = c.execute('SELECT * FROM cash_session_closings WHERE session_id=?', (s['id'],)).fetchone()
    data = summary(c, s)
    closing = dict(closing, summary=json.loads(closing['summary']), counts=json.loads(closing['counts'])) if closing else None
    events = [dict(r) for r in c.execute("SELECT event,detail,actor,created_at FROM payment_events WHERE entity='sesion' AND entity_id=? ORDER BY id DESC", (s['id'],))]
    fund_next = None
    if closing and closing['reserved_cents']:
        taken = c.execute("SELECT id,opened_at,fund_received_by FROM cash_sessions WHERE fund_from_session_id=? AND status!='anulada'", (s['id'],)).fetchone()
        fund_next = {'reserved_cents': closing['reserved_cents'], 'received': bool(taken), 'received_by': taken['fund_received_by'] if taken else '', 'session': ('CJ-%06d' % taken['id']) if taken else ''}
    return {'session': dict(s, code=code_of(s), register=reg['name'] if reg else '', cashier=names.get(s['cashier_id'], ''), opened_by_name=names.get(s['opened_by'], ''),
                            status_label=STATUS[s['status']], reviewed_by_name=names.get(s['reviewed_by'], ''), voided_by_name=names.get(s['voided_by'], '')),
            'summary': data, 'counts': counts, 'closing': closing, 'events': events, 'fund_next': fund_next, 'can_admin': is_admin(user), 'is_cashier': s['cashier_id'] == user['id'],
            'reopen': reopen_info(c, s['id']), 'reopen_block': reopen_check(c, s, _now()) if is_admin(user) and s['status'] in CLOSED else None}


def state(c, user, now):
    """Estado actual para la pantalla de caja: cajas, sesión abierta de cada una, fondo pendiente e incidencias."""
    regs = []
    for r in registers(c):
        s = c.execute("SELECT * FROM cash_sessions WHERE register_id=? AND status IN ('abierta','arqueo')", (r['id'],)).fetchone()
        last = c.execute("SELECT id,status FROM cash_sessions WHERE register_id=? AND status NOT IN ('abierta','arqueo') ORDER BY id DESC LIMIT 1", (r['id'],)).fetchone()
        cashier = c.execute('SELECT name FROM users WHERE id=?', (s['cashier_id'],)).fetchone()['name'] if s else ''
        regs.append({**r, 'session': {'id': s['id'], 'code': code_of(s), 'status': s['status'], 'status_label': STATUS[s['status']], 'cashier': cashier, 'cashier_id': s['cashier_id'],
                                      'opened_at': s['opened_at'], 'shift': s['shift']} if s else None,
                     'last': {'id': last['id'], 'code': 'CJ-%06d' % last['id'], 'status': last['status'], 'status_label': STATUS[last['status']]} if last else None,
                     'pending_fund': pending_fund(c, r['id'])})
    users = [dict(u) for u in c.execute("SELECT id,name FROM users WHERE active=1 AND role IN ('administrador','tecnico') ORDER BY name")] if is_admin(user) else []
    return {'registers': regs, 'shifts': list(SHIFTS), 'suggested_shift': suggested_shift(now), 'denominations': denominations(c), 'in_kinds': IN_KINDS, 'out_kinds': {k: v for k, v in OUT_KINDS.items() if k not in LINKED_OUT}, 'admin_out': list(ADMIN_OUT), 'methods': METHODS,
            'accounts': banking.listing(c, active_only=True), 'users': users, 'incidents': incidents(c), 'can_admin': is_admin(user), 'me': user['id'],
            'me_name': user['name'], 'next_code': 'CJ-%06d' % next_id(c, 'cash_sessions'), 'indicators': indicators(c, now), **{k: v for k, v in settings(c).items() if k != 'updated_at'}}


def incidents(c):
    """Cobros registrados sin una caja abierta (después de empezar a usar sesiones): quedan para asignarlos a una sesión."""
    first = c.execute('SELECT MIN(opened_at) FROM cash_sessions').fetchone()[0]
    if not first:
        return []
    return [{'ref': 'PAG-%d' % r['id'], 'id': r['id'], 'order': r['code'], 'amount_cents': r['amount_cents'], 'method': r['method'], 'at': r['created_at'], 'actor': r['actor']}
            for r in c.execute("SELECT p.id,p.amount_cents,p.method,p.created_at,o.code,COALESCE(u.name,'') actor FROM order_payments p JOIN orders o ON o.id=p.order_id LEFT JOIN users u ON u.id=p.created_by "
                               "WHERE p.cash_session_id IS NULL AND p.voided_at IS NULL AND p.created_at>=? ORDER BY p.id", (first,))]


def assign_incident(c, user, data, now):
    if not is_admin(user):
        raise CashError('Solo administración asigna cobros a una sesión.', 403)
    pid, sid = str(data.get('payment_id', '')), str(data.get('session_id', ''))
    s = _session(c, sid)
    if s['status'] not in OPEN:
        raise CashError('Solo se asigna a una caja abierta.', 409)
    row = c.execute('SELECT id,cash_session_id FROM order_payments WHERE id=?', (pid,)).fetchone() if pid.isdigit() else None
    if not row or row['cash_session_id']:
        raise CashError('Cobro no disponible.', 404)
    c.execute('UPDATE order_payments SET cash_session_id=? WHERE id=?', (s['id'], row['id']))
    event(c, 'sesion', s['id'], 'cobro_asignado', 'Cobro PAG-%d registrado sin caja abierta, asignado a esta sesión.' % row['id'], user, now)


def indicators(c, now):
    today = now.date().isoformat()
    open_rows = c.execute("SELECT * FROM cash_sessions WHERE status IN ('abierta','arqueo')").fetchall()
    available, electronic, outgo, received, pending_rec = 0, 0, 0, 0, 0
    for s in open_rows:
        d = summary(c, s)
        available += d['expected_cash_cents']
        electronic += sum(v['in_cents'] for k, v in d['by_method'].items() if k != 'efectivo')
        outgo += d['outgo_cents']
        received += d['received_cents']
        pending_rec += len(d['pending'])
    sales = c.execute("SELECT COUNT(*),COALESCE(SUM(total_cents),0) FROM invoices WHERE status IN ('pendiente','enviado','autorizado') AND substr(emitted_at,1,10)=?", (today,)).fetchone()
    import equipment
    # «Entregado» no es «pagado»: una orden entregada con saldo sigue por cobrar hasta que se pague.
    dues = c.execute('SELECT COALESCE(SUM(MAX(' + equipment.BUDGET + '-' + equipment.PAID + ',0)),0) FROM orders o').fetchone()[0]
    closed = c.execute("SELECT COUNT(*) FROM cash_session_closings WHERE substr(closed_at,1,10)=?", (today,)).fetchone()[0]
    diff = c.execute("SELECT COALESCE(SUM(k.difference_cents),0) FROM cash_session_closings k JOIN cash_sessions s ON s.id=k.session_id WHERE s.status!='anulada'").fetchone()[0]
    transfers = c.execute("SELECT COUNT(*) FROM bank_transfers WHERE status='pendiente'").fetchone()[0]
    cards = c.execute("SELECT COUNT(*) FROM card_vouchers WHERE status IN ('registrada','autorizada','pendiente_liquidacion')").fetchone()[0]
    return {'sales_count': sales[0], 'sales_cents': sales[1], 'received_cents': received, 'cash_available_cents': available, 'electronic_cents': electronic, 'outgo_cents': outgo,
            'receivable_cents': dues, 'closings_today': closed, 'open_registers': len(open_rows), 'difference_cents': diff, 'pending_reconciliation': transfers + cards + pending_rec}


# ---- Movimientos ----------------------------------------------------------------------------------------------------------

def add_movement(c, user, data, now, file_id=None, linked=False):
    s = _session(c, data.get('session_id'))
    if not (is_admin(user) or s['cashier_id'] == user['id']):
        raise CashError('Solo el cajero de esta sesión o administración registran movimientos.', 403)
    if s['status'] != 'abierta':
        raise CashError('La caja no está abierta: %s.' % STATUS[s['status']].lower(), 409)
    key = str(data.get('request_key', '') or '').strip()
    if key and not re.fullmatch(r'[A-Za-z0-9-]{16,64}', key):
        raise CashError('Solicitud no válida. Recarga la página.', 400)
    if key:
        same = c.execute('SELECT id,session_id,amount_cents FROM cash_movements WHERE request_key=?', (key,)).fetchone()
        if same:
            return same['id'], True
    direction = str(data.get('direction', ''))
    kinds = IN_KINDS if direction == 'ingreso' else OUT_KINDS if direction == 'egreso' else None
    if not kinds:
        raise CashError('Indica si es un ingreso o un egreso.', 400, {'direction': 'Opción no válida.'})
    kind = str(data.get('kind', ''))
    if kind not in kinds:
        raise CashError('Elige el tipo.', 400, {'kind': 'Tipo no válido.'})
    if direction == 'egreso' and kind in LINKED_OUT and not linked:
        raise CashError('Este egreso se registra desde su módulo (Cobertura PC-DOCTOR del presupuesto).', 400, {'kind': 'Tipo no válido.'})
    if direction == 'egreso' and kind in ADMIN_OUT and not is_admin(user):
        raise CashError('Este egreso requiere autorización administrativa: debe registrarlo administración.', 403, {'kind': 'Requiere administración.'})
    method = str(data.get('method', ''))
    if method not in METHODS:
        raise CashError('Elige el método.', 400, {'method': 'Método no válido.'})
    amount = cents_of(data.get('amount', ''))
    concept = _text(data, 'concept', 200, 3, 'El concepto')
    beneficiary = _text(data, 'beneficiary', 160, 3 if direction == 'egreso' else 0, 'El beneficiario')
    document = _text(data, 'document', 60, 0, 'El documento')
    reference = _text(data, 'reference', 60, 0, 'La referencia')
    note = _text(data, 'note', 300, 0, 'La observación')
    account = None
    if method in ('transferencia', 'deposito') or kind == 'deposito_banco':
        try:
            account = banking.get(c, data.get('bank_account_id'), active=True)
        except banking.BankError:
            raise CashError('Elige la cuenta bancaria.', 400, {'bank_account_id': 'Cuenta no disponible.'})
        if not reference:
            raise CashError('Indica la referencia bancaria.', 400, {'reference': 'Referencia obligatoria.'})
    if kind == 'deposito_banco' and method != 'efectivo':
        raise CashError('Un depósito desde caja sale en efectivo.', 400, {'method': 'Usa efectivo.'})
    if direction == 'egreso' and method == 'efectivo':
        available = summary(c, s)['expected_cash_cents']
        if amount > available:
            raise CashError('No hay suficiente efectivo en caja (%s disponibles).' % usd(available), 409, {'amount': 'Supera el efectivo disponible.'})
    client = str(data.get('client_id', '') or '')
    client_id = int(client) if client.isdigit() and c.execute('SELECT 1 FROM clients WHERE id=?', (int(client),)).fetchone() else None
    authorized = user['name'] if (direction == 'egreso' and kind in ADMIN_OUT) else ''
    mid = c.execute('INSERT INTO cash_movements(session_id,direction,kind,method,amount_cents,concept,beneficiary,client_id,document,reference,bank_account_id,authorized_by,note,file_id,request_key,created_by,created_at) '
                    'VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)', (s['id'], direction, kind, method, amount, concept, beneficiary, client_id, document, reference, account['id'] if account else None,
                                                                 authorized, note, file_id, key or None, user['id'], stamp(now))).lastrowid
    event(c, 'sesion', s['id'], 'movimiento', '%s CJM-%d: %s · %s · %s%s.' % ('Ingreso' if direction == 'ingreso' else 'Egreso', mid, kinds[kind], METHODS[method], usd(amount),
                                                                              (' · autorizado por ' + authorized) if authorized else ''), user, now)
    return mid, False


def void_movement(c, user, data, now):
    if not is_admin(user):
        raise CashError('Solo administración anula movimientos de caja.', 403)
    row = c.execute('SELECT * FROM cash_movements WHERE id=?', (str(data.get('movement_id', '')),)).fetchone() if str(data.get('movement_id', '')).isdigit() else None
    if not row:
        raise CashError('Movimiento no encontrado.', 404)
    if row['voided_at']:
        raise CashError('Ese movimiento ya estaba anulado.', 409)
    s = _session(c, row['session_id'])
    if s['status'] not in OPEN:
        raise CashError('La sesión ya se cerró: registra un ajuste posterior con su motivo.', 409)
    reason = _text(data, 'reason', 300, 10, 'El motivo de la anulación')
    c.execute('UPDATE cash_movements SET voided_at=?,voided_by=?,void_reason=? WHERE id=?', (stamp(now), user['id'], reason, row['id']))
    event(c, 'sesion', s['id'], 'movimiento_anulado', 'Movimiento CJM-%d anulado: %s' % (row['id'], reason), user, now)


# ---- Arqueo y cierre ------------------------------------------------------------------------------------------------------

def save_count(c, user, data, now):
    """Guarda el arqueo de cierre como borrador (la caja pasa a «En proceso de arqueo») o vuelve a la caja abierta."""
    s = _session(c, data.get('session_id'))
    if not (is_admin(user) or s['cashier_id'] == user['id']):
        raise CashError('Solo el cajero de esta sesión o administración hacen el arqueo.', 403)
    if s['status'] not in OPEN:
        raise CashError('La caja no está abierta.', 409)
    if str(data.get('action', '')) == 'resume':
        c.execute("UPDATE cash_sessions SET status='abierta' WHERE id=? AND status='arqueo'", (s['id'],))
        event(c, 'sesion', s['id'], 'arqueo_pausado', 'Se volvió a la caja abierta; el arqueo queda como borrador.', user, now)
        return None
    count = count_of(c, data.get('counts', '[]'))
    c.execute('INSERT INTO cash_counts(session_id,stage,counts,coins_cents,bills_cents,total_cents,final,updated_at,updated_by) VALUES (?,?,?,?,?,?,0,?,?) '
              'ON CONFLICT(session_id,stage) DO UPDATE SET counts=excluded.counts,coins_cents=excluded.coins_cents,bills_cents=excluded.bills_cents,total_cents=excluded.total_cents,'
              'updated_at=excluded.updated_at,updated_by=excluded.updated_by', (s['id'], 'cierre', json.dumps(count['rows']), count['coins_cents'], count['bills_cents'], count['total_cents'], stamp(now), user['id']))
    if s['status'] == 'abierta':
        c.execute("UPDATE cash_sessions SET status='arqueo' WHERE id=? AND status='abierta'", (s['id'],))
    event(c, 'sesion', s['id'], 'arqueo_borrador', 'Arqueo guardado como borrador: %s contados.' % usd(count['total_cents']), user, now)
    return count


def difference_type(cents):
    return 'cuadrado' if cents == 0 else 'sobrante' if cents > 0 else 'faltante'


def close(c, user, data, now):
    """Cierre definitivo. Transacción única: comprueba el estado, guarda la foto inmutable y cambia el estado en la misma operación."""
    s = _session(c, data.get('session_id'))
    if not (is_admin(user) or s['cashier_id'] == user['id']):
        raise CashError('Solo el cajero de esta sesión o administración cierran la caja.', 403)
    if s['status'] not in OPEN:
        raise CashError('No se puede cerrar: la caja no está abierta (%s).' % STATUS[s['status']].lower(), 409)
    if c.execute('SELECT 1 FROM cash_session_closings WHERE session_id=?', (s['id'],)).fetchone():
        raise CashError('Esta caja ya tiene un cierre registrado.', 409)
    count = count_of(c, data.get('counts', '[]'))
    data_sum = summary(c, s)
    expected = data_sum['expected_cash_cents']
    difference = count['total_cents'] - expected
    reason = _text(data, 'difference_reason', 300, 10 if difference else 0, 'La explicación de la diferencia')
    reserved = cents_of(data.get('reserved', '0') or '0', 'reserved', allow_zero=True)
    if reserved > count['total_cents']:
        raise CashError('No se puede reservar más efectivo del contado (%s).' % usd(count['total_cents']), 400, {'reserved': 'Supera el efectivo contado.'})
    withdrawn = count['total_cents'] - reserved
    delivered_to = _text(data, 'delivered_to', 120, 5 if withdrawn else 0, 'Quién recibe el efectivo entregado')
    note = _text(data, 'note', 500, 0, 'Las observaciones')
    if str(data.get('confirm', '')) not in ('1', 'true', 'on'):
        raise CashError('Confirma expresamente el cierre.', 400, {'confirm': 'Confirmación obligatoria.'})
    confirmed = _text(data, 'confirmed_name', 120, 5, 'El nombre de quien confirma')
    limit = settings(c)['difference_limit_cents']
    status = 'cerrada' if difference == 0 else 'cerrada_diferencia' if abs(difference) <= limit else 'revision'
    snapshot = {k: v for k, v in data_sum.items() if k != 'rows'}
    snapshot['rows'] = data_sum['rows']
    if withdrawn:
        snapshot['delivery'] = {
            'method': _text(data, 'delivery_method', 80, 0, 'El medio de entrega'),
            'reference': _text(data, 'delivery_reference', 120, 0, 'El comprobante de entrega'),
            'at': stamp(now),
        }
    try:
        c.execute('INSERT INTO cash_session_closings(session_id,closed_at,closed_by,confirmed_name,expected_cash_cents,counted_cash_cents,difference_cents,difference_reason,reserved_cents,'
                  'withdrawn_cents,delivered_by,delivered_to,summary,counts,note) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)',
                  (s['id'], stamp(now), user['id'], confirmed, expected, count['total_cents'], difference, reason, reserved, withdrawn, user['name'], delivered_to,
                   json.dumps(snapshot, ensure_ascii=False), json.dumps(count['rows']), note))
    except sqlite3.IntegrityError:
        raise CashError('Esta caja ya se cerró en otra sesión.', 409)
    changed = c.execute("UPDATE cash_sessions SET status=? WHERE id=? AND status IN ('abierta','arqueo')", (status, s['id'])).rowcount
    if changed != 1:
        raise CashError('El estado de la caja cambió mientras se cerraba. Recarga la página.', 409)
    c.execute('INSERT INTO cash_counts(session_id,stage,counts,coins_cents,bills_cents,total_cents,final,updated_at,updated_by) VALUES (?,?,?,?,?,?,1,?,?) '
              'ON CONFLICT(session_id,stage) DO UPDATE SET counts=excluded.counts,coins_cents=excluded.coins_cents,bills_cents=excluded.bills_cents,total_cents=excluded.total_cents,final=1,'
              'updated_at=excluded.updated_at,updated_by=excluded.updated_by', (s['id'], 'cierre', json.dumps(count['rows']), count['coins_cents'], count['bills_cents'], count['total_cents'], stamp(now), user['id']))
    event(c, 'sesion', s['id'], 'cierre', 'Cierre: esperado %s, contado %s, diferencia %s (%s); reservado para el siguiente turno %s, entregado %s%s.' % (
        usd(expected), usd(count['total_cents']), usd(difference), difference_type(difference), usd(reserved), usd(withdrawn), (' a ' + delivered_to) if withdrawn else ''), user, now)
    return {'status': status, 'difference_cents': difference, 'expected_cents': expected, 'counted_cents': count['total_cents']}


def review(c, user, data, now):
    if not is_admin(user):
        raise CashError('Solo administración revisa las diferencias de caja.', 403)
    s = _session(c, data.get('session_id'))
    if s['status'] != 'revision':
        raise CashError('Esta caja no está pendiente de revisión.', 409)
    note = _text(data, 'review_note', 300, 10, 'La observación de la revisión')
    c.execute("UPDATE cash_sessions SET status='cerrada_diferencia',reviewed_by=?,reviewed_at=?,review_note=? WHERE id=? AND status='revision'", (user['id'], stamp(now), note, s['id']))
    event(c, 'sesion', s['id'], 'revision', 'Diferencia revisada y aprobada por administración: ' + note, user, now)


def adjust(c, user, data, now):
    if not is_admin(user):
        raise CashError('Solo administración registra ajustes posteriores.', 403)
    s = _session(c, data.get('session_id'))
    if s['status'] in OPEN or s['status'] == 'anulada':
        raise CashError('Los ajustes se registran sobre una caja cerrada.', 409)
    sign = -1 if str(data.get('sign', '+')) == '-' else 1
    amount = cents_of(data.get('amount', '')) * sign
    reason = _text(data, 'reason', 300, 10, 'El motivo del ajuste')
    aid = c.execute('INSERT INTO cash_adjustments(session_id,amount_cents,reason,created_by,created_at) VALUES (?,?,?,?,?)', (s['id'], amount, reason, user['id'], stamp(now))).lastrowid
    event(c, 'sesion', s['id'], 'ajuste', 'Ajuste posterior %s: %s (el cierre original no cambia).' % (usd(amount), reason), user, now)
    return aid


def void_session(c, user, data, now):
    if not is_admin(user):
        raise CashError('Solo administración anula una sesión de caja.', 403)
    s = _session(c, data.get('session_id'))
    if s['status'] not in OPEN:
        raise CashError('Solo se anula una caja abierta sin operaciones; una caja cerrada se corrige con ajustes.', 409)
    if [r for r in _rows(c, s) if not r['voided']]:
        raise CashError('La caja tiene operaciones registradas: ciérrala con su arqueo.', 409)
    reason = _text(data, 'reason', 300, 10, 'El motivo de la anulación')
    c.execute("UPDATE cash_sessions SET status='anulada',voided_by=?,voided_at=?,void_reason=? WHERE id=?", (user['id'], stamp(now), reason, s['id']))
    event(c, 'sesion', s['id'], 'anulada', 'Sesión anulada por administración: ' + reason, user, now)


def _figures(c, session, closing_summary):
    """Cifras de una sesión para el historial. Una caja cerrada usa la foto guardada en su cierre (inmutable: lo que se anule o corrija después
    no reescribe el cierre, va en ajustes); una abierta, sus operaciones actuales. Separa el efectivo del cajón de los cobros electrónicos."""
    snap = None
    if closing_summary:
        try:
            snap = json.loads(closing_summary)
        except ValueError:
            snap = None
    if not snap or 'by_method' not in snap or 'income_cents' not in snap:
        snap = summary(c, session)
    cash = snap['by_method'].get('efectivo') or {}
    return {'income_cents': snap['income_cents'], 'outgo_cents': snap['outgo_cents'], 'cash_in_cents': cash.get('in_cents', 0), 'cash_out_cents': cash.get('out_cents', 0),
            'electronic_in_cents': snap['income_cents'] - cash.get('in_cents', 0), 'electronic_out_cents': snap['outgo_cents'] - cash.get('out_cents', 0),
            'methods': [k for k, v in snap['by_method'].items() if v.get('count')],
            'by_in': {k: v.get('in_cents', 0) for k, v in snap['by_method'].items() if v.get('in_cents')}}


def _fold(text):
    """Minúsculas y sin tildes, para buscar «Pérez» escribiendo «perez»."""
    import unicodedata
    return ''.join(ch for ch in unicodedata.normalize('NFD', str(text or '').lower()) if unicodedata.category(ch) != 'Mn')


def history(c, user, f):
    """HISTORIAL Y AUDITORÍA DE CAJAS: un cajero ve sus sesiones; administración, todas. Filtros por fecha, cajero, caja, estado (o «ajustada»: con
    ajustes posteriores), tipo de diferencia y método. Los indicadores se calculan con las mismas filas filtradas."""
    where, args = ['1=1'], []
    if not is_admin(user):
        where.append('s.cashier_id=?')
        args.append(user['id'])
    elif str(f.get('cashier', '')).isdigit():
        where.append('s.cashier_id=?')
        args.append(int(f['cashier']))
    if str(f.get('register', '')).isdigit():
        where.append('s.register_id=?')
        args.append(int(f['register']))
    if f.get('status') in STATUS:
        where.append('s.status=?')
        args.append(f['status'])
    elif f.get('status') == 'ajustada':
        where.append('EXISTS (SELECT 1 FROM cash_adjustments a WHERE a.session_id=s.id)')
    for key, op in (('from', '>='), ('to', '<=')):
        if re.fullmatch(r'\d{4}-\d{2}-\d{2}', str(f.get(key, ''))):
            where.append('substr(s.opened_at,1,10)' + op + '?')
            args.append(f[key])
    if f.get('difference') in ('cuadrado', 'sobrante', 'faltante', 'con'):
        where.append({'cuadrado': 'k.difference_cents=0', 'sobrante': 'k.difference_cents>0', 'faltante': 'k.difference_cents<0', 'con': 'k.difference_cents!=0'}[f['difference']])
    if f.get('shift') in SHIFTS:
        where.append('s.shift=?')
        args.append(f['shift'])
    needle = _fold(str(f.get('q', ''))[:60].strip())
    adjusted = {r[0]: (r[1], r[2]) for r in c.execute('SELECT session_id,COUNT(*),SUM(amount_cents) FROM cash_adjustments GROUP BY session_id')}
    rows = []
    for r in c.execute("SELECT s.*,g.name register,u.name cashier,COALESCE(v.name,'') reviewer,k.closed_at,k.expected_cash_cents,k.counted_cash_cents,k.difference_cents,k.summary closing_summary "
                       "FROM cash_sessions s JOIN cash_registers g ON g.id=s.register_id JOIN users u ON u.id=s.cashier_id LEFT JOIN users v ON v.id=s.reviewed_by "
                       "LEFT JOIN cash_session_closings k ON k.session_id=s.id WHERE " + ' AND '.join(where) + ' ORDER BY s.id DESC LIMIT 300', args):
        if needle and needle not in _fold(code_of(r)) and needle not in _fold(r['cashier']):
            continue
        d = _figures(c, r, r['closing_summary'])
        if f.get('method') in METHODS and f['method'] not in d['methods']:
            continue
        count, cents = adjusted.get(r['id'], (0, 0))
        rows.append({'id': r['id'], 'code': code_of(r), 'register': r['register'], 'cashier': r['cashier'], 'shift': r['shift'], 'opened_at': r['opened_at'], 'closed_at': r['closed_at'] or '',
                     'opening_cents': r['opening_cents'], 'income_cents': d['income_cents'], 'outgo_cents': d['outgo_cents'], 'cash_in_cents': d['cash_in_cents'],
                     'cash_out_cents': d['cash_out_cents'], 'electronic_in_cents': d['electronic_in_cents'], 'electronic_out_cents': d['electronic_out_cents'],
                     'expected_cents': r['expected_cash_cents'] if r['expected_cash_cents'] is not None else summary(c, r)['expected_cash_cents'], 'counted_cents': r['counted_cash_cents'],
                     'difference_cents': r['difference_cents'], 'difference_type': difference_type(r['difference_cents']) if r['difference_cents'] is not None else '',
                     'status': r['status'], 'status_label': STATUS[r['status']], 'authorized_by': r['reviewer'], 'adjustments': count, 'adjusted_cents': cents or 0,
                     'by_method_in': d['by_in']})
    live = [r for r in rows if r['status'] != 'anulada']
    totals = {'count': len(rows), 'ok': sum(1 for r in rows if r['status'] == 'cerrada'), 'with_difference': sum(1 for r in live if r['difference_cents']),
              'review': sum(1 for r in rows if r['status'] == 'revision'), 'adjusted': sum(1 for r in rows if r['adjustments']), 'open': sum(1 for r in rows if r['status'] in OPEN),
              'income_cents': sum(r['income_cents'] for r in live), 'outgo_cents': sum(r['outgo_cents'] for r in live),
              'cash_in_cents': sum(r['cash_in_cents'] for r in live), 'electronic_in_cents': sum(r['electronic_in_cents'] for r in live),
              'voided': sum(1 for r in rows if r['status'] == 'anulada'), 'adjusted_total_cents': sum(r['adjusted_cents'] for r in rows),
              # Desglose de entradas por método (mismas filas vivas; cada cobro cuenta una sola vez: la suma coincide con el total de entradas).
              'by_method_in': {m: sum(r['by_method_in'].get(m, 0) for r in live) for m in METHODS}}
    return {'rows': rows, 'totals': totals, 'limit': 300, 'statuses': {**STATUS, 'ajustada': 'Con ajustes posteriores'}, 'registers': registers(c, False), 'methods': METHODS, 'shifts': list(SHIFTS),
            'cashiers': [dict(u) for u in c.execute("SELECT id,name FROM users WHERE role IN ('administrador','tecnico') ORDER BY name")] if is_admin(user) else []}


HISTORY_COLUMNS = ('Cierre', 'Apertura', 'Cierre (fecha)', 'Responsable', 'Caja', 'Turno', 'Fondo inicial', 'Entradas', 'Entradas en efectivo', 'Entradas electrónicas', 'Salidas',
                   'Efectivo esperado', 'Efectivo contado', 'Diferencia', 'Estado', 'Ajustes posteriores', 'Autorizó')


def history_csv(data):
    """Exportación de las filas filtradas del historial (separador «;», importes con coma decimal, sin fórmulas al abrir en Excel)."""
    import csv
    import io
    money = lambda cents: '' if cents is None else ('-' if cents < 0 else '') + '%d,%02d' % (abs(cents) // 100, abs(cents) % 100)
    safe = lambda text: "'" + text if str(text)[:1] in ('=', '+', '-', '@') else str(text)
    out = io.StringIO()
    writer = csv.writer(out, delimiter=';')
    writer.writerow(HISTORY_COLUMNS)
    for r in data['rows']:
        writer.writerow([r['code'], _dt(r['opened_at']), _dt(r['closed_at']) if r['closed_at'] else '', safe(r['cashier']), safe(r['register']), safe(r['shift']), money(r['opening_cents']),
                         money(r['income_cents']), money(r['cash_in_cents']), money(r['electronic_in_cents']), money(r['outgo_cents']), money(r['expected_cents']),
                         money(r['counted_cents']), money(r['difference_cents']), r['status_label'], money(r['adjusted_cents']) if r['adjustments'] else '', safe(r['authorized_by'])])
    return '﻿' + out.getvalue()


def history_xlsx(data):
    """Las mismas filas filtradas del historial en Excel (.xlsx): importes como números con dos decimales; reutiliza el generador del Centro
    de Inventario (sin dependencias, textos protegidos contra fórmulas)."""
    import inventory_center
    money = lambda cents: None if cents is None else cents / 100.0
    rows = [[r['code'], _dt(r['opened_at']), _dt(r['closed_at']) if r['closed_at'] else '', r['cashier'], r['register'], r['shift'], money(r['opening_cents']),
             money(r['income_cents']), money(r['cash_in_cents']), money(r['electronic_in_cents']), money(r['outgo_cents']), money(r['expected_cents']),
             money(r['counted_cents']), money(r['difference_cents']), r['status_label'], money(r['adjusted_cents']) if r['adjustments'] else None, r['authorized_by']]
            for r in data['rows']]
    return inventory_center.xlsx('Historial de caja', list(HISTORY_COLUMNS), rows)


def session_xlsx(c, user, session_id):
    """Reporte de UN cierre (o corte X) en Excel: resumen calculado en el servidor y cada operación. Mismos permisos que la vista."""
    import inventory_center
    d = view(c, user, session_id)
    s, k, live = d['session'], d['closing'], d['summary']
    snap = k['summary'] if k and isinstance(k.get('summary'), dict) and 'by_method' in k['summary'] else live
    money = lambda cents: None if cents is None else cents / 100.0
    title = ('Cierre ' if k else 'Corte X ') + s['code']
    rows = [['Reporte', title, '', '', '', '', None, s['status_label']], ['Caja', s['register'] + ' · ' + (s['shift'] or ''), '', '', '', '', None, ''],
            ['Cajero', s['cashier'], '', '', '', '', None, ''], ['Apertura', _dt(s['opened_at']), '', '', '', '', None, ''],
            ['Cierre', _dt(k['closed_at']) if k else 'Caja abierta (corte parcial informativo)', '', '', '', '', None, '']]
    cb = snap.get('cash_breakdown') or live['cash_breakdown']
    for label, key in (('Fondo inicial', 'opening_cents'), ('Ventas y cobros en efectivo', 'sales_cents'), ('Otras entradas de efectivo', 'other_in_cents'),
                       ('Salidas de efectivo', 'out_cents'), ('Devoluciones en efectivo', 'refunds_cents'), ('Efectivo esperado', 'expected_cents')):
        rows.append(['Resumen', label, '', '', '', '', money(cb.get(key)), ''])
    if k:
        rows += [['Resumen', 'Efectivo contado', '', '', '', '', money(k['counted_cash_cents']), ''], ['Resumen', 'Diferencia', '', '', '', '', money(k['difference_cents']), difference_type(k['difference_cents'])]]
    for m, v in (snap.get('by_method') or {}).items():
        if v['in_cents'] or v['out_cents']:
            rows.append(['Por forma de pago', METHODS.get(m, m), '', '', '', '', money(v['in_cents'] - v['out_cents']), '%d operación(es)' % v['count']])
    rows.append(['', '', '', '', '', '', None, ''])
    rows.append(['Operaciones', 'Fecha', 'Referencia', 'Concepto', 'Forma de pago', 'Tipo', None, 'Estado'])
    for r in live['rows']:
        rows.append(['Operación', _dt(r['at']), r['ref'], r.get('kind_label', ''), r.get('method_label', ''), 'Ingreso' if r['direction'] == 'ingreso' else 'Egreso',
                     money(r['amount_cents'] if r['direction'] == 'ingreso' else -r['amount_cents']), 'Anulada' if r['voided'] else r.get('state_label', '')])
    return inventory_center.xlsx(title, ['Sección', 'Detalle', 'Referencia', 'Concepto', 'Forma de pago', 'Tipo', 'Importe (USD)', 'Estado'], rows)


def email_report(c, user, session_id, data, now, send):
    """Envía el reporte (PDF A4 y Excel) al correo administrativo configurado. Solo administración, con confirmación expresa y a pedido
    (nunca automático). «send» es el envío institucional (en las pruebas, un transporte simulado). Cada envío queda en la auditoría."""
    import base64
    import mail_pro
    if not is_admin(user):
        raise CashError('Solo administración envía el reporte por correo.', 403)
    if str(data.get('confirm', '')) != '1':
        raise CashError('Confirma el envío del reporte.', 400, {'confirm': 'Confirmación obligatoria.'})
    s = _session(c, session_id)
    try:
        ready = mail_pro.configured()
    except mail_pro.MailError:
        ready = False
    if not ready:
        raise CashError('El correo institucional no está configurado (Configuración → Mail Pro): no se envió nada.', 409)
    recipient = mail_pro.settings()['username']
    closed = c.execute('SELECT 1 FROM cash_session_closings WHERE session_id=?', (s['id'],)).fetchone()
    name = ('CIERRE-' if closed else 'CORTE-X-') + s['code']
    pdf = report_pdf(c, user, s['id'], None, False, now)
    book = session_xlsx(c, user, s['id'])
    files = [{'name': name + '.pdf', 'type': 'application/pdf', 'data': base64.b64encode(pdf).decode()},
             {'name': name + '.xlsx', 'type': 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet', 'data': base64.b64encode(book).decode()}]
    title = ('Cierre de caja ' if closed else 'Corte parcial X ') + s['code']
    body = '\n'.join(['PC-DOCTOR S.A. — ' + title, '', 'Adjuntos: reporte en PDF y en Excel.', 'Generado el %s (hora de Ecuador) por %s.' % (now.strftime('%d/%m/%Y %H:%M'), user['name']),
                      '', 'Las cifras salen de las operaciones registradas en Órdenes Pro.'])
    try:
        send(c, 'cash_report', title, recipient, 'PC-DOCTOR S.A. | ' + title, body, files)
    except mail_pro.MailError as error:
        event(c, 'sesion', s['id'], 'envio_correo_fallido', 'No se pudo enviar el reporte al correo administrativo: %s' % str(error)[:200], user, now)
        raise CashError('El servidor de correo no aceptó el mensaje: %s' % str(error)[:200], 502)
    event(c, 'sesion', s['id'], 'envio_correo', 'Reporte %s enviado al correo administrativo (%s).' % (name, recipient), user, now)
    return {'sent': True, 'recipient': recipient}


# ---- Reporte oficial de cierre (A4 y térmico 80 mm) -----------------------------------------------------------------------------

def report_pdf(c, user, session_id, link, thermal=False, now=None):
    """Reporte oficial de cierre (A4 o ticket de 80 mm): ver cash_report. Solo lee; la hora de generación es la de Ecuador."""
    import cash_report
    return cash_report.render(c, user, session_id, link, thermal, now)


def _dt(value):
    try:
        return datetime.fromisoformat(str(value)).strftime('%d/%m/%Y %H:%M')
    except ValueError:
        return str(value or '')


# ---- Comprobantes adjuntos (transferencias, vouchers, sustentos) ---------------------------------------------------------------

def store_file(c, user, upload_id, name, kind, now):
    """Recompone una subida por partes (ya validada: JPG, PNG o PDF de hasta 5 MB) y la guarda como comprobante. Devuelve su id o None."""
    import cash
    import hashlib
    if not upload_id:
        return None
    if kind not in ('transferencia', 'voucher', 'egreso', 'ingreso', 'anticipo'):
        raise CashError('Tipo de comprobante no válido.')
    try:
        raw, mime, clean_name = cash._assemble(c, user, str(upload_id), name)
    except cash.CashError as error:
        raise CashError(str(error), error.status, error.fields)
    fid = c.execute('INSERT INTO payment_files(kind,name,mime,size,sha256,data,created_by,created_at) VALUES (?,?,?,?,?,?,?,?)',
                    (kind, clean_name, mime, len(raw), hashlib.sha256(raw).hexdigest(), raw, user['id'], stamp(now))).lastrowid
    c.execute('DELETE FROM cash_upload_parts WHERE upload_id=?', (str(upload_id),))
    return fid


def file_for(c, user, owner, owner_id):
    """Archivo de un movimiento, transferencia o voucher. Solo administración o quien lo registró."""
    table = {'movimiento': 'cash_movements', 'transferencia': 'bank_transfers', 'voucher': 'card_vouchers'}.get(owner)
    row = c.execute('SELECT file_id,created_by FROM ' + table + ' WHERE id=?', (owner_id,)).fetchone() if table and str(owner_id).isdigit() else None
    if not row or not row['file_id'] or not (is_admin(user) or row['created_by'] == user['id']):
        raise CashError('Comprobante no disponible.', 404)
    f = c.execute('SELECT name,mime,data FROM payment_files WHERE id=?', (row['file_id'],)).fetchone()
    return f['name'], f['mime'], bytes(f['data'])


# ---- Movimientos de Caja Premium 4.0: filtros, detalle con historial y exportación (solo lectura) ---------------------------------
# Las filas son las mismas de summary(): no se recalcula ni se modifica ningún importe. Los permisos son los de view().

CARD_METHODS = ('debito', 'credito')
MOVEMENT_STATES = {'recibido': 'Recibido', 'pagado': 'Pagado', 'pendiente': 'Pendiente de conciliación', 'voucher': 'Pendiente de voucher', 'documento': 'Documento',
                   'anulado': 'Anulado'}


def filter_movements(rows, f):
    """Aplica los filtros de la ventana (mismos criterios que la interfaz) sobre las filas de la sesión."""
    import client_registry
    q = client_registry.fold(str(f.get('q', '') or '').strip())[:80]
    kind, method, st = str(f.get('type', '') or ''), str(f.get('method', '') or ''), str(f.get('state', '') or '')
    start, end = str(f.get('from', '') or '')[:10], str(f.get('to', '') or '')[:10]
    out = []
    for r in rows:
        if kind in ('ingreso', 'egreso') and r['direction'] != kind:
            continue
        if method and r['method'] != method:
            continue
        if st == 'voucher' and not (r['method'] in CARD_METHODS and r['state'] == 'pendiente'):
            continue
        if st and st != 'voucher' and r['state'] != st:
            continue
        day = str(r['at'] or '')[:10]
        if (start and day < start) or (end and day > end):
            continue
        if q and q not in client_registry.fold(' '.join(str(r.get(k) or '') for k in ('ref', 'operation', 'client', 'payer', 'beneficiary', 'concept', 'method_label', 'reference',
                                                                                     'document', 'kind_label', 'actor', 'bank', 'voucher_code', 'state_label'))):
            continue
        out.append(r)
    return out


def movement_detail(c, user, session_id, ref):
    """Un movimiento de la sesión con su historial: registro, eventos de la sesión que lo mencionan, voucher y transferencia vinculados."""
    d = view(c, user, session_id)
    row = next((r for r in d['summary']['rows'] if r['ref'] == ref), None)
    if not row:
        raise CashError('Movimiento no disponible.', 404)
    history = [{'event': 'registro', 'detail': 'Registrado: %s · %s · %s.' % (row['kind_label'], row['method_label'], usd(row['amount_cents'])), 'actor': row['actor'], 'created_at': row['at']}]
    token = re.compile(r'\b%s\b' % re.escape(ref))
    history += [dict(r) for r in c.execute("SELECT event,detail,actor,created_at FROM payment_events WHERE entity='sesion' AND entity_id=? ORDER BY id", (int(session_id),))
                if token.search(r['detail'] or '') and r['event'] != 'movimiento']
    if row.get('voucher_id'):
        history += [dict(r) for r in c.execute("SELECT event,detail,actor,created_at FROM payment_events WHERE entity='voucher' AND entity_id=? ORDER BY id", (row['voucher_id'],))]
    if row.get('transfer_id'):
        history += [dict(r) for r in c.execute("SELECT event,detail,actor,created_at FROM payment_events WHERE entity='transferencia' AND entity_id=? ORDER BY id", (row['transfer_id'],))]
    history.sort(key=lambda e: str(e['created_at'] or ''))
    return {'movement': row, 'history': history, 'session': {'id': d['session']['id'], 'code': d['session']['code'], 'status': d['session']['status']}}


MOVEMENT_COLUMNS = ('Fecha', 'Referencia', 'Tipo', 'Método', 'Cliente / beneficiario', 'Documento', 'Responsable', 'Ingreso', 'Egreso', 'Estado')


def _movement_cells(r):
    return [_dt(r['at']), r['ref'] + (' · ' + r['operation'] if r.get('operation') else ''), r['kind_label'], r['method_label'] + (' · ' + r['bank'] if r.get('bank') else ''),
            r.get('client') or r.get('payer') or r.get('beneficiary') or '', ' · '.join(x for x in (r.get('document'), r.get('reference')) if x), r.get('actor') or '']


def movements_export(c, user, session_id, f, kind, now):
    """Excel o PDF de los movimientos filtrados de una sesión. Los anulados se listan, pero no suman en los totales."""
    import inventory_center
    d = view(c, user, session_id)
    rows = filter_movements(d['summary']['rows'], f)
    live = [r for r in rows if not r['voided']]
    income = sum(r['amount_cents'] for r in live if r['direction'] == 'ingreso' and r['kind'] != 'retencion_recibida')
    outgo = sum(r['amount_cents'] for r in live if r['direction'] == 'egreso')
    title = 'Movimientos de caja ' + d['session']['code']
    if kind == 'xlsx':
        money = lambda cents: cents / 100.0
        data = [_movement_cells(r) + [money(r['amount_cents']) if r['direction'] == 'ingreso' else None, money(r['amount_cents']) if r['direction'] == 'egreso' else None,
                                      r['state_label']] for r in rows]
        data.append(['', '', '', '', '', '', 'Totales (sin anulados)', money(income), money(outgo), ''])
        return inventory_center.xlsx(title, list(MOVEMENT_COLUMNS), data)
    labels = {'type': 'Tipo', 'method': 'Método', 'state': 'Estado', 'from': 'Desde', 'to': 'Hasta', 'q': 'Búsqueda'}
    names = {'type': {'ingreso': 'Ingresos', 'egreso': 'Egresos'}, 'method': METHODS, 'state': {**MOVEMENT_STATES}}
    filters = ' · '.join('%s: %s' % (labels[k], names.get(k, {}).get(str(f.get(k)), str(f.get(k)))[:60]) for k in labels if f.get(k)) or 'Sin filtros'
    data = [_movement_cells(r) + [usd(r['amount_cents']) if r['direction'] == 'ingreso' else '', usd(r['amount_cents']) if r['direction'] == 'egreso' else '', r['state_label']]
            for r in rows]
    return inventory_center.report_pdf(title, filters, list(MOVEMENT_COLUMNS), data, [62, 70, 82, 84, 92, 74, 70, 56, 56, 90],
                                       'Movimientos: %d · Ingresos: %s · Egresos: %s (sin anulados)' % (len(rows), usd(income), usd(outgo)), now, 'Caja', user['name'])
