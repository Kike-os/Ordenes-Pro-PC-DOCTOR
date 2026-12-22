"""Cotizaciones y proformas: productos del inventario o del catálogo y servicios, descuentos autorizados, impuestos (precios con IVA
incluido, como en el catálogo), forma de pago y financiamiento con tarjeta (tabla DATAFAST de la base), vigencia, condiciones, envío por
enlace privado, aprobación del cliente con evidencia, versiones, anticipos y conversión controlada a factura.

- Una proforma no es un comprobante tributario. La conversión crea un borrador de factura en el ambiente de pruebas; nada se emite al SRI.
- Un descuento mayor al autorizado exige la aprobación de administración con su motivo, que queda registrada en la partida.
- La aprobación del cliente guarda fecha, hora, versión aceptada, identidad comprobada (últimos cuatro dígitos de su identificación),
  firma manuscrita y una huella de la evidencia. Lo aprobado no se cambia: un cambio es una versión nueva.
- El financiamiento es informativo: el interés del diferido lo cobra el banco emisor y no altera los importes ni los impuestos facturables."""
import json
import re
import secrets
import sqlite3
from datetime import date, datetime, timedelta
from itertools import zip_longest

import banking
import card_finance
import invoicing
import quotes
import public_identity

STATUS = {'borrador': 'Borrador', 'enviada': 'Enviada', 'vista': 'Vista por el cliente', 'aprobada': 'Aprobada', 'parcial': 'Aprobada parcialmente', 'rechazada': 'Rechazada',
          'modificacion': 'Modificación solicitada', 'vencida': 'Vencida', 'convertida': 'Convertida a factura', 'reemplazada': 'Reemplazada por otra versión', 'cancelada': 'Cancelada'}
ORIGINS = {'cliente': 'Desde el cliente', 'orden': 'Desde una orden', 'catalogo': 'Desde el catálogo', 'directa': 'Factura directa', 'inventario': 'Venta del inventario'}
PAYMENT = {'efectivo': 'Efectivo', 'transferencia': 'Transferencia bancaria', 'deposito': 'Depósito bancario', 'debito': 'Tarjeta de débito', 'credito_corriente': 'Tarjeta de crédito corriente',
           'diferido_con_intereses': 'Tarjeta de crédito diferida con intereses', 'diferido_sin_intereses': 'Tarjeta de crédito diferida sin intereses', 'mixto': 'Pago mixto'}
EDITABLE = ('borrador', 'modificacion')
ADVANCE_LABELS = {'efectivo': 'Efectivo', 'transferencia': 'Transferencia', 'deposito': 'Depósito', 'debito': 'Tarjeta de débito', 'credito': 'Tarjeta de crédito', 'cheque': 'Cheque', 'otro': 'Otro'}
DECIDABLE = ('enviada', 'vista')
FREE_DISCOUNT_BP = 1000  # hasta 10 % sin autorización; por encima, solo administración con motivo
# Recargo por pago con tarjeta de crédito: partida propia (servicio con IVA) que el servidor añade y recalcula; nunca la escribe el personal.
SURCHARGE_CODE = 'RECARGO-TARJETA'
CREDIT_METHODS = ('credito_corriente', 'diferido_con_intereses', 'diferido_sin_intereses')
LINK_DAYS = 15
MAX_FAILED = 6
METHOD = 'Enlace privado y últimos cuatro dígitos de la identificación del cliente'
CONDITIONS = '\n'.join((
    '1. Vigencia', 'Los precios y la disponibilidad se mantienen hasta la fecha de vencimiento indicada.',
    '2. Naturaleza del documento', 'Esta proforma no es un comprobante de venta ni tiene validez tributaria. La factura se emite al confirmar la venta.',
    '3. Financiamiento', 'Las cuotas con tarjeta son referenciales: el interés del diferido lo cobra el banco emisor según su calendario.',
    '4. Garantías', 'Las garantías de PC-DOCTOR y del fabricante se detallan en la factura y en el certificado de garantía.'))


class ProformaError(ValueError):
    def __init__(self, message, status=400, fields=None):
        super().__init__(message)
        self.status, self.fields = status, fields or {}


def stamp(now):
    return now.isoformat(timespec='seconds')


usd = quotes.usd


def event(c, pid, name, detail, now, user=None, actor=''):
    c.execute('INSERT INTO proforma_events(proforma_id,event,detail,actor_id,actor,created_at) VALUES (?,?,?,?,?,?)',
              (pid, name, detail[:800], user['id'] if user else None, actor or (user['name'] if user else 'Sistema'), stamp(now)))


def get(c, pid):
    row = c.execute("SELECT p.*, CASE WHEN replace(cl.identification, ' ', '')=p.client_identification THEN cl.document_type ELSE '' END client_document_type FROM proformas p LEFT JOIN clients cl ON cl.id=p.client_id WHERE p.id=?", (pid,)).fetchone() if str(pid).isdigit() else None
    if not row:
        raise ProformaError('Proforma no encontrada.', 404)
    return row


def items_of(c, pid):
    return [dict(r) for r in c.execute('SELECT * FROM proforma_items WHERE proforma_id=? ORDER BY position,id', (pid,))]


def line_amounts(item, rate_bp):
    gross = item['quantity'] * item['unit_cents']
    net = max(0, gross - item['discount_cents'])
    base, tax, _ = invoicing.split_inclusive(net, rate_bp if item['taxed'] else 0)
    return {'gross_cents': gross, 'net_cents': net, 'base_cents': base, 'tax_cents': tax}


def totals(items, rate_bp, only_approved=False):
    rows = [i for i in items if not only_approved or i['status'] == 'aprobado']
    amounts = [line_amounts(i, rate_bp) for i in rows]
    return {'subtotal_cents': sum(a['base_cents'] for a in amounts), 'tax_cents': sum(a['tax_cents'] for a in amounts), 'discount_cents': sum(i['discount_cents'] for i in rows),
            'total_cents': sum(a['net_cents'] for a in amounts), 'count': len(rows)}


def expire(c, row, today):
    """Una proforma enviada o vista cuya fecha de vencimiento pasó queda «vencida» (solo al consultarla; no se borra nada)."""
    if row['status'] in DECIDABLE and row['valid_until'] < today:
        c.execute("UPDATE proformas SET status='vencida',updated_at=? WHERE id=? AND status IN ('enviada','vista')", (today + 'T00:00:00', row['id']))
        c.execute("UPDATE proforma_links SET revoked_at=? WHERE proforma_id=? AND revoked_at=''", (today + 'T00:00:00', row['id']))
        return get(c, row['id'])
    return row


def _client(c, data):
    cid = str(data.get('client_id', '') or '')
    if cid.isdigit():
        row = c.execute('SELECT id,name,identification,address,main_street,phone,email FROM clients WHERE id=?', (int(cid),)).fetchone()
        if not row:
            raise ProformaError('Cliente no encontrado.', 404, {'client_id': 'Cliente no encontrado.'})
        return {'client_id': row['id'], 'client_name': row['name'] or '', 'client_identification': re.sub(r'\s', '', row['identification'] or ''),
                'client_address': (row['address'] or row['main_street'] or '')[:300], 'client_phone': row['phone'] or '', 'client_email': row['email'] or ''}
    text = lambda key, size: re.sub(r'\s+', ' ', str(data.get(key, '') or '')).strip()[:size]
    out = {'client_id': None, 'client_name': text('client_name', 300), 'client_identification': re.sub(r'\s', '', str(data.get('client_identification', '') or ''))[:20],
           'client_address': text('client_address', 300), 'client_phone': __import__('phones').tidy(text('client_phone', 40), 40), 'client_email': text('client_email', 200).lower()}
    errors = {}
    if len(out['client_name']) < 3:
        errors['client_name'] = 'Nombre o razón social del cliente.'
    if out['client_identification'] and not re.fullmatch(r'[A-Za-z0-9]{5,20}', out['client_identification']):
        errors['client_identification'] = 'Identificación no válida.'
    if out['client_email'] and not re.fullmatch(r'[^\s@<>]+@[^\s@<>.]+(?:\.[^\s@<>.]+)+', out['client_email']):
        errors['client_email'] = 'Correo no válido.'
    if errors:
        raise ProformaError('Revisa los datos del cliente.', 400, errors)
    return out


def _items(c, raw, user, rate_bp):
    try:
        items = json.loads(raw) if isinstance(raw, str) else (raw or [])
    except ValueError:
        raise ProformaError('Partidas no válidas.', 400, {'items': 'Partidas no válidas.'})
    if not isinstance(items, list) or not 1 <= len(items) <= 60:
        raise ProformaError('Agrega entre 1 y 60 productos o servicios.', 400, {'items': 'Agrega al menos una partida.'})
    out, errors = [], {}
    for n, item in enumerate(items):
        if not isinstance(item, dict):
            raise ProformaError('Partidas no válidas.', 400, {'items': 'Partidas no válidas.'})
        kind = 'producto' if item.get('kind') == 'producto' else 'servicio'
        catalog = inventory = None
        code = ''
        if str(item.get('inventory_item_id', '')).isdigit():
            inventory = c.execute('SELECT i.*,k.name,k.price_cents,k.taxed,k.code FROM inventory_items i JOIN catalog_items k ON k.id=i.catalog_id WHERE i.id=? AND i.active=1',
                                  (int(item['inventory_item_id']),)).fetchone()
            if not inventory:
                errors['item_%d' % n] = 'Producto del inventario no disponible.'
                continue
            catalog, kind, code = inventory['catalog_id'], 'producto', inventory['code'] or inventory['sku'] or ''
        elif str(item.get('catalog_id', '')).isdigit():
            row = c.execute('SELECT id,code FROM catalog_items WHERE id=?', (int(item['catalog_id']),)).fetchone()
            if not row:
                errors['item_%d' % n] = 'Producto o servicio del catálogo no disponible.'
                continue
            catalog, code = row['id'], row['code'] or ''
        else:
            code = re.sub(r'[^A-Za-z0-9._/-]', '', str(item.get('code', '') or ''))  # código propio de una partida manual
        description = re.sub(r'\s+', ' ', str(item.get('description', '') or '')).strip()[:300]
        if len(description) < 2:
            errors['item_%d' % n] = 'Describe la partida.'
            continue
        try:
            quantity = int(str(item.get('quantity', '1')).strip())
        except ValueError:
            quantity = 0
        if not 1 <= quantity <= 100000:
            errors['item_%d' % n] = 'Cantidad entera mayor que cero.'
            continue
        try:
            unit = quotes.cents(str(item.get('unit_price', '')).strip(), 'unit_price')
            discount = quotes.cents(str(item.get('discount', '') or '0').strip() or '0', 'discount') if str(item.get('discount', '') or '').strip() not in ('', '0', '0,00', '0.00') else 0
        except quotes.QuoteError:
            errors['item_%d' % n] = 'Precio o descuento no válido (USD con hasta dos decimales).'
            continue
        gross = quantity * unit
        if discount > gross:
            errors['item_%d' % n] = 'El descuento supera el importe de la partida.'
            continue
        authorization = ''
        allowed = inventory['max_discount_bp'] if inventory is not None and 'max_discount_bp' in inventory.keys() and inventory['max_discount_bp'] else FREE_DISCOUNT_BP
        minimum = inventory['min_price_cents'] if inventory is not None and 'min_price_cents' in inventory.keys() else 0
        problems = []
        if gross and discount * 10000 > gross * allowed:
            problems.append('descuento mayor al %s %%' % ('%g' % (allowed / 100)).replace('.', ','))
        if minimum and quantity and (gross - discount) < minimum * quantity:
            problems.append('precio menor al mínimo (%s)' % usd(minimum))
        if unit == 0:
            problems.append('precio $0,00')
        if problems:
            reason = re.sub(r'\s+', ' ', str(item.get('authorization', '') or '')).strip()[:200]
            if user['role'] != 'administrador' or len(reason) < 10:
                errors['item_%d' % n] = 'Requiere autorización de administración con motivo: ' + '; '.join(problems) + '.'
                continue
            authorization = '%s · %s: %s' % (user['name'], '; '.join(problems), reason)
        taxed = 0 if str(item.get('taxed', '1')) in ('0', 'false') else 1
        out.append({'position': n + 1, 'kind': kind, 'catalog_id': catalog, 'inventory_item_id': inventory['id'] if inventory is not None else None, 'code': code[:25],
                    'description': description, 'quantity': quantity, 'unit_cents': unit, 'discount_cents': discount, 'taxed': taxed, 'status': 'pendiente', 'authorization': authorization})
    if errors:
        raise ProformaError('Revisa las partidas señaladas.', 400, errors)
    return out


