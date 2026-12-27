"""Technical Mission Control 5.1 · resumen de ventas y finanzas para Reportes (docs/MISSION-CONTROL.md).

Cada valor sale de su módulo, sin duplicarlo ni inventarlo:
- Ventas: libro del Centro de Ventas (ventas directas, cotizaciones convertidas, licencias e inventario), sin las anuladas.
- Ingresos confirmados: cobros de órdenes registrados y no anulados, sin transferencias por validar ni rechazadas (menos devoluciones).
- Facturación autorizada: facturas AUTORIZADAS por el SRI del ambiente activo (una factura autorizada no implica pagada).
- Capital pendiente y cartera vencida: ADI Smart Collections (misma fuente y reglas).
- Gastos: egresos de caja no anulados.
- Rentabilidad: no se calcula sin el costo de lo vendido y de los servicios: se indica «sin datos suficientes».
Las comparaciones son con el mismo número de días del periodo anterior (p. ej., mes hasta hoy frente al mes anterior hasta el mismo día)."""
from datetime import date, timedelta


def _sum_by_day(rows, first, last):
    days = {}
    for at, cents in rows:
        d = str(at or '')[:10]
        if first.isoformat() <= d <= last.isoformat():
            days[d] = days.get(d, 0) + int(cents or 0)
    out, cur = [], first
    while cur <= last:
        out.append(days.get(cur.isoformat(), 0))
        cur += timedelta(days=1)
    return out


def _windows(today):
    month0 = today.replace(day=1)
    prev_month_end = month0 - timedelta(days=1)
    prev_month0 = prev_month_end.replace(day=1)
    prev_same = min(prev_month0 + timedelta(days=(today - month0).days), prev_month_end)
    year0 = today.replace(month=1, day=1)
    try:
        prev_year_same = today.replace(year=today.year - 1)
    except ValueError:
        prev_year_same = today.replace(year=today.year - 1, day=28)
    return {'today': (today, today), 'yesterday': (today - timedelta(days=1), today - timedelta(days=1)), 'month': (month0, today),
            'prev_month': (prev_month0, prev_same), 'year': (year0, today), 'prev_year': (year0.replace(year=today.year - 1), prev_year_same)}


def _block(rows, today):
    w = _windows(today)
    total = lambda key: sum(int(c or 0) for at, c in rows if w[key][0].isoformat() <= str(at or '')[:10] <= w[key][1].isoformat())
    spark_first = today - timedelta(days=29)
    return {'today': total('today'), 'yesterday': total('yesterday'), 'month': total('month'), 'prev_month': total('prev_month'), 'year': total('year'),
            'prev_year': total('prev_year'), 'series': _sum_by_day(rows, spark_first, today), 'series_from': spark_first.isoformat()}


def ledgers(c, now):
    """Movimientos con fecha e importe de cada fuente financiera (los mismos criterios para el tablero y para ADI).
    Cada entrada: (filas o None si la fuente no está disponible, texto de la fuente)."""
    out = {}
    try:
        import sales_center
        out['sales'] = ([(r['at'], r['total_cents']) for r in sales_center.ledger(c) if r['state'] != 'anulada'], 'Centro de Ventas (sin anuladas)')
    except Exception as error:
        out['sales'] = (None, 'No disponible (%s)' % type(error).__name__)
    out['income'] = ([(r[0], r[1]) for r in c.execute(
        "SELECT p.created_at,CASE WHEN p.kind='pago' THEN p.amount_cents ELSE -p.amount_cents END FROM order_payments p LEFT JOIN bank_transfers t ON t.payment_id=p.id "
        "WHERE p.voided_at IS NULL AND COALESCE(t.status,'confirmado') NOT IN ('pendiente','rechazado')")],
        'Cobros de órdenes confirmados (sin transferencias por validar), menos devoluciones')
    try:
        import invoicing
        env = invoicing.active_environment()
        out['invoiced'] = ([(r[0], r[1]) for r in c.execute("SELECT COALESCE(NULLIF(authorized_at,''),created_at),total_cents FROM invoices WHERE status='autorizado' AND environment=?", (env,))],
                           'Facturas autorizadas por el SRI (%s)' % invoicing.ENVIRONMENTS.get(env, env))
    except Exception as error:
        out['invoiced'] = (None, 'No disponible (%s)' % type(error).__name__)
    try:
        out['expenses'] = ([(r[0], r[1]) for r in c.execute("SELECT created_at,amount_cents FROM cash_movements WHERE direction='egreso' AND COALESCE(voided_at,'')=''")],
                           'Egresos de caja no anulados')
    except Exception as error:
        out['expenses'] = (None, 'No disponible (%s)' % type(error).__name__)
    return out


def total_between(rows, first, last):
    """Suma de los importes con fecha entre first y last (inclusive)."""
    return sum(int(c or 0) for at, c in rows if first.isoformat() <= str(at or '')[:10] <= last.isoformat())


