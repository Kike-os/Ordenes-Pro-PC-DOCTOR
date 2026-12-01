"""License Management Pro 5.0: solicitudes sin duplicar, bóveda con motivo, límite y alertas, y fecha de Ecuador en el portal.
Base temporal y datos ficticios; sin correos ni cobros reales."""
import unittest
from unittest.mock import patch

import app
import license_warranty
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


class LicenseWarrantyTests(LicenseManagement5Tests):
    """License Recovery Center 2.0. No crea ventas ni cobros."""
    for _name in [n for n in vars(LicenseManagement5Tests) if n.startswith('test_')]:
        locals()[_name] = None
    del _name

    POLICY = dict(license_warranty.DRAFT, confirm=True)

    def publish(self, **changes):
        return self.post('/api/licenses/warranty-policy', **{**self.POLICY, 'months': '12', **changes})

    def delivered(self, product, client, key):
        self.assertEqual(self.post('/api/licenses/deliver', client_id=str(client), product_id=str(product), assign=True, request_key=key)['status'], 200)
        return self.one("SELECT MAX(id) FROM license_units WHERE status='entregada'")

    def warranty(self, unit):
        return self.get('/api/licenses/units/%d/dossier' % unit)['body']['warranty']

    def counts(self):
        return [self.one('SELECT COUNT(*) FROM ' + t) for t in ('license_sales', 'license_sale_payments', 'license_deliveries', 'cash_movements')]

    def test_policy_needs_express_admin_confirmation_and_only_covers_the_past_if_asked(self):
        av, ms, client = self.catalog()
        old = self.delivered(av, client, self.KEY)
        self.assertEqual(self.publish(confirm=False)['status'], 400)
        self.assertEqual(self.publish(months='0')['status'], 400)
        self.assertEqual(self.publish(coverage='corto')['status'], 400)
        self.assertEqual(self.publish()['status'], 200)
        self.assertTrue(self.publish()['body']['policy']['duplicate'])
        self.assertIsNone(self.warranty(old)['warranty'])
        self.assertEqual(self.post('/api/licenses/units/%d' % old, action='warranty_open', kind='activacion', detail='No activa la licencia')['status'], 409)
        with app.connect() as c, self.assertRaises(Exception):
            c.execute('UPDATE license_warranty_policies SET months=1')

    def test_delivered_licenses_are_covered_from_their_real_delivery(self):
        av, ms, client = self.catalog()
        unit, undated = self.delivered(av, client, self.KEY), self.delivered(ms, client, self.KEY + 'b')
        now = app.reception_now()
        delivered = licenses.add_months(now.date(), -3)
        with app.connect() as c:
            c.execute('UPDATE license_units SET delivered_at=? WHERE id=?', (delivered.isoformat() + 'T10:00:00-05:00', unit))
            c.execute("UPDATE license_units SET delivered_at='' WHERE id=?", (undated,))
        before = self.counts()
        made = self.publish(covers_delivered=True)
        self.assertEqual((made['status'], made['body']['policy']['covered']), (200, 1), made)
        w = self.warranty(unit)['warranty']
        self.assertEqual((w['starts_on'], w['effective_end'], w['active']), (delivered.isoformat(), licenses.add_months(delivered, 12).isoformat(), True))
        self.assertIsNone(self.warranty(undated)['warranty'])  # sin fecha de entrega no se inventa
        self.assertEqual(self.counts(), before)
        self.assertEqual(self.publish(covers_delivered=True)['body']['policy']['covered'], 0)

    def test_warranty_lasts_as_long_as_the_license(self):
        av, _, client = self.catalog()
        self.publish()
        unit = self.delivered(av, client, self.KEY)
        today = app.reception_now().date()
        activated = licenses.add_months(today, 1)
        with app.connect() as c:  # activada un mes después: licencia y garantía terminan el mismo día
            c.execute('UPDATE license_units SET activated=1,activated_at=?,expires_at=? WHERE id=?', (activated.isoformat(), licenses.add_months(activated, 12).isoformat(), unit))
        w = self.warranty(unit)['warranty']
        self.assertEqual((w['effective_end'], w['basis']), (licenses.add_months(activated, 12).isoformat(), 'activacion'))
        with app.connect() as c:  # licencia de tres años: la garantía es de un año
            c.execute('UPDATE license_units SET expires_at=? WHERE id=?', (licenses.add_months(activated, 36).isoformat(), unit))
        self.assertEqual(self.warranty(unit)['warranty']['effective_end'], licenses.add_months(activated, 12).isoformat())
        # El reemplazo no reinicia la garantía aunque se active más tarde.
        url = '/api/licenses/units/%d' % unit
        self.post(url, action='warranty_open', kind='revocada', detail='Revocada por el fabricante')
        new = self.post(url, action='warranty_decide', case=str(self.warranty(unit)['cases'][0]['id']), decision='aprobado', note='Comprobado con el fabricante')['body']['new_unit_id']
        with app.connect() as c:
            c.execute('UPDATE license_units SET activated=1,activated_at=?,expires_at=? WHERE id=?', (licenses.add_months(today, 5).isoformat(), licenses.add_months(today, 17).isoformat(), new))
        self.assertEqual(self.warranty(new)['warranty']['effective_end'], licenses.add_months(activated, 12).isoformat())

    def test_twelve_months_from_delivery_limited_by_the_license(self):
        av, _, client = self.catalog()
        self.publish()
        unit = self.delivered(av, client, self.KEY)
        w = self.warranty(unit)['warranty']
        today = app.reception_now().date()
        self.assertEqual((w['starts_on'], w['ends_on'], w['active']), (today.isoformat(), licenses.add_months(today, 12).isoformat(), True))
        with app.connect() as c:
            c.execute('UPDATE license_units SET expires_at=? WHERE id=?', (licenses.add_months(today, 1).isoformat(), unit))
        self.assertEqual(self.warranty(unit)['warranty']['effective_end'], licenses.add_months(today, 1).isoformat())

    def test_approved_case_replaces_once_without_sale_and_keeps_dates(self):
        av, _, client = self.catalog()
        self.publish()
        unit = self.delivered(av, client, self.KEY)
        url, before = '/api/licenses/units/%d' % unit, self.counts()
        case = dict(action='warranty_open', kind='clave_invalida', detail='El fabricante rechaza; clave: Secreta-123')
        first, again = self.post(url, **case), self.post(url, **case)
        self.assertEqual((first['status'], again['body'].get('duplicate')), (200, True))
        self.assertRegex(first['body']['code'], r'^GAR-\d{4}-0001$')
        self.assertEqual(self.post(url, **{**case, 'kind': 'otro'})['status'], 409)
        data = self.warranty(unit)
        self.assertNotIn('Secreta-123', str(data))
        decide = dict(action='warranty_decide', case=str(data['cases'][0]['id']), decision='aprobado', note='Comprobado con el fabricante')
        self.assertEqual(self.post(url, **{**decide, 'note': ''})['status'], 400)
        done, twice = self.post(url, **decide), self.post(url, **decide)
        self.assertEqual((done['status'], twice['status'], twice['body'].get('duplicate')), (200, 200, True), (done, twice))
        self.assertEqual(self.post(url, **{**decide, 'decision': 'rechazado'})['status'], 409)
        self.assertEqual(self.counts(), before)
        self.assertEqual(self.one('SELECT status FROM license_units WHERE id=?', unit), 'anulada')
        self.assertEqual(self.one("SELECT COUNT(*) FROM license_units WHERE status='entregada' AND client_id=?", client), 1)
        new = self.warranty(done['body']['new_unit_id'])['warranty']
        self.assertEqual((new['ends_on'], new['origin_unit_id'], new['active']), (data['warranty']['ends_on'], unit, True))
        self.assertFalse(self.warranty(unit)['warranty']['active'])

    def test_approval_without_stock_changes_nothing_and_expired_is_refused(self):
        _, ms, client = self.catalog()
        self.publish()
        unit = self.delivered(ms, client, self.KEY)
        self.delivered(ms, client, self.KEY + 'b')  # sin existencias restantes
        url = '/api/licenses/units/%d' % unit
        self.post(url, action='warranty_open', kind='activacion', detail='No activa la licencia')
        case = str(self.warranty(unit)['cases'][0]['id'])
        self.assertEqual(self.post(url, action='warranty_decide', case=case, decision='aprobado', note='Comprobado con el fabricante')['status'], 409)
        self.assertEqual((self.warranty(unit)['cases'][0]['status'], self.one('SELECT status FROM license_units WHERE id=?', unit)), ('abierto', 'entregada'))
        self.assertEqual(self.post(url, action='warranty_decide', case=case, decision='rechazado', note='Uso fuera de las condiciones')['status'], 200)
        with app.connect() as c:
            c.execute("UPDATE license_units SET expires_at='2020-01-01' WHERE id=?", (unit,))
        self.assertEqual(self.post(url, action='warranty_open', kind='activacion', detail='No activa la licencia')['status'], 409)

    def test_missing_migration_keeps_deliveries_working(self):
        av, _, client = self.catalog()
        with app.connect() as c:
            for table in ('license_warranty_cases', 'license_warranties', 'license_warranty_policies'):
                c.execute('DROP TABLE ' + table)
        unit = self.delivered(av, client, self.KEY)
        self.assertFalse(self.warranty(unit)['ready'])
        self.assertEqual(self.publish()['status'], 503)
        self.assertEqual(self.post('/api/licenses/units/%d' % unit, action='warranty_open', kind='activacion', detail='No activa la licencia')['status'], 503)

    def test_technician_cannot_manage_warranties(self):
        av, _, client = self.catalog()
        with app.connect() as c:
            c.execute("UPDATE users SET role='tecnico' WHERE id=?", (self.uid,))
        self.assertEqual(self.publish()['status'], 403)


if __name__ == '__main__':
    unittest.main()
