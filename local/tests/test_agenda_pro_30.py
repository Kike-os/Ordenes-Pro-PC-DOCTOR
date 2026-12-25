"""Agenda Pro 3.0 · F1: próxima cita con cuenta regresiva, acceso a WhatsApp Business (sin envío automático) y resaltado en las vistas.
Chromium, base temporal y datos ficticios; WhatsApp de Meta simulado."""
from http.server import ThreadingHTTPServer
import os
import re
from datetime import timedelta
from threading import Thread
import unittest

import app
import test_adi_config_80
import test_app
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


@unittest.skipUnless(sync_playwright, 'Playwright no está instalado')
class AgendaFreeSlotsTests(AgendaNextTests):
    test_next_appointment_countdown_and_highlight = test_states_in_progress_and_soon = test_empty_state_and_responsive = None

    def open_days(self):
        """Atención ficticia todo el día, hoy y mañana (aunque sean feriados), y un feriado ficticio dentro de 10 días."""
        today = app.reception_now().date()
        with app.connect() as c:
            c.execute("UPDATE appointment_hours SET start_time='06:00',end_time='23:45',enabled=1")
            for offset in (0, 1):
                day = (today + timedelta(days=offset)).isoformat()
                c.execute("INSERT INTO appointment_holidays(day,label,mode,open_time,close_time,scope) VALUES (?,?,'especial','06:00','23:45','otro') "
                          "ON CONFLICT(day) DO UPDATE SET mode='especial',open_time='06:00',close_time='23:45',hidden=0", (day, 'Atención ficticia'))
            c.execute("INSERT INTO appointment_holidays(day,label,mode,scope) VALUES (?,'Feriado Ficticio','cerrado','otro') ON CONFLICT(day) DO UPDATE SET label='Feriado Ficticio',mode='cerrado',hidden=0",
                      ((today + timedelta(days=10)).isoformat(),))
            c.commit()
        return today

    def test_free_slots_open_booking_with_time(self):
        today = self.open_days()
        tomorrow = (today + timedelta(days=1)).isoformat()
        base = self.serve()
        with sync_playwright() as playwright:
            browser = playwright.chromium.launch()
            context, page, errors = self.open(browser, base, 1280, 800)
            panel = page.locator('.agenda-free')
            expect(panel.locator('h3')).to_have_text('Horarios libres')
            expect(panel.locator('.agenda-free-tab[aria-pressed=true]')).to_have_text('Hoy')
            expect(panel.locator('.agenda-free-list')).not_to_contain_text('Consultando')
            panel.locator('.agenda-free-tab', has_text='Mañana').click()
            expect(panel.locator('.agenda-free-tab[aria-pressed=true]')).to_have_text('Mañana')
            expect(panel.locator('.agenda-free-count')).to_have_text(re.compile(r'^\d+ horarios libres$'))
            expect(panel.locator('.agenda-free-slot:visible')).to_have_count(6)          # Agenda Premium 9.0: seis visibles
            total = int(panel.locator('.agenda-free-count').inner_text().split()[0])
            panel.locator('.agenda-free-more').click()
            expect(panel.locator('.agenda-free-slot:visible')).to_have_count(total)
            first = panel.locator('.agenda-free-slot').first
            self.assertEqual(first.inner_text(), '06:00')
            first.click()
            dialog = page.locator('dialog.booking-dialog')
            expect(dialog).to_be_visible()
            expect(dialog.locator('[name=date]')).to_have_value(tomorrow)
            expect(dialog.locator('[name=time]')).to_have_value('06:00')
            # Cerrar sin cambios no pide confirmación (los datos precargados no cuentan como cambios).
            page.keyboard.press('Escape')
            expect(dialog).to_have_count(0)
            # El panel muestra exactamente la disponibilidad del servidor (misma regla que «Nueva cita»).
            service = panel.locator('.agenda-free-service').input_value()
            r = self.request('/api/appointments/availability?date=%s&service=%s' % (tomorrow, service), cookie=self.cookie)
            self.assertEqual(r['status'], 200, r)
            self.assertEqual(panel.locator('.agenda-free-slot').all_inner_texts(), [x['time'] for x in r['body']['slots']])
            self.assertEqual(errors, [])
            context.close()
            browser.close()

    def test_holidays_compact_panel_and_responsive(self):
        """Agenda Premium 9.0: tarjeta compacta con el próximo feriado; el resto se abre en un panel lateral que no desplaza la tabla."""
        self.open_days()
        base = self.serve()
        with sync_playwright() as playwright:
            browser = playwright.chromium.launch()
            for width, height in ((1280, 800), (768, 1024), (390, 844), (320, 640)):
                with self.subTest(width=width):
                    context, page, errors = self.open(browser, base, width, height)
                    fold = page.locator('.agenda-fold')
                    if width < 1100:                                                # plegable en tableta y móvil
                        expect(fold).not_to_have_attribute('open', '')
                        fold.locator('.agenda-fold-sum').click()
                    feasts = page.locator('.agenda-tools .agenda-holidays')
                    expect(feasts).to_be_visible()
                    expect(feasts.locator('.feast-summary')).to_contain_text('Próximo:')
                    expect(feasts.locator('.feast-list .feast-card')).to_have_count(1)    # sin lista expandida permanente
                    expect(page.locator('.agenda-free-list')).not_to_contain_text('Consultando')
                    table_box = page.evaluate("()=>{const b=document.querySelector('.agenda-body').getBoundingClientRect(),w=document.querySelector('.agenda-v9').getBoundingClientRect();return [Math.round(b.left-w.left),Math.round(b.top-w.top),Math.round(b.width),Math.round(b.height)]}")       # posición dentro del módulo
                    feasts.locator('.feast-more').click()
                    drawer = page.locator('dialog.agenda-drawer')
                    expect(drawer).to_be_visible()
                    self.assertGreaterEqual(drawer.locator('.feast-card').count(), 2)
                    self.assertEqual(page.evaluate("()=>{const b=document.querySelector('.agenda-body').getBoundingClientRect(),w=document.querySelector('.agenda-v9').getBoundingClientRect();return [Math.round(b.left-w.left),Math.round(b.top-w.top),Math.round(b.width),Math.round(b.height)]}"), table_box)              # el panel no desplaza la tabla
                    page.keyboard.press('Escape')
                    expect(drawer).to_have_count(0)
                    expect(feasts.locator('.feast-more')).to_be_focused()
                    overflow = page.evaluate("()=>{const t=document.querySelector('.agenda-tools'),r=t.getBoundingClientRect();return [document.documentElement.scrollWidth>innerWidth,...[...t.querySelectorAll('*')].filter(x=>x.getClientRects().length&&x.getBoundingClientRect().right>r.right+1).map(x=>x.className)]}")
                    self.assertEqual(overflow, [False])
                    if SHOTS:
                        page.locator('.agenda-tools').screenshot(path=os.path.join(SHOTS, 'agenda-herramientas-%d.png' % width))
                    self.assertEqual(errors, [])
                    context.close()
            browser.close()


