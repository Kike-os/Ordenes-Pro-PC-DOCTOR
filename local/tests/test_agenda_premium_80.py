"""Agenda de Citas Premium 8.0 · horarios ocupados (solo la hora), calendario, horarios en botones, tarjetas de equipo, horarios de
atención desplegables, ayuda de ADI, confirmación con «Corregir» y «Nueva cita» en dos columnas con resumen. Base temporal y datos
ficticios; WhatsApp de Meta simulado. No se envía nada real."""
from datetime import timedelta
from pathlib import Path
import re
import unittest

import app
import appointments
import test_agenda_pro_30 as tap30

try:
    from playwright.sync_api import sync_playwright, expect
except ImportError:
    sync_playwright = None

ROOT = Path(__file__).resolve().parents[1]
OVERFLOW = "() => document.documentElement.scrollWidth > innerWidth + 1"


class BusySlotTests(tap30.AgendaNextTests):
    test_next_appointment_countdown_and_highlight = None

    def future_day(self):
        with app.connect() as c:
            for offset in range(1, 10):
                day = (self.now + timedelta(days=offset)).date().isoformat()
                if appointments.available_slots(c, day, 'diagnostico'):
                    return day
        self.skipTest('Sin días con horario de atención en la base de prueba')

    def test_busy_and_free_never_overlap_and_cover_the_hours(self):
        day = self.future_day()
        with app.connect() as c:
            free = [s['time'] for s in appointments.available_slots(c, day, 'diagnostico')]
            busy = appointments.busy_slots(c, day, 'diagnostico')
        self.assertFalse(set(free) & set(busy))
        self.assertTrue(all(re.fullmatch(r'\d{2}:\d{2}', t) for t in busy))
        # Al ocupar todos los técnicos de una hora libre, esa hora pasa a «ocupada» y deja de ofrecerse.
        target = free[3]
        with app.connect() as c:
            staff = [r[0] for r in c.execute("SELECT id FROM users WHERE active=1 AND role IN ('administrador','tecnico') ORDER BY id")]
        start = appointments.datetime.combine(appointments.date.fromisoformat(day), appointments.datetime.strptime(target, '%H:%M').time(), appointments.TZ)
        hours = (start - self.now).total_seconds() / 3600
        for n, tech in enumerate(staff):
            aid = self.make(status='confirmada', hours=hours, name='Ocupa Ficticio %d' % n)
            with app.connect() as c:
                c.execute('UPDATE appointments SET technician_id=? WHERE id=?', (tech, aid)); c.commit()
        with app.connect() as c:
            free2 = [s['time'] for s in appointments.available_slots(c, day, 'diagnostico')]
            busy2 = appointments.busy_slots(c, day, 'diagnostico')
        self.assertNotIn(target, free2)
        self.assertIn(target, busy2)
        self.assertFalse(set(free2) & set(busy2))

    def test_public_and_staff_api_return_only_times(self):
        day = self.future_day()
        public = self.request('/api/public/appointments/availability?date=%s&service=diagnostico' % day)
        self.assertEqual(public['status'], 200)
        self.assertEqual(set(public['body']), {'slots', 'busy', 'holiday'})
        self.assertTrue(all(isinstance(t, str) for t in public['body']['busy']))
        staff = self.request('/api/appointments/availability?date=%s&service=diagnostico' % day, cookie=self.cookie)
        self.assertEqual(set(staff['body']), {'slots', 'busy'})
        hours = self.request('/api/public/hours')['body']
        self.assertEqual(set(hours['place']), {'address', 'city', 'whatsapp'})


class StaticTests(unittest.TestCase):
    def test_shared_component_is_served_and_loaded(self):
        self.assertIn('/static/booking-premium.js', (ROOT / 'templates/appointments.html').read_text(encoding='utf-8'))
        self.assertIn('/static/booking-premium.js', (ROOT / 'templates/dashboard.html').read_text(encoding='utf-8'))
        self.assertIn("'/static/booking-premium.js':'booking-premium.js'", (ROOT / 'app.py').read_text(encoding='utf-8'))
        css = (ROOT / 'static/app.css').read_text(encoding='utf-8')
        for token in ('#071121', '#0d1b30', '#091526', '#304967', '#1265f5', '#34d399', '#ff75b8', '#f8fafc', '#a5b4cc'):
            self.assertIn(token, css)


