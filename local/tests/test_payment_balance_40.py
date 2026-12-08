"""Payment & Balance Premium 4.0 · Financial Status Engine: subestados calculados en el servidor y en centavos, sin cambiar el saldo.
Base temporal y datos ficticios; nada se envía ni se factura."""
import json
import os
import unittest
from http.server import ThreadingHTTPServer
from threading import Thread

try:
    from playwright.sync_api import sync_playwright
except ImportError:
    sync_playwright = None

import app
import equipment
import test_invoicing
from reception import reception_now


class FinancialStatusTests(test_invoicing.InvoiceFlowTests):
    def run(self, result=None):   # solo las pruebas de este archivo
        if not self._testMethodName.startswith('test_fs'):
            return result
        return super().run(result)

    def detail(self, cookie, order):
        return self.request('/api/orders/%d' % order['id'], cookie=cookie)['body']['order']['money']

    def test_fs1_sin_pagos_parcial_total_y_porcentaje_exacto(self):
        cookie, csrf, post, order = self.paid_order(25102, pay=False)
        m = self.detail(cookie, order)
        self.assertEqual((m['state'], m['balance_cents'], m['percent_bp'], m['flags'], m['last_payment_at']), ('pendiente', 25102, 0, [], ''))
        self.assertEqual(post('/api/orders/%d/payments' % order['id'], amount='145,35', method='efectivo')['status'], 201)
        m = self.detail(cookie, order)
        self.assertEqual((m['state'], m['paid_cents'], m['balance_cents']), ('parcial', 14535, 10567))
        self.assertEqual(m['percent_bp'], 5790)                       # 57,90 % sin flotantes (14535 × 10000 ÷ 25102, truncado)
        self.assertTrue(m['last_payment_at'])
        self.assertEqual(post('/api/orders/%d/payments' % order['id'], amount='105,67', method='efectivo')['status'], 201)
        m = self.detail(cookie, order)
        self.assertEqual((m['state'], m['balance_cents'], m['percent_bp']), ('pagado', 0, 10000))

    def test_fs2_devolucion_y_saldo_a_favor_historico(self):
        cookie, csrf, post, order = self.paid_order(10000)
        self.assertEqual(post('/api/orders/%d/payments' % order['id'], amount='20,00', method='efectivo', kind='devolucion', note='Devolución ficticia')['status'], 201)
        m = self.detail(cookie, order)
        self.assertEqual((m['state'], m['balance_cents'], m['refunded_cents']), ('parcial', 2000, 2000))
        self.assertEqual([f['code'] for f in m['flags']], ['devolucion_parcial'])
        self.assertEqual(post('/api/orders/%d/payments' % order['id'], amount='120,00', method='efectivo')['status'], 400)   # nunca más que el saldo
        with app.connect() as c:   # registro histórico con pago de más: se informa como saldo a favor, nunca como saldo negativo
            c.execute("INSERT INTO order_payments(order_id,amount_cents,method,kind,scope,created_at) VALUES (?,?,?,?,?,?)",
                      (order['id'], 5000, 'efectivo', 'pago', 'equipo', reception_now().isoformat(timespec='seconds')))
            c.commit()
        m = self.detail(cookie, order)
        self.assertEqual((m['state'], m['balance_cents'], m['credit_cents']), ('credito', 0, 3000))
        self.assertIn('saldo_a_favor', [f['code'] for f in m['flags']])

    def test_fs3_entregado_con_saldo_es_vencido_y_no_cambia_el_saldo(self):
        cookie, csrf, post, order = self.paid_order(5000, pay=False)
        before = equipment.money(app.connect(), order['id'])
        with app.connect() as c:
            c.execute("UPDATE orders SET status='entregado' WHERE id=?", (order['id'],))
            c.commit()
            detail = equipment.status_detail(c, order['id'], reception_now())
        self.assertIn('vencido', [f['code'] for f in detail['flags']])
        self.assertEqual({k: detail[k] for k in before}, before)          # el motor no altera la única fuente del saldo


    @unittest.skipUnless(sync_playwright, 'Playwright no está instalado')
    def test_fs4_formulario_atajo_50_y_vista_previa(self):
        cookie, csrf, post, order = self.paid_order(25102, pay=False)
        post('/api/orders/%d/payments' % order['id'], amount='145,35', method='efectivo')
        server = ThreadingHTTPServer(('127.0.0.1', 0), app.Handler)
        Thread(target=server.serve_forever, daemon=True).start()
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)
        base = 'http://127.0.0.1:%d' % server.server_port
        os.environ['APP_URL'] = base
        browser = self.enterContext(sync_playwright()).chromium.launch()
        self.addCleanup(browser.close)
        context = browser.new_context(viewport={'width': 390, 'height': 900}, timezone_id='Europe/Madrid')   # equipo en otra zona horaria
        name, value = cookie.split('=', 1)
        context.add_cookies([{'name': name, 'value': value.split(';')[0], 'url': base}])
        page = context.new_page()
        errors = []
        page.on('pageerror', lambda e: errors.append(str(e)))
        page.goto(base + '/#orders?id=%d' % order['id'])
        page.wait_for_selector('.fin40-ring', timeout=30000)
        self.assertEqual(page.locator('.fin40-ring strong').text_content(), '57,9 %')
        page.get_by_role('button', name='Registrar pago').first.click()
        page.locator('.pay-quick-btn', has_text='50 %').click()
        self.assertEqual(page.locator('.pay-preview').text_content(), 'Saldo actual $105,67 · recibe $52,83 · nuevo saldo $52,84')
        page.locator('form.pay-form button[type=submit]').click()          # Registrar pago → confirmación
        page.get_by_text('¿Registrar este pago?').wait_for(timeout=10000)
        page.get_by_role('button', name='Registrar pago').last.click()
        page.wait_for_function("()=>document.querySelector('.finance-card-amount')?.textContent==='$52,84'", timeout=30000)
        self.assertEqual(self.detail(cookie, order)['balance_cents'], 5284)   # el servidor registró exactamente el 50 % truncado
        page.locator('.pay-history summary').click()
        self.assertEqual(page.locator('.pay-filter-count').text_content(), '2 movimientos')
        page.locator('.pay-filters input[type=date]').first.fill('2000-01-01')
        page.locator('.pay-filters input[type=date]').last.fill('2000-01-02')   # ningún pago en esas fechas: se ocultan, no se borran
        self.assertEqual(page.locator('.pay-filter-count').text_content(), '0 de 2 movimientos')
        self.assertEqual(page.evaluate('()=>document.documentElement.scrollWidth-innerWidth'), 0)
        self.assertEqual(errors, [])


    def role(self, name):
        with app.connect() as c:
            c.execute('UPDATE users SET role=? WHERE id=?', (name, self.uid))
            c.commit()

    def test_fs5_devolucion_solicitada_aprobada_rechazada_y_con_tope(self):
        cookie, csrf, post, order = self.paid_order(10000)
        oid = order['id']
        pay = self.request('/api/orders/%d' % oid, cookie=cookie)['body']['order']['payments'][0]
        path = '/api/orders/%d/refund-requests' % oid
        self.role('tecnico')                                              # solicita el personal
        first = post(path, payment_id=str(pay['id']), amount='60,00', method='efectivo', reason='Cliente desiste de una parte (ficticio)', request_key='refund-key-000000000001')
        self.assertEqual(first['status'], 201)
        again = post(path, payment_id=str(pay['id']), amount='60,00', method='efectivo', reason='Cliente desiste de una parte (ficticio)', request_key='refund-key-000000000001')
        self.assertEqual((again['status'], again['body']['id']), (200, first['body']['id']))   # doble clic: la misma solicitud
        over = post(path, payment_id=str(pay['id']), amount='40,01', method='efectivo', reason='Excede lo disponible del pago')
        self.assertEqual(over['status'], 400)                             # 100,00 − 60,00 pendiente = 40,00 disponibles
        self.assertIn('$40,00', over['body']['error'])
        self.assertEqual(post(path, payment_id=str(pay['id']), amount='10,00', method='efectivo', reason='ab')['status'], 400)   # motivo obligatorio
        rid = first['body']['id']
        self.assertEqual(post(path + '/%d' % rid, action='approve')['status'], 403)             # el técnico no aprueba
        second = post(path, payment_id=str(pay['id']), amount='40,00', method='efectivo', reason='Segunda solicitud ficticia')['body']['id']
        self.role('administrador')
        self.assertEqual(post(path + '/%d' % second, action='reject', reason='x')['status'], 400)   # rechazo con motivo
        self.assertEqual(post(path + '/%d' % second, action='reject', reason='No corresponde (ficticio)')['status'], 200)
        done = post(path + '/%d' % rid, action='approve')
        self.assertEqual((done['status'], done['body']['status']), (200, 'aprobada'))
        self.assertEqual(post(path + '/%d' % rid, action='approve')['status'], 409)              # decidida: no cambia
        detail = self.request('/api/orders/%d' % oid, cookie=cookie)['body']['order']
        self.assertEqual((detail['money']['balance_cents'], detail['money']['refunded_cents']), (6000, 6000))
        original = next(p for p in detail['payments'] if p['id'] == pay['id'])
        self.assertEqual((original['amount_cents'], original['voided_at']), (10000, None))      # el pago original no se toca
        self.assertEqual([r['status'] for r in detail['refund_requests']], ['rechazada', 'aprobada'])
        self.assertEqual(post(path, payment_id=str(pay['id']), amount='40,01', method='efectivo', reason='Excede tras la aprobación')['status'], 400)
        with app.connect() as c, self.assertRaises(Exception):
            c.execute('DELETE FROM payment_refund_requests')                 # nunca se borran


    @unittest.skipUnless(sync_playwright, 'Playwright no está instalado')
    def test_fs6_devolucion_desde_la_pantalla(self):
        cookie, csrf, post, order = self.paid_order(10000)
        server = ThreadingHTTPServer(('127.0.0.1', 0), app.Handler)
        Thread(target=server.serve_forever, daemon=True).start()
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)
        base = 'http://127.0.0.1:%d' % server.server_port
        os.environ['APP_URL'] = base
        browser = self.enterContext(sync_playwright()).chromium.launch()
        self.addCleanup(browser.close)
        context = browser.new_context(viewport={'width': 1366, 'height': 900})
        name, value = cookie.split('=', 1)
        context.add_cookies([{'name': name, 'value': value.split(';')[0], 'url': base}])
        page = context.new_page()
        errors = []
        page.on('pageerror', lambda e: errors.append(str(e)))
        page.goto(base + '/#orders?id=%d' % order['id'])
        page.locator('.pay-history summary').click()
        page.get_by_role('button', name='Solicitar devolución').click()
        page.locator('form.refund-req input').fill('25,00')
        page.locator('form.refund-req textarea').fill('Cliente pidió devolver un accesorio (ficticio)')
        page.get_by_role('button', name='Enviar solicitud').click()
        page.wait_for_selector('.refund-req-row[data-status=pendiente]', timeout=30000)
        page.locator('.refund-req-acts').get_by_role('button', name='Aprobar').click()
        page.get_by_role('button', name='Aprobar devolución').click()
        page.wait_for_selector('.refund-req-row[data-status=aprobada]', timeout=30000)
        page.wait_for_function("()=>document.querySelector('.finance-card-amount')?.textContent==='$25,00'", timeout=30000)
        self.assertEqual(self.detail(cookie, order)['balance_cents'], 2500)
        self.assertEqual(errors, [])

    def eligibility(self, cookie, order):
        return self.request('/api/invoicing/eligibility?kind=orden&id=%d' % order['id'], cookie=cookie)['body']

    def test_fs7_panel_azur_solo_lo_registrado(self):
        cookie, csrf, post, order = self.paid_order(10000)
        info = self.eligibility(cookie, order)
        self.assertIsNone(info['fiscal']['invoice'])                          # sin factura: no se inventa nada
        self.assertEqual(info['fiscal']['integration']['level'], 'gris')      # sin comprobación registrada (no se consulta a AZUR)
        inv = post('/api/invoicing/draft', kind='orden', id=str(order['id']))['body']['invoice']['id']
        messages = [{'origen': 'SRI', 'codigo': '%d' % n, 'mensaje': 'Mensaje ficticio %d' % n, 'fecha': '2026-12-0%dT10:00:00-05:00' % n} for n in range(1, 8)]
        with app.connect() as c:
            c.execute("UPDATE invoices SET status='rechazado',sri_messages=? WHERE id=?", (json.dumps(messages), inv))
            c.commit()
        panel = self.eligibility(cookie, order)['fiscal']['invoice']
        self.assertEqual((panel['id'], panel['status'], panel['sri_label'], panel['environment']), (inv, 'rechazado', 'Rechazada por el SRI', 'pruebas'))
        self.assertEqual([m['code'] for m in panel['incidents']], ['7', '6', '5', '4', '3'])   # las 5 más recientes primero
        self.assertEqual(panel['credit_notes'], [])
        self.assertTrue(panel['last_event'])
        with app.connect() as c:
            c.execute("UPDATE users SET role='tecnico' WHERE id=?", (self.uid,))
            c.commit()
        self.assertEqual(self.request('/api/invoicing/eligibility?kind=orden&id=%d' % order['id'], cookie=cookie)['status'], 403)   # solo administración

    def test_fs8_adi_pagos_duplicados_y_devoluciones(self):
        import adi_exec
        cookie, csrf, post, order = self.paid_order(10000, pay=False)
        keys = lambda: {i['key']: i for i in adi_exec.insights(app.connect(), reception_now())['items']}
        self.assertNotIn('pagos_orden_posible_duplicado', keys())
        for n in (1, 2):
            self.assertEqual(post('/api/orders/%d/payments' % order['id'], amount='10,00', method='efectivo', request_key='pay-dup-key-00000000%d' % n)['status'], 201)
        found = keys()['pagos_orden_posible_duplicado']
        self.assertEqual((found['priority'], found['records']), ('alta', [order['code']]))
        self.assertEqual(found['targets'][0]['href'], '#orders?id=%d' % order['id'])
        pay = self.request('/api/orders/%d' % order['id'], cookie=cookie)['body']['order']['payments'][0]
        path = '/api/orders/%d/refund-requests' % order['id']
        rid = post(path, payment_id=str(pay['id']), amount='5,00', method='efectivo', reason='Prueba ficticia de devolución')['body']['id']
        self.assertNotIn('devoluciones_por_decidir', keys())                  # recién solicitada: todavía no es una alerta
        with app.connect() as c:
            c.execute("UPDATE payment_refund_requests SET requested_at='2026-01-01T09:00:00-05:00' WHERE id=?", (rid,))
            c.commit()
        self.assertEqual(keys()['devoluciones_por_decidir']['records'], ['DV-%06d · %s' % (rid, order['code'])])
        inv = post('/api/invoicing/draft', kind='orden', id=str(order['id']))['body']['invoice']['id']
        with app.connect() as c:
            c.execute("UPDATE invoices SET status='autorizado' WHERE id=?", (inv,))
            c.commit()
        self.assertEqual(post(path + '/%d' % rid, action='approve')['status'], 200)
        now = keys()
        self.assertNotIn('devoluciones_por_decidir', now)
        self.assertEqual(now['devolucion_sin_nota_credito']['records'], [order['code']])

    @unittest.skipUnless(sync_playwright, 'Playwright no está instalado')
    def test_fs9_panel_azur_en_pantalla_sin_desbordar(self):
        cookie, csrf, post, order = self.paid_order(10000)
        inv = post('/api/invoicing/draft', kind='orden', id=str(order['id']))['body']['invoice']['id']
        with app.connect() as c:
            c.execute("UPDATE invoices SET status='rechazado',sri_messages=? WHERE id=?",
                      (json.dumps([{'origen': 'SRI', 'codigo': '35', 'mensaje': 'ARCHIVO NO CUMPLE ESTRUCTURA XML (ficticio, texto largo para comprobar el ajuste en pantallas pequeñas)'}]), inv))
            c.commit()
        server = ThreadingHTTPServer(('127.0.0.1', 0), app.Handler)
        Thread(target=server.serve_forever, daemon=True).start()
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)
        base = 'http://127.0.0.1:%d' % server.server_port
        os.environ['APP_URL'] = base
        browser = self.enterContext(sync_playwright()).chromium.launch()
        self.addCleanup(browser.close)
        name, value = cookie.split('=', 1)
        for width in (320, 1366):
            context = browser.new_context(viewport={'width': width, 'height': 900})
            context.add_cookies([{'name': name, 'value': value.split(';')[0], 'url': base}])
            page = context.new_page()
            errors = []
            page.on('pageerror', lambda e: errors.append(str(e)))
            page.goto(base + '/#orders?id=%d' % order['id'])
            page.wait_for_selector('.azur-panel', timeout=30000)
            text = page.locator('.azur-panel').text_content()
            for expected in ('Rechazada por el SRI', 'Pruebas', 'Conexión AZUR', 'SRI 35', 'ARCHIVO NO CUMPLE'):
                self.assertIn(expected, text)
            if os.environ.get('PAY40_SHOTS'):
                page.locator('.inv-order-block').screenshot(path=os.path.join(os.environ['PAY40_SHOTS'], 'azur-panel-%d.png' % width))
            self.assertEqual(page.evaluate('()=>document.documentElement.scrollWidth-innerWidth'), 0)
            self.assertEqual(errors, [])
            context.close()


if __name__ == '__main__':
    unittest.main()
