"""ADI Inventory Intelligence 5.0 (Inventory Control Premium 5.0 · Fase 7). SOLO LECTURA.

Hallazgos verificables sobre los datos reales del inventario: agotados, bajo el mínimo, series repetidas, existencias inconsistentes
(negativas o distintas de las unidades con serie), movimientos posiblemente duplicados, baja rotación, variaciones de costo, garantías
próximas a vencer y sugerencias de reposición. Nada aquí escribe: ADI no cambia costos, existencias ni movimientos, no aprueba ajustes
ni emite facturas. Las sugerencias indican en qué datos se basan; sin datos suficientes no se sugiere nada.
No incluye claves de licencias, credenciales ni datos de clientes."""
from datetime import datetime, timedelta

ROTATION_DAYS = 90       # sin salidas en este periodo (y con existencias) → baja rotación
COST_JUMP_BP = 2000      # variación del último costo frente al promedio anterior ≥ 20 %
DUPLICATE_SECONDS = 120  # mismo producto, motivo, cantidad y usuario en menos de 2 minutos → posible duplicado
CONSUMPTION_DAYS = 30    # consumo reciente usado para sugerir reposición

STOCK_SQL = '(SELECT COALESCE(SUM(m.direction*m.quantity),0) FROM inventory_movements m WHERE m.item_id=i.id)'


def _items(c):
    import inventory_center
    hidden = inventory_center.archived_ids(c)
    rows = c.execute('SELECT i.id,i.tracking,i.min_stock,i.active,g.name,COALESCE(g.code,i.sku) code,g.price_cents,g.taxed,' + STOCK_SQL + ' stock FROM inventory_items i '
                     'JOIN catalog_items g ON g.id=i.catalog_id WHERE i.active=1').fetchall()
    return [r for r in rows if r['id'] not in hidden]


