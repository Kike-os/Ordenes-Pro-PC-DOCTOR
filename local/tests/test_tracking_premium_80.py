"""Seguimiento de Órdenes 8.0 · Enterprise Compact. Base temporal y datos FICTICIOS: no se envían mensajes, no se cobra, no se imprime.
Servidor: etapas técnicas de cinco segmentos con evidencia, búsqueda por código de equipo y presupuesto vigente con su identificador.
Navegador: cuatro indicadores que filtran, barra en una línea, tabla de siete columnas, panel lateral Presupuestos Premium 7.0,
prioridad, equipos múltiples, acciones con teclado y anchos 1920/1366/1024/768/390/320 sin desbordamiento."""
from http.server import ThreadingHTTPServer
from threading import Thread
import os
import unittest

import app
import test_app

try:
    from playwright.sync_api import sync_playwright, expect
except ImportError:
    sync_playwright = None

SHOTS = '/workspaces/respaldos-ordenes-pro/capturas/seguimiento-80'
app.os.environ.setdefault('LOGIN_CAPTCHA', 'off')


class Base(unittest.TestCase):
    setUpClass = classmethod(test_app.SecurityTests.setUpClass.__func__)
    setUp, tearDown, request, login, order_data = (test_app.SecurityTests.setUp, test_app.SecurityTests.tearDown, test_app.SecurityTests.request,
                                                   test_app.SecurityTests.login, test_app.SecurityTests.order_data)

    def seed(self):
        """Seis órdenes ficticias en estados distintos, una con dos equipos, un presupuesto enviado y otro aprobado con abono."""
        self.cookie, self.csrf = cookie, csrf = self.login()
        post = lambda path, body: self.request(path, body, cookie=cookie, csrf=csrf)
        mk = lambda key, **extra: post('/api/orders', self.order_data(dict({'email': key + '@example.invalid', 'brand': 'HP', 'model': 'Modelo ' + key,
                                                                           'serial': 'SER-' + key.upper(), 'request_key': 'seg80-order-' + key.rjust(6, '0')}, **extra)))['body']['id']
        status = lambda oid, value: post('/api/order-status', {'id': str(oid), 'status': value, 'comment': ''})
        ids = {}
        ids['recibida'] = mk('a1', client='Cliente Uno Ficticio')
        ids['diagnostico'] = mk('a2', brand='Lenovo', client='Cliente Dos Ficticio');status(ids['diagnostico'], 'diagnostico')
        ids['repuesto'] = mk('a3', brand='Dell');status(ids['repuesto'], 'diagnostico')
        ids['pruebas'] = mk('a4', brand='Asus');status(ids['pruebas'], 'reparacion');status(ids['pruebas'], 'pruebas')
        ids['listo'] = mk('a5', brand='Acer');status(ids['listo'], 'reparacion');status(ids['listo'], 'listo')
        ids['unidad2'] = post('/api/orders', self.order_data({'email': 'a5@example.invalid', 'brand': 'Acer', 'model': 'Modelo b2', 'serial': 'SER-B2',
                                                              'request_key': 'seg80-order-0000b2', 'group_order_id': str(ids['listo']), 'new_unit': '1'}))['body']['id']
        with app.connect() as c:
            # «Esperando repuesto» exige una solicitud de repuesto en el flujo real; aquí basta el estado (base temporal ficticia).
            c.execute("UPDATE orders SET priority='alta',status='esperando_repuesto' WHERE id=?", (ids['repuesto'],));c.commit()
        # Presupuesto enviado (diagnóstico) y presupuesto aprobado con abono (pruebas).
        q1 = post('/api/orders/%d/quote' % ids['diagnostico'], {})['body']['id']
        post('/api/quotes/%d' % q1, {'action': 'save', 'items': [{'description': 'Servicio ficticio de diagnóstico', 'category': 'servicio', 'quantity': 1, 'unit_cents': 2500, 'taxed': True}]})
        post('/api/quotes/%d' % q1, {'action': 'send'})
        q2 = post('/api/orders/%d/quote' % ids['pruebas'], {})['body']['id']
        post('/api/quotes/%d' % q2, {'action': 'save', 'items': [{'description': 'Pantalla ficticia', 'category': 'repuesto', 'quantity': 1, 'unit_cents': 8000, 'taxed': True},
                                                                 {'description': 'Mano de obra ficticia', 'category': 'servicio', 'quantity': 1, 'unit_cents': 2000, 'taxed': True}]})
        post('/api/quotes/%d' % q2, {'action': 'send'})
        items = [i['id'] for i in self.request('/api/quotes/%d' % q2, cookie=cookie)['body']['quote']['items']]
        post('/api/quotes/%d' % q2, {'action': 'decide', 'approved': ','.join(map(str, items)), 'note': 'Aprobó por teléfono (ficticio)'})
        self.ids, self.quotes = ids, {'enviado': q1, 'aprobado': q2}
        return ids

    def snapshot(self):
        with app.connect() as c:
            return tuple(c.execute(sql).fetchone()[:] for sql in ('SELECT COUNT(*),GROUP_CONCAT(status) FROM orders', 'SELECT COUNT(*) FROM order_history',
                                                                  'SELECT COUNT(*),COALESCE(SUM(amount_cents),0) FROM order_payments', 'SELECT COUNT(*),GROUP_CONCAT(status) FROM quotes'))


