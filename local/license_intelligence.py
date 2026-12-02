"""ADI License Intelligence 5.0 — resumen ejecutivo de Licencias Pro (License Management Pro 5.0).

Solo lectura y solo datos reales: reutiliza los cálculos existentes (indicadores, etapas exclusivas, alertas operativas y avisos
configurados) y no duplica motores. Nunca incluye claves, seriales ni costos: los márgenes siguen en el reporte protegido.
"""
from datetime import date, timedelta

import license_control
import licenses

# Porciones del gráfico de distribución: etapas exclusivas del ciclo de vida (una licencia cae en una sola).
SLICES = (('disponible', 'Disponibles'), ('reservada', 'Reservadas'), ('vendida', 'Pagadas por entregar'), ('activada', 'Activas'),
          ('entregada', 'Entregadas sin activar'), ('vencida', 'Vencidas'), ('renovada', 'Renovadas (reemplazadas)'))
RESTOCK_DAYS = 90


def distribution(rows):
    """Conteo por etapa exclusiva. El total coincide con el indicador «Total de licencias» (todas menos las anuladas)."""
    counts = {key: 0 for key, _ in SLICES}
    for row in rows:
        if row['stage'] in counts:
            counts[row['stage']] += 1
    total = sum(counts.values())
    return {'total': total,
            'slices': [{'key': key, 'label': label, 'count': counts[key], 'percent': round(100 * counts[key] / total, 1) if total else 0}
                       for key, label in SLICES]}


def renewal_timeline(c, rows, today):
    """Línea de tiempo de los recordatorios de renovación al cliente (configuración de «Notificaciones de renovación»: 30/15/7/1/0 por
    defecto). Cada licencia vigente cae en la misma etapa que usa el envío (la anticipación más cercana que ya alcanzó); las vencidas
    van aparte. Solo entregadas, con vencimiento y sin renovar."""
    import license_mail
    notices = license_mail.settings(c)
    days = sorted(notices['days'], reverse=True)
    stages = [{'days': d, 'count': 0, 'items': []} for d in days]
    expired = {'count': 0, 'items': []}
    for row in sorted(rows, key=lambda r: r.get('expires_at') or ''):
        if row['status'] != 'entregada' or row.get('renewed_to') or not row.get('expires_at'):
            continue
        left = (date.fromisoformat(row['expires_at']) - today).days
        item = {'id': row['id'], 'code': row['code'], 'product': row['product'], 'client': row.get('client', ''), 'days_left': left, 'expires_at': row['expires_at']}
        if left < 0:
            target = expired
        else:
            reached = [s for s in stages if left <= s['days']]
            if not reached:
                continue
            target = reached[-1]
        target['count'] += 1
        if len(target['items']) < 3:
            target['items'].append(item)
    return {'stages': stages, 'expired': expired, 'configured': days, 'mail_enabled': bool(notices['enabled'])}


