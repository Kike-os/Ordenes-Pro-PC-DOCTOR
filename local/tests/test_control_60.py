"""Centro de Control Técnico Premium 6.0 · Enterprise Compact (docs/CENTRO-DE-CONTROL-6.0.md).

Base temporal y datos ficticios. Comprueba:
- capacidad del taller configurable solo por administración (auditada), sin porcentaje inventado mientras no exista;
- gastos operativos sin retiros ni depósitos al banco, retiros por separado y el cálculo anterior de egresos intacto (ADI);
- capital invertido = compras del Kardex menos anuladas; resultado y margen de caja con su método;
- series financieras por período coherentes con el resumen y solo para administración;
- detalle de cancelaciones;
- interfaz (Playwright): cabecera, filtros rápidos, tarjetas, barras, gráficas con ampliación/PNG/tabla, ojo financiero,
  configuración persistente, vista ejecutiva, Mission Control con rotación y Escape, sin desbordamiento en 1920/1366/390/320."""
import os
import unittest
from datetime import timedelta

import test_collections as base  # prepara la ruta de importación y la base temporal
import app
import mission_control
import reports

try:
    from playwright.sync_api import sync_playwright, expect
except ImportError:  # pragma: no cover
    sync_playwright = None

SHOTS = os.getenv('CC6_CAPTURE_DIR')


class Base(unittest.TestCase):
    B = base.CollectionsTests
    setUpClass = classmethod(B.setUpClass.__func__)
    setUp, tearDown, request, login, order_data = B.setUp, B.tearDown, B.request, B.login, B.order_data
    form, prepare, paid_order, configure, part, link = B.form, B.prepare, B.paid_order, B.configure, B.part, B.link
    order, fresh, pay, set_status, deliver, setup_order, get = B.order, B.fresh, B.pay, B.set_status, B.deliver, B.setup_order, B.get

    def send(self, path, data):
        return self.request(path, data, cookie=self.cookie, csrf=self.csrf)

    def cash(self, *movements):
        """Turno de caja ficticio con egresos (kind, centavos). Devuelve los ids."""
        now = app.reception_now().isoformat(timespec='seconds')
        with app.connect() as c:
            reg = c.execute('SELECT id FROM cash_registers ORDER BY id LIMIT 1').fetchone()[0]
            sid = c.execute("INSERT INTO cash_sessions(code,register_id,shift,cashier_id,opened_by,opened_at,opening_cents,status) VALUES (?,?,?,?,?,?,0,'abierta')",
                            ('CJ-T-%d' % len(movements), reg, 'Mañana', self.uid, self.uid, now)).lastrowid
            for kind, cents in movements:
                c.execute("INSERT INTO cash_movements(session_id,direction,kind,method,amount_cents,concept,created_by,created_at) VALUES (?,'egreso',?,'efectivo',?,?,?,?)",
                          (sid, kind, cents, 'Movimiento ficticio ' + kind, self.uid, now))
            c.commit()


