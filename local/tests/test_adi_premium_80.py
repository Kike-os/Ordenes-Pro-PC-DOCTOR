"""ADI Assistant Premium 8.0 · fase 1: plurales correctos, detener la respuesta, compositor y una sola ADI visible.
Base temporal, datos ficticios y Chromium."""
import re
from http.server import ThreadingHTTPServer
from pathlib import Path
from threading import Thread
import unittest

import adi
import app
import test_app
try:
    from playwright.sync_api import sync_playwright, expect
except ImportError:
    sync_playwright = None

ROOT = Path(__file__).resolve().parents[1]


class WordingTests(unittest.TestCase):
    def test_plural_helper(self):
        self.assertEqual(adi.pl(1, 'orden', 'órdenes'), '1 orden')
        self.assertEqual(adi.pl(3, 'orden', 'órdenes'), '3 órdenes')
        self.assertEqual(adi.pl(0, 'cita', 'citas'), '0 citas')
        self.assertEqual(adi.pl(None, 'cita', 'citas'), '0 citas')

    def test_no_parenthesis_plurals_left(self):
        pattern = re.compile(r"[a-záéíóúñ]+\((?:s|es)\)(?=[ .,:;'\"])")
        for name in ('adi.py', 'adi_exec.py', 'static/adi-widget.js'):
            text = (ROOT / name).read_text(encoding='utf-8')
            hits = [m.group(0) for m in pattern.finditer(text) if 'orden(es)»' not in text[m.start():m.end() + 2]]
            self.assertEqual(hits, [], name)


@unittest.skipUnless(sync_playwright, 'Playwright no está instalado')
class ComposerBrowser(unittest.TestCase):
    setUpClass = classmethod(test_app.SecurityTests.setUpClass.__func__)
    setUp, tearDown = test_app.SecurityTests.setUp, test_app.SecurityTests.tearDown
    request, login = test_app.SecurityTests.request, test_app.SecurityTests.login

    def test_stop_response_and_single_adi(self):
        cookie, _ = self.login()
        server = ThreadingHTTPServer(('127.0.0.1', 0), app.Handler)
        Thread(target=server.serve_forever, daemon=True).start()
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)
        base = 'http://127.0.0.1:%s' % server.server_port
        with sync_playwright() as playwright:
            if not Path(playwright.chromium.executable_path).is_file():
                self.skipTest('Chromium no está instalado')
            browser = playwright.chromium.launch()
            context = browser.new_context(viewport={'width': 1366, 'height': 768}, reduced_motion='reduce')
            name, value = cookie.split('=', 1)
            context.add_cookies([{'name': name, 'value': value, 'url': base}])
            page = context.new_page()
            errors = []
            page.on('pageerror', lambda e: errors.append(str(e)))
            page.goto(base + '/#orders')
            expect(page.locator('#adi-widget')).to_have_class(re.compile(r'adi-center'))
            page.locator('#adi-toggle').click()
            panel = page.locator('#adi-panel')
            expect(panel).to_be_visible()
            expect(page.locator('#adi-toggle')).to_be_hidden()
            # Compositor: borrar el borrador solo aparece con texto; Shift+Enter inserta una línea; máximo 5 líneas visibles.
            box = page.locator('#adi-input')
            expect(panel.locator('.adi-clear')).to_be_hidden()
            box.fill('línea 1')
            expect(panel.locator('.adi-clear')).to_be_visible()
            for n in range(2, 9):
                box.press('Shift+Enter')
                box.type('línea %d' % n)
            self.assertIn('\n', box.input_value())
            line = box.evaluate('n=>parseFloat(getComputedStyle(n).lineHeight)')
            self.assertLessEqual(box.bounding_box()['height'], line * 5 + 26)
            panel.locator('.adi-clear').click()
            self.assertEqual(box.input_value(), '')
            # Detener la respuesta: la consulta queda pendiente y se cancela desde el navegador.
            held = []
            page.route('**/api/adi/admin', lambda route: held.append(route))
            box.fill('¿Qué órdenes están listas para entregar?')
            box.press('Enter')
            stop = panel.locator('.adi-halt')
            expect(stop).to_be_visible()
            expect(panel.locator('#adi-form button[type=submit]')).to_be_hidden()
            stop.click()
            expect(panel.locator('.adi-note', has_text='Respuesta detenida')).to_be_visible()
            self.assertEqual(box.input_value(), '¿Qué órdenes están listas para entregar?')
            expect(stop).to_be_hidden()
            # Aviso real al abrir (base temporal): sin «(s)» ni «(es)». La consulta retenida no se suelta (el navegador ya la canceló).
            self.assertNotRegex(panel.locator('#adi-messages').inner_text(), r'\((?:s|es)\)')
            # Minimizar devuelve el botón flotante.
            panel.locator('#adi-minimize').click()
            expect(page.locator('#adi-toggle')).to_be_visible()
            self.assertEqual(errors, [])
            browser.close()


if __name__ == '__main__':
    unittest.main()