def surcharge_label(cfg):
    pct = ('%.2f' % (cfg['percent_bp'] / 100)).rstrip('0').rstrip('.').replace('.', ',')
    return 'Recargo por pago con tarjeta de crédito (%s %%%s)' % (pct, (' + ' + usd(cfg['fixed_cents'])) if cfg['fixed_cents'] else '')


def surcharge_item(c, base_cents, method, today, position=0):
    """Partida del recargo por pago con tarjeta de crédito si la configuración lo traslada al cliente (Tarjetas y DATAFAST → Recargo
    comercial: activo, a cargo del cliente, vigente y con ese método). Se calcula sobre el importe pagado con la tarjeta (IVA incluido) y
    lleva IVA, como el resto de la venta: el total queda en importe + recargo. None si no corresponde."""
    cfg = card_finance.surcharge_settings(c)
    if base_cents <= 0 or not card_finance._surcharge_applies(cfg, method, today):
        return None
    amount = card_finance.percent_of(base_cents, cfg['percent_bp']) + cfg['fixed_cents']
    if amount <= 0:
        return None
    return {'position': position, 'kind': 'servicio', 'catalog_id': None, 'inventory_item_id': None, 'code': SURCHARGE_CODE, 'description': surcharge_label(cfg), 'quantity': 1,
            'unit_cents': amount, 'discount_cents': 0, 'taxed': 1, 'status': 'pendiente', 'authorization': ''}


def _financing(c, method, data, total, today):
    """Detalle informativo del financiamiento con tarjeta (con los factores de la base). Vacío si la forma de pago no es tarjeta."""
    if method not in ('credito_corriente', 'diferido_con_intereses', 'diferido_sin_intereses') or total <= 0:
        return {}
    try:
        result = card_finance.simulate(c, {'amount': '%d.%02d' % divmod(total, 100), 'method': method, 'bank': data.get('card_bank', ''), 'brand': data.get('card_brand', ''),
                                           'category': data.get('card_category', ''), 'months': data.get('card_months', '')}, today)
    except card_finance.CardError as error:
        fields = {'card_' + ('bank' if k == 'category' else k): v for k, v in error.fields.items()}
        raise ProformaError(str(error), error.status, fields or {'card_bank': str(error)})
    keep = ('method', 'method_label', 'bank', 'brand', 'category', 'group', 'months', 'base_cents', 'surcharge_cents', 'surcharge_bp', 'financeable_cents', 'factor_bp', 'interest_cents',
            'total_cents', 'installment_cents', 'installments', 'factor_source', 'warnings')
    return {k: result[k] for k in keep}


def save(c, data, user, now, pid=None):
    """Crea o actualiza una proforma en borrador (o con modificación solicitada)."""
    today = now.date()
    row = get(c, pid) if pid else None
    if row and row['status'] not in EDITABLE:
        raise ProformaError('Esta proforma ya fue enviada o decidida: crea una versión nueva para cambiarla.', 409)
    key = str(data.get('request_key', '') or '').strip()
    if not row and key:
        if not re.fullmatch(r'[A-Za-z0-9-]{16,64}', key):
            raise ProformaError('Solicitud no válida. Recarga la página.', 400)
        same = c.execute('SELECT id FROM proformas WHERE request_key=?', (key,)).fetchone()
        if same:
            return same['id']
    origin = str(data.get('origin', row['origin'] if row else 'cliente'))
    if origin not in ORIGINS:
        raise ProformaError('Origen no válido.', 400)
    client = _client(c, data)
    rate = quotes.tax_rate(c)
    items = _items(c, data.get('items', '[]'), user, rate)
    valid = str(data.get('valid_until', '') or '').strip() or (today + timedelta(days=15)).isoformat()
    try:
        valid_date = date.fromisoformat(valid)
    except ValueError:
        raise ProformaError('Fecha de vencimiento no válida.', 400, {'valid_until': 'Fecha no válida.'})
    if valid_date < today or valid_date > today + timedelta(days=365):
        raise ProformaError('La vigencia debe estar entre hoy y un año.', 400, {'valid_until': 'Fecha fuera de rango.'})
    method = str(data.get('payment_method', 'efectivo'))
    if method not in PAYMENT:
        raise ProformaError('Elige la forma de pago.', 400, {'payment_method': 'Forma de pago no válida.'})
    # El recargo por tarjeta no es una partida que el cliente apruebe: se añade al facturar, sobre lo que se pague con la tarjeta. Aquí solo se
    # muestra como información en el financiamiento; una partida de recargo recibida al editar se descarta.
    items = [i for i in items if i['code'] != SURCHARGE_CODE]
    t = totals(items, rate)
    financing = _financing(c, method, data, t['total_cents'], today.isoformat())
    account = None
    if str(data.get('bank_account_id', '') or '').isdigit():
        account = c.execute('SELECT * FROM bank_accounts WHERE id=? AND active=1', (int(data['bank_account_id']),)).fetchone()
        if not account:
            raise ProformaError('Cuenta bancaria no disponible.', 400, {'bank_account_id': 'Cuenta no disponible.'})
        if not account['verified']:
            raise ProformaError('Esa cuenta está pendiente de verificación: no se puede usar en documentos para clientes.', 409, {'bank_account_id': 'Cuenta sin verificar.'})
    notes = re.sub(r'[ \t]+', ' ', str(data.get('notes', '') or '')).strip()[:1000]
    conditions = str(data.get('conditions', '') or '').strip()[:4000] or CONDITIONS
    order = order_brief(c, data['order_id']) if not row and str(data.get('order_id', '') or '').strip() else None
    if origin == 'orden' and not row and not order:
        raise ProformaError('Indica la orden de servicio de esta proforma.', 400, {'order_id': 'Orden obligatoria.'})
    order_id = order['id'] if order else None
    link_note = _check_client({'client_id': client['client_id'], 'client_identification': client['client_identification'], 'client_name': client['client_name']}, order, data) if order else ''
    values = dict(client, valid_until=valid_date.isoformat(), payment_method=method, financing=json.dumps(financing, ensure_ascii=False), bank_account_id=account['id'] if account else None,
                  notes=notes, conditions=conditions, tax_rate_bp=rate, subtotal_cents=t['subtotal_cents'], discount_cents=t['discount_cents'], tax_cents=t['tax_cents'],
                  total_cents=t['total_cents'], updated_at=stamp(now))
    if row:
        c.execute('UPDATE proformas SET ' + ','.join(k + '=?' for k in values) + ",status='borrador' WHERE id=?", (*values.values(), row['id']))
        c.execute('DELETE FROM proforma_items WHERE proforma_id=?', (row['id'],))
        pid = row['id']
        event(c, pid, 'editada', 'Proforma actualizada: %d partidas, total %s.' % (len(items), usd(t['total_cents'])), now, user)
    else:
        nid, code = banking.next_code(c, 'proformas', 'PF')
        c.execute('INSERT INTO proformas(id,code,version,origin,order_id,issue_date,status,created_by,created_at,request_key,' + ','.join(values) + ') VALUES (?,?,1,?,?,?,?,?,?,?,' + ','.join('?' * len(values)) + ')',
                  (nid, code, origin, order_id, today.isoformat(), 'borrador', user['id'], stamp(now), key or None, *values.values()))
        pid = nid
        event(c, pid, 'creada', 'Proforma %s creada (%s): %d partidas, total %s.' % (code, ORIGINS[origin], len(items), usd(t['total_cents'])), now, user)
        if order:
            event(c, pid, 'vinculada', 'Vinculada a la orden %s al crearla.%s' % (order['code'], link_note), now, user)
            _order_event(c, order['id'], now, 'Proforma %s creada %s: %d partidas, total %s.%s' % (code, 'desde la orden' if origin == 'orden' else 'y vinculada', len(items), usd(t['total_cents']), link_note), user)
    for item in items:
        c.execute('INSERT INTO proforma_items(proforma_id,position,kind,catalog_id,inventory_item_id,code,description,quantity,unit_cents,discount_cents,taxed,status,authorization) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)',
                  (pid, item['position'], item['kind'], item['catalog_id'], item['inventory_item_id'], item['code'], item['description'], item['quantity'], item['unit_cents'],
                   item['discount_cents'], item['taxed'], 'aprobado' if origin == 'directa' else 'pendiente', item['authorization']))
        if item['authorization']:
            event(c, pid, 'autorizacion', 'Partida «%s» autorizada: %s' % (item['description'], item['authorization']), now, user)
    if origin == 'directa' and str(data.get('finalize', '')) in ('1', 'true'):
        # Venta directa (sin cotización al cliente): queda aprobada internamente para facturarla; no es una aceptación del cliente.
        c.execute("UPDATE proformas SET status='aprobada',decided_at=? WHERE id=?", (stamp(now), pid))
        event(c, pid, 'aprobada', 'Venta directa registrada por el personal (sin cotización enviada al cliente).', now, user)
    return pid


def detail(c, pid, now):
    import proforma_whatsapp
    release_discarded(c, now, None, pid)
    row = expire(c, get(c, pid), now.date().isoformat())
    items = items_of(c, row['id'])
    for item in items:
        item.update(line_amounts(item, row['tax_rate_bp']))
    p = dict(row, status_label=STATUS[row['status']], origin_label=ORIGINS[row['origin']], payment_label=PAYMENT[row['payment_method']], financing=json.loads(row['financing'] or '{}'))
    p['order'] = order_brief(c, row['order_id']) if row['order_id'] else None
    account = c.execute('SELECT * FROM bank_accounts WHERE id=?', (row['bank_account_id'],)).fetchone() if row['bank_account_id'] else None
    advances = [dict(a, method_label=ADVANCE_LABELS.get(a['method'], a['method']))
                for a in c.execute("SELECT a.*,COALESCE(u.name,'') actor,(SELECT t.status FROM bank_transfers t WHERE t.advance_id=a.id) transfer_status FROM advances a LEFT JOIN users u ON u.id=a.created_by "
                                   'WHERE a.proforma_id=? ORDER BY a.id', (row['id'],))]
    paid = sum(a['amount_cents'] for a in advances if not a['voided_at'])
    approved = totals(items, row['tax_rate_bp'], only_approved=True)
    versions = [dict(v, status_label=STATUS[v['status']]) for v in c.execute('SELECT id,code,version,status,total_cents,created_at FROM proformas WHERE id IN (WITH RECURSIVE up(id,parent) AS '
                                                                            '(SELECT id,parent_id FROM proformas WHERE id=? UNION SELECT p.id,p.parent_id FROM proformas p JOIN up ON p.id=up.parent) SELECT id FROM up) '
                                                                            'OR parent_id=? ORDER BY version', (row['id'], row['id']))]
    acceptance = c.execute('SELECT decision,signer_name,method,evidence_hash,created_at FROM proforma_acceptances WHERE proforma_id=? ORDER BY id DESC LIMIT 1', (row['id'],)).fetchone()
    invoice = c.execute('SELECT id,status,total_cents,establishment,emission_point,sequential FROM invoices WHERE id=?', (row['invoice_id'],)).fetchone() if row['invoice_id'] else None
    events = [dict(r) for r in c.execute('SELECT event,detail,actor,created_at FROM proforma_events WHERE proforma_id=? ORDER BY id DESC', (row['id'],))]
    return {'proforma': p, 'items': items, 'totals': totals(items, row['tax_rate_bp']), 'approved_totals': approved, 'advances': advances, 'paid_cents': paid,
            'balance_cents': max(0, (approved['total_cents'] if row['status'] in ('aprobada', 'parcial', 'convertida') else row['total_cents']) - paid),
            'bank_account': banking.public(account), 'payment_accounts': __import__('payment_delivery').accounts(c, 'proforma', row['id']), 'payment_ready': __import__('payment_delivery').installed(c), 'versions': versions, 'acceptance': dict(acceptance) if acceptance else None,
            'invoice': dict(invoice, number=invoicing.number(invoice)) if invoice else None, 'events': events,
            'whatsapp_history': proforma_whatsapp.history(c, row['id']), 'statuses': STATUS, 'payment_methods': PAYMENT,
            'overlaps': overlaps(c, row), 'can_link': row['status'] in LINKABLE, 'can_unlink': bool(row['order_id']) and row['origin'] != 'orden',
            'can_edit': row['status'] in EDITABLE, 'can_send': row['status'] in ('borrador', 'modificacion', 'enviada', 'vista'),
            'can_convert': row['status'] in ('aprobada', 'parcial') and not row['invoice_id'], 'can_version': row['status'] in ('enviada', 'vista', 'rechazada', 'modificacion', 'vencida', 'parcial', 'aprobada')}


