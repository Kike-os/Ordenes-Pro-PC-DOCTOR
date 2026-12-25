"""ADI Assistant Premium 8.0 · fase 4: resumen gerencial por períodos (hoy, semana, mes) con cifras reales y comparación con el
período anterior equivalente. Base temporal y datos ficticios; solo lectura."""
import re
from datetime import date, timedelta
from http.server import ThreadingHTTPServer
from pathlib import Path
from threading import Thread
import unittest

import adi_executive
import app
import appointments
import test_adi_cards_80
try:
    from playwright.sync_api import sync_playwright, expect
except ImportError:
    sync_playwright = None

SHOTS = test_adi_cards_80.SHOTS


class PeriodTests(unittest.TestCase):
    def test_windows_have_equal_length(self):
        thu = date(2026, 12, 24)                       # jueves
        self.assertEqual(adi_executive.windows(thu, 'hoy'), ((thu, thu), (thu - timedelta(days=1), thu - timedelta(days=1))))
        self.assertEqual(adi_executive.windows(thu, 'semana'), ((date(2026, 12, 21), thu), (date(2026, 12, 14), date(2026, 12, 17))))
        self.assertEqual(adi_executive.windows(thu, 'mes'), ((date(2026, 12, 1), thu), (date(2026, 11, 1), date(2026, 11, 24))))
        self.assertEqual(adi_executive.windows(date(2026, 3, 31), 'mes')[1], (date(2026, 2, 1), date(2026, 2, 28)))
        self.assertEqual(adi_executive.normalize('año'), 'hoy')

    def test_wants(self):
        for text, period in (('dame el resumen gerencial de hoy', 'hoy'), ('resumen ejecutivo de la semana', 'semana'),
                             ('como vamos este mes', 'mes'), ('resumen mensual', 'mes'), ('resumen semanal', 'semana')):
            self.assertEqual(adi_executive.wants(text), period, text)
        for text in ('dame el resumen del taller de hoy', 'ordenes en proceso', 'que citas hay hoy'):
            self.assertIsNone(adi_executive.wants(text), text)


class ExecutiveServer(test_adi_cards_80.CardsServer):
    test_alert_card_has_real_order_data = test_query_cards_are_enriched_and_admin_only = None

    def seed_period(self):
        cookie, csrf, ids = self.seed()
        today = appointments.now().date()
        last_week = today - timedelta(days=7)
        stamp = lambda d, hm='10:00:00': '%sT%s-05:00' % (d.isoformat(), hm)
        with app.connect() as c:
            # 2 órdenes recibidas hace 7 días (cuentan en la semana anterior); 1 entregada hoy; 1 entregada hace 7 días.
            c.execute('UPDATE orders SET received_at=? WHERE id IN (?,?)', (stamp(last_week), ids[0], ids[1]))
            c.execute("UPDATE orders SET status='entregado',delivered_at=? WHERE id=?", (stamp(today), ids[5]))
            c.execute("UPDATE orders SET status='entregado',delivered_at=? WHERE id=?", (stamp(last_week), ids[4]))
            for order, cents, when in ((ids[5], 4500, today), (ids[4], 2000, last_week), (ids[3], 1000, today)):
                c.execute("INSERT INTO order_payments(order_id,amount_cents,method,created_at) VALUES (?,?,'efectivo',?)", (order, cents, stamp(when)))
            c.commit()
        return cookie, csrf, ids, today

    def test_summary_counts_and_comparison(self):
        cookie, csrf, ids, today = self.seed_period()
        with app.connect() as c:
            now = appointments.now()
            day = adi_executive.summary(c, now, 'hoy')
            find = {i['key']: i for s in day['sections'] for i in s['items']}
            self.assertEqual(find['received']['value'], 4)
            self.assertEqual(find['received']['prev'], 0)
            self.assertEqual(find['delivered']['value'], 1)
            self.assertEqual(find['income']['value'], 5500)
            self.assertEqual(find['active']['value'], 4)
            self.assertNotIn('prev', find['active'])          # la situación actual no se compara
            if today.weekday() == 0:
                self.skipTest('lunes: la semana anterior coincide con hace 7 días, se prueba solo «hoy»')
            week = adi_executive.summary(c, now, 'semana')
            find = {i['key']: i for s in week['sections'] for i in s['items']}
            self.assertEqual((find['received']['value'], find['received']['prev']), (4, 2))
            self.assertEqual((find['delivered']['value'], find['delivered']['prev']), (1, 1))
            self.assertEqual((find['income']['value'], find['income']['prev']), (5500, 2000))
            card = adi_executive.card(week)['summary_data']
            income = next(i for s in card['sections'] for i in s['items'] if i['key'] == 'income')
            self.assertEqual((income['delta'], income['pct']), (3500, 175))
            received = next(i for s in card['sections'] for i in s['items'] if i['key'] == 'received')
            self.assertEqual(received['delta'], 2)
            text = adi_executive.text(week)
            self.assertIn('4 órdenes recibidas y 1 entregada', text)
            self.assertIn('la semana anterior: 2 recibidas, 1 entregadas', text)
            self.assertNotRegex(text, r'\((?:s|es)\)')

    def test_chat_and_period_endpoint(self):
        cookie, csrf, ids, today = self.seed_period()
        r = self.request('/api/adi/admin', {'message': 'Dame el resumen gerencial de hoy.', 'mode': 'management'}, cookie=cookie, csrf=csrf)
        self.assertEqual(r['status'], 200, r)
        out = r['body']
        self.assertTrue(out['answer'].startswith('Resumen gerencial · Hoy'), out['answer'])
        self.assertEqual(out['cards'][0]['kind'], 'executive')
        self.assertEqual(out['steps'], ['Calculando el resumen gerencial'])
        self.assertIn('Órdenes, presupuestos y agenda', out['sources'])
        for period, label in (('semana', 'Esta semana'), ('mes', 'Este mes'), ('xx', 'Hoy')):
            r = self.request('/api/adi/admin/summary?period=' + period, cookie=cookie)
            self.assertEqual(r['status'], 200, r)
            self.assertEqual(r['body']['card']['summary_data']['label'], label)
        self.assertIn(self.request('/api/adi/admin/summary')['status'], (401, 403))


