"""Agenda Pro 3.0 · F1: próxima cita con cuenta regresiva, acceso a WhatsApp Business (sin envío automático) y resaltado en las vistas.
Chromium, base temporal y datos ficticios; WhatsApp de Meta simulado."""
from http.server import ThreadingHTTPServer
import os
import re
from threading import Thread
import unittest

import app
import test_appointment_premium as tap

try:
    from playwright.sync_api import sync_playwright, expect
except ImportError:
    sync_playwright = None

SHOTS = os.getenv('AGENDA_CAPTURE_DIR')


@unittest.skipUnless(sync_playwright, 'Playwright no está instalado')
class AgendaNextTests(unittest.TestCase):
    setUpClass, setUp = classmethod(tap.Base.setUpClass.__func__), tap.Base.setUp
    request, login, meta, make, post = tap.Base.request, tap.Base.login, tap.Base.meta, tap.Base.make, tap.Base.post

    def serve(self):
        server = ThreadingHTTPServer(('127.0.0.1', 0), app.Handler)
        Thread(target=server.serve_forever, daemon=True).start()
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)
        base = 'http://127.0.0.1:%s' % server.server_port
        os.environ['APP_URL'] = base
        return base

    def open(self, browser, base, width, height, clock=False):
        context = browser.new_context(viewport={'width': width, 'height': height}, reduced_motion='reduce')
        name, value = self.cookie.split('=', 1)
        context.add_cookies([{'name': name, 'value': value, 'url': base}])
        page = context.new_page()
        errors = []
        page.on('pageerror', lambda error: errors.append(str(error)))
        if clock:
            page.clock.install()
        page.goto(base + '/#appointments')
        expect(page.locator('.agenda-next')).to_be_visible(timeout=15000)
        return context, page, errors

    def test_next_appointment_countdown_and_highlight(self):
        cancelled = self.make(status='cancelada', hours=0.1, name='Cliente Cancelada Ficticia')
        done = self.make(status='completada', hours=-3, name='Cliente Atendida Ficticia')
        nearest = self.make(status='confirmada', hours=40 / 60, name='Ana Próxima Ficticia')
        later = self.make(status='solicitada', hours=3, name='Luis Después Ficticio')
        base = self.serve()
        with sync_playwright() as playwright:
            browser = playwright.chromium.launch()
            context, page, errors = self.open(browser, base, 1280, 800)
            box = page.locator('.agenda-next')
            expect(box.locator('strong')).to_have_text('Ana Próxima Ficticia')
            expect(box.locator('.agenda-next-when')).to_contain_text('Hoy ·')
            expect(box.locator('.agenda-next-count')).to_have_text(re.compile(r'En (39|40) min'))
            expect(box).to_have_attribute('data-tone', 'near')
            self.assertNotIn('Cancelada', box.inner_text())
            # Resaltado en la lista y en el día.
            row = page.locator('#agenda-c%d' % nearest)
            expect(row).to_have_class(re.compile('agenda-is-next'))
            expect(row.locator('.agenda-next-tag')).to_have_text('Próxima')
            expect(page.locator('#agenda-c%d' % later)).not_to_have_class(re.compile('agenda-is-next'))
            self.assertEqual(page.locator('.agenda-is-next').count(), 1)
            page.locator('.agenda-view[data-view=day]').click()
            expect(page.locator('.agenda-daycard[data-key="c%d"]' % nearest)).to_have_class(re.compile('agenda-is-next'))
            page.locator('.agenda-view[data-view=week]').click()
            expect(page.locator('.agenda-chip[data-key="c%d"]' % nearest)).to_have_class(re.compile('agenda-is-next'))
            # «Abrir cita» abre la ficha de esa cita.
            box.get_by_role('button', name='Abrir cita').click()
            dialog = page.locator('dialog.apx-dialog')
            expect(dialog.locator('.apx-head')).to_contain_text('Ana Próxima Ficticia')
            page.keyboard.press('Escape')
            expect(dialog).to_be_hidden()
            # WhatsApp abre el centro con vista previa: nunca envía solo.
            box.get_by_role('button', name='WhatsApp').click()
            expect(page.locator('dialog[open]')).to_contain_text('WhatsApp')
            page.wait_for_timeout(500)
            self.assertEqual([s for s in self.sent if '/messages' in s[1]], [])
            self.assertEqual(errors, [])
            context.close()
            browser.close()
        self.assertTrue(cancelled and done)

    def test_states_in_progress_and_soon(self):
        soon = self.make(status='confirmada', hours=10 / 60, name='Cliente Pronto Ficticio')
        started = self.make(status='reprogramada', hours=-10 / 60, name='Cliente En Curso Ficticio')
        base = self.serve()
        with sync_playwright() as playwright:
            browser = playwright.chromium.launch()
            context, page, errors = self.open(browser, base, 1280, 800)
            box = page.locator('.agenda-next')
            expect(box.locator('strong')).to_have_text('Cliente En Curso Ficticio')         # la que está en curso va primero
            expect(box.locator('.agenda-next-count')).to_have_text(re.compile(r'En curso · termina en (49|50) min'))
            expect(box).to_have_attribute('data-tone', 'now')
            with app.connect() as c:
                c.execute("UPDATE appointments SET status='completada' WHERE id=?", (started,)); c.commit()
            page.reload()
            expect(box.locator('strong')).to_have_text('Cliente Pronto Ficticio')
            expect(box.locator('.agenda-next-count')).to_have_text(re.compile(r'En (9|10) min'))
            expect(box).to_have_attribute('data-tone', 'soon')
            self.assertEqual(errors, [])
            context.close()
            browser.close()
        self.assertTrue(soon)

    def test_empty_state_and_responsive(self):
        base = self.serve()
        with sync_playwright() as playwright:
            browser = playwright.chromium.launch()
            context, page, errors = self.open(browser, base, 1280, 800)
            expect(page.locator('.agenda-next')).to_have_attribute('data-tone', 'none')
            expect(page.locator('.agenda-next')).to_contain_text('No hay citas próximas registradas.')
            context.close()
            self.make(status='confirmada', hours=26, name='Cliente Ficticia Con Un Nombre Muy Largo Para Probar El Ajuste')
            for width, height in ((1280, 800), (768, 1024), (390, 844), (320, 640)):
                with self.subTest(width=width):
                    context, page, errors = self.open(browser, base, width, height)
                    box = page.locator('.agenda-next')
                    expect(box.locator('.agenda-next-count')).to_have_text(re.compile(r'^(Mañana|En \d+ h( \d+ min)?)$'))
                    overflow = page.evaluate("()=>{const n=document.querySelector('.agenda-next'),r=n.getBoundingClientRect();return [document.documentElement.scrollWidth>innerWidth,...[...n.querySelectorAll('*')].filter(x=>x.getClientRects().length&&x.getBoundingClientRect().right>r.right+1).map(x=>x.className)]}")
                    self.assertEqual(overflow, [False])
                    for b in box.locator('button').all():
                        self.assertGreaterEqual(b.bounding_box()['height'], 36)        # mismo alto que los demás botones del módulo
                    if SHOTS:
                        box.screenshot(path=os.path.join(SHOTS, 'agenda-proxima-%d.png' % width))
                    self.assertEqual(errors, [])
                    context.close()
            browser.close()


if __name__ == '__main__':
    unittest.main()