def listing(c, f, now):
    today = now.date().isoformat()
    for row in c.execute("SELECT * FROM proformas WHERE status IN ('enviada','vista') AND valid_until<?", (today,)).fetchall():
        expire(c, row, today)
    release_discarded(c, now)  # borradores de factura descartados: sus proformas vuelven a estar disponibles para facturar
    where, args = ['1=1'], []
    if f.get('status') in STATUS:
        where.append('p.status=?')
        args.append(f['status'])
    if f.get('order') == 'con':
        where.append('p.order_id IS NOT NULL')
    elif f.get('order') == 'sin':
        where.append('p.order_id IS NULL')
    if f.get('q'):
        where.append("instr(lower(p.code||' '||p.client_name||' '||p.client_identification||' '||COALESCE((SELECT o.code FROM orders o WHERE o.id=p.order_id),'')),lower(?))>0")
        args.append(str(f['q'])[:80])
    rows = [dict(r, status_label=STATUS[r['status']], origin_label=ORIGINS[r['origin']]) for r in c.execute(
        "SELECT p.id,p.code,p.version,p.status,p.origin,p.client_name,p.client_identification,p.issue_date,p.valid_until,p.total_cents,p.payment_method,p.invoice_id,p.order_id,"
        "(SELECT o.code FROM orders o WHERE o.id=p.order_id) order_code,"
        "COALESCE((SELECT SUM(a.amount_cents) FROM advances a WHERE a.proforma_id=p.id AND a.voided_at=''),0) paid_cents FROM proformas p WHERE " + ' AND '.join(where) + ' ORDER BY p.id DESC LIMIT 300', args)]
    counts = {k: c.execute('SELECT COUNT(*) FROM proformas WHERE status=?', (k,)).fetchone()[0] for k in STATUS}
    return {'rows': rows, 'counts': counts, 'statuses': STATUS}


def send(c, pid, user, now, recipient=''):
    """Genera un enlace privado nuevo (el anterior se revoca) y marca la proforma como enviada. Devuelve el token (solo existe aquí)."""
    import proforma_whatsapp
    import proforma_mail

    row = expire(c, get(c, pid), now.date().isoformat())
    if row['status'] not in ('borrador', 'modificacion', 'enviada', 'vista'):
        raise ProformaError('Esta proforma no se puede enviar (%s).' % STATUS[row['status']].lower(), 409)
    if not re.sub(r'\D', '', row['client_identification'] or '') or len(re.sub(r'\D', '', row['client_identification'])) < 6:
        raise ProformaError('El cliente necesita una identificación registrada para comprobar su identidad al aprobar.', 409, {'client_identification': 'Identificación obligatoria para enviar.'})
    if c.execute("SELECT 1 FROM whatsapp_outbox WHERE event=? AND dedupe_key LIKE ? AND status='enviando'",
                 (proforma_whatsapp.EVENT, 'proforma:%d:%%' % row['id'])).fetchone():
        raise ProformaError('Hay un envío por WhatsApp en proceso. Vuelve a consultar su estado antes de generar un enlace nuevo.', 409)
    if c.execute("SELECT 1 FROM mail_outbox o WHERE o.request_key LIKE ? AND o.status='sending' AND NOT EXISTS "
                 " (SELECT 1 FROM mail_deliveries d WHERE d.outbox_key=o.request_key AND d.message_id=o.message_id "
                 "AND (d.resolved_at!='' OR d.status IN ('enviado','entregado','rebotado','demorado')))",
                 (proforma_mail.outbox_prefix(pid)+'%',)).fetchone():
        raise ProformaError('Consulta en Mail Pro el envío pendiente de confirmación antes de generar otro enlace.', 409)
    token = secrets.token_urlsafe(32)
    stamp_ = stamp(now)
    c.execute("UPDATE proforma_links SET revoked_at=? WHERE proforma_id=? AND revoked_at=''", (stamp_, row['id']))
    c.execute('INSERT INTO proforma_links(proforma_id,token_hash,created_at,expires_at) VALUES (?,?,?,?)',
              (row['id'], quotes.digest(token), stamp_, min(now + timedelta(days=LINK_DAYS), datetime.combine(date.fromisoformat(row['valid_until']), datetime.max.time(), now.tzinfo)).isoformat(timespec='seconds')))
    c.execute("UPDATE proformas SET status='enviada',sent_at=?,sent_to=?,updated_at=? WHERE id=?", (stamp_, recipient[:200], stamp_, row['id']))
    event(c, row['id'], 'enviada', 'Enlace privado generado para compartir con el cliente' + '.', now, user)
    return token


def lookup(c, token, now):
    if not re.fullmatch(r'[A-Za-z0-9_-]{30,80}', token or ''):
        return None, None
    link = c.execute('SELECT * FROM proforma_links WHERE token_hash=?', (quotes.digest(token),)).fetchone()
    if not link:
        return None, None
    row = expire(c, get(c, link['proforma_id']), now.date().isoformat())
    usable = not link['revoked_at'] and datetime.fromisoformat(link['expires_at']) >= now and link['failed'] < MAX_FAILED and row['status'] in DECIDABLE
    return row, dict(link, usable=usable)


def verify(c, row, link, last4, now):
    if len(public_identity.digits(row['client_identification'])) < 6:
        raise ProformaError('El cliente no tiene una identificación registrada. Comunícate con PC-DOCTOR.', 409)
    matched = public_identity.matches(last4, row['client_identification'], minimum=6)
    public_identity.record(c, 'proforma', matched, row['id'])
    if not matched:
        c.execute('UPDATE proforma_links SET failed=failed+1 WHERE id=?', (link['id'],))
        return False
    if not link['viewed_at']:
        c.execute('UPDATE proforma_links SET viewed_at=? WHERE id=?', (stamp(now), link['id']))
    if row['status'] == 'enviada':
        c.execute("UPDATE proformas SET status='vista',viewed_at=? WHERE id=? AND status='enviada'", (stamp(now), row['id']))
        event(c, row['id'], 'vista', 'El cliente abrió la proforma y comprobó su identidad.', now, actor='Cliente')
    return True


def decide(c, row, link, form, now, origin):
    """Decisión del cliente por partida, o solicitud de modificación, con evidencia inmutable."""
    if not link['usable']:
        raise ProformaError('Esta proforma ya no admite una decisión desde este enlace.', 409)
    items = items_of(c, row['id'])
    comment = str(form.get('comment', '')).strip()[:600]
    name = re.sub(r'\s+', ' ', str(form.get('name', ''))).strip()
    if form.get('action') == 'change':
        if len(comment) < 5:
            raise ProformaError('Describe qué cambio necesitas.', 400, {'comment': 'Escribe tu solicitud.'})
        return _record(c, row, link, 'modificacion', name or 'Cliente', [], comment, items, now, origin)
    decisions = {i['id']: form.get('decision_%d' % i['id'], '') for i in items}
    errors = {}
    if any(v not in ('aprobado', 'rechazado') for v in decisions.values()):
        errors['items'] = 'Indica si apruebas o rechazas cada partida.'
    if not 5 <= len(name) <= 120:
        errors['name'] = 'Escribe tu nombre completo.'
    if form.get('accept') != 'on':
        errors['accept'] = 'Debes aceptar expresamente los importes y las condiciones.'
    signature = quotes.clean_signature(form.get('signature', ''))
    if any(v == 'aprobado' for v in decisions.values()) and not signature:
        errors['signature'] = 'Firma en el recuadro para aprobar.'
    if errors:
        raise ProformaError('Revisa los datos señalados.', 400, errors)
    for item in items:
        c.execute('UPDATE proforma_items SET status=? WHERE id=?', (decisions[item['id']], item['id']))
    approved = [i for i in items if decisions[i['id']] == 'aprobado']
    decision = 'aprobada' if len(approved) == len(items) else 'parcial' if approved else 'rechazada'
    return _record(c, row, link, decision, name, signature, comment, items_of(c, row['id']), now, origin)


def _record(c, row, link, decision, name, signature, comment, items, now, origin):
    evidence = {'proforma': row['code'], 'version': row['version'], 'decision': decision, 'signer': name, 'method': METHOD, 'decided_at': stamp(now), 'comment': comment,
                'identification_last4': re.sub(r'\D', '', row['client_identification'] or '')[-4:], 'tax_rate_bp': row['tax_rate_bp'],
                'items': [{'description': i['description'], 'quantity': i['quantity'], 'unit_cents': i['unit_cents'], 'discount_cents': i['discount_cents'], 'taxed': bool(i['taxed']), 'decision': i['status']} for i in items],
                'totals': totals(items, row['tax_rate_bp'], only_approved=True), 'payment_method': row['payment_method'], 'financing': json.loads(row['financing'] or '{}'),
                'conditions': row['conditions'], 'signature_points': sum(len(s) for s in signature), 'ip': origin.get('ip', ''), 'agent': origin.get('agent', '')}
    payload = json.dumps(evidence, ensure_ascii=False, sort_keys=True)
    c.execute('INSERT INTO proforma_acceptances(proforma_id,decision,signer_name,method,signature,evidence,evidence_hash,created_at) VALUES (?,?,?,?,?,?,?,?)',
              (row['id'], decision, name, METHOD, json.dumps(signature), payload, quotes.digest(payload + json.dumps(signature)), stamp(now)))
    stamp_ = stamp(now)
    c.execute('UPDATE proformas SET status=?,decided_at=?,updated_at=? WHERE id=?', (decision, stamp_, stamp_, row['id']))
    c.execute("UPDATE proforma_links SET revoked_at=? WHERE id=?", (stamp_, link['id']))
    event(c, row['id'], decision, {'aprobada': 'El cliente aprobó la proforma', 'parcial': 'El cliente aprobó parte de la proforma', 'rechazada': 'El cliente rechazó la proforma',
                                   'modificacion': 'El cliente solicitó una modificación'}[decision] + ((': ' + comment) if comment else '.') + ' Firmó: ' + name + '.', now, actor='Cliente: ' + name)
    notify_order(c, get(c, row['id']), decision, name + ' (firma del cliente)' if signature else name, now, comment=comment)
    return decision


def staff_decide(c, pid, data, user, now):
    """Aprobación registrada por el personal (por ejemplo, confirmada por teléfono): queda identificada como tal en la evidencia."""
    row = expire(c, get(c, pid), now.date().isoformat())
    if row['status'] not in ('enviada', 'vista', 'borrador'):
        raise ProformaError('Esta proforma no admite una decisión (%s).' % STATUS[row['status']].lower(), 409)
    note = re.sub(r'\s+', ' ', str(data.get('note', '') or '')).strip()
    if len(note) < 10:
        raise ProformaError('Indica cómo y quién confirmó la decisión del cliente.', 400, {'note': 'Detalle obligatorio (10 caracteres).'})
    decision = str(data.get('decision', ''))
    if decision not in ('aprobada', 'rechazada'):
        raise ProformaError('Decisión no válida.', 400)
    c.execute('UPDATE proforma_items SET status=? WHERE proforma_id=?', ('aprobado' if decision == 'aprobada' else 'rechazado', row['id']))
    items = items_of(c, row['id'])
    evidence = {'proforma': row['code'], 'version': row['version'], 'decision': decision, 'method': 'Registrada por el personal', 'registered_by': user['name'], 'note': note, 'decided_at': stamp(now),
                'totals': totals(items, row['tax_rate_bp'], only_approved=True)}
    payload = json.dumps(evidence, ensure_ascii=False, sort_keys=True)
    c.execute('INSERT INTO proforma_acceptances(proforma_id,decision,signer_name,method,signature,evidence,evidence_hash,created_at) VALUES (?,?,?,?,?,?,?,?)',
              (row['id'], decision, user['name'], 'Registrada por el personal', '[]', payload, quotes.digest(payload + '[]'), stamp(now)))
    c.execute('UPDATE proformas SET status=?,decided_at=?,updated_at=? WHERE id=?', (decision, stamp(now), stamp(now), row['id']))
    c.execute("UPDATE proforma_links SET revoked_at=? WHERE proforma_id=? AND revoked_at=''", (stamp(now), row['id']))
    event(c, row['id'], decision, 'Decisión registrada por el personal: ' + note, now, user)
    notify_order(c, get(c, row['id']), decision, user['name'] + ' (registrada por el personal)', now, user, note)


