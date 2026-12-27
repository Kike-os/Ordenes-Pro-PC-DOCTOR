"""Historial Inteligente 6.0: PDF del historial completo de una orden (solo lectura). Usa el mismo informe A4 con logo de los demás
centros. No resume ni descarta movimientos: imprime todos, del más reciente al más antiguo, con su autor o «Automático»."""
from datetime import datetime

from reception import ECUADOR_TZ

KIND = {'created': 'Orden recibida', 'status': 'Cambio de estado', 'migration': 'Cambio de estado', 'follow_up': 'Seguimiento técnico',
        'updated': 'Seguimiento técnico', 'payment': 'Pago', 'maintenance': 'Mantenimiento', 'proforma': 'Proforma comercial'}


def _when(value):
    try:
        return datetime.fromisoformat(value).astimezone(ECUADOR_TZ).strftime('%d/%m/%Y %H:%M')
    except (TypeError, ValueError):
        return value or ''


def table(rows):
    columns = ['Fecha', 'Movimiento', 'Estado', 'Detalle', 'Registrado por']
    out = []
    for row in sorted(rows, key=lambda r: r['id'], reverse=True):
        out.append([_when(row['occurred_at']), KIND.get(row['event'], 'Movimiento'), row.get('status_label') or '', (row.get('comment') or '').strip(),
                    (row.get('actor') or '') or 'Automático (sistema)'])
    return columns, out, [12, 14, 16, 44, 16]


def pdf(order, rows, now, by=''):
    import inventory_center
    columns, out, widths = table(rows)
    return inventory_center.report_pdf('Historial de la orden ' + order['code'], 'Cliente: ' + (order.get('client') or ''), columns, out, widths,
                                       '%d movimientos · el historial es inmutable: no se resume ni se borra' % len(out), now, area='Seguimiento de Órdenes', by=by)
