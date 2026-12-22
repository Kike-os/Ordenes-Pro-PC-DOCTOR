"""Voucher de Tarjeta Premium 5.0 (base temporal, datos ficticios; ninguna transacción real): el encabezado usa los datos reales del
cobro, la modalidad solo se propone cuando el sistema la conoce, el aviso de duplicado es previo y el registro sigue igual (crédito
corriente, diferido y débito; ceros iniciales conservados; nunca el número completo)."""
import unittest

import app
import test_card_surcharge
import test_cash_rules

ITEMS = test_card_surcharge.ITEMS
CARD = test_card_surcharge.CARD  # Banco Pichincha · Visa · Personal · 3 meses
BASE = dict(issuer_bank='Banco Guayaquil', brand='Visa', category='', lot='000123', reference='000456', approval_code='A1B2C3', last4='4242')


class VoucherPremium50Tests(unittest.TestCase):
    locals().update(test_card_surcharge.helpers(test_cash_rules.CashRulesTests))

    def setup_case(self):
        cookie, csrf, post, order = self.paid_order(30000, pay=False)
        self.configure(post)
        return cookie, post, order

    def test_contexto_de_pago_y_anticipo_con_datos_reales(self):
        cookie, post, order = self.setup_case()
        pay = post('/api/orders/%d/payments' % order['id'], amount='120', method='credito')
        self.assertIn(pay['status'], (200, 201), pay['body'])
        ctx = self.request('/api/vouchers/context?payment_id=%d' % pay['body']['id'], cookie=cookie)['body']
        self.assertEqual((ctx['kind'], ctx['amount_cents'], ctx['document'], ctx['document_kind'], ctx['method']), ('pago', pay['body']['amount_cents'], order['code'], 'Orden', 'credito'))
        self.assertEqual(ctx['suggest'], {})  # crédito sin plan conocido: no se asume corriente ni diferido
        # Anticipo de una proforma con plan diferido aprobado: se propone ese plan (banco, marca y plazo).
        pid = post('/api/proformas', origin='cliente', items=ITEMS, client_name='Cliente Ficticio', client_identification='0100000017',
                   payment_method='diferido_con_intereses', request_key='vc5-proforma-000001', **CARD)['body']['id']
        self.assertEqual(post('/api/proformas/%d' % pid, action='decide', decision='aprobada', note='Aprobada por teléfono (ficticio)')['status'], 200)
        self.assertEqual(post('/api/proformas/%d' % pid, action='advance', method='credito', amount='40', reference='VCH', request_key='vc5-anticipo-000001')['status'], 200)
        with app.connect() as c:
            aid, code = c.execute('SELECT id,code FROM advances WHERE proforma_id=?', (pid,)).fetchone()
        ctx = self.request('/api/vouchers/context?advance_id=%d' % aid, cookie=cookie)['body']
        self.assertEqual((ctx['kind'], ctx['amount_cents'], ctx['advance'], ctx['client']), ('anticipo', 4000, code, 'Cliente Ficticio'))
        self.assertEqual((ctx['suggest']['tx_type'], ctx['suggest']['brand'], ctx['suggest']['months']), ('diferido_con_intereses', 'Visa', '3'))
        # Débito confirmado por el método del anticipo.
        pid2 = post('/api/proformas', origin='cliente', items=ITEMS, client_name='Cliente Ficticio', client_identification='0100000017', payment_method='debito',
                    request_key='vc5-proforma-000002')['body']['id']
        post('/api/proformas/%d' % pid2, action='decide', decision='aprobada', note='Aprobada por teléfono (ficticio)')
        post('/api/proformas/%d' % pid2, action='advance', method='debito', amount='10', reference='VCD', request_key='vc5-anticipo-000002')
        with app.connect() as c:
            aid2 = c.execute('SELECT id FROM advances WHERE proforma_id=?', (pid2,)).fetchone()[0]
        self.assertEqual(self.request('/api/vouchers/context?advance_id=%d' % aid2, cookie=cookie)['body']['suggest'], {'tx_type': 'debito'})
        self.assertEqual(self.request('/api/vouchers/context?advance_id=999999', cookie=cookie)['status'], 404)
        ctx = self.request('/api/vouchers/context', cookie=cookie)['body']
        self.assertEqual((ctx['kind'], ctx['amount_cents']), ('suelto', None))

    def test_registro_corriente_diferido_debito_y_duplicados(self):
        cookie, post, order = self.setup_case()
        pay = post('/api/orders/%d/payments' % order['id'], amount='100', method='credito')
        v = post('/api/vouchers', payment_id=str(pay['body']['id']), tx_type='corriente', months='1', **BASE)
        self.assertEqual(v['status'], 200, v['body'])
        self.assertTrue(v['body']['code'].startswith('VC-'))
        with app.connect() as c:
            row = c.execute('SELECT lot,reference,last4,months,tx_type,amount_cents,status FROM card_vouchers WHERE id=?', (v['body']['id'],)).fetchone()
        self.assertEqual(tuple(row), ('000123', '000456', '4242', 1, 'corriente', pay['body']['amount_cents'], 'registrada'))  # ceros iniciales conservados
        dup = self.request('/api/vouchers/duplicate?acquirer=DATAFAST&lot=000123&approval_code=a1b2c3', cookie=cookie)['body']
        self.assertEqual(dup['duplicate'], v['body']['code'])
        self.assertEqual(self.request('/api/vouchers/duplicate?acquirer=Medianet&lot=000123&approval_code=A1B2C3', cookie=cookie)['body']['duplicate'], '')
        ctx = self.request('/api/vouchers/context?payment_id=%d' % pay['body']['id'], cookie=cookie)['body']
        self.assertEqual((ctx['voucher'], ctx['state']), (v['body']['code'], 'Registrada'))
        diferido = post('/api/vouchers', amount='50', tx_type='diferido_sin_intereses', months='6', **{**BASE, 'lot': '000777', 'approval_code': 'ZX9'})
        self.assertEqual(diferido['status'], 200, diferido['body'])
        self.assertEqual(post('/api/vouchers', amount='50', tx_type='diferido_con_intereses', months='7', **{**BASE, 'lot': '000778'})['status'], 400)  # plazo fuera de la tabla
        debito = post('/api/vouchers', amount='20', tx_type='debito', months='', **{**BASE, 'lot': '000779', 'approval_code': 'DB1'})
        self.assertEqual(debito['status'], 200, debito['body'])
        self.assertEqual(post('/api/vouchers', amount='20', tx_type='debito', **{**BASE, 'lot': '000780', 'last4': '4242424242424242'})['status'], 400)
        self.assertEqual(post('/api/vouchers', amount='20', tx_type='', **{**BASE, 'lot': '000781'})['status'], 400)  # sin modalidad no se registra
        # Misma referencia en el mismo lote con otra aprobación: se avisa igual que la vigilancia de AutoCare.
        misma_ref = post('/api/vouchers', amount='30', tx_type='corriente', months='1', **{**BASE, 'lot': '000777', 'approval_code': 'OTRA1'})
        self.assertEqual((misma_ref['status'], misma_ref['body'].get('duplicate'), misma_ref['body'].get('duplicate_field')), (409, diferido['body']['code'], 'reference'), misma_ref['body'])
        aviso = self.request('/api/vouchers/duplicate?acquirer=DATAFAST&lot=000777&approval_code=NUEVA&reference=000456', cookie=cookie)['body']
        self.assertEqual((aviso['duplicate'], aviso['field']), (diferido['body']['code'], 'reference'))
        self.assertEqual(self.request('/api/vouchers/duplicate?acquirer=DATAFAST&lot=000777&approval_code=NUEVA&reference=000999', cookie=cookie)['body']['duplicate'], '')
        confirmado = post('/api/vouchers', amount='30', tx_type='corriente', months='1', confirm_duplicate='1', **{**BASE, 'lot': '000777', 'approval_code': 'OTRA1'})
        self.assertEqual(confirmado['status'], 200, confirmado['body'])
        import autocare_checks
        from datetime import datetime, timezone
        with app.connect() as c:
            level, text = autocare_checks.datafast(c, datetime.now(timezone.utc), False)
        self.assertEqual(level, 'warning')
        self.assertIn('1 lote y referencia repetidos (%s, %s)' % (diferido['body']['code'], confirmado['body']['code']), text)


    def test_terminal_pos_opcional_y_tolerante(self):
        cookie, post, order = self.setup_case()
        ctx = self.request('/api/vouchers/context', cookie=cookie)['body']
        self.assertTrue(ctx['terminal_enabled'])  # la base de pruebas ya tiene la migración 151
        v = post('/api/vouchers', amount='15', tx_type='corriente', months='1', terminal='t0012345', **{**BASE, 'lot': '000901', 'approval_code': 'TP1', 'reference': '000901'})
        self.assertEqual(v['status'], 200, v['body'])
        sin = post('/api/vouchers', amount='15', tx_type='corriente', months='1', **{**BASE, 'lot': '000902', 'approval_code': 'TP2', 'reference': '000902'})
        self.assertEqual(sin['status'], 200, sin['body'])
        mala = post('/api/vouchers', amount='15', tx_type='corriente', months='1', terminal='T 00/1', **{**BASE, 'lot': '000903', 'approval_code': 'TP3', 'reference': '000903'})
        self.assertEqual((mala['status'], 'terminal' in mala['body'].get('fields', {})), (400, True))
        with app.connect() as c:
            self.assertEqual(c.execute('SELECT terminal FROM card_voucher_terminals WHERE voucher_id=?', (v['body']['id'],)).fetchone()[0], 'T0012345')
            self.assertIsNone(c.execute('SELECT terminal FROM card_voucher_terminals WHERE voucher_id=?', (sin['body']['id'],)).fetchone())
            self.assertIn('terminal T0012345', c.execute("SELECT detail FROM payment_events WHERE entity='voucher' AND entity_id=? ORDER BY id LIMIT 1", (v['body']['id'],)).fetchone()[0])
        # Corrección con auditoría: se añade a un voucher sin terminal y se cambia; no se puede dejar vacía.
        fix = lambda vid, **kw: post('/api/vouchers/%d' % vid, action='corregir', reason='Terminal según el voucher impreso (ficticio)', **kw)
        self.assertEqual(fix(sin['body']['id'], terminal='T77')['status'], 200)
        self.assertEqual(fix(v['body']['id'], terminal='T0012346')['status'], 200)
        self.assertEqual(fix(v['body']['id'], terminal='')['status'], 400)
        with app.connect() as c:
            got = dict(c.execute('SELECT voucher_id,terminal FROM card_voucher_terminals WHERE voucher_id IN (?,?)', (v['body']['id'], sin['body']['id'])).fetchall())
            self.assertEqual(got, {v['body']['id']: 'T0012346', sin['body']['id']: 'T77'})
            self.assertEqual(c.execute('SELECT amount_cents FROM card_vouchers WHERE id=?', (v['body']['id'],)).fetchone()[0], 1500)  # importe intacto
        # Sin la migración (producción antes de aplicarla): el campo no se ofrece y el registro sigue funcionando.
        import card_vouchers
        original = card_vouchers.has_terminal
        card_vouchers.has_terminal = lambda c: False
        try:
            self.assertFalse(self.request('/api/vouchers/context', cookie=cookie)['body']['terminal_enabled'])
            ok = post('/api/vouchers', amount='15', tx_type='corriente', months='1', terminal='T9', **{**BASE, 'lot': '000904', 'approval_code': 'TP4', 'reference': '000904'})
            self.assertEqual(ok['status'], 200, ok['body'])
        finally:
            card_vouchers.has_terminal = original


if __name__ == '__main__':
    unittest.main()
