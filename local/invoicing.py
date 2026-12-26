"""Facturación electrónica integrada en Órdenes Pro: de la orden pagada (presupuesto aprobado) o de la venta de licencias pagada a la
factura del SRI.

Reglas que se aplican SIEMPRE en el servidor (la interfaz solo las refleja):
- Una sola factura vigente por operación (índice único en la base; un borrador descartado no cuenta).
- Consumidor final solo si el total, con impuestos y en centavos, es de hasta USD 50,00 (ficha técnica SRI v2.34, 9.10).
- La emisión solo existe en el ambiente de PRUEBAS del SRI. La emisión real no está implementada ni activable desde la interfaz.
- Los precios del catálogo y de los presupuestos ya incluyen el IVA: la base y el impuesto se descomponen por línea de forma exacta.
- Un comprobante emitido no se modifica (disparadores en la base) y todo queda en un historial inmutable."""
import json
import os
import sqlite3
import re
from datetime import datetime

import quotes
import reception
import sri_xml

CONSUMER_FINAL_LIMIT_CENTS = 5000  # «Si el valor de la factura es mayor a 50 USD se deberá especificar obligatoriamente los datos del adquirente»
STATUS = {'borrador': 'Borrador', 'pendiente': 'Pendiente', 'enviado': 'Enviado', 'autorizado': 'Autorizado', 'rechazado': 'Rechazado', 'descartado': 'Descartado'}
REGIMES = {'general': 'Régimen General', 'rimpe_emprendedor': 'RIMPE Emprendedor', 'rimpe_negocio_popular': 'RIMPE Negocio Popular'}
# Forma de pago del SRI (tabla 24) según el método registrado en Órdenes Pro. Pendiente de confirmar con el contador (tarjeta de débito = 16).
PAYMENT_CODES = {'efectivo': '01', 'transferencia': '20', 'deposito': '20', 'tarjeta': '19', 'otro': '20'}
PAYMENT_LABELS = {'01': 'Sin utilización del sistema financiero', '16': 'Tarjeta de débito', '19': 'Tarjeta de crédito', '20': 'Otros con utilización del sistema financiero'}
CREDIT_LABEL = 'Saldo pendiente (venta a crédito)'
TEST_ENVIRONMENT = '1'
PRODUCTION_ENVIRONMENT = '2'
# MODO DE PRUEBAS del centro de Facturación Electrónica (hasta la firma electrónica y la autorización de activación real):
# - todo lo que se registre (facturas, cajas, depósitos, inventario, compras, proveedores, cuentas) queda en las tablas propias del
#   módulo, que se vaciarán con respaldo previo al activarlo; ningún registro existente se modifica;
# - los clientes no ven ningún cambio: los datos bancarios no aparecen en la página ni en el PDF del presupuesto;
# - solo administración usa el módulo, incluida la caja.


def production_requested(env=None):
    """Ambiente de PRODUCCIÓN solo con las DOS variables del servidor: FACTURACION_AMBIENTE=produccion y AZUR_PRODUCCION_AUTORIZADA=SI.
    Aun así, emitir exige además el bloqueo de emisión abierto por administración (emission_lock) y el secuencial inicial fijado."""
    env = os.environ if env is None else env
    return env.get('FACTURACION_AMBIENTE', '').strip().lower() == 'produccion' and env.get('AZUR_PRODUCCION_AUTORIZADA', '').strip() == 'SI'


TEST_MODE = not production_requested()


def active_environment():
    return TEST_ENVIRONMENT if TEST_MODE else PRODUCTION_ENVIRONMENT


class InvoiceError(ValueError):
    def __init__(self, message, status=400, fields=None):
        super().__init__(message)
        self.status, self.fields = status, fields or {}


def stamp(now):
    return now.isoformat(timespec='seconds')


def _half(numerator, denominator):
    return (2 * numerator + denominator) // (2 * denominator)


def split_inclusive(amount_cents, rate_bp):
    """Base e IVA de un importe que ya incluye el IVA, de modo que base + round(base × tarifa) = importe (lo que valida el SRI).
    Algunos importes no tienen una base exacta: se usa la más cercana y se marca el ajuste de un centavo para revisarlo."""
    if not rate_bp:
        return amount_cents, 0, False
    guess = _half(amount_cents * 10000, 10000 + rate_bp)
    for base in (guess, guess - 1, guess + 1, guess - 2, guess + 2):
        if base >= 0 and base + _half(base * rate_bp, 10000) == amount_cents:
            return base, amount_cents - base, False
    return guess, amount_cents - guess, True


def settings(c):
    row = dict(c.execute('SELECT * FROM invoice_settings WHERE id=1').fetchone())
    row['regime_label'] = REGIMES.get(row['regime'], 'Sin definir')
    row['missing'] = missing_settings(row)
    row['test_mode'] = TEST_MODE
    import emission_lock
    row['emission_lock'] = emission_lock.status(c)
    if not TEST_MODE:
        row['emission'] = {'environment': PRODUCTION_ENVIRONMENT, 'environment_label': 'Producción (SRI)', 'real_enabled': True,
                           'note': 'PRODUCCIÓN: los comprobantes emitidos aquí son reales y tienen validez tributaria.'}
        return row
    row['emission'] = {'environment': TEST_ENVIRONMENT, 'environment_label': 'Pruebas (SRI)', 'real_enabled': False,
                       'note': 'Todo lo que se registre aquí es de prueba: no cambia clientes, órdenes, presupuestos ni pagos. Solo se envía al SRI de pruebas a través de AZUR si confirmas «Enviar al SRI (AZUR pruebas)»; nunca a producción.'}
    return row


def missing_settings(row):
    need = {'ruc': 'RUC', 'legal_name': 'Razón social', 'head_office_address': 'Dirección de la matriz', 'keeps_accounts': 'Obligado a llevar contabilidad', 'regime': 'Régimen tributario'}
    return [label for key, label in need.items() if not str(row.get(key) or '').strip()]


def save_settings(c, data, user, now):
    """Datos fiscales de la empresa (solo administración). Se validan aquí; nunca se inventan ni se completan solos."""
    clean, errors = {}, {}
    text = lambda key, size: re.sub(r'\s+', ' ', str(data.get(key, '') or '')).strip()[:size]
    ruc = re.sub(r'\D', '', str(data.get('ruc', '')))
    if ruc:
        problem, _ = reception.document_check(ruc, 'ruc')
        if problem:
            errors['ruc'] = problem
    clean['ruc'] = ruc
    for key, size in (('legal_name', 300), ('trade_name', 300), ('head_office_address', 300), ('branch_address', 300)):
        clean[key] = text(key, size)
    for key in ('establishment', 'emission_point'):
        value = str(data.get(key, '') or '').strip()
        if not re.fullmatch(r'\d{3}', value) or value == '000':
            errors[key] = 'Tres dígitos, por ejemplo 001.'
        clean[key] = value
    clean['keeps_accounts'] = str(data.get('keeps_accounts', '')).upper() if str(data.get('keeps_accounts', '')).upper() in ('SI', 'NO') else ''
    clean['regime'] = data.get('regime') if data.get('regime') in REGIMES else ''
    special = re.sub(r'\D', '', str(data.get('special_taxpayer', '')))
    if special and not 3 <= len(special) <= 13:
        errors['special_taxpayer'] = 'Número de resolución de 3 a 13 dígitos.'
    clean['special_taxpayer'] = special
    clean['withholding_agent'] = re.sub(r'\D', '', str(data.get('withholding_agent', '')))[:8]
    if errors:
        raise InvoiceError('Revisa los datos fiscales señalados.', fields=errors)
    c.execute('UPDATE invoice_settings SET ruc=?,legal_name=?,trade_name=?,head_office_address=?,branch_address=?,establishment=?,emission_point=?,keeps_accounts=?,special_taxpayer=?,regime=?,'
              'withholding_agent=?,updated_at=?,updated_by=? WHERE id=1', (clean['ruc'], clean['legal_name'], clean['trade_name'], clean['head_office_address'], clean['branch_address'],
                                                                       clean['establishment'], clean['emission_point'], clean['keeps_accounts'], clean['special_taxpayer'], clean['regime'],
                                                                       clean['withholding_agent'], stamp(now), user['id']))
    return settings(c)


# ---- Origen de la factura ------------------------------------------------------------------------------------------------

