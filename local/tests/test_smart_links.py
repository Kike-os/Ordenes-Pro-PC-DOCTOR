"""Smart Link aliases with real WSGI routing and fictitious orders."""
from datetime import timedelta
import re
import struct
import unittest

import test_client_portal
import test_wsgi
import app
import mailing
import order_tracking
import smart_links


class SmartLinkTests(unittest.TestCase):
    Portal = test_client_portal.ClientPortalTests
    setUpClass = classmethod(Portal.setUpClass.__func__)
    setUp, tearDown, request, login, order_data = Portal.setUp, Portal.tearDown, Portal.request, Portal.login, Portal.order_data
    form, prepare, paid_order, configure = Portal.form, Portal.prepare, Portal.paid_order, Portal.configure
    setup_portal, post_form = Portal.setup_portal, Portal.post_form
    call_wsgi = test_wsgi.WSGITests.call_wsgi

    def test_descriptive_tracking_keeps_legacy_link_qr_and_revocation(self):
        _, _, _, order, token, _ = self.setup_portal()
        link = smart_links.path_for('seguimiento-reparacion', token)
        legacy = '/s/' + token
        for path in (link, legacy, smart_links.path_for('ticket-digital', token)):
            response = self.call_wsgi(path)
            self.assertTrue(response['status'].startswith('200'))
            self.assertEqual(response['headers']['Cache-Control'], 'no-store')
            self.assertIn('noindex', response['headers']['X-Robots-Tag'])
            meta = b'\n'.join(re.findall(rb'<meta property="og:[^>]+>', response['body']))
            self.assertIn(b'og:title', meta)
            self.assertIn(b'og:image', meta)
            self.assertNotIn(token.encode(), meta)
            self.assertNotIn(order['code'].encode(), meta)
        qr = self.call_wsgi(legacy + '/qr.svg')['body']
        self.assertEqual(qr, app.qr_image(order_tracking.legacy_url(token) + '#' + order['code'], 'svg'))
        self.assertTrue(self.call_wsgi(smart_links.path_for('seguimiento-reparacion', 'x' * 22))['status'].startswith('404'))
        with app.connect() as connection:
            order_tracking.revoke(connection, order['id'], self.uid, app.reception_now())
        for path in (link, legacy, legacy + '/qr.svg'):
            self.assertTrue(self.call_wsgi(path)['status'].startswith('404'))

    def test_descriptive_financial_routes_keep_cookie_and_document_ownership(self):
        _, _, _, _, token, payment = self.setup_portal()
        base = '/s/' + token + '/cuenta'
        account = self.call_wsgi(smart_links.path_for('estado-de-cuenta', token))
        self.assertTrue(account['status'].startswith('303'))
        self.assertEqual(account['headers']['Location'], base)
        identity = self.call_wsgi(base)
        self.assertIn(b'Estado de Cuenta', identity['body'])
        self.assertNotIn(b'$35,00', identity['body'])
        alias = smart_links.path_for('recibo-pago', token, payment)
        document = self.call_wsgi(alias)
        target = base + f'/recibo/{payment}.pdf'
        self.assertEqual(document['headers']['Location'], target)
        self.assertTrue(self.call_wsgi(target)['status'].startswith('403'))
        session = self.post_form(base, {'last4': '0017'})['cookie'].split(';')[0]
        self.assertTrue(self.call_wsgi(target, cookie=session)['body'].startswith(b'%PDF'))
        wrong = self.call_wsgi(smart_links.path_for('recibo-pago', token, payment + 999))
        self.assertTrue(self.call_wsgi(wrong['headers']['Location'], cookie=session)['status'].startswith('404'))

    def test_order_inventory_reports_recorded_status_without_tokens(self):
        cookie, _, _, order, _, _ = self.setup_portal()
        now = app.reception_now()
        before = (now - timedelta(days=1)).isoformat(timespec='seconds')
        after = (now + timedelta(days=1)).isoformat(timespec='seconds')
        with app.connect() as connection:
            connection.execute(
                'INSERT INTO client_authorizations(order_id,token_hash,status,recipient,'
                'created_at,expires_at,verified_at) VALUES (?,?,?,?,?,?,?)',
                (order['id'], 'huella-ficticia', 'pending', 'cliente-ficticio@example.invalid',
                 before, after, before))
        response = self.request(f"/api/orders/{order['id']}", cookie=cookie)
        records = response['body']['order']['smart_links']
        authorization = next(record for record in records if record['service'] == 'Autorización de Servicio Técnico')
        self.assertEqual(authorization, {
            'service': 'Autorización de Servicio Técnico', 'document': '', 'status': 'Activo',
            'created_at': before, 'expires_at': after, 'accessed': before,
            'slug': 'autorizacion', 'action': 'Revisar autorización',
        })
        self.assertTrue(any(record['service'] == 'Presupuesto de Servicio Técnico' for record in records))
        self.assertNotIn('huella-ficticia', str(records))
        self.assertNotIn('example.invalid', str(records))

    def test_preview_images_and_mail_fallback(self):
        for service in smart_links.SERVICES:
            with self.subTest(service=service):
                for slug in {service, smart_links.SHORT[service]}:
                    response = self.call_wsgi('/' + slug)
                    self.assertTrue(response['status'].startswith('200'))
                    self.assertIn(b'og:description', response['body'])
                image = self.call_wsgi(f'/static/link-previews/{service}.png')
                self.assertEqual(image['headers']['Content-Type'], 'image/png')
                self.assertEqual(struct.unpack('>II', image['body'][16:24]), (1200, 630))
        link = smart_links.url('presupuesto', 'x' * 43)
        markup = mailing.html(link, 'Presupuesto ficticio')
        self.assertIn(f'href="{link}"', markup)
        self.assertIn('>Revisar presupuesto</a>', markup)
        self.assertIn(f'>{link}</p>', markup)
        self.assertFalse(smart_links.action_label(link.replace('https://', 'http://')))
        self.assertFalse(smart_links.action_label('https://externo.invalid/presupuesto/' + 'x' * 43))
        with self.assertRaises(ValueError):
            smart_links.path_for('seguimiento-reparacion', '../' + 'x' * 22)