class ServerTests(Base):
    def login_admin(self):
        self.cookie, self.csrf = self.login()

    def test_capacity_admin_only_audited_and_never_invented(self):
        self.login_admin()
        today = app.reception_now().date()
        with app.connect() as c:
            ind = reports.build(c, reports.parse_filters({}, today), today)['indicators']['capacity']
        self.assertIsNone(ind['percent']);self.assertFalse(ind['configured'])
        self.assertEqual(self.send('/api/reports/capacity', {'capacity': 'abc'})['status'], 400)
        self.assertEqual(self.send('/api/reports/capacity', {'capacity': '0.5'})['status'], 400)
        self.assertEqual(self.send('/api/reports/capacity', {'capacity': '10001'})['status'], 400)
        self.setup_order();self.cookie, self.csrf = self.login()
        got = self.send('/api/reports/capacity', {'capacity': '20'})
        self.assertEqual((got['status'], got['body']['capacity']), (200, 20))
        board = self.get('/api/reports')['board']
        cap = board['indicators']['capacity']
        self.assertEqual((cap['total'], cap['value']), (20, board['kpis']['active']))
        self.assertEqual(cap['percent'], round(board['kpis']['active'] * 100 / 20))
        with app.connect() as c:
            self.assertEqual(c.execute("SELECT COUNT(*) FROM audit WHERE action='workshop_capacity'").fetchone()[0], 1)
        self.assertEqual(self.send('/api/reports/capacity', {'capacity': ''})['body']['capacity'], None)
        self.assertIsNone(self.get('/api/reports')['board']['indicators']['capacity']['percent'])
        # Técnico: no puede cambiarla; sin sesión ni CSRF tampoco.
        self.assertEqual(self.request('/api/reports/capacity', {'capacity': '5'}, cookie=self.cookie)['status'], 403)
        with app.connect() as c:
            c.execute("UPDATE users SET role='tecnico' WHERE id=?", (self.uid,));c.commit()
        self.assertEqual(self.send('/api/reports/capacity', {'capacity': '5'})['status'], 403)
        self.assertEqual(self.request('/api/reports/capacity', {'capacity': '5'})['status'], 401)

    def test_expenses_without_withdrawals_and_previous_calculation_intact(self):
        self.login_admin()
        self.cash(('gasto_operativo', 1000), ('pago_proveedor', 2500), ('retiro', 500), ('deposito_banco', 300))
        got = self.get('/api/reports/summary')
        self.assertEqual(got['operating_expenses']['month'], 3500)                   # sin retiro ni depósito
        self.assertEqual(got['withdrawals']['month'], 500)
        self.assertEqual(got['expenses']['month'], 4300)                             # cálculo anterior (ADI) sin cambios
        self.assertIn('sin retiros', got['sources']['operating_expenses'])
        with app.connect() as c:
            self.assertEqual(set(mission_control.ledgers(c, app.reception_now())), {'sales', 'income', 'invoiced', 'expenses'})

    def test_investment_cash_result_and_margin(self):
        self.login_admin()
        oid, _ = self.setup_order(10500);self.cookie, self.csrf = self.login()
        self.pay(oid, '40,00')
        self.cash(('gasto_operativo', 1000))
        now = app.reception_now().isoformat(timespec='seconds')
        with app.connect() as c:
            c.execute('PRAGMA foreign_keys=OFF')
            c.execute("INSERT INTO inventory_movements(item_id,direction,reason,quantity,unit_cost_cents,created_at) VALUES (9999,1,'compra',2,1500,?)", (now,))
            c.execute("INSERT INTO inventory_movements(item_id,direction,reason,quantity,unit_cost_cents,created_at) VALUES (9999,-1,'anulacion_compra',1,1500,?)", (now,))
            c.execute("INSERT INTO inventory_movements(item_id,direction,reason,quantity,unit_cost_cents,created_at) VALUES (9999,-1,'venta',1,1500,?)", (now,))
            c.commit()
        got = self.get('/api/reports/summary')
        self.assertEqual(got['investment']['month'], 1500)                           # 2×15 − 1×15; la venta no cuenta
        r = got['cash_result']
        self.assertTrue(r['available'])
        self.assertEqual(r['month'], got['income']['month'] - got['operating_expenses']['month'])
        self.assertEqual(r['month_margin'], round(r['month'] * 100 / got['income']['month'], 1))
        self.assertIn('No es una utilidad contable', r['method'])
        self.assertFalse(got['profitability']['available'])                          # la rentabilidad contable sigue sin inventarse

    def test_finance_series_matches_summary_and_is_admin_only(self):
        self.login_admin()
        oid, _ = self.setup_order(10500);self.cookie, self.csrf = self.login()
        self.pay(oid, '40,00');self.cash(('gasto_operativo', 1000), ('retiro', 700))
        today = app.reception_now().date()
        s = self.get('/api/reports/finance-series?period=month&from=%s&to=%s' % (today.replace(day=1).isoformat(), today.isoformat()))
        summary = self.get('/api/reports/summary')
        self.assertEqual(len(s['keys']), 1)
        self.assertEqual(s['income'][0], summary['income']['month'])
        self.assertEqual(s['expenses'][0], summary['operating_expenses']['month'])
        self.assertEqual(s['result'][0], s['income'][0] - s['expenses'][0])
        self.assertEqual(self.request('/api/reports/finance-series?period=nope', cookie=self.cookie)['status'], 400)
        with app.connect() as c:
            c.execute("UPDATE users SET role='tecnico' WHERE id=?", (self.uid,));c.commit()
        self.assertEqual(self.request('/api/reports/finance-series', cookie=self.cookie)['status'], 403)

    def test_cancellation_stats_include_order_detail(self):
        self.login_admin()
        got = self.get('/api/cancellations/stats')
        if got.get('installed'):
            self.assertIn('rows', got)
            self.assertIsInstance(got['rows'], list)


