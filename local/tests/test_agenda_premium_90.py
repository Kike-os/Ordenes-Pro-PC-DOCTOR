"""Agenda Premium 9.0 · Enterprise Compact: dos columnas, contadores en pestañas, tabla protagonista, menú de opciones,
acciones por fila, paginación, horarios libres compactos y panel lateral plegable. Datos ficticios en base temporal."""
import os
import re
import unittest

import app
import test_agenda_pro_30 as ap

try:
    from playwright.sync_api import sync_playwright, expect
except ImportError:  # pragma: no cover
    sync_playwright = None

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SHOTS = os.getenv('AGENDA_CAPTURE_DIR')
NAMES = ['Jorge Ficticio', 'María Prueba', 'Luis Ejemplo', 'Ana Demo', 'Carlos Muestra', 'Rosa Ficticia', 'Pedro Prueba']
STATUS = ['confirmada', 'solicitada', 'confirmada', 'cancelada', 'solicitada', 'reprogramada', 'confirmada']


class AgendaStaticTests(unittest.TestCase):
    def test_layout_markers_and_scoped_styles(self):
        with open(os.path.join(ROOT, 'static', 'app.js'), encoding='utf-8') as f:
            js = f.read()
        with open(os.path.join(ROOT, 'static', 'app.css'), encoding='utf-8') as f:
            css = f.read()
        agenda = js[js.index('async function renderAgenda(){'):js.index('// Nueva cita registrada por el taller')]
        for marker in ("'agenda-layout'", "'agenda-col-main'", "'agenda-col-side'", "'agenda-opts-panel'", "'agenda-foot'", "openFeastDrawer", "'Cita en curso'"):
            self.assertIn(marker, agenda)
        self.assertNotIn("'agenda-stats'", agenda)                     # sin indicadores superiores duplicados
        self.assertNotIn("'Total de citas'", agenda)
        start = css.index('/* Agenda Premium 9.0 · Enterprise Compact')
        end = css.find('/* Notification Center Premium 6.0', start)          # bloques posteriores de otros módulos
        block = css[start:end if end > 0 else None]
        for line in block.splitlines():
            line = line.strip()
            if not line or line.startswith(('/*', '@media', '@keyframes', 'from', 'to', '}')) or line.endswith('*/'):
                continue
            selectors = line.split('{', 1)[0]
            for sel in re.split(r',(?![^()]*\))', selectors):
                sel = sel.strip()
                if sel and not sel.startswith(('from', 'to')):
                    self.assertTrue(sel.startswith(('.agenda-v9', 'dialog.agenda-drawer', '.agenda-drawer')), sel)


