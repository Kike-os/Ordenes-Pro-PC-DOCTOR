"""ADI Assistant Premium 8.0 · fase 5: historial (búsqueda, vistas, grupos por fecha, renombrar, fijar, archivar y eliminar con
confirmación), historial lateral en pantalla completa y contador de avisos nuevos con el chat cerrado. Base temporal y datos ficticios."""
import re
from datetime import timedelta
from http.server import ThreadingHTTPServer
from pathlib import Path
from threading import Thread
import unittest

import app
import appointments
import test_adi_cards_80
try:
    from playwright.sync_api import sync_playwright, expect
except ImportError:
    sync_playwright = None

SHOTS = test_adi_cards_80.SHOTS


@unittest.skipUnless(sync_playwright, 'Playwright no está instalado')
class HistoryBrowser(test_adi_cards_80.CardsServer):
    test_alert_card_has_real_order_data = test_query_cards_are_enriched_and_admin_only = test_cards_in_widget = None

    def conversations(self, cookie, csrf):
        ids = []
        for text in ('¿Qué órdenes están en proceso?', '¿Qué citas hay hoy?', '¿Cuántos clientes hay registrados?', '¿Qué presupuestos están aprobados?'):
            r = self.request('/api/adi/admin', {'message': text}, cookie=cookie, csrf=csrf)
            self.assertEqual(r['status'], 200, r)
            ids.append(r['body']['conversation']['id'])
        now = appointments.now()
        with app.connect() as c:
            c.execute('UPDATE adi_admin_conversations SET updated_at=? WHERE id=?', ((now - timedelta(days=3)).isoformat(timespec='seconds'), ids[2]))
            c.execute('UPDATE adi_admin_conversations SET updated_at=? WHERE id=?', ((now - timedelta(days=60)).isoformat(timespec='seconds'), ids[3]))
            c.commit()
        return ids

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

    def open_page(self, browser, base, cookie, width, height, clock=False):
        context = browser.new_context(viewport={'width': width, 'height': height}, reduced_motion='reduce')
        name, value = cookie.split('=', 1)
        context.add_cookies([{'name': name, 'value': value, 'url': base}])
        page = context.new_page()
        errors = []
        page.on('pageerror', lambda e: errors.append(str(e)))
        if clock:
            page.clock.install()
        page.goto(base + '/#home')
        expect(page.locator('#adi-widget')).to_have_class(re.compile(r'adi-center'))
        return context, page, errors

    def test_history_management(self):
        cookie, csrf = self.login()
        ids = self.conversations(cookie, csrf)
        base = self.serve()
        with sync_playwright() as playwright:
            if not Path(playwright.chromium.executable_path).is_file():
                self.skipTest('Chromium no está instalado')
            browser = playwright.chromium.launch()
            for width, height in ((1366, 768), (390, 844), (320, 640)):
                with self.subTest(width=width):
                    context, page, errors = self.open_page(browser, base, cookie, width, height)
                    page.locator('#adi-toggle').click()
                    panel = page.locator('#adi-panel')
                    panel.locator('.adi-center-history').click()
                    box = panel.locator('.adi-history')
                    expect(box).to_be_visible()
                    groups = box.locator('.adi-history-group h4')
                    expect(groups).to_have_text(['Hoy', 'Últimos 7 días', 'Anteriores'])
                    row = lambda title: box.locator('.adi-history-row', has=page.locator('.adi-history-item strong', has_text=title))
                    # Renombrar (Escape cancela sin cerrar el historial).
                    agenda = box.locator('.adi-history-row', has=page.locator('.adi-history-item strong', has_text=re.compile('citas hay hoy|Agenda del día')))
                    agenda.locator('.adi-history-more').click()
                    expect(box.locator('.adi-history-menu')).to_be_visible()
                    page.keyboard.press('Escape')
                    expect(box.locator('.adi-history-menu')).to_have_count(0)
                    expect(box).to_be_visible()
                    agenda.locator('.adi-history-more').click()
                    box.locator('.adi-history-menu-item', has_text='Renombrar').click()
                    field = box.locator('.adi-history-edit input')
                    field.fill('Agenda del día %d' % width)
                    page.keyboard.press('Enter')
                    expect(row('Agenda del día %d' % width)).to_have_count(1)
                    # Fijar: aparece primero en «Fijadas».
                    row('Agenda del día').locator('.adi-history-more').click()
                    box.locator('.adi-history-menu-item', has_text='Fijar').click()
                    expect(groups.first).to_have_text('Fijadas')
                    expect(box.locator('.adi-history-group').first).to_contain_text('Agenda del día')
                    box.locator('.adi-history-view[data-view=favoritas]').click()
                    expect(box.locator('.adi-history-row')).to_have_count(1)
                    if SHOTS and width == 390:
                        page.screenshot(path=str(Path(SHOTS) / 'historial-390.png'))
                    row('Agenda del día').locator('.adi-history-more').click()
                    box.locator('.adi-history-menu-item', has_text='Quitar de fijadas').click()
                    expect(box.locator('.adi-history-empty')).to_have_text('No hay conversaciones fijadas.')
                    # Archivar y restaurar.
                    box.locator('.adi-history-view[data-view=recientes]').click()
                    row('clientes hay registrados').locator('.adi-history-more').click()
                    box.locator('.adi-history-menu-item', has_text='Archivar').click()
                    expect(row('clientes hay registrados')).to_have_count(0)
                    box.locator('.adi-history-view[data-view=archivadas]').click()
                    expect(row('clientes hay registrados')).to_have_count(1)
                    row('clientes hay registrados').locator('.adi-history-more').click()
                    box.locator('.adi-history-menu-item', has_text='Desarchivar').click()
                    expect(box.locator('.adi-history-empty')).to_have_text('No hay conversaciones archivadas.')
                    box.locator('.adi-history-view[data-view=recientes]').click()
                    # Búsqueda en títulos y mensajes.
                    box.locator('.adi-history-search').fill('presupuestos')
                    expect(box.locator('.adi-history-row')).to_have_count(1)
                    box.locator('.adi-history-search').fill('zzz-nada')
                    expect(box.locator('.adi-history-empty')).to_contain_text('No hay conversaciones que coincidan')
                    box.locator('.adi-history-search').fill('')
                    expect(box.locator('.adi-history-row')).to_have_count(4)
                    overflow = panel.evaluate("n=>{const w=n.getBoundingClientRect().right+1;return [...n.querySelectorAll('.adi-history *')].filter(x=>x.getClientRects().length&&x.getBoundingClientRect().right>w).map(x=>x.tagName+'.'+x.className+' '+Math.round(x.getBoundingClientRect().right)+'>'+Math.round(w))}")
                    self.assertEqual(overflow, [])
                    self.assertEqual(errors, [])
                    context.close()
            # Eliminar con confirmación: Cancelar no borra; Eliminar sí (una sola vez, al final).
            context, page, errors = self.open_page(browser, base, cookie, 1366, 768)
            page.locator('#adi-toggle').click()
            panel = page.locator('#adi-panel')
            panel.locator('.adi-center-history').click()
            box = panel.locator('.adi-history')
            target = box.locator('.adi-history-row', has=page.locator('.adi-history-item strong', has_text='en proceso'))
            target.locator('.adi-history-more').click()
            box.locator('.adi-history-menu-item', has_text='Eliminar').click()
            confirm = box.locator('.adi-history-confirm')
            expect(confirm).to_contain_text('no se puede deshacer')
            expect(confirm.locator('.adi-history-cancel')).to_be_focused()
            confirm.locator('.adi-history-cancel').click()
            expect(target).to_have_count(1)
            target.locator('.adi-history-more').click()
            box.locator('.adi-history-menu-item', has_text='Eliminar').click()
            box.locator('.adi-history-delete').click()
            expect(target).to_have_count(0)
            with app.connect() as c:
                self.assertIsNone(c.execute('SELECT id FROM adi_admin_conversations WHERE id=?', (ids[0],)).fetchone())
                self.assertEqual(c.execute('SELECT COUNT(*) FROM adi_admin_messages WHERE conversation_id=?', (ids[0],)).fetchone()[0], 0)
            # Abrir una conversación la continúa.
            box.locator('.adi-history-item', has_text='presupuestos').click()
            expect(box).to_have_count(0)
            expect(panel.locator('#adi-messages')).to_contain_text('¿Qué presupuestos están aprobados?')
            self.assertEqual(errors, [])
            context.close()
            browser.close()

    def test_side_history_in_full_screen(self):
        cookie, csrf = self.login()
        self.conversations(cookie, csrf)
        base = self.serve()
        with sync_playwright() as playwright:
            if not Path(playwright.chromium.executable_path).is_file():
                self.skipTest('Chromium no está instalado')
            browser = playwright.chromium.launch()
            context, page, errors = self.open_page(browser, base, cookie, 1366, 768)
            page.locator('#adi-toggle').click()
            panel = page.locator('#adi-panel')
            panel.locator('.adi-center-full').click()
            side = panel.locator('.adi-history-side')
            expect(side).to_be_visible()
            expect(side.locator('.adi-history-row')).to_have_count(4)
            messages = panel.locator('#adi-messages')
            expect(messages).to_be_visible()
            sbox, mbox = side.bounding_box(), messages.bounding_box()
            self.assertLessEqual(sbox['x'] + sbox['width'], mbox['x'] + 1)
            form = panel.locator('#adi-form').bounding_box()
            self.assertGreaterEqual(form['x'] + 1, sbox['x'] + sbox['width'])
            side.locator('.adi-history-item', has_text='citas hay hoy').click()
            expect(side).to_be_visible()                         # el lateral sigue visible al abrir una conversación
            expect(messages).to_contain_text('¿Qué citas hay hoy?')
            expect(side.locator('.adi-history-item[aria-current=true]')).to_contain_text('citas hay hoy')
            if SHOTS:
                page.screenshot(path=str(Path(SHOTS) / 'historial-lateral-1366.png'))
            page.keyboard.press('Escape')                         # primero oculta el historial…
            expect(side).to_have_count(0)
            page.keyboard.press('Escape')                         # …después sale de pantalla completa
            expect(page.locator('#adi-widget')).not_to_have_attribute('data-layout', 'full')
            panel.locator('.adi-center-full').click()
            expect(panel.locator('.adi-history-side')).to_be_visible()
            panel.locator('.adi-center-full').click()
            expect(panel.locator('.adi-history-side')).to_have_count(0)
            self.assertEqual(errors, [])
            context.close()
            browser.close()

    def test_new_alerts_counter_when_closed(self):
        cookie, csrf, ids = self.seed()
        base = self.serve()
        with sync_playwright() as playwright:
            if not Path(playwright.chromium.executable_path).is_file():
                self.skipTest('Chromium no está instalado')
            browser = playwright.chromium.launch()
            context, page, errors = self.open_page(browser, base, cookie, 1366, 768, clock=True)
            badge = page.locator('#adi-unread')
            page.locator('#adi-toggle').click()
            panel = page.locator('#adi-panel')
            expect(panel.locator('.adi-card-rich')).to_be_visible(timeout=15000)
            page.locator('#adi-minimize').click()
            expect(panel).to_be_hidden()
            # Sin avisos nuevos no hay contador.
            page.keyboard.press('Shift')   # actividad real: evita el cierre de sesión por inactividad (15 min)
            page.clock.run_for(601000)
            page.wait_for_timeout(800)
            expect(badge).to_be_hidden()
            # Una orden nueva con entrega vencida: el contador suma 1 en la siguiente revisión (una sola vez).
            with app.connect() as c:
                c.execute("UPDATE orders SET status='reparacion',estimated_delivery=? WHERE id=?", ((appointments.now().date() - timedelta(days=3)).isoformat(), ids[5]))
                c.commit()
            page.keyboard.press('Shift')   # actividad real: evita el cierre de sesión por inactividad (15 min)
            page.clock.run_for(601000)
            expect(badge).to_have_text('1', timeout=10000)
            page.keyboard.press('Shift')   # actividad real: evita el cierre de sesión por inactividad (15 min)
            page.clock.run_for(601000)
            page.wait_for_timeout(800)
            expect(badge).to_have_text('1')
            page.locator('#adi-toggle').click()
            expect(badge).to_be_hidden()
            expect(panel.locator('#adi-messages')).to_contain_text('Tienes 6 órdenes que requieren atención', timeout=15000)
            self.assertEqual(errors, [])
            context.close()
            browser.close()


if __name__ == '__main__':
    unittest.main()