def analyze(c, now):
    today = now.date()
    items = _items(c)
    ids = [r['id'] for r in items]
    out = {'agotados': [], 'bajo_minimo': [], 'series_repetidas': [], 'inconsistencias': [], 'movimientos_duplicados': [], 'baja_rotacion': [],
           'variaciones_costo': [], 'por_agotarse': [], 'bajo_costo': [], 'garantias_por_vencer': {'cliente': 0, 'proveedor': 0}, 'reposicion': [], 'resumen': {}}
    if not ids:
        out['resumen'] = {'productos': 0, 'unidades': 0, 'valor_cents': 0}
        return out
    since = (now - timedelta(days=CONSUMPTION_DAYS)).isoformat(timespec='seconds')
    rotation_since = (now - timedelta(days=ROTATION_DAYS)).isoformat(timespec='seconds')
    exits_recent = {r[0]: r[1] for r in c.execute("SELECT item_id,SUM(quantity) FROM inventory_movements WHERE direction=-1 AND reason IN ('venta','uso_orden') AND created_at>=? GROUP BY item_id", (since,))}
    last_exit = {r[0]: r[1] for r in c.execute("SELECT item_id,MAX(created_at) FROM inventory_movements WHERE direction=-1 AND reason IN ('venta','uso_orden') GROUP BY item_id")}
    first_in = {r[0]: r[1] for r in c.execute('SELECT item_id,MIN(created_at) FROM inventory_movements WHERE direction=1 GROUP BY item_id')}
    units = {r[0]: r[1] for r in c.execute("SELECT item_id,COUNT(*) FROM inventory_units WHERE status IN ('disponible','reservada') GROUP BY item_id")}
    for r in items:
        base = {'item_id': r['id'], 'name': r['name'], 'code': r['code'] or '', 'stock': r['stock'], 'min_stock': r['min_stock']}
        if r['stock'] < 0:
            out['inconsistencias'].append(dict(base, detail='Existencias negativas (%d).' % r['stock']))
        if r['tracking'] == 'serie' and r['stock'] != units.get(r['id'], 0):
            out['inconsistencias'].append(dict(base, detail='Existencias %d, pero %d unidades con serie en bodega.' % (r['stock'], units.get(r['id'], 0))))
        if r['stock'] <= 0 and (r['min_stock'] or exits_recent.get(r['id'])):
            out['agotados'].append(base)
        elif 0 < r['stock'] < r['min_stock']:
            out['bajo_minimo'].append(base)
        if r['min_stock'] and 0 < r['stock'] <= r['min_stock']:
            out['por_agotarse'].append(base)   # Inventory Center 6.0: en el mínimo o por debajo, aún con existencias
        used = exits_recent.get(r['id'], 0) or 0
        if r['min_stock'] and r['stock'] < r['min_stock']:
            qty = r['min_stock'] - max(r['stock'], 0) + used
            out['reposicion'].append(dict(base, suggested=qty, consumption=used,
                                          basis='Mínimo %d − existencias %d + consumo de los últimos %d días (%d).' % (r['min_stock'], max(r['stock'], 0), CONSUMPTION_DAYS, used)))
        if r['stock'] > 0 and (last_exit.get(r['id']) or '') < rotation_since and (first_in.get(r['id']) or '9') < rotation_since:
            out['baja_rotacion'].append(dict(base, last_exit=(last_exit.get(r['id']) or '')[:10]))
    for r in c.execute("SELECT MIN(serial) serial,COUNT(*) n FROM inventory_units WHERE serial<>'' GROUP BY REPLACE(UPPER(serial),' ','') HAVING COUNT(*)>1 LIMIT 50"):
        out['series_repetidas'].append({'serial': r['serial'], 'n': r['n']})
    seen = {}
    for m in c.execute('SELECT m.id,m.item_id,m.reason,m.quantity,m.created_by,m.created_at,g.name FROM inventory_movements m JOIN inventory_items i ON i.id=m.item_id '
                       'JOIN catalog_items g ON g.id=i.catalog_id WHERE m.created_at>=? ORDER BY m.item_id,m.reason,m.quantity,m.created_by,m.created_at', (since,)):
        key = (m['item_id'], m['reason'], m['quantity'], m['created_by'])
        prev = seen.get(key)
        if prev:
            try:
                gap = (datetime.fromisoformat(m['created_at']) - datetime.fromisoformat(prev['created_at'])).total_seconds()
            except ValueError:
                gap = None
            if gap is not None and 0 <= gap <= DUPLICATE_SECONDS:
                out['movimientos_duplicados'].append({'item_id': m['item_id'], 'name': m['name'], 'movements': [prev['id'], m['id']], 'reason': m['reason'], 'quantity': m['quantity'],
                                                     'detail': 'Dos movimientos iguales con %d s de diferencia.' % gap})
        seen[key] = m
    import inventory
    histories = {r['id']: inventory.valuation(c, r['id']) for r in items}   # una sola valoración por producto
    for r in items:
        history = histories[r['id']]
        entries = [h for h in history if h[0]['direction'] == 1 and h[0]['unit_cost_cents'] and h[0]['created_at'] >= since]
        if not entries:
            continue
        last = entries[-1]
        position = history.index(last)
        before = history[position - 1][2] if position else 0
        if before and abs(last[0]['unit_cost_cents'] - before) * 10000 >= COST_JUMP_BP * before:
            out['variaciones_costo'].append({'item_id': r['id'], 'name': r['name'], 'previous_cents': before, 'last_cents': last[0]['unit_cost_cents'],
                                             'change_bp': (last[0]['unit_cost_cents'] - before) * 10000 // before, 'at': last[0]['created_at'][:10]})
    # Inventory Center 6.0: precio de venta (sin IVA) inferior al costo promedio vigente. Sin precio no se informa.
    import quotes
    rate = quotes.tax_rate(c)
    for r in items:
        history = histories[r['id']]
        cost = history[-1][2] if history else 0
        price = r['price_cents'] or 0
        net = (2 * price * 10000 + (10000 + rate)) // (2 * (10000 + rate)) if r['taxed'] and rate else price
        if price and cost and net < cost:
            out['bajo_costo'].append({'item_id': r['id'], 'name': r['name'], 'code': r['code'] or '', 'price_cents': price, 'net_cents': net, 'cost_cents': cost})
    try:
        import inventory_warranties
        out['garantias_por_vencer'] = inventory_warranties.expiring(c, today)
    except Exception as error:
        print('inventory-intelligence warranties', type(error).__name__, flush=True)
    value = 0
    for history in histories.values():
        value += history[-1][3] if history else 0
    out['resumen'] = {'productos': len(items), 'unidades': sum(max(0, r['stock']) for r in items), 'valor_cents': value,
                      'agotados': len(out['agotados']), 'bajo_minimo': len(out['bajo_minimo']), 'hallazgos': sum(len(out[k]) for k in ('series_repetidas', 'inconsistencias', 'movimientos_duplicados', 'variaciones_costo'))}
    return out
