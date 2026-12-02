"""License Management Pro 5.0: ADI License Intelligence (datos reales, sin doble conteo, sin claves ni costos) y panel corregido.
Base temporal y datos ficticios; nada se envía."""
import json
import unittest
from datetime import timedelta
from unittest.mock import patch
from urllib.parse import urlencode

import app
import licenses
import test_licenses
from lic50_fixture import Fixture


class LicenseIntelligenceTests(Fixture, unittest.TestCase):
    def summary(self):
        r = self.get('/api/licenses/intelligence')
        self.assertEqual(r['status'], 200, r['body'])
        return r['body']

    def test_distribution_matches_indicator_total_without_double_counting(self):
        self.seed()
        body = self.summary()
        indicators = self.get('/api/licenses')['body']['indicators']
        dist = body['distribution']
        self.assertEqual(dist['total'], indicators['total'], 'el gráfico y el indicador cuentan lo mismo')
        self.assertEqual(sum(s['count'] for s in dist['slices']), dist['total'], 'cada licencia en una sola porción')
        by = {s['key']: s['count'] for s in dist['slices']}
        self.assertEqual(by['disponible'], indicators['disponibles'])
        self.assertEqual(by['reservada'] + by['vendida'], indicators['reservadas'])
        self.assertAlmostEqual(sum(s['percent'] for s in dist['slices']), 100, delta=0.5)

    def test_timeline_uses_configured_milestones(self):
        self.seed()
        tl = self.summary()['timeline']
        self.assertEqual(tl['configured'], [30, 15, 7, 1, 0])
        stage = {s['days']: s['count'] for s in tl['stages']}
        self.assertEqual(stage[15], 1, 'la que vence en 12 días está en la etapa de 15 días')
        self.assertEqual(tl['expired']['count'], 1)
        self.assertEqual(sum(stage.values()), 1, 'las de 200 días y las perpetuas no entran')
        self.assertFalse(tl['mail_enabled'], 'los recordatorios al cliente vienen desactivados hasta que administración los active')
        import license_mail
        with app.connect() as c:
            license_mail.save_settings(c, {'enabled': True, 'days': '30,7', 'subject': 'Recordatorio ficticio de renovación', 'intro': 'Mensaje ficticio de prueba para el recordatorio.'}, app.reception_now())
            c.commit()
        tl = self.summary()['timeline']
        self.assertEqual((tl['configured'], tl['mail_enabled']), ([30, 7], True), 'períodos configurables')
        self.assertEqual({s['days']: s['count'] for s in tl['stages']}[30], 1, 'con 30 y 7, la de 12 días queda en la etapa de 30')

    def test_insights_are_real_and_actionable(self):
        self.seed()
        body = self.summary()
        kinds = {i['kind'] for i in body['insights']}
        self.assertIn('renovacion', kinds)
        for item in body['insights'] + body['alerts']:
            self.assertTrue(item.get('action') or item.get('href'), item)
        self.assertTrue(body['executive'] and all(isinstance(line, str) for line in body['executive']))
        text = json.dumps(body, ensure_ascii=False)
        for secret in ('FICT-0001-LIC5', test_licenses.SERIAL, 'secret', 'purchase', 'cost', 'margin'):
            self.assertNotIn(secret, text.replace('secret_labels', ''))

    def test_empty_inventory_is_positive_not_blank(self):
        self.admin()
        body = self.summary()
        self.assertEqual(body['distribution']['total'], 0)
        self.assertIn('Todas las vigencias están en regla.', body['executive'])

    def test_only_administration(self):
        self.seed()
        self.assertEqual(self.request('/api/licenses/intelligence')['status'], 401)