def _line(position, code, description, quantity, gross_incl, net_incl, rate_bp, source_item_id=None, catalog_id=None):
    """Línea del SRI a partir de importes con IVA incluido (antes y después del descuento)."""
    base, tax, adjusted = split_inclusive(net_incl, rate_bp)
    gross_base = split_inclusive(gross_incl, rate_bp)[0]
    discount = max(0, gross_base - base)
    return {'position': position, 'code': code or 'ITEM-%02d' % position, 'description': re.sub(r'\s+', ' ', description).strip()[:300], 'quantity': quantity,
            'unit_price_micros': _half(gross_base * 10000, quantity), 'discount_cents': discount, 'base_cents': base,
            'tax_code': sri_xml.IVA_CODES.get(rate_bp, '4' if rate_bp else '0'), 'tax_rate_bp': rate_bp, 'tax_cents': tax, 'total_cents': base + tax,
            'adjusted': adjusted, 'source_item_id': source_item_id, 'catalog_id': catalog_id}


def _order_source(c, order_id):
    """Partidas autorizadas del presupuesto y pagos del equipo. Solo se factura un equipo totalmente pagado y sin cargos manuales sin IVA definido."""
    import equipment
    order = c.execute('SELECT o.id,o.code,d.client_id FROM orders o JOIN devices d ON d.id=o.device_id WHERE o.id=?', (order_id,)).fetchone()
    if not order:
        raise InvoiceError('La orden no existe.', 404)
    found = quotes.authorized(c, order_id)
    blockers = []
    if not found:
        blockers.append('La orden no tiene un presupuesto aprobado.')
    money = equipment.money(c, order_id)
    items = found['items'] if found else []
    approved = sum(item['net_cents'] for item in items)
    # Recargos por pago con tarjeta de crédito de este equipo (cargos propios, con IVA): suman a lo aprobado y van como partidas.
    surcharges = [dict(r) for r in c.execute('SELECT id,amount_cents,percent_bp FROM order_card_surcharges WHERE order_id=? AND voided_at IS NULL ORDER BY id', (order_id,))]
    approved += sum(r['amount_cents'] for r in surcharges)
    if items and money['budget_cents'] != approved:
        blockers.append('El total a cobrar (%s) incluye cargos manuales sin IVA definido: no coincide con lo aprobado (%s).' % (quotes.usd(money['budget_cents']), quotes.usd(approved)))
    # Cobro y facturación son procesos separados: una orden puede facturarse con saldo pendiente (queda como venta a crédito).
    if money['budget_cents'] <= 0:
        blockers.append('La orden no tiene importe a facturar.')
    rates = {row['id']: (row['tax_rate_bp'], row['discount_bp']) for row in c.execute('SELECT id,tax_rate_bp,discount_bp FROM quotes WHERE order_id=?', (order_id,))}
    lines = []
    for n, item in enumerate(items, 1):
        rate_bp, discount_bp = rates[item['quote_id']]
        gross = item['quantity'] * item['unit_cents']
        lines.append(_line(n, item.get('reference') or '', item['description'], item['quantity'], gross, item['net_cents'], rate_bp if item['taxed'] else 0, item['id'], item.get('catalog_id')))
    for r in surcharges:
        pct = ('%.2f' % (r['percent_bp'] / 100)).rstrip('0').rstrip('.').replace('.', ',')
        lines.append(_line(len(lines) + 1, 'RECARGO-TARJETA', 'Recargo por pago con tarjeta de crédito (%s %%)' % pct, 1, r['amount_cents'], r['amount_cents'], quotes.tax_rate(c)))
    payments = {}
    for row in c.execute("SELECT p.method,SUM(CASE p.kind WHEN 'devolucion' THEN -p.amount_cents ELSE p.amount_cents END) total FROM order_payments p WHERE p.order_id=? AND p.scope='equipo' AND p.voided_at IS NULL GROUP BY p.method", (order_id,)):
        payments[row['method']] = payments.get(row['method'], 0) + row['total']
    for row in c.execute('SELECT p.method,SUM(a.amount_cents) total FROM order_payment_allocations a JOIN order_payments p ON p.id=a.payment_id WHERE a.order_id=? AND p.voided_at IS NULL GROUP BY p.method', (order_id,)):
        payments[row['method']] = payments.get(row['method'], 0) + row['total']
    return {'kind': 'orden', 'id': order_id, 'order_id': order_id, 'quote_id': items[0]['quote_id'] if items else None, 'license_sale_id': None, 'client_id': order['client_id'],
            'reference': order['code'], 'lines': lines, 'payments': payments, 'blockers': blockers}


def _sale_source(c, sale_id):
    sale = c.execute('SELECT * FROM license_sales WHERE id=?', (sale_id,)).fetchone()
    if not sale:
        raise InvoiceError('La venta no existe.', 404)
    blockers = []
    if sale['cancelled_at']:
        blockers.append('La venta está cancelada.')
    if sale['payment_status'] != 'pagado':
        blockers.append('La venta no está totalmente pagada.')
    lines = []
    for n, item in enumerate(c.execute('SELECT s.*,i.code,i.taxed FROM license_sale_items s JOIN catalog_items i ON i.id=s.product_id WHERE s.sale_id=? ORDER BY s.position,s.id', (sale_id,)), 1):
        gross = item['quantity'] * item['unit_price_cents']
        lines.append(_line(n, item['code'] or '', item['product_name'], item['quantity'], gross, gross - item['discount_cents'], quotes.tax_rate(c) if item['taxed'] else 0, item['id'], item['product_id']))
    # Recargos por pago con tarjeta de crédito (suben el total de la venta): una partida con IVA por cada uno.
    for r in c.execute('SELECT amount_cents,percent_bp FROM license_sale_surcharges WHERE sale_id=? AND voided_at IS NULL ORDER BY id', (sale_id,)):
        pct = ('%.2f' % (r['percent_bp'] / 100)).rstrip('0').rstrip('.').replace('.', ',')
        lines.append(_line(len(lines) + 1, 'RECARGO-TARJETA', 'Recargo por pago con tarjeta de crédito (%s %%)' % pct, 1, r['amount_cents'], r['amount_cents'], quotes.tax_rate(c)))
    # El descuento de la venta es la suma de los de sus partidas, ya restados en cada línea: solo un excedente sería un descuento general sin repartir.
    general = (sale['discount_cents'] or 0) - sum(item['discount_cents'] for item in c.execute('SELECT discount_cents FROM license_sale_items WHERE sale_id=?', (sale_id,)))
    if general > 0 and lines:
        blockers.append('La venta tiene un descuento general: todavía no se reparte entre las partidas de la factura.')
    payments = {}
    for row in c.execute("SELECT method,SUM(amount_cents) total FROM license_sale_payments WHERE sale_id=? AND status='confirmado' GROUP BY method", (sale_id,)):
        payments[row['method']] = row['total']
    return {'kind': 'venta_licencia', 'id': sale_id, 'order_id': sale['order_id'], 'quote_id': None, 'license_sale_id': sale_id, 'client_id': sale['client_id'],
            'reference': sale['code'], 'lines': lines, 'payments': payments, 'blockers': blockers}


def _proforma_source(c, proforma_id):
    """Partidas aprobadas de una proforma (o todas, si es una venta directa) y sus anticipos no anulados como pagos."""
    row = c.execute('SELECT * FROM proformas WHERE id=?', (proforma_id,)).fetchone()
    if not row:
        raise InvoiceError('La proforma no existe.', 404)
    blockers = []
    if row['status'] not in ('aprobada', 'parcial', 'convertida'):
        blockers.append('La proforma no está aprobada.')
    lines = []
    for n, item in enumerate(c.execute("SELECT * FROM proforma_items WHERE proforma_id=? AND status='aprobado' ORDER BY position,id", (proforma_id,)), 1):
        gross = item['quantity'] * item['unit_cents']
        lines.append(_line(n, item['code'] or '', item['description'], item['quantity'], gross, gross - item['discount_cents'], row['tax_rate_bp'] if item['taxed'] else 0, item['id'], item['catalog_id']))
    if not lines:
        blockers.append('La proforma no tiene partidas aprobadas.')
    payments = {}
    import advance_center
    for a in c.execute("SELECT a.method,SUM(a.amount_cents-" + advance_center.refunded_sql(c) + ") total FROM advances a WHERE a.proforma_id=? AND a.voided_at='' GROUP BY a.method", (proforma_id,)):
        method = {'debito': 'tarjeta', 'credito': 'tarjeta'}.get(a['method'], a['method'])
        payments[method] = payments.get(method, 0) + a['total']
    return {'kind': 'proforma', 'id': proforma_id, 'order_id': row['order_id'], 'quote_id': None, 'license_sale_id': None, 'client_id': row['client_id'], 'reference': row['code'],
            'reference_label': 'Proforma', 'lines': lines, 'payments': payments, 'blockers': blockers, 'financing': row['financing'] or '{}',
            'buyer': {'buyer_id_type': '05' if len(row['client_identification']) == 10 else '04' if len(row['client_identification']) == 13 else ('06' if row['client_identification'] else ''),
                      'buyer_id': row['client_identification'], 'buyer_name': row['client_name'], 'buyer_address': row['client_address'], 'buyer_email': row['client_email'], 'buyer_phone': row['client_phone']}}