@unittest.skipUnless(sync_playwright, 'Playwright no está instalado')
class AgendaCompactTests(ap.AgendaFreeSlotsTests):
    test_free_slots_open_booking_with_time = test_holidays_compact_panel_and_responsive = None

    def seed(self, n=21):
        ids = []
        for i in range(n):
            ids.append(self.make(status=STATUS[i % len(STATUS)], hours=-30 + i * 7, name='%s %d' % (NAMES[i % len(NAMES)], i), phone='+5939900000%02d' % i))
        return ids

    def visible_rows(self, page):
        return page.evaluate("()=>[...document.querySelectorAll('.agenda-row:not(.agenda-head)')].filter(r=>{const b=r.getBoundingClientRect();return b.height>0&&b.top>=0&&b.bottom<=innerHeight}).length")

    def test_rows_visible_columns_and_counters(self):
        self.seed()
        base = self.serve()
        with sync_playwright() as playwright:
            browser = playwright.chromium.launch()
            for width, height, minimum in ((1366, 768, 6), (1920, 1080, 10)):
                with self.subTest(width=width):
                    context, page, errors = self.open(browser, base, width, height)
                    expect(page.locator('.agenda-row:not(.agenda-head)').first).to_be_visible()
                    page.wait_for_timeout(300)
                    self.assertGreaterEqual(self.visible_rows(page), minimum)
                    row_h = page.locator('.agenda-row:not(.agenda-head)').nth(1).bounding_box()['height']
                    self.assertTrue(52 <= row_h <= 60, row_h)
                    main, side = page.evaluate("()=>['.agenda-col-main','.agenda-col-side'].map(q=>{const r=document.querySelector(q).getBoundingClientRect();return {x:r.x,y:r.y,width:r.width}})")   # misma lectura
                    self.assertEqual(round(main['y']), round(side['y']))     # ambas columnas empiezan a la misma altura
                    self.assertLess(main['x'] + main['width'], side['x'])
                    self.assertAlmostEqual(main['width'] / (main['width'] + side['width']), 0.7, delta=0.04)
                    self.assertEqual(page.locator('.agenda-stats').count(), 0)
                    total = int(page.locator('.agenda-pill[data-pill=all] b').inner_text())
                    expect(page.locator('.agenda-foot-info')).to_have_text('1–%d de %d' % (min(total, 25), total))
                    self.assertEqual(page.locator('.agenda-row:not(.agenda-head)').count(), min(total, 25))
                    head = page.locator('.agenda-head')
                    self.assertEqual(head.evaluate('h=>getComputedStyle(h).position'), 'sticky')
                    self.assertFalse(page.evaluate('()=>document.documentElement.scrollWidth>innerWidth'))
                    if SHOTS:
                        page.screenshot(path=os.path.join(SHOTS, 'agenda-90-%d.png' % width))
                    self.assertEqual(errors, [])
                    context.close()
            browser.close()

    def test_options_menu_holds_automatic_movement_and_settings(self):
        self.seed(8)
        base = self.serve()
        with sync_playwright() as playwright:
            browser = playwright.chromium.launch()
            context, page, errors = self.open(browser, base, 1366, 768)
            expect(page.locator('.agenda-hero .cascade-switch')).to_have_count(1)
            panel = page.locator('#agenda-opts-panel')
            expect(panel).to_be_hidden()
            button = page.locator('.agenda-opts-btn')
            button.click()
            expect(panel).to_be_visible()
            expect(button).to_have_attribute('aria-expanded', 'true')
            switch = panel.locator('.cascade-switch input')
            expect(panel.locator('.cascade-switch')).to_contain_text('Movimiento automático')
            before = switch.is_checked()
            panel.locator('.cascade-switch').click()
            self.assertNotEqual(switch.is_checked(), before)
            self.assertEqual(page.evaluate("()=>localStorage.getItem('ordenes-pro:cascada:agenda')"), '0' if before else '1')
            expect(panel.locator('.appointment-config')).to_have_count(1)    # configuración de la agenda (administración)
            page.keyboard.press('Escape')
            expect(panel).to_be_hidden()
            expect(button).to_be_focused()
            self.assertEqual(errors, [])
            context.close()
            browser.close()

    def test_row_actions_context_menu_and_pagination(self):
        ids = self.seed()
        base = self.serve()
        with sync_playwright() as playwright:
            browser = playwright.chromium.launch()
            context, page, errors = self.open(browser, base, 1366, 768)
            pending = page.locator('#agenda-c%d' % ids[1])
            pending.click(button='right', position={'x': 60, 'y': 20})
            menu = pending.locator('.agenda-act-menu')
            expect(menu).to_be_visible()
            expect(pending).to_have_attribute('aria-selected', 'true')
            labels = menu.locator('.agenda-icon-label').all_inner_texts()
            for label in ('Confirmar', 'Editar', 'WhatsApp', 'Reprogramar', 'Cancelar cita', 'Eliminar cita'):
                self.assertIn(label, labels)
            box = menu.bounding_box()
            self.assertTrue(box['y'] >= 0 and box['y'] + box['height'] <= 768)
            menu.get_by_role('button', name=re.compile('^WhatsApp')).click()
            expect(page.locator('dialog[open]')).to_contain_text('WhatsApp')
            page.keyboard.press('Escape')
            self.assertEqual([s for s in self.sent if '/messages' in str(s)], [])   # nunca envía solo
            confirmed = page.locator('#agenda-c%d' % ids[0])
            confirmed.locator('.agenda-icon-more').click()
            self.assertNotIn('Confirmar', confirmed.locator('.agenda-act-menu .agenda-icon-label').all_inner_texts())
            page.keyboard.press('Escape')
            # Paginación configurable y recordada.
            page.locator('.agenda-foot-size select').select_option('10')
            expect(page.locator('.agenda-foot-info')).to_have_text('1–10 de 21')
            page.get_by_role('button', name='Página siguiente').click()
            expect(page.locator('.agenda-foot-info')).to_have_text('11–20 de 21')
            expect(page.locator('.agenda-foot-page')).to_have_text('Página 2 de 3')
            page.reload()
            expect(page.locator('.agenda-foot-info')).to_have_text('1–10 de 21', timeout=15000)
            # Cambiar de pestaña vuelve a la primera página y el contador coincide con las filas.
            page.locator('.agenda-pill[data-pill=cancelled]').click()
            n = int(page.locator('.agenda-pill[data-pill=cancelled] b').inner_text())
            expect(page.locator('.agenda-row:not(.agenda-head)')).to_have_count(n)
            self.assertEqual(errors, [])
            context.close()
            browser.close()

    def test_free_slots_grid_and_next_card(self):
        self.open_days()
        self.make(status='confirmada', hours=-0.2, name='Cliente En Curso Ficticio')
        base = self.serve()
        with sync_playwright() as playwright:
            browser = playwright.chromium.launch()
            context, page, errors = self.open(browser, base, 1366, 768)
            box = page.locator('.agenda-next')
            expect(box.locator('.agenda-next-kicker')).to_have_text('Cita en curso')
            expect(box).to_have_attribute('data-running', 'true')
            expect(box.get_by_role('button', name='Abrir cita')).to_be_visible()
            expect(box.get_by_role('button', name='WhatsApp')).to_be_visible()
            panel = page.locator('.agenda-free')
            panel.locator('.agenda-free-tab', has_text='Mañana').click()
            expect(panel.locator('.agenda-free-slot:visible')).to_have_count(6)
            columns = panel.locator('.agenda-free-grid').evaluate("g=>getComputedStyle(g).gridTemplateColumns.split(' ').length")
            self.assertEqual(columns, 3)
            more = panel.locator('.agenda-free-more')
            expect(more).to_contain_text('Ver más horarios')
            more.click()
            expect(panel.locator('.agenda-free-more')).to_contain_text('Ver menos horarios')
            self.assertGreater(panel.locator('.agenda-free-slot:visible').count(), 6)
            self.assertEqual(errors, [])
            context.close()
            browser.close()

    def test_mobile_collapsible_side_panel(self):
        self.open_days()
        self.seed(6)
        base = self.serve()
        with sync_playwright() as playwright:
            browser = playwright.chromium.launch()
            for width, height in ((390, 844), (320, 640), (768, 1024)):
                with self.subTest(width=width):
                    context, page, errors = self.open(browser, base, width, height)
                    fold = page.locator('.agenda-fold')
                    expect(page.locator('.agenda-next')).to_be_visible()
                    expect(fold.locator('.agenda-fold-sum')).to_be_visible()
                    expect(page.locator('.agenda-free')).to_be_hidden()          # plegado al entrar: la tabla sigue cerca
                    fold.locator('.agenda-fold-sum').click()
                    expect(page.locator('.agenda-free')).to_be_visible()
                    expect(page.locator('.agenda-row:not(.agenda-head)').first).to_be_attached()
                    overflow = page.evaluate("()=>{const m=document.querySelector('.agenda-v9'),r=m.getBoundingClientRect();return [document.documentElement.scrollWidth>innerWidth,...[...m.querySelectorAll('*')].filter(x=>x.getClientRects().length&&!x.closest('.agenda-pills,.agenda-act-menu,.agenda-opts-panel,select')&&x.getBoundingClientRect().right>r.right+1).map(x=>x.className)]}")
                    self.assertEqual(overflow, [False])
                    for b in page.locator('.agenda-hero button:visible').all():
                        self.assertGreaterEqual(b.bounding_box()['height'], 34)
                    if SHOTS:
                        page.screenshot(path=os.path.join(SHOTS, 'agenda-90-%d.png' % width), full_page=True)
                    self.assertEqual(errors, [])
                    context.close()
            browser.close()


    def test_preventive_row_view_button_fits(self):
        """v1.30.28: «Ver mantenimiento» es un botón de icono completo dentro de la columna de acciones (antes se recortaba)."""
        import secrets
        import test_app
        from datetime import timedelta
        data = test_app.SecurityTests.order_data(self, {'client': 'Cliente Preventivo Ficticio', 'identification': '0100000017', 'brand': 'HP', 'model': 'ProBook',
                                                        'problem': 'Falla ficticia'})
        r = self.request('/api/orders', data, cookie=self.cookie, csrf=self.csrf)
        self.assertEqual(r['status'], 201, r)
        today = app.reception_now().date()
        with app.connect() as c:
            c.execute("INSERT INTO maintenance(order_id,delivered_at,due_date,updated_at,unsubscribe_token) VALUES (?,?,?,?,?)",
                      (r['body']['id'], (today - timedelta(days=170)).isoformat() + 'T10:00:00-05:00', (today + timedelta(days=5)).isoformat(), today.isoformat(), secrets.token_hex(8)))
            c.commit()
        base = self.serve()
        with sync_playwright() as playwright:
            browser = playwright.chromium.launch()
            for width, height in ((1366, 768), (1920, 1080), (768, 1024), (390, 844)):
                with self.subTest(width=width):
                    context, page, errors = self.open(browser, base, width, height)
                    see = page.locator('.agenda-row[data-kind=preventivo] .agenda-see').first
                    expect(see).to_be_visible()
                    expect(see).to_have_attribute('aria-label', re.compile('^Ver mantenimiento'))
                    fit = see.evaluate("b=>{const r=b.getBoundingClientRect(),a=b.closest('.agenda-act').getBoundingClientRect(),row=b.closest('.agenda-row').getBoundingClientRect();return [Math.round(r.width),Math.round(r.height),r.left>=a.left-1&&r.right<=row.right+1,b.scrollWidth<=b.clientWidth+1]}")
                    self.assertEqual(fit[2:], [True, True], fit)
                    self.assertTrue(30 <= fit[0] <= 40 and 30 <= fit[1] <= 40, fit)
                    see.click()
                    expect(page.locator('dialog[open]')).to_be_visible()
                    page.keyboard.press('Escape')
                    self.assertEqual(errors, [])
                    context.close()
            browser.close()

if __name__ == '__main__':
    unittest.main()
