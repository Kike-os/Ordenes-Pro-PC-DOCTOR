"""Inventory Control Premium 5.0 · Conteo físico y conciliación (migración 147).

- Una sesión toma una foto de las existencias registradas (todas las fichas activas o una categoría) al crearse.
- Se registran cantidades físicas (a granel) o se escanean series/códigos internos (con serie); nada cambia las existencias.
- Al enviar a revisión se congela el conteo. Solo administración aprueba (con motivo) o rechaza.
- Aprobar genera, por cada diferencia, un movimiento COMPENSATORIO auditado con la lógica existente (`inventory.move`):
  sobrante → «Ajuste (entrada)» al costo promedio vigente; faltante → «Ajuste (salida)» (con serie: las unidades no encontradas).
  Si las existencias cambiaron desde la foto, esa línea no se ajusta a ciegas: se pide recontar.
- Sin la migración 147 el módulo informa que falta aplicarla y no hace nada."""
import re

import inventory

STATUS = {'abierta': 'En conteo', 'en_revision': 'En revisión', 'aprobada': 'Aprobada', 'rechazada': 'Rechazada', 'anulada': 'Anulada'}
KEY = re.compile(r'[A-Za-z0-9-]{16,64}')


class CountError(inventory.InventoryError):
    """Mismo tratamiento que los errores del inventario (respuesta con estado y campos)."""