def _inventory_source(c, movement_id):
    """Venta registrada en el Centro de Inventario (precio por unidad con IVA incluido y descuento autorizado)."""
    m = c.execute("SELECT m.*,k.name,k.code,k.taxed,k.id catalog_id FROM inventory_movements m JOIN inventory_items i ON i.id=m.item_id JOIN catalog_items k ON k.id=i.catalog_id WHERE m.id=? AND m.reason='venta'",
                  (movement_id,)).fetchone()
    if not m:
        raise InvoiceError('La venta del inventario no existe.', 404)
    serials = [r['serial'] or r['internal_code'] for r in c.execute('SELECT u.serial,u.internal_code FROM inventory_movement_units x JOIN inventory_units u ON u.id=x.unit_id WHERE x.movement_id=?', (movement_id,))]
    description = m['name'] + ((' · Serie: ' + ', '.join(serials)) if serials else '')
    unit = (m['sale_price_cents'] or 0) + (m['discount_cents'] or 0)
    gross, net = unit * m['quantity'], (m['sale_price_cents'] or 0) * m['quantity']
    blockers = [] if net > 0 else ['La venta no tiene precio registrado.']
    lines = [_line(1, m['code'] or '', description, m['quantity'], gross, net, quotes.tax_rate(c) if m['taxed'] else 0, m['id'], m['catalog_id'])]
    return {'kind': 'venta_inventario', 'id': movement_id, 'order_id': None, 'quote_id': None, 'license_sale_id': None, 'client_id': m['client_id'], 'reference': 'INV-%d' % movement_id,
            'reference_label': 'Venta de inventario', 'lines': lines, 'payments': {}, 'blockers': blockers}


SOURCES = ('orden', 'venta_licencia', 'proforma', 'venta_inventario')


def source(c, kind, source_id):
    if kind == 'orden':
        return _order_source(c, source_id)
    if kind == 'venta_licencia':
        return _sale_source(c, source_id)
    if kind == 'proforma':
        return _proforma_source(c, source_id)
    if kind == 'venta_inventario':
        return _inventory_source(c, source_id)
    raise InvoiceError('Origen de factura no válido.')


def _payments_for(total, by_method):
    """Formas de pago del SRI que suman exactamente el total (lo pagado de más no se factura)."""
    out, left = [], total
    for method, amount in sorted(by_method.items(), key=lambda kv: -kv[1]):
        take = min(left, max(0, amount))
        if take > 0:
            out.append({'method': method, 'sri_code': PAYMENT_CODES.get(method, '20'), 'amount_cents': take})
            left -= take
    merged = {}
    for item in out:
        key = item['sri_code']
        merged.setdefault(key, {'method': item['method'], 'sri_code': key, 'amount_cents': 0})['amount_cents'] += item['amount_cents']
    rows = list(merged.values())
    if left > 0:
        # Saldo sin cobrar: venta a crédito (se informa aparte de lo pagado).
        rows.append({'method': 'credito', 'sri_code': '20', 'amount_cents': left})
    return rows


def totals(lines):
    subtotal = sum(line['base_cents'] for line in lines)
    tax = sum(line['tax_cents'] for line in lines)
    return {'subtotal_cents': subtotal, 'discount_cents': sum(line['discount_cents'] for line in lines), 'tax_cents': tax, 'total_cents': subtotal + tax,
            'by_rate': {line['tax_rate_bp']: [0, 0] for line in lines}}


def consumer_final_allowed(total_cents):
    return 0 < total_cents <= CONSUMER_FINAL_LIMIT_CENTS


def _buyer_from_client(c, client_id):
    row = c.execute('SELECT name,identification,document_type,address,main_street,email,phone FROM clients WHERE id=?', (client_id,)).fetchone() if client_id else None
    if not row:
        return {'buyer_id_type': '', 'buyer_id': '', 'buyer_name': '', 'buyer_address': '', 'buyer_email': '', 'buyer_phone': ''}
    ident = re.sub(r'\s', '', row['identification'] or '')
    kind = {'cedula': '05', 'ruc': '04', 'pasaporte': '06'}.get(row['document_type'] or '', '05' if len(ident) == 10 else '04' if len(ident) == 13 else '06')
    return {'buyer_id_type': kind, 'buyer_id': ident, 'buyer_name': row['name'] or '', 'buyer_address': (row['address'] or row['main_street'] or '')[:300],
            'buyer_email': row['email'] or '', 'buyer_phone': row['phone'] or ''}


def event(c, invoice_id, name, detail, now, user=None, actor=''):
    c.execute('INSERT INTO invoice_events(invoice_id,event,detail,actor_id,actor,created_at) VALUES (?,?,?,?,?,?)',
              (invoice_id, name, detail[:1000], user['id'] if user else None, actor or (user['name'] if user else 'Sistema'), stamp(now)))


# ---- Borrador, comprador y emisión -----------------------------------------------------------------------------------------

def current(c, kind, source_id):
    return c.execute("SELECT * FROM invoices WHERE source_kind=? AND source_id=? AND environment=? AND status!='descartado'", (kind, source_id, active_environment())).fetchone()


def eligibility(c, kind, source_id):
    """Para la interfaz: si se puede generar la factura de esta operación y, si ya existe, cuál es."""
    existing = current(c, kind, source_id)
    found = source(c, kind, source_id)
    out = {'invoice': brief(existing) if existing else None, 'can_generate': not found['blockers'] and bool(found['lines']), 'blockers': found['blockers'],
           'total_cents': totals(found['lines'])['total_cents'] if found['lines'] else 0, 'test_mode': TEST_MODE}
    if kind == 'orden':
        # Estado de cobro calculado por el servidor (la misma fuente que «Pagos y saldo»): la interfaz nunca decide si la orden está pagada.
        import equipment
        money = equipment.money(c, source_id)
        out['payment'] = {k: money[k] for k in ('budget_cents', 'paid_cents', 'balance_cents', 'credit_cents', 'state', 'state_label')}
        out['fiscal'] = fiscal_panel(c, existing)
    return out


def fiscal_panel(c, inv):
    """Panel AZUR de la orden (Payment & Balance Premium 4.0): SOLO lo guardado. No consulta a AZUR ni emite nada.
    Estado SRI de la factura, autorización, último evento registrado, incidencias, notas de crédito y el último estado conocido
    de la conexión con AZUR (Smart Fiscal Status)."""
    out = {'integration': None, 'invoice': None}
    try:
        import fiscal_status
        from reception import reception_now
        st = fiscal_status.status(c, reception_now())
        out['integration'] = {'level': st['level'], 'label': st['label'], 'reason': st.get('reason', ''), 'checked_at': st.get('checked_at', ''), 'configured': st['configured']}
    except Exception:
        out['integration'] = None   # base sin el monitor fiscal: no se inventa un estado
    if not inv:
        return out
    inv = dict(inv)
    last = c.execute('SELECT event,detail,created_at FROM invoice_events WHERE invoice_id=? ORDER BY id DESC LIMIT 1', (inv['id'],)).fetchone()
    try:
        messages = json.loads(inv.get('sri_messages') or '[]')
    except ValueError:
        messages = []
    incidents = [{'origin': str(m.get('origen', '')), 'code': str(m.get('codigo', '') or m.get('identificador', '')),
                  'message': str(m.get('mensaje', '') or m.get('informacionAdicional', ''))[:300], 'at': str(m.get('fecha', ''))}
                 for m in messages[-5:] if isinstance(m, dict)][::-1]
    try:
        notes = [dict(r) for r in c.execute("SELECT id,status,scope,total_cents,created_at FROM credit_notes WHERE invoice_id=? AND status!='descartado' ORDER BY id", (inv['id'],))]
    except sqlite3.OperationalError:
        notes = []
    import fiscal_status
    out['invoice'] = {'id': inv['id'], 'number': number(inv), 'status': inv['status'], 'sri_label': fiscal_status.invoice_state(inv)['label'],
                      'environment': 'produccion' if inv['environment'] == '2' else 'pruebas', 'total_cents': inv['total_cents'],
                      'authorization_number': inv.get('authorization_number') or '', 'authorized_at': inv.get('authorized_at') or '',
                      'emitted_at': inv.get('emitted_at') or '', 'provider': inv.get('provider') or '',
                      'last_event': dict(last) if last else None, 'incidents': incidents, 'credit_notes': notes}
    return out


