"""License Management Pro 5.0: ADI License Intelligence (datos reales, sin doble conteo, sin claves ni costos) y panel corregido.
Base temporal y datos ficticios; nada se envía."""
import json
import unittest

import app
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


if __name__ == '__main__':
    unittest.main()
