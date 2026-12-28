"""Centro de Operaciones Premium 6.0 · Enterprise Compact (docs/CENTRO-DE-OPERACIONES-6.0.md). Base temporal y datos ficticios.

Comprueba con órdenes reales de la base temporal:
- los contadores de las seis tarjetas coinciden con la base y la tarjeta en cero queda discreta;
- la tarjeta filtra el seguimiento del inicio (y lo quita con un segundo clic); la flecha abre Órdenes con ese estado;
- entregadas separadas de las pendientes;
- barra de entregas vencidas: oculta sin vencimientos, «Ver orden» con una, cantidad y «Ver órdenes» con varias, y se retira al entregar;
- seis tarjetas en una fila en 1920 y 1366, tres columnas en tableta, dos en celular; sin desbordamiento horizontal."""
from http.server import ThreadingHTTPServer
from threading import Thread
import os
import unittest
from uuid import uuid4

import app
import test_app

try:
    from playwright.sync_api import sync_playwright, expect
except ImportError:  # pragma: no cover
    sync_playwright = None

SHOTS = os.getenv('OPS6_CAPTURE_DIR')
STATES = ['pendiente', 'reparacion', 'esperando_cliente', 'presupuesto', 'listo', 'entregado']


class Base(unittest.TestCase):
    setUpClass = classmethod(test_app.SecurityTests.setUpClass.__func__)
    setUp, tearDown, request, login, order_data = (test_app.SecurityTests.setUp, test_app.SecurityTests.tearDown, test_app.SecurityTests.request,
                                                   test_app.SecurityTests.login, test_app.SecurityTests.order_data)

    def seed(self, plan):
        """plan: lista de (estado, fecha estimada o ''). Los estados se fijan en la base temporal de la prueba."""
        cookie, csrf = self.login()
        ids = []
        for status, estimated in plan:
            got = self.request('/api/orders', self.order_data({'request_key': str(uuid4())}), cookie=cookie, csrf=csrf)
            self.assertEqual(got['status'], 201, got['body']);ids.append(got['body']['id'])
            with app.connect() as c:
                c.execute('UPDATE orders SET status=?,estimated_delivery=? WHERE id=?', (status, estimated, ids[-1]))
        return cookie, csrf, ids


class ServerTests(Base):
    def test_overdue_orders_follow_the_same_rule(self):
        cookie, _, ids = self.seed([('reparacion', '2026-01-02'), ('listo', '2026-01-03'), ('entregado', '2026-01-01'), ('espera_entrega', '2026-01-01'), ('pendiente', '')])
        data = self.request('/api/dashboard', cookie=cookie)['body']
        self.assertEqual([r['id'] for r in data['overdue_orders']], ids[:2])                      # más antigua primero; sin entregadas ni sin fecha
        self.assertEqual(sum(data['overdue_by_status'].values()), 2)
        self.assertEqual(set(data['overdue_orders'][0]), {'id', 'code', 'estimated_delivery', 'client', 'status'})
        self.assertEqual(self.request('/api/dashboard')['status'], 401)