def brief(row):
    row = dict(row)
    return {'id': row['id'], 'status': row['status'], 'status_label': STATUS[row['status']], 'number': number(row), 'total_cents': row['total_cents'], 'environment': row['environment']}


def number(row):
    return '%s-%s-%09d' % (row['establishment'], row['emission_point'], row['sequential']) if row['sequential'] else ''


def _write_lines(c, invoice_id, lines):
    c.execute('DELETE FROM invoice_items WHERE invoice_id=?', (invoice_id,))
    for line in lines:
        c.execute('INSERT INTO invoice_items(invoice_id,position,code,description,quantity,unit_price_micros,discount_cents,base_cents,tax_code,tax_rate_bp,tax_cents,total_cents,source_item_id,catalog_id) '
                  'VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?)', (invoice_id, line['position'], line['code'], line['description'], line['quantity'], line['unit_price_micros'], line['discount_cents'],
                                                         line['base_cents'], line['tax_code'], line['tax_rate_bp'], line['tax_cents'], line['total_cents'], line['source_item_id'], line['catalog_id']))


def draft(c, kind, source_id, user, now):
    """Borrador de la factura de una operación pagada. Idempotente: si ya hay una factura vigente, la devuelve (no crea otra)."""
    existing = current(c, kind, source_id)
    if existing:
        if existing['status'] == 'borrador':
            refresh(c, existing['id'], now)
        return existing['id']
    found = source(c, kind, source_id)
    if found['blockers']:
        raise InvoiceError(' '.join(found['blockers']), 409)
    if not found['lines']:
        raise InvoiceError('No hay partidas que facturar.', 409)
    t = totals(found['lines'])
    buyer = _buyer_from_client(c, found['client_id']) if found['client_id'] or not found.get('buyer') else found['buyer']
    cfg = settings(c)
    invoice_id = c.execute('INSERT INTO invoices(status,environment,source_kind,source_id,order_id,quote_id,license_sale_id,client_id,buyer_id_type,buyer_id,buyer_name,buyer_address,buyer_email,buyer_phone,'
                           'subtotal_cents,discount_cents,tax_cents,total_cents,establishment,emission_point,created_by,created_at,updated_at,financing) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)',
                           ('borrador', active_environment(), kind, source_id, found['order_id'], found['quote_id'], found['license_sale_id'], found['client_id'], buyer['buyer_id_type'], buyer['buyer_id'],
                            buyer['buyer_name'], buyer['buyer_address'], buyer['buyer_email'], buyer['buyer_phone'], t['subtotal_cents'], t['discount_cents'], t['tax_cents'], t['total_cents'],
                            cfg['establishment'], cfg['emission_point'], user['id'], stamp(now), stamp(now), found.get('financing', '{}'))).lastrowid
    _write_lines(c, invoice_id, found['lines'])
    for p in _payments_for(t['total_cents'], found['payments']):
        c.execute('INSERT INTO invoice_payments(invoice_id,method,sri_code,amount_cents) VALUES (?,?,?,?)', (invoice_id, p['method'], p['sri_code'], p['amount_cents']))
    event(c, invoice_id, 'creado', 'Borrador generado desde %s %s. Total %s.' % ({'orden': 'la orden', 'venta_licencia': 'la venta', 'proforma': 'la proforma',
                                                                                  'venta_inventario': 'la venta del inventario'}[kind], found['reference'], quotes.usd(t['total_cents'])), now, user)
    return invoice_id


def refresh(c, invoice_id, now):
    """Un borrador se mantiene igual a su origen (partidas, importes y pagos) hasta que se emite."""
    inv = c.execute('SELECT * FROM invoices WHERE id=?', (invoice_id,)).fetchone()
    if not inv or inv['status'] != 'borrador':
        return
    found = source(c, inv['source_kind'], inv['source_id'])
    t = totals(found['lines'])
    _write_lines(c, invoice_id, found['lines'])
    c.execute('DELETE FROM invoice_payments WHERE invoice_id=?', (invoice_id,))
    for p in _payments_for(t['total_cents'], found['payments']):
        c.execute('INSERT INTO invoice_payments(invoice_id,method,sri_code,amount_cents) VALUES (?,?,?,?)', (invoice_id, p['method'], p['sri_code'], p['amount_cents']))
    consumer = inv['consumer_final'] if consumer_final_allowed(t['total_cents']) else 0
    c.execute('UPDATE invoices SET subtotal_cents=?,discount_cents=?,tax_cents=?,total_cents=?,consumer_final=?,updated_at=? WHERE id=?',
              (t['subtotal_cents'], t['discount_cents'], t['tax_cents'], t['total_cents'], consumer, stamp(now), invoice_id))
    if inv['consumer_final'] and not consumer:
        c.execute("UPDATE invoices SET buyer_id_type='',buyer_id='',buyer_name='' WHERE id=?", (invoice_id,))


def buyer_problems(inv):
    """Datos del comprador que impiden emitir. El límite de consumidor final se comprueba con el total con impuestos, en centavos."""
    if inv['consumer_final']:
        if not consumer_final_allowed(inv['total_cents']):
            return {'consumer_final': 'El total supera USD 50,00: no se puede emitir a consumidor final. Ingresa la identificación del comprador.'}
        return {}
    problems = {}
    kind, ident = inv['buyer_id_type'], inv['buyer_id']
    if kind not in ('04', '05', '06', '08'):
        problems['buyer_id_type'] = 'Elige el tipo de identificación del comprador.'
    elif kind in ('04', '05'):
        problem, _ = reception.document_check(ident, 'ruc' if kind == '04' else 'cedula')
        if problem:
            problems['buyer_id'] = problem
    elif not re.fullmatch(r'[A-Za-z0-9]{3,20}', ident or ''):
        problems['buyer_id'] = 'Identificación de 3 a 20 letras o números.'
    if len((inv['buyer_name'] or '').strip()) < 3:
        problems['buyer_name'] = 'Nombre o razón social del comprador.'
    return problems


def set_buyer(c, invoice_id, data, user, now):
    inv = _get(c, invoice_id)
    if inv['status'] != 'borrador':
        raise InvoiceError('Solo se modifica el comprador de un borrador.', 409)
    consumer = str(data.get('consumer_final', '')) in ('1', 'true', 'True', 'on')
    if consumer and not consumer_final_allowed(inv['total_cents']):
        raise InvoiceError('El total de la factura (%s) supera USD 50,00: la opción «Consumidor final» no está permitida. Ingresa la identificación del comprador.' % quotes.usd(inv['total_cents']), 409,
                           {'consumer_final': 'No permitido por encima de USD 50,00.'})
    if consumer:
        values = ('07', sri_xml.CONSUMER_FINAL_ID, 'CONSUMIDOR FINAL', '', inv['buyer_email'], inv['buyer_phone'], 1)
    else:
        kind = str(data.get('buyer_id_type', ''))
        ident = re.sub(r'\s', '', str(data.get('buyer_id', '')))[:20]
        values = (kind, ident, re.sub(r'\s+', ' ', str(data.get('buyer_name', ''))).strip()[:300], re.sub(r'\s+', ' ', str(data.get('buyer_address', ''))).strip()[:300],
                  str(data.get('buyer_email', '')).strip()[:300], __import__('phones').tidy(data.get('buyer_phone', ''), 40), 0)
        if kind == '07':
            raise InvoiceError('Para consumidor final usa la opción «Consumidor final».')
    c.execute('UPDATE invoices SET buyer_id_type=?,buyer_id=?,buyer_name=?,buyer_address=?,buyer_email=?,buyer_phone=?,consumer_final=?,updated_at=? WHERE id=?', (*values, stamp(now), invoice_id))
    event(c, invoice_id, 'comprador', 'Consumidor final.' if consumer else 'Comprador: %s (%s).' % (values[2], sri_xml.ID_TYPES.get(values[0], values[0])), now, user)
    problems = buyer_problems(_get(c, invoice_id))
    if problems:
        raise InvoiceError('Revisa los datos del comprador.', 400, problems)