def installed(c):
    return bool(c.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='inventory_counts'").fetchone())


def code(count_id):
    return 'CF-%06d' % count_id


def _stamp(now):
    return now.isoformat(timespec='seconds')


def _staff(user):
    if user['role'] != 'administrador':   # el inventario es de administración (mismo permiso que el resto del centro)
        raise CountError('Acceso no permitido.', 403)


def require(c):
    if not installed(c):
        raise CountError('El conteo físico requiere aplicar la migración 147 desde Sistema → Migraciones.', 409)


def _get(c, count_id):
    row = c.execute('SELECT * FROM inventory_counts WHERE id=?', (count_id,)).fetchone()
    if not row:
        raise CountError('Conteo no encontrado.', 404)
    return row


def _open(c, count_id):
    row = _get(c, count_id)
    if row['status'] != 'abierta':
        raise CountError('El conteo %s ya no admite cambios (%s).' % (code(row['id']), STATUS[row['status']].lower()), 409)
    return row


def _stock(c, item_id):
    return c.execute('SELECT COALESCE(SUM(direction*quantity),0) FROM inventory_movements WHERE item_id=?', (item_id,)).fetchone()[0]


def create(c, data, user, now):
    _staff(user)
    key = str(data.get('request_key', '') or '').strip()
    if key:
        if not KEY.fullmatch(key):
            raise CountError('Solicitud no válida. Recarga la página.')
        same = c.execute('SELECT id FROM inventory_counts WHERE request_key=?', (key,)).fetchone()
        if same:
            return {'id': same['id'], 'code': code(same['id']), 'duplicate': True}
    title = re.sub(r'\s+', ' ', str(data.get('title', '') or '')).strip()
    if not 3 <= len(title) <= 120:
        raise CountError('Indica un nombre para el conteo (3 a 120 caracteres).', fields={'title': 'Nombre obligatorio.'})
    category = str(data.get('category_id', '') or '')
    category_id = int(category) if category.isdigit() else None
    ids = None
    if category_id:
        if not c.execute('SELECT 1 FROM inventory_categories WHERE id=?', (category_id,)).fetchone():
            raise CountError('Categoría no encontrada.', 404, {'category_id': 'Categoría no válida.'})
        ids = {category_id} | {r[0] for r in c.execute('SELECT id FROM inventory_categories WHERE parent_id=?', (category_id,))}
    import inventory_center
    hidden = inventory_center.archived_ids(c)
    items = [r for r in c.execute('SELECT id,category_id FROM inventory_items WHERE active=1 ORDER BY id').fetchall()
             if r['id'] not in hidden and (ids is None or r['category_id'] in ids)]
    if not items:
        raise CountError('No hay productos activos para contar con ese alcance.', fields={'category_id': 'Sin productos.'})
    count_id = c.execute('INSERT INTO inventory_counts(title,category_id,created_by,created_at,note,request_key) VALUES (?,?,?,?,?,?)',
                         (title, category_id, user['id'], _stamp(now), str(data.get('note', '') or '')[:300], key or None)).lastrowid
    for r in items:
        c.execute('INSERT INTO inventory_count_lines(count_id,item_id,expected_qty) VALUES (?,?,?)', (count_id, r['id'], _stock(c, r['id'])))
    inventory.event(c, now, user, 'conteo_creado', 'Conteo físico %s creado (%d productos).' % (code(count_id), len(items)))
    return {'id': count_id, 'code': code(count_id)}


def record(c, count_id, data, user, now):
    """Cantidad física de un producto a granel, o escaneo (agregar/quitar) de una unidad con serie."""
    _staff(user)
    row = _open(c, count_id)
    scan = re.sub(r'\s+', '', str(data.get('scan', '') or ''))
    if scan:
        key = inventory.serial_key(scan)
        unit = c.execute("SELECT u.* FROM inventory_units u WHERE u.internal_code=? OR (u.serial_key<>'' AND u.serial_key=?) OR REPLACE(UPPER(u.serial),' ','')=? "
                         "ORDER BY CASE WHEN u.status IN ('disponible','reservada') THEN 0 ELSE 1 END, u.id DESC LIMIT 1", (scan.upper(), key, scan.upper())).fetchone()
        if not unit:
            raise CountError('No se encontró ninguna unidad con «%s». Regístrala como sobrante en la observación del producto.' % scan[:60], 404, {'scan': 'No encontrada.'})
        line = c.execute('SELECT * FROM inventory_count_lines WHERE count_id=? AND item_id=?', (row['id'], unit['item_id'])).fetchone()
        if not line:
            raise CountError('La unidad %s es de un producto fuera del alcance de este conteo.' % unit['internal_code'], 409, {'scan': 'Fuera del alcance.'})
        if str(data.get('remove', '')) == '1':
            c.execute('DELETE FROM inventory_count_units WHERE count_id=? AND unit_id=?', (row['id'], unit['id']))
        else:
            c.execute('INSERT OR IGNORE INTO inventory_count_units(count_id,unit_id,scanned_by,scanned_at) VALUES (?,?,?,?)', (row['id'], unit['id'], user['id'], _stamp(now)))
        found = c.execute('SELECT COUNT(*) FROM inventory_count_units x JOIN inventory_units u ON u.id=x.unit_id WHERE x.count_id=? AND u.item_id=?', (row['id'], unit['item_id'])).fetchone()[0]
        c.execute('UPDATE inventory_count_lines SET counted_qty=?,counted_by=?,counted_at=? WHERE id=?', (found, user['id'], _stamp(now), line['id']))
        return {'unit': {'id': unit['id'], 'internal_code': unit['internal_code'], 'serial': unit['serial'], 'status': unit['status'],
                         'in_stock': unit['status'] in ('disponible', 'reservada')}, 'item_id': unit['item_id'], 'counted': found}
    item = str(data.get('item_id', '') or '')
    line = c.execute('SELECT l.*,i.tracking FROM inventory_count_lines l JOIN inventory_items i ON i.id=l.item_id WHERE l.count_id=? AND l.item_id=?',
                     (row['id'], int(item) if item.isdigit() else 0)).fetchone()
    if not line:
        raise CountError('Producto fuera de este conteo.', 404, {'item_id': 'Producto no válido.'})
    if line['tracking'] == 'serie':
        if str(data.get('done', '')) != '1':
            raise CountError('Este producto se cuenta escaneando sus series o códigos internos.', 409, {'counted': 'Escanea las unidades.'})
        # «Terminé de escanear»: el físico es lo escaneado (0 si no se encontró ninguna unidad).
        found = c.execute('SELECT COUNT(*) FROM inventory_count_units x JOIN inventory_units u ON u.id=x.unit_id WHERE x.count_id=? AND u.item_id=?', (row['id'], line['item_id'])).fetchone()[0]
        c.execute('UPDATE inventory_count_lines SET counted_qty=?,counted_by=?,counted_at=? WHERE id=?', (found, user['id'], _stamp(now), line['id']))
        return {'item_id': line['item_id'], 'counted': found}
    raw = str(data.get('counted', '')).strip()
    if not re.fullmatch(r'\d{1,6}', raw):
        raise CountError('Indica la cantidad física (número entero, 0 o más).', fields={'counted': 'Cantidad no válida.'})
    c.execute('UPDATE inventory_count_lines SET counted_qty=?,note=?,counted_by=?,counted_at=? WHERE id=?',
              (int(raw), re.sub(r'\s+', ' ', str(data.get('note', '') or '')).strip()[:300], user['id'], _stamp(now), line['id']))
    return {'item_id': line['item_id'], 'counted': int(raw)}


def report(c, count_id):
    """Conciliación: registrado (foto), físico, diferencia, valor de la diferencia al costo promedio, unidades no encontradas y
    unidades escaneadas que no figuran en existencia."""
    row = _get(c, count_id)
    lines = []
    totals = {'products': 0, 'counted': 0, 'pending': 0, 'surplus': 0, 'shortage': 0, 'surplus_cents': 0, 'shortage_cents': 0, 'changed': 0}
    for ln in c.execute('SELECT l.*,g.name,i.sku,i.tracking,COALESCE(g.code,i.sku) code FROM inventory_count_lines l JOIN inventory_items i ON i.id=l.item_id '
                        'JOIN catalog_items g ON g.id=i.catalog_id WHERE l.count_id=? ORDER BY g.name COLLATE NOCASE', (row['id'],)).fetchall():
        history = inventory.valuation(c, ln['item_id'])
        avg = history[-1][2] if history else 0
        now_stock = _stock(c, ln['item_id'])
        diff = None if ln['counted_qty'] is None else ln['counted_qty'] - ln['expected_qty']
        missing, extra = [], []
        if ln['tracking'] == 'serie':
            scanned = {r[0] for r in c.execute('SELECT unit_id FROM inventory_count_units x JOIN inventory_units u ON u.id=x.unit_id WHERE x.count_id=? AND u.item_id=?', (row['id'], ln['item_id']))}
            stock_units = c.execute("SELECT id,internal_code,serial FROM inventory_units WHERE item_id=? AND status IN ('disponible','reservada') ORDER BY id", (ln['item_id'],)).fetchall()
            missing = [dict(u) for u in stock_units if u['id'] not in scanned]
            extra = [dict(u) for u in c.execute("SELECT u.id,u.internal_code,u.serial,u.status FROM inventory_count_units x JOIN inventory_units u ON u.id=x.unit_id "
                                                "WHERE x.count_id=? AND u.item_id=? AND u.status NOT IN ('disponible','reservada')", (row['id'], ln['item_id']))]
        lines.append({'line_id': ln['id'], 'item_id': ln['item_id'], 'name': ln['name'], 'code': ln['code'] or '', 'tracking': ln['tracking'], 'expected': ln['expected_qty'],
                      'counted': ln['counted_qty'], 'difference': diff, 'average_cents': avg, 'difference_cents': (diff or 0) * avg, 'note': ln['note'],
                      'stock_now': now_stock, 'changed': now_stock != ln['expected_qty'], 'missing_units': missing, 'extra_units': extra,
                      'adjustment_movement_id': ln['adjustment_movement_id']})
        totals['products'] += 1
        totals['changed'] += 1 if now_stock != ln['expected_qty'] else 0
        if diff is None:
            totals['pending'] += 1
            continue
        totals['counted'] += 1
        if diff > 0:
            totals['surplus'] += diff
            totals['surplus_cents'] += diff * avg
        elif diff < 0:
            totals['shortage'] += -diff
            totals['shortage_cents'] += -diff * avg
    names = {r[0]: r[1] for r in c.execute('SELECT id,name FROM users')}
    head = dict(row, code=code(row['id']), status_label=STATUS[row['status']], created_name=names.get(row['created_by'], ''), decided_name=names.get(row['decided_by'], ''))
    return {'count': head, 'lines': lines, 'totals': totals}


def listing(c):
    out = []
    for r in c.execute('SELECT k.*,COALESCE(u.name,\'\') created_name FROM inventory_counts k LEFT JOIN users u ON u.id=k.created_by ORDER BY k.id DESC LIMIT 100').fetchall():
        n = c.execute('SELECT COUNT(*),SUM(counted_qty IS NOT NULL),SUM(counted_qty IS NOT NULL AND counted_qty<>expected_qty) FROM inventory_count_lines WHERE count_id=?', (r['id'],)).fetchone()
        out.append(dict(r, code=code(r['id']), status_label=STATUS[r['status']], products=n[0] or 0, counted=n[1] or 0, differences=n[2] or 0))
    return out


def submit(c, count_id, user, now):
    _staff(user)
    row = _open(c, count_id)
    left = c.execute('SELECT COUNT(*) FROM inventory_count_lines WHERE count_id=? AND counted_qty IS NULL', (row['id'],)).fetchone()[0]
    if left:
        raise CountError('Faltan %d producto(s) por contar. Registra su cantidad física (0 si no hay).' % left, 409)
    done = c.execute("UPDATE inventory_counts SET status='en_revision',submitted_by=?,submitted_at=? WHERE id=? AND status='abierta'", (user['id'], _stamp(now), row['id'])).rowcount
    if not done:
        raise CountError('El conteo cambió mientras tanto. Recarga la página.', 409)
    return {'status': 'en_revision'}


def decide(c, count_id, data, user, now):
    """Solo administración. Aprobar ajusta con movimientos compensatorios; rechazar o anular exige motivo. Nada se borra."""
    if user['role'] != 'administrador':
        raise CountError('Solo administración aprueba o rechaza un conteo físico.', 403)
    row = _get(c, count_id)
    action = str(data.get('action', ''))
    reason = re.sub(r'\s+', ' ', str(data.get('reason', '') or '')).strip()
    if not 5 <= len(reason) <= 300:
        raise CountError('Indica el motivo (5 a 300 caracteres).', fields={'reason': 'Motivo obligatorio.'})
    if action in ('reject', 'void'):
        allowed = ('en_revision',) if action == 'reject' else ('abierta', 'en_revision')
        if row['status'] not in allowed:
            raise CountError('El conteo está %s.' % STATUS[row['status']].lower(), 409)
        status = 'rechazada' if action == 'reject' else 'anulada'
        c.execute('UPDATE inventory_counts SET status=?,decided_by=?,decided_at=?,decision_reason=? WHERE id=? AND status=?', (status, user['id'], _stamp(now), reason, row['id'], row['status']))
        inventory.event(c, now, user, 'conteo_' + status, 'Conteo %s %s: %s' % (code(row['id']), status, reason))
        return {'status': status}
    if action != 'approve':
        raise CountError('Acción no válida.')
    if row['status'] != 'en_revision':
        raise CountError('Solo se aprueba un conteo enviado a revisión.', 409)
    rep = report(c, row['id'])
    changed = [ln['name'] for ln in rep['lines'] if ln['changed'] and ln['difference']]
    if changed:
        raise CountError('Las existencias de %s cambiaron después del conteo. Rechaza este conteo y vuelve a contar esos productos.' % ', '.join(changed[:5]), 409)
    moves = []
    for ln in rep['lines']:
        diff = ln['difference'] or 0
        if not diff:
            continue
        note = 'Conteo físico %s aprobado: %s. Registrado %d, físico %d.' % (code(row['id']), reason, ln['expected'], ln['counted'])
        key = 'count-%06d-line-%08d' % (row['id'], ln['line_id'])
        if diff > 0:
            if ln['tracking'] == 'serie':
                raise CountError('Sobrante con serie en %s: registra cada unidad encontrada con «Registrar mercadería» (ajuste de entrada) indicando su serie.' % ln['name'], 409)
            mid = inventory.move(c, ln['item_id'], 1, 'ajuste_entrada', diff, '%d,%02d' % divmod(ln['average_cents'], 100), user, now, reference_kind='', note=note[:300], request_key=key)
        else:
            units = [u['id'] for u in ln['missing_units']][:-diff] if ln['tracking'] == 'serie' else None
            mid = inventory.move(c, ln['item_id'], -1, 'ajuste_salida', -diff, '0', user, now, note=note[:300], request_key=key, unit_ids=units)
        c.execute('UPDATE inventory_count_lines SET adjustment_movement_id=? WHERE id=?', (mid, ln['line_id']))
        moves.append(mid)
    done = c.execute("UPDATE inventory_counts SET status='aprobada',decided_by=?,decided_at=?,decision_reason=? WHERE id=? AND status='en_revision'",
                     (user['id'], _stamp(now), reason, row['id'])).rowcount
    if not done:
        raise CountError('El conteo cambió mientras tanto. Recarga la página.', 409)
    inventory.event(c, now, user, 'conteo_aprobado', 'Conteo %s aprobado con %d ajuste(s): %s' % (code(row['id']), len(moves), reason))
    return {'status': 'aprobada', 'movements': moves}


def report_csv(rep):
    import csv
    import io
    out = io.StringIO()
    w = csv.writer(out, delimiter=';')
    k = rep['count']
    w.writerow(['PC-DOCTOR S.A. · Conciliación de inventario físico', k['code'], k['title'], k['status_label']])
    w.writerow(['Producto', 'Código', 'Registrado', 'Físico', 'Diferencia', 'Costo promedio', 'Valor de la diferencia', 'Unidades no encontradas', 'Observación'])
    for ln in rep['lines']:
        w.writerow([ln['name'], ln['code'], ln['expected'], '' if ln['counted'] is None else ln['counted'], '' if ln['difference'] is None else ln['difference'],
                    ('%.2f' % (ln['average_cents'] / 100)).replace('.', ','), ('%.2f' % (ln['difference_cents'] / 100)).replace('.', ','),
                    ', '.join(u['serial'] or u['internal_code'] for u in ln['missing_units']), ln['note']])
    return '﻿' + out.getvalue()
