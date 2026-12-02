"""CRE 7.0 en Chromium: columnas, móvil sin desborde, avisos sin superposición, teclado, contraste y animación de batería."""
import unittest

import client_portal
from cre7_fixture import Fixture
from test_public_identity_visual import contrast

try:
    from playwright.sync_api import sync_playwright, expect
except ImportError:
    sync_playwright = None


@unittest.skipUnless(sync_playwright, 'Playwright no está instalado')
class Cre7UiTests(Fixture, unittest.TestCase):
    def open(self, browser, path='/cuenta/seguimiento', **options):
        context = browser.new_context(**options)
        context.add_cookies([{'name': client_portal.COOKIE, 'value': self.session, 'url': self.url}])
        page = context.new_page()
        self.errors = []
        page.on('pageerror', lambda e: self.errors.append(str(e)))
        page.on('console', lambda m: self.errors.append(m.text) if m.type == 'error' else None)
        page.goto(self.url + '/s/' + self.token + path)
        return page

    def test_layout_notices_and_accessibility(self):
        self.prepare()
        self.serve()
        with sync_playwright() as playwright:
            browser = playwright.chromium.launch()
            for path in ('', '/cuenta/seguimiento'):
                page = self.open(browser, path, viewport={'width': 1280, 'height': 900}, reduced_motion='reduce')
                for width in (1440, 1280, 1024, 820, 390, 320):
                    with self.subTest(path=path, width=width):
                        page.set_viewport_size({'width': width, 'height': 900})
                        self.assertTrue(page.evaluate('()=>document.documentElement.scrollWidth<=innerWidth+1'))
                        main, side = (page.locator(s).first.bounding_box() for s in ('.c7-progress', '.c7-notify'))
                        if width >= 960:
                            cols = [float(v[:-2]) for v in page.locator('.c7-body').evaluate('n=>getComputedStyle(n).gridTemplateColumns').split()]
                            self.assertAlmostEqual(cols[0] / sum(cols), .72, delta=.01)
                        else:
                            self.assertEqual(page.locator('.c7-body').evaluate('n=>getComputedStyle(n).flexDirection'), 'column')
                        overlap = min(main['x'] + main['width'], side['x'] + side['width']) - max(main['x'], side['x']) > 1 and min(main['y'] + main['height'], side['y'] + side['height']) - max(main['y'], side['y']) > 1
                        self.assertFalse(overlap, 'los avisos no cubren contenido')
                        if width < 960:
                            widths = {round(box.bounding_box()['width']) for box in page.locator('.c7-body .portal-callout,.c7-body .c7-progress').all()}
                            self.assertEqual(len(widths), 1, 'tarjetas del mismo ancho')
                        cut = page.evaluate("()=>[...document.querySelectorAll('.c7 :is(b,dd,dt,p,h2,h3,small,em,summary,a)')].filter(n=>n.checkVisibility({contentVisibilityAuto:true})&&!n.closest('.sr-only')&&n.scrollWidth>n.clientWidth+1&&getComputedStyle(n).display!=='inline').map(n=>n.tagName+':'+n.textContent.slice(0,40))")
                        self.assertEqual(cut, [])
                logo = page.locator('.c7-head .ticket-logo')
                self.assertEqual(logo.evaluate('n=>[n.naturalWidth,n.naturalHeight]'), [2826, 2049])
                page.set_viewport_size({'width': 1280, 'height': 900})
                summary = page.locator('.c7-notify summary')
                summary.focus()
                page.keyboard.press('Enter')
                expect(page.locator('.c7-notify .rp-nt-list')).to_be_hidden()
                page.keyboard.press('Enter')
                expect(page.locator('.c7-notify .rp-nt-list')).to_be_visible()
                for selector in ('.c7-step[data-state=none] small', '.c7-step[data-state=pending] b', '.c7-event time', '.c7-event em', '.c7-adi p', '.rp-nt-level'):
                    fg = page.locator(selector).first.evaluate('n=>getComputedStyle(n).color')
                    self.assertGreater(contrast(fg, 'rgb(10, 24, 48)'), 4.5, selector)
                self.assertEqual(page.locator('.c7-node').first.evaluate("n=>getComputedStyle(document.querySelector('.c7-step[data-state=current] .c7-node'),'::after').animationName"), 'none', 'movimiento reducido')
                self.assertEqual(self.errors, [])
                page.context.close()
            browser.close()

    def test_client_flow_from_tracking_to_battery(self):
        self.prepare('notebook', battery='85', rich=False)
        self.serve()
        import app
        last4 = str(app.order_document(self.c, self.oid)['identification'])[-4:]
        with sync_playwright() as playwright:
            browser = playwright.chromium.launch()
            page = browser.new_context(viewport={'width': 390, 'height': 844}).new_page()
            errors = []
            page.on('pageerror', lambda e: errors.append(str(e)))
            page.goto(self.url + '/s/' + self.token)
            self.assertEqual(page.url, self.url + '/seguimiento', 'Smart Link Center 4.1: dirección limpia, sin el código')
            page.get_by_role('button', name='Ver mi seguimiento completo').click()
            page.locator('.public-identity-panel input:visible').first.click()
            page.keyboard.type(last4)
            page.get_by_role('button', name='Ver mi seguimiento completo').click()
            page.wait_for_url(self.url + '/seguimiento')
            self.assertNotIn(self.token, page.url)
            expect(page.locator('.c7-body .equip-battery-percent')).to_have_text('85 %')
            self.assertTrue(page.evaluate('()=>document.documentElement.scrollWidth<=innerWidth+1'))
            self.assertEqual(errors, [])
            browser.close()

    def test_only_active_stage_is_animated(self):
        self.prepare()
        self.serve()
        with sync_playwright() as playwright:
            browser = playwright.chromium.launch()
            page = self.open(browser, viewport={'width': 1280, 'height': 900})
            animated = page.evaluate("()=>[...document.querySelectorAll('.c7-step')].filter(s=>getComputedStyle(s.querySelector('.c7-node'),'::after').animationName==='c7-pulse').map(s=>s.dataset.state)")
            self.assertEqual(animated, ['current'])
            browser.close()

    def test_battery_moves_for_every_device_and_value(self):
        cases = [(kind, value) for kind in ('portatil', 'notebook', 'gaming') for value in ('0', '3', '15', '45', '70', '85', '100')]
        with sync_playwright() as playwright:
            browser = playwright.chromium.launch()
            self.serve()
            for kind, value in cases:
                with self.subTest(kind=kind, value=value):
                    self.prepare(kind, battery=value, rich=False)
                    page = self.open(browser, viewport={'width': 1280, 'height': 900})
                    widget = page.locator('.c7-side .equip-battery-widget')
                    widget.scroll_into_view_if_needed()
                    expect(widget.locator('.equip-battery-percent')).to_have_text(value + ' %')
                    expect(widget.locator('.equip-battery-wear')).to_have_text('Desgaste: %d %%' % (100 - int(value)))
                    self.assertEqual(widget.locator('.equip-battery-segment').count(), 5)
                    if value == '0':   # regla aprobada en Battery 7.1: sin carga no hay luz en movimiento
                        page.context.close()
                        continue
                    page.wait_for_function("()=>{const n=document.querySelector('.c7-side .equip-battery-widget');return n.getAnimations({subtree:true}).some(a=>a.animationName&&a.playState==='running'&&a.currentTime>200)}", timeout=6000)
                    self.assertEqual(self.errors, [])
                    page.context.close()
            self.prepare('portatil', battery=None, rich=False)
            page = self.open(browser, viewport={'width': 390, 'height': 800})
            widget = page.locator('.equip-battery-widget')
            expect(widget.locator('.equip-battery-status')).to_have_text('Diagnóstico pendiente')
            expect(widget.locator('.equip-battery-percent')).to_be_hidden()
            browser.close()


if __name__ == '__main__':
    unittest.main()
