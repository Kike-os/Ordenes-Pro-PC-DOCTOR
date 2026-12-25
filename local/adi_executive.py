"""ADI Assistant Premium 8.0 · fase 4: resumen gerencial por períodos (hoy, esta semana, este mes).

Cada cifra sale de la base y se compara con el período anterior equivalente (ayer; la semana anterior hasta el mismo día; el mes
anterior hasta el mismo día). Nunca se estima ni se completa un dato: si una fuente no está disponible se dice así. Solo lectura.
"""
from datetime import timedelta

import appointments
import mission_control

PERIODS = {'hoy': 'Hoy', 'semana': 'Esta semana', 'mes': 'Este mes'}
COMPARE = {'hoy': 'ayer', 'semana': 'la semana anterior', 'mes': 'el mes anterior'}


def normalize(period):
    period = str(period or '').strip().lower()
    return period if period in PERIODS else 'hoy'


def windows(today, period):
    """((desde, hasta), (desde anterior, hasta anterior)) del período, ambos inclusive y de igual duración."""
    if period == 'semana':
        first = today - timedelta(days=today.weekday())
        return (first, today), (first - timedelta(days=7), today - timedelta(days=7))
    if period == 'mes':
        w = mission_control._windows(today)
        return w['month'], w['prev_month']
    return (today, today), (today - timedelta(days=1), today - timedelta(days=1))


def _dmy(d):
    return d.strftime('%d/%m/%Y')


def _range(first, last):
    return _dmy(first) if first == last else '%s – %s' % (_dmy(first), _dmy(last))


def _count(c, sql, first, last, *extra):
    return c.execute(sql, (*extra, first.isoformat(), last.isoformat())).fetchone()[0]


def _appointments(c, first, last):
    start = appointments.stamp(appointments.datetime.combine(first, appointments.time.min, appointments.TZ))
    end = appointments.stamp(appointments.datetime.combine(last + timedelta(days=1), appointments.time.min, appointments.TZ))
    return c.execute("SELECT COUNT(*) FROM appointments WHERE deleted_at IS NULL AND starts_at>=? AND starts_at<? AND status!='cancelada'", (start, end)).fetchone()[0]


def operations(c, first, last):
    day = "substr(COALESCE({col},''),1,10) BETWEEN ? AND ?"
    return {
        'received': _count(c, 'SELECT COUNT(*) FROM orders WHERE ' + day.format(col='received_at'), first, last),
        'delivered': _count(c, "SELECT COUNT(*) FROM orders WHERE status='entregado' AND " + day.format(col='delivered_at'), first, last),
        'quotes_sent': _count(c, "SELECT COUNT(*) FROM quotes WHERE status!='cancelado' AND " + day.format(col='sent_at'), first, last),
        'quotes_approved': _count(c, "SELECT COUNT(*) FROM quotes WHERE status IN ('aprobado','parcial') AND " + day.format(col='decided_at'), first, last),
        'quotes_rejected': _count(c, "SELECT COUNT(*) FROM quotes WHERE status='rechazado' AND " + day.format(col='decided_at'), first, last),
        'appointments': _appointments(c, first, last),
    }


def summary(c, now, period='hoy'):
    period = normalize(period)
    today = now.date()
    (first, last), (pfirst, plast) = windows(today, period)
    cur, prev = operations(c, first, last), operations(c, pfirst, plast)
    item = lambda key, label, good, href='', kind='count', value=None, before=None: {
        'key': key, 'label': label, 'kind': kind, 'good': good, 'href': href,
        'value': cur.get(key) if value is None else value, 'prev': prev.get(key) if before is None and value is None else before}
    sections = [{'title': 'Operación', 'items': [
        item('received', 'Órdenes recibidas', 'up', '#orders'),
        item('delivered', 'Órdenes entregadas', 'up', '#deliveries'),
        item('quotes_sent', 'Presupuestos enviados', 'up', '#orders'),
        item('quotes_approved', 'Presupuestos aprobados', 'up', '#orders'),
        item('quotes_rejected', 'Presupuestos rechazados', 'down', '#orders'),
        item('appointments', 'Citas agendadas', 'up', '#appointments')]}]
    money, sources = [], []
    labels = {'sales': ('Ventas', 'up', '#sales'), 'income': ('Ingresos confirmados', 'up', '#invoicing?tab=pagos'),
              'invoiced': ('Facturación autorizada', 'up', '#invoicing'), 'expenses': ('Egresos de caja', 'down', '#invoicing')}
    missing = []
    for key, (rows, source) in mission_control.ledgers(c, now).items():
        label, good, href = labels[key]
        if rows is None:
            missing.append(label)
            continue
        sources.append(source)
        money.append(item(key, label, good, href, 'money', mission_control.total_between(rows, first, last), mission_control.total_between(rows, pfirst, plast)))
    sections.append({'title': 'Finanzas', 'items': money})
    # Situación actual (no depende del período).
    import adi_admin
    import collections_center
    alerts = adi_admin.alerts(c, now)
    count = lambda sql: c.execute(sql).fetchone()[0]
    now_items = [
        {'key': 'active', 'label': 'Órdenes activas', 'kind': 'count', 'value': count("SELECT COUNT(*) FROM orders WHERE status!='entregado'"), 'href': '#orders?active=1'},
        {'key': 'late', 'label': 'Entregas vencidas', 'kind': 'count', 'value': alerts.get('entregas_vencidas', 0), 'href': '#orders?active=1', 'tone': 'red'},
        {'key': 'ready', 'label': 'Listas para entregar', 'kind': 'count', 'value': count("SELECT COUNT(*) FROM orders WHERE status='listo'"), 'href': '#deliveries', 'tone': 'green'},
        {'key': 'to_confirm', 'label': 'Citas por confirmar', 'kind': 'count', 'value': alerts.get('citas_por_confirmar', 0), 'href': '#appointments', 'tone': 'yellow'}]
    try:
        k = collections_center.portfolio(c, now)['kpis']
        now_items += [{'key': 'receivable', 'label': 'Por cobrar', 'kind': 'money', 'value': k['capital_cents'], 'href': '#invoicing?tab=cartera'},
                      {'key': 'overdue', 'label': 'Cartera vencida', 'kind': 'money', 'value': k['overdue_cents'], 'href': '#invoicing?tab=cartera', 'tone': 'red'}]
        sources.append('Cartera (Facturación › Cartera)')
    except Exception as error:
        print('adi-executive cartera', type(error).__name__, flush=True)
        missing.append('Cartera')
    sections.append({'title': 'Ahora', 'items': now_items})
    return {'period': period, 'label': PERIODS[period], 'range': _range(first, last), 'compare': COMPARE[period],
            'compare_range': _range(pfirst, plast), 'sections': sections, 'missing': missing,
            'sources': ['Órdenes, presupuestos y agenda'] + sources,
            'note': 'Comparación con %s (%s), el mismo número de días. La facturación autorizada no implica cobro; no se calcula rentabilidad '
                    'porque el sistema no registra el costo de todo lo vendido.' % (COMPARE[period], _range(pfirst, plast))}


