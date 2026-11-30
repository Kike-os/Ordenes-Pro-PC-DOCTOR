"""Nueva cita (personal): con la cédula de un cliente registrado se cargan sus datos; si no existe, se escriben a mano.

Chromium, base temporal y datos ficticios. No envía correos ni mensajes.
"""
from http.server import ThreadingHTTPServer
import os
from threading import Thread
import unittest
from uuid import uuid4

import app
import test_app

try:
    from playwright.sync_api import sync_playwright, expect
except ImportError:
    sync_playwright = None

KNOWN = '0100000017'   # cédula ficticia válida de test_app.order_data («Cliente ficticio»)
UNKNOWN = '0100000025'  # cédula ficticia válida sin cliente registrado


@unittest.skipUnless(sync_playwright, 'Playwright no está instalado')
class AppointmentClientAutofillTests(unittest.TestCase):
    setUpClass = classmethod(test_app.SecurityTests.setUpClass.__func__)
    setUp, tearDown = test_app.SecurityTests.setUp, test_app.SecurityTests.tearDown
    request, login, order_data = test_app.SecurityTests.request, test_app.SecurityTests.login, test_app.SecurityTests.order_data

    def test_identification_fills_registered_client_and_new_client_types_data(self):
        cookie, csrf = self.login()
        made = self.request('/api/orders', self.order_data({'request_key': str(uuid4()), 'email': 'cliente@example.invalid'}), cookie=cookie, csrf=csrf)
        self.assertIn(made['status'], (200, 201), made['body'])
        server = ThreadingHTTPServer(('127.0.0.1', 0), app.Handler)
        Thread(target=server.serve_forever, daemon=True).start()
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)
        base = f'http://127.0.0.1:{server.server_port}'
        shots = os.getenv('AGENDA_CAPTURE_DIR')
        with sync_playwright() as playwright:
            browser = playwright.chromium.launch()
            for width, height in ((1280, 900), (390, 844), (320, 640)):
                with self.subTest(width=width):
                    context = browser.new_context(viewport={'width': width, 'height': height})
                    name, value = cookie.split('=', 1)
                    context.add_cookies([{'name': name, 'value': value, 'url': base}])
                    page = context.new_page()
                    page.goto(base + '/')
                    page.evaluate('openAgendaBooking(()=>{})')
                    dialog = page.locator('dialog.booking-dialog')
                    expect(dialog).to_be_visible()
                    ident = dialog.locator('input[name=identification]')
                    expect(ident).to_be_visible()
                    # La identificación aparece antes que el nombre.
                    order = dialog.evaluate("d=>{const g=d.querySelector('.agenda-booking-grid');const i=[...g.children].indexOf(g.querySelector('[name=identification]').closest('label'));const n=[...g.children].indexOf(g.querySelector('[name=name]').closest('label'));return [i,n];}")
                    self.assertLess(order[0], order[1])
                    ident.fill(KNOWN)
                    expect(dialog.locator('input[name=name]')).to_have_value('Cliente ficticio')
                    expect(dialog.locator('input[name=email]')).to_have_value('cliente@example.invalid')
                    expect(dialog.locator('.agenda-chosen')).to_contain_text('Cliente ficticio')
                    self.assertEqual(dialog.locator('input[name=id_last4]').input_value(), '')  # lo dicta el cliente
                    if shots:
                        page.screenshot(path=os.path.join(shots, f'cita-autocompletar-{width}.png'))
                    dialog.locator('.agenda-chosen button').click()
                    expect(ident).to_be_visible()
                    for field in ('name', 'email', 'identification'):  # nada del cliente anterior se mezcla con el nuevo
                        expect(dialog.locator(f'input[name={field}]')).to_have_value('')
                    self.assertNotIn('991234567', dialog.locator('input[name=phone]').input_value().replace(' ', ''))
                    ident.fill(UNKNOWN)
                    expect(dialog.locator('.booking-id-status')).to_contain_text('Cliente nuevo')
                    expect(dialog.locator('.agenda-chosen')).to_have_count(0)
                    overflow = page.evaluate('document.documentElement.scrollWidth-document.documentElement.clientWidth')
                    self.assertLessEqual(overflow, 0)
                    inner = dialog.evaluate('d=>d.querySelector(".booking-scroll").scrollWidth-d.querySelector(".booking-scroll").clientWidth')
                    self.assertLessEqual(inner, 1)
                    page.keyboard.press('Escape')
                    context.close()
            browser.close()


if __name__ == '__main__':
    unittest.main()