@unittest.skipIf(sync_playwright is None, 'Playwright no está instalado')
class Capture(Base):
    def serve(self):
        from http.server import ThreadingHTTPServer
        from threading import Thread
        server = ThreadingHTTPServer(('127.0.0.1', 0), app.Handler)
        Thread(target=server.serve_forever, daemon=True).start()
        self.addCleanup(server.server_close);self.addCleanup(server.shutdown)
        base_url = 'http://127.0.0.1:%s' % server.server_port
        os.environ['APP_URL'] = base_url
        return base_url

    def seed(self):
        ids = []
        oid, _ = self.setup_order(10500);ids.append(oid);self.pay(oid, '40,00')
        for i in range(4):
            oid, _ = self.order(0, key='cc6-%d' % i);ids.append(oid)
        self.cookie, self.csrf = self.login()
        today = app.reception_now().date()
        with app.connect() as c:
            c.execute("UPDATE orders SET estimated_delivery=?,estimated_confirmed=1 WHERE id=?", ((today - timedelta(days=3)).isoformat(), ids[2]))
            c.execute("UPDATE orders SET status='listo' WHERE id=?", (ids[3],))
            c.execute("UPDATE orders SET status='entregado',delivered_at=?,estimated_delivery=?,estimated_confirmed=1 WHERE id=?",
                      (app.reception_now().isoformat(timespec='seconds'), (today + timedelta(days=1)).isoformat(), ids[1]))
            c.commit()
        self.cash(('gasto_operativo', 1200), ('retiro', 500))
        return ids

    def overflow(self, p):
        return p.evaluate("()=>{const r=document.querySelector('.cc6');const out=[];if(document.documentElement.scrollWidth>innerWidth+1)out.push('page '+document.documentElement.scrollWidth);"
                          "for(const n of r.querySelectorAll('.cc6-card,.cc6-perf,.cc6-chart,.cc6-head,.cc6-filters,.cc6-profit,.cc6-cancel')){const b=n.getBoundingClientRect();if(b.width&&b.right>innerWidth+1)out.push(n.className+' '+Math.round(b.right));}return out;}")

    def test_dashboard_premium(self):
        ids = self.seed();base_url = self.serve()
        if SHOTS:
            os.makedirs(SHOTS, exist_ok=True)
        with sync_playwright() as pw:
            br = pw.chromium.launch()
            ctx = br.new_context(viewport={'width': 1366, 'height': 768}, reduced_motion='reduce', accept_downloads=True)
            name, value = self.cookie.split('=', 1);ctx.add_cookies([{'name': name, 'value': value, 'url': base_url}])
            p = ctx.new_page();errors = []
            p.on('pageerror', lambda e: errors.append(str(e)));p.on('console', lambda m: errors.append('console: ' + m.text) if m.type == 'error' else None)
            p.goto(base_url + '/#reports')
            root = p.locator('.cc6')
            expect(root.locator('.cc6-head .cc6-h')).to_have_text('Centro de Control Técnico', timeout=20000)
            expect(root.locator('.cc6-live b')).to_have_text('EN VIVO', timeout=20000)
            expect(root.locator('.cc6-live small')).to_contain_text('automática cada 20 s')
            for label in ('Actualizar', 'Pantalla completa', 'Vista ejecutiva', 'Configuración', 'Exportar'):
                expect(root.locator('.cc6-actions').get_by_role('button', name=label)).to_be_visible()
            # Cuatro tarjetas del taller: activas, listas, vencidas (con «Ver órdenes») y permanencia.
            cards = root.locator('[data-section=taller] .cc6-card')
            expect(cards).to_have_count(4)
            board = self.get('/api/reports')['board'];k = board['kpis']
            for key in ('active', 'ready', 'overdue', 'stay_overdue'):
                expect(root.locator('[data-section=taller] [data-kpi=%s] .cc6-value' % key)).to_have_text(str(k[key]))
            self.assertGreaterEqual(k['overdue'], 1)
            expect(root.locator('[data-kpi=overdue]')).to_have_attribute('data-alert', 'true')
            expect(root.locator('[data-kpi=overdue] .cc6-card-more')).to_be_visible()
            expect(root.locator('[data-kpi=stay_overdue]')).to_have_attribute('data-alert', 'false')   # sin pendientes: sin alerta
            # Rendimiento: 4 barras; capacidad sin configurar = «—».
            expect(root.locator('.cc6-perf')).to_have_count(4)
            expect(root.locator('[data-ind=capacity] .cc6-perf-pct')).to_have_text('—')
            # Ocho gráficas para administración.
            expect(root.locator('.cc6-chart')).to_have_count(8)
            p.wait_for_function("()=>document.querySelectorAll('.cc6-chart canvas').length>=6", timeout=20000)
            # Finanzas: 8 tarjetas en 2 filas, gastos sin el retiro.
            expect(root.locator('.cc6-fin .cc6-card')).to_have_count(8)
            expect(root.locator('[data-fin=expenses] .cc6-value')).to_have_text('$12,00', timeout=15000)
            expect(root.locator('[data-fin=withdrawals] .cc6-value')).to_have_text('$5,00')
            p.wait_for_timeout(600)
            if SHOTS:
                p.screenshot(path=SHOTS + '/tablero-1366.png')
                p.screenshot(path=SHOTS + '/tablero-1366-completo.png', full_page=True)
            self.assertEqual(self.overflow(p), [])
            # Filtro rápido «Hoy»: rango de un día, se conserva tras la actualización automática.
            root.locator('[data-quick=today]').click()
            expect(root.locator('[data-quick=today]')).to_have_attribute('aria-pressed', 'true')
            today = app.reception_now().date().isoformat()
            expect(root.locator('.cc6-filters input[type=date]').first).to_have_value(today)
            p.evaluate("document.querySelector('.cc6 .cc6-actions .cc6-btn').click()")
            p.wait_for_timeout(800)
            expect(root.locator('[data-quick=today]')).to_have_attribute('aria-pressed', 'true')
            expect(root.locator('.cc6-filters input[type=date]').nth(1)).to_have_value(today)
            # Ver órdenes de entregas vencidas.
            root.locator('[data-kpi=overdue] .cc6-card-more').click()
            expect(root.locator('.cc6-drill')).to_be_visible();expect(root.locator('.cc6-drill .control-orders li')).to_have_count(k['overdue'])
            root.locator('.cc6-drill .close-button').click();expect(root.locator('.cc6-drill')).to_be_hidden()
            root.get_by_role('button', name='Restablecer filtros').click();p.wait_for_timeout(600)
            # Gráfica: tabla, PNG y ampliación (Escape cierra).
            chart = root.locator('[data-chart=status]')
            chart.get_by_role('button', name='Ver datos en tabla').click()
            expect(chart.locator('.cc6-data table')).to_be_visible()
            with p.expect_download() as dl:
                chart.get_by_role('button', name='Exportar PNG').click()
            self.assertTrue(dl.value.suggested_filename.endswith('.png'))
            chart.get_by_role('button', name='Ampliar gráfica').click()
            expect(p.locator('dialog.cc6-zoom canvas')).to_have_count(1, timeout=10000)
            if SHOTS:
                p.wait_for_timeout(400);p.screenshot(path=SHOTS + '/grafica-ampliada.png')
            p.keyboard.press('Escape');expect(p.locator('dialog.cc6-zoom')).to_have_count(0)
            # Ojo: oculta todos los importes y se recuerda.
            root.locator('.cc6-eye').click()
            expect(root.locator('[data-fin=income] .cc6-value')).to_have_text('••••••')
            expect(root.locator('[data-chart=income] .cc6-hidden-note')).to_be_visible()
            p.reload();expect(root.locator('[data-fin=income] .cc6-value')).to_have_text('••••••', timeout=20000)
            root.locator('.cc6-eye').click();expect(root.locator('[data-fin=income] .cc6-value')).not_to_have_text('••••••')
            # Vista ejecutiva.
            root.get_by_role('button', name='Vista ejecutiva').click()
            ex = p.locator('dialog.cc6-exec')
            expect(ex.locator('.cc6-exec-card')).to_have_count(8)
            expect(ex.locator('.cc6-exec-card').filter(has_text='Órdenes vencidas')).to_have_attribute('data-tone', 'bad')
            if SHOTS:
                p.wait_for_timeout(300);p.screenshot(path=SHOTS + '/vista-ejecutiva.png')
            p.keyboard.press('Escape');expect(ex).to_have_count(0)
            # Configuración: ocultar una sección y moverla; persiste al recargar; restaurar.
            root.get_by_role('button', name='Configuración').click()
            dlg = p.locator('dialog.cc6-settings')
            dlg.locator('.cc6-order li').filter(has_text='Cancelaciones de reparaciones').locator('input').uncheck()
            dlg.get_by_role('button', name='Subir Rendimiento operativo').click()
            dlg.get_by_role('button', name='Guardar preferencias').click()
            expect(root.locator('[data-section=cancelaciones]')).to_be_hidden()
            order = lambda: p.evaluate("[...document.querySelectorAll('.cc6-section')].map(s=>s.dataset.section)")
            self.assertLess(order().index('rendimiento'), order().index('periodo'))
            p.reload();expect(root.locator('.cc6-card').first).to_be_visible(timeout=20000)
            expect(root.locator('[data-section=cancelaciones]')).to_be_hidden()
            self.assertLess(order().index('rendimiento'), order().index('periodo'))
            root.get_by_role('button', name='Configuración').click()
            p.locator('dialog.cc6-settings').get_by_role('button', name='Restaurar diseño predeterminado').click()
            expect(root.locator('[data-section=cancelaciones]')).to_be_visible()
            # Capacidad configurada desde el tablero.
            root.locator('[data-ind=capacity]').get_by_role('button', name='Configurar').click()
            cap = p.locator('dialog').filter(has_text='Capacidad operativa del taller')
            cap.locator('input').fill('10');cap.get_by_role('button', name='Guardar capacidad').click()
            expect(root.locator('[data-ind=capacity] .cc6-perf-pct')).not_to_have_text('—', timeout=15000)
            expect(root.locator('[data-ind=capacity] .cc6-perf-count')).to_contain_text('de 10')
            # Mission Control: rotación y salida con Escape.
            root.get_by_role('button', name='Pantalla completa').click()
            disp = p.locator('.mc-display');expect(disp).to_be_visible()
            disp.get_by_role('button', name='Rotación: desactivada').click()
            expect(disp.locator('.mc-display-body')).to_have_attribute('data-rotating', 'true')
            expect(disp.locator('.mc-display-dots i')).to_have_count(3)
            if SHOTS:
                p.wait_for_timeout(400);p.screenshot(path=SHOTS + '/mission-control.png')
            p.keyboard.press('Escape');expect(p.locator('.mc-display')).to_have_count(0)
            # Exportar: CSV del resumen.
            root.get_by_role('button', name='Exportar', exact=True).click()
            with p.expect_download() as dl:
                root.get_by_role('menuitem', name='Resumen del tablero (CSV)').click()
            self.assertEqual(dl.value.suggested_filename, 'pc-doctor-centro-de-control.csv')
            # Resoluciones.
            for w, h in ((1920, 1080), (1024, 768), (390, 844), (320, 640)):
                p.set_viewport_size({'width': w, 'height': h});p.wait_for_timeout(500)
                self.assertEqual(self.overflow(p), [], '%d px' % w)
                if SHOTS:
                    p.screenshot(path=SHOTS + '/tablero-%d.png' % w)
            self.assertEqual(errors, [])
        # Las pruebas de la interfaz no modifican pagos ni movimientos financieros.
        with app.connect() as c:
            self.assertEqual(c.execute('SELECT COUNT(*) FROM order_payments').fetchone()[0], 1)
            self.assertEqual(c.execute('SELECT COUNT(*) FROM cash_movements').fetchone()[0], 2)


if __name__ == '__main__':
    unittest.main()
