"""ADI Assistant Premium 6.0 · fase 3: Conversation Center (modos, tarjetas reales, tamaños, historial y teclado). Base temporal y Chromium."""
import json
from http.server import ThreadingHTTPServer
from pathlib import Path
from threading import Thread
import unittest

import app
import adi_modes
import test_app
try:
    from playwright.sync_api import sync_playwright, expect
except ImportError:
    sync_playwright = None


class ModesTests(unittest.TestCase):
    def test_normalize_and_instruction(self):
        self.assertEqual(adi_modes.normalize('BUSINESS'), 'business')
        self.assertEqual(adi_modes.normalize('root; drop'), 'personal')
        self.assertEqual(adi_modes.normalize(None), 'personal')
        for key in adi_modes.MODES:
            text = adi_modes.instruction(key)
            self.assertIn('misma identidad de ADI', text)
            self.assertNotIn('modifica', text.lower().replace('no modifica', ''))

    def test_cards_use_only_given_rows(self):
        card = adi_modes.alert_card({'total': 1, 'avisos': [{'texto': 'ORD-1 · atrasada 3 días', 'gravedad': 'alta', 'enlace': '#orders?id=1'}]})
        self.assertEqual(card['total'], 1)
        self.assertEqual(card['items'][0]['title'], 'ORD-1')
        self.assertEqual(card['items'][0]['tone'], 'danger')
        self.assertEqual(adi_modes.alert_card({'total': 0, 'avisos': []})['items'], [])


class ServerTests(unittest.TestCase):
    setUpClass = classmethod(test_app.SecurityTests.setUpClass.__func__)
    setUp, tearDown = test_app.SecurityTests.setUp, test_app.SecurityTests.tearDown
    request, login = test_app.SecurityTests.request, test_app.SecurityTests.login

    def test_mode_is_validated_and_returned(self):
        cookie, csrf = self.login()
        for sent, expected in (('business', 'business'), ('hacker', 'personal')):
            r = self.request('/api/adi/admin', {'message': '¿Qué trabajos están atrasados o pendientes?', 'mode': sent}, cookie=cookie, csrf=csrf)
            self.assertEqual(r['status'], 200, r)
            self.assertEqual(r['body']['mode'], expected)
            self.assertIsInstance(r['body']['cards'], list)


FAKE = {'answer': 'Hay 5 trabajos que requieren atención.', 'links': [], 'conversation': {'id': 1}, 'created_at': '2026-12-23T10:00:00-05:00', 'mode': 'business',
        'cards': [{'kind': 'alerts', 'title': 'Trabajos que requieren atención', 'total': 5, 'href': '#orders?active=1',
                   'items': [{'title': 'ORD-%d' % i, 'subtitle': 'Cliente ficticio %d' % i, 'meta': 'Laptop · Diagnóstico', 'detail': '', 'tone': 'danger' if i == 1 else 'warning',
                              'href': '#orders?id=%d' % i, 'copy': 'ORD-%d' % i} for i in range(1, 6)]}]}


