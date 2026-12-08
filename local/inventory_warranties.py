"""Inventory Control Premium 5.0 · Vista centralizada de garantías (migración 148).

- Garantía al cliente: la que PC-DOCTOR y el fabricante dan por una unidad vendida o instalada (ya existente en `inventory_units`).
- Garantía de compra: la que el PROVEEDOR da a PC-DOCTOR por una unidad. Solo existe si alguien la registra con sus fechas: no se inventa.
- Reclamaciones del cliente o al proveedor con historial inmutable de estados.
Sin la migración 148 la vista muestra las garantías al cliente y avisa que lo demás requiere aplicarla."""
import re
from datetime import date

import inventory

CLAIM_KINDS = {'cliente': 'Del cliente', 'proveedor': 'Al proveedor'}
CLAIM_STATUS = {'abierta': 'Abierta', 'en_proceso': 'En proceso', 'resuelta': 'Resuelta', 'rechazada': 'Rechazada'}
NEXT = {'abierta': ('en_proceso', 'resuelta', 'rechazada'), 'en_proceso': ('resuelta', 'rechazada'), 'resuelta': (), 'rechazada': ()}
KEY = re.compile(r'[A-Za-z0-9-]{16,64}')


class WarrantyError(inventory.InventoryError):
    pass


def installed(c):
    return bool(c.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='inventory_warranty_claims'").fetchone())


def require(c):
    if not installed(c):
        raise WarrantyError('Las garantías de compra y las reclamaciones requieren aplicar la migración 148 desde Sistema → Migraciones.', 409)


def _admin(user):
    if user['role'] != 'administrador':
        raise WarrantyError('Acceso no permitido.', 403)


def _text(value, limit):
    return re.sub(r'\s+', ' ', str(value or '')).strip()[:limit]


def _day(value, field):
    raw = str(value or '').strip()
    try:
        return date.fromisoformat(raw).isoformat() if re.fullmatch(r'\d{4}-\d{2}-\d{2}', raw) else None
    except ValueError:
        return None


def _unit(c, unit_id):
    row = c.execute('SELECT * FROM inventory_units WHERE id=?', (int(unit_id) if str(unit_id).isdigit() else 0,)).fetchone()
    if not row:
        raise WarrantyError('Unidad no encontrada.', 404)
    return row


def set_purchase(c, unit_id, data, user, now):
    """Registra o corrige la garantía del proveedor de una unidad (fechas obligatorias; proveedor y documento del ingreso por defecto)."""
    _admin(user)
    require(c)
    unit = _unit(c, unit_id)
    starts, ends = _day(data.get('starts_on'), 'starts_on'), _day(data.get('ends_on'), 'ends_on')
    fields = {}
    if not starts:
        fields['starts_on'] = 'Fecha de inicio obligatoria.'
    if not ends:
        fields['ends_on'] = 'Fecha de vencimiento obligatoria.'
    elif starts and ends < starts:
        fields['ends_on'] = 'Vence antes de empezar.'
    if fields:
        raise WarrantyError('Revisa las fechas de la garantía del proveedor.', fields=fields)
    entry = c.execute('SELECT supplier_id,document FROM inventory_movements WHERE id=?', (unit['entry_movement_id'],)).fetchone() if unit['entry_movement_id'] else None
    supplier = str(data.get('supplier_id', '') or '')
    supplier_id = int(supplier) if supplier.isdigit() else (entry['supplier_id'] if entry else None)
    if supplier_id and not c.execute('SELECT 1 FROM suppliers WHERE id=?', (supplier_id,)).fetchone():
        raise WarrantyError('Proveedor no encontrado.', 404, {'supplier_id': 'Proveedor no válido.'})
    document = _text(data.get('document'), 60) or (entry['document'] if entry else '')
    stamp = now.isoformat(timespec='seconds')
    old = c.execute('SELECT * FROM inventory_purchase_warranties WHERE unit_id=?', (unit['id'],)).fetchone()
    if old:
        c.execute('UPDATE inventory_purchase_warranties SET supplier_id=?,document=?,starts_on=?,ends_on=?,note=?,recorded_by=?,recorded_at=? WHERE id=?',
                  (supplier_id, document, starts, ends, _text(data.get('note'), 300), user['id'], stamp, old['id']))
        detail = 'Garantía del proveedor de %s corregida: %s → %s (antes %s → %s).' % (unit['internal_code'], starts, ends, old['starts_on'], old['ends_on'])
    else:
        c.execute('INSERT INTO inventory_purchase_warranties(unit_id,supplier_id,document,starts_on,ends_on,note,recorded_by,recorded_at) VALUES (?,?,?,?,?,?,?,?)',
                  (unit['id'], supplier_id, document, starts, ends, _text(data.get('note'), 300), user['id'], stamp))
        detail = 'Garantía del proveedor de %s registrada: %s → %s.' % (unit['internal_code'], starts, ends)
    inventory.event(c, now, user, 'garantia_compra', detail, item_id=unit['item_id'], supplier_id=supplier_id, unit_id=unit['id'])
    return {'unit_id': unit['id']}


def open_claim(c, unit_id, data, user, now):
    _admin(user)
    require(c)
    unit = _unit(c, unit_id)
    key = str(data.get('request_key', '') or '').strip()
    if key:
        if not KEY.fullmatch(key):
            raise WarrantyError('Solicitud no válida. Recarga la página.')
        same = c.execute('SELECT id FROM inventory_warranty_claims WHERE request_key=?', (key,)).fetchone()
        if same:
            return {'id': same['id'], 'duplicate': True}
    kind = str(data.get('kind', ''))
    if kind not in CLAIM_KINDS:
        raise WarrantyError('Indica si la reclamación es del cliente o al proveedor.', fields={'kind': 'Tipo obligatorio.'})
    if kind == 'cliente' and unit['status'] not in ('vendida', 'consumida'):
        raise WarrantyError('Una reclamación del cliente requiere una unidad vendida o instalada.', 409, {'kind': 'La unidad no se entregó a un cliente.'})
    reason = _text(data.get('reason'), 500)
    if len(reason) < 5:
        raise WarrantyError('Describe la falla o el motivo (5 a 500 caracteres).', fields={'reason': 'Motivo obligatorio.'})
    stamp = now.isoformat(timespec='seconds')
    claim_id = c.execute('INSERT INTO inventory_warranty_claims(unit_id,kind,reason,document,opened_by,opened_at,request_key) VALUES (?,?,?,?,?,?,?)',
                         (unit['id'], kind, reason, _text(data.get('document'), 60), user['id'], stamp, key or None)).lastrowid
    c.execute("INSERT INTO inventory_warranty_claim_events(claim_id,status,note,actor_id,created_at) VALUES (?,'abierta',?,?,?)", (claim_id, reason, user['id'], stamp))
    inventory.event(c, now, user, 'garantia_reclamo', 'Reclamación %s de garantía de %s abierta.' % (CLAIM_KINDS[kind].lower(), unit['internal_code']), item_id=unit['item_id'], unit_id=unit['id'])
    return {'id': claim_id}


def update_claim(c, claim_id, data, user, now):
    _admin(user)
    require(c)
    row = c.execute('SELECT * FROM inventory_warranty_claims WHERE id=?', (int(claim_id),)).fetchone()
    if not row:
        raise WarrantyError('Reclamación no encontrada.', 404)
    status = str(data.get('status', ''))
    if status not in NEXT[row['status']]:
        raise WarrantyError('La reclamación está %s y no puede pasar a ese estado.' % CLAIM_STATUS[row['status']].lower(), 409, {'status': 'Estado no válido.'})
    note = _text(data.get('note'), 500)
    if status in ('resuelta', 'rechazada') and len(note) < 5:
        raise WarrantyError('Indica la resolución (5 a 500 caracteres).', fields={'note': 'Resolución obligatoria.'})
    stamp = now.isoformat(timespec='seconds')
    done = c.execute('UPDATE inventory_warranty_claims SET status=?,resolution=CASE WHEN ? IN (\'resuelta\',\'rechazada\') THEN ? ELSE resolution END,updated_by=?,updated_at=? WHERE id=? AND status=?',
                     (status, status, note, user['id'], stamp, row['id'], row['status'])).rowcount
    if not done:
        raise WarrantyError('La reclamación cambió mientras tanto. Recarga la página.', 409)
    c.execute('INSERT INTO inventory_warranty_claim_events(claim_id,status,note,actor_id,created_at) VALUES (?,?,?,?,?)', (row['id'], status, note, user['id'], stamp))
    return {'id': row['id'], 'status': status}


def _claims(c, unit_ids):
    if not unit_ids or not installed(c):
        return {}
    marks = ','.join('?' * len(unit_ids))
    names = {r[0]: r[1] for r in c.execute('SELECT id,name FROM users')}
    events = {}
    for e in c.execute('SELECT e.* FROM inventory_warranty_claim_events e JOIN inventory_warranty_claims k ON k.id=e.claim_id WHERE k.unit_id IN (%s) ORDER BY e.id' % marks, unit_ids):
        events.setdefault(e['claim_id'], []).append({'status': e['status'], 'label': CLAIM_STATUS.get(e['status'], e['status']), 'note': e['note'], 'by': names.get(e['actor_id'], ''), 'at': e['created_at']})
    out = {}
    for k in c.execute('SELECT * FROM inventory_warranty_claims WHERE unit_id IN (%s) ORDER BY id DESC' % marks, unit_ids):
        out.setdefault(k['unit_id'], []).append({'id': k['id'], 'kind': k['kind'], 'kind_label': CLAIM_KINDS[k['kind']], 'status': k['status'], 'status_label': CLAIM_STATUS[k['status']],
                                                 'reason': k['reason'], 'document': k['document'], 'resolution': k['resolution'], 'opened_at': k['opened_at'],
                                                 'opened_by': names.get(k['opened_by'], ''), 'history': events.get(k['id'], []), 'next': list(NEXT[k['status']])})
    return out


def center(c, today, view='cliente', state='', q=''):
    """Vista centralizada. `cliente`: garantías otorgadas (PC-DOCTOR y fabricante) con su responsable (quien registró la salida).
    `proveedor`: garantías de compra registradas. Ambas con su historial de reclamaciones."""
    import inventory_center as center_
    ready = installed(c)
    names = {r[0]: r[1] for r in c.execute('SELECT id,name FROM users')}
    if view == 'proveedor':
        rows = []
        if ready:
            words = [w for w in str(q or '').lower().split() if w]
            for r in c.execute('SELECT w.*,u.internal_code,u.serial,u.status unit_status,u.item_id,g.name product,s.name supplier FROM inventory_purchase_warranties w '
                               'JOIN inventory_units u ON u.id=w.unit_id JOIN inventory_items i ON i.id=u.item_id JOIN catalog_items g ON g.id=i.catalog_id '
                               'LEFT JOIN suppliers s ON s.id=w.supplier_id ORDER BY w.ends_on, w.id LIMIT 1000'):
                if words and not all(w in ' '.join(str(v or '') for v in (r['product'], r['serial'], r['internal_code'], r['supplier'], r['document'])).lower() for w in words):
                    continue
                cover = center_._coverage(r['starts_on'], r['ends_on'], today)
                if state and cover['state'] != state:
                    continue
                rows.append({'unit_id': r['unit_id'], 'product': r['product'], 'internal_code': r['internal_code'], 'serial': r['serial'], 'unit_status': r['unit_status'],
                             'supplier': r['supplier'] or '', 'document': r['document'], 'coverage': cover, 'responsible': names.get(r['recorded_by'], ''), 'note': r['note']})
    else:
        data = center_.warranties(c, today, state, q)
        rows = data['rows']
        movers = {}
        ids = [r['unit_id'] for r in rows]
        for chunk in range(0, len(ids), 500):
            part = ids[chunk:chunk + 500]
            if part:
                for r in c.execute('SELECT u.id,m.created_by FROM inventory_units u JOIN inventory_movements m ON m.id=u.exit_movement_id WHERE u.id IN (%s)' % ','.join('?' * len(part)), part):
                    movers[r[0]] = names.get(r[1], '')
        for r in rows:
            r['responsible'] = movers.get(r['unit_id'], '')
    claims = _claims(c, [r['unit_id'] for r in rows])
    for r in rows:
        r['claims'] = claims.get(r['unit_id'], [])
    states = {}
    for r in rows:
        s = (r['coverage'] if view == 'proveedor' else r['store'])['state']
        states[s] = states.get(s, 0) + 1
    return {'view': 'proveedor' if view == 'proveedor' else 'cliente', 'rows': rows, 'counts': states, 'states': center_.WARRANTY_STATES, 'installed': ready,
            'claim_status': CLAIM_STATUS, 'claim_kinds': CLAIM_KINDS}


def expiring(c, today, days=None):
    """Vencimientos próximos con información válida (fechas registradas), para avisos: nunca se estiman fechas."""
    import inventory_center as center_
    limit = days if days is not None else center_.SOON_DAYS
    out = {'cliente': 0, 'proveedor': 0}
    end = date.fromordinal(today.toordinal() + limit).isoformat()
    out['cliente'] = c.execute("SELECT COUNT(*) FROM inventory_units WHERE status IN ('vendida','consumida') AND store_warranty_to!='' AND store_warranty_to BETWEEN ? AND ?",
                               (today.isoformat(), end)).fetchone()[0]
    if installed(c):
        out['proveedor'] = c.execute("SELECT COUNT(*) FROM inventory_purchase_warranties w JOIN inventory_units u ON u.id=w.unit_id WHERE u.status IN ('disponible','reservada') "
                                     "AND w.ends_on BETWEEN ? AND ?", (today.isoformat(), end)).fetchone()[0]
    return out
