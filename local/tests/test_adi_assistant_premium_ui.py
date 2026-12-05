"""Regresión del asistente administrativo con Chromium y una base temporal."""
from http.server import ThreadingHTTPServer
from pathlib import Path
from threading import Thread
import unittest
import app
import test_app
try:
    from playwright.sync_api import sync_playwright, expect
except ImportError:
    sync_playwright = None

@unittest.skipUnless(sync_playwright, 'Playwright no está instalado')
class AssistantBrowser(unittest.TestCase):
    setUpClass = classmethod(test_app.SecurityTests.setUpClass.__func__)
    setUp, tearDown = test_app.SecurityTests.setUp, test_app.SecurityTests.tearDown
    request, login = test_app.SecurityTests.request, test_app.SecurityTests.login

    def test_assistant(self):
        cookie, _ = self.login()
        server = ThreadingHTTPServer(('127.0.0.1', 0), app.Handler)
        Thread(target=server.serve_forever, daemon=True).start()
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)
        base = 'http://127.0.0.1:%s' % server.server_port
        app.os.environ['APP_URL'] = base
        with sync_playwright() as playwright:
            if not Path(playwright.chromium.executable_path).is_file():
                self.skipTest('Chromium no está instalado')
            browser = playwright.chromium.launch()
            for width in (320, 390, 768, 1366):
                with self.subTest(width=width):
                    context = browser.new_context(viewport={'width': width, 'height': 900}, reduced_motion='reduce')
                    name, value = cookie.split('=', 1)
                    context.add_cookies([{'name': name, 'value': value, 'url': base}])
                    page = context.new_page()
                    page.add_init_script('window.speechSynthesis.getVoices = () => [];')
                    errors = []
                    page.on('pageerror', lambda error: errors.append(str(error)))
                    if width == 1366:
                        page.clock.install()
                    page.goto(base + '/#adi')
                    expect(page.get_by_role('heading', name='ADI Assistant Premium 5.0')).to_be_visible()
                    status = page.locator('.ax-presence')
                    expect(status).to_have_text('Disponible')
                    self.assertEqual(page.locator('.ax-orb').evaluate("n=>getComputedStyle(n).animationName"), 'none')
                    self.assertTrue(page.locator('.ax-head').evaluate('n=>n.scrollWidth<=n.clientWidth'))
                    full = page.get_by_role('button', name='Pantalla completa (ADI Executive Workspace)')
                    full.focus()
                    page.keyboard.press('Enter')
                    expect(full).to_have_attribute('aria-pressed', 'true')
                    page.keyboard.press('Escape')
                    expect(full).to_be_focused()
                    expect(full).to_have_attribute('aria-pressed', 'false')
                    prefs = page.get_by_role('button', name='Preferencias de sonido y voz')
                    prefs.click()
                    expect(page.get_by_label('Permitir síntesis remota con el texto de la respuesta')).not_to_be_checked()
                    prefs.click()
                    if width == 1366:
                        expect(page.locator('.ax-conn')).to_contain_text('Información actualizada')
                        page.clock.fast_forward(200000)
                        expect(status).to_have_text('Durmiendo')
                        page.wait_for_timeout(400)
                        with page.expect_request(lambda req: req.url.endswith('/api/adi/admin')):
                            page.clock.run_for(31000)
                        prefs.click()
                        expect(status).to_have_text('Despertando')
                        page.get_by_label('Permitir síntesis remota con el texto de la respuesta').check()
                        prefs.click()
                        page.route('**/api/adi/speech', lambda route: route.fulfill(
                            status=503, json={'error': 'Voz remota no disponible'}
                        ))
                        composer = page.get_by_role('textbox', name='Mensaje para ADI')
                        composer.fill('¿Cuántas órdenes tenemos?')
                        composer.press('Enter')
                        listen = page.get_by_role('button', name='Escuchar la respuesta').last
                        with page.expect_response(lambda response: response.url.endswith('/api/adi/speech')):
                            listen.click()
                        expect(listen).to_have_attribute('data-state', 'idle')
                        expect(listen).to_have_text('Escuchar')
                    self.assertEqual(errors, [])
                    context.close()

if __name__ == '__main__':
    unittest.main()