class RenewalCenterAndAnalyticsTests(Fixture, unittest.TestCase):
    """Entrega B: Smart Renewal Center (Fase 4) y License Analytics (Fase 6). Solo lectura; nada se envía."""

    def center(self):
        r = self.get('/api/licenses/renewal-center')
        self.assertEqual(r['status'], 200, r['body'])
        return r['body']

    def test_upcoming_notice_follows_the_daily_task_and_registered_notices(self):
        self.seed()
        body = self.center()
        self.assertEqual(body['days'], [30, 15, 7, 1, 0])
        self.assertFalse(body['enabled'])
        ana = [u for u in body['upcoming'] if u['client'] == 'Cliente ficticio Ana']
        self.assertEqual(len(ana), 1, body['upcoming'])
        today = self.today()
        self.assertEqual((ana[0]['stage'], ana[0]['date'], ana[0]['mail'], ana[0]['phone']), (15, today.isoformat(), 'listo', True),
                         'vence en 12 días: hoy toca el aviso de 15 días, igual que la tarea diaria')
        self.assertNotIn('Cliente ficticio Sofía', [u['client'] for u in body['upcoming']], 'la de 200 días queda fuera del horizonte de 30')
        self.assertNotIn('Cliente ficticio Luis', [u['client'] for u in body['upcoming']], 'la vencida va aparte')
        self.assertEqual(body['expired'], 1)
        self.assertEqual({s['days']: s['current'] for s in body['stages']}[15], 1)
        # Con el aviso de 15 días ya registrado (enviado), el siguiente es el de 7 días antes del vencimiento y la etapa lo cuenta.
        unit = self.units[1]
        with app.connect() as c:
            expires = c.execute('SELECT expires_at FROM license_units WHERE id=?', (unit,)).fetchone()[0]
            c.execute("INSERT INTO license_notices(unit_id,client_id,expires_at,days,recipient,status,created_at,sent_at) "
                      "SELECT id,client_id,expires_at,15,'licencia@example.invalid','enviado',?,? FROM license_units WHERE id=?", (expires, expires, unit))
            c.commit()
        body = self.center()
        ana = next(u for u in body['upcoming'] if u['client'] == 'Cliente ficticio Ana')
        self.assertEqual((ana['stage'], ana['date']), (7, (today + timedelta(days=5)).isoformat()))
        self.assertEqual({s['days']: s['sent'] for s in body['stages']}[15], 1)

    def test_unreachable_clients_are_reported_not_hidden(self):
        self.seed()
        with app.connect() as c:
            cid = c.execute('SELECT client_id FROM license_units WHERE id=?', (self.units[1],)).fetchone()[0]
            c.execute("UPDATE clients SET email='' WHERE id=?", (cid,))
            c.commit()
        body = self.center()
        ana = next(u for u in body['upcoming'] if u['client'] == 'Cliente ficticio Ana')
        self.assertEqual(ana['mail'], 'Sin correo válido')
        self.assertEqual(body['unreachable'], 1)
        text = json.dumps(body, ensure_ascii=False)
        self.assertNotIn('FICT-', text, 'sin claves')
        self.assertNotIn('example.invalid', text, 'sin correos de clientes')

    def test_renewal_center_is_admin_only(self):
        self.seed()
        self.assertEqual(self.request('/api/licenses/renewal-center')['status'], 401)

    def test_report_filters_by_client_product_supplier_and_state(self):
        self.seed()
        report = lambda kind, **q: self.get('/api/licenses/reports/%s?%s' % (kind, urlencode(q)))['body']
        base = report('asignadas')
        self.assertGreaterEqual(len(base['rows']), 4)
        self.assertTrue(base['filters']['client'] and base['filters']['supplier'] and base['filters']['status'])
        only = report('asignadas', cliente='ANA')
        self.assertEqual([r['client'] for r in only['rows']], ['Cliente ficticio Ana'], 'sin distinguir mayúsculas')
        self.assertEqual(only['totals']['Registros'], '1 de %d' % len(base['rows']))
        self.assertEqual(len(report('asignadas', producto='kaspersky')['rows']), 1)
        self.assertEqual(len(report('asignadas', proveedor='mayorista')['rows']), len(base['rows']), 'proveedor del producto')
        self.assertEqual(report('asignadas', proveedor='otro proveedor')['rows'], [])
        self.assertIn('Reservada', base['filters']['status_options'])
        reserved = report('asignadas', estado='Reservada')
        self.assertEqual([r['client'] for r in reserved['rows']], ['Cliente ficticio Pedro'])
        self.assertFalse(report('disponibles')['filters']['client'], 'el filtro de cliente no aplica a las disponibles')
        csv = self.get('/api/licenses/reports/asignadas.csv?cliente=ana')
        self.assertEqual(csv['status'], 200)

    def test_net_profit_only_when_all_costs_exist(self):
        self.admin()
        pid = self.new_product(name='Bitdefender ficticio', key='BITD-LIC5-0000')['product_id']
        with app.connect() as c:
            cid = c.execute("INSERT INTO clients(name,phone,email) VALUES ('Cliente ficticio Rosa','0991234567','rosa@example.invalid')").lastrowid
            c.commit()
        with patch.object(app, 'send_institutional', side_effect=AssertionError('no se envía correo en las pruebas')):
            made = self.post('/api/licenses/sales', client_id=str(cid), items=[{'product_id': pid, 'quantity': 1}],
                             payment={'amount': '30', 'method': 'efectivo', 'confirmed': True}, deliver=True, send_mail=False)
        self.assertEqual(made['status'], 201, made['body'])
        margin = lambda: self.get('/api/licenses/reports/margenes?costos=1')['body']
        full = margin()
        self.assertEqual(full['totals']['Ganancia neta'], licenses.usd(3000 - 1850))
        self.assertIn('Margen comercial', full['totals'])
        with app.connect() as c:
            c.execute('UPDATE license_products SET purchase_cents=NULL WHERE item_id=?', (pid,))
            c.execute('UPDATE license_batches SET unit_cost_cents=NULL WHERE product_id=?', (pid,))
            c.commit()
        partial = margin()
        self.assertTrue(partial['totals']['Ganancia neta'].startswith('Incompleto'), partial['totals'])
        self.assertNotIn('Margen comercial', partial['totals'])
        self.assertTrue(partial['rows'][0]['margin'].startswith('Incompleto'))
        self.assertFalse(partial['complete_costs'])



if __name__ == '__main__':
    unittest.main()
