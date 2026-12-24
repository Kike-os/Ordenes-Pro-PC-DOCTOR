"""ADI Assistant Premium 7.0 · Living Intelligence 3D: robot 3D en el botón flotante, 17 estados, puente de eventos,
arrastre con posición recordada, tamaños, configuración y móvil. Base temporal, datos ficticios y Chromium sin tarjeta gráfica
(WebGL por software solo en esta prueba)."""
import os
from http.server import ThreadingHTTPServer
from pathlib import Path
from threading import Thread
import unittest

import app
import test_app
try:
    from playwright.sync_api import sync_playwright
except ImportError:
    sync_playwright = None

ROOT = Path(__file__).resolve().parents[1]
SHOTS = os.environ.get('ADI70_SHOTS')
STATES = ['IDLE', 'GREETING', 'ATTENTIVE', 'THINKING', 'SPEAKING', 'HAPPY', 'SUCCESS', 'NOTIFICATION', 'WARNING', 'ERROR',
          'RESTING', 'SLEEPING', 'WAKING_UP', 'OFFLINE', 'SURPRISED', 'LISTENING', 'WORKING']
IGNORED = ('/api/session/activity', '/api/system/check', 'favicon')


class StaticTests(unittest.TestCase):
    def test_states_and_assets(self):
        avatar = (ROOT / 'static/adi-crystal/avatar.js').read_text(encoding='utf-8')
        living = (ROOT / 'static/adi-crystal/living.js').read_text(encoding='utf-8')
        widget = (ROOT / 'static/adi-widget.js').read_text(encoding='utf-8')
        for name in STATES:
            self.assertIn(name + ':', avatar, name)
        # Un solo motor: el controlador reutiliza avatar.js y el widget carga la misma versión del módulo.
        self.assertIn("from './avatar.js?v=7.0'", living)
        self.assertIn("avatar.js?v=7.0", widget)
        self.assertNotIn('avatar.js?v=6.0', widget)
        self.assertNotIn('fetch(', living)
        # Nunca guarda datos de la conversación en las preferencias del equipo.
        self.assertNotIn('messages', living)


