"""Customer Repair Experience 7.0: estados reales, línea de tiempo, ADI, batería por tipo de equipo, finanzas protegidas y privacidad.
Datos ficticios y base temporal; nada se envía."""
import unittest

import app
import client_portal
import cre7
import customer_device
import order_battery
import order_followups
import order_tracking
import repair_status
from cre7_fixture import Fixture
from reception import DEVICE_TYPES
import test_client_portal


class Cre7Tests(Fixture, unittest.TestCase):
    get = test_client_portal.ClientPortalTests.get

    def public(self):
        return self.get('/s/' + self.token)['body']

    def verified(self):
        return self.get('/s/%s/cuenta/seguimiento' % self.token, client_portal.COOKIE + '=' + self.session)

    def ficha(self):
        return self.get('/s/%s/cuenta/ficha' % self.token, client_portal.COOKIE + '=' + self.session)

    def test_rail_shows_only_real_states(self):
        history = [{'code': 'pendiente', 'at': '2026-12-01T08:00:00-05:00'}, {'code': 'diagnostico', 'at': '2026-12-01T09:00:00-05:00'}, {'code': 'presupuesto', 'at': '2026-12-01T10:00:00-05:00'}]
        states = {s['code']: s['state'] for s in cre7.rail('presupuesto', history)}
        self.assertEqual(states, {'espera': 'done', 'procesando': 'done', 'respuesta': 'none', 'presupuesto': 'current', 'entrega': 'none', 'listo': 'pending', 'entregado': 'pending', 'revision': 'none'})
        done = {s['code']: s['state'] for s in cre7.rail('entregado', history + [{'code': 'entregado', 'at': '2026-12-02T10:00:00-05:00'}])}
        self.assertEqual((done['listo'], done['entregado']), ('none', 'current'), 'lo que no se registró no se da por hecho')
        with app.connect() as c:
            codes = {row[0] for row in c.execute('SELECT code FROM statuses')}
        self.assertEqual({code for step in cre7.RAIL for code in step[3]}, codes, 'todos los estados del sistema tienen su etapa')
        for code in codes:
            html = cre7.rail_html(code, 'Etiqueta', [], lambda v: v)
            self.assertEqual(html.count('aria-current="step"'), 1, code)
            self.assertNotIn('%', html)
        self.assertNotIn('Revisión por fallas', cre7.rail_html('reparacion', 'x', [], lambda v: v))
        self.assertIn('Revisión por fallas nuevamente', cre7.rail_html('revision_recurrente', 'x', [], lambda v: v))

    def test_timeline_is_newest_first_and_expandable(self):
        self.prepare()
        with app.connect() as c:
            data = order_tracking.lookup(c, self.token)
        entries = cre7.timeline(data['state'], data['updates'])
        moments = [cre7.moment(item['at']) for item in entries]
        self.assertTrue(all(moments))
        self.assertEqual(moments, sorted(moments, reverse=True))
        self.assertEqual([item['label'] for item in entries if item['active']], ['Pruebas técnicas y control de calidad'])
        page = self.public()
        self.assertIn('Ver historial completo', page)
        self.assertEqual(page.count('class="c7-event"'), len(entries))

    def test_public_page_never_shows_protected_or_internal_data(self):
        self.prepare()
        page = self.public()
        for secret in ('$80,00', '$30,00', '$50,00', '0100000017', 'NOTA INTERNA SECRETA', 'Core i5 ficticio', 'data-cdi-battery', 'Resumen financiero', 'Recibo REC', 'cliente@example.invalid'):
            self.assertNotIn(secret, page, secret)
        self.assertIn('Seguimiento de Servicio Técnico', page)
        self.assertIn('/static/logo-original.png', page)
        self.assertIn('noindex,nofollow', page)

    def test_verified_page_shows_finance_documents_and_report(self):
        self.prepare()
        got = self.verified()
        self.assertEqual(got['status'], 200)
        page = got['body']
        for text in ('Resumen financiero', 'Presupuesto aprobado', '$80,00', '$30,00', '$50,00', 'Pago parcial', 'Documentos disponibles', 'Core i5 ficticio', 'Battery Health Premium 7.0',
                     'Procedimientos realizados', 'Repuestos en gestión', 'Resultados de pruebas', 'Recomendaciones', 'Usar una base ventilada.'):
            self.assertIn(text, page, text)
        self.assertNotIn('NOTA INTERNA SECRETA', page)
        self.assertIn('data-cdi-battery="85"', page)
        self.assertIn('Desgaste 15 %', page)
        ficha = self.ficha()['body']
        self.assertIn('Resumen financiero', ficha['side'])
        self.assertIn('Informe técnico', ficha['html'])
        self.assertEqual(self.get('/s/%s/cuenta/ficha' % self.token)['status'], 403)
        with app.connect() as c:
            client_portal.save_settings(c, {'balance': False, 'receipts': False})
        self.assertNotIn('Resumen financiero', self.ficha()['body']['side'])
        self.assertNotIn('$80,00', self.verified()['body'])
        with app.connect() as c:
            order_tracking.revoke(c, self.oid, self.user['id'], self.now)
        self.assertEqual(self.verified()['status'], 404)

    def test_replaced_components_need_a_registered_installation(self):
        self.prepare()
        page = self.verified()['body']
        self.assertNotIn('Componentes reemplazados', page, 'pedir un repuesto no es reemplazarlo')
        self.assertNotIn('Fallas identificadas', page)
        order_followups.create(self.c, self.oid, {'kind': 'novedad', 'internal_note': 'x', 'client_message': 'El equipo avanza con normalidad.', 'client_visible': '1'}, self.user, self.now)
        self.c.execute("UPDATE order_part_requests SET stage='instalado' WHERE order_id=?", (self.oid,))
        self.c.commit()
        page = self.verified()['body']
        self.assertIn('<h3>Componentes reemplazados</h3>', page)
        self.assertIn('<h3>Novedades informadas</h3>', page)
        self.c.execute("UPDATE order_part_requests SET situation='cancelado' WHERE order_id=?", (self.oid,))
        self.c.commit()
        self.assertNotIn('Componentes reemplazados', self.verified()['body'])

    def test_payment_from_the_verified_portal(self):
        import banking
        import payment_delivery as pd
        import quotes
        self.prepare()
        page = self.verified()['body']
        self.assertNotIn('/cuenta/pago/', page, 'sin condiciones de pago no hay acceso')
        account = banking.save(self.c, {'bank': 'Banco Pichincha', 'account_type': 'ahorros', 'number': '2200000001', 'holder': 'Empresa Ficticia', 'holder_id': '0100000017'}, self.user, self.now)
        qid = quotes.create(self.c, self.oid, self.user, self.now, independent=True)
        quotes.save(self.c, quotes.get(self.c, qid), {'items': [{'description': 'Repuesto', 'category': 'repuesto', 'quantity': 1, 'unit_cents': 10000, 'taxed': False}], 'notes': '', 'valid_until': ''}, self.user, self.now)
        pd.save_terms(self.c, 'presupuesto', qid, {'mode': 'total', 'accounts': str(account)}, self.user, self.now)
        quotes.send(self.c, quotes.get(self.c, qid), 'cliente@example.invalid', self.user, self.now)
        quotes.decide(self.c, quotes.get(self.c, qid), {i['id']: 'aprobado' for i in quotes.items_of(self.c, qid)}, self.now)
        self.c.commit()
        path = '/s/%s/cuenta/pago/%d' % (self.token, qid)
        cookie = client_portal.COOKIE + '=' + self.session
        self.assertIn(path, self.verified()['body'])
        self.assertNotIn(path, self.public())
        denied = self.get(path)
        self.assertEqual(denied['status'], 403)
        self.assertNotIn('2200000001', denied['body'])
        self.assertIn('2200000001', self.get(path, cookie)['body'])
        self.assertEqual(self.get('/s/%s/cuenta/pago/999999' % self.token, cookie)['status'], 404)
        fields = {'amount': '70,00', 'paid_on': self.now.date().isoformat(), 'account': str(account), 'reference': 'REF-CRE7'}
        self.assertEqual(self.post_proof(path, fields)['status'], 403)
        first = self.post_proof(path, fields, cookie)
        self.assertEqual(first['status'], 200, first['body'])
        self.assertIn('Comprobante recibido', first['body'])
        again = self.post_proof(path, dict(fields, reference='REF-OTRA'), cookie)
        self.assertIn('no se duplicó', again['body'])
        self.assertEqual(self.c.execute('SELECT COUNT(*) FROM payment_proofs WHERE quote_id=?', (qid,)).fetchone()[0], 1)
        self.assertEqual(self.c.execute("SELECT COUNT(*) FROM order_payments WHERE order_id=? AND method='transferencia'", (self.oid,)).fetchone()[0], 0, 'recibir no acredita')
        self.assertIn('No se recibió el comprobante', self.post_proof(path, fields, cookie, content=b'')['body'])
        first_token, mine = self.token, self.session
        self.prepare('portatil', rich=False, battery=None)   # otra orden
        self.assertEqual(self.get('/s/%s/cuenta/pago/%d' % (self.token, qid), client_portal.COOKIE + '=' + self.session)['status'], 404, 'un presupuesto ajeno no se abre')
        self.assertEqual(self.get('/s/%s/cuenta/pago/%d' % (self.token, qid), client_portal.COOKIE + '=' + mine)['status'], 403)
        with app.connect() as c:
            client_portal.save_settings(c, {'balance': False})
        self.assertEqual(self.get('/s/%s/cuenta/pago/%d' % (first_token, qid), cookie)['status'], 503)

    def post_proof(self, path, fields, cookie='', content=b'\x89PNG\r\n\x1a\n' + b'comprobante ficticio ' * 10):
        import io
        from email.message import Message
        mark = 'frontera-ficticia'
        body = b''.join(('--%s\r\nContent-Disposition: form-data; name="%s"\r\n\r\n%s\r\n' % (mark, k, v)).encode() for k, v in fields.items())
        body += ('--%s\r\nContent-Disposition: form-data; name="file"; filename="r.png"\r\nContent-Type: image/png\r\n\r\n' % mark).encode() + content + ('\r\n--%s--\r\n' % mark).encode()
        h = object.__new__(app.Handler)
        h.path, h.client_address, h.headers = path, ('127.0.0.1', 5555), Message()
        h.headers['Content-Type'] = 'multipart/form-data; boundary=' + mark
        h.headers['Content-Length'] = str(len(body))
        if cookie:
            h.headers['Cookie'] = cookie
        h.rfile, out = io.BytesIO(body), {}
        h.reply = lambda status, content, *a, **k: out.update(status=status, body=content if isinstance(content, str) else str(content))
        h.do_POST()
        return out

    def test_public_page_only_announces_the_protected_battery(self):
        self.prepare('notebook', battery='85', rich=False)
        page = self.public()
        self.assertIn('Disponible al verificar tu identidad', page)
        self.assertNotIn('85 %', page)
        self.assertNotIn('data-cdi-battery', page)
        self.assertNotIn('Disponible al verificar tu identidad', self.verified()['body'])
        self.prepare('impresora', battery=None, rich=False)
        self.assertNotIn('Salud de batería', self.public())

    def test_verifying_from_tracking_goes_straight_to_the_verified_tracking(self):
        self.prepare('notebook', battery='85', rich=False)
        public = self.public()
        self.assertIn('/%s?ir=seguimiento' % self.token, public)
        self.assertIn('Ver mi seguimiento completo', public)
        import smart_links
        short = self.get(smart_links.path_for('estado-de-cuenta', self.token) + '?ir=seguimiento')
        self.assertEqual(short['status'], 303)
        form = self.get('/s/%s/cuenta?ir=seguimiento' % self.token)['body']
        self.assertIn('name="ir" value="seguimiento"', form)
        last4 = str(app.order_document(self.c, self.oid)['identification'])[-4:]
        post = test_client_portal.ClientPortalTests.post_form
        wrong = post(self, '/s/%s/cuenta' % self.token, {'last4': '9999' if last4 != '9999' else '1111', 'ir': 'seguimiento'})
        self.assertEqual(wrong['status'], 400)
        self.assertIsNone(wrong['cookie'])
        good = post(self, '/s/%s/cuenta' % self.token, {'last4': last4, 'ir': 'seguimiento'})
        self.assertEqual((good['status'], good['body']), (303, b''))
        self.assertIn('HttpOnly', good['cookie'])
        self.assertIn('Path=/s/%s/cuenta;' % self.token, good['cookie'])
        session = good['cookie'].split(';')[0]
        page = self.get('/s/%s/cuenta/seguimiento' % self.token, session)['body']
        self.assertIn('data-cdi-battery="85"', page)
        again = self.get('/s/%s/cuenta?ir=seguimiento' % self.token, session)
        self.assertEqual(again['status'], 303)
        account = self.get('/s/%s/cuenta' % self.token, session)['body']
        self.assertIn('Salud de batería: 85 %', account)
        plain = post(self, '/s/%s/cuenta' % self.token, {'last4': last4})
        self.assertEqual(plain['status'], 200, 'sin «ir» se mantiene la página de cuenta')
        self.assertIn('Saldo de la orden', plain['body'])

    def test_old_evaluations_show_health_without_touching_records(self):
        self.prepare('portatil', battery='72', rich=False, share=())   # evaluación anterior: sin «Salud y desgaste» compartida
        before = self.c.execute('SELECT COUNT(*) FROM order_battery_revisions').fetchone()[0]
        page = self.verified()['body']
        self.assertIn('data-cdi-battery="72"', page)
        self.assertIn('Desgaste 28 %', page)
        self.assertEqual(self.c.execute('SELECT COUNT(*) FROM order_battery_revisions').fetchone()[0], before, 'no se modifica ningún registro')
        hidden = self.request('/api/orders/%d/battery' % self.oid, cookie=self.cookie)['body']['battery']
        r = self.request('/api/orders/%d/battery' % self.oid, {'revision': str(hidden['id']), 'status': 'evaluada', 'percent': '72', 'advanced': {'share': ['hide_health']}}, cookie=self.cookie, csrf=self.csrf)
        self.assertEqual(r['status'], 200, r['body'])
        page = self.verified()['body']
        self.assertNotIn('data-cdi-battery="72"', page, 'el personal puede ocultarla en esa evaluación')
        with app.connect() as c:
            client_portal.save_settings(c, {'cdi_health': False, 'cdi_wear': False})
        self.prepare('portatil', battery='64', rich=False, share=())
        with app.connect() as c:
            client_portal.save_settings(c, {'cdi_health': False, 'cdi_wear': False})
        self.assertNotIn('data-cdi-battery="64"', self.verified()['body'], 'el permiso general del portal sigue mandando')
        self.assertNotIn('64 %', self.public())

    def test_battery_by_device_type(self):
        self.assertEqual(order_battery.TYPES, {'portatil', 'notebook', 'gaming'})
        for kind in ('portatil', 'notebook', 'gaming'):
            with self.subTest(kind):
                self.prepare(kind, battery=None, rich=False)
                page = self.verified()['body']
                self.assertIn('Diagnóstico pendiente', page)
                self.assertIn('data-cdi-battery=""', page)
                self.assertNotRegex(page, r'data-cdi-battery="[0-9]')
        for kind in ('escritorio', 'impresora', 'consola', 'monitor', 'celular'):
            with self.subTest(kind):
                self.prepare(kind, battery=None, rich=False)
                self.assertNotIn('data-cdi-battery=', self.verified()['body'])
        for percent, tone in (('85', 'data-cdi-battery="85"'), ('0', 'data-cdi-battery="0"'), ('57,5', 'data-cdi-battery="57.5"')):
            with self.subTest(percent):
                self.prepare('notebook', battery=percent, rich=False)
                self.assertIn(tone, self.verified()['body'])

    def test_old_orders_keep_working(self):
        self.prepare('portatil', rich=False, battery=None)
        self.c.execute("UPDATE devices SET kind='',category='portatil' WHERE id=(SELECT device_id FROM orders WHERE id=?)", (self.oid,))
        self.c.execute("DELETE FROM system_state WHERE key=?", ('customer_device:%d' % self.oid,))
        self.c.execute("UPDATE orders SET received_at='' WHERE id=?", (self.oid,))
        self.c.commit()
        self.assertIn('Seguimiento de Servicio Técnico', self.public())
        page = self.verified()
        self.assertEqual(page['status'], 200)
        self.assertIn('Diagnóstico pendiente', page['body'])

    def test_fields_follow_the_device_type(self):
        self.assertEqual(list(customer_device.fields_for('portatil')), ['processor', 'memory', 'storage', 'system', 'graphics'])
        self.assertEqual(list(customer_device.fields_for('impresora')), ['printing', 'connectivity'])
        self.assertTrue(set(customer_device.FIELDS) <= set(DEVICE_TYPES))
        self.prepare('impresora', battery=None, rich=False)
        customer_device.save(self.c, self.oid, {'processor': 'NO CORRESPONDE', 'printing': 'Inyección ficticia', 'accessories_approved': False})
        self.c.execute("UPDATE orders SET accessories='Cable de poder' WHERE id=?", (self.oid,))
        self.c.commit()
        page = self.verified()['body']
        self.assertIn('Inyección ficticia', page)
        self.assertNotIn('NO CORRESPONDE', page)
        self.assertNotIn('Cable de poder', page)
        customer_device.save(self.c, self.oid, {'accessories_approved': True})
        self.c.commit()
        self.assertIn('Cable de poder', self.verified()['body'])
        labels = self.request('/api/orders/%d/customer-device' % self.oid, cookie=self.cookie)['body']['labels']
        self.assertEqual(list(labels), ['printing', 'connectivity'])

    def test_adi_reports_only_registered_facts(self):
        self.prepare('portatil', rich=False, battery=None)
        with app.connect() as c:
            data = order_tracking.lookup(c, self.token)
        facts = [text for _, text in cre7.advice(data)]
        self.assertEqual(facts, ['El diagnóstico técnico todavía no está completo.'])
        repair_status.change(self.c, self.oid, 'esperando_cliente', self.now, self.user['id'], 'Cambio ficticio de prueba.')
        self.c.commit()
        with app.connect() as c:
            data = order_tracking.lookup(c, self.token)
        self.assertIn(('accion', 'Comuníquese con nosotros para continuar con el servicio.'), cre7.advice(data))
        html = cre7.adi_html(data, lambda v: v)
        self.assertNotRegex(html, r'\$|\d+ %')

    def test_parts_only_when_needed_and_hidden_updates_stay_internal(self):
        self.prepare('portatil', rich=False, battery=None)
        self.assertNotIn('Seguimiento de repuestos</h2>', self.public())
        order_followups.create(self.c, self.oid, {'kind': 'diagnostico', 'internal_note': 'SOLO TALLER', 'client_message': 'MENSAJE NO PUBLICADO', 'client_visible': '0'}, self.user, self.now)
        self.c.commit()
        for page in (self.public(), self.verified()['body']):
            self.assertNotIn('SOLO TALLER', page)
            self.assertNotIn('MENSAJE NO PUBLICADO', page)

    def test_unknown_links_are_generic(self):
        self.prepare(rich=False)
        bad = self.get('/s/' + 'A' * 22)
        self.assertEqual(bad['status'], 404)
        self.assertNotIn('PCD-', bad['body'])


if __name__ == '__main__':
    unittest.main()
