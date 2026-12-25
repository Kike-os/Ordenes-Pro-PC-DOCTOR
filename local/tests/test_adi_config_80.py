"""ADI Assistant Premium 8.0 · fase 6: centro de configuración por usuario, voz (el micrófono nunca se activa sin pulsarlo) y
rendimiento con muchas órdenes. Base temporal y datos ficticios."""
import json
import re
from datetime import timedelta
from http.server import ThreadingHTTPServer
from pathlib import Path
from threading import Thread
import unittest

import adi_prefs
import app
import appointments
import test_adi_cards_80
try:
    from playwright.sync_api import sync_playwright, expect
except ImportError:
    sync_playwright = None

SHOTS = test_adi_cards_80.SHOTS
# Cuenta cualquier intento de abrir el micrófono (grabación o reconocimiento de voz).
MIC_SPY = """
window.__mic = 0;
if (navigator.mediaDevices) { const real = navigator.mediaDevices.getUserMedia?.bind(navigator.mediaDevices);
  navigator.mediaDevices.getUserMedia = (...a) => { window.__mic++; return real ? real(...a) : Promise.reject(new Error('no')); }; }
for (const name of ['SpeechRecognition', 'webkitSpeechRecognition']) { const R = window[name]; if (R && R.prototype) { const start = R.prototype.start;
  R.prototype.start = function (...a) { window.__mic++; return start.apply(this, a); }; } }
window.__long = 0;
try { new PerformanceObserver(list => { for (const e of list.getEntries()) window.__long = Math.max(window.__long, e.duration); }).observe({type: 'longtask', buffered: true}); } catch {}
"""


def cedula(n):
    """Cédula ficticia con dígito verificador válido (provincia 17)."""
    base = '17' + '0' + '%06d' % n
    total = 0
    for i, ch in enumerate(base):
        v = int(ch) * (2 if i % 2 == 0 else 1)
        total += v - 9 if v > 9 else v
    return base + str((10 - total % 10) % 10)


class PrefsUnitTests(unittest.TestCase):
    def test_clean_accepts_only_known_values(self):
        out = adi_prefs.clean({'mode': 'finance', 'auto': True, 'layout': 'gigante', 'card_limit': '5', 'summary_period': 'año',
                               'voice_replies': 'si', 'sound': False, 'role': 'administrador', 'alert_check': 1})
        self.assertEqual(out['mode'], 'finance')
        self.assertTrue(out['auto'])
        self.assertEqual(out['layout'], 'normal')
        self.assertEqual(out['card_limit'], 5)
        self.assertEqual(out['summary_period'], 'hoy')
        self.assertFalse(out['voice_replies'])
        self.assertFalse(out['sound'])
        self.assertTrue(out['alert_check'])
        self.assertNotIn('role', out)
        self.assertEqual(adi_prefs.clean({'card_limit': '7'})['card_limit'], 4)
        self.assertEqual(adi_prefs.clean({'card_limit': True})['card_limit'], 4)
        self.assertEqual(adi_prefs.clean('x'), adi_prefs.DEFAULTS)


class PrefsServer(test_adi_cards_80.CardsServer):
    test_alert_card_has_real_order_data = test_query_cards_are_enriched_and_admin_only = None

    def test_prefs_are_per_user_validated_and_resettable(self):
        cookie, csrf = self.login()
        r = self.request('/api/adi/assistant/prefs', cookie=cookie)
        self.assertEqual(r['status'], 200, r)
        self.assertFalse(r['body']['stored'])
        self.assertEqual(r['body']['prefs'], adi_prefs.DEFAULTS)
        r = self.request('/api/adi/assistant/prefs', {'mode': 'finance', 'auto': True, 'card_limit': '3', 'layout': 'xx', 'voice_replies': 'si'}, cookie=cookie, csrf=csrf)
        self.assertEqual(r['status'], 200, r)
        prefs = r['body']['prefs']
        self.assertEqual((prefs['mode'], prefs['auto'], prefs['card_limit'], prefs['layout'], prefs['voice_replies']), ('finance', True, 3, 'normal', False))
        r = self.request('/api/adi/assistant/prefs', {'sound': False}, cookie=cookie, csrf=csrf)
        self.assertEqual(r['body']['prefs']['mode'], 'finance')          # un cambio parcial conserva lo demás
        self.assertFalse(r['body']['prefs']['sound'])
        with app.connect() as c:
            other = c.execute("INSERT INTO users(username,email,name,password_hash,role,created_at) VALUES ('otra','otra@example.invalid','Otra administradora',?,'administrador',1)", (self.hash,)).lastrowid
            c.commit()
            self.assertEqual(adi_prefs.load(c, other), (adi_prefs.DEFAULTS, False))
            stored = json.loads(c.execute('SELECT value FROM system_state WHERE key=?', ('adi_prefs:%d' % self.uid,)).fetchone()[0])
            self.assertEqual(set(stored), set(adi_prefs.DEFAULTS))
        r = self.request('/api/adi/assistant/prefs', {'reset': True}, cookie=cookie, csrf=csrf)
        self.assertEqual(r['body']['prefs'], adi_prefs.DEFAULTS)
        self.assertFalse(self.request('/api/adi/assistant/prefs', cookie=cookie)['body']['stored'])
        self.assertIn(self.request('/api/adi/assistant/prefs')['status'], (401, 403))
        self.assertIn(self.request('/api/adi/assistant/prefs', {'mode': 'finance'}, csrf=csrf)['status'], (401, 403))
        with app.connect() as c:
            c.execute("UPDATE users SET role='tecnico' WHERE id=?", (self.uid,)); c.commit()
        self.assertEqual(self.request('/api/adi/assistant/prefs', cookie=cookie)['status'], 403)


