"""Smart Link Center 4.0 y ADI Smart Link Intelligence 4.0. Base temporal, datos ficticios y Meta sin conexión."""
from http.server import ThreadingHTTPServer
import os
import re
from threading import Thread
import unittest
from unittest.mock import patch
from uuid import uuid4

import app
import order_tracking
import smart_link_intelligence as intelligence
import test_app
import whatsapp_business as wa

try:
    from playwright.sync_api import sync_playwright, expect
except ImportError:
    sync_playwright = None


class Base(unittest.TestCase):
    setUpClass = classmethod(test_app.SecurityTests.setUpClass.__func__)
    setUp, tearDown = test_app.SecurityTests.setUp, test_app.SecurityTests.tearDown
    request, login, order_data = test_app.SecurityTests.request, test_app.SecurityTests.login, test_app.SecurityTests.order_data

    def prepare(self):
        self.cookie, self.csrf = self.login()
        self.oid = self.request('/api/orders', self.order_data({'request_key': str(uuid4()), 'email': 'cliente@example.invalid', 'serial': 'SERIE-PRIVADA-9'}),
                                cookie=self.cookie, csrf=self.csrf)['body']['id']
        self.token = self.request('/api/orders/%d' % self.oid, cookie=self.cookie)['body']['order']['tracking']['url'].rsplit('/', 1)[1]

    def report(self):
        answer = self.request('/api/orders/%d/smart-link' % self.oid, cookie=self.cookie)
        self.assertEqual(answer['status'], 200, answer)
        return answer['body']


class SmartLinkIntelligenceTests(Base):
    def test_active_link_is_confirmed_without_tokens(self):
        self.prepare()
        data = self.report()
        self.assertEqual((data['state'], data['issues'], data['protected']), ('activo', [], True))
        self.assertTrue(all(value is True for value in data['checks'].values()))
        self.assertNotIn(self.token, str(data))
        self.assertNotIn('0100000017', str(data))
        self.assertEqual(data['links'][0]['status'], 'Activo')

    def test_changes_keep_history_and_never_confirm_a_disabled_link(self):
        self.prepare()
        post = lambda action: self.request('/api/orders/%d/tracking' % self.oid, {'action': action}, cookie=self.cookie, csrf=self.csrf)
        self.assertEqual(post('create')['status'], 200)
        self.assertEqual([link['status'] for link in self.report()['links'] if link['service'].startswith('Seguimiento')], ['Activo', 'Desactivado'])
        self.assertEqual(post('revoke')['status'], 200)
        data = self.report()
        self.assertEqual((data['state'], data['protected']), ('desactivado', False))
        self.assertTrue(all(value is None for value in data['checks'].values()))
        self.assertEqual({event['label'] for event in data['events']} & {'Enlace de seguimiento generado', 'Enlace de seguimiento desactivado'},
                         {'Enlace de seguimiento generado', 'Enlace de seguimiento desactivado'})
        self.assertEqual(self.request('/s/' + self.token)['status'], 404)

    def test_exposure_and_duplicates_are_detected_and_alerted_once(self):
        self.prepare()
        with app.connect() as c:
            c.execute("INSERT INTO order_tracking_links(order_id,token,created_at) VALUES (?,?,?)", (self.oid, 'B' * 22, '2026-01-01T00:00:00-05:00'))
        with patch.object(order_tracking, 'public_page', return_value='<p>Cliente ficticio</p>'):
            data = self.report()
            self.report()
        self.assertEqual({item['key'] for item in data['issues']}, {'single', 'private'})
        self.assertFalse(data['protected'])
        with app.connect() as c:
            alerts = c.execute("SELECT alert_type,severity FROM privacy_security_alerts").fetchall()
            self.assertEqual([tuple(row) for row in alerts], [('smart_link_exposure', 'high')])
            self.assertEqual(c.execute("SELECT COUNT(*) FROM audit WHERE action='smart_link_issue'").fetchone()[0], 1)

    def test_exposure_names_the_data_type_and_place_without_the_value(self):
        self.prepare()
        got = self.request('/api/orders/%d/followups' % self.oid, {'kind': 'diagnostico', 'client_message': 'Hola Cliente ficticio, tu equipo está en revisión.',
                                                                    'client_visible': '1'}, cookie=self.cookie, csrf=self.csrf)
        self.assertEqual(got['status'], 201, got['body'])
        data = self.report()
        issue = next(item for item in data['issues'] if item['key'] == 'private')
        self.assertIn('el nombre del cliente en un seguimiento visible para el cliente', issue['text'])
        self.assertNotIn('Cliente ficticio', issue['text'])
        self.assertNotIn('SERIE-PRIVADA-9', str(data))
        with app.connect() as c:
            detail = c.execute("SELECT detail FROM privacy_security_alerts WHERE alert_type='smart_link_exposure'").fetchone()[0]
        self.assertIn('el nombre del cliente', detail)
        self.assertNotIn('Cliente ficticio', detail)

    def test_check_failure_is_never_shown_as_protected(self):
        self.prepare()
        with patch.object(intelligence, '_qr_ok', side_effect=RuntimeError('fallo ficticio')):
            data = self.report()
        self.assertEqual([item['key'] for item in data['issues']], ['qr'])
        self.assertFalse(data['protected'])

    def test_staff_only_and_no_meta_calls(self):
        self.prepare()
        with patch.object(wa, 'call', side_effect=AssertionError('no debe consultar Meta')):
            self.report()
        self.assertEqual(self.request('/api/orders/%d/smart-link' % self.oid)['status'], 401)
        self.assertEqual(self.request('/api/orders/999999/smart-link', cookie=self.cookie)['status'], 404)
        with app.connect() as c:
            c.execute("UPDATE users SET role='tecnico' WHERE id=?", (self.uid,))
        self.assertEqual(self.request('/api/orders/%d/smart-link' % self.oid, cookie=self.cookie)['status'], 200)