class ServerTests(Base):
    def test_cinco_etapas_con_evidencia_tonos_y_entregadas_hoy(self):
        ids = self.seed();cookie = self.cookie;before = self.snapshot()
        rows = {r['id']: r for r in self.request('/api/tracking?phase=todas&size=50', cookie=cookie)['body']['rows']}
        seg = lambda oid: [s['state'] for s in rows[oid]['steps']['segments']]
        self.assertEqual([s['label'] for s in rows[ids['recibida']]['steps']['segments']], ['Recepción', 'Diagnóstico', 'Reparación', 'Pruebas y calidad', 'Listo para entregar'])
        self.assertEqual(seg(ids['recibida']), ['current', 'pending', 'pending', 'pending', 'pending'])
        self.assertEqual(seg(ids['repuesto']), ['done', 'done', 'current', 'pending', 'pending'])
        self.assertEqual(rows[ids['repuesto']]['steps']['tone'], 'repuesto')          # esperando repuesto: naranja, no violeta
        self.assertEqual(seg(ids['listo']), ['done', 'unrecorded', 'done', 'unrecorded', 'current'])  # sin diagnóstico ni pruebas registrados: no se marcan completados
        self.assertEqual(seg(ids['pruebas'])[3], 'current')
        self.assertEqual((rows[ids['listo']]['steps']['tone'], rows[ids['listo']]['steps']['position']), ('listo', 5))
        # Presupuesto vigente con su identificador (para abrir el panel lateral) y saldo real.
        self.assertEqual(rows[ids['pruebas']]['quote']['id'], self.quotes['aprobado']);self.assertEqual(rows[ids['pruebas']]['finance']['balance_cents'], 10000)
        self.assertIsNone(rows[ids['recibida']]['quote'])
        # Búsqueda por código de equipo y vista «Entregadas hoy».
        with app.connect() as c:
            dev = c.execute('SELECT d.code FROM orders o JOIN devices d ON d.id=o.device_id WHERE o.id=?', (ids['diagnostico'],)).fetchone()[0]
        if dev:
            found = [r['id'] for r in self.request('/api/tracking?' + app.urlencode({'q': dev, 'phase': 'todas'}), cookie=cookie)['body']['rows']]
            self.assertIn(ids['diagnostico'], found)
        post = lambda path, body: self.request(path, body, cookie=cookie, csrf=self.csrf)
        with app.connect() as c:
            c.execute("UPDATE orders SET status='entregado',delivered_at=? WHERE id=?", (app.reception_now().isoformat(), ids['recibida']));c.commit()
        today = self.request('/api/tracking?phase=hoy', cookie=cookie)['body']
        self.assertEqual([r['id'] for r in today['rows']], [ids['recibida']]);self.assertEqual(today['phases']['entregadas_hoy'], 1)
        done = next(r for r in today['rows'])['steps'];self.assertTrue(done['delivered']);self.assertEqual({s['state'] for s in done['segments']}, {'done'})
        self.assertEqual(self.request('/api/tracking?phase=otra', cookie=cookie)['status'], 400)
        with app.connect() as c:  # consultar no escribe nada (salvo la entrega simulada arriba)
            self.assertEqual(c.execute('SELECT COUNT(*) FROM order_history').fetchone()[0], before[1][0])


