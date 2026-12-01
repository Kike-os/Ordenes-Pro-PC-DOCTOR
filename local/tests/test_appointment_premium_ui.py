"""Appointment Management Premium 2.0 en el navegador: ficha compacta y WhatsApp directo con Meta simulado. Chromium, datos ficticios."""
from http.server import ThreadingHTTPServer
import os
from threading import Thread
import unittest

import app
import appointment_whatsapp as aw
import test_appointment_premium as tap

try:
    from playwright.sync_api import sync_playwright, expect
except ImportError:
    sync_playwright = None


@unittest.skipUnless(sync_playwright, 'Playwright no está instalado')
class AppointmentPremiumUiTests(unittest.TestCase):
    setUpClass, setUp = classmethod(tap.Base.setUpClass.__func__), tap.Base.setUp
    request, login, meta, make, post = tap.Base.request, tap.Base.login, tap.Base.meta, tap.Base.make, tap.Base.post

    def test_compact_window_actions_and_direct_whatsapp(self):
        confirmed = self.make(name='Cliente Ficticio De Nombre Bastante Largo Para Probar')
        missed = self.make(status='no_asistio', hours=-20)
        with app.connect() as c:
            for n in range(6):
                c.execute("INSERT INTO appointment_events(appointment_id,event,created_at,detail) VALUES (?,'note',?,?)", (confirmed, '2026-11-2%dT10:00:00-05:00' % n, 'Nota ficticia %d' % n))
            c.execute("INSERT INTO appointment_mail(appointment_id,kind,generation,recipient,result,detail,created_at) VALUES (?,'confirmation',1,'cliente@example.invalid','failed','Falló el paso «envío» del correo (Ficticio).','2026-11-30T10:00:00-05:00')", (confirmed,))
            c.commit()
        server = ThreadingHTTPServer(('127.0.0.1', 0), app.Handler)
        Thread(target=server.serve_forever, daemon=True).start()
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)
        base = f'http://127.0.0.1:{server.server_port}'
        os.environ['APP_URL'] = base
        self.templates = [t for t in self.templates if t['name'] != aw.name_of('recordatorio')]
        shots = os.getenv('CITAS_CAPTURE_DIR')
        with sync_playwright() as playwright:
            browser = playwright.chromium.launch()
            for width, height in ((1280, 800), (768, 1024), (390, 844), (320, 640)):
                with self.subTest(width=width):
                    context = browser.new_context(viewport={'width': width, 'height': height})
                    name, value = self.cookie.split('=', 1)
                    context.add_cookies([{'name': name, 'value': value, 'url': base}])
                    page = context.new_page()
                    errors = []
                    page.on('pageerror', lambda error: errors.append(str(error)))
                    page.goto(base + '/')
                    page.wait_for_function("typeof openAgendaAppointment==='function'&&document.body.dataset.page==='dashboard'")
                    page.evaluate('id=>{openAgendaAppointment(id);}', confirmed)
                    dialog = page.locator('dialog.apx-dialog')
                    expect(dialog.locator('.apx-head')).to_contain_text('Cliente Ficticio')
                    size = dialog.evaluate("d=>{const b=d.getBoundingClientRect(),i=d.querySelector('.apx');return {w:b.width,h:b.height,x:d.scrollWidth-d.clientWidth,ix:i.scrollWidth-i.clientWidth,head:d.querySelector('.dialog-heading').getBoundingClientRect().top-b.top};}")
                    self.assertLessEqual(size['h'], height * .88 + 2)
                    self.assertLessEqual(size['x'], 0)
                    self.assertLessEqual(size['ix'], 0)
                    # Los datos principales se ven completos (no se colapsan al faltar alto).
                    self.assertEqual(dialog.evaluate("d=>[...d.querySelectorAll('.apx>*')].filter(n=>n.scrollHeight>n.clientHeight+2||n.getBoundingClientRect().height<14).map(n=>n.className)"), [])
                    self.assertGreater(dialog.locator('.apx-facts').first.bounding_box()['height'], 60)
                    if width == 1280:
                        self.assertTrue(740 <= size['w'] <= 820, size)
                    for button in dialog.locator('.apx-actions>.apx-btn').all():
                        self.assertTrue(34 <= button.bounding_box()['height'] <= (38 if width > 420 else 56), button.inner_text())
                    self.assertEqual(dialog.locator('a[href*="wa.me"], a[href*="whatsapp.com"]').count(), 0)
                    # Historial: tres y completo.
                    self.assertEqual(dialog.locator('.apx-timeline li:visible').count(), 3)
                    dialog.locator('.apx-more').click()
                    self.assertGreaterEqual(dialog.locator('.apx-timeline li:visible').count(), 6)
                    dialog.locator('.apx').evaluate('n=>n.scrollTo(0,9999)')
                    top = dialog.evaluate("d=>d.querySelector('.dialog-heading').getBoundingClientRect().top-d.getBoundingClientRect().top")
                    self.assertAlmostEqual(top, size['head'], delta=1)   # encabezado fijo
                    dialog.locator('.apx').evaluate('n=>n.scrollTo(0,0)')
                    expect(dialog.get_by_role('button', name='Reintentar correo')).to_be_visible()
                    if shots:
                        page.screenshot(path=os.path.join(shots, f'cita-{width}.png'))
                    # Menú secundario: lo destructivo no está a la vista; Escape lo cierra sin cerrar la ventana.
                    expect(dialog.get_by_role('button', name='Eliminar cita')).to_be_hidden()
                    dialog.locator('.apx-menu summary').click()
                    expect(dialog.get_by_role('button', name='Eliminar cita')).to_be_visible()
                    box = dialog.locator('.apx-menu-list').bounding_box()
                    self.assertGreaterEqual(box['x'], 0)
                    self.assertLessEqual(box['x'] + box['width'], width)
                    page.keyboard.press('Escape')
                    expect(dialog.get_by_role('button', name='Eliminar cita')).to_be_hidden()
                    expect(dialog).to_be_visible()
                    # WhatsApp interno.
                    dialog.get_by_role('button', name='WhatsApp Business').click()
                    wa = page.locator('dialog.wac-dialog')
                    expect(wa.locator('.wac-bubble')).to_contain_text('Hola Cliente')
                    expect(wa.locator('.wac-phone')).to_contain_text('+593991234567')
                    self.assertEqual(wa.locator('select').count(), 1)          # solo el tipo de mensaje: no hay selector de plantilla
                    self.assertNotIn('Plantilla aprobada', wa.inner_text())
                    expect(wa.locator('.wac-hint')).to_have_text('El sistema seleccionará automáticamente la plantilla aprobada según el tipo de mensaje.')
                    b = wa.evaluate("d=>{const r=d.getBoundingClientRect(),i=d.querySelector('.wac');return {w:r.width,h:r.height,x:d.scrollWidth-d.clientWidth,ix:i.scrollWidth-i.clientWidth,bad:[...i.children].filter(n=>n.scrollHeight>n.clientHeight+2).map(n=>n.className),select:i.querySelector('select').getBoundingClientRect().height,buttons:[...d.querySelectorAll('.wac-foot .apx-btn')].map(n=>n.getBoundingClientRect().height)};}")
                    self.assertLessEqual(max(b['x'], b['ix']), 0)
                    self.assertEqual(b['bad'], [])
                    self.assertLessEqual(b['h'], height * .85 + 2)
                    self.assertTrue(36 <= b['select'] <= 38 and all(34 <= n <= 38 for n in b['buttons']), b)
                    if width == 1280:
                        self.assertTrue(800 <= b['w'] <= 860, b)
                    wa.locator('select').select_option('recordatorio')
                    expect(wa.locator('.wac-warn')).to_have_text('No existe una plantilla aprobada disponible para este tipo de mensaje.')
                    expect(wa.get_by_role('button', name='Enviar por WhatsApp')).to_be_disabled()
                    wa.locator('select').select_option('confirmacion')
                    expect(wa.locator('.wac-bubble')).to_contain_text('está confirmada')
                    if shots:
                        page.screenshot(path=os.path.join(shots, f'wa-{width}.png'))
                    if width == 1280:
                        send = wa.get_by_role('button', name='Enviar por WhatsApp')
                        expect(send).to_be_enabled()
                        send.click()
                        page.get_by_role('button', name='Enviar mensaje').click()
                        expect(wa.locator('.wac-status')).to_contain_text('Aceptado por Meta')
                        wa.locator('.wac-fold>summary').click()
                        expect(wa.locator('.wac-pill').first).to_have_text('Aceptado por Meta')
                        wa.locator('.wac-tech summary').first.click()
                        expect(wa.locator('.wac-tech').first).to_contain_text('pcdoctor_cita_confirmacion_v1')
                        expect(send).to_be_disabled()
                        self.assertEqual(len(self.sent), 1)
                        if shots:
                            page.screenshot(path=os.path.join(shots, 'wa-historial-1280.png'))
                    wa.get_by_role('button', name='Cerrar').last.click()
                    self.assertEqual(errors, [])
                    if width == 1280:
                        expect(dialog.first.locator('.wan-title').filter(has_text='Confirmación de cita')).to_be_visible()
                        expect(page.locator('dialog.wac-dialog')).to_have_count(0)
                        page.keyboard.press('Escape')
                        expect(page.locator('dialog.apx-dialog')).to_have_count(0)
                        page.evaluate('id=>{openAgendaAppointment(id);}', missed)
                        gone = page.locator('dialog.apx-dialog')
                        expect(gone.locator('.apx-adi')).to_contain_text('El cliente no asistió')
                        for label in ('Reactivar cita', 'Reprogramar', 'Enviar enlace de reagendamiento', 'WhatsApp Business', 'Editar cita'):
                            expect(gone.get_by_role('button', name=label)).to_be_visible()
                        if shots:
                            page.screenshot(path=os.path.join(shots, 'inasistencia-1280.png'))
                        gone.get_by_role('button', name='Reactivar cita').click()
                        page.locator('dialog').last.get_by_role('button', name='Reactivar cita').click()
                        page.wait_for_timeout(600)
                    context.close()
            browser.close()
        self.assertEqual(len(self.sent), 1)


if __name__ == '__main__':
    unittest.main()