@unittest.skipUnless(sync_playwright, 'Playwright no está instalado')
class PortalBrowser(tap30.AgendaNextTests):
    test_next_appointment_countdown_and_highlight = None

    def portal(self, browser, base, width, height):
        context = browser.new_context(viewport={'width': width, 'height': height}, reduced_motion='reduce')
        page = context.new_page()
        errors = []
        page.on('pageerror', lambda e: errors.append(str(e)))
        page.goto(base + '/citas')
        expect(page.locator('.bk-devices .bk-device').first).to_be_attached()
        return context, page, errors

    def test_guided_steps_with_cards_calendar_and_slots(self):
        base = self.serve()
        with sync_playwright() as playwright:
            browser = playwright.chromium.launch()
            for width, height in ((1366, 768), (1920, 1080), (390, 844), (320, 640)):
                with self.subTest(width=width):
                    context, page, errors = self.portal(browser, base, width, height)
                    # Horarios de atención: desplegable cerrado con el estado actual en el resumen.
                    hours = page.locator('#booking-hours')
                    expect(hours).to_be_visible()
                    expect(page.locator('#booking-hours-state')).not_to_be_empty()
                    self.assertFalse(hours.evaluate('d => d.open'))
                    expect(page.locator('#public-hours')).to_be_hidden()
                    hours.locator('summary').click()
                    expect(page.locator('#public-hours')).to_be_visible()
                    # Paso 1.
                    page.fill('input[name=name]', 'Ana Ficticia Prueba')
                    page.fill('input[name=identification]', '1710034065')
                    page.locator('.pi-number').first.fill('0991234567')
                    page.locator('#booking-next').click()
                    # Paso 2: tarjeta de equipo → select real; «Otros equipos» abre la lista completa.
                    cards = page.locator('.bk-device')
                    expect(cards.first).to_be_visible()
                    cards.filter(has_text='Impresora').click()
                    self.assertEqual(page.locator('select[name=device_type]').input_value(), 'impresora')
                    expect(cards.filter(has_text='Impresora')).to_have_attribute('aria-checked', 'true')
                    cards.filter(has_text='Otros equipos').click()
                    expect(page.locator('select[name=device_type]')).to_be_visible()
                    page.select_option('select[name=device_type]', 'monitor')
                    expect(cards.filter(has_text='Otros equipos')).to_have_attribute('aria-checked', 'true')
                    nudge = page.locator('.adi-nudge-close')  # la invitación de ADI se cierra como lo haría la persona
                    if nudge.count() and nudge.first.is_visible():
                        nudge.first.click()
                    cards.filter(has_text='Portátil').click()
                    expect(page.locator('select[name=device_type]')).to_be_hidden()
                    page.locator('.service-option').first.click()
                    page.fill('textarea[name=description]', 'No enciende (prueba ficticia).')
                    page.locator('#booking-next').click()
                    # Paso 3: calendario → fecha real; botones → hora real.
                    days = page.locator('.bk-cal-day:not(:disabled)')
                    expect(days.first).to_be_visible()
                    picked = ''
                    for i in range(min(days.count(), 8)):
                        days.nth(i).click()
                        page.wait_for_timeout(500)
                        if page.locator('.bk-slot:not(:disabled)').count():
                            picked = days.nth(i).get_attribute('data-date')
                            break
                    self.assertTrue(picked)
                    self.assertEqual(page.locator('input[name=date]').input_value(), picked)
                    slot = page.locator('.bk-slot:not(:disabled)').nth(1)
                    time = slot.get_attribute('data-time')
                    slot.click()
                    self.assertEqual(page.locator('select[name=time]').input_value(), time)
                    expect(slot).to_have_attribute('aria-checked', 'true')
                    self.assertFalse(page.evaluate(OVERFLOW))
                    page.locator('#booking-next').click()
                    # Paso 4: «Corregir» vuelve al paso del dato.
                    edit = page.locator('#booking-summary .bk-edit').first
                    expect(edit).to_be_visible()
                    edit.click()
                    expect(page.locator('.booking-panel[data-panel="0"]')).to_be_visible()
                    self.assertFalse(page.evaluate(OVERFLOW))
                    self.assertEqual(errors, [])
                    context.close()
            browser.close()

    def test_adi_help_opens_assistant_without_sending(self):
        base = self.serve()
        with sync_playwright() as playwright:
            browser = playwright.chromium.launch()
            context, page, errors = self.portal(browser, base, 1366, 768)
            page.locator('#booking-adi-help').click()
            expect(page.locator('#adi-panel')).to_be_visible()
            expect(page.locator('#adi-input')).to_have_value(re.compile(r'servicio|horarios|agendo'))
            self.assertEqual(errors, [])
            context.close()
            browser.close()


