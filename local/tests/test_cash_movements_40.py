"""Movimientos de Caja Premium 4.0 (base temporal, datos ficticios; nada se emite, envía ni imprime): las cifras de la sesión no cambian,
el detalle de cada movimiento trae su historial, voucher y documento vinculado, los filtros y la exportación usan las mismas filas y se
respetan los permisos de la caja."""
import io
import zipfile

import unittest

import app
import cash_sessions
import test_card_surcharge
import test_cash_rules

ITEMS = test_card_surcharge.ITEMS  # 100,00 con IVA incluido


class CashMovements40Tests(unittest.TestCase):
    locals().update(test_card_surcharge.helpers(test_cash_rules.CashRulesTests))

    def session(self):
        cookie, csrf, post, _ = self.paid_order(1000, pay=False)
        reg = self.request('/api/caja/state', cookie=cookie)['body']['registers'][0]['id']
        sid = post('/api/caja/open', register_id=str(reg), shift='Mañana', counts=self.counts(cookie, {('billete', 2000): 1}), request_key='caja-mov40-apertura-01')['body']['session_id']
        ok = lambda r: self.assertEqual(r['status'], 200, r['body'])
        ok(post('/api/caja/movement', session_id=str(sid), direction='ingreso', kind='otro_ingreso', method='efectivo', amount='5', concept='Ingreso ficticio de prueba',
                beneficiary='Cliente Ficticio Ñandú', request_key='caja-mov40-ingreso-001'))
        ok(post('/api/caja/movement', session_id=str(sid), direction='egreso', kind='gasto_menor', method='efectivo', amount='3', concept='Gasto ficticio',
                beneficiary='Papelería ficticia', request_key='caja-mov40-egreso-0001'))
        pid = post('/api/proformas', origin='cliente', items=ITEMS, client_name='Cliente Ficticio', client_identification='0100000017', payment_method='efectivo',
                   request_key='caja-mov40-proforma-01')['body']['id']
        ok(post('/api/proformas/%d' % pid, action='decide', decision='aprobada', note='Aprobada por el cliente por teléfono (ficticio)'))
        ok(post('/api/proformas/%d' % pid, action='advance', method='credito', amount='40', reference='VOUCHER-FICTICIO', request_key='caja-mov40-anticipo-01'))
        return cookie, post, sid, pid

    def test_cifras_detalle_e_historial_sin_cambiar_valores(self):
        cookie, post, sid, pid = self.session()
        d = self.request('/api/caja/sessions/%d' % sid, cookie=cookie)['body']
        s = d['summary']
        # Las cifras de la sesión son las de siempre: 5 + 40 de ingresos, 3 de egresos, efectivo esperado 20 + 5 − 3.
        self.assertEqual((s['income_cents'], s['outgo_cents'], s['expected_cash_cents']), (4500, 300, 2200))
        self.assertEqual((s['by_method']['efectivo']['in_cents'], s['by_method']['credito']['in_cents']), (500, 4000))
        card = [r for r in s['rows'] if r['method'] == 'credito'][0]
        self.assertEqual((card['proforma_id'], card['state'], card['voucher_code']), (pid, 'pendiente', ''))  # pendiente de voucher, vinculado a su proforma
        cash = [r for r in s['rows'] if r['source'] == 'caja' and r['direction'] == 'ingreso'][0]
        det = self.request('/api/caja/sessions/%d/movements/%s' % (sid, cash['ref']), cookie=cookie)
        self.assertEqual(det['status'], 200, det['body'])
        self.assertEqual(det['body']['movement']['amount_cents'], 500)
        self.assertEqual(det['body']['history'][0]['event'], 'registro')
        self.assertEqual(self.request('/api/caja/sessions/%d/movements/CJM-999999' % sid, cookie=cookie)['status'], 404)
        # Anular deja el rastro en el historial del movimiento; el anulado ya no suma.
        self.assertEqual(post('/api/caja/movement/void', movement_id=str(cash['source_id']), reason='Ingreso registrado por error (ficticio)')['status'], 200)
        det = self.request('/api/caja/sessions/%d/movements/%s' % (sid, cash['ref']), cookie=cookie)['body']
        self.assertIn('movimiento_anulado', [e['event'] for e in det['history']])
        self.assertEqual(self.request('/api/caja/sessions/%d' % sid, cookie=cookie)['body']['summary']['income_cents'], 4000)

    def test_filtros_y_exportacion_pdf_excel(self):
        cookie, post, sid, pid = self.session()
        rows = self.request('/api/caja/sessions/%d' % sid, cookie=cookie)['body']['summary']['rows']
        self.assertEqual([r['method'] for r in cash_sessions.filter_movements(rows, {'state': 'voucher'})], ['credito'])
        self.assertEqual([r['direction'] for r in cash_sessions.filter_movements(rows, {'type': 'egreso'})], ['egreso'])
        self.assertEqual(len(cash_sessions.filter_movements(rows, {'q': 'nandu'})), 1)  # sin tildes ni eñes
        self.assertEqual(cash_sessions.filter_movements(rows, {'from': '2000-01-01', 'to': '2000-01-02'}), [])
        x = self.request('/api/caja/sessions/%d/movements.xlsx?type=ingreso' % sid, cookie=cookie)
        self.assertEqual(x['status'], 200)
        sheet = zipfile.ZipFile(io.BytesIO(x['body'])).read('xl/worksheets/sheet1.xml').decode()
        self.assertIn('Totales (sin anulados)', sheet)
        self.assertIn('<v>45.00</v>', sheet)  # 5 + 40 de ingresos, como número
        self.assertNotIn('Papelería ficticia', sheet)  # el egreso quedó fuera del filtro
        pdf = self.request('/api/caja/sessions/%d/movements.pdf?state=voucher' % sid, cookie=cookie)
        self.assertEqual(pdf['status'], 200)
        self.assertTrue(pdf['body'].startswith(b'%PDF'))

    def test_permisos_de_la_caja(self):
        cookie, post, sid, pid = self.session()
        with app.connect() as c:
            c.execute("INSERT INTO users(username,email,name,password_hash,role,created_at) VALUES ('tecnico-mov40','tm40@example.invalid','Técnico Ficticio',?, 'tecnico',0)", (self.hash,))
            c.commit()
        tech = self.request('/api/login', {'login': 'tecnico-mov40', 'password': 'contraseña-segura-de-prueba'})['cookie'].split(';')[0]
        rows = self.request('/api/caja/sessions/%d' % sid, cookie=cookie)['body']['summary']['rows']
        # Otro usuario no ve una caja ajena: ni el detalle ni la exportación.
        self.assertEqual(self.request('/api/caja/sessions/%d/movements/%s' % (sid, rows[0]['ref']), cookie=tech)['status'], 403)
        self.assertEqual(self.request('/api/caja/sessions/%d/movements.xlsx' % sid, cookie=tech)['status'], 403)
        self.assertEqual(self.request('/api/caja/sessions/%d/movements.pdf' % sid)['status'], 401)


if __name__ == '__main__':
    unittest.main()
