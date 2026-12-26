"""Historial y Auditoría de Cajas Premium 5.0 · servidor (base temporal, datos ficticios). Comprueba que los totales no cambian, que el desglose
por medio de pago no duplica cobros, los filtros nuevos (búsqueda, turno, «con diferencias»), el informe PDF y los permisos."""
import unittest

import app
import cash_report
import test_card_surcharge
import test_cash_rules


class Cajas50ServerTests(unittest.TestCase):
    locals().update(test_card_surcharge.helpers(test_cash_rules.CashRulesTests))

    def two_closings(self):
        """Caja 1 (Mañana): depósito 142,50 + efectivo 10, cuadrada. Caja 2 (Tarde): efectivo 5, gasto 3, contado de más → sobrante."""
        cookie, csrf, post, order = self.paid_order(50000, pay=False)
        reg = self.request('/api/caja/state', cookie=cookie)['body']['registers'][0]['id']
        s1 = post('/api/caja/open', register_id=str(reg), shift='Mañana', counts='[]')['body']['session_id']
        acc = self.account(post)
        self.assertEqual(post('/api/orders/%d/payments' % order['id'], amount='142,50', method='deposito', bank_account_id=str(acc), reference='DEP-FICTICIO-50')['status'], 201)
        post('/api/caja/movement', session_id=str(s1), direction='ingreso', kind='otro_ingreso', method='efectivo', amount='10', concept='Ingreso ficticio uno',
             request_key='cajas50-mov-000001')
        done = post('/api/caja/close', session_id=str(s1), counts=self.counts(cookie, {('billete', 1000): 1}), confirm='1', confirmed_name='Persona de prueba', reserved='0',
                    delivered_to='Administración ficticia')
        self.assertEqual(done['status'], 200, done['body'])
        s2 = post('/api/caja/open', register_id=str(reg), shift='Tarde', counts='[]')['body']['session_id']
        post('/api/caja/movement', session_id=str(s2), direction='ingreso', kind='otro_ingreso', method='efectivo', amount='5', concept='Ingreso ficticio dos',
             request_key='cajas50-mov-000002')
        out = post('/api/caja/movement', session_id=str(s2), direction='egreso', kind='gasto_menor', method='efectivo', amount='3', concept='Gasto ficticio',
                   beneficiary='Proveedor ficticio', request_key='cajas50-mov-000003')
        self.assertEqual(out['status'], 200, out['body'])
        done = post('/api/caja/close', session_id=str(s2), counts=self.counts(cookie, {('billete', 500): 1}), confirm='1', confirmed_name='Persona de prueba', reserved='0',
                    delivered_to='Administración ficticia', difference_reason='Sobrante ficticio de prueba para el historial')
        self.assertEqual(done['status'], 200, done['body'])
        return cookie, post, s1, s2

    def test_totales_desglose_y_filtros(self):
        cookie, post, s1, s2 = self.two_closings()
        h = self.request('/api/caja/history', cookie=cookie)['body']
        t = h['totals']
        self.assertEqual((t['count'], t['income_cents'], t['outgo_cents'], t['cash_in_cents'], t['electronic_in_cents']), (2, 15750, 300, 1500, 14250))
        self.assertEqual(sum(t['by_method_in'].values()), t['income_cents'])           # cada cobro en un solo medio
        self.assertEqual((t['by_method_in']['efectivo'], t['by_method_in']['deposito']), (1500, 14250))
        self.assertEqual(sum(v for _, v in cash_report.method_groups(t['by_method_in'])), t['income_cents'])
        for r in h['rows']:
            self.assertEqual(sum(r['by_method_in'].values()), r['income_cents'])
        self.assertEqual(h['shifts'], ['Mañana', 'Tarde', 'Noche', 'Jornada completa'])
        self.assertEqual([r['id'] for r in self.request('/api/caja/history?shift=Tarde', cookie=cookie)['body']['rows']], [s2])
        self.assertEqual([r['id'] for r in self.request('/api/caja/history?difference=con', cookie=cookie)['body']['rows']], [s2])
        self.assertEqual([r['id'] for r in self.request('/api/caja/history?difference=cuadrado', cookie=cookie)['body']['rows']], [s1])
        code = next(r['code'] for r in h['rows'] if r['id'] == s1)
        self.assertEqual([r['id'] for r in self.request('/api/caja/history?q=' + code.lower(), cookie=cookie)['body']['rows']], [s1])
        name = h['rows'][0]['cashier']
        folded = name.split()[0].lower().replace('é', 'e').replace('á', 'a')
        self.assertEqual(self.request('/api/caja/history?q=' + folded, cookie=cookie)['body']['totals']['count'], 2)
        self.assertEqual(self.request('/api/caja/history?q=zz-no-existe', cookie=cookie)['body']['rows'], [])
        # Un ajuste posterior no cambia las cifras originales.
        self.assertEqual(post('/api/caja/adjust', session_id=str(s2), sign='-', amount='2', reason='Ajuste ficticio de conciliación')['status'], 200)
        after = self.request('/api/caja/history', cookie=cookie)['body']['totals']
        for key in ('count', 'income_cents', 'outgo_cents', 'cash_in_cents', 'electronic_in_cents', 'with_difference'):
            self.assertEqual(after[key], t[key], key)
        self.assertEqual((after['adjusted'], after['adjusted_total_cents']), (1, -200))

    def test_informe_pdf_y_permisos(self):
        cookie, post, s1, s2 = self.two_closings()
        post('/api/caja/adjust', session_id=str(s2), sign='-', amount='2', reason='Ajuste ficticio de conciliación')
        pdf = self.request('/api/caja/history.pdf?from=2000-01-01&to=2099-12-31', cookie=cookie)
        self.assertEqual(pdf['status'], 200)
        self.assertTrue(pdf['body'].startswith(b'%PDF'))
        with app.connect() as c:
            user = dict(c.execute("SELECT * FROM users WHERE role='administrador' LIMIT 1").fetchone())
            data = __import__('cash_sessions').history(c, user, {})
            raw = cash_report.history_pdf(c, user, {'difference': 'con'}, data)
        self.assertTrue(raw.startswith(b'%PDF'))
        self.assertEqual(self.request('/api/caja/history.pdf?difference=con', cookie=cookie)['status'], 200)
        self.assertEqual(self.request('/api/caja/history.pdf?q=nada-ficticio', cookie=cookie)['status'], 200)  # sin filas: informe vacío válido
        tcookie, _ = self.tech()
        tech = self.request('/api/caja/history.pdf', cookie=tcookie)
        self.assertEqual(tech['status'], 200)                                          # solo sus cajas (ninguna)
        self.assertEqual(self.request('/api/caja/history', cookie=tcookie)['body']['totals']['count'], 0)
        anon = self.request('/api/caja/history.pdf')
        self.assertIn(anon['status'], (401, 403))


