"""ADI Advance Payments 5.0: estados, saldo y devoluciones autorizadas de anticipos (base temporal, datos ficticios; nada se emite ni se
envía). Regla de negocio: el anticipo no se factura al recibirlo; se cruza con la factura cuando el cliente completa el pago."""
import json
import unittest

import test_cash_rules
import test_card_surcharge
import app

ITEMS = test_card_surcharge.ITEMS  # 100,00 con IVA incluido


class AdvancePaymentsTests(unittest.TestCase):
    locals().update(test_card_surcharge.helpers(test_cash_rules.CashRulesTests))

    def setup_case(self):
        cookie, csrf, post, _ = self.paid_order(50000, pay=False)
        reg = self.request('/api/caja/state', cookie=cookie)['body']['registers'][0]['id']
        opened = post('/api/caja/open', register_id=str(reg), shift='Mañana', counts=self.counts(cookie, {('billete', 2000): 5}), request_key='apertura-anticipos-0001')
        self.assertEqual(opened['status'], 200, opened['body'])
        pid = post('/api/proformas', origin='cliente', items=ITEMS, client_name='Cliente Ficticio', client_identification='0100000017', payment_method='efectivo',
                   request_key='anticipos-proforma-0001')['body']['id']
        self.assertEqual(post('/api/proformas/%d' % pid, action='decide', decision='aprobada', note='Aprobada por el cliente por teléfono (ficticio)')['status'], 200)
        r = post('/api/proformas/%d' % pid, action='advance', method='efectivo', amount='20', request_key='anticipo-efectivo-00001')
        self.assertEqual(r['status'], 200, r['body'])
        return cookie, csrf, post, pid, opened['body']['session_id']

    def advances(self, cookie, **f):
        return self.request('/api/invoicing/advances?' + '&'.join('%s=%s' % kv for kv in f.items()), cookie=cookie)['body']

    def test_estados_devolucion_parcial_total_y_limites(self):
        cookie, csrf, post, pid, sid = self.setup_case()
        data = self.advances(cookie)
        self.assertTrue(data['refunds_ready'])
        adv = data['items'][0]
        self.assertEqual((adv['state'], adv['balance_cents'], adv['can_refund']), ('disponible', 2000, True))
        self.assertEqual(data['available_cents'], 2000)
        refund = lambda **kw: post('/api/invoicing/advances/refund', advance_id=str(adv['id']), **kw)
        self.assertEqual(refund(amount='5', method='efectivo', reason='Cliente cambió de idea (ficticio)')['status'], 400)          # sin confirmar
        self.assertEqual(refund(amount='25', method='efectivo', reason='Cliente cambió de idea (ficticio)', confirm='1')['status'], 400)  # supera el saldo
        self.assertEqual(refund(amount='5', method='efectivo', reason='corto', confirm='1')['status'], 400)                         # motivo
        ok = refund(amount='5', method='efectivo', reason='Cliente cambió de idea (ficticio)', confirm='1', request_key='devolucion-anticipo-0001')
        self.assertEqual(ok['status'], 200, ok['body'])
        self.assertTrue(ok['body']['cash_movement_id'])                                                                           # egreso de caja
        again = refund(amount='5', method='efectivo', reason='Cliente cambió de idea (ficticio)', confirm='1', request_key='devolucion-anticipo-0001')
        self.assertTrue(again['body'].get('repeated'))                                                                            # doble clic
        adv = self.advances(cookie)['items'][0]
        self.assertEqual((adv['state'], adv['balance_cents'], adv['refunded_cents']), ('devuelto_parcial', 1500, 500))
        with app.connect() as c:
            self.assertEqual(c.execute("SELECT COUNT(*) FROM cash_movements WHERE kind='devolucion' AND direction='egreso' AND amount_cents=500").fetchone()[0], 1)
        # El límite de nuevos anticipos cuenta lo devuelto: 100 − (20 − 5) = 85 disponibles.
        self.assertEqual(post('/api/proformas/%d' % pid, action='advance', method='efectivo', amount='86')['status'], 400)
        # No se anula un anticipo con devoluciones.
        self.assertEqual(post('/api/proformas/%d' % pid, action='void_advance', advance_id=str(adv['id']), reason='Anulación de prueba ficticia')['status'], 409)
        self.assertEqual(refund(amount='15', method='efectivo', reason='Devolución del resto (ficticio)', confirm='1')['status'], 200)
        adv = self.advances(cookie)['items'][0]
        self.assertEqual((adv['state'], adv['balance_cents'], adv['can_refund']), ('devuelto_total', 0, False))
        self.assertEqual(refund(amount='1', method='efectivo', reason='Una más no debe pasar (ficticio)', confirm='1')['status'], 400)
        with app.connect() as c:
            with self.assertRaises(Exception):  # la base también impide superar el saldo y modificar devoluciones
                c.execute("INSERT INTO advance_refunds(code,advance_id,amount_cents,method,reason,authorized_by,created_at) VALUES ('DA-X',?,1,'efectivo','Prueba directa ficticia',1,'2026-12-02')", (adv['id'],))
            with self.assertRaises(Exception):
                c.execute('DELETE FROM advance_refunds')

    def test_aplicado_a_factura_no_se_devuelve_y_factura_descuenta_lo_devuelto(self):
        cookie, csrf, post, pid, sid = self.setup_case()
        aid = self.advances(cookie)['items'][0]['id']
        self.assertEqual(post('/api/invoicing/advances/refund', advance_id=str(aid), amount='5', method='efectivo', reason='Devolución parcial ficticia', confirm='1')['status'], 200)
        inv = post('/api/proformas/%d' % pid, action='convert')
        self.assertEqual(inv['status'], 200, inv['body'])
        with app.connect() as c:
            import invoicing
            source = invoicing._proforma_source(c, pid)
        self.assertEqual(sum(source['payments'].values()), 1500)  # 20 − 5 devueltos: lo devuelto no cuenta como pagado
        # Emitida la factura, el anticipo queda aplicado y ya no se devuelve (se corrige con nota de crédito).
        with app.connect() as c:
            c.execute("UPDATE invoices SET status='pendiente' WHERE id=?", (inv['body']['invoice_id'],))
            c.commit()
        adv = self.advances(cookie)['items'][0]
        self.assertEqual((adv['state'], adv['can_refund']), ('aplicado', False))
        self.assertEqual(post('/api/invoicing/advances/refund', advance_id=str(aid), amount='1', method='efectivo', reason='No debería permitirse (ficticio)', confirm='1')['status'], 409)

    def test_solo_administracion_y_transferencia_requiere_cuenta(self):
        cookie, csrf, post, pid, sid = self.setup_case()
        aid = self.advances(cookie)['items'][0]['id']
        r = post('/api/invoicing/advances/refund', advance_id=str(aid), amount='5', method='transferencia', reason='Devolución por transferencia ficticia', confirm='1')
        self.assertEqual(r['status'], 400)
        self.assertIn('bank_account_id', r['body']['fields'])
        tcookie, tcsrf = self.tech()
        self.assertEqual(self.request('/api/invoicing/advances', cookie=tcookie)['status'], 403)
        self.assertEqual(self.request('/api/invoicing/advances/refund', {'advance_id': str(aid), 'amount': '5', 'method': 'efectivo', 'reason': 'Intento sin permiso ficticio',
                                                                          'confirm': '1'}, cookie=tcookie, csrf=tcsrf)['status'], 403)


if __name__ == '__main__':
    unittest.main()