def _get(c, invoice_id):
    row = c.execute('SELECT * FROM invoices WHERE id=?', (invoice_id,)).fetchone()
    if not row:
        raise InvoiceError('Factura no encontrada.', 404)
    return row


def emit(c, invoice_id, user, now, environment=None):
    """Confirma el borrador: comprueba todo de nuevo en el servidor, asigna el secuencial y la clave de acceso y genera el XML.
    Solo en ambiente de pruebas. La firma y el envío al SRI de pruebas son la etapa siguiente (falta el certificado)."""
    environment = environment or active_environment()
    if environment != active_environment():
        raise InvoiceError('El ambiente pedido no es el ambiente activo del servidor (%s).' % ENVIRONMENTS[active_environment()], 403)
    import emission_lock
    if emission_lock.is_locked(c):
        raise InvoiceError(str(emission_lock.EmissionLocked('Emitir (asignar secuencial)')), 423)
    before = _get(c, invoice_id)
    refresh(c, invoice_id, now)
    inv = dict(_get(c, invoice_id))
    if inv['status'] != 'borrador':
        raise InvoiceError('Esta factura ya fue emitida.', 409)
    if before['consumer_final'] and not consumer_final_allowed(inv['total_cents']):
        raise InvoiceError('El total (%s) supera USD 50,00: no se puede emitir a consumidor final. Ingresa la identificación del comprador.' % quotes.usd(inv['total_cents']), 409,
                           {'consumer_final': 'No permitido por encima de USD 50,00.'})
    cfg = settings(c)
    if cfg['missing']:
        raise InvoiceError('Faltan datos fiscales en la configuración: ' + ', '.join(cfg['missing']) + '.', 409)
    found = source(c, inv['source_kind'], inv['source_id'])
    if found['blockers']:
        raise InvoiceError(' '.join(found['blockers']), 409)
    problems = buyer_problems(inv)
    if problems:
        raise InvoiceError(next(iter(problems.values())), 409, problems)
    if inv['total_cents'] <= 0:
        raise InvoiceError('La factura no tiene importe.', 409)
    key = (environment, cfg['establishment'], cfg['emission_point'], '01')
    if environment == PRODUCTION_ENVIRONMENT and not c.execute('SELECT 1 FROM invoice_sequences WHERE environment=? AND establishment=? AND emission_point=? AND doc_type=?', key).fetchone():
        raise InvoiceError('Falta fijar el último secuencial emitido con el sistema anterior en %s-%s (producción): sin ese dato se repetirían números.' % key[1:3], 409)
    c.execute('INSERT OR IGNORE INTO invoice_sequences(environment,establishment,emission_point,doc_type,last_number) VALUES (?,?,?,?,0)', key)
    c.execute('UPDATE invoice_sequences SET last_number=last_number+1 WHERE environment=? AND establishment=? AND emission_point=? AND doc_type=?', key)
    sequential = c.execute('SELECT last_number FROM invoice_sequences WHERE environment=? AND establishment=? AND emission_point=? AND doc_type=?', key).fetchone()[0]
    issue = now.date()
    access = sri_xml.access_key(issue, '01', cfg['ruc'], environment, cfg['establishment'], cfg['emission_point'], sequential)
    inv.update(environment=environment, establishment=cfg['establishment'], emission_point=cfg['emission_point'], sequential=sequential, access_key=access,
               issue_date_sri=issue.strftime('%d/%m/%Y'), reference=found['reference'], reference_label=found.get('reference_label', 'Orden'))
    items = [dict(r) for r in c.execute('SELECT * FROM invoice_items WHERE invoice_id=? ORDER BY position', (invoice_id,))]
    payments = [dict(r) for r in c.execute('SELECT * FROM invoice_payments WHERE invoice_id=? ORDER BY id', (invoice_id,))]
    account = c.execute('SELECT * FROM bank_accounts WHERE id=?', (inv['bank_account_id'],)).fetchone() if inv.get('bank_account_id') else None
    if account:
        import banking
        inv['bank_info'] = '%s · %s · %s · %s · %s' % (account['bank'], banking.TYPES[account['account_type']], account['number'], account['holder'], account['holder_id'])
    xml = sri_xml.invoice_xml(cfg, inv, items, payments)
    c.execute("UPDATE invoices SET status='pendiente',environment=?,establishment=?,emission_point=?,sequential=?,access_key=?,issue_date=?,xml_unsigned=?,emitted_by=?,emitted_at=?,updated_at=? WHERE id=?",
              (environment, cfg['establishment'], cfg['emission_point'], sequential, access, issue.isoformat(), xml, user['id'], stamp(now), stamp(now), invoice_id))
    event(c, invoice_id, 'emitido', ('Factura %s preparada en ambiente de PRUEBAS (clave de acceso %s). Pendiente de firma electrónica y envío al SRI de pruebas.' if environment == TEST_ENVIRONMENT
                                     else 'Factura %s preparada en PRODUCCIÓN (clave de acceso %s). Pendiente de envío al SRI a través de AZUR.') % (number(inv), access), now, user)
    # Políticas comerciales vigentes al emitir: quedan asociadas a esta factura y no cambian después.
    import invoice_documents
    invoice_documents.attach_policies(c, invoice_id, now)
    return invoice_id


def set_bank(c, invoice_id, account_id, user, now):
    """Cuenta para depósito o transferencia que se muestra en la factura (catálogo central). Solo en borradores y comprobantes no autorizados."""
    import banking
    inv = _get(c, invoice_id)
    if inv['status'] not in ('borrador', 'pendiente'):
        raise InvoiceError('La cuenta bancaria solo se cambia antes del envío al SRI.', 409)
    try:
        account = banking.get(c, account_id, active=True) if str(account_id or '') else None
    except banking.BankError as error:
        raise InvoiceError(str(error), error.status)
    if account and not account['verified']:
        raise InvoiceError('Esa cuenta está pendiente de verificación con la documentación bancaria y tributaria: no se usa en documentos oficiales.', 409)
    c.execute('UPDATE invoices SET bank_account_id=?,updated_at=? WHERE id=?', (account['id'] if account else None, stamp(now), invoice_id))
    event(c, invoice_id, 'cuenta_bancaria', ('Cuenta para depósito o transferencia: ' + banking.label(account)) if account else 'Sin cuenta bancaria indicada.', now, user)


def discard(c, invoice_id, user, now, reason=''):
    inv = _get(c, invoice_id)
    if inv['status'] != 'borrador':
        raise InvoiceError('Solo se descarta un borrador. Una factura emitida se anula con los documentos que admite el SRI.', 409)
    c.execute("UPDATE invoices SET status='descartado',updated_at=? WHERE id=?", (stamp(now), invoice_id))
    event(c, invoice_id, 'descartado', ('Borrador descartado. ' + reason.strip())[:500], now, user)
    import inventory_center  # lo que salió del inventario con esta venta vuelve (una sola vez, con las mismas unidades)
    try:
        returned = inventory_center.sale_return(c, invoice_id, user, now, 'Devolución por borrador de factura descartado %s' % invoice_id)
    except inventory_center.InventoryError as error:
        raise InvoiceError('No se pudo devolver al inventario lo vendido: %s' % error, 409)
    if returned:
        event(c, invoice_id, 'inventario', 'Los productos de la venta volvieron al inventario.', now, user)
    return _release_source(c, inv, user, now)


def _release_source(c, inv, user, now):
    """La proforma de un documento descartado vuelve a estar disponible para facturar (con sus anticipos intactos). Devuelve su código."""
    if inv['source_kind'] != 'proforma':
        return ''
    import proformas
    if not proformas.release_discarded(c, now, user, inv['source_id']):
        return ''
    code = c.execute('SELECT code FROM proformas WHERE id=?', (inv['source_id'],)).fetchone()['code']
    event(c, inv['id'], 'proforma_liberada', 'La proforma %s y sus anticipos quedaron disponibles para facturar de nuevo.' % code, now, user)
    return code