# ---- Interfaz (Playwright, servidor local con base temporal) ------------------------------------------------------------------
import json
import os

try:
    from playwright.sync_api import sync_playwright, expect
except ImportError:  # pragma: no cover
    sync_playwright = None
import test_agenda_pro_30 as ap

WIDTHS = ((1366, 768), (1440, 900), (1920, 1080), (768, 1024), (390, 844), (320, 640))


@unittest.skipUnless(sync_playwright, 'Playwright no está instalado')
class Cajas50UiTests(ap.AgendaNextTests):
    test_next_appointment_countdown_and_highlight = test_states_in_progress_and_soon = test_empty_state_and_responsive = None
    SHOTS = os.getenv('CJH_CAPTURE_DIR')

    def post_(self, path, **data):
        return self.request(path, data, cookie=self.cookie, csrf=self.csrf)

    def seed(self, n=24):
        """n cajas ficticias abiertas y cerradas con la API real: entradas en efectivo, algunas salidas, una con sobrante y otra con faltante."""
        state = self.request('/api/caja/state', cookie=self.cookie)['body']
        reg = state['registers'][0]['id']
        ids = {(d['kind'], d['value_cents']): d['id'] for d in state['denominations']}
        shifts = ['Mañana', 'Tarde', 'Noche', 'Jornada completa']
        for i in range(n):
            sid = self.post_('/api/caja/open', register_id=str(reg), shift=shifts[i % 4], counts='[]')['body']['session_id']
            r = self.post_('/api/caja/movement', session_id=str(sid), direction='ingreso', kind='otro_ingreso', method='efectivo', amount=str(5 + i), concept='Ingreso ficticio %d' % i,
                           request_key='cajas50-ui-in-%06d' % i)
            assert r['status'] == 200, r
            expected = 500 + i * 100
            if i % 5 == 0:
                r = self.post_('/api/caja/movement', session_id=str(sid), direction='egreso', kind='gasto_menor', method='efectivo', amount='1', concept='Gasto ficticio %d' % i,
                               beneficiary='Proveedor ficticio', request_key='cajas50-ui-out-%06d' % i)
                assert r['status'] == 200, r
                expected -= 100
            counted = expected + (100 if i == 3 else -100 if i == 7 else 0)
            spec = {}
            for value in (2000, 1000, 500, 100):
                if counted >= value and ('billete' if value >= 100 else 'moneda', value) in ids:
                    spec[('billete', value)] = counted // value
                    counted %= value
            counts = json.dumps([{'id': ids[k], 'qty': str(v)} for k, v in spec.items() if v])
            extra = {'difference_reason': 'Diferencia ficticia registrada para la prueba'} if i in (3, 7) else {}
            r = self.post_('/api/caja/close', session_id=str(sid), counts=counts, confirm='1', confirmed_name='Persona de prueba', reserved='0', delivered_to='Administración ficticia', **extra)
            assert r['status'] == 200, r

    def open_history(self, browser, base, width, height):
        context = browser.new_context(viewport={'width': width, 'height': height})
        name, value = self.cookie.split('=', 1)
        context.add_cookies([{'name': name, 'value': value, 'url': base}])
        page = context.new_page()
        page.errors = []
        page.on('pageerror', lambda e: page.errors.append(str(e)))
        page.on('console', lambda m: m.type == 'error' and page.errors.append(m.text))
        page.goto(base + '/#cash')
        tab = page.locator('.cj-tabs [data-tab=historial]')
        expect(tab).to_be_visible(timeout=30000)
        tab.click()
        expect(page.locator('.cjh5-table tbody tr, .cjh-table tbody tr').first).to_be_visible(timeout=30000)
        page.wait_for_timeout(600)
        return context, page

    def test_capture_before(self):
        """Solo con CJH_BEFORE=1 (código publicado): capturas de referencia «antes»."""
        if os.getenv('CJH_BEFORE') != '1':
            self.skipTest('Referencia «antes»: se ejecuta con el código publicado')
        self.seed()
        base = self.serve()
        with sync_playwright() as playwright:
            browser = playwright.chromium.launch()
            for w, h in ((1366, 768), (390, 844)):
                context, page = self.open_history(browser, base, w, h)
                page.screenshot(path=os.path.join(self.SHOTS, 'antes-%d.png' % w))
                if w < 1000:
                    page.locator('.cjh-results').scroll_into_view_if_needed()
                    page.wait_for_timeout(300)
                    page.screenshot(path=os.path.join(self.SHOTS, 'antes-%d-tabla.png' % w))
                context.close()
            browser.close()

    def test_tabla_filtros_detalle_y_anchos(self):
        self.seed()
        totals = self.request('/api/caja/history', cookie=self.cookie)['body']['totals']
        base = self.serve()
        with sync_playwright() as playwright:
            browser = playwright.chromium.launch()
            context, page = self.open_history(browser, base, 1366, 768)
            # Indicadores = servidor (sin cantidades fijas en el código).
            kpis = page.locator('.cjh5-kpi strong').all_inner_texts()
            self.assertEqual(kpis[0], str(totals['count']))
            self.assertEqual(kpis[2], str(totals['with_difference']))
            self.assertEqual(totals['with_difference'], 2)
            # Ocho columnas, sin desplazamiento horizontal y acciones sin tapar datos.
            self.assertEqual(page.locator('.cjh5-table thead th').count(), 8)
            geo = page.evaluate("""()=>{const f=document.querySelector('.cjh5-frame');const row=document.querySelector('.cjh5-table tbody tr');
                const acts=row.querySelector('[data-col=acts]').getBoundingClientRect(),diff=row.querySelector('[data-col=diff]').getBoundingClientRect();
                const chip=row.querySelector('.cjh5-badge').getBoundingClientRect();
                return {chipOut:chip.right>diff.right+0.5||chip.right>acts.left,scroll:f.scrollWidth-f.clientWidth,overlap:acts.left<diff.right-0.5,doc:document.documentElement.scrollWidth-innerWidth,
                        fs:parseFloat(getComputedStyle(row.querySelector('td')).fontSize)}}""")
            self.assertEqual((geo['scroll'], geo['overlap'], geo['doc'], geo['chipOut']), (0, False, 0, False), geo)
            self.assertTrue(13 <= geo['fs'] <= 14, geo)
            # Paginación: 20 por página por defecto, luego 10.
            self.assertEqual(page.locator('.cjh5-table tbody tr').count(), 20)
            page.locator('.cjh5-pager [aria-label="Página siguiente"]').click()
            self.assertEqual(page.locator('.cjh5-table tbody tr').count(), totals['count'] - 20)
            page.locator('.cjh5-size select').select_option('10')
            self.assertEqual(page.locator('.cjh5-table tbody tr').count(), 10)
            # Orden por diferencia (descendente): primero el sobrante.
            page.locator('.cjh5-table th[data-col=diff] .cjh5-sort').click()
            expect(page.locator('.cjh5-table th[data-col=diff]')).to_have_attribute('aria-sort', 'descending')
            self.assertEqual(page.locator('.cjh5-table tbody tr').first.get_attribute('data-tone'), 'over')
            # Búsqueda por número de cierre.
            page.locator('.cjh5-search input').fill('CJ-000004')
            expect(page.locator('.cjh5-table tbody tr')).to_have_count(1, timeout=5000)
            expect(page.locator('.cjh5-badge[data-tone=over]').first).to_be_visible()
            page.locator('.cjh5-search input').fill('')
            expect(page.locator('.cjh5-table tbody tr')).to_have_count(10, timeout=5000)
            # Filtros: turno y diferencia.
            page.locator('.cjh5-filters-btn').click()
            page.locator('.cjh5-filter-panel select[name=difference]').select_option('con')
            expect(page.locator('.cjh5-table tbody tr')).to_have_count(2, timeout=5000)
            expect(page.locator('.cjh5-kpi strong').first).to_have_text('2')
            page.locator('.cjh5-clear').first.click()
            expect(page.locator('.cjh5-kpi strong').first).to_have_text(str(totals['count']), timeout=5000)
            # Rango rápido «Hoy» (todas las cajas de prueba son de hoy) y vuelta.
            page.locator('.cjh5-range[data-range=hoy]').click()
            expect(page.locator('.cjh5-kpi strong').first).to_have_text(str(totals['count']), timeout=5000)
            page.locator('.cjh5-range[data-range=ayer]').click()
            expect(page.locator('.cjh5-results .inv-empty')).to_be_visible(timeout=5000)
            page.locator('.cjh5-range[data-range=ayer]').click()
            expect(page.locator('.cjh5-table tbody tr').first).to_be_visible(timeout=5000)
            # Panel lateral: datos reales, Escape lo cierra y el foco vuelve.
            first = page.locator('.cjh5-table tbody tr').first
            code = first.locator('.cjh5-code').inner_text()
            first.locator('.cjh5-icon-btn').first.scroll_into_view_if_needed()   # el clic no debe desplazar después de medir
            page.wait_for_timeout(150)
            scroll_before = page.evaluate('scrollY')
            first.locator('.cjh5-icon-btn').first.click()
            drawer = page.locator('dialog.cjh5-drawer')
            expect(drawer.locator('.cjh5-block')).to_have_count(4, timeout=8000)
            self.assertIn(code, drawer.locator('h3').inner_text())
            text = drawer.inner_text()
            for label in ('Información general', 'Conciliación del efectivo', 'Pagos electrónicos', 'Auditoría', 'Fondo inicial', 'Efectivo esperado', 'Duración'):
                self.assertIn(label, text)
            if self.SHOTS:
                page.screenshot(path=os.path.join(self.SHOTS, 'despues-detalle-1366.png'))
            page.keyboard.press('Escape')
            expect(drawer).to_have_count(0)
            self.assertEqual(page.evaluate('document.activeElement.getAttribute("aria-label")'), 'Ver detalle de ' + code)
            self.assertEqual(page.evaluate('scrollY'), scroll_before)
            # Ajuste posterior (administración): las cifras originales no cambian.
            first.locator('.cjh-more').click()
            page.locator('.cjh-menu [role=menuitem]', has_text='Registrar ajuste').click()
            dialog = page.locator('dialog[open]').last
            dialog.locator('[name=amount]').fill('1')
            dialog.locator('[name=reason]').fill('Ajuste ficticio desde la prueba de interfaz')
            dialog.locator('button[type=submit]').click()
            expect(page.locator('.cjh5-badge[data-tone=adj]').first).to_be_visible(timeout=8000)
            after = self.request('/api/caja/history', cookie=self.cookie)['body']['totals']
            for key in ('count', 'income_cents', 'outgo_cents', 'cash_in_cents', 'electronic_in_cents', 'with_difference'):
                self.assertEqual(after[key], totals[key], key)
            # Exportar: el menú ofrece los tres formatos.
            page.locator('.cjh5-head .sab', has_text='Exportar').click()
            self.assertEqual(page.locator('.cjh5-export [role=menuitem]').all_inner_texts(), ['Informe PDF', 'Excel (.xlsx)', 'CSV'])
            page.keyboard.press('Escape')
            expect(page.locator('.cjh5-export')).to_have_count(0)
            self.assertEqual(page.errors, [])
            context.close()
            # Todos los anchos: sin desbordamiento; tarjetas por debajo de 900 px de módulo.
            for w, h in WIDTHS:
                context, page = self.open_history(browser, base, w, h)
                info = page.evaluate("""()=>{const t=document.querySelector('.cjh5-table tbody tr');const over=[...document.querySelectorAll('.cjh5 *')].filter(n=>{const r=n.getBoundingClientRect();return r.width&&r.right>innerWidth+1}).map(n=>n.className).slice(0,5);
                    return {doc:document.documentElement.scrollWidth-innerWidth,frame:(f=>f.scrollWidth-f.clientWidth)(document.querySelector('.cjh5-frame')),cards:getComputedStyle(t).display==='grid',over,
                            acts:(()=>{const a=t.querySelector('[data-col=acts]').getBoundingClientRect();return a.width>0&&a.right<=innerWidth})()}}""")
                print('ANCHO', w, info, flush=True)
                self.assertEqual((info['doc'], info['frame'], info['over']), (0, 0, []), (w, info))
                self.assertTrue(info['acts'], (w, info))
                self.assertEqual(page.errors, [], w)
                if self.SHOTS and w in (1366, 1920):
                    page.locator('.cj-module').screenshot(path=os.path.join(self.SHOTS, 'despues-modulo-%d.png' % w))
                if self.SHOTS:
                    page.screenshot(path=os.path.join(self.SHOTS, 'despues-%d.png' % w))
                    if w < 1000:
                        page.locator('.cjh5-results').scroll_into_view_if_needed()
                        page.wait_for_timeout(300)
                        page.screenshot(path=os.path.join(self.SHOTS, 'despues-%d-tabla.png' % w))
                        page.locator('.cjh5-kpis').scroll_into_view_if_needed()
                        page.wait_for_timeout(300)
                        page.screenshot(path=os.path.join(self.SHOTS, 'despues-%d-indicadores.png' % w))
                context.close()
            browser.close()


if __name__ == '__main__':
    unittest.main()