@unittest.skipUnless(sync_playwright, 'Playwright no está instalado')
class ConfigBrowser(PrefsServer):
    test_prefs_are_per_user_validated_and_resettable = test_cards_in_widget = None

    def serve(self):
        server = ThreadingHTTPServer(('127.0.0.1', 0), app.Handler)
        Thread(target=server.serve_forever, daemon=True).start()
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)
        base = 'http://127.0.0.1:%s' % server.server_port
        old = app.os.environ.get('APP_URL')
        app.os.environ['APP_URL'] = base
        self.addCleanup(lambda: app.os.environ.__setitem__('APP_URL', old) if old is not None else app.os.environ.pop('APP_URL', None))
        return base

    def page(self, browser, base, cookie, width=1366, height=768, path='/#home'):
        context = browser.new_context(viewport={'width': width, 'height': height}, reduced_motion='reduce')
        name, value = cookie.split('=', 1)
        context.add_cookies([{'name': name, 'value': value, 'url': base}])
        context.add_init_script(MIC_SPY)
        page = context.new_page()
        errors = []
        page.on('pageerror', lambda e: errors.append(str(e)))
        page.goto(base + path)
        expect(page.locator('#adi-widget')).to_have_class(re.compile(r'adi-center'))
        return context, page, errors

    def server_prefs(self):
        with app.connect() as c:
            return adi_prefs.load(c, self.uid)[0]

    def test_config_center_and_widget_sync(self):
        cookie, csrf, ids = self.seed()
        base = self.serve()
        with sync_playwright() as playwright:
            if not Path(playwright.chromium.executable_path).is_file():
                self.skipTest('Chromium no está instalado')
            browser = playwright.chromium.launch()
            for width, height in ((1366, 768), (390, 844), (320, 640)):
                with self.subTest(width=width):
                    with app.connect() as c:
                        adi_prefs.reset(c, self.uid); c.commit()
                    context, page, errors = self.page(browser, base, cookie, width, height, '/#settings?tab=adi')
                    card = page.locator('.adia')
                    expect(card.locator('h3')).to_have_text('ADI Assistant Premium — Centro de configuración')
                    expect(card.locator('select[data-key=card_limit]')).to_have_value('4')
                    card.locator('select[data-key=card_limit]').select_option('3')
                    expect(card.locator('.adlv-status')).to_have_text('Guardado para tu usuario.')
                    card.locator('select[data-key=summary_period]').select_option('semana')
                    expect(card.locator('.adlv-status')).to_have_text('Guardado para tu usuario.')
                    card.locator('select[data-key=mode]').select_option('management')
                    expect(page.locator('#adi-widget')).to_have_attribute('data-adi-mode', 'management')   # se aplica al instante en la ventana
                    self.assertIn('Nunca activa el micrófono', card.locator('input[data-key=voice_replies]').locator('xpath=..').inner_text())
                    if SHOTS and width in (1366, 390):
                        card.scroll_into_view_if_needed()
                        page.screenshot(path=str(Path(SHOTS) / ('configuracion-%d.png' % width)))
                    overflow = page.evaluate("()=>{const n=document.querySelector('.adia'),w=n.getBoundingClientRect().right+1;return [...n.querySelectorAll('*')].filter(x=>x.getClientRects().length&&x.getBoundingClientRect().right>w).length}")
                    self.assertEqual(overflow, 0)
                    prefs = self.server_prefs()
                    self.assertEqual((prefs['card_limit'], prefs['summary_period'], prefs['mode']), (3, 'semana', 'management'))
                    context.close()
                    # Otro equipo (contexto nuevo, sin almacenamiento local): las preferencias del usuario se aplican igual.
                    context, page, errors = self.page(browser, base, cookie, width, height)
                    expect(page.locator('#adi-widget')).to_have_attribute('data-adi-prefs-ready', 'true')
                    page.locator('#adi-toggle').click()
                    panel = page.locator('#adi-panel')
                    rich = panel.locator('.adi-card-rich')
                    expect(rich).to_be_visible(timeout=15000)
                    expect(rich.locator('.adi-order:visible')).to_have_count(3)
                    expect(page.locator('#adi-widget')).to_have_attribute('data-adi-mode', 'management')
                    expect(page.locator('#adi-quick button').first).to_have_attribute('title', 'Dame el resumen gerencial de la semana.')
                    # Un cambio en la ventana se guarda para el usuario.
                    tech = panel.locator('.adi-mode-radios .adi-mode[data-mode=technical]')
                    if tech.is_visible():
                        tech.click()
                    else:
                        panel.locator('.adi-mode-more').click()
                        panel.locator('.adi-mode-pop-item', has_text='Técnico').click()
                    page.wait_for_function("()=>true")
                    for _ in range(30):
                        if self.server_prefs()['mode'] == 'technical':
                            break
                        page.wait_for_timeout(200)
                    self.assertEqual(self.server_prefs()['mode'], 'technical')
                    self.assertEqual(page.evaluate('()=>window.__mic'), 0)
                    self.assertEqual(errors, [])
                    context.close()
            browser.close()

    def test_alert_options_and_microphone(self):
        cookie, csrf, ids = self.seed()
        base = self.serve()
        with app.connect() as c:
            adi_prefs.save(c, self.uid, {'alerts_on_open': False, 'voice_replies': True}); c.commit()
        with sync_playwright() as playwright:
            if not Path(playwright.chromium.executable_path).is_file():
                self.skipTest('Chromium no está instalado')
            browser = playwright.chromium.launch()
            context, page, errors = self.page(browser, base, cookie)
            expect(page.locator('#adi-widget')).to_have_attribute('data-adi-prefs-ready', 'true')
            page.locator('#adi-toggle').click()
            panel = page.locator('#adi-panel')
            expect(panel).to_be_visible()
            page.wait_for_timeout(1500)
            expect(panel.locator('.adi-card-rich')).to_have_count(0)            # «Mostrar avisos al abrir» desactivado
            page.locator('#adi-input').fill('¿Qué órdenes están en proceso?')
            page.keyboard.press('Enter')
            expect(panel.locator('.adi-card-rich')).to_be_visible(timeout=15000)
            page.locator('#adi-minimize').click()
            page.locator('#adi-toggle').click()
            # Leer en voz alta activado, envíos y apertura: el micrófono nunca se abrió.
            self.assertEqual(page.evaluate('()=>window.__mic'), 0)
            self.assertEqual(errors, [])
            context.close()
            browser.close()

    def test_performance_with_fifty_orders(self):
        cookie, csrf = self.login()
        today = appointments.now().date()
        for n in range(50):
            data = self.order_data({'brand': 'Marca%02d' % n, 'model': 'Modelo ficticio', 'problem': 'Falla ficticia %d' % n,
                                    'client': 'Cliente Ficticio %02d' % n, 'identification': cedula(n + 100), 'request_key': 'adi-config-80-%03d' % n})
            r = self.request('/api/orders', data, cookie=cookie, csrf=csrf)
            self.assertEqual(r['status'], 201, r)
            with app.connect() as c:
                c.execute("UPDATE orders SET status='reparacion',estimated_delivery=? WHERE id=?", ((today - timedelta(days=1 + n % 9)).isoformat(), r['body']['id'])); c.commit()
        base = self.serve()
        with sync_playwright() as playwright:
            if not Path(playwright.chromium.executable_path).is_file():
                self.skipTest('Chromium no está instalado')
            browser = playwright.chromium.launch()
            context, page, errors = self.page(browser, base, cookie)
            page.locator('#adi-toggle').click()
            panel = page.locator('#adi-panel')
            rich = panel.locator('.adi-card-rich')
            expect(rich).to_be_visible(timeout=20000)
            expect(rich.locator('.adi-order')).to_have_count(40)                  # tope de órdenes por tarjeta
            expect(rich.locator('.adi-order:visible')).to_have_count(4)
            started = page.evaluate('()=>performance.now()')
            rich.locator('.adi-card-tools input').fill('marca07')
            expect(rich.locator('.adi-order:visible')).to_have_count(1)
            rich.locator('.adi-card-tools input').fill('')
            rich.locator('.adi-card-tools select').nth(1).select_option('late')
            rich.locator('.adi-card-more').click()
            expect(rich.locator('.adi-order:visible')).to_have_count(40)
            elapsed = page.evaluate('()=>performance.now()') - started
            longest = page.evaluate('()=>window.__long')
            canvases = page.evaluate("()=>document.querySelectorAll('#adi-widget .adi-toggle canvas').length")
            nodes = page.evaluate("()=>document.querySelectorAll('#adi-panel *').length")
            print('rendimiento ADI 8.0: búsqueda+orden+expandir %.0f ms; tarea larga máx. %.0f ms; nodos del panel %d; lienzos en el botón %d' % (elapsed, longest, nodes, canvases))
            self.assertLess(elapsed, 4000)
            self.assertEqual(canvases, 0)                                     # con el chat abierto no hay renderizador en el botón
            self.assertLess(nodes, 6000)
            self.assertEqual(errors, [])
            context.close()
            browser.close()


if __name__ == '__main__':
    unittest.main()