def retire_test(c, invoice_id, user, now, reason=''):
    """Retira un documento EMITIDO EN PRUEBAS (ambiente 1, pendiente o rechazado) para empezar limpio: queda «descartado» (deja de contar
    en indicadores, listas y pendientes), lo vendido vuelve al inventario y el historial lo explica. No borra ningún registro. Nunca se
    aplica a un documento del ambiente de producción ni a uno enviado o autorizado."""
    if not user or user['role'] != 'administrador':
        raise InvoiceError('Solo administración retira documentos de prueba.', 403)
    inv = _get(c, invoice_id)
    if inv['environment'] != TEST_ENVIRONMENT:
        raise InvoiceError('Solo se retiran documentos del ambiente de pruebas.', 409)
    if inv['status'] not in ('pendiente', 'rechazado'):
        raise InvoiceError('Solo se retira un documento de prueba pendiente o rechazado. Un borrador se descarta; uno enviado o autorizado no se modifica.', 409)
    if c.execute("SELECT 1 FROM credit_notes WHERE invoice_id=? AND status!='descartado'", (invoice_id,)).fetchone():
        raise InvoiceError('Tiene una nota de crédito vigente: descártala antes de retirar el documento.', 409)
    reason = re.sub(r'\s+', ' ', str(reason or '')).strip()
    if len(reason) < 5:
        raise InvoiceError('Indica el motivo.', 400, {'reason': 'Indica el motivo (por ejemplo, «documento de prueba antes de facturar en real»).'})
    c.execute("UPDATE invoices SET status='descartado',updated_at=? WHERE id=?", (stamp(now), invoice_id))
    event(c, invoice_id, 'retirado_prueba', ('Documento de prueba retirado (sin validez tributaria). ' + reason)[:500], now, user)
    import inventory_center
    try:
        returned = inventory_center.sale_return(c, invoice_id, user, now, 'Devolución por documento de prueba retirado %s' % invoice_id)
    except inventory_center.InventoryError as error:
        raise InvoiceError('No se pudo devolver al inventario lo vendido: %s' % error, 409)
    if returned:
        event(c, invoice_id, 'inventario', 'Los productos de la venta volvieron al inventario.', now, user)
    return _release_source(c, inv, user, now)


def detail(c, invoice_id):
    inv = dict(_get(c, invoice_id))
    items = [dict(r) for r in c.execute('SELECT * FROM invoice_items WHERE invoice_id=? ORDER BY position', (invoice_id,))]
    payments = [dict(r, label=CREDIT_LABEL if r['method'] == 'credito' else PAYMENT_LABELS.get(r['sri_code'], r['sri_code'])) for r in c.execute('SELECT * FROM invoice_payments WHERE invoice_id=? ORDER BY id', (invoice_id,))]
    events = [dict(r) for r in c.execute('SELECT event,detail,actor,created_at FROM invoice_events WHERE invoice_id=? ORDER BY id DESC', (invoice_id,))]
    rates = {}
    for item in items:
        group = rates.setdefault(item['tax_rate_bp'], {'rate_bp': item['tax_rate_bp'], 'base_cents': 0, 'tax_cents': 0})
        group['base_cents'] += item['base_cents']
        group['tax_cents'] += item['tax_cents']
    ref = c.execute('SELECT code FROM orders WHERE id=?', (inv['order_id'],)).fetchone() if inv['order_id'] else None
    proforma = c.execute('SELECT id,code FROM proformas WHERE id=?', (inv['source_id'],)).fetchone() if inv['source_kind'] == 'proforma' else None
    sale = c.execute('SELECT code FROM license_sales WHERE id=?', (inv['license_sale_id'],)).fetchone() if inv['license_sale_id'] else None
    found = source(c, inv['source_kind'], inv['source_id']) if inv['status'] == 'borrador' else None
    for key in ('xml_signed', 'xml_authorized'):
        inv[key] = bool(inv[key])
    inv.update(status_label=STATUS[inv['status']], number=number(inv), id_type_label=sri_xml.ID_TYPES.get(inv['buyer_id_type'], ''), order_code=ref['code'] if ref else '',
               sale_code=sale['code'] if sale else '', consumer_final_allowed=consumer_final_allowed(inv['total_cents']), consumer_final_limit_cents=CONSUMER_FINAL_LIMIT_CENTS,
               problems=buyer_problems(inv) if inv['status'] == 'borrador' else {}, blockers=found['blockers'] if found else [],
               adjusted=any(line.get('adjusted') for line in (found['lines'] if found else [])), sri_messages=json.loads(inv['sri_messages'] or '[]'),
               proforma_code=proforma['code'] if proforma else '', proforma_id=proforma['id'] if proforma else None, stock_out=bool(c.execute("SELECT 1 FROM inventory_movements WHERE reference_kind='factura' AND reference_id=? AND direction=-1", (invoice_id,)).fetchone()), inventory_ref=('INV-%d' % inv['source_id']) if inv['source_kind'] == 'venta_inventario' else '',
               financing=json.loads(inv.get('financing') or '{}'))
    try:
        ann = c.execute('SELECT annulled_at,reason,source FROM invoice_annulments WHERE invoice_id=?', (invoice_id,)).fetchone()
    except sqlite3.OperationalError:
        ann = None  # base anterior a la integración con AZUR
    inv['annulment'] = dict(ann) if ann else None
    import banking
    account = c.execute('SELECT * FROM bank_accounts WHERE id=?', (inv['bank_account_id'],)).fetchone() if inv.get('bank_account_id') else None
    paid = sum(p['amount_cents'] for p in payments if p['method'] != 'credito')
    return {'invoice': inv, 'items': items, 'payments': payments, 'rates': sorted(rates.values(), key=lambda g: g['rate_bp']), 'events': events, 'settings': settings(c),
            'bank_account': banking.public(account), 'bank_accounts': [a for a in banking.listing(c, active_only=True) if a['verified']],
            'paid_cents': paid, 'balance_cents': max(0, inv['total_cents'] - paid), 'receipts': receipts(c, inv)}


def receipts(c, inv):
    """Depósitos, transferencias y vouchers vinculados a los cobros de la operación facturada, con su banco y su estado de verificación."""
    if inv['source_kind'] == 'orden':
        cond, arg = 'payment_id IN (SELECT id FROM order_payments WHERE order_id IN (SELECT id FROM orders WHERE id=? OR group_id=(SELECT COALESCE(group_id,id) FROM orders WHERE id=?)))', (inv['order_id'], inv['order_id'])
    elif inv['source_kind'] == 'proforma':
        cond, arg = 'advance_id IN (SELECT id FROM advances WHERE proforma_id=?)', (inv['source_id'],)
    else:
        return []
    import banking
    out = []
    for t in c.execute('SELECT t.*,a.bank,a.account_type,a.number FROM bank_transfers t JOIN bank_accounts a ON a.id=t.bank_account_id WHERE t.' + cond + ' ORDER BY t.paid_at', arg):
        out.append({'kind': t['method'], 'code': t['code'], 'bank': t['bank'], 'account': '%s · %s' % (banking.TYPES.get(t['account_type'], t['account_type']), t['number']), 'amount_cents': t['amount_cents'],
                    'date': t['paid_at'], 'reference': t['reference'], 'status': t['status'], 'status_label': banking.TRANSFER_STATUS[t['status']]})
    for v in c.execute('SELECT * FROM card_vouchers WHERE ' + cond + ' ORDER BY paid_at', arg):
        out.append({'kind': 'tarjeta', 'code': v['code'], 'bank': v['issuer_bank'], 'account': '%s •••• %s' % (v['brand'], v['last4']), 'amount_cents': v['amount_cents'], 'date': v['paid_at'],
                    'reference': 'Lote %s · aut. %s' % (v['lot'], v['approval_code']), 'status': v['status'], 'status_label': v['status'].replace('_', ' ').capitalize()})
    return out


SORTS = {'numero': 'i.environment {d}, i.establishment {d}, i.emission_point {d}, i.sequential {d}, i.id {d}', 'fecha': "COALESCE(NULLIF(i.issue_date,''),substr(i.created_at,1,10)) {d}, i.id {d}",
         'total': 'i.total_cents {d}, i.id {d}', 'cliente': 'lower(i.buyer_name) {d}, i.id {d}', 'estado': 'i.status {d}, i.id {d}'}
