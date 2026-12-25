"""ADI Settings Premium 10.0 · panel de configuración compacto del asistente. Comprueba la causa raíz (los estilos de los
botones-icono de la cabecera ya no alcanzan al menú), el control segmentado, los interruptores reales, la sección de voz y
la ausencia de desbordamientos en varios tamaños y niveles de zoom. Base temporal y datos ficticios."""
import json
import re
from pathlib import Path
import unittest

import adi_prefs
import app
import test_adi_config_80

try:
    from playwright.sync_api import sync_playwright, expect
except ImportError:
    sync_playwright = None

ROOT = Path(__file__).resolve().parents[1]
JS = (ROOT / 'static' / 'adi-widget.js').read_text(encoding='utf-8')
CSS = (ROOT / 'static' / 'app.css').read_text(encoding='utf-8')

# Mide el panel: elementos que salen del contenedor, desplazamiento horizontal y tamaños de los controles principales.
MEASURE = """() => {
  const m = document.querySelector('#adi-menu'), r = m.getBoundingClientRect();
  const out = [...m.querySelectorAll('*')].filter(x => x.getClientRects().length && !x.closest('[hidden]')).filter(x => {
    const b = x.getBoundingClientRect();
    return b.right > r.right + 1 || b.left < r.left - 1 || (x.scrollWidth > x.clientWidth + 1 && getComputedStyle(x).overflowX !== 'visible' && x.tagName !== 'SELECT');
  }).map(x => x.className || x.tagName);
  const size = [...m.querySelectorAll('.adi-size-pick button')].map(b => { const q = b.getBoundingClientRect(); return [Math.round(q.width), Math.round(q.height), q.top]; });
  const reset = m.querySelector('.adi-set-reset').getBoundingClientRect();
  return {width: Math.round(r.width), right: r.right, vw: innerWidth, overflow: out, size, reset: [Math.round(reset.width), Math.round(reset.height)],
          body: Math.round(m.querySelector('.adi-set-body').getBoundingClientRect().width), hscroll: document.documentElement.scrollWidth > innerWidth};
}"""


class SettingsStaticTests(unittest.TestCase):
    def test_root_cause_header_rules_skip_menu(self):
        # Las reglas de 34 × 34 de los botones de la cabecera excluyen todo lo que vive dentro del menú.
        self.assertIn('.adi-panel>header button:not(.adi-menu *){display:grid;place-items:center', CSS)
        self.assertIn('}.adi-panel>header button:not(.adi-menu *){grid-column:2;', CSS)
        self.assertIn('.adi-panel>header span:not(.adi-menu *){grid-column:1;', CSS)
        self.assertNotRegex(CSS, r'\.adi-menu\.adi-settings')  # .adi-settings ya existe en Sistema: clase propia del panel

    def test_panel_styles_are_scoped(self):
        rules = re.findall(r'^body #adi-widget[^{]*\.adi-setpanel[^{]*\{', CSS, re.M)
        self.assertGreater(len(rules), 30)
        start = CSS.index('ADI Settings Premium 10.0')
        end = CSS.find('/* Agenda de Citas Premium 8.0', start)
        block = CSS[start:end if end > 0 else None]
        self.assertNotIn('overflow:hidden', block)
        self.assertNotRegex(block, r'font-size:(?:[0-9]|10)(?:\.\d+)?px')

    def test_widget_builds_real_controls(self):
        for text in ('Configuración de ADI', 'Personaliza tu asistente', 'Tamaño de la ventana', 'Restablecer tamaño y posición',
                     'Efectos de sonido', 'Animaciones de ADI', 'Movimiento del personaje', 'Respuestas habladas', 'Modo silencioso',
                     'Escuchar muestra de voz', 'Volumen', 'Cambios guardados'):
            self.assertIn(text, JS)
        self.assertIn("staff.name", JS)
        self.assertIn("'Hola, Kike. ':'Hola. ')+'Soy ADI, tu asistente inteligente de PC-DOCTOR. ¿En qué puedo ayudarte hoy?'", JS)
        self.assertIn('say.volume=volume()', JS)


