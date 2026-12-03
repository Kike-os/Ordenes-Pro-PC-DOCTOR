"""ADI Financial Management 5.0 · Fase 2: panel financiero ejecutivo.

Solo lectura y solo con lo registrado: no estima, no emite, no cobra ni modifica saldos. Separa lo del período elegido de lo acumulado a la
fecha. Lo que el sistema todavía no registra (cuentas por pagar, notas de crédito autorizadas por AZUR) se informa como «no disponible» con
su motivo, nunca como cero real. Fechas en America/Guayaquil (la hora de recepción del sistema). Importes en centavos enteros.
"""
import re
import sqlite3
from datetime import date, timedelta

import invoicing

PERIODS = {'hoy': 'Hoy', 'ayer': 'Ayer', 'semana': 'Esta semana', 'mes': 'Este mes', 'anterior': 'Mes anterior', 'anio': 'Este año', 'rango': 'Personalizado'}
DATE = re.compile(r'\d{4}-\d{2}-\d{2}')
LIVE_INVOICE = ('pendiente', 'enviado', 'autorizado')
MONTHS = 6


def period_range(key, today, date_from='', date_to=''):
    """(desde, hasta) en ISO para un período. La semana empieza el lunes. Un rango personalizado inválido cae en el mes en curso."""
    first = today.replace(day=1)
    if key == 'hoy':
        return today, today
    if key == 'ayer':
        day = today - timedelta(days=1)
        return day, day
    if key == 'semana':
        return today - timedelta(days=today.weekday()), today
    if key == 'anterior':
        last = first - timedelta(days=1)
        return last.replace(day=1), last
    if key == 'anio':
        return today.replace(month=1, day=1), today
    if key == 'rango' and DATE.fullmatch(str(date_from or '')) and DATE.fullmatch(str(date_to or '')):
        start, end = date.fromisoformat(date_from), date.fromisoformat(date_to)
        return (start, end) if start <= end else (end, start)
    return first, today


def _safe(fn, default=None):
    """Una tabla ausente (migración sin aplicar en producción) no rompe el panel: el indicador queda «no disponible»."""
    try:
        return fn()
    except sqlite3.OperationalError:
        return default


def _invoice_day():
    return "COALESCE(NULLIF(issue_date,''),substr(created_at,1,10))"


def _sales(c, env, start, end):
    out = {'gross_cents': 0, 'documents': 0, 'counts': {'autorizado': 0, 'pendiente': 0, 'enviado': 0, 'rechazado': 0, 'borrador': 0}}
    for r in c.execute('SELECT status,COUNT(*) n,COALESCE(SUM(total_cents),0) t FROM invoices WHERE environment=? AND status!=\'descartado\' AND ' + _invoice_day()
                       + '>=? AND ' + _invoice_day() + '<=? GROUP BY status', (env, start, end)):
        out['counts'][r['status']] = r['n']
        if r['status'] in LIVE_INVOICE:
            out['gross_cents'] += r['t']
            out['documents'] += r['n']
    return out


def _advances_received(c, start, end):
    row = c.execute("SELECT COUNT(*),COALESCE(SUM(amount_cents),0) FROM advances WHERE voided_at='' AND substr(paid_at,1,10)>=? AND substr(paid_at,1,10)<=?", (start, end)).fetchone()
    return {'count': row[0], 'cents': row[1]}


def _advances_balance(c):
    """Un anticipo se considera aplicado cuando la proforma a la que pertenece ya tiene una factura emitida sin rechazo (así lo aplica hoy
    la facturación); el resto está disponible. Los anulados no cuentan."""
    applied = "EXISTS (SELECT 1 FROM invoices i WHERE i.source_kind='proforma' AND i.source_id=a.proforma_id AND i.status IN ('pendiente','enviado','autorizado'))"
    import advance_center
    rows = c.execute("SELECT (" + applied + ") applied,COUNT(*) n,COALESCE(SUM(a.amount_cents-" + advance_center.refunded_sql(c) + "),0) t FROM advances a WHERE a.voided_at='' "
                     "AND a.amount_cents>" + advance_center.refunded_sql(c) + " GROUP BY 1").fetchall()
    out = {'available': {'count': 0, 'cents': 0}, 'applied': {'count': 0, 'cents': 0}}
    for r in rows:
        out['applied' if r['applied'] else 'available'] = {'count': r['n'], 'cents': r['t']}
    return out