@unittest.skipUnless(sync_playwright, 'Playwright no está instalado')
class AgendaSideCalendarTests(AgendaNextTests):
    test_next_appointment_countdown_and_highlight = test_states_in_progress_and_soon = test_empty_state_and_responsive = None

    def test_side_calendar_and_views(self):
        aid = self.make(status='confirmada', hours=48, name='Cliente Calendario Ficticio')
        self.make(status='cancelada', hours=48, name='Cliente Cancelado Ficticio')
        with app.connect() as c:
            start = c.execute('SELECT starts_at FROM appointments WHERE id=?', (aid,)).fetchone()[0]
        day = start[:10]
        base = self.serve()
        with sync_playwright() as playwright:
            browser = playwright.chromium.launch()
            context, page, errors = self.open(browser, base, 1280, 800)
            for view in ('list', 'day', 'week', 'month'):
                self.assertEqual(page.locator('.agenda-view[data-view=%s] svg' % view).count(), 1)
            toggle = page.locator('.agenda-side-toggle')
            expect(toggle).to_have_attribute('aria-expanded', 'false')
            expect(page.locator('#agenda-side')).to_be_hidden()                # desplegable: cerrado al entrar
            toggle.click()
            side = page.locator('#agenda-side')
            expect(side).to_be_visible()
            expect(toggle).to_have_attribute('aria-expanded', 'true')
            if side.locator('.agenda-side-day[data-busy=true]').count() == 0:   # la cita puede caer el mes siguiente
                side.get_by_role('button', name='Mes siguiente').click()
            cell = side.locator('.agenda-side-day[data-busy=true]')
            expect(cell).to_have_count(1)                                       # la cancelada no cuenta
            expect(cell.locator('i')).to_have_text('1')
            self.assertIn('1 cita', cell.get_attribute('aria-label'))
            cell.click()
            expect(page.locator('.agenda-view[data-view=day]')).to_have_attribute('aria-pressed', 'true')
            expect(page.locator('.agenda-daycard', has_text='Cliente Calendario Ficticio')).to_be_visible()
            expect(side.locator('.agenda-side-day[aria-pressed=true]')).to_be_focused()
            box = page.locator('.agenda-body').bounding_box()
            self.assertLess(box['x'] + box['width'], side.bounding_box()['x'])  # en escritorio queda al lado del listado
            # Escape cierra el panel y devuelve el foco al botón; la preferencia se recuerda al volver.
            page.keyboard.press('Escape')
            expect(side).to_be_hidden()
            expect(toggle).to_be_focused()
            toggle.click()
            page.reload()
            expect(page.locator('#agenda-side')).to_be_visible(timeout=15000)
            expect(page.locator('.agenda-side-day[aria-current=date]')).to_have_count(1)     # al volver, la agenda abre en hoy
            for width, height in ((1024, 768), (768, 1024), (390, 844), (320, 640)):
                page.set_viewport_size({'width': width, 'height': height})
                with self.subTest(width=width):
                    overflow = page.evaluate("()=>{const m=document.querySelector('.agenda-pro'),r=m.getBoundingClientRect();return [document.documentElement.scrollWidth>innerWidth,...[...document.querySelectorAll('.agenda-sub *,.agenda-side *')].filter(x=>x.getClientRects().length&&x.getBoundingClientRect().right>r.right+1).map(x=>x.className)]}")
                    self.assertEqual(overflow, [False])
                    if width <= 1100:                                        # en tableta y móvil va encima del listado
                        self.assertLess(page.locator('#agenda-side').bounding_box()['y'], page.locator('.agenda-body').bounding_box()['y'])
                    if SHOTS:
                        page.screenshot(path=os.path.join(SHOTS, 'agenda-calendario-%d.png' % width), full_page=False)
            self.assertEqual(errors, [])
            context.close()
            browser.close()