@unittest.skipUnless(sync_playwright, 'Playwright no está instalado')
class Capture(Base):
    def serve(self):
        server = ThreadingHTTPServer(('127.0.0.1', 0), app.Handler)
        Thread(target=server.serve_forever, daemon=True).start()
        self.addCleanup(server.server_close);self.addCleanup(server.shutdown)
        base = 'http://127.0.0.1:%s' % server.server_port
        os.environ['APP_URL'] = base
        return base

    def page(self, browser, base, w=1366, h=768):
        ctx = browser.new_context(viewport={'width': w, 'height': h}, reduced_motion='reduce')
        name, value = self.cookie.split('=', 1)
        ctx.add_cookies([{'name': name, 'value': value, 'url': base}])
        p = ctx.new_page();errors = []
        p.on('pageerror', lambda e: errors.append(str(e)))
        p.on('console', lambda m: errors.append('console: ' + m.text) if m.type == 'error' else None)
        p.goto(base + '/#home')
        return ctx, p, errors

    @unittest.skipUnless(os.getenv('SEG80_BEFORE'), 'solo para la captura «antes»')
    def test_before(self):
        self.seed();base = self.serve();os.makedirs(SHOTS, exist_ok=True)
        with sync_playwright() as pw:
            br = pw.chromium.launch();ctx, p, e = self.page(br, base)
            p.wait_for_selector('.tracking-row', timeout=20000);p.wait_for_timeout(1500)
            board = p.locator('.tracking-board').first
            board.scroll_into_view_if_needed();p.wait_for_timeout(500)
            p.screenshot(path=SHOTS + '/antes-1366.png')
            board.screenshot(path=SHOTS + '/antes-1366-tabla.png')
            print('ALTO', board.bounding_box(), e)

    def test_tabla_indicadores_panel_lateral_teclado_y_anchos(self):
        ids = self.seed();base = self.serve();os.makedirs(SHOTS, exist_ok=True);before = self.snapshot()
        with sync_playwright() as pw:
            br = pw.chromium.launch();ctx, p, errors = self.page(br, base)
            root = p.locator('#operations-activity.trk8')
            expect(root.locator('.tracking-row').first).to_be_visible(timeout=20000)
            # Cuatro indicadores con totales reales; siete columnas en orden.
            kpis = root.locator('.trk8-kpi');expect(kpis).to_have_count(4)
            expect(kpis.nth(0)).to_contain_text('Órdenes activas');expect(kpis.nth(0).locator('.trk8-kpi-value')).to_have_text('6')
            expect(kpis.nth(1).locator('.trk8-kpi-value')).to_have_text('1');expect(kpis.nth(3)).to_contain_text('$0,00 por cobrar')
            heads = [t.strip().lower() for t in root.locator('thead th').all_inner_texts()]
            self.assertEqual(heads, ['orden y cliente', 'cliente', 'estado técnico', 'presupuesto y pagos', 'último seguimiento', 'técnico', 'acciones'])
            # Barra de herramientas en una sola línea (fases, buscador y filtros a la misma altura).
            tops = [(lambda b: b['y'] + b['height'] / 2)(root.locator(sel).bounding_box()) for sel in ('.tracking-phases', '.trk8-search', '.tracking-more')]
            self.assertLess(max(tops) - min(tops), 8, tops)
            # Estado técnico separado del dinero: cinco segmentos de 6 px y ningún importe en esa columna.
            row = lambda oid: root.locator('.tracking-row[data-order="%d"]' % oid)
            steps = row(ids['repuesto']).locator('.trk8-steps')
            expect(steps.locator('i')).to_have_count(5);expect(steps).to_have_attribute('data-tone', 'repuesto')
            self.assertEqual(round(steps.locator('i').first.bounding_box()['height']), 6)
            self.assertIn('Etapa 3 de 5', steps.get_attribute('aria-label'))
            self.assertNotIn('$', row(ids['pruebas']).locator('td').nth(2).inner_text())
            # Prioridad alta: bandera y línea ámbar; equipos múltiples: «Equipo 1/2».
            expect(row(ids['repuesto']).locator('.trk8-flag')).to_have_attribute('aria-label', 'Prioridad alta')
            self.assertIn('inset', row(ids['repuesto']).evaluate('n=>getComputedStyle(n).boxShadow+" "+getComputedStyle(n.querySelector("td")).boxShadow'))
            expect(row(ids['listo']).locator('.tracking-unit')).to_have_text('Equipo 1/2')
            # Presupuesto y pago: estados reales.
            expect(row(ids['recibida']).locator('.trk8-quote')).to_have_text('Crear presupuesto')
            expect(row(ids['diagnostico']).locator('.trk8-quote')).to_have_text('Pendiente de aprobación')
            expect(row(ids['pruebas']).locator('.trk8-quote')).to_have_text('Presupuesto aprobado')
            expect(row(ids['pruebas']).locator('.trk8-pay')).to_have_text('Saldo pendiente $100,00')
            # Al menos cuatro órdenes visibles en la tabla a 1366×768.
            wrap = root.locator('.tracking-carousel').bounding_box();first = root.locator('.tracking-row').first.bounding_box()
            # Seguimiento 6.0: el encabezado de columnas queda solo para lectores de pantalla (--track-head: 0 px en escritorio).
            head = float(root.locator('.tracking-carousel').evaluate("n=>parseFloat(getComputedStyle(n).getPropertyValue('--track-head'))||0"))
            self.assertGreaterEqual((wrap['height'] - head) / first['height'], 3.9, (wrap, first, head))
            root.evaluate('n=>n.scrollIntoView({block:"start"})');p.wait_for_timeout(300);p.screenshot(path=SHOTS + '/resumen-1366.png')
            # Indicadores filtran: listas para entregar → solo el equipo listo; volver a activas.
            kpis.nth(1).click();expect(kpis.nth(1)).to_have_attribute('aria-pressed', 'true')
            expect(root.locator('.tracking-row')).to_have_count(1);expect(root.locator('.tracking-chips')).to_contain_text('Listas para entregar')
            kpis.nth(0).click();expect(root.locator('.tracking-row')).to_have_count(6)
            # Buscador: por serie y por modelo.
            search = root.locator('.trk8-search input');search.fill('SER-A4');expect(root.locator('.tracking-row')).to_have_count(1)
            search.fill('Modelo a3');expect(root.locator('.tracking-row')).to_have_count(1);search.fill('');expect(root.locator('.tracking-row')).to_have_count(6)
            # Filtros avanzados se despliegan.
            root.locator('.tracking-more').click();expect(root.locator('#tracking-advanced')).to_be_visible();root.locator('.tracking-more').click()
            # Panel lateral Presupuestos Premium 7.0 (presupuesto aprobado con saldo).
            row(ids['pruebas']).locator('.trk8-money').click()
            drawer = p.locator('dialog.qp7-drawer[open]');expect(drawer.locator('.qp7-section').first).to_be_visible(timeout=15000)
            expect(drawer).to_contain_text('Pantalla ficticia');expect(drawer).to_contain_text('Mano de obra ficticia')
            expect(drawer.locator('.qp7-totals')).to_contain_text('$100,00');expect(drawer.locator('.pay-progress')).to_be_visible()
            expect(drawer).to_contain_text('Historial de pagos (0)');expect(drawer.locator('.qp7-section').filter(has_text='Historial de aprobaciones')).to_be_visible()
            expect(drawer.get_by_role('link', name='Ver PDF')).to_have_attribute('href', '/api/quotes/%d/pdf' % self.quotes['aprobado'])
            expect(drawer.get_by_role('link', name='Descargar PDF')).to_have_attribute('download', '')
            expect(drawer.locator('button.qp7-wa')).to_be_disabled()   # aprobado: el recordatorio solo aplica mientras espera la decisión
            p.wait_for_timeout(400);p.screenshot(path=SHOTS + '/panel-presupuesto-1366.png')
            # Registrar abono abre el flujo existente (con su confirmación); el abono se registra con la API y el panel lo refleja.
            drawer.get_by_role('button', name='Registrar abono').click()
            pay = p.locator('dialog.pay-pro[open], dialog[open]:has(form.pay-form)').last;expect(pay).to_be_visible(timeout=10000)
            pay.locator('button', has_text='Cancelar').first.click() if pay.locator('button', has_text='Cancelar').count() else p.keyboard.press('Escape')
            # Abono ficticio con la misma API del sistema (desde la sesión del navegador, con su CSRF).
            r = p.evaluate("api('/api/orders/%d/payments',{amount:'40',method:'efectivo',scope:'equipo',request_key:'seg80-abono-0001-ficticio'}).then(x=>x.ok!==false)" % ids['pruebas'])
            self.assertTrue(r)
            p.keyboard.press('Escape') if p.locator('dialog.qp7-drawer[open]').count() else None
            expect(p.locator('dialog.qp7-drawer')).to_have_count(0)
            # Mientras se usa la tabla, la sincronización espera (sin saltos); al soltarla se aplica el cambio de pago sin recargar.
            p.mouse.move(2, 2);p.evaluate('document.activeElement&&document.activeElement.blur()');p.evaluate('trackingView.refresh()')
            expect(row(ids['pruebas']).locator('.trk8-pay')).to_have_text('Abono $40,00 · saldo $60,00', timeout=10000)
            row(ids['pruebas']).locator('.trk8-money').focus();p.keyboard.press('Enter')
            drawer = p.locator('dialog.qp7-drawer[open]');expect(drawer).to_contain_text('Historial de pagos (1)', timeout=15000)
            p.keyboard.press('Escape');expect(p.locator('dialog.qp7-drawer')).to_have_count(0)
            # Presupuesto enviado: WhatsApp con plantilla disponible para administración (abre el compositor; no envía nada).
            row(ids['diagnostico']).locator('.trk8-money').click()
            drawer = p.locator('dialog.qp7-drawer[open]');expect(drawer.locator('button.qp7-wa')).to_be_enabled(timeout=15000);p.keyboard.press('Escape')
            # Sin presupuesto: el panel ofrece crearlo.
            row(ids['recibida']).locator('.trk8-money').click()
            drawer = p.locator('dialog.qp7-drawer[open]');expect(drawer.get_by_role('button', name='Crear presupuesto')).to_be_visible(timeout=15000);p.keyboard.press('Escape')
            # Acciones con nombre accesible y foco visible.
            acts = row(ids['diagnostico']).locator('.tracking-actions')
            for name in ('ver', 'historial', 'qr', 'ticket'):
                expect(acts.locator('[data-action=%s]' % name)).to_have_attribute('aria-label', __import__('re').compile('.+'))
            acts.locator('[data-action=historial]').click();expect(p.locator('dialog.hx6-drawer .hx6-item').first).to_be_visible(timeout=10000);p.keyboard.press('Escape')
            # Sin desplazamiento horizontal en ningún ancho.
            for w, h in ((1920, 1080), (1366, 768), (1024, 768), (768, 1024), (390, 844), (320, 700)):
                p.set_viewport_size({'width': w, 'height': h});p.wait_for_timeout(500)
                over = p.evaluate('document.documentElement.scrollWidth-innerWidth');self.assertLessEqual(over, 0, (w, over))
                inner = root.evaluate('n=>[...n.querySelectorAll("*")].filter(e=>e.offsetParent&&e.getBoundingClientRect().right>n.getBoundingClientRect().right+1&&!e.closest(".tracking-carousel")).length')
                self.assertEqual(inner, 0, (w, inner))
                root.scroll_into_view_if_needed();p.screenshot(path=SHOTS + '/w%d.png' % w)
            self.assertEqual([e for e in errors if 'favicon' not in e], [])
        after = self.snapshot();self.assertEqual(after[0], before[0]);self.assertEqual(after[3], before[3])   # órdenes y presupuestos intactos

    @unittest.skipUnless(os.getenv('SEG80_LOOK'), 'solo para revisar capturas')
    def test_look(self):
        self.seed();base = self.serve();os.makedirs(SHOTS, exist_ok=True)
        with sync_playwright() as pw:
            br = pw.chromium.launch()
            for w, h in ((1366, 768), (390, 844)):
                ctx, p, e = self.page(br, base, w, h)
                p.wait_for_selector('.trk8 .tracking-row', timeout=20000);p.wait_for_timeout(1500)
                board = p.locator('.tracking-board').first;board.scroll_into_view_if_needed();p.wait_for_timeout(400)
                p.screenshot(path=SHOTS + '/look-%d.png' % w)
                if w == 1366:
                    p.locator('.trk8-money').nth(2).click();p.wait_for_selector('dialog.qp7-drawer .qp7-section', timeout=15000);p.wait_for_timeout(800)
                    p.screenshot(path=SHOTS + '/look-drawer.png')
                print(w, board.bounding_box(), p.evaluate('document.documentElement.scrollWidth'), e)
                ctx.close()


if __name__ == '__main__':
    unittest.main()
