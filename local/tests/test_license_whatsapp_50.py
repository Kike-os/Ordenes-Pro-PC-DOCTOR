"""License Management Pro 5.0 · Fase 5: WhatsApp Business para ventas y vigencia de licencias. Base temporal y datos ficticios.
La API de Meta está simulada: no se envía ningún mensaje real ni se abre WhatsApp Web."""
import json
import unittest
from unittest.mock import patch

import app
import whatsapp_business as wa
from lic50_fixture import Fixture

PHONE = '0991234567'   # el de los clientes ficticios del fixture


class LicenseWhatsAppTests(Fixture, unittest.TestCase):
    def meta(self):
        self.sent = getattr(self, 'sent', [])

        def call(method, path, env=None, payload=None, query=None):
            self.sent.append(payload)
            return 200, {'messages': [{'id': 'wamid.FICTICIO.%d' % len(self.sent)}]}
        return [patch.object(wa, 'ready', lambda env=None: True), patch.object(wa, 'call', call),
                patch.object(wa, 'config', lambda env=None: {'waba': 'WABA_FICTICIA', 'phone_id': 'PHONE_FICTICIO', 'token': '', 'version': 'v0'})]

    def run_with_meta(self, fn):
        patches = self.meta()
        for p in patches:
            p.start()
        try:
            return fn()
        finally:
            for p in reversed(patches):
                p.stop()

    def templates(self, *events):
        with app.connect() as c:
            cfg = wa.settings(c)
            for e in events:
                cfg['events'][e]['template'] = 'plantilla_ficticia_' + e
                cfg['events'][e]['lang'] = 'es'
            wa._store(c, cfg)
            c.commit()

    def consent(self, unit, decision='aceptado'):
        with app.connect() as c:
            cid = c.execute('SELECT client_id FROM license_units WHERE id=?', (unit,)).fetchone()[0]
            wa.record_consent(c, wa.number_for(PHONE), decision, 'presencial', app.reception_now(), client_id=cid)
            c.commit()
        return cid

    def options(self, **q):
        r = self.get('/api/licenses/whatsapp?' + '&'.join('%s=%s' % kv for kv in q.items()))
        self.assertEqual(r['status'], 200, r['body'])
        return r['body']

    def test_reminder_needs_consent_and_approved_template_then_sends_once(self):
        self.seed()
        unit = self.units[1]                       # vence en 12 días
        body = self.run_with_meta(lambda: self.options(licencia=unit))
        ev = {e['code']: e for e in body['events']}
        self.assertEqual(set(ev), {'licencia_activada', 'licencia_recordatorio', 'licencia_vencida'})
        self.assertFalse(ev['licencia_vencida']['available'])
        self.assertIn('autorización', ev['licencia_recordatorio']['reason'], 'sin consentimiento no se envía')
        self.consent(unit)
        ev = {e['code']: e for e in self.run_with_meta(lambda: self.options(licencia=unit))['events']}
        self.assertIn('plantilla aprobada', ev['licencia_recordatorio']['reason'], 'sin plantilla asignada no se envía (no se usa la general)')
        self.templates('licencia_recordatorio', 'licencia_activada')
        ev = {e['code']: e for e in self.run_with_meta(lambda: self.options(licencia=unit))['events']}
        self.assertTrue(ev['licencia_recordatorio']['available'], ev)
        self.assertIn('Microsoft 365 Personal ficticio', ev['licencia_recordatorio']['preview'])
        # Sin confirmación expresa no se envía.
        r = self.run_with_meta(lambda: self.post('/api/licenses/whatsapp', licencia=str(unit), event='licencia_recordatorio'))
        self.assertEqual(r['status'], 400)
        self.assertEqual(self.sent, [])
        r = self.run_with_meta(lambda: self.post('/api/licenses/whatsapp', licencia=str(unit), event='licencia_recordatorio', confirm=True))
        self.assertEqual(r['status'], 200, r['body'])
        self.assertEqual(r['body']['item']['status'], 'enviado')
        payload = self.sent[0]
        self.assertEqual(payload['template']['name'], 'plantilla_ficticia_licencia_recordatorio', 'plantilla elegida por el sistema, no por el operador')
        text = json.dumps(payload, ensure_ascii=False)
        self.assertNotIn('FICT-0001-LIC5', text, 'nunca la clave')
        # Duplicado: el mismo aviso del mismo vencimiento no se repite.
        again = self.run_with_meta(lambda: self.post('/api/licenses/whatsapp', licencia=str(unit), event='licencia_recordatorio', confirm=True))
        self.assertEqual(again['status'], 409)
        self.assertEqual(len(self.sent), 1)
        hist = self.run_with_meta(lambda: self.options(licencia=unit))
        self.assertEqual([i['event'] for i in hist['items']], ['licencia_recordatorio'])
        self.assertNotIn(wa.number_for(PHONE), json.dumps(hist), 'el número sale enmascarado')

    def test_refused_consent_blocks_and_nothing_is_granted(self):
        self.seed()
        unit = self.units[2]                       # vencida hace 4 días
        self.templates('licencia_vencida')
        self.consent(unit, 'rechazado')
        r = self.run_with_meta(lambda: self.post('/api/licenses/whatsapp', licencia=str(unit), event='licencia_vencida', confirm=True))
        self.assertEqual(r['status'], 409)
        self.assertIn('no recibir', r['body']['error'])
        self.assertEqual(self.sent, [])
        with app.connect() as c:
            self.assertEqual(c.execute("SELECT COUNT(*) FROM whatsapp_consents WHERE decision='aceptado'").fetchone()[0], 0)

    def test_event_must_match_current_data(self):
        self.seed()
        unit = self.units[1]
        self.templates('licencia_vencida')
        self.consent(unit)
        r = self.run_with_meta(lambda: self.post('/api/licenses/whatsapp', licencia=str(unit), event='licencia_vencida', confirm=True))
        self.assertEqual(r['status'], 409, 'no se avisa de un vencimiento que no ocurrió')
        r = self.run_with_meta(lambda: self.post('/api/licenses/whatsapp', licencia=str(unit), event='licencia_compra', confirm=True))
        self.assertEqual(r['status'], 400, 'un aviso de venta no aplica a una licencia')

    def test_sale_deposit_and_purchase_confirmation(self):
        self.seed()
        pid = self.made['ESET NOD32 Antivirus ficticio']['product_id']
        with app.connect() as c:
            client = c.execute("INSERT INTO clients(name,phone,email) VALUES ('Cliente ficticio Venta',?,'venta@example.invalid')", (PHONE,)).lastrowid
            wa.record_consent(c, wa.number_for(PHONE), 'aceptado', 'presencial', app.reception_now(), client_id=client)
            c.commit()
        made = self.post('/api/licenses/sales', client_id=str(client), items=[{'product_id': pid, 'quantity': 1}])
        self.assertEqual(made['status'], 201, made['body'])
        sale = made['body']['sale']
        self.templates('licencia_deposito', 'licencia_compra')
        ev = {e['code']: e for e in self.run_with_meta(lambda: self.options(venta=sale))['events']}
        self.assertTrue(ev['licencia_deposito']['available'], ev)
        self.assertIn('$30', ev['licencia_deposito']['preview'].replace(' ', ''))
        self.assertFalse(ev['licencia_compra']['available'], 'sin pago completo no se confirma la compra')
        r = self.run_with_meta(lambda: self.post('/api/licenses/whatsapp', venta=str(sale), event='licencia_deposito', confirm=True))
        self.assertEqual(r['status'], 200, r['body'])
        self.assertEqual(self.sent[0]['template']['name'], 'plantilla_ficticia_licencia_deposito')
        with app.connect() as c:
            row = c.execute("SELECT order_id,source,status FROM whatsapp_outbox WHERE event='licencia_deposito'").fetchone()
        self.assertEqual((row['order_id'], row['source'], row['status']), (None, 'lic-venta:%d' % sale, 'enviado'), 'venta sin orden técnica')

    def test_only_administration(self):
        self.seed()
        self.assertEqual(self.request('/api/licenses/whatsapp?licencia=%d' % self.units[1])['status'], 401)

    def test_events_listed_for_template_assignment(self):
        with app.connect() as c:
            data = wa.overview(c)
        codes = {e['code']: e for e in data['events']}
        for code in ('licencia_compra', 'licencia_deposito', 'licencia_entrega_venta', 'licencia_activada', 'licencia_recordatorio', 'licencia_vencida'):
            self.assertEqual(codes[code]['group'], 'licencia_venta')
            self.assertFalse(codes[code]['auto'], 'nunca automático')


if __name__ == '__main__':
    unittest.main()