def new_version(c, pid, user, now):
    """Versión nueva para cambiar una proforma enviada o decidida: la anterior queda reemplazada y conserva su historial."""
    row = get(c, pid)
    if row['status'] in ('borrador', 'convertida', 'reemplazada', 'cancelada'):
        raise ProformaError('Esta proforma no admite una versión nueva (%s).' % STATUS[row['status']].lower(), 409)
    if c.execute("SELECT 1 FROM advances WHERE proforma_id=? AND voided_at=''", (row['id'],)).fetchone():
        raise ProformaError('Esta proforma tiene anticipos: factúrala o anula los anticipos antes de crear otra versión.', 409)
    base = row['code'].split('-V')[0]
    version = c.execute('SELECT COALESCE(MAX(version),1)+1 FROM proformas WHERE code=? OR code LIKE ?', (base, base + '-V%')).fetchone()[0]
    nid, _ = banking.next_code(c, 'proformas', 'PF')
    code = '%s-V%d' % (base, version)
    cols = ('origin', 'order_id', 'client_id', 'client_name', 'client_identification', 'client_address', 'client_phone', 'client_email', 'valid_until', 'tax_rate_bp', 'payment_method',
            'financing', 'bank_account_id', 'notes', 'conditions', 'subtotal_cents', 'discount_cents', 'tax_cents', 'total_cents')
    valid = max(row['valid_until'], (now.date() + timedelta(days=15)).isoformat())
    c.execute('INSERT INTO proformas(id,code,version,parent_id,issue_date,status,created_by,created_at,updated_at,' + ','.join(cols) + ') SELECT ?,?,?,?,?,?,?,?,?,' +
              ','.join('?' if k == 'valid_until' else k for k in cols) + ' FROM proformas WHERE id=?',
              (nid, code, version, row['id'], now.date().isoformat(), 'borrador', user['id'], stamp(now), stamp(now), valid, row['id']))
    c.execute("INSERT INTO proforma_items(proforma_id,position,kind,catalog_id,inventory_item_id,code,description,quantity,unit_cents,discount_cents,taxed,status,authorization) "
              "SELECT ?,position,kind,catalog_id,inventory_item_id,code,description,quantity,unit_cents,discount_cents,taxed,'pendiente',authorization FROM proforma_items WHERE proforma_id=?", (nid, row['id']))
    c.execute("UPDATE proformas SET status='reemplazada',replaced_by=?,updated_at=? WHERE id=?", (nid, stamp(now), row['id']))
    c.execute("UPDATE proforma_links SET revoked_at=? WHERE proforma_id=? AND revoked_at=''", (stamp(now), row['id']))
    event(c, row['id'], 'reemplazada', 'Reemplazada por la versión %s.' % code, now, user)
    event(c, nid, 'creada', 'Versión %d creada a partir de %s.' % (version, row['code']), now, user)
    return nid


def cancel(c, pid, data, user, now):
    row = get(c, pid)
    if row['status'] in ('convertida', 'reemplazada', 'cancelada'):
        raise ProformaError('Esta proforma no se puede cancelar (%s).' % STATUS[row['status']].lower(), 409)
    if c.execute("SELECT 1 FROM advances WHERE proforma_id=? AND voided_at=''", (row['id'],)).fetchone():
        raise ProformaError('Tiene anticipos registrados: anúlalos o devuélvelos antes de cancelar.', 409)
    reason = re.sub(r'\s+', ' ', str(data.get('reason', '') or '')).strip()
    if len(reason) < 5:
        raise ProformaError('Indica el motivo.', 400, {'reason': 'Motivo obligatorio.'})
    c.execute("UPDATE proformas SET status='cancelada',updated_at=? WHERE id=?", (stamp(now), row['id']))
    c.execute("UPDATE proforma_links SET revoked_at=? WHERE proforma_id=? AND revoked_at=''", (stamp(now), row['id']))
    event(c, row['id'], 'cancelada', 'Proforma cancelada: ' + reason, now, user)


def convert(c, pid, user, now, units=None, accept_overlap=False):
    """Convierte una proforma aprobada en un borrador de factura (ambiente de pruebas). Idempotente: si ya tiene factura, devuelve esa.
    Los productos del inventario salen en la misma transacción (Kardex «Venta»), salvo en una proforma creada desde la orden: esos los
    descuenta la orden. Si está vinculada a una orden, no sale lo que la orden ya consumió."""
    release_discarded(c, now, user, pid)
    row = expire(c, get(c, pid), now.date().isoformat())
    if row['invoice_id']:
        return row['invoice_id']
    if row['status'] not in ('aprobada', 'parcial'):
        raise ProformaError('Solo se factura una proforma aprobada (%s).' % STATUS[row['status']].lower(), 409)
    repeated = overlaps(c, row)
    if repeated and not accept_overlap:
        # Lo mismo autorizado en el presupuesto técnico de la orden se cobraría dos veces: se confirma expresamente (queda registrado).
        error = ProformaError('Estos conceptos también están autorizados en el presupuesto de la orden: %s. Confirma que no se cobran dos veces.' % '; '.join(repeated[:6]), 409,
                              {'accept_overlap': 'Confirmación obligatoria.'})
        error.extra = {'overlaps': repeated}
        raise error
    # Forma de pago con tarjeta de crédito: al facturar se añade el recargo configurado sobre lo aprobado que se pagará con la tarjeta (lo
    # aprobado menos los anticipos pagados por otros medios). La venta directa ya lo añade al confirmar, por cada línea con tarjeta.
    if row['payment_method'] in CREDIT_METHODS and not c.execute('SELECT 1 FROM proforma_items WHERE proforma_id=? AND code=?', (row['id'], SURCHARGE_CODE)).fetchone():
        approved = totals(items_of(c, row['id']), row['tax_rate_bp'], only_approved=True)['total_cents']
        other = c.execute("SELECT COALESCE(SUM(amount_cents),0) FROM advances WHERE proforma_id=? AND voided_at='' AND method!='credito'", (row['id'],)).fetchone()[0]
        position = c.execute('SELECT COALESCE(MAX(position),0)+1 FROM proforma_items WHERE proforma_id=?', (row['id'],)).fetchone()[0]
        extra = surcharge_item(c, approved - other, row['payment_method'], now.date().isoformat(), position)
        if extra:
            c.execute('INSERT INTO proforma_items(proforma_id,position,kind,catalog_id,inventory_item_id,code,description,quantity,unit_cents,discount_cents,taxed,status,authorization) '
                      "VALUES (?,?,'servicio',NULL,NULL,?,?,1,?,0,1,'aprobado','')", (row['id'], position, SURCHARGE_CODE, extra['description'], extra['unit_cents']))
            t = totals(items_of(c, row['id']), row['tax_rate_bp'])
            c.execute('UPDATE proformas SET subtotal_cents=?,discount_cents=?,tax_cents=?,total_cents=?,updated_at=? WHERE id=?',
                      (t['subtotal_cents'], t['discount_cents'], t['tax_cents'], t['total_cents'], stamp(now), row['id']))
            event(c, row['id'], 'recargo_tarjeta', 'Recargo por pago con tarjeta de crédito al facturar: %s sobre %s.' % (usd(extra['unit_cents']), usd(approved - other)), now, user)
    try:
        invoice_id = invoicing.draft(c, 'proforma', row['id'], user, now)
    except invoicing.InvoiceError as error:
        raise ProformaError(str(error), error.status, error.fields)
    if row['origin'] != 'orden':  # creada desde la orden: los repuestos los descuenta la orden; vinculada después: sale como venta
        import inventory_center
        try:
            inventory_center.sale_exit(c, invoice_id, row['id'], user, now, units)
        except inventory_center.InventoryError as error:
            raise ProformaError(str(error), error.status, error.fields)
    c.execute("UPDATE proformas SET status='convertida',invoice_id=?,updated_at=? WHERE id=?", (invoice_id, stamp(now), row['id']))
    event(c, row['id'], 'convertida', 'Convertida en borrador de factura (ambiente de pruebas).' + (' Conceptos también presentes en el presupuesto de la orden, confirmados: ' + '; '.join(repeated[:6]) if repeated else ''), now, user)
    if row['order_id']:
        _order_event(c, row['order_id'], now, 'Proforma %s convertida en borrador de factura (ambiente de pruebas).' % row['code'], user)
    return invoice_id


def release_discarded(c, now, user=None, pid=None):
    """Una proforma cuyo borrador de factura se descartó (o cuyo documento de prueba se retiró) vuelve a estar disponible para facturar:
    recupera su estado aprobado («Aprobada» o «Aprobada parcialmente», según sus partidas) y deja de apuntar a la factura descartada. Sus
    anticipos no cambian (su saldo se calcula con las facturas vigentes, así que vuelven a quedar disponibles), ni sus partidas, importes,
    recargo, pagos o comprobantes. No toca una proforma que tenga otra factura vigente ni una factura emitida. Queda en el historial."""
    sql = ("SELECT p.id,p.code,p.order_id,p.invoice_id FROM proformas p JOIN invoices i ON i.id=p.invoice_id "
           "WHERE p.status='convertida' AND i.status='descartado' AND p.origin!='directa'")  # anular una venta directa la deja «Anulada»
    restore_direct_sales(c, now, pid)
    rows = c.execute(sql + (' AND p.id=?' if pid else ''), (pid,) if pid else ()).fetchall()
    released = []
    for row in rows:
        if c.execute("SELECT 1 FROM invoices WHERE source_kind='proforma' AND source_id=? AND status!='descartado'", (row['id'],)).fetchone():
            continue  # tiene otra factura vigente: no se libera
        status = 'parcial' if c.execute("SELECT 1 FROM proforma_items WHERE proforma_id=? AND status='rechazado'", (row['id'],)).fetchone() else 'aprobada'
        done = c.execute("UPDATE proformas SET status=?,invoice_id=NULL,updated_at=? WHERE id=? AND status='convertida' AND invoice_id=?",
                         (status, stamp(now), row['id'], row['invoice_id']))
        if done.rowcount == 0:
            continue  # otra sesión ya la liberó o la cambió
        event(c, row['id'], 'liberada', 'Borrador de factura descartado: la proforma vuelve a «%s» y queda disponible para facturar de nuevo. '
                                        'Sus anticipos, pagos y comprobantes no cambian.' % STATUS[status], now, user)
        if row['order_id']:
            _order_event(c, row['order_id'], now, 'Proforma %s disponible para facturar de nuevo (borrador de factura descartado).' % row['code'], user)
        released.append(row['id'])
    return released


def restore_direct_sales(c, now, pid=None):
    """Reparación de v1.30.1–v1.30.4: esas versiones también «liberaban» la proforma interna de una VENTA DIRECTA anulada (borrador de
    factura descartado), que así salía del historial de ventas como si fuera una proforma aprobada. Se devuelve a su estado anterior
    (convertida, apuntando a su factura descartada, es decir «Anulada») solo si lo último que le ocurrió fue esa liberación: sin anticipos,
    facturas ni cambios posteriores. No toca importes, partidas, anticipos ni facturas. Queda en el historial."""
    sql = ("SELECT p.id,p.status FROM proformas p WHERE p.origin='directa' AND p.status IN ('aprobada','parcial') AND p.invoice_id IS NULL "
           "AND EXISTS(SELECT 1 FROM proforma_events e WHERE e.proforma_id=p.id AND e.event='liberada')")
    restored = []
    for row in c.execute(sql + (' AND p.id=?' if pid else ''), (pid,) if pid else ()).fetchall():
        last = c.execute('SELECT event FROM proforma_events WHERE proforma_id=? ORDER BY id DESC LIMIT 1', (row['id'],)).fetchone()
        if not last or last['event'] != 'liberada':
            continue  # tuvo actividad después de la liberación: se deja como está
        if c.execute("SELECT 1 FROM invoices WHERE source_kind='proforma' AND source_id=? AND status!='descartado'", (row['id'],)).fetchone():
            continue
        inv = c.execute("SELECT id FROM invoices WHERE source_kind='proforma' AND source_id=? AND status='descartado' ORDER BY id DESC LIMIT 1", (row['id'],)).fetchone()
        if not inv:
            continue
        done = c.execute("UPDATE proformas SET status='convertida',invoice_id=?,updated_at=? WHERE id=? AND status=? AND invoice_id IS NULL",
                         (inv['id'], stamp(now), row['id'], row['status']))
        if done.rowcount:
            event(c, row['id'], 'restaurada', 'Venta directa anulada: vuelve a figurar como «Anulada» en el historial de ventas (corrección de la liberación automática).', now)
            restored.append(row['id'])
    return restored


# ---- Anticipos ------------------------------------------------------------------------------------------------------------------

ADVANCE_METHODS = ('efectivo', 'transferencia', 'deposito', 'debito', 'credito', 'cheque', 'otro')


