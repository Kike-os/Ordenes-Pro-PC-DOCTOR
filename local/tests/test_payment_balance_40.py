"""Payment & Balance Premium 4.0 · Financial Status Engine: subestados calculados en el servidor y en centavos, sin cambiar el saldo.
Base temporal y datos ficticios; nada se envía ni se factura."""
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


if __name__ == '__main__':
    unittest.main()