@unittest.skipUnless(sync_playwright, 'Playwright no está instalado')
class LivingBrowser(unittest.TestCase):
    setUpClass = classmethod(test_app.SecurityTests.setUpClass.__func__)
    setUp, tearDown = test_app.SecurityTests.setUp, test_app.SecurityTests.tearDown
    request, login = test_app.SecurityTests.request, test_app.SecurityTests.login

    def serve(self):
        server = ThreadingHTTPServer(('127.0.0.1', 0), app.Handler)
        Thread(target=server.serve_forever, daemon=True).start()
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)
        return 'http://127.0.0.1:%s' % server.server_port

    def context(self, browser, base, cookie, width, height, **extra):
        context = browser.new_context(viewport={'width': width, 'height': height}, **extra)
        name, value = cookie.split('=', 1)
        context.add_cookies([{'name': name, 'value': value, 'url': base}])
        context.add_init_script('window.ADI_ALLOW_SOFTWARE = true;')
        return context

    def watch(self, page):
        errors = []
        page.on('pageerror', lambda error: errors.append(str(error)))
        page.on('console', lambda m: m.type == 'error' and not any(x in (m.location or {}).get('url', '') + m.text for x in IGNORED) and errors.append(m.text))
        return errors

    def shot(self, page, name, element=None):
        if SHOTS:
            Path(SHOTS).mkdir(parents=True, exist_ok=True)
            target = str(Path(SHOTS) / (name + '.png'))
            if element is None:
                page.screenshot(path=target)
            else:
                # La robot nunca está quieta: se recorta la zona del elemento en lugar de esperar a que deje de moverse.
                box = element.bounding_box()
                pad = 14
                page.screenshot(path=target, clip={'x': max(0, box['x'] - pad), 'y': max(0, box['y'] - pad), 'width': box['width'] + 2 * pad, 'height': box['height'] + 2 * pad})

    def test_living_launcher(self):
        cookie, _ = self.login()
        base = self.serve()
        with sync_playwright() as playwright:
            if not Path(playwright.chromium.executable_path).is_file():
                self.skipTest('Chromium no está instalado')
            browser = playwright.chromium.launch(args=['--use-angle=swiftshader', '--enable-unsafe-swiftshader'])
            context = self.context(browser, base, cookie, 1366, 768)
            page = context.new_page()
            errors = self.watch(page)
            page.goto(base + '/#orders')
            widget, toggle = page.locator('#adi-widget'), page.locator('#adi-toggle')
            page.wait_for_function("()=>document.querySelector('#adi-widget').classList.contains('adi-living')")
            # Saludo de bienvenida una sola vez por sesión: despierta y saluda.
            page.wait_for_function("()=>['WAKING_UP','GREETING'].includes(document.querySelector('#adi-widget').dataset.adiLiving)")
            page.wait_for_function("()=>document.querySelector('#adi-widget').dataset.adiLiving==='GREETING'", timeout=15000)
            page.wait_for_selector('#adi-toggle .adi-orb[data-crystal="3d"]', timeout=90000)
            box = toggle.bounding_box()
            self.assertEqual(page.evaluate("()=>[document.querySelector('#adi-toggle').offsetWidth,document.querySelector('#adi-toggle').offsetHeight]"), [96, 96])
            # Márgenes de 16–22 px respecto del borde y sin desbordar la ventana.
            self.assertLessEqual(box['x'] + box['width'], 1366 - 14)
            self.assertLessEqual(box['y'] + box['height'], 768 - 14)
            self.shot(page, 'launcher-1366', toggle)
            page.wait_for_function("()=>document.querySelector('#adi-widget').dataset.adiLiving==='IDLE'", timeout=15000)
            page.wait_for_timeout(1300)
            stats = page.evaluate('window.adiLiving.stats()')
            self.assertEqual(stats['mode'], '3d', stats)
            self.assertGreater(stats['frames'], 5, stats)

            # Puente de eventos: notificación nueva → reacción; la misma clave no se repite.
            page.evaluate("document.dispatchEvent(new CustomEvent('ordenes:adi-event',{detail:{items:[{key:'ready:order:1:2026-12-24',kind:'success',icon:'ready'}]}}))")
            self.assertEqual(widget.get_attribute('data-adi-living'), 'SUCCESS')
            self.shot(page, 'state-success', toggle)
            page.wait_for_function("()=>document.querySelector('#adi-widget').dataset.adiLiving!=='SUCCESS'", timeout=15000)
            page.evaluate("document.dispatchEvent(new CustomEvent('ordenes:adi-event',{detail:{items:[{key:'ready:order:1:2026-12-24',kind:'success',icon:'ready'}]}}))")
            self.assertNotEqual(widget.get_attribute('data-adi-living'), 'SUCCESS')
            page.evaluate("document.dispatchEvent(new CustomEvent('ordenes:notice',{detail:{kind:'error'}}))")
            self.assertEqual(widget.get_attribute('data-adi-living'), 'ERROR')
            # Correo nuevo: sorpresa breve y luego aviso.
            page.evaluate("document.dispatchEvent(new CustomEvent('ordenes:adi-event',{detail:{items:[{key:'mail:new:1:9',kind:'info',icon:'message'}]}}))")
            self.assertEqual(widget.get_attribute('data-adi-living'), 'ERROR', 'un aviso menor no interrumpe un error')
            page.wait_for_function("()=>document.querySelector('#adi-widget').dataset.adiLiving!=='ERROR'", timeout=15000)

            # Arrastre: se mueve, no abre el chat, queda dentro de la ventana y se recuerda.
            start = toggle.bounding_box()
            page.mouse.move(start['x'] + 48, start['y'] + 48)
            page.mouse.down()
            page.mouse.move(start['x'] - 200, start['y'] - 150, steps=8)
            page.mouse.move(-400, -400, steps=8)
            page.mouse.up()
            moved = toggle.bounding_box()
            self.assertFalse(page.locator('#adi-panel').is_visible())
            self.assertGreaterEqual(moved['x'], 21)
            self.assertGreaterEqual(moved['y'], 21)
            saved = page.evaluate("JSON.parse(localStorage.getItem('ordenes-pro:adi-chat')).living")
            self.assertLess(saved['x'], -500)
            self.assertNotIn('password', str(saved).lower())
            page.reload()
            page.wait_for_function("()=>document.querySelector('#adi-widget').classList.contains('adi-living')")
            page.wait_for_timeout(300)
            again = toggle.bounding_box()
            self.assertAlmostEqual(again['x'], moved['x'], delta=2)
            # Recargar en la misma sesión no repite el saludo.
            self.assertNotIn(widget.get_attribute('data-adi-living'), ('GREETING', 'WAKING_UP'))
            page.evaluate('window.adiLiving.reset()')
            page.wait_for_timeout(100)
            self.assertAlmostEqual(toggle.bounding_box()['x'], start['x'], delta=2)

            # Abrir el chat pausa la robot del botón (una sola animación activa a la vez).
            spot = toggle.bounding_box()
            page.mouse.click(spot['x'] + spot['width'] / 2, spot['y'] + spot['height'] / 2)
            page.wait_for_selector('#adi-panel:not([hidden])')
            self.assertEqual(page.locator('#adi-toggle .adi-orb').get_attribute('data-motion'), 'paused')
            page.keyboard.press('Escape')
            page.wait_for_selector('#adi-panel', state='hidden')
            self.assertIsNone(page.locator('#adi-toggle .adi-orb').get_attribute('data-motion'))

            # Configuración: personalización con vista previa de las 17 emociones.
            # Calidad baja para la parte de Configuración: dos escenas por software saturan el Chromium de prueba sin tarjeta gráfica.
            page.evaluate("()=>window.adiLiving.update({quality:'low'})")
            page.goto(base + '/#settings?tab=adi')
            card = page.locator('.adlv')
            card.wait_for()
            self.assertEqual(card.locator('.adlv-stage select option').count(), 17)
            card.locator('label.adlv-field:has-text("Tamaño") select').select_option('112', timeout=90000)
            page.wait_for_timeout(350)
            self.assertEqual(page.evaluate("()=>document.querySelector('#adi-toggle').offsetWidth"), 112)
            page.wait_for_selector('.adlv-host[data-crystal="3d"]', timeout=90000)
            for name in STATES:
                card.locator('.adlv-stage select').select_option(name, timeout=90000)
                page.wait_for_timeout(450 if SHOTS else 120)
                self.shot(page, 'emotion-' + name.lower(), card.locator('.adlv-host'))
            self.shot(page, 'settings-1366')
            self.assertLessEqual(page.evaluate('document.documentElement.scrollWidth'), 1366)
            card.locator('label.adlv-check:has-text("Robot 3D activa") input').uncheck()
            self.assertFalse(page.evaluate("document.querySelector('#adi-widget').classList.contains('adi-living')"))
            card.locator('label.adlv-check:has-text("Robot 3D activa") input').check()
            page.wait_for_function("()=>document.querySelector('#adi-widget').classList.contains('adi-living')")
            self.assertEqual(errors, [])
            context.close()

            # Otras pantallas: tamaño correcto y sin desbordamiento horizontal.
            for width, height, size in ((1440, 900, 96), (1920, 1080, 96), (390, 844, 72), (320, 640, 72)):
                with self.subTest(width=width):
                    context = self.context(browser, base, cookie, width, height, device_scale_factor=2 if width == 1440 else 1)
                    page = context.new_page()
                    errors = self.watch(page)
                    page.goto(base + '/#orders')
                    page.wait_for_function("()=>document.querySelector('#adi-widget').classList.contains('adi-living')")
                    page.wait_for_timeout(600)
                    box = page.locator('#adi-toggle').bounding_box()
                    self.assertEqual(page.evaluate("()=>document.querySelector('#adi-toggle').offsetWidth"), size)
                    self.assertLessEqual(box['x'] + box['width'], width)
                    self.assertGreaterEqual(box['y'], 0)
                    self.assertLessEqual(page.evaluate('document.documentElement.scrollWidth'), width)
                    self.shot(page, 'page-%d' % width)
                    self.assertEqual(errors, [])
                    context.close()

    def test_reduced_motion_uses_still(self):
        cookie, _ = self.login()
        base = self.serve()
        with sync_playwright() as playwright:
            if not Path(playwright.chromium.executable_path).is_file():
                self.skipTest('Chromium no está instalado')
            browser = playwright.chromium.launch(args=['--use-angle=swiftshader', '--enable-unsafe-swiftshader'])
            context = self.context(browser, base, cookie, 1366, 768, reduced_motion='reduce')
            page = context.new_page()
            page.goto(base + '/#orders')
            page.wait_for_function("()=>document.querySelector('#adi-widget').classList.contains('adi-living')")
            page.wait_for_timeout(1500)
            self.assertIsNone(page.locator('#adi-toggle .adi-orb').get_attribute('data-crystal'))
            self.assertTrue(page.locator('#adi-toggle .adi-crystal-still').is_visible())


if __name__ == '__main__':
    unittest.main()