def add_advance(c, pid, data, user, now, file_id=None, operation=''):
    """Anticipo o abono antes de facturar. No supera el total aprobado (o el total, si aún no se decide)."""
    release_discarded(c, now, user, pid)
    row = get(c, pid)
    if row['status'] in ('cancelada', 'reemplazada', 'rechazada', 'vencida'):
        raise ProformaError('No se registran anticipos en una proforma %s.' % STATUS[row['status']].lower(), 409)
    key = str(data.get('request_key', '') or '').strip()
    if key:
        if not re.fullmatch(r'[A-Za-z0-9-]{16,64}', key):
            raise ProformaError('Solicitud no válida. Recarga la página.', 400)
        same = c.execute('SELECT id FROM advances WHERE request_key=?', (key,)).fetchone()
        if same:
            return same['id']
    method = str(data.get('method', ''))
    if method not in ADVANCE_METHODS:
        raise ProformaError('Elige la forma de pago.', 400, {'method': 'Forma de pago no válida.'})
    import cash_sessions
    try:
        amount = cash_sessions.cents_of(data.get('amount', ''))
        paid_at = banking.when(data.get('paid_at', ''), now)
    except cash_sessions.CashError as error:
        raise ProformaError(str(error), 400, error.fields)
    except banking.BankError as error:
        raise ProformaError(str(error), 400, error.fields)
    items = items_of(c, row['id'])
    import advance_center
    limit = totals(items, row['tax_rate_bp'], only_approved=row['status'] in ('aprobada', 'parcial', 'convertida'))['total_cents'] - c.execute(
        "SELECT COALESCE(SUM(a.amount_cents-" + advance_center.refunded_sql(c) + "),0) FROM advances a WHERE a.proforma_id=? AND a.voided_at=''", (row['id'],)).fetchone()[0]
    if row['invoice_id'] and c.execute("SELECT status FROM invoices WHERE id=?", (row['invoice_id'],)).fetchone()['status'] != 'borrador':
        raise ProformaError('La factura de esta proforma ya fue emitida: registra el cobro de la factura.', 409)
    if amount > limit:
        raise ProformaError('El anticipo supera el saldo de la proforma (%s).' % usd(max(0, limit)), 400, {'amount': 'Mayor que el saldo.'})
    reference = re.sub(r'\s+', ' ', str(data.get('reference', '') or '')).strip()[:60]
    account = None
    if method in ('transferencia', 'deposito'):
        account = c.execute('SELECT * FROM bank_accounts WHERE id=? AND active=1', (str(data.get('bank_account_id', '')),)).fetchone() if str(data.get('bank_account_id', '')).isdigit() else None
        if not account:
            raise ProformaError('Elige la cuenta que recibe el dinero.', 400, {'bank_account_id': 'Cuenta no disponible.'})
        if len(reference) < 3:
            raise ProformaError('Indica la referencia bancaria.', 400, {'reference': 'Referencia obligatoria.'})
        if c.execute("SELECT 1 FROM bank_transfers WHERE bank_account_id=? AND lower(reference)=lower(?) AND status!='rechazado'", (account['id'], reference)).fetchone():
            raise ProformaError('Esa referencia ya está registrada en esta cuenta.', 409, {'reference': 'Referencia repetida.'})
    nid, code = banking.next_code(c, 'advances', 'AN')
    try:
        session = cash_sessions.session_for_payment(c, user)
    except cash_sessions.CashError as error:
        raise ProformaError(str(error), error.status, error.fields)
    note = re.sub(r'\s+', ' ', str(data.get('note', '') or '')).strip()[:300]
    c.execute('INSERT INTO advances(id,code,client_id,proforma_id,method,bank_account_id,reference,amount_cents,paid_at,cash_session_id,note,request_key,created_by,created_at,operation_id) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)',
              (nid, code, row['client_id'], row['id'], method, account['id'] if account else None, reference, amount, paid_at, session, note, key or None, user['id'], stamp(now), operation))
    if account:
        banking.register_transfer(c, {'method': method, 'bank_account_id': account['id'], 'reference': reference, 'amount_cents': amount, 'paid_at': paid_at, 'source_kind': 'proforma',
                                      'source_id': row['id'], 'client_id': row['client_id'] or '', 'payer': row['client_name']}, user, now, advance_id=nid, file_id=file_id)
    event(c, row['id'], 'anticipo', 'Anticipo %s: %s por %s%s.' % (code, usd(amount), method, (' (ref. ' + reference + ')') if reference else ''), now, user)
    return nid


def void_advance(c, advance_id, data, user, now):
    if user['role'] != 'administrador':
        raise ProformaError('Solo administración anula un anticipo.', 403)
    a = c.execute('SELECT * FROM advances WHERE id=?', (advance_id,)).fetchone() if str(advance_id).isdigit() else None
    if not a or a['voided_at']:
        raise ProformaError('Anticipo no disponible.', 404)
    release_discarded(c, now, user, a['proforma_id'])
    row = get(c, a['proforma_id'])
    if row['invoice_id'] and c.execute('SELECT status FROM invoices WHERE id=?', (row['invoice_id'],)).fetchone()['status'] != 'borrador':
        raise ProformaError('El anticipo ya se aplicó a una factura emitida: corrígelo con una nota de crédito.', 409)
    import advance_center
    if advance_center.refunds_of(c, a['id']):
        raise ProformaError('El anticipo tiene devoluciones registradas: no se anula (revisa su historial en Anticipos).', 409)
    reason = re.sub(r'\s+', ' ', str(data.get('reason', '') or '')).strip()
    if len(reason) < 10:
        raise ProformaError('Indica el motivo de la anulación.', 400, {'reason': 'Motivo obligatorio (10 caracteres).'})
    c.execute('UPDATE advances SET voided_at=?,voided_by=?,void_reason=? WHERE id=?', (stamp(now), user['id'], reason, a['id']))
    event(c, row['id'], 'anticipo_anulado', 'Anticipo %s anulado: %s' % (a['code'], reason), now, user)


def all_payments(c, f):
    """Pagos y anticipos: cobros de órdenes, anticipos de proformas y cobros de licencias en una sola consulta (solo lectura)."""
    rows = []
    q = str(f.get('q', '') or '').lower()[:60]
    for r in c.execute("SELECT p.id,p.amount_cents,p.kind,p.method,p.method_detail,p.reference,p.paid_at,p.created_at,p.voided_at,p.operation_id,o.code,o.id order_id,COALESCE(k.name,'') client,"
                       "COALESCE(u.name,'') actor,(SELECT t.status FROM bank_transfers t WHERE t.payment_id=p.id) transfer_status,(SELECT v.status FROM card_vouchers v WHERE v.payment_id=p.id AND v.status!='rechazada' LIMIT 1) voucher_status "
                       "FROM order_payments p JOIN orders o ON o.id=p.order_id JOIN devices d ON d.id=o.device_id LEFT JOIN clients k ON k.id=d.client_id LEFT JOIN users u ON u.id=p.created_by ORDER BY p.id DESC LIMIT 400"):
        rows.append({'ref': 'REC-%06d' % r['id'], 'id': r['id'], 'type': 'devolucion' if r['kind'] == 'devolucion' else 'pago', 'type_label': 'Devolución' if r['kind'] == 'devolucion' else 'Cobro de orden',
                     'document': r['code'], 'order_id': r['order_id'], 'client': r['client'], 'amount_cents': r['amount_cents'],
                     'method': r['method_detail'] or r['method'], 'reference': r['reference'], 'at': r['paid_at'] or r['created_at'], 'actor': r['actor'], 'voided': bool(r['voided_at']),
                     'operation': r['operation_id'], 'verification': r['transfer_status'] or r['voucher_status'] or ''})
    for r in c.execute("SELECT a.*,COALESCE(f.code,'') proforma,COALESCE(k.name,f.client_name,'') client,COALESCE(u.name,'') actor,(SELECT t.status FROM bank_transfers t WHERE t.advance_id=a.id) transfer_status "
                       'FROM advances a LEFT JOIN proformas f ON f.id=a.proforma_id LEFT JOIN clients k ON k.id=a.client_id LEFT JOIN users u ON u.id=a.created_by ORDER BY a.id DESC LIMIT 400'):
        rows.append({'ref': r['code'], 'id': r['id'], 'type': 'anticipo', 'type_label': 'Anticipo', 'document': r['proforma'], 'proforma_id': r['proforma_id'], 'client': r['client'],
                     'amount_cents': r['amount_cents'], 'method': r['method'], 'reference': r['reference'], 'at': r['paid_at'], 'actor': r['actor'], 'voided': bool(r['voided_at']),
                     'operation': r['operation_id'], 'verification': r['transfer_status'] or ''})
    if q:
        rows = [r for r in rows if q in ' '.join(str(r[k]) for k in ('ref', 'document', 'client', 'reference')).lower()]
    if f.get('type') in ('pago', 'devolucion', 'anticipo'):
        rows = [r for r in rows if r['type'] == f['type']]
    rows.sort(key=lambda r: r['at'], reverse=True)
    return rows[:500]


# ---- Documento PDF y página del cliente -------------------------------------------------------------------------------------

PHONE_PARTS = re.compile(r'^(0[2-7]\d{7}|09\d{8}|\+?593\d{8,9})$')


def phones(value):
    """Teléfonos para mostrar (no modifica el dato): separa los que vienen con separador y, si son solo cifras pegadas, los divide únicamente
    cuando hay una sola forma válida de hacerlo (fijo de 9 cifras o celular de 10). Si no, se muestran tal como están registrados."""
    raw = (value or '').strip()
    parts = [x.strip() for x in re.split(r'[;,/|]+|\s{2,}| y ', raw) if x.strip()]
    if len(parts) > 1:
        return parts
    digits = re.sub(r'\D', '', raw)
    if raw and digits == re.sub(r'[\s-]', '', raw) and len(digits) > 10:
        options = []
        for cut in range(9, len(digits) - 8):
            first, second = digits[:cut], digits[cut:]
            if PHONE_PARTS.match(first) and PHONE_PARTS.match(second):
                options.append([first, second])
        if len(options) == 1:
            return options[0]
    return [raw] if raw else []


