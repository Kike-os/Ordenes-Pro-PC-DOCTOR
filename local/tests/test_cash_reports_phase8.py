"""Fase 8 · reportes de caja en Excel y envío al correo administrativo con transporte SIMULADO (base temporal, datos ficticios;
ningún correo sale del equipo)."""
import io
import unittest
import zipfile
from unittest import mock

import app
import mail_pro
import test_card_surcharge
import test_cash_rules


class CashReportsPhase8Tests(unittest.TestCase):
    locals().update(test_card_surcharge.helpers(test_cash_rules.CashRulesTests))

    def closed(self):
        cookie, csrf, post, order = self.paid_order(1000, pay=False)
        reg = self.request('/api/caja/state', cookie=cookie)['body']['registers'][0]['id']
        counts = self.counts(cookie, {('billete', 2000): 1})
        sid = post('/api/caja/open', register_id=str(reg), shift='Tarde', counts=counts)['body']['session_id']
        post('/api/caja/movement', session_id=str(sid), direction='ingreso', kind='otro_ingreso', method='efectivo', amount='5', concept='Ingreso ficticio de prueba',
             request_key='movimiento-ficticio-000001')
        return cookie, csrf, post, sid, counts

    def sheet(self, raw):
        return zipfile.ZipFile(io.BytesIO(raw)).read('xl/worksheets/sheet1.xml').decode()

    def test_excel_de_corte_x_y_de_cierre(self):
        cookie, csrf, post, sid, counts = self.closed()
        x = self.sheet(self.request('/api/caja/sessions/%d/report.xlsx' % sid, cookie=cookie)['body'])
        self.assertIn('Corte X CJ-', x)
        self.assertIn('Efectivo esperado', x)
        self.assertIn('<v>25.00</v>', x)                                   # fondo 20 + ingreso 5, como número
        self.assertEqual(x.count('>Operación<'), 1)                       # el ingreso de 5 USD como operación
        self.assertIn('<v>5.00</v>', x)
        self.assertEqual(post('/api/caja/close', session_id=str(sid), counts=self.counts(cookie, {('billete', 2000): 1, ('billete', 500): 1}), confirm='1',
                              confirmed_name='Persona de prueba', reserved='0', delivered_to='Administración (ficticio)')['status'], 200)
        z = self.sheet(self.request('/api/caja/sessions/%d/report.xlsx' % sid, cookie=cookie)['body'])
        self.assertIn('Cierre CJ-', z)
        self.assertIn('Efectivo contado', z)
        tcookie, _ = self.tech()
        self.assertEqual(self.request('/api/caja/sessions/%d/report.xlsx' % sid, cookie=tcookie)['status'], 403)  # caja ajena

    def test_envio_al_correo_administrativo_simulado_y_con_confirmacion(self):
        cookie, csrf, post, sid, counts = self.closed()
        self.assertEqual(post('/api/caja/sessions/%d/email' % sid)['status'], 400)       # sin confirmación
        with mock.patch.object(mail_pro, 'configured', return_value=False):
            self.assertEqual(post('/api/caja/sessions/%d/email' % sid, confirm='1')['status'], 409)
        sent = []
        fake = lambda c, kind, title, to, subject, body, order_id=None, actor=None, attachments=None, **kw: sent.append((to, subject, [a['name'] for a in attachments]))
        with mock.patch.object(mail_pro, 'configured', return_value=True), mock.patch.object(mail_pro, 'settings', return_value={'username': 'administracion@example.invalid'}), \
                mock.patch.object(app, 'send_institutional', side_effect=fake):
            r = post('/api/caja/sessions/%d/email' % sid, confirm='1')
        self.assertEqual(r['status'], 200, r['body'])
        self.assertEqual(sent[0][0], 'administracion@example.invalid')
        self.assertIn('Corte parcial X', sent[0][1])
        self.assertEqual([n.rsplit('.', 1)[1] for n in sent[0][2]], ['pdf', 'xlsx'])
        with app.connect() as c:
            self.assertTrue(c.execute("SELECT 1 FROM payment_events WHERE entity='sesion' AND event='envio_correo' AND entity_id=?", (sid,)).fetchone())
        tcookie, tcsrf = self.tech()
        self.assertEqual(self.request('/api/caja/sessions/%d/email' % sid, {'confirm': '1'}, cookie=tcookie, csrf=tcsrf)['status'], 403)

    def test_excel_del_extracto_conciliado(self):
        import test_bank_reconciliation as tb
        cookie, csrf, post, order = self.paid_order(14250, pay=False)
        acc = self.account(post, bank='Banco Pichincha', number='2211992424')
        sid = post('/api/bank/statements/import', bank_account_id=str(acc), content=tb.CSV)['body']['id']
        x = self.sheet(self.request('/api/bank/statements/%d.xlsx' % sid, cookie=cookie)['body'])
        self.assertIn('TRANSFERENCIA RECIBIDA', x)
        self.assertIn('<v>142.50</v>', x)
        tcookie, _ = self.tech()
        self.assertEqual(self.request('/api/bank/statements/%d.xlsx' % sid, cookie=tcookie)['status'], 403)


if __name__ == '__main__':
    unittest.main()