@unittest.skipUnless(sync_playwright, 'Playwright no está instalado')
class ExecutiveBrowser(ExecutiveServer):
    test_summary_counts_and_comparison = test_chat_and_period_endpoint = test_cards_in_widget = None

    def test_summary_card(self):
        cookie, csrf, ids, today = self.seed_period()
        server = ThreadingHTTPServer(('127.0.0.1', 0), app.Handler)
        Thread(target=server.serve_forever, daemon=True).start()
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)
        base = 'http://127.0.0.1:%s' % server.server_port
        old = app.os.environ.get('APP_URL')
        app.os.environ['APP_URL'] = base
        self.addCleanup(lambda: app.os.environ.__setitem__('APP_URL', old) if old is not None else app.os.environ.pop('APP_URL', None))
        with sync_playwright() as playwright:
            if not Path(playwright.chromium.executable_path).is_file():
                self.skipTest('Chromium no está instalado')
            browser = playwright.chromium.launch()
            for width, height in ((1366, 768), (390, 844), (320, 640)):
                with self.subTest(width=width):
                    context = browser.new_context(viewport={'width': width, 'height': height}, reduced_motion='reduce')
                    name, value = cookie.split('=', 1)
                    context.add_cookies([{'name': name, 'value': value, 'url': base}])
                    page = context.new_page()
                    errors = []
                    page.on('pageerror', lambda e: errors.append(str(e)))
                    page.goto(base + '/#home')
                    expect(page.locator('#adi-widget')).to_have_class(re.compile(r'adi-center'))
                    page.locator('#adi-toggle').click()
                    panel = page.locator('#adi-panel')
                    expect(panel.locator('.adi-card-rich')).to_be_visible(timeout=15000)
                    page.locator('#adi-input').fill('Dame el resumen gerencial de hoy.')
                    page.keyboard.press('Enter')
                    card = panel.locator('.adi-card-exec')
                    expect(card).to_be_visible(timeout=15000)
                    expect(card.locator('.adi-exec-period[aria-pressed=true]')).to_have_text('Hoy')
                    tile = card.locator('.adi-exec-tile', has_text='Órdenes recibidas')
                    expect(tile.locator('.adi-exec-value')).to_have_text('4')
                    expect(tile.locator('.adi-exec-cmp')).to_contain_text('vs ayer')
                    expect(card.locator('.adi-exec-tile', has_text='Ingresos confirmados').locator('.adi-exec-value')).to_contain_text('55')
                    if today.weekday() != 0:
                        card.locator('.adi-exec-period', has_text='Semana').click()
                        card = panel.locator('.adi-card-exec')
                        expect(card.locator('.adi-exec-period[aria-pressed=true]')).to_have_text('Semana')
                        tile = card.locator('.adi-exec-tile', has_text='Órdenes recibidas')
                        expect(tile.locator('.adi-exec-cmp')).to_contain_text('▲ 2 vs la semana anterior')
                        expect(tile.locator('.adi-exec-cmp')).to_have_attribute('data-trend', 'better')
                        expect(card.locator('.adi-exec-tile', has_text='Ingresos confirmados').locator('.adi-exec-cmp')).to_contain_text('175 %')
                    if SHOTS and width in (1366, 390):
                        card.scroll_into_view_if_needed()
                        page.screenshot(path=str(Path(SHOTS) / ('resumen-%d.png' % width)))
                    overflow = panel.evaluate("n=>{const w=n.getBoundingClientRect().right+1;return [...n.querySelectorAll('.adi-card-exec *')].filter(x=>x.getClientRects().length&&x.getBoundingClientRect().right>w).length}")
                    self.assertEqual(overflow, 0)
                    card.locator('.adi-exec-tile', has_text='Órdenes activas').click()
                    expect(page).to_have_url(re.compile(r'#orders\?active=1$'))
                    self.assertEqual(errors, [])
                    context.close()
            browser.close()


if __name__ == '__main__':
    unittest.main()