@unittest.skipIf(sync_playwright is None, 'Playwright no está instalado')
class Capture(Base):
    def serve(self):
        server = ThreadingHTTPServer(('127.0.0.1', 0), app.Handler)
        Thread(target=server.serve_forever, daemon=True).start()
        self.addCleanup(server.server_close);self.addCleanup(server.shutdown)
        base = 'http://127.0.0.1:%s' % server.server_port;os.environ['APP_URL'] = base
        return base

    def test_cards_filters_alerts_and_layout(self):
        cookie, csrf, ids = self.seed([('pendiente', ''), ('reparacion', '2026-01-05'), ('reparacion', ''), ('presupuesto', ''), ('listo', ''), ('entregado', '')])
        base = self.serve()
        with sync_playwright() as pw:
            br = pw.chromium.launch()
            ctx = br.new_context(viewport={'width': 1366, 'height': 768}, reduced_motion='reduce')
            name, value = cookie.split('=', 1);ctx.add_cookies([{'name': name, 'value': value, 'url': base}])
            p = ctx.new_page();errors = [];p.on('pageerror', lambda e: errors.append(str(e)))
            p.goto(base + '/#home')
            cards = p.locator('#operations-states .cc-card')
            expect(cards).to_have_count(6, timeout=20000)
            expect(p.locator('#operations-states .cc-card[data-status=reparacion] .cc-count')).to_have_text('2', timeout=15000)
            with app.connect() as c:
                real = {s: c.execute('SELECT COUNT(*) FROM orders WHERE status=?', (s,)).fetchone()[0] for s in STATES}
            for s in STATES:
                expect(p.locator('#operations-states .cc-card[data-status=%s] .cc-count' % s)).to_have_text(str(real[s]))
                expect(p.locator('#operations-states .cc-card[data-status=%s]' % s)).to_have_attribute('data-zero', 'true' if real[s] == 0 else 'false')
            # Una entrega vencida: barra con «Ver orden».
            bar = p.locator('#operations-overdue')
            expect(bar).to_be_visible(timeout=15000);expect(bar).to_contain_text('1 entrega vencida');expect(bar.get_by_role('button', name='Ver orden')).to_be_visible()
            # Seis tarjetas en una fila (1366).
            tops = p.evaluate("[...document.querySelectorAll('#operations-states .cc-card')].map(n=>Math.round(n.getBoundingClientRect().top))")
            self.assertEqual(len(set(tops)), 1, tops)
            heights = p.evaluate("[...document.querySelectorAll('#operations-states .cc-card')].map(n=>Math.round(n.getBoundingClientRect().height))")
            self.assertLessEqual(max(heights), 108, (heights, p.evaluate("(()=>{const c=document.querySelector('#operations-states .cc-card'),s=getComputedStyle(c);return [s.minHeight,s.height,s.paddingTop,s.rowGap,...[...c.querySelectorAll('.cc-icon,.cc-count,.cc-title,.cc-foot')].map(n=>n.className+':'+Math.round(n.getBoundingClientRect().height)+'@'+Math.round(n.getBoundingClientRect().top))]})()")))
            if SHOTS:
                os.makedirs(SHOTS, exist_ok=True);p.screenshot(path=SHOTS + '/inicio-1366.png')
            # La tarjeta filtra el seguimiento del inicio; un segundo clic quita el filtro.
            p.locator('#operations-states .cc-card[data-status=reparacion]').click()
            expect(p.locator('#operations-states .cc-card[data-status=reparacion]')).to_have_attribute('data-active', 'true')
            expect(p.locator('.tracking-chips')).to_contain_text('Reparación en proceso', timeout=10000)
            self.assertTrue(p.evaluate("location.hash.startsWith('#home')"))
            expect(p.locator('#operations-activity tbody tr')).to_have_count(2, timeout=10000)
            if SHOTS:
                p.screenshot(path=SHOTS + '/filtro-reparacion.png')
            p.locator('#operations-states .cc-card[data-status=reparacion]').click()
            expect(p.locator('#operations-states .cc-card[data-status=reparacion]')).to_have_attribute('data-active', 'false')
            expect(p.locator('.tracking-chips')).not_to_contain_text('Reparación en proceso')
            # Entregado lleva a la vista de entregadas (separadas de las pendientes).
            p.locator('#operations-states .cc-card[data-status=entregado]').click()
            expect(p.locator('.tracking-phase[data-phase=entregadas]')).to_have_attribute('aria-pressed', 'true', timeout=10000)
            p.locator('#operations-states .cc-card[data-status=entregado]').click()
            # Varias vencidas: cantidad y «Ver órdenes» con la lista; entregar retira la alerta.
            with app.connect() as c:
                c.execute("UPDATE orders SET estimated_delivery='2026-01-06' WHERE id=?", (ids[3],))
            p.evaluate('refresh()')
            expect(bar).to_contain_text('2 entregas vencidas', timeout=10000)
            bar.get_by_role('button', name='Ver órdenes').click()
            expect(bar.locator('.ops-overdue-list li')).to_have_count(2)
            if SHOTS:
                p.screenshot(path=SHOTS + '/vencidas-lista.png')
            with app.connect() as c:
                c.execute("UPDATE orders SET status='entregado' WHERE id IN (?,?)", (ids[1], ids[3]))
            p.evaluate('refresh()')
            expect(bar).to_be_hidden(timeout=10000)
            # Flecha de acceso: abre Órdenes con el estado.
            p.locator('#operations-states .cc-cell[data-status=listo] .cc-open').click()
            p.wait_for_function("location.hash.startsWith('#orders') && location.hash.includes('status=listo')", timeout=10000)
            p.goto(base + '/#home');expect(cards).to_have_count(6, timeout=20000)
            for w, h, cols in ((1920, 1080, 6), (1024, 768, 3), (390, 844, 2), (320, 640, 2)):
                p.set_viewport_size({'width': w, 'height': h});p.wait_for_timeout(300)
                tops = p.evaluate("[...document.querySelectorAll('#operations-states .cc-card')].map(n=>Math.round(n.getBoundingClientRect().top))")
                self.assertEqual(len([t for t in tops if t == tops[0]]), cols, (w, tops))
                self.assertTrue(p.evaluate('document.documentElement.scrollWidth<=innerWidth+1'), w)
                clipped = p.evaluate("""[...document.querySelectorAll('#operations-states .cc-title,.operations-actions button,#today')].filter(n=>n.scrollWidth>n.clientWidth+1).map(n=>n.textContent)""")
                self.assertEqual(clipped, [], w)
                if SHOTS:
                    p.screenshot(path=SHOTS + '/inicio-%d.png' % w)
            self.assertEqual(errors, [])
            br.close()


if __name__ == '__main__':
    unittest.main()