class AgendaClientHistoryTests(unittest.TestCase):
    """F4: historial del cliente en la ficha de la cita y aviso de ADI 15 minutos antes."""
    setUpClass, setUp = classmethod(tap.Base.setUpClass.__func__), tap.Base.setUp
    request, login, meta, make = tap.Base.request, tap.Base.login, tap.Base.meta, tap.Base.make
    order_data = test_app.SecurityTests.order_data

    def order(self, n, ident):
        data = self.order_data({'client': 'Cliente Historial Ficticio', 'identification': ident, 'brand': 'Lenovo', 'model': 'IdeaPad %d' % n,
                                'problem': 'Falla ficticia %d' % n, 'request_key': 'agenda-pro-30-hist-%d' % n})
        r = self.request('/api/orders', data, cookie=self.cookie, csrf=self.csrf)
        self.assertEqual(r['status'], 201, r)
        return r['body']['id']

    def test_history_only_for_linked_or_unique_client(self):
        ident = test_adi_config_80.cedula(4321)
        ids = [self.order(n, ident) for n in range(6)]
        with app.connect() as c:
            client = c.execute('SELECT id FROM clients WHERE identification=?', (ident,)).fetchone()[0]
        linked = self.make(name='Cliente Historial Ficticio')
        by_ident = self.make(name='Otro Nombre Ficticio')
        phone_only = self.make(name='Cliente Historial Ficticio', phone='+593991234567')
        with app.connect() as c:
            c.execute('UPDATE appointments SET client_id=? WHERE id=?', (client, linked))
            c.execute('UPDATE appointments SET identification=? WHERE id=?', (ident, by_ident))
            c.commit()
        for aid in (linked, by_ident):
            r = self.request('/api/appointments/%d' % aid, cookie=self.cookie)
            self.assertEqual(r['status'], 200, r)
            hist = r['body']['appointment']['client_history']
            self.assertEqual(hist['client'], {'id': client, 'name': 'Cliente Historial Ficticio'})
            self.assertEqual(hist['total'], 6)
            self.assertEqual([o['id'] for o in hist['orders']], ids[::-1][:5])     # las 5 más recientes
            self.assertRegex(hist['orders'][0]['date'], r'^\d{4}-\d{2}-\d{2}$')
            self.assertEqual(hist['orders'][0]['model'], 'IdeaPad 5')
        r = self.request('/api/appointments/%d' % phone_only, cookie=self.cookie)
        self.assertEqual(r['body']['appointment']['client_history'], {'client': None, 'total': 0, 'orders': []})   # nunca por teléfono o nombre

    def test_adi_notice_fifteen_minutes_before(self):
        import notifications
        soon = self.make(status='confirmada', hours=10 / 60, name='Cliente Aviso Ficticio')
        later = self.make(status='confirmada', hours=40 / 60)
        cancelled = self.make(status='cancelada', hours=5 / 60)
        with app.connect() as c:
            user = c.execute('SELECT * FROM users WHERE id=?', (self.uid,)).fetchone()
            items = notifications.build(c, user, app.reception_now(), True, None, limit=None)['items']
        soon_items = [i for i in items if i['key'].startswith('appointment:soon:')]
        self.assertEqual([i['key'].split(':')[2] for i in soon_items], [str(soon)])
        item = soon_items[0]
        self.assertRegex(item['title'], r'^ADI · Cita en (9|10) minutos · CIT-FICTICIA-')
        self.assertIn('Cliente Aviso Ficticio', item['detail'])
        self.assertEqual(item['href'], '#appointments?appointment=%d' % soon)
        self.assertTrue(item['sound'])
        self.assertTrue(later and cancelled)


