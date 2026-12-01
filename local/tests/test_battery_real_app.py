"""Batería 7.1 en la aplicación real: Órdenes (abrir, cambiar, actualizar, recargar) y portal, con fotogramas que cambian.

Chromium, base temporal y datos ficticios. No envía correos ni mensajes."""
from http.server import ThreadingHTTPServer
import base64
from pathlib import Path
from threading import Thread
import unittest

import app
import test_app
import test_order_battery
import test_order_battery_visual
from test_public_identity_visual import sync_playwright

STATIC = Path(app.__file__).resolve().parent / 'static'


@unittest.skipUnless(sync_playwright, 'Playwright no está instalado')
class BatteryRealAppTests(unittest.TestCase):
    setUpClass = classmethod(test_app.SecurityTests.setUpClass.__func__)
    setUp, tearDown = test_app.SecurityTests.setUp, test_app.SecurityTests.tearDown
    request, login, order_data = test_app.SecurityTests.request, test_app.SecurityTests.login, test_app.SecurityTests.order_data
    receive = test_order_battery.OrderBatteryTests.receive

    def moves(self, page, locator, minimum):
        locator.scroll_into_view_if_needed()
        page.wait_for_timeout(1300)
        shots = []
        for _ in range(10):
            shots.append(base64.b64encode(locator.screenshot(animations='allow')).decode())
            page.wait_for_timeout(240)
        # La política de la aplicación no permite imágenes data: la comparación se hace en una página en blanco.
        changed, peak = self.blank.evaluate(test_order_battery_visual.OrderBatteryVisualTests.DIFF, shots)
        self.assertGreaterEqual(changed, minimum)
        self.assertGreaterEqual(peak, 25)

    def browser(self):
        playwright = self.enterContext(sync_playwright())
        browser = playwright.chromium.launch()
        self.addCleanup(browser.close)
        self.blank = browser.new_page()
        return browser

    def test_orders_switch_update_and_reload_keep_painting(self):
        cookie, csrf = self.login()
        amber = self.receive('portatil', cookie, csrf)
        other = self.receive('gaming', cookie, csrf)
        def assess(oid, percent):
            revision = self.request(f'/api/orders/{oid}/battery', cookie=cookie)['body']['battery']['id']
            result = self.request(f'/api/orders/{oid}/battery', {'revision': str(revision), 'status': 'evaluada', 'percent': percent}, cookie=cookie, csrf=csrf)
            self.assertEqual(result['status'], 200, result['body'])
        assess(amber, '62,1')
        assess(other, '90')
        server = ThreadingHTTPServer(('127.0.0.1', 0), app.Handler)
        Thread(target=server.serve_forever, daemon=True).start()
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)
        base = f'http://127.0.0.1:{server.server_port}'
        context = self.browser().new_context(viewport={'width': 1280, 'height': 900})
        name, value = cookie.split('=', 1)
        context.add_cookies([{'name': name, 'value': value, 'url': base}])
        page = context.new_page()
        page.goto(f'{base}/#orders?id={amber}')
        icon = page.locator('.equip-battery-trigger .equip-battery-icon')
        icon.wait_for()
        self.assertEqual(page.locator('.equip-battery-trigger .equip-battery-percent').inner_text(), '62,1 %')
        self.assertEqual(page.evaluate('BatteryWidget.version'), '7.1')
        self.moves(page, icon, 150)
        with self.subTest('cambiar de orden'):
            page.evaluate('id=>{location.hash="orders?id="+id}', other)
            page.locator('.equip-battery-trigger[data-tone=esmeralda]').wait_for()
            self.moves(page, icon, 200)
            page.evaluate('id=>{location.hash="orders?id="+id}', amber)
            page.locator('.equip-battery-trigger[data-tone=amarillo]').wait_for()
            self.moves(page, icon, 150)
        with self.subTest('cerrar y reabrir'):
            page.evaluate('location.hash="home"')
            page.locator('.equip-battery-trigger').wait_for(state='hidden')
            page.evaluate('id=>{location.hash="orders?id="+id}', amber)
            icon.wait_for()
            self.moves(page, icon, 150)
        with self.subTest('recargar con otra salud'):
            assess(amber, '75')
            page.reload()
            page.locator('.equip-battery-trigger[data-tone=amarillo]').wait_for()
            self.assertEqual(page.locator('.equip-battery-trigger .equip-battery-percent').inner_text(), '75 %')
            self.moves(page, icon, 150)
        running = page.evaluate("document.querySelector('.equip-battery-trigger').getAnimations({subtree:true}).filter(a=>a.animationName).length")
        self.assertEqual(running, 4)  # una por segmento activo: sin duplicados

    def test_portal_battery_paints(self):
        page = self.browser().new_page(viewport={'width': 390, 'height': 800})
        page.route('**/*', lambda route: route.fulfill(content_type='text/html', body='<main><div data-cdi-battery="62.1" data-cdi-wear="1" data-cdi-battery-safety="0"></div></main>'))
        page.goto('http://portal.test')
        for file in ('design-tokens.css', 'battery-widget.css', 'customer-device.css'):
            page.add_style_tag(path=STATIC / file)
        for file in ('battery-widget.js', 'customer-device.js'):
            page.add_script_tag(path=STATIC / file)
        self.assertEqual(page.locator('.equip-battery-percent').inner_text(), '62,1 %')
        self.moves(page, page.locator('.equip-battery-icon'), 150)


if __name__ == '__main__':
    unittest.main()