def pdf(c, pid, now, staff_url='', *, public=False):
    """Proforma comercial A4 de PC-DOCTOR con distribución dinámica: encabezado en tres zonas (logo original, datos comerciales reales sin
    etiquetas vacías y bloque PROFORMA con estado y factura vinculada), cliente en tarjeta que crece con su contenido, tabla con encabezado
    repetido y filas que no se parten, información comercial, totales con el IVA desglosado y panel de anticipos confirmados y saldo, bloque de
    identificación (Code 128 y, en la copia interna, QR que abre la proforma en Órdenes Pro con sesión) y condiciones que continúan en otra página
    si hace falta. Márgenes de 16 mm. Mismos datos y cálculos de siempre; no es un comprobante tributario."""
    import document_style as ds
    import invoicing as inv_
    from document_canvas import GRAY, INK
    d = detail(c, pid, now)
    p, items, t = d['proforma'], d['items'], d['totals']
    company = __import__('corporate').settings()
    fiscal = inv_.settings(c)
    rate = p['tax_rate_bp']
    pct = ('%g' % (rate / 100)).replace('.', ',')
    doc = ds.Doc('Proforma ' + p['code'])
    L = 45.0  # 16 mm
    R = ds.A4[0] - L
    W = R - L
    PANEL = (.965, .972, .984)
    LABEL = (.42, .47, .55)
    bottom = ds.BOTTOM
    invoice = d.get('invoice')

    def label(value, x, y, color=LABEL):
        doc.text(value.upper(), x, y, 6.6, True, color)

    def continuation():
        doc.page()
        doc.logo(L, 24, 54)
        doc.text('Proforma %s' % p['code'], L + 66, 30, 11, True, ds.NAVY)
        doc.text('Continuación · %s' % (p['client_name'] or ''), L + 66, 46, 8.5, False, GRAY)
        doc.hline(L, 72, W, ds.NAVY, 1.4)
        return 86

    def room(y, need):
        return continuation() if y + need > bottom else y

    def field_lines(value, width, size, limit):
        """Líneas de un valor; un correo o una dirección sin espacios se parte por caracteres sin perder nada."""
        return doc.wrap(value, width, size)[:limit]

    doc.page()
    # ---- Encabezado: logo (izquierda), datos comerciales (centro) y bloque PROFORMA (derecha).
    top = 30
    logo_h = doc.logo(L, top + 2, 108)
    bw = 184
    bx = R - bw
    cx = L + 122
    cw = bx - cx - 14
    address = (fiscal.get('branch_address') or fiscal.get('head_office_address') or '').strip()
    web = re.sub(r'^https?://|/$', '', company.get('website', '') or '')
    contact = [(k, v) for k, v in (('Dirección', address), ('Teléfono · WhatsApp', company.get('whatsapp', '')), ('Correo', company.get('support_email', '')), ('Sitio web', web)) if v]
    yy = top + 4
    for name, value in contact:
        label(name, cx, yy)
        for piece in field_lines(value, cw, 8.2, 2):
            yy += 9.6
            doc.text(piece, cx, yy, 8.2, False, INK)
        yy += 12.5
    rows = [('N.º', p['code'] + (' · v%d' % p['version'] if p['version'] > 1 else '')), ('Emisión', _d(p['issue_date'])), ('Vence', _d(p['valid_until'])), ('Estado', p['status_label'])]
    if invoice:
        rows.append(('Factura', invoice['number'] or 'en borrador'))
    bh = 38 + 15 * len(rows) + 4
    doc.rounded(bx, top, bw, bh, 7, fill=PANEL, stroke=ds.LINE)
    doc.rounded(bx, top, bw, 30, 7, fill=ds.NAVY, stroke=None)
    doc.rect(bx, top + 22, bw, 8, fill=ds.NAVY, stroke=None)
    doc.text('PROFORMA', bx + 12, top + 8, 13.5, True, ds.WHITE)
    doc.right('COTIZACIÓN', bx + bw - 12, top + 12, 6.8, True, (.75, .82, .92))
    ry = top + 40
    for name, value in rows:
        doc.text(name, bx + 12, ry, 8, False, LABEL)
        doc.right(doc.wrap(value, bw - 70, 8.8)[0], bx + bw - 12, ry - .5, 8.8, True, ds.NAVY if name in ('N.º', 'Estado', 'Factura') else INK)
        ry += 15
    y = top + max(logo_h + 4, bh, yy - top) + 8
    doc.hline(L, y, W, ds.NAVY, 1.6)
    y += 12
    # ---- Cliente: tarjeta que crece con el contenido (nombre, identificación, teléfonos, dirección y correo).
    pad = 14
    half = (W - 2 * pad - 16) / 2
    col2 = L + pad + half + 16
    name_lines = field_lines(p['client_name'] or '—', W - 2 * pad, 11.5, 2)
    left = ([] if public else [('Cédula o RUC', [p['client_identification'] or '—'])]) + [('Teléfono' if len(phones(p['client_phone'])) < 2 else 'Teléfonos', [' · '.join(phones(p['client_phone'])) or '—'])]
    right = [('Dirección', [p['client_address'] or '—']), ('Correo electrónico', [p['client_email'] or '—'])]
    left = [(k, field_lines(v[0], half, 8.8, 2)) for k, v in left]
    right = [(k, field_lines(v[0], half, 8.8, 3 if k == 'Dirección' else 2)) for k, v in right]
    client_rows = list(zip_longest(left, right))
    row_h = [max(18 + 11 * len(cell[1]) for cell in row if cell) for row in client_rows]
    ch = 12 + 9 + 13.5 * len(name_lines) + 8 + sum(row_h) + 4
    doc.rounded(L, y, W, ch, 7, fill=PANEL, stroke=ds.LINE)
    label('Cliente', L + pad, y + 12, ds.NAVY)
    yy = y + 24
    for piece in name_lines:
        doc.text(piece, L + pad, yy, 11.5, True, ds.NAVY)
        yy += 13.5
    yy += 6
    for i, row in enumerate(client_rows):
        for x, cell in zip((L + pad, col2), row):
            if not cell:
                continue
            k, v = cell
            label(k, x, yy)
            for j, piece in enumerate(v):
                doc.text(piece, x, yy + 9.5 + j * 11, 8.8)
        yy += row_h[i]
    y += ch + 12
    # ---- Productos y servicios.
    rows_ = [{'code': i.get('code') or '—', 'desc': i['description'], 'qty': str(i['quantity']), 'unit': usd(i['unit_cents']),
              'disc': usd(i['discount_cents']) if i['discount_cents'] else '—', 'tax': (pct + ' %') if i['taxed'] else '0 %', 'total': usd(i['net_cents']),
              '_note': ('Decisión del cliente: ' + i['status']) if i['status'] != 'pendiente' else ''} for i in items]
    cols = [('Código', 52, 'l', 'code', True), ('Descripción', W - 52 - 34 - 62 - 56 - 32 - 66, 'l', 'desc', True), ('Cant.', 34, 'c', 'qty', False),
            ('P. unitario', 62, 'r', 'unit', False), ('Descuento', 56, 'r', 'disc', False), ('IVA', 32, 'c', 'tax', False), ('Total', 66, 'r', 'total', False)]
    y = doc.table(cols, rows_, y, continuation, left=L, width=W, bottom=bottom, size=8.7, head_h=19, pad=7)
    # ---- Información comercial (izquierda) y totales con anticipos (derecha).
    warranty = []
    try:
        import inventory_center
        for i in items:
            if i.get('inventory_item_id'):
                w = c.execute('SELECT warranty_store_qty,warranty_store_unit,warranty_maker_qty,warranty_maker_unit FROM inventory_items WHERE id=?', (i['inventory_item_id'],)).fetchone()
                if w and (w[0] or w[2]):
                    warranty.append('%s: %s' % (i['description'][:40], ' · '.join(([('tienda ' + inventory_center.period_label(w[0], w[1]))] if w[0] else [])
                                                                                   + ([('fabricante ' + inventory_center.period_label(w[2], w[3]))] if w[2] else []))))
    except Exception:
        warranty = []
    state = p['status_label'] + (' · factura %s' % invoice['number'] if invoice and invoice.get('number') else ' · factura en borrador' if invoice else '')
    info = [('Estado', state), ('Forma de pago', p['payment_label']), ('Vigencia', 'Oferta válida hasta el %s' % _d(p['valid_until']))]
    f = p['financing']
    if f:
        info.append(('Financiamiento', '%s %s · %d %s · %d cuotas de %s (total %s). El interés lo cobra el banco emisor.' % (
            f['brand'], f['bank'], f['months'], 'mes' if f['months'] == 1 else 'meses', f['months'], usd(f['installment_cents']), usd(f['total_cents']))))
    for account in d.get('payment_accounts') or ([d['bank_account']] if d['bank_account'] else []):
        info.append(('Depósito', '%s · %s %s · %s' % (account['bank'], account['type_label'], account['number'], account['holder'])))
    info.append(('Garantía', '; '.join(warranty) if warranty else 'Según las políticas comerciales vigentes de PC-DOCTOR.'))
    if p['notes']:
        info.append(('Observaciones', re.sub(r'\s+', ' ', p['notes'])[:400]))
    tw = 206
    iw = W - tw - 16
    wrapped = [(k, doc.wrap(v, iw - 104, 8.6)[:4]) for k, v in info]
    ih = 30 + sum(11 * len(v) + 6 for k, v in wrapped)
    gross = sum(i['quantity'] * i['unit_cents'] for i in items)
    base_taxed = sum(line_amounts(i, rate)['base_cents'] for i in items if i['taxed'])
    base_zero = sum(line_amounts(i, rate)['base_cents'] for i in items if not i['taxed'])
    live = [a for a in d['advances'] if not a['voided_at']]
    confirmed = sum(a['amount_cents'] for a in live if a.get('transfer_status') in (None, '', 'confirmado', 'conciliado'))
    pending = sum(a['amount_cents'] for a in live) - confirmed
    group1 = [('Suma de partidas (IVA incluido)', usd(gross)), ('Descuentos', ('-' + usd(t['discount_cents'])) if t['discount_cents'] else usd(0))]
    group2 = [('Base imponible ' + pct + ' %', usd(base_taxed))] + ([('Base imponible 0 %', usd(base_zero))] if base_zero else []) + [('IVA ' + pct + ' %', usd(t['tax_cents']))]
    group3 = [('Anticipos confirmados', usd(confirmed))] + ([('Anticipos por verificar', usd(pending))] if pending else []) + \
             [('Saldo pendiente', usd(max(0, t['total_cents'] - confirmed - pending)))]
    th = 12 + 15 * len(group1) + 8 + 15 * len(group2) + 4 + 34 + 10 + 15 * len(group3) + 4
    y = room(y + 8, max(ih, th))
    doc.rounded(L, y, iw, ih, 7, fill=None, stroke=ds.LINE)
    label('Información comercial', L + 14, y + 11, ds.NAVY)
    yy = y + 27
    for k, v in wrapped:
        doc.text(k, L + 14, yy, 8.2, True, LABEL)
        for i, piece in enumerate(v):
            doc.text(piece, L + 104, yy + i * 11, 8.6, k == 'Estado', ds.NAVY if k == 'Estado' else INK)
        yy += 11 * len(v) + 6
    tx = R - tw
    doc.rounded(tx, y, tw, th, 7, fill=PANEL, stroke=ds.LINE)
    yy = y + 12
    for k, v in group1:
        doc.text(k, tx + 12, yy, 8.4, False, INK)
        doc.right(v, tx + tw - 12, yy, 8.7)
        yy += 15
    doc.hline(tx + 12, yy - 3, tw - 24)
    yy += 5
    for k, v in group2:
        doc.text(k, tx + 12, yy, 8.4, False, INK)
        doc.right(v, tx + tw - 12, yy, 8.7)
        yy += 15
    yy += 2
    doc.rect(tx, yy, tw, 34, fill=ds.NAVY, stroke=None)
    doc.text('TOTAL GENERAL', tx + 12, yy + 12, 9, True, ds.WHITE)
    doc.right(usd(t['total_cents']), tx + tw - 12, yy + 9, 15, True, ds.WHITE)
    yy += 34 + 10
    for k, v in group3:
        bold = k == 'Saldo pendiente'
        doc.text(k, tx + 12, yy, 8.4, bold, ds.NAVY if bold else INK)
        doc.right(v, tx + tw - 12, yy, 8.8, bold, ds.NAVY if bold else INK)
        yy += 15
    y += max(ih, th) + 10
    # ---- Identificación y consulta: Code 128 con el código único y QR solo en la copia interna (enlace que exige sesión).
    y = room(y, 70)
    doc.rounded(L, y, W, 64, 7, fill=None, stroke=ds.LINE)
    label('Identificación de la proforma', L + 14, y + 9, ds.NAVY)
    doc.barcode(p['code'], L + 8, y + 19, 200, 28)
    doc.center(p['code'], L + 108, y + 50, 8.8, True, ds.NAVY)
    note_x = L + 228
    text = ('Escanee el código de barras para identificar esta proforma, o el QR para abrirla en Órdenes Pro (requiere iniciar sesión).' if staff_url
            else 'Escanee el código de barras para identificar esta proforma en PC-DOCTOR.')
    for i, piece in enumerate(doc.wrap(text, (R - 84 if staff_url else R - 14) - note_x, 8.2)[:3]):
        doc.text(piece, note_x, y + 20 + i * 11, 8.2, False, GRAY)
    if staff_url:
        doc.qr(staff_url, R - 66, y + 3, 50)
        doc.center('Consultar proforma', R - 41, y + 53, 6.6, True, LABEL)
    y += 64 + 12
    # ---- Condiciones comerciales: numeración alineada; una condición larga continúa en la página siguiente.
    clauses = quotes.clauses(p['conditions'])
    if clauses:
        y = room(y, 40)
        label('Condiciones comerciales', L, y, ds.NAVY)
        y += 14
        if p['status'] == 'convertida' and invoice:
            note = 'Esta proforma ya fue convertida en la factura %s; las condiciones se conservan como fueron aceptadas.' % (invoice['number'] or 'en borrador')
            for piece in doc.wrap(note, W, 8.4):
                y = room(y, 12.5)
                doc.text(piece, L, y, 8.4, True, ds.NAVY)
                y += 12.5
            y += 4
        size, lead = 8.8, 12.6
        for n, (title, body) in enumerate(clauses, 1):
            head = re.sub(r'^\d+[.)]\s*', '', (title or '').strip()).rstrip('.')
            pieces = doc.wrap((head + '. ' if head else '') + body, W - 22, size)
            y = room(y, lead * min(2, len(pieces)))
            doc.right('%d.' % n, L + 14, y, size, True, ds.NAVY)
            for piece in pieces:
                y = room(y, lead)
                doc.text(piece, L + 22, y, size, False, INK)
                y += lead
            y += 3
    if d['acceptance']:
        a = d['acceptance']
        y = room(y + 6, 14)
        doc.text('Decisión del cliente: %s · %s · %s · %s · huella %s' % (a['decision'], a['signer_name'], a['method'], _dt(a['created_at']), a['evidence_hash'][:16]), L, y, 7.6, False, GRAY)
    y = doc.c.business_signature('proforma', y + 10, bottom, continuation, left=L, right=L + W)
    doc.footer('PROFORMA COMERCIAL — DOCUMENTO SIN VALIDEZ TRIBUTARIA', margin=L)
    return doc.finish()


