"""Payment & Balance Premium 4.0 · Financial Status Engine: subestados calculados en el servidor y en centavos, sin cambiar el saldo.
Base temporal y datos ficticios; nada se envía ni se factura."""
import unittest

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


if __name__ == '__main__':
    unittest.main()