@unittest.skipUnless(sync_playwright, 'Playwright no está instalado')
class SmartLinkCenterUiTests(Base):
    def test_panel_matches_the_compact_specification(self):
        self.prepare()
        server = ThreadingHTTPServer(('127.0.0.1', 0), app.Handler)
        Thread(target=server.serve_forever, daemon=True).start()
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)
        base = f'http://127.0.0.1:{server.server_port}'
        app.os.environ['APP_URL'] = base  # setUp restaura el entorno
        shots = os.getenv('SLC_CAPTURE_DIR')
        with sync_playwright() as playwright:
            browser = playwright.chromium.launch()
            for width, height in ((1536, 960), (1280, 900), (768, 1024), (390, 844), (320, 640)):
                with self.subTest(width=width):
                    context = browser.new_context(viewport={'width': width, 'height': height}, permissions=['clipboard-read', 'clipboard-write'])
                    name, value = self.cookie.split('=', 1)
                    context.add_cookies([{'name': name, 'value': value, 'url': base}])
                    page = context.new_page()
                    errors = []
                    page.on('pageerror', lambda error: errors.append(str(error)))
                    page.goto(f'{base}/#orders?id={self.oid}')
                    card = page.locator('.ex-card[data-key=tracking]')
                    head = card.locator('.ex-head')
                    expect(head).to_contain_text('Smart Link Center 4.0')
                    expect(head).to_contain_text('Gestión inteligente de enlaces')
                    expect(head).to_contain_text('Activo')
                    closed = card.bounding_box()['height']
                    self.assertTrue(56 <= closed <= 64, closed)
                    head.focus()
                    page.keyboard.press('Enter')
                    expect(head).to_have_attribute('aria-expanded', 'true')
                    expect(card.locator('.slc4-guard')).to_have_text('Enlace protegido · Datos personales ocultos')
                    expect(card.locator('.slc4-qr')).to_have_attribute('data-state', 'ready')
                    page.wait_for_timeout(350)
                    card.scroll_into_view_if_needed()
                    opened = card.bounding_box()['height']
                    if shots:
                        card.screenshot(path=os.path.join(shots, f'slc4-{width}.png'))
                    self.assertLessEqual(opened, 380 if width >= 1280 else 440, opened)
                    self.assertEqual(card.locator('.slc4-actions > *').all_inner_texts(),
                                     ['Ver seguimiento', 'Copiar enlace', 'WhatsApp Business', 'Estado de cuenta'])
                    sizes = card.locator('.slc4-actions > *').evaluate_all('n=>n.map(x=>[x.offsetHeight,x.scrollWidth-x.clientWidth,x.querySelector("svg").getBoundingClientRect().width])')
                    for size in sizes:
                        self.assertTrue(32 <= size[0] <= 34, size)
                        self.assertLessEqual(size[1], 0)
                        self.assertTrue(14 <= size[2] <= 16, size)
                    self.assertTrue(76 <= card.locator('.slc4-qr img').bounding_box()['width'] <= 96)
                    self.assertLessEqual(card.evaluate('n=>n.scrollWidth-n.clientWidth'), 0)
                    self.assertEqual(card.locator('a[href^="https://wa.me"], a[href^="mailto:"]').count(), 0)
                    self.assertNotIn(self.token, card.inner_text())
                    self.assertRegex(card.get_by_role('link', name='Ver seguimiento').get_attribute('href'), r'^/seguimiento/')
                    self.assertRegex(card.get_by_role('link', name='Estado de cuenta').get_attribute('href'), r'^/cuenta/')
                    card.get_by_role('button', name='Copiar enlace').click()
                    expect(card.get_by_role('button', name='Copiado')).to_be_visible()
                    self.assertIn(self.token, page.evaluate('navigator.clipboard.readText()'))
                    # Las funciones administrativas solo están en el historial, plegado por defecto.
                    toggle = card.get_by_role('button', name=re.compile('^Historial y otros enlaces'))
                    expect(toggle).to_have_attribute('aria-expanded', 'false')
                    self.assertTrue(card.locator('.slc4-fold').evaluate('n=>n.inert && n.offsetHeight===0'))
                    expect(card.locator('.slc4-count')).to_have_text('1')
                    toggle.click()
                    page.wait_for_timeout(300)
                    expect(card.get_by_role('button', name='Generar nuevo')).to_be_visible()
                    expect(card.get_by_role('heading', name='Envíos por WhatsApp Business')).to_be_visible()
                    self.assertLessEqual(card.evaluate('n=>n.scrollWidth-n.clientWidth'), 0)
                    if shots:
                        card.screenshot(path=os.path.join(shots, f'slc4-historial-{width}.png'))
                    # Cancelar la confirmación no cambia el enlace.
                    card.get_by_role('button', name='Desactivar enlace').click()
                    page.get_by_role('button', name='Cancelar').last.click()
                    self.assertEqual(self.request('/s/' + self.token)['status'], 200)
                    card.get_by_role('button', name='Ampliar QR').click()
                    expect(page.locator('dialog.ex-qr-dialog img')).to_be_visible()
                    page.keyboard.press('Escape')
                    self.assertEqual(errors, [])
                    context.close()
            context = browser.new_context(viewport={'width': 1280, 'height': 900}, reduced_motion='reduce')
            name, value = self.cookie.split('=', 1)
            context.add_cookies([{'name': name, 'value': value, 'url': base}])
            page = context.new_page()
            page.goto(f'{base}/#orders?id={self.oid}')
            card = page.locator('.ex-card[data-key=tracking]')
            card.locator('.ex-head').click()
            self.assertEqual(card.locator('.slc4-fold').evaluate('n=>getComputedStyle(n).transitionDuration'), '0s')
            card.get_by_role('button', name=re.compile('^Historial')).click()
            card.get_by_role('button', name='Desactivar enlace').click()
            page.get_by_role('button', name='Desactivar enlace').last.click()
            expect(card.locator('.ex-head')).to_contain_text('Desactivado')
            expect(card.locator('.slc4-actions')).to_be_hidden()
            expect(card.locator('.slc4-guard')).to_be_hidden()
            self.assertEqual(self.request('/s/' + self.token)['status'], 404)
            # WhatsApp Business con respuesta simulada: nada sale sin confirmar y el segundo envío queda bloqueado.
            with app.connect() as c:
                order_tracking.create(c, self.oid, self.uid, app.reception_now())
            sent = []
            info = {'module': 'orden', 'module_label': 'Orden de reparación', 'title': 'OR-1', 'client': 'Cliente ficticio', 'recipient': '+593990000000', 'reason': '', 'template_state': 'verificado', 'template_detail': '',
                    'consent': {'state': 'autorizado', 'label': 'Autorizado', 'text': 'Registrada', 'ok': True}, 'register': None, 'recommended': 'seguimiento', 'history': [],
                    'kinds': [{'kind': 'seguimiento', 'label': 'Seguimiento de reparación', 'applies': True, 'blocked': '', 'available': True, 'can_send': True, 'mark': 'marca', 'delivery': None,
                               'preview': {'header': 'SEGUIMIENTO', 'body': 'Hola Cliente ficticio', 'footer': '', 'buttons': ['Ver seguimiento']}}]}

            def meta(route):
                body = route.request.post_data_json
                if body['action'] == 'send':
                    sent.append(body)
                    info['kinds'][0].update(can_send=False, blocked='Este enlace ya se envió.')
                    route.fulfill(json={'ok': True, 'delivery': {'status': 'enviado', 'label': 'Enviado', 'detail': 'Simulado', 'retry': False}})
                else:
                    route.fulfill(json=info if body['action'] == 'preview' else {'history': []})
            page.route('**/api/whatsapp/center', meta)
            page.reload()
            card = page.locator('.ex-card[data-key=tracking]')
            card.locator('.ex-head').click()
            pages = len(context.pages)
            card.get_by_role('button', name='WhatsApp Business').click()
            dialog = page.locator('dialog.wac-dialog')
            expect(dialog).to_contain_text('Hola Cliente ficticio')
            send = dialog.get_by_role('button', name='Enviar por WhatsApp')
            send.click()
            page.get_by_role('button', name='Cancelar').last.click()
            self.assertEqual(sent, [])
            send.click()
            page.get_by_role('button', name='Enviar mensaje').click()
            expect(dialog.locator('.wac-status')).to_contain_text('Enviado')
            expect(send).to_be_disabled()
            self.assertEqual([(item['recipient'], item['kind'], item['mark']) for item in sent], [('+593990000000', 'seguimiento', 'marca')])
            self.assertEqual(len(context.pages), pages)  # sin ventanas externas
            browser.close()


del Base

if __name__ == '__main__':
    unittest.main()