PER_PAGE = (10, 25, 50, 100)
DATE = re.compile(r'\d{4}-\d{2}-\d{2}')


# Formas de pago guardadas en invoice_payments (vienen de cobros de órdenes, ventas, anticipos o del saldo sin cobrar). «credito» es AMBIGUO
# en los datos: puede ser tarjeta de crédito (cobro de una orden) o el saldo facturado a crédito; por eso no se etiqueta como solo una de ellas.
PAYMENT_FILTERS = {'efectivo': 'Efectivo', 'transferencia': 'Transferencia', 'deposito': 'Depósito', 'tarjeta': 'Tarjeta', 'debito': 'Tarjeta de débito',
                   'credito': 'Crédito (tarjeta de crédito o saldo a crédito)', 'cheque': 'Cheque', 'otro': 'Otro'}
METHOD_KEY = re.compile(r'[a-z_]{2,30}')


def payment_filters(c):
    """Formas de pago que se pueden filtrar: las conocidas más las que realmente existen en las facturas."""
    out = dict(PAYMENT_FILTERS)
    for (m,) in c.execute('SELECT DISTINCT method FROM invoice_payments'):
        if m and METHOD_KEY.fullmatch(m) and m not in out:
            out[m] = m.replace('_', ' ').capitalize()
    return out



def list_where(status='', q='', date_from='', date_to='', environment='', method=''):
    """Cláusula FROM/WHERE común de la lista y de los reportes (mismos filtros en pantalla y en las exportaciones)."""
    where, args = ["i.status!='descartado'" if not status else 'i.status=?'], [] if not status else [status]
    if q:
        where.append("instr(lower(i.buyer_name||' '||i.buyer_id||' '||COALESCE(o.code,'')||' '||COALESCE(s.code,'')||' '||COALESCE(i.access_key,'')||' '||"
                     "COALESCE((SELECT code FROM proformas WHERE id=i.source_id AND i.source_kind='proforma'),'')||' '||printf('%s-%s-%09d',i.establishment,i.emission_point,COALESCE(i.sequential,0))),lower(?))>0")
        args.append(q[:80])
    day = "COALESCE(NULLIF(i.issue_date,''),substr(i.created_at,1,10))"
    if DATE.fullmatch(str(date_from or '')):
        where.append(day + '>=?'); args.append(date_from)
    if DATE.fullmatch(str(date_to or '')):
        where.append(day + '<=?'); args.append(date_to)
    if environment in ENVIRONMENTS:
        where.append('i.environment=?'); args.append(environment)
    if method and METHOD_KEY.fullmatch(method):
        where.append('EXISTS (SELECT 1 FROM invoice_payments p WHERE p.invoice_id=i.id AND p.method=?)'); args.append(method)
    return ' FROM invoices i LEFT JOIN orders o ON o.id=i.order_id LEFT JOIN license_sales s ON s.id=i.license_sale_id WHERE ' + ' AND '.join(where), args