@unittest.skipUnless(sync_playwright, 'Playwright no está instalado')
class CenterBrowser(unittest.TestCase):
    setUpClass = classmethod(test_app.SecurityTests.setUpClass.__func__)
    setUp, tearDown = test_app.SecurityTests.setUp, test_app.SecurityTests.tearDown
    request, login = test_app.SecurityTests.request, test_app.SecurityTests.login

    def test_center_layouts_modes_cards_and_keyboard(self):
        cookie, csrf = self.login()
        # Una conversación real (datos ficticios de la base temporal) para comprobar el historial.
        self.assertEqual(self.request('/api/adi/admin', {'message': 'Dame el resumen del taller de hoy.'}, cookie=cookie, csrf=csrf)['status'], 200)
        server = ThreadingHTTPServer(('127.0.0.1', 0), app.Handler)
        Thread(target=server.serve_forever, daemon=True).start()
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)
        base = 'http://127.0.0.1:%s' % server.server_port
        with sync_playwright() as playwright:
            if not Path(playwright.chromium.executable_path).is_file():
                self.skipTest('Chromium no está instalado')
            browser = playwright.chromium.launch()
            for width, height in ((1366, 900), (390, 844), (320, 640)):
                with self.subTest(width=width):
                    context = browser.new_context(viewport={'width': width, 'height': height}, reduced_motion='reduce')
                    name, value = cookie.split('=', 1)
                    context.add_cookies([{'name': name, 'value': value, 'url': base}])
                    page = context.new_page()
                    errors = []
                    page.on('pageerror', lambda e: errors.append(str(e)))
                    sent = []
                    def fake(route):
                        sent.append(json.loads(route.request.post_data or '{}'))
                        route.fulfill(status=200, content_type='application/json', body=json.dumps(FAKE))
                    page.goto(base + '/')
                    widget = page.locator('#adi-widget')
                    expect(widget).to_have_class(__import__('re').compile(r'adi-center'))
                    page.route('**/api/adi/admin', fake)
                    page.locator('#adi-toggle').click()
                    panel = page.locator('#adi-panel')
                    expect(panel).to_be_visible()
                    expect(panel.locator('.adi-center-version')).to_have_text('6.0')
                    modes = panel.locator('.adi-modes [role=radio]')
                    expect(modes).to_have_count(5)
                    modes.first.focus()
                    page.keyboard.press('End')
                    expect(modes.nth(4)).to_have_attribute('aria-checked', 'true')
                    self.assertEqual(widget.get_attribute('data-adi-mode'), 'business')
                    page.locator('#adi-input').fill('¿Qué trabajos están atrasados?')
                    page.locator('#adi-input').press('Enter')
                    card = panel.locator('.adi-card')
                    expect(card).to_be_visible()
                    self.assertEqual(sent[-1].get('mode'), 'business')
                    expect(card.locator('.adi-card-item:visible')).to_have_count(3)
                    card.locator('.adi-card-more').click()
                    expect(card.locator('.adi-card-item:visible')).to_have_count(5)
                    wide_nodes = panel.evaluate("n=>{const w=n.getBoundingClientRect().right+1;return [...n.querySelectorAll('*')].filter(x=>x.getBoundingClientRect().right>w&&x.getClientRects().length).map(x=>x.tagName+'.'+(x.className.baseVal??x.className)+'<'+x.parentElement.tagName+'.'+(x.parentElement.className.baseVal??x.parentElement.className)+' '+Math.round(x.getBoundingClientRect().right)).slice(0,6)}")
                    self.assertEqual(wide_nodes, [], 'desbordamiento horizontal: '+str(panel.evaluate("n=>[...n.querySelector('header').querySelectorAll(':scope>*,:scope>*>*')].map(x=>x.tagName+'.'+(x.className.baseVal??x.className)+':'+Math.round(x.getBoundingClientRect().width)+'@'+Math.round(x.getBoundingClientRect().left))")))
                    box = panel.bounding_box()
                    self.assertLessEqual(box['width'], width)
                    if width >= 1024:
                        self.assertAlmostEqual(box['width'], 420, delta=2)
                        panel.locator('.adi-center-wide').click()
                        expect(widget).to_have_attribute('data-layout', 'wide')
                        self.assertAlmostEqual(panel.bounding_box()['width'], 720, delta=2)
                        panel.locator('.adi-center-full').click()
                        expect(widget).to_have_attribute('data-layout', 'full')
                        page.keyboard.press('Escape')
                        expect(widget).to_have_attribute('data-layout', 'compact')
                        expect(panel).to_be_visible()
                    page.unroute('**/api/adi/admin')
                    panel.locator('.adi-center-history').click()
                    expect(panel.locator('.adi-history')).to_be_visible()
                    expect(panel.locator('.adi-history-item').first).to_be_visible()
                    page.keyboard.press('Escape')
                    expect(panel.locator('.adi-history')).to_have_count(0)
                    expect(panel).to_be_visible()
                    page.keyboard.press('Escape')
                    expect(panel).to_be_hidden()
                    self.assertEqual(errors, [])
                    context.close()
            browser.close()


if __name__ == '__main__':
    unittest.main()