def usd(cents):
    import quotes
    return quotes.usd(cents or 0)


def pl(n, one, many):
    return '%d %s' % (n, one if n == 1 else many)


def text(data):
    """Resumen breve en palabras (para el chat y la voz), con las mismas cifras de la tarjeta."""
    find = {i['key']: i for s in data['sections'] for i in s['items']}
    get = lambda k: find.get(k, {}).get('value')
    parts = ['Resumen gerencial · %s (%s).' % (data['label'], data['range'])]
    parts.append('%s y %s (%s: %d recibidas, %d entregadas).' % (
        pl(get('received'), 'orden recibida', 'órdenes recibidas'), pl(get('delivered'), 'entregada', 'entregadas'),
        data['compare'], find['received']['prev'], find['delivered']['prev']))
    q = 'Presupuestos: %d enviados, %d aprobados y %d rechazados.' % (get('quotes_sent'), get('quotes_approved'), get('quotes_rejected'))
    parts.append(q.replace('1 enviados', '1 enviado').replace(' 1 aprobados', ' 1 aprobado').replace(' 1 rechazados', ' 1 rechazado'))
    if 'income' in find:
        parts.append('Ingresos confirmados: %s (%s: %s).' % (usd(get('income')), data['compare'], usd(find['income']['prev'])))
    if 'sales' in find:
        parts.append('Ventas: %s.' % usd(get('sales')))
    parts.append('Ahora: %s, %s y %s.' % (pl(get('active'), 'orden activa', 'órdenes activas'), pl(get('late'), 'entrega vencida', 'entregas vencidas'),
                                          pl(get('ready'), 'lista para entregar', 'listas para entregar')))
    if get('receivable') is not None:
        parts.append('Por cobrar: %s (vencido: %s).' % (usd(get('receivable')), usd(get('overdue'))))
    if data['missing']:
        parts.append('Sin datos disponibles de: %s.' % ', '.join(data['missing']))
    return ' '.join(parts)


def card(data):
    """Tarjeta para el chat: cifras con su comparación (sin porcentajes inventados cuando el período anterior es 0)."""
    for section in data['sections']:
        for i in section['items']:
            if i['kind'] == 'money':
                i['display'] = usd(i['value'])
                if i.get('prev') is not None:
                    i['prev_display'] = usd(i['prev'])
            else:
                i['display'] = str(i['value'])
                if i.get('prev') is not None:
                    i['prev_display'] = str(i['prev'])
            if i.get('prev') is not None:
                i['delta'] = (i['value'] or 0) - (i['prev'] or 0)
                i['pct'] = round(100 * i['delta'] / i['prev']) if i['prev'] else None
    return {'kind': 'executive', 'title': 'Resumen gerencial', 'href': '#reports', 'total': 0, 'items': [], 'summary_data': data}


def wants(q):
    """¿El mensaje pide el resumen gerencial? Devuelve el período o None. q: texto sin tildes y en minúsculas."""
    asks = any(k in q for k in ('resumen gerencial', 'resumen ejecutivo', 'informe gerencial', 'reporte gerencial', 'como vamos', 'como va el negocio',
                                'resumen de la semana', 'resumen semanal', 'resumen del mes', 'resumen mensual', 'balance de la semana', 'balance del mes'))
    if not asks:
        return None
    return 'semana' if 'semana' in q or 'semanal' in q else 'mes' if ' mes' in q or 'mensual' in q else 'hoy'
