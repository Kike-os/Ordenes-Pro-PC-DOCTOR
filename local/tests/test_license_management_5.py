"""License Management Pro 5.0: solicitudes sin duplicar, bóveda con motivo, límite y alertas, y fecha de Ecuador en el portal.
Base temporal y datos ficticios; sin correos ni cobros reales."""
import unittest
from unittest.mock import patch

import app
import licenses
import test_license_sales


class LicenseManagement5Tests(unittest.TestCase):
    # Reutiliza los ayudantes (preparación, sesión, catálogo ficticio) sin volver a ejecutar las pruebas de ventas.
    for _name, _value in list(vars(test_license_sales.LicenseSalesTests).items()):
        if not _name.startswith(('test_', '__')):
            locals()[_name] = _value
    del _name, _value
    KEY = 'lic-solicitud-ficticia-0001'

    def one(self, sql, *args):
        with app.connect() as c:
            return c.execute(sql, args).fetchone()[0]

    def test_repeated_sale_is_registered_once(self):
        av, _, client = self.catalog()
        items = [{'product_id': av, 'quantity': 1}]
        first = self.sale(client, items, request_key=self.KEY)
        again = self.sale(client, items, request_key=self.KEY)
        self.assertEqual((first['status'], again['status'], again['body']['duplicate']), (201, 200, True))
        self.assertEqual(first['body']['sale'], again['body']['sale'])
        self.assertEqual(self.one('SELECT COUNT(*) FROM license_sales'), 1)
        self.assertEqual(self.one("SELECT COUNT(*) FROM license_units WHERE status='reservada'"), 1)
        # La misma clave con otro carrito no se acepta; una clave nueva sí es otra venta.
        self.assertEqual(self.sale(client, [{'product_id': av, 'quantity': 2}], request_key=self.KEY)['status'], 409)
        self.assertEqual(self.sale(client, items, request_key=self.KEY + 'b')['status'], 201)
        self.assertEqual(self.sale(client, items, request_key='x')['status'], 400)

    def test_failed_request_releases_its_key(self):
        av, _, client = self.catalog()
        self.assertEqual(self.sale(client, [{'product_id': av, 'quantity': 50}], request_key=self.KEY)['status'], 409)
        self.assertEqual(self.sale(client, [{'product_id': av, 'quantity': 1}], request_key=self.KEY)['status'], 201)

    def test_repeated_delivery_gives_one_license(self):
        _, ms, client = self.catalog()
        body = dict(client_id=str(client), product_id=str(ms), assign=True, request_key=self.KEY)
        self.assertEqual((self.post('/api/licenses/deliver', **body)['status'], self.post('/api/licenses/deliver', **body)['status']), (200, 409))
        self.assertEqual(self.one("SELECT COUNT(*) FROM license_units WHERE status='entregada'"), 1)
        self.assertEqual(self.one('SELECT COUNT(*) FROM license_deliveries'), 1)

    def test_repeated_payment_is_counted_once(self):
        av, _, client = self.catalog()
        sale = self.sale(client, [{'product_id': av, 'quantity': 1}])['body']['sale']
        body = dict(action='pay', amount='5', method='efectivo', confirmed=True, request_key=self.KEY)
        first, again = self.post('/api/licenses/sales/%d' % sale, **body), self.post('/api/licenses/sales/%d' % sale, **body)
        self.assertEqual((first['status'], again['status']), (200, 200), (first['body'], again['body']))
        self.assertTrue(again['body']['duplicate'])
        self.assertEqual(self.one('SELECT COUNT(*) FROM license_sale_payments'), 1)
        self.assertEqual(again['body']['detail']['paid_cents'], 500)

    def test_vault_requires_reason_limits_and_alerts_without_secrets(self):
        _, ms, client = self.catalog()
        unit = self.one('SELECT id FROM license_units WHERE product_id=?', ms)
        url = '/api/licenses/units/%d' % unit
        for reason in (None, '', 'corto', 'x' * 301):
            self.assertEqual(self.post(url, action='reveal', **({} if reason is None else {'reason': reason}))['status'], 400)
        self.assertEqual(self.one("SELECT COUNT(*) FROM license_events WHERE event='credenciales_consultadas'"), 0)
        reason = 'Soporte al cliente clave: Secreta-123'
        for _ in range(3):
            shown = self.post(url, action='reveal', reason=reason)
            self.assertEqual(shown['status'], 200, shown)
        detail = self.one("SELECT detail FROM license_events WHERE event='credenciales_consultadas' ORDER BY id DESC LIMIT 1")
        self.assertIn('Soporte al cliente', detail)
        self.assertNotIn('Secreta-123', detail)
        with app.connect() as c:
            alerts = [dict(row) for row in c.execute("SELECT alert_type,detail,meta_json FROM privacy_security_alerts")]
        self.assertEqual([a['alert_type'] for a in alerts], ['license_repeated_view'])
        self.assertNotIn('M365-FICT', str(alerts))
        codes = [self.post(url, action='reveal', reason=reason)['status'] for _ in range(20)]
        self.assertEqual(codes[-1], 429)
        with app.connect() as c:
            c.execute("UPDATE users SET role='tecnico' WHERE id=?", (self.uid,))
        self.assertEqual(self.post(url, action='reveal', reason=reason)['status'], 403)

    def test_private_portal_uses_the_workshop_date(self):
        _, ms, client = self.catalog()
        made = self.post('/api/licenses/deliver', client_id=str(client), product_id=str(ms), assign=True)
        self.assertEqual(made['status'], 200, made)
        now = app.reception_now()
        with app.connect() as c:
            delivery = dict(c.execute('SELECT * FROM license_deliveries ORDER BY id DESC LIMIT 1').fetchone())
            delivery.update(code_hash=licenses._hash('%d:123456' % delivery['id']), code_expires_at=licenses.stamp(now.replace(year=now.year + 1)), code_failures=0)
            with patch.object(licenses, 'card', return_value={'ok': True}) as card:
                self.assertEqual(licenses.verify_code(c, delivery, '123456', now), {'ok': True})
        self.assertEqual(card.call_args.kwargs['now'], now)


if __name__ == '__main__':
    unittest.main()