def insights(c, rows, now):
    """Recomendaciones fundamentadas en registros reales; cada una lleva su acción. Vacío si no hay nada que señalar."""
    today = now.date()
    out = []
    # Reposición: demanda de los últimos 90 días frente a las disponibles (un mes de ventas como mínimo).
    since = (today - timedelta(days=RESTOCK_DAYS)).isoformat()
    sold = {}
    for row in rows:
        if row['status'] == 'entregada' and (row.get('delivered_at') or '')[:10] >= since:
            sold[row['product_id']] = sold.get(row['product_id'], 0) + 1
    for product in licenses.products(c, now):
        if not product.get('managed') or not product.get('available'):
            continue
        demand = sold.get(product['id'], 0)
        free = (product.get('stock') or {}).get('disponible', 0)
        monthly = -(-demand // 3)
        if demand and free < monthly:
            out.append({'kind': 'reposicion', 'level': 'importante' if free == 0 else 'normal',
                        'title': 'Reponer %s' % product['name'][:60],
                        'detail': 'Se entregaron %d en los últimos %d días y quedan %d disponible%s. Se sugieren al menos %d para cubrir un mes.'
                                  % (demand, RESTOCK_DAYS, free, '' if free == 1 else 's', monthly - free),
                        'action': {'label': 'Ver producto', 'href': '#licenses?producto=%d' % product['id']}})
    # Oportunidades de renovación: próximas a vencer y cuántas no se pueden avisar por falta de contacto.
    soon = [r for r in rows if r['status'] == 'entregada' and not r.get('renewed_to') and r['axes']['validity'] == 'por_vencer']
    if soon:
        clients = {r['client_id'] for r in soon if r.get('client_id')}
        reachable = {row[0] for row in c.execute(
            "SELECT id FROM clients WHERE id IN (%s) AND (TRIM(COALESCE(phone,''))!='' OR TRIM(COALESCE(email,''))!='')" % ','.join('?' * len(clients)),
            tuple(clients))} if clients else set()
        missing = len(clients - reachable)
        out.append({'kind': 'renovacion', 'level': 'importante',
                    'title': '%d licencia%s por renovar' % (len(soon), '' if len(soon) == 1 else 's'),
                    'detail': 'Vencen pronto y son oportunidades de renovación.' + (' %d cliente%s sin teléfono ni correo: no se les puede avisar.' % (missing, '' if missing == 1 else 's') if missing else ''),
                    'action': {'label': 'Ver renovaciones', 'tab': 'renovaciones'}})
    # Inconsistencias de registros.
    checks = (
        ('Licencias entregadas sin cliente', lambda r: r['status'] == 'entregada' and not r.get('client_id')),
        ('Activadas sin fecha de vencimiento', lambda r: r['status'] == 'entregada' and r.get('activated') and not r.get('expires_at') and r.get('duration') != 'perpetua'),
        ('Reservadas sin cliente', lambda r: r['status'] == 'reservada' and not r.get('client_id')),
    )
    for title, test in checks:
        found = [r for r in rows if test(r)]
        if found:
            out.append({'kind': 'inconsistencia', 'level': 'normal', 'title': '%s: %d' % (title, len(found)),
                        'detail': 'Revisar: ' + ', '.join(r['code'] for r in found[:5]) + ('…' if len(found) > 5 else ''),
                        'action': {'label': 'Ver licencia', 'href': '#licenses?unidad=%d' % found[0]['id']}})
    return out


def sales_summary(c, now):
    """Ventas de licencias de los últimos 30 días (sin costos ni márgenes)."""
    since = (now - timedelta(days=30)).isoformat(timespec='seconds')
    row = c.execute("SELECT COUNT(*),COALESCE(SUM(total_cents),0) FROM license_sales WHERE created_at>=? AND payment_status!='cancelado'", (since,)).fetchone()
    return {'days': 30, 'count': row[0], 'total_cents': row[1]}


def summary(c, now):
    rows = license_control.enrich(c, licenses.units(c, now), now)
    indicators = license_control.indicators(c, now)
    timeline = renewal_timeline(c, rows, now.date())
    alerts = license_control.center_alerts(c, now)
    advice = insights(c, rows, now)
    try:
        sales = sales_summary(c, now)
    except Exception as error:   # base anterior a las ventas de licencias
        print('license-intelligence sales', type(error).__name__, flush=True)
        sales = None
    urgent = sum(1 for a in alerts if a.get('priority') == 'urgente')
    plural = lambda n, one, many: '%d %s' % (n, one if n == 1 else many)
    lines = ['%s: %s y %s.' % (plural(indicators['total'], 'licencia registrada', 'licencias registradas'), plural(indicators['activas'], 'activa', 'activas'),
                               plural(indicators['disponibles'], 'disponible', 'disponibles'))]
    if indicators['por_vencer'] or indicators['vencidas']:
        soon, late = indicators['por_vencer'], indicators['vencidas']
        lines.append('%d %s a vencer y %d %s sin renovar.' % (soon, 'próxima' if soon == 1 else 'próximas', late, 'vencida' if late == 1 else 'vencidas'))
    else:
        lines.append('Todas las vigencias están en regla.')
    if alerts:
        lines.append('%d pendiente%s operativo%s%s.' % (len(alerts), '' if len(alerts) == 1 else 's', '' if len(alerts) == 1 else 's', ', %d urgente%s' % (urgent, '' if urgent == 1 else 's') if urgent else ''))
    if advice:
        lines.append('%s de ADI.' % plural(len(advice), 'recomendación', 'recomendaciones'))
    if sales and sales['count']:
        lines.append('%d venta%s en los últimos 30 días por %s.' % (sales['count'], '' if sales['count'] == 1 else 's', licenses.usd(sales['total_cents'])))
    return {'generated_at': now.isoformat(timespec='seconds'), 'distribution': distribution(rows), 'timeline': timeline,
            'vigencias': {'por_vencer': indicators['por_vencer'], 'vencidas': indicators['vencidas'], 'renovaciones_pendientes': indicators.get('renovaciones_pendientes'),
                          'soon_days': indicators.get('soon_days'), 'next': licenses.expiring(c, now, limit=5)},
            'alerts': alerts, 'insights': advice, 'sales': sales, 'executive': lines}