def summary(c, now):
    today = now.date()
    out = {'today': today.isoformat(), 'sources': {}}
    for key, (rows, source) in ledgers(c, now).items():
        out[key] = None if rows is None else _block(rows, today)
        out['sources'][key] = source
    try:
        import collections_center
        k = collections_center.portfolio(c, now)['kpis']
        out['portfolio'] = {'capital_cents': k['capital_cents'], 'overdue_cents': k['overdue_cents'], 'over90_cents': k['over90_cents'], 'at_pickup_cents': k['at_pickup_cents']}
        out['sources']['portfolio'] = 'ADI Smart Collections'
    except Exception as error:
        out['portfolio'] = None
        out['sources']['portfolio'] = 'No disponible (%s)' % type(error).__name__
    for key, (rows, source) in extra_ledgers(c).items():
        out[key] = None if rows is None else _block(rows, today)
        out['sources'][key] = source
    out['cash_result'] = _cash_result(out)
    out['profitability'] = {'available': False, 'reason': 'Sin datos suficientes: el sistema no registra el costo de todo lo vendido y de los servicios, así que no se calcula una rentabilidad.'}
    return out


def live_status(last_ok, now, interval_seconds, failures):
    """Estado del indicador EN VIVO (lo usa también la interfaz): verde al día, amarillo con retraso, rojo con fallos, gris sin datos."""
    if not last_ok:
        return 'gris'
    age = (now - last_ok).total_seconds()
    if failures >= 3:
        return 'rojo'
    if failures or age > interval_seconds * 3:
        return 'amarillo'
    return 'verde'


# Centro de Control Técnico Premium 6.0 · fuentes adicionales. No cambian `ledgers` (ADI usa sus mismas claves y criterios).
# - Gastos operativos: egresos de caja no anulados SIN retiros de efectivo ni depósitos al banco, que mueven dinero pero no son gastos;
#   así un retiro no se cuenta a la vez como gasto y como retiro.
# - Retiros: egresos de caja de tipo «Retiro de efectivo» no anulados.
# - Capital invertido: compras de inventario registradas en el Kardex (cantidad × costo unitario), menos las compras anuladas.
NON_EXPENSE_OUT = ('retiro', 'deposito_banco')


def extra_ledgers(c):
    import sqlite3
    out = {}
    try:
        rows = c.execute("SELECT kind,created_at,amount_cents FROM cash_movements WHERE direction='egreso' AND COALESCE(voided_at,'')=''").fetchall()
        out['operating_expenses'] = ([(r[1], r[2]) for r in rows if r[0] not in NON_EXPENSE_OUT], 'Egresos de caja no anulados, sin retiros de efectivo ni depósitos al banco')
        out['withdrawals'] = ([(r[1], r[2]) for r in rows if r[0] == 'retiro'], 'Retiros de efectivo de caja no anulados')
    except sqlite3.Error as error:
        out['operating_expenses'] = (None, 'No disponible (%s)' % type(error).__name__)
        out['withdrawals'] = (None, 'No disponible (%s)' % type(error).__name__)
    try:
        out['investment'] = ([(r[0], r[1]) for r in c.execute(
            "SELECT created_at,CASE WHEN reason='compra' THEN quantity*unit_cost_cents ELSE -quantity*unit_cost_cents END FROM inventory_movements "
            "WHERE reason IN ('compra','anulacion_compra')")], 'Compras de inventario registradas en el Kardex (cantidad × costo), menos compras anuladas')
    except sqlite3.Error as error:
        out['investment'] = (None, 'No disponible (%s)' % type(error).__name__)
    return out


def _cash_result(out):
    """Resultado de caja = ingresos confirmados − gastos operativos (mismo tramo). Margen = resultado ÷ ingresos, solo con ingresos > 0.
    No es una utilidad contable: no incluye el costo del inventario vendido ni depreciaciones."""
    inc, exp = out.get('income'), out.get('operating_expenses')
    if not inc or not exp:
        return {'available': False, 'reason': 'Falta una de las fuentes (ingresos confirmados o gastos operativos).'}
    res = {}
    for key in ('today', 'month', 'prev_month', 'year', 'prev_year'):
        value = inc[key] - exp[key]
        res[key] = value
        res[key + '_margin'] = round(value * 100 / inc[key], 1) if inc[key] > 0 else None
    res['available'] = True
    res['method'] = 'Ingresos confirmados menos gastos operativos de caja del mismo tramo. Margen: resultado sobre ingresos. No es una utilidad contable: no incluye el costo del inventario vendido.'
    return res


def finance_series(c, now, first, last, period):
    """Series por periodo (agrupación del tablero) de ingresos confirmados, gastos operativos y resultado de caja, en centavos."""
    import reports
    keys = reports.buckets(first, last, period)
    index = {k: i for i, k in enumerate(keys)}
    income_rows, income_source = ledgers(c, now)['income']
    expense_rows = extra_ledgers(c)['operating_expenses'][0]

    def series(rows):
        values = [0] * len(keys)
        for at, cents in rows or []:
            try:
                day = date.fromisoformat(str(at or '')[:10])
            except ValueError:
                continue
            if first <= day <= last:
                pos = index.get(reports._bucket(day, period))
                if pos is not None:
                    values[pos] += int(cents or 0)
        return values
    income = series(income_rows)
    expenses = None if expense_rows is None else series(expense_rows)
    result = None if expenses is None else [a - b for a, b in zip(income, expenses)]
    margin = None if result is None else [round(r * 100 / i, 1) if i > 0 else None for r, i in zip(result, income)]
    return {'period': period, 'from': first.isoformat(), 'to': last.isoformat(), 'keys': [k.isoformat() for k in keys],
            'labels': [reports._label(k, period) for k in keys], 'income': income, 'expenses': expenses, 'result': result, 'margin': margin,
            'sources': {'income': income_source, 'expenses': 'Egresos de caja no anulados, sin retiros de efectivo ni depósitos al banco'}}