def listing(c, status='', q='', date_from='', date_to='', sort='', direction='', page=0, per_page=25, environment='', method=''):
    """Lista de comprobantes (solo lectura) con filtros por estado, texto (cliente, identificación, orden, proforma, venta o clave de
    acceso), fechas de emisión (o de creación si aún no tiene), ambiente y forma de pago; orden por columna y paginación. Los descartados no aparecen."""
    base, args = list_where(status, q, date_from, date_to, environment, method)
    total = c.execute('SELECT COUNT(*)' + base, args).fetchone()[0]
    per_page = per_page if per_page in PER_PAGE else 25
    pages = max(1, -(-total // per_page))
    page = min(max(0, int(page or 0)), pages - 1)
    order = SORTS.get(sort, SORTS['fecha']).format(d='ASC' if direction == 'asc' else 'DESC')
    rows = [dict(r) for r in c.execute("SELECT i.*,o.code order_code,s.code sale_code,CASE WHEN i.source_kind='proforma' THEN (SELECT code FROM proformas WHERE id=i.source_id) "
                                      "WHEN i.source_kind='venta_inventario' THEN 'INV-'||i.source_id END other_code" + base + ' ORDER BY ' + order + ' LIMIT ? OFFSET ?',
                                      args + [per_page, page * per_page])]
    out = [{'id': r['id'], 'number': number(r), 'status': r['status'], 'status_label': STATUS[r['status']], 'buyer_name': r['buyer_name'], 'buyer_id': r['buyer_id'],
            'consumer_final': bool(r['consumer_final']), 'total_cents': r['total_cents'], 'reference': r['other_code'] or r['order_code'] or r['sale_code'] or '', 'source_kind': r['source_kind'], 'source_id': r['source_id'],
            'order_id': r['order_id'], 'created_at': r['created_at'], 'issue_date': r['issue_date'], 'environment': r['environment'], 'has_xml': bool(r['access_key']),
            'access_key': r['access_key'] or '', 'has_authorized_xml': bool(r['xml_authorized']), 'provider': r['provider'] or '', 'has_email': bool((r['buyer_email'] or '').strip()),
            'has_phone': bool((r['buyer_phone'] or '').strip()), 'authorized_at': r['authorized_at'] or ''} for r in rows]
    counts = {code: c.execute('SELECT COUNT(*) FROM invoices WHERE status=?', (code,)).fetchone()[0] for code in STATUS if code != 'descartado'}
    return {'rows': out, 'counts': counts, 'statuses': {k: v for k, v in STATUS.items() if k != 'descartado'}, 'settings': settings(c), 'summary': summary(c, counts), 'payment_filters': payment_filters(c),
            'page': page, 'pages': pages, 'total': total, 'per_page': per_page, 'sort': sort if sort in SORTS else 'fecha', 'direction': 'asc' if direction == 'asc' else 'desc'}


def stats(c, now, date_from='', date_to=''):
    """Indicadores por período (solo lectura; no genera documentos): hoy, mes en curso y el rango pedido. «Facturado» suma lo emitido sin
    rechazo (pendiente, enviado, autorizado) en el ambiente vigente (producción si la emisión real está activa; si no, pruebas)."""
    env = active_environment()
    day = "COALESCE(NULLIF(issue_date,''),substr(created_at,1,10))"

    def block(start, end):
        out = {'from': start, 'to': end, 'billed_cents': 0, 'documents': 0, 'counts': {code: 0 for code in STATUS if code != 'descartado'}}
        for r in c.execute('SELECT status,COUNT(*) n,COALESCE(SUM(total_cents),0) total FROM invoices WHERE environment=? AND status!=\'descartado\' AND ' + day + '>=? AND ' + day + '<=? GROUP BY status',
                           (env, start, end)):
            out['counts'][r['status']] = r['n']
            out['documents'] += r['n']
            if r['status'] in ('pendiente', 'enviado', 'autorizado'):
                out['billed_cents'] += r['total']
        return out
    today = now.date().isoformat()
    month = now.date().replace(day=1).isoformat()
    start = date_from if DATE.fullmatch(str(date_from or '')) else month
    end = date_to if DATE.fullmatch(str(date_to or '')) else today
    if start > end:
        start, end = end, start
    return {'environment': env, 'environment_label': ENVIRONMENTS[env], 'today': block(today, today), 'month': block(month, today), 'range': block(start, end)}


def summary(c, counts):
    """Indicadores del panel, solo con lo registrado (nada estimado). «Facturado» suma lo emitido sin rechazo; los saldos salen de los pagos
    actuales de las órdenes y ventas ya facturadas (por ejemplo, un pago anulado después de facturar)."""
    import equipment
    live = "status NOT IN ('descartado','rechazado')"
    billed = c.execute("SELECT COALESCE(SUM(total_cents),0) FROM invoices WHERE status IN ('pendiente','enviado','autorizado')").fetchone()[0]
    dues = [r[0] for r in c.execute('SELECT ' + equipment.BUDGET + '-' + equipment.PAID + " FROM orders o WHERE o.id IN (SELECT order_id FROM invoices WHERE source_kind='orden' AND " + live + ')')]
    dues += [r[0] for r in c.execute("SELECT s.total_cents-COALESCE((SELECT SUM(amount_cents) FROM license_sale_payments p WHERE p.sale_id=s.id AND p.status='confirmado'),0) FROM license_sales s "
                                     "WHERE s.cancelled_at='' AND s.id IN (SELECT license_sale_id FROM invoices WHERE source_kind='venta_licencia' AND " + live + ')')]
    dues = [d for d in dues if d > 0]
    return {'emitted': sum(counts.get(k, 0) for k in ('pendiente', 'enviado', 'autorizado', 'rechazado')), 'pending': sum(counts.get(k, 0) for k in ('borrador', 'pendiente', 'enviado')),
            'drafts': counts.get('borrador', 0), 'to_send': counts.get('pendiente', 0) + counts.get('enviado', 0), 'authorized': counts.get('autorizado', 0),
            'rejected': counts.get('rechazado', 0), 'billed_cents': billed, 'unpaid_count': len(dues), 'unpaid_cents': sum(dues)}


ENVIRONMENTS = {'1': 'Pruebas', '2': 'Producción'}
EVENT_LABELS = {'creado': 'Borrador creado', 'comprador': 'Comprador actualizado', 'emitido': 'Emitida en pruebas', 'descartado': 'Borrador descartado', 'retirado_prueba': 'Documento de prueba retirado', 'proforma_liberada': 'Proforma liberada',
                'cuenta_bancaria': 'Cuenta bancaria'}


def dashboard(c, now):
    """Panel general (solo lectura): indicadores separados por ambiente (pruebas y producción), facturación mensual de los últimos 12 meses,
    actividad reciente y documentos que requieren atención. Solo cuenta lo registrado: nada se estima."""
    by_env = {env: {code: 0 for code in STATUS if code != 'descartado'} for env in ENVIRONMENTS}
    billed = {env: 0 for env in ENVIRONMENTS}
    for r in c.execute("SELECT environment,status,COUNT(*) n,COALESCE(SUM(total_cents),0) total FROM invoices WHERE status!='descartado' GROUP BY 1,2"):
        if r['environment'] in by_env:
            by_env[r['environment']][r['status']] = r['n']
            if r['status'] in ('pendiente', 'enviado', 'autorizado'):
                billed[r['environment']] += r['total']
    counts = {code: sum(by_env[env][code] for env in ENVIRONMENTS) for code in by_env['1']}
    s = summary(c, counts)
    first = now.date().replace(day=1)
    months = []
    for back in range(11, -1, -1):
        y, m = first.year, first.month - back
        while m <= 0:
            y, m = y - 1, m + 12
        months.append('%04d-%02d' % (y, m))
    monthly = {key: {env: 0 for env in ENVIRONMENTS} for key in months}
    for r in c.execute("SELECT substr(issue_date,1,7) month,environment,COALESCE(SUM(total_cents),0) total FROM invoices WHERE status IN ('pendiente','enviado','autorizado') "
                       "AND issue_date>=? GROUP BY 1,2", (months[0] + '-01',)):
        if r['month'] in monthly and r['environment'] in ENVIRONMENTS:
            monthly[r['month']][r['environment']] = r['total']
    recent = [{'invoice_id': r['invoice_id'], 'event': r['event'], 'label': EVENT_LABELS.get(r['event'], r['event'].replace('_', ' ').capitalize()), 'detail': r['detail'],
               'actor': r['actor'], 'at': r['created_at'], 'number': number(r), 'buyer_name': r['buyer_name'], 'environment': r['environment']}
              for r in c.execute('SELECT e.invoice_id,e.event,e.detail,e.actor,e.created_at,i.establishment,i.emission_point,i.sequential,i.buyer_name,i.environment '
                                 'FROM invoice_events e JOIN invoices i ON i.id=e.invoice_id ORDER BY e.id DESC LIMIT 8')]
    attention = []
    for r in c.execute("SELECT * FROM invoices WHERE status IN ('borrador','pendiente','rechazado') ORDER BY id DESC LIMIT 30"):
        inv = dict(r)
        if inv['status'] == 'rechazado':
            reason = 'Rechazada: revisa los mensajes del SRI y corrige los datos.'
        elif inv['status'] == 'pendiente':
            reason = 'Emitida en pruebas: pendiente de firma electrónica y envío al SRI de pruebas.'
        else:
            try:
                found = source(c, inv['source_kind'], inv['source_id'])
            except InvoiceError:
                found = {'blockers': ['El origen de este borrador ya no está disponible.']}
            problems = list(buyer_problems(inv).values())
            reason = (found['blockers'] + problems)[0] if found['blockers'] or problems else 'Borrador listo para revisar y emitir en pruebas.'
        attention.append({'id': inv['id'], 'status': inv['status'], 'status_label': STATUS[inv['status']], 'number': number(inv), 'buyer_name': inv['buyer_name'],
                          'total_cents': inv['total_cents'], 'reason': reason, 'environment': inv['environment']})
    cfg = settings(c)
    return {'summary': s, 'environments': {env: {'label': ENVIRONMENTS[env], 'counts': by_env[env], 'billed_cents': billed[env],
                                                 'documents': sum(by_env[env].values())} for env in ENVIRONMENTS},
            'monthly': [{'month': key, 'test_cents': monthly[key]['1'], 'real_cents': monthly[key]['2']} for key in months],
            'has_monthly': any(v['1'] or v['2'] for v in monthly.values()), 'recent': recent, 'attention': attention[:8], 'attention_total': len(attention),
            'settings': {'test_mode': TEST_MODE, 'missing': cfg['missing'], 'environment': ENVIRONMENTS[active_environment()]}}


SEQUENCE_CONFIRM = 'FIJAR SECUENCIAL'


def production_sequence(c):
    """Último secuencial de PRODUCCIÓN registrado para el punto de emisión de los Datos fiscales (None si aún no se fijó)."""
    cfg = settings(c)
    row = c.execute("SELECT last_number FROM invoice_sequences WHERE environment=? AND establishment=? AND emission_point=? AND doc_type='01'",
                    (PRODUCTION_ENVIRONMENT, cfg['establishment'], cfg['emission_point'])).fetchone()
    return {'point': '%s-%s' % (cfg['establishment'], cfg['emission_point']), 'last_number': row[0] if row else None,
            'next_number': row[0] + 1 if row else None, 'confirm_text': SEQUENCE_CONFIRM}


def set_production_start(c, user, data, now):
    """Fija el ÚLTIMO secuencial de facturas emitido con el sistema anterior en el punto de emisión de los Datos fiscales, para que
    Órdenes Pro continúe en el siguiente. Solo administración, con confirmación escrita, y solo mientras Órdenes Pro no haya emitido
    ninguna factura de producción en ese punto (después, el contador lo lleva el sistema y no se toca)."""
    if not user or user['role'] != 'administrador':
        raise InvoiceError('Solo administración fija el secuencial inicial.', 403)
    if str(data.get('confirm', '')).strip().upper() != SEQUENCE_CONFIRM:
        raise InvoiceError('Escribe %s para confirmar.' % SEQUENCE_CONFIRM, 400)
    cfg = settings(c)
    point = '%s-%s' % (cfg['establishment'], cfg['emission_point'])
    if str(data.get('point', '')).strip() != point:
        raise InvoiceError('El punto de emisión indicado no coincide con los Datos fiscales (%s).' % point, 409)
    raw = str(data.get('last_number', '')).strip()
    if not re.fullmatch(r'[0-9]{1,9}', raw):
        raise InvoiceError('El último secuencial debe ser un número de 1 a 9 dígitos.', 400)
    last = int(raw)
    used = c.execute("SELECT COUNT(*) FROM invoices WHERE environment=? AND establishment=? AND emission_point=? AND sequential IS NOT NULL",
                     (PRODUCTION_ENVIRONMENT, cfg['establishment'], cfg['emission_point'])).fetchone()[0]
    if used:
        raise InvoiceError('Órdenes Pro ya emitió facturas de producción en %s: el secuencial ya no se cambia.' % point, 409)
    key = (PRODUCTION_ENVIRONMENT, cfg['establishment'], cfg['emission_point'], '01')
    c.execute('INSERT OR IGNORE INTO invoice_sequences(environment,establishment,emission_point,doc_type,last_number) VALUES (?,?,?,?,0)', key)
    c.execute('UPDATE invoice_sequences SET last_number=? WHERE environment=? AND establishment=? AND emission_point=? AND doc_type=?', (last, *key))
    return production_sequence(c)