@unittest.skipUnless(sync_playwright, 'Playwright no está instalado')
class AgendaClientHistoryBrowser(AgendaClientHistoryTests):
    test_history_only_for_linked_or_unique_client = test_adi_notice_fifteen_minutes_before = None
    serve = AgendaNextTests.serve

    def test_history_in_dialog(self):
        ident = test_adi_config_80.cedula(4322)
        ids = [self.order(n, ident) for n in range(2)]
        aid = self.make(name='Cliente Historial Ficticio')
        with app.connect() as c:
            c.execute('UPDATE appointments SET identification=? WHERE id=?', (ident, aid)); c.commit()
            code = c.execute('SELECT code FROM orders WHERE id=?', (ids[-1],)).fetchone()[0]
        base = self.serve()
        with sync_playwright() as playwright:
            browser = playwright.chromium.launch()
            for width, height in ((1280, 800), (390, 844)):
                with self.subTest(width=width):
                    context = browser.new_context(viewport={'width': width, 'height': height}, reduced_motion='reduce')
                    name, value = self.cookie.split('=', 1)
                    context.add_cookies([{'name': name, 'value': value, 'url': base}])
                    page = context.new_page()
                    errors = []
                    page.on('pageerror', lambda error: errors.append(str(error)))
                    page.goto(base + '/#appointments?appointment=%d' % aid)
                    dialog = page.locator('dialog.apx-dialog')
                    section = dialog.locator('.apx-client-history')
                    expect(section.locator('h3')).to_have_text('Historial del cliente')
                    expect(section.locator('header b')).to_have_text('2')
                    expect(section.locator('.apx-client-order')).to_have_count(2)
                    first = section.locator('.apx-client-order').first
                    expect(first.locator('strong')).to_have_text(code)
                    expect(first).to_contain_text('Lenovo IdeaPad 1')
                    overflow = dialog.evaluate("d=>[...d.querySelectorAll('.apx-client-history *')].filter(x=>x.getClientRects().length&&x.getBoundingClientRect().right>d.getBoundingClientRect().right+1).length")
                    self.assertEqual(overflow, 0)
                    if SHOTS:
                        section.screenshot(path=os.path.join(SHOTS, 'agenda-historial-%d.png' % width))
                    first.click()
                    expect(dialog).to_have_count(0)
                    page.wait_for_function("id=>location.hash.startsWith('#orders')&&location.hash.includes('id='+id)", arg=ids[-1])
                    self.assertEqual(errors, [])
                    context.close()
            browser.close()


if __name__ == '__main__':
    unittest.main()