@unittest.skipIf(sync_playwright is None, 'Playwright no está disponible')
class SettingsBrowser(test_adi_config_80.ConfigBrowser):
    test_config_center_and_widget_sync = test_alert_options_and_microphone = test_performance_with_fifty_orders = None

    def open_menu(self, page):
        page.locator('#adi-toggle').click()
        page.locator('#adi-more').click()
        expect(page.locator('#adi-menu')).to_be_visible()
        expect(page.locator('#adi-menu .adi-size-pick button')).to_have_count(3)

    def test_panel_layout_sizes_and_zoom(self):
        cookie, csrf, ids = self.seed()
        base = self.serve()
        with sync_playwright() as playwright:
            if not Path(playwright.chromium.executable_path).is_file():
                self.skipTest('Chromium no está instalado')
            browser = playwright.chromium.launch()
            for width, height, zoom in ((1366, 768, 1), (1920, 1080, 1), (1366, 768, 1.25), (1366, 768, 1.5), (390, 844, 1), (320, 640, 1)):
                with self.subTest(width=width, zoom=zoom):
                    with app.connect() as c:
                        adi_prefs.reset(c, self.uid); c.commit()
                    context = browser.new_context(viewport={'width': int(width / zoom), 'height': int(height / zoom)}, device_scale_factor=zoom, reduced_motion='reduce')
                    name, value = cookie.split('=', 1)
                    context.add_cookies([{'name': name, 'value': value, 'url': base}])
                    page = context.new_page()
                    errors = []
                    page.on('pageerror', lambda e: errors.append(str(e)))
                    page.goto(base + '/#home')
                    expect(page.locator('#adi-widget')).to_have_class(re.compile(r'adi-center'))
                    self.open_menu(page)
                    m = page.evaluate(MEASURE)
                    self.assertEqual(m['overflow'], [], m)
                    self.assertFalse(m['hscroll'])
                    self.assertLessEqual(m['width'], 380)
                    self.assertLessEqual(m['right'], m['vw'])
                    widths = {w for w, h, top in m['size']}
                    self.assertLessEqual(max(widths) - min(widths), 1, m['size'])
                    self.assertTrue(all(h >= 38 for w, h, top in m['size']), m['size'])
                    self.assertEqual(len({round(top) for w, h, top in m['size']}), 1)  # una sola fila, sin superposición
                    self.assertGreaterEqual(m['reset'][0], m['body'] - 34)
                    self.assertGreaterEqual(m['reset'][1], 40)
                    sample = page.locator('#adi-menu .adi-voice-sample')
                    if sample.is_visible():
                        box = sample.bounding_box()
                        self.assertGreaterEqual(box['height'], 42)
                        self.assertGreaterEqual(box['width'], m['body'] - 90)
                    for label in ('Compacto', 'Normal', 'Ampliado'):
                        button = page.locator('#adi-menu .adi-size-pick button', has_text=label)
                        self.assertLessEqual(button.evaluate('b => b.scrollWidth - b.clientWidth'), 0)
                    page.keyboard.press('Escape')
                    expect(page.locator('#adi-menu')).to_be_hidden()
                    self.assertEqual(errors, [])
                    context.close()
            browser.close()

    def test_switches_layout_and_volume_persist(self):
        cookie, csrf, ids = self.seed()
        base = self.serve()
        with sync_playwright() as playwright:
            if not Path(playwright.chromium.executable_path).is_file():
                self.skipTest('Chromium no está instalado')
            browser = playwright.chromium.launch()
            with app.connect() as c:
                adi_prefs.reset(c, self.uid); c.commit()
            context, page, errors = self.page(browser, base, cookie)
            self.open_menu(page)
            menu = page.locator('#adi-menu')
            expect(menu).to_have_attribute('role', 'dialog')
            for text in ('Efectos de sonido', 'Animaciones de ADI', 'Modo silencioso'):
                expect(menu.locator('label.adi-set-switch', has_text=text)).to_be_visible()
            prefs = lambda: page.evaluate("() => JSON.parse(localStorage.getItem('ordenes-pro:adi-chat') || '{}')")
            # Efectos de sonido: el interruptor cambia la preferencia real.
            sound = menu.locator('label.adi-set-switch', has_text='Efectos de sonido')
            self.assertTrue(sound.locator('input').is_checked())
            sound.click()
            self.assertFalse(sound.locator('input').is_checked())
            self.assertFalse(prefs()['sound'])
            expect(menu.locator('.adi-set-saved')).to_be_visible()
            sound.click()
            self.assertTrue(prefs()['sound'])
            # Animaciones de ADI = preferencia de movimiento.
            anim = menu.locator('label.adi-set-switch', has_text='Animaciones de ADI')
            anim.click()
            self.assertFalse(prefs()['motion'])
            anim.click()
            self.assertTrue(prefs()['motion'])
            # Modo silencioso apaga sonido y voz; al quitarlo vuelve el sonido.
            silent = menu.locator('label.adi-set-switch', has_text='Modo silencioso')
            silent.click()
            self.assertFalse(prefs()['sound'])
            self.assertFalse(prefs().get('voice', False))
            self.assertFalse(sound.locator('input').is_checked())
            silent.click()
            self.assertTrue(prefs()['sound'])
            # Tamaño: el botón elegido queda marcado y se guarda en el servidor.
            menu.locator('.adi-size-pick button', has_text='Ampliado').click()
            expect(page.locator('#adi-widget')).to_have_attribute('data-layout', 'wide')
            for _ in range(50):  # el guardado en el servidor es asíncrono
                if self.server_prefs()['layout'] == 'wide':
                    break
                page.wait_for_timeout(100)
            self.assertEqual(self.server_prefs()['layout'], 'wide')
            if not menu.is_visible():
                page.locator('#adi-more').click()
            expect(menu.locator('.adi-size-pick button[aria-checked=true]')).to_have_text('Ampliado')
            # Volumen: se guarda como fracción y se muestra en porcentaje.
            volume = menu.locator('.adi-voice-volume input[type=range]')
            if volume.is_visible():
                volume.evaluate("e => { e.value = '80'; e.dispatchEvent(new Event('input', {bubbles: true})); e.dispatchEvent(new Event('change', {bubbles: true})); }")
                expect(menu.locator('.adi-voice-volume b')).to_have_text('80 %')
                self.assertAlmostEqual(prefs()['volume'], 0.8)
            # Restablecer vuelve al tamaño normal.
            menu.locator('.adi-set-reset').click()
            expect(page.locator('#adi-widget')).to_have_attribute('data-layout', 'normal')
            self.assertEqual(errors, [])
            context.close()
            browser.close()


if __name__ == '__main__':
    unittest.main()