def _cash_flow(c, start, end):
    out = {'income_cents': 0, 'outgo_cents': 0, 'income_count': 0, 'outgo_count': 0}
    for r in c.execute("SELECT direction,COUNT(*) n,COALESCE(SUM(amount_cents),0) t FROM cash_movements WHERE voided_at='' AND kind!='retencion_recibida' "
                       "AND substr(created_at,1,10)>=? AND substr(created_at,1,10)<=? GROUP BY direction", (start, end)):
        key = 'income' if r['direction'] == 'ingreso' else 'outgo'
        out[key + '_cents'], out[key + '_count'] = r['t'], r['n']
    return out


def _monthly(c, env, today):
    months = []
    first = today.replace(day=1)
    for _ in range(MONTHS):
        months.append(first)
        first = (first - timedelta(days=1)).replace(day=1)
    out = []
    for start in reversed(months):
        end = (start.replace(day=28) + timedelta(days=4)).replace(day=1) - timedelta(days=1)
        sales = _sales(c, env, start.isoformat(), end.isoformat())['gross_cents']
        adv = _safe(lambda: _advances_received(c, start.isoformat(), end.isoformat())['cents'])
        out.append({'month': start.isoformat()[:7], 'sales_cents': sales, 'advances_cents': adv})
    return out


def dashboard(c, now, period='mes', date_from='', date_to=''):
    import cash_sessions
    import fiscal_status
    key = period if period in PERIODS else 'mes'
    today = now.date()
    start, end = period_range(key, today, date_from, date_to)
    s, e = start.isoformat(), end.isoformat()
    env = invoicing.active_environment()
    sales = _sales(c, env, s, e)
    credit_authorized = {'available': False, 'cents': None,
                         'reason': 'Emisión por AZUR aún no habilitada.'}
    cash = _safe(lambda: cash_sessions.indicators(c, now), {})
    transfers = _safe(lambda: c.execute("SELECT COUNT(*),COALESCE(SUM(amount_cents),0) FROM bank_transfers WHERE status='pendiente'").fetchone(), None)
    vouchers = _safe(lambda: c.execute("SELECT COUNT(*),COALESCE(SUM(amount_cents),0) FROM card_vouchers WHERE status IN ('registrada','autorizada','pendiente_liquidacion')").fetchone(), None)
    try:
        fiscal = fiscal_status.status(c, now)
    except Exception:
        fiscal = {'level': 'gris', 'reason': 'No se pudo leer el estado fiscal registrado.', 'checked_at': '', 'configured': False}
    return {
        'period': {'key': key, 'label': PERIODS[key], 'from': s, 'to': e},
        'environment': env, 'environment_label': invoicing.ENVIRONMENTS[env],
        'in_period': {
            'gross_sales_cents': sales['gross_cents'], 'documents': sales['documents'], 'invoices': sales['counts'],
            'net_sales_cents': sales['gross_cents'],  # sin notas de crédito autorizadas, las netas son iguales a las brutas
            'credit_notes': credit_authorized,
            'advances_received': _safe(lambda: _advances_received(c, s, e)),
            'cash_flow': _safe(lambda: _cash_flow(c, s, e)),
        },
        'to_date': {
            'advances': _safe(lambda: _advances_balance(c)),
            'receivable_cents': cash.get('receivable_cents'),
            'payable': {'available': False, 'reason': 'El sistema aún no registra cuentas por pagar.'},
            'cash_available_cents': cash.get('cash_available_cents'), 'open_registers': cash.get('open_registers'),
            'pending_transfers': {'count': transfers[0], 'cents': transfers[1]} if transfers else None,
            'pending_vouchers': {'count': vouchers[0], 'cents': vouchers[1]} if vouchers else None,
        },
        'monthly': _monthly(c, env, today),
        'fiscal': {'level': fiscal.get('level', 'gris'), 'reason': fiscal.get('reason', ''), 'checked_at': fiscal.get('checked_at', ''),
                   'configured': bool(fiscal.get('configured')), 'environment': fiscal.get('environment', '')},
        'generated_at': now.isoformat(timespec='seconds'),
    }