def _d(value):
    try:
        return date.fromisoformat(value[:10]).strftime('%d/%m/%Y')
    except ValueError:
        return value


def _dt(value):
    try:
        return datetime.fromisoformat(value).strftime('%d/%m/%Y %H:%M')
    except ValueError:
        return value


def identify_page(token, row, error=''):
    import html
    e = html.escape
    document_kind = public_identity.kind(row['client_identification'], row['client_document_type'])
    alert = '<p class="quote-error" role="alert">%s</p>' % e(error) if error else ''
    form = ('<form class="auth-form" method="post" action="/proforma/%s" autocomplete="off">%s%s'
            '<button class="quote-primary" type="submit">Ver mi proforma</button></form>'
            ) % (e(token, quote=True), alert, public_identity.fields(document_kind))
    return quotes._shell('Proforma ' + row['code'], '<section class="tracking-card quote-card"><small>PROFORMA</small><h1>%s</h1>%s</section>' % (e(row['code']), form))


def identity_installed(c):
    return bool(c.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='proforma_identity_passkeys'").fetchone())


def identity_unavailable():
    return quotes._shell('Verificación en actualización', '<section class="tracking-card"><h1>Verificación en actualización</h1>'
                         '<p>Vuelve a abrir tu enlace en unos minutos.</p></section>')


def missing_page():
    return quotes._shell('Enlace no disponible', '<section class="tracking-card"><h1>Enlace no disponible</h1><p>Este enlace de proforma no existe, venció o ya se usó para registrar una decisión. Comunícate con PC-DOCTOR.</p></section>')


def result_page(row, decision):
    import html
    text = {'aprobada': 'Gracias. Registramos tu aprobación de la proforma.', 'parcial': 'Gracias. Registramos tu aprobación de las partidas elegidas.', 'rechazada': 'Registramos que no apruebas la proforma.',
            'modificacion': 'Recibimos tu solicitud de modificación. Te enviaremos una versión nueva.'}.get(decision, 'Decisión registrada.')
    return quotes._shell('Proforma ' + row['code'], '<section class="tracking-card"><small>PROFORMA</small><h1>%s</h1><p>%s</p></section>' % (html.escape(row['code']), html.escape(text)))


def decision_page(c, token, key, row, errors=None, form=None):
    import html
    e, errors, form = html.escape, errors or {}, form or {}
    items = items_of(c, row['id'])
    t = totals(items, row['tax_rate_bp'])
    rows = ''
    for item in items:
        amounts = line_amounts(item, row['tax_rate_bp'])
        chosen = form.get('decision_%d' % item['id'], '')
        rows += ('<fieldset class="quote-item"><legend>%s</legend><p class="quote-amount">%s%s%s · <strong>%s</strong>%s</p>'
                 '<label><input type="radio" name="decision_%d" value="aprobado"%s required> Apruebo</label><label><input type="radio" name="decision_%d" value="rechazado"%s> No apruebo</label></fieldset>'
                 ) % (e(item['description']), '%d × ' % item['quantity'] if item['quantity'] > 1 else '', e(usd(item['unit_cents'])), (' − ' + e(usd(item['discount_cents'])) + ' de descuento') if item['discount_cents'] else '',
                      e(usd(amounts['net_cents'])), '' if item['taxed'] else ' <small>(tarifa 0 %)</small>', item['id'], ' checked' if chosen == 'aprobado' else '', item['id'], ' checked' if chosen == 'rechazado' else '')
    problem = lambda k: '<p class="quote-error" role="alert">%s</p>' % e(errors[k]) if errors.get(k) else ''
    f = json.loads(row['financing'] or '{}')
    finance = ''
    if f:
        finance = ('<section class="quote-bank"><h2>Pago con tarjeta (referencial)</h2><dl><div><dt>Tarjeta</dt><dd>%s · %s · %s</dd></div><div><dt>Precio + recargo + intereses</dt><dd>%s + %s + %s</dd></div>'
                   '<div><dt>Total a pagar</dt><dd>%s</dd></div><div><dt>%d letras de</dt><dd>%s</dd></div></dl><p class="quote-bank-note">El interés del diferido lo cobra el banco emisor.</p></section>'
                   ) % (e(f['bank']), e(f['brand']), e(PAYMENT.get(f['method'], '')), e(usd(f['base_cents'])), e(usd(f['surcharge_cents'])), e(usd(f['interest_cents'])), e(usd(f['total_cents'])), f['months'], e(usd(f['installment_cents'])))
    account = c.execute('SELECT * FROM bank_accounts WHERE id=? AND active=1 AND verified=1', (row['bank_account_id'],)).fetchone() if row['bank_account_id'] else None
    import payment_delivery
    chosen = payment_delivery.accounts(c, 'proforma', row['id'])
    bank = '' if invoicing.TEST_MODE else ''.join(quotes.bank_html(a) for a in chosen) if chosen else quotes.bank_html(banking.public(account)) if account else ''
    conditions = ''.join('<li>%s%s</li>' % ('<strong>%s.</strong> ' % e(title.rstrip('.')) if title else '', e(body)) for title, body in quotes.clauses(row['conditions']))
    body = ('<section class="tracking-card quote-card"><small>PROFORMA</small><h1>%s</h1><p class="quote-device">%s · válida hasta el %s</p>'
            '<form class="auth-form quote-form" method="post" action="/proforma/%s" autocomplete="off"><input type="hidden" name="passkey" value="%s">'
            '<p class="auth-step">Paso 2 de 2 · Revisa y decide cada partida</p><div class="quote-bulk"><button type="button" data-quote-all="aprobado">Aprobar todo</button><button type="button" data-quote-all="rechazado">Rechazar todo</button></div>%s%s'
            '<dl class="quote-totals"><div><dt>Subtotal sin impuestos</dt><dd>%s</dd></div><div><dt>IVA</dt><dd>%s</dd></div><div class="quote-total"><dt>Total</dt><dd>%s</dd></div>'
            '<div class="quote-chosen"><dt>Total que apruebas</dt><dd data-quote-approved>—</dd></div></dl>%s%s'
            '<h2>Condiciones</h2><ul class="quote-conditions">%s</ul>'
            '<label for="name">Nombre completo de quien aprueba</label><input id="name" name="name" maxlength="120" value="%s" required>%s'
            '<label for="comment">Observaciones (opcional)</label><textarea id="comment" name="comment" rows="2" maxlength="600">%s</textarea>%s'
            '<p class="quote-sign-label">Firma con el dedo o el ratón dentro del recuadro</p><div class="quote-sign" data-quote-sign><canvas width="1000" height="300" aria-label="Recuadro de firma"></canvas><button type="button" data-quote-clear>Borrar firma</button></div><input type="hidden" name="signature" value="">%s'
            '<label class="quote-accept"><input type="checkbox" name="accept"%s required> Estoy de acuerdo con los importes y las condiciones de esta proforma.</label>%s'
            '<button class="quote-primary" type="submit" name="action" value="decide">Estoy de acuerdo · Confirmar mi decisión</button>'
            '<button class="quote-secondary" type="submit" name="action" value="change" formnovalidate>Solicitar una modificación</button></form>'
            '<p class="quote-pdf"><a href="/proforma/%s/documento.pdf?k=%s">Descargar la proforma en PDF</a></p></section>'
            ) % (e(row['code']), e(row['client_name']), e(_d(row['valid_until'])), e(token), e(key), problem('items'), rows, e(usd(t['subtotal_cents'])), e(usd(t['tax_cents'])), e(usd(t['total_cents'])),
                 finance, bank, conditions, e(form.get('name', '')), problem('name'), e(form.get('comment', '')), problem('comment'), problem('signature'),
                 ' checked' if form.get('accept') == 'on' else '', problem('accept'), e(token), e(key))
    return quotes._shell('Proforma ' + row['code'], body)


def handle(c, token, row, link, form, now, origin):
    """Formulario público en dos pasos: identidad (últimos cuatro dígitos) y decisión firmada. Devuelve (página, decisión o None)."""
    if not link['usable']:
        return (result_page(row, row['status']) if row['status'] in ('aprobada', 'parcial', 'rechazada', 'modificacion', 'convertida') else missing_page()), None
    key = form.get('passkey', '')
    if key:
        if not valid_passkey(c, link, key, now):
            return identify_page(token, row, 'Vuelve a comprobar tu identidad.'), None
        try:
            decision = decide(c, row, link, form, now, origin)
        except ProformaError as error:
            return decision_page(c, token, key, row, error.fields or {'items': str(error)}, form), None
        return result_page(get(c, row['id']), decision), decision
    if not verify(c, row, link, form.get('last4', ''), now):
        left = MAX_FAILED - c.execute('SELECT failed FROM proforma_links WHERE id=?', (link['id'],)).fetchone()['failed']
        return identify_page(token, row, public_identity.MISMATCH + '.' + (' Te quedan %d intentos.' % left if left > 0 else ' El enlace quedó bloqueado: comunícate con PC-DOCTOR.')), None
    key = secrets.token_hex(24)
    c.execute('INSERT INTO proforma_identity_passkeys VALUES (?,?,?) ON CONFLICT(link_id) DO UPDATE '
              'SET passkey_hash=excluded.passkey_hash,expires_at=excluded.expires_at',
              (link['id'], quotes.digest(key), stamp(now + timedelta(minutes=30))))
    return public_identity.confirm(decision_page(c, token, key, get(c, row['id']))), None


def valid_passkey(c, link, key, now):
    if not link['usable'] or not isinstance(key, str) or not re.fullmatch(r'[0-9a-f]{48}', key):
        return False
    row = c.execute('SELECT passkey_hash FROM proforma_identity_passkeys WHERE link_id=? AND expires_at>?',
                    (link['id'], stamp(now))).fetchone()
    return bool(row and secrets.compare_digest(quotes.digest(key), row['passkey_hash']))



def checkout(c, pid, data, user, now):
    """Cierra una factura directa en una sola transacción: aprueba la venta, registra los pagos (uno o varios: pago mixto) como anticipos
    vinculados a la caja abierta y crea el borrador de factura con esos pagos aplicados. Idempotente: si ya tiene factura, devuelve esa."""
    import secrets
    row = get(c, pid)
    if row['origin'] != 'directa':
        raise ProformaError('Solo una factura directa se cierra desde aquí.', 409)
    if row['invoice_id']:
        return row['invoice_id']
    import cash_sessions
    try:
        cash_sessions.session_for_payment(c, user)  # confirmar la venta exige la caja abierta (el borrador sí se guarda sin caja)
    except cash_sessions.CashError as error:
        raise ProformaError(str(error), error.status, error.fields)
    if row['status'] not in ('borrador', 'aprobada'):
        raise ProformaError('Esta venta no se puede facturar (%s).' % STATUS[row['status']].lower(), 409)
    if c.execute("SELECT 1 FROM advances WHERE proforma_id=? AND voided_at=''", (row['id'],)).fetchone():
        # Venta ya cobrada cuyo borrador se descartó: se factura de nuevo desde la proforma, sin volver a registrar los cobros.
        raise ProformaError('Esta venta ya tiene sus cobros registrados: genérala de nuevo con «Generar factura» en la proforma.', 409)
    try:
        lines = json.loads(data.get('payments', '[]')) if isinstance(data.get('payments'), str) else (data.get('payments') or [])
    except ValueError:
        raise ProformaError('Formas de pago no válidas.', 400, {'payments': 'Formas de pago no válidas.'})
    if not isinstance(lines, list) or len(lines) > 5:
        raise ProformaError('Hasta cinco formas de pago.', 400, {'payments': 'Hasta cinco formas de pago.'})
    stamp_ = stamp(now)
    # Pago con tarjeta de crédito: el recargo configurado se calcula sobre lo que se paga con la tarjeta, se añade como partida de la venta
    # (una sola, aunque haya varias líneas con tarjeta) y se suma a esas mismas líneas de cobro, así lo facturado y lo cobrado coinciden.
    credit = [line for line in lines if isinstance(line, dict) and line.get('method') == 'credito']
    if credit and not c.execute('SELECT 1 FROM proforma_items WHERE proforma_id=? AND code=?', (row['id'], SURCHARGE_CODE)).fetchone():
        import cash_sessions
        cfg, added = card_finance.surcharge_settings(c), 0
        if card_finance._surcharge_applies(cfg, 'credito_corriente', now.date().isoformat()):
            for n, line in enumerate(credit):
                try:
                    amount = cash_sessions.cents_of(line.get('amount', ''))
                except cash_sessions.CashError as error:
                    raise ProformaError(str(error), 400, error.fields)
                extra = card_finance.percent_of(amount, cfg['percent_bp']) + (cfg['fixed_cents'] if n == 0 else 0)
                line['amount'] = '%d.%02d' % divmod(amount + extra, 100)
                added += extra
        if added:
            position = c.execute('SELECT COALESCE(MAX(position),0)+1 FROM proforma_items WHERE proforma_id=?', (row['id'],)).fetchone()[0]
            c.execute('INSERT INTO proforma_items(proforma_id,position,kind,catalog_id,inventory_item_id,code,description,quantity,unit_cents,discount_cents,taxed,status,authorization) '
                      "VALUES (?,?,'servicio',NULL,NULL,?,?,1,?,0,1,'aprobado','')", (row['id'], position, SURCHARGE_CODE, surcharge_label(cfg), added))
            t = totals(items_of(c, row['id']), row['tax_rate_bp'])
            c.execute('UPDATE proformas SET subtotal_cents=?,discount_cents=?,tax_cents=?,total_cents=?,updated_at=? WHERE id=?',
                      (t['subtotal_cents'], t['discount_cents'], t['tax_cents'], t['total_cents'], stamp_, row['id']))
            event(c, row['id'], 'recargo_tarjeta', 'Recargo por pago con tarjeta de crédito: %s sobre %s pagado con tarjeta.' % (usd(added), usd(sum(cash_sessions.cents_of(l['amount']) for l in credit) - added)), now, user)
    c.execute("UPDATE proforma_items SET status='aprobado' WHERE proforma_id=?", (row['id'],))
    if row['status'] != 'aprobada':
        c.execute("UPDATE proformas SET status='aprobada',decided_at=?,updated_at=? WHERE id=?", (stamp_, stamp_, row['id']))
        event(c, row['id'], 'aprobada', 'Venta directa confirmada por el personal (sin cotización enviada al cliente).', now, user)
    note = re.sub(r'\s+', ' ', str(data.get('internal_note', '') or '')).strip()[:500]
    if note:
        event(c, row['id'], 'nota_interna', 'Nota interna: ' + note, now, user)
    key = str(data.get('request_key', '') or '').strip()[:48]
    operation = ('OP-' + secrets.token_hex(6).upper()) if len(lines) > 1 else ''
    for n, line in enumerate(lines, 1):
        if not isinstance(line, dict):
            raise ProformaError('Formas de pago no válidas.', 400, {'payments': 'Formas de pago no válidas.'})
        add_advance(c, row['id'], {**line, 'request_key': (key + '-p%d' % n) if len(key) >= 16 else '', 'paid_at': data.get('paid_at', ''), 'note': 'Cobro de la factura directa'}, user, now, operation=operation)
    return convert(c, row['id'], user, now, data.get('units'), str(data.get('accept_overlap', '')) in ('1', 'true'))


# ---- Vinculación con órdenes de servicio ------------------------------------------------------------------------------------------
# La relación es la columna proformas.order_id (Proforma → Orden) y se consulta también desde la orden (Orden → Proforma). Vincular o
# desvincular no crea otra proforma ni toca la aprobación, la firma, los importes, los anticipos ni la factura: solo registra la relación
# con su evidencia en el historial de la proforma y en el de la orden. Los cobros siguen separados: el saldo de la orden sale de su
# presupuesto técnico y sus pagos; el de la proforma, de lo aprobado y sus anticipos. Nunca se suman entre sí.

LINKABLE = ('borrador', 'enviada', 'vista', 'aprobada', 'parcial', 'rechazada', 'modificacion', 'vencida', 'convertida')
ORDER_SQL = ("SELECT o.id,o.code,o.status,s.label status_label,o.created_at,d.client_id,d.brand,d.model,k.name client,k.identification,k.phone "
             "FROM orders o JOIN devices d ON d.id=o.device_id JOIN clients k ON k.id=d.client_id LEFT JOIN statuses s ON s.code=o.status")


def order_brief(c, oid):
    row = c.execute(ORDER_SQL + ' WHERE o.id=?', (oid,)).fetchone() if str(oid or '').isdigit() else None
    if not row:
        raise ProformaError('Orden de servicio no encontrada.', 404, {'order_id': 'Orden no encontrada.'})
    return dict(row, device=' '.join(x for x in (row['brand'], row['model']) if x) or 'Equipo')


def search_orders(c, q):
    """Órdenes por número, cliente, cédula o RUC, o teléfono (las más recientes primero)."""
    term = re.sub(r'\s+', ' ', str(q or '')).strip()[:60]
    if len(term) < 2:
        return []
    digits = re.sub(r'\D', '', term)
    rows = c.execute(ORDER_SQL + " WHERE instr(lower(o.code),lower(?))>0 OR instr(lower(k.name),lower(?))>0" + (" OR instr(k.identification,?)>0 OR instr(k.phone,?)>0" if len(digits) >= 4 else '') +
                     ' ORDER BY o.id DESC LIMIT 12', (term, term, digits, digits) if len(digits) >= 4 else (term, term)).fetchall()
    return [dict(r, device=' '.join(x for x in (r['brand'], r['model']) if x) or 'Equipo') for r in rows]


def _same_client(row, order):
    if row['client_id'] and order['client_id']:
        return row['client_id'] == order['client_id']
    ident = re.sub(r'\s', '', row['client_identification'] or '')
    return bool(ident) and ident == re.sub(r'\s', '', order['identification'] or '')


def _order_event(c, oid, now, text, user=None):
    import order_workspace
    order_workspace.event(c, oid, user['id'] if user else None, now, 'proforma', text[:900])


def _check_client(row, order, data):
    """Una proforma de otro cliente solo se vincula con confirmación expresa y su motivo (queda registrado)."""
    if _same_client(row, order):
        return ''
    note = re.sub(r'\s+', ' ', str(data.get('note', '') or '')).strip()
    if str(data.get('confirm_client', '')) not in ('1', 'true') or len(note) < 10:
        raise ProformaError('La proforma es de %s y la orden %s es de %s. Para vincularlas confirma que corresponde e indica el motivo.' % (row['client_name'] or 'otro cliente', order['code'], order['client']),
                            409, {'confirm_client': 'Confirmación obligatoria.', 'note': 'Motivo obligatorio (10 caracteres).'})
    return ' Cliente distinto confirmado: ' + note[:200]


def link_order(c, pid, data, user, now):
    row = get(c, pid)
    if row['status'] not in LINKABLE:
        raise ProformaError('Una proforma %s no se vincula: usa su versión vigente.' % STATUS[row['status']].lower(), 409)
    order = order_brief(c, data.get('order_id'))
    if row['order_id'] == order['id']:
        return order['id']
    if row['order_id']:
        current = c.execute('SELECT code FROM orders WHERE id=?', (row['order_id'],)).fetchone()
        raise ProformaError('Ya está vinculada a la orden %s: desvincúlala primero.' % (current['code'] if current else row['order_id']), 409)
    extra = _check_client(row, order, data)
    c.execute('UPDATE proformas SET order_id=?,updated_at=? WHERE id=? AND order_id IS NULL', (order['id'], stamp(now), row['id']))
    event(c, row['id'], 'vinculada', 'Vinculada a la orden %s (%s). Se conservan la aprobación, la firma, los importes y los anticipos.%s' % (order['code'], STATUS[row['status']].lower(), extra), now, user)
    acceptance = c.execute('SELECT decision,signer_name,created_at FROM proforma_acceptances WHERE proforma_id=? ORDER BY id DESC LIMIT 1', (row['id'],)).fetchone()
    _order_event(c, order['id'], now, 'Proforma %s vinculada (%s, total %s%s).%s' % (row['code'], STATUS[row['status']].lower(), usd(row['total_cents']),
                 ('; decisión del cliente registrada el %s por %s' % (acceptance['created_at'][:16].replace('T', ' '), acceptance['signer_name'])) if acceptance else '', extra), user)
    return order['id']


def unlink_order(c, pid, data, user, now):
    row = get(c, pid)
    if not row['order_id']:
        raise ProformaError('La proforma no está vinculada a ninguna orden.', 409)
    if row['origin'] == 'orden':
        raise ProformaError('Esta proforma se creó desde la orden: su relación no se quita.', 409)
    reason = re.sub(r'\s+', ' ', str(data.get('reason', '') or '')).strip()
    if len(reason) < 5:
        raise ProformaError('Indica el motivo.', 400, {'reason': 'Motivo obligatorio.'})
    order = c.execute('SELECT code FROM orders WHERE id=?', (row['order_id'],)).fetchone()
    c.execute('UPDATE proformas SET order_id=NULL,updated_at=? WHERE id=?', (stamp(now), row['id']))
    event(c, row['id'], 'desvinculada', 'Desvinculada de la orden %s: %s' % (order['code'] if order else row['order_id'], reason), now, user)
    _order_event(c, row['order_id'], now, 'Proforma %s desvinculada: %s' % (row['code'], reason), user)


def _key(text):
    return re.sub(r'\s+', ' ', str(text or '')).strip().casefold()


def overlaps(c, row):
    """Conceptos de la proforma que ya están autorizados en el presupuesto técnico de su orden (mismo producto del catálogo o misma
    descripción). Sirve para no cobrar dos veces lo mismo; no bloquea por sí solo."""
    if not row['order_id']:
        return []
    found = quotes.authorized(c, row['order_id'])
    if not found:
        return []
    catalogs = {i['catalog_id'] for i in found['items'] if i['catalog_id']}
    names = {_key(i['description']) for i in found['items']}
    return [i['description'] for i in items_of(c, row['id']) if i['status'] != 'rechazado' and ((i['catalog_id'] and i['catalog_id'] in catalogs) or _key(i['description']) in names)]


def decision_summary(c, row):
    items = items_of(c, row['id'])
    approved = [i for i in items if i['status'] == 'aprobado']
    t = totals(items, row['tax_rate_bp'], only_approved=True)
    names = ', '.join('%d × %s' % (i['quantity'], i['description']) for i in approved[:8]) + (' y %d más' % (len(approved) - 8) if len(approved) > 8 else '')
    return approved, t, names


def notify_order(c, row, decision, signer, now, user=None, comment=''):
    """La decisión del cliente queda en la orden (sin cambiar su estado técnico): resultado, lo autorizado, fecha, hora y quién firmó."""
    if not row['order_id']:
        return
    approved, t, names = decision_summary(c, row)
    text = {'aprobada': 'Proforma %s aprobada', 'parcial': 'Proforma %s aprobada parcialmente', 'rechazada': 'Proforma %s rechazada', 'modificacion': 'Proforma %s: el cliente pide una modificación'}[decision] % row['code']
    text += ' por %s el %s.' % (signer, stamp(now)[:16].replace('T', ' '))
    if decision in ('aprobada', 'parcial'):
        text += ' Autorizado: %s. Total autorizado %s.' % (names or 'sin partidas', usd(t['total_cents']))
    if comment:
        text += ' Comentario: ' + comment[:200]
    _order_event(c, row['order_id'], now, text + ' El estado técnico de la orden no cambia.', user)


def for_order(c, oid, now):
    """Proformas vinculadas a una orden, con su decisión, lo autorizado, anticipos, factura y conceptos repetidos con el presupuesto."""
    order = order_brief(c, oid)
    out = []
    for r in c.execute("SELECT id FROM proformas WHERE order_id=? AND status!='reemplazada' ORDER BY id DESC", (order['id'],)).fetchall():
        d = detail(c, r['id'], now)
        p = d['proforma']
        out.append({'id': p['id'], 'code': p['code'], 'status': p['status'], 'status_label': p['status_label'], 'origin': p['origin'], 'total_cents': d['totals']['total_cents'],
                    'approved_cents': d['approved_totals']['total_cents'], 'paid_cents': d['paid_cents'], 'balance_cents': d['balance_cents'], 'acceptance': d['acceptance'],
                    'authorized': [{'description': i['description'], 'quantity': i['quantity'], 'total_cents': i['net_cents']} for i in d['items'] if i['status'] == 'aprobado'],
                    'invoice': d['invoice'], 'overlaps': overlaps(c, get(c, p['id'])), 'issue_date': p['issue_date'], 'valid_until': p['valid_until']})
    return {'order': order, 'rows': out}