@unittest.skipUnless(sync_playwright, 'Playwright no está instalado')
class AdminBrowser(tap30.AgendaNextTests):
    test_next_appointment_countdown_and_highlight = None

    def test_two_columns_summary_and_registration(self):
        self.make(status='confirmada', hours=30, name='Ana Ficticia')
        base = self.serve()
        with sync_playwright() as playwright:
            browser = playwright.chromium.launch()
            for width, height in ((1366, 768), (1920, 1080), (390, 844)):
                with self.subTest(width=width):
                    context, page, errors = self.open(browser, base, width, height)
                    page.locator('.agenda-pro button', has_text='Nueva cita').first.click()
                    dialog = page.locator('dialog.bk-admin-dialog')
                    expect(dialog).to_be_visible()
                    main, side = dialog.locator('.bk-admin-main').bounding_box(), dialog.locator('.bk-admin-side').bounding_box()
                    if width >= 1366:
                        self.assertGreater(side['x'], main['x'] + main['width'] - 2)  # dos columnas
                        self.assertAlmostEqual(main['width'] / (main['width'] + side['width']), 0.64, delta=0.03)
                    else:
                        self.assertGreaterEqual(side['y'], main['y'] + main['height'] - 2)  # una columna
                    foot = dialog.locator('.booking-foot').bounding_box()
                    self.assertLessEqual(foot['y'] + foot['height'], height)  # acciones visibles
                    state = dialog.locator('.bk-summary-state')
                    expect(state).to_have_attribute('data-state', 'idle')
                    dialog.locator('[name=name]').fill('Luis Ficticio Prueba')
                    dialog.locator('.pi-number').first.fill('0991234568')
                    dialog.locator('.bk-device', has_text='Portátil').click()
                    dialog.locator('.service-option').first.click()
                    days = dialog.locator('.bk-cal-day:not(:disabled)')
                    for i in range(min(days.count(), 8)):
                        days.nth(i).click()
                        page.wait_for_timeout(500)
                        if dialog.locator('.bk-slot:not(:disabled)').count():
                            break
                    slot = dialog.locator('.bk-slot:not(:disabled)').first
                    slot.click()
                    expect(state).to_have_attribute('data-state', 'ok')
                    summary = dialog.locator('.bk-summary').inner_text()
                    self.assertIn('Portátil', summary)
                    self.assertIn('Hora de finalización', summary)
                    self.assertNotIn('Sin elegir', summary.split('Hora de finalización')[1].split('\n')[1])
                    self.assertFalse(page.evaluate(OVERFLOW))
                    if width == 1366:
                        dialog.locator('[name=description]').fill('Pantalla rota (prueba ficticia).')
                        terms = dialog.locator('[name=terms_accept]')
                        if terms.is_enabled():
                            terms.check()
                            dialog.locator('[name=id_last4]').fill('4065')
                            with app.connect() as c:
                                before = c.execute('SELECT COUNT(*) FROM appointments').fetchone()[0]
                            dialog.locator('.booking-foot .primary').click()
                            expect(dialog).to_be_hidden(timeout=15000)
                            with app.connect() as c:
                                self.assertEqual(c.execute('SELECT COUNT(*) FROM appointments').fetchone()[0], before + 1)
                    self.assertEqual(errors, [])
                    context.close()
            browser.close()


if __name__ == '__main__':
    unittest.main()
