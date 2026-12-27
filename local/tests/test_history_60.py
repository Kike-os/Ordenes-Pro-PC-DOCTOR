"""Historial Inteligente Premium 6.0. Base temporal y datos FICTICIOS: no se envían mensajes ni se modifica el historial.
Servidor: pendientes por usuario y orden, línea base (lo antiguo nunca es novedad), acciones propias, lectura hasta el último evento
cargado, órdenes entregadas, reapertura, entrega parcial, migración sin aplicar y PDF según permisos.
Navegador: contador rosado (solo pendientes, oculto en cero), panel lateral con agrupación por fecha, búsqueda, filtros, manual y
automático, doble check «Leído», persistencia al recargar, novedades sin recargar y anchos sin desbordamiento."""
from http.server import ThreadingHTTPServer
from threading import Thread
import os
import unittest

import app
import history_reads as hr
import order_workspace
import test_app

try:
    from playwright.sync_api import sync_playwright, expect
except ImportError:
    sync_playwright = None

SHOTS = '/workspaces/respaldos-ordenes-pro/capturas/historial-60'
app.os.environ.setdefault('LOGIN_CAPTCHA', 'off')


class Base(unittest.TestCase):
    setUpClass = classmethod(test_app.SecurityTests.setUpClass.__func__)
    setUp, tearDown, request, login, order_data = (test_app.SecurityTests.setUp, test_app.SecurityTests.tearDown, test_app.SecurityTests.request,
                                                   test_app.SecurityTests.login, test_app.SecurityTests.order_data)

    def seed(self):
        """Dos órdenes ficticias con movimientos ANTIGUOS (anteriores a la línea base) y un segundo usuario (técnico)."""
        self.cookie, self.csrf = cookie, csrf = self.login()
        post = lambda path, body: self.request(path, body, cookie=cookie, csrf=csrf)
        mk = lambda key, **extra: post('/api/orders', self.order_data(dict({'email': key + '@example.invalid', 'brand': 'HP', 'model': 'Modelo ' + key,
                                                                           'serial': 'HX-' + key.upper(), 'request_key': 'hx60-order-' + key.rjust(6, '0')}, **extra)))['body']['id']
        self.a = mk('a1');self.b = mk('a2')
        post('/api/order-status', {'id': str(self.a), 'status': 'diagnostico', 'comment': 'Movimiento antiguo ficticio'})
        with app.connect() as c:
            self.me = c.execute("SELECT id FROM users WHERE username='demo'").fetchone()[0]
            self.other = c.execute("INSERT INTO users(username,email,name,password_hash,role,created_at) VALUES ('tecnico2','tecnico2@example.invalid','Técnico Dos','x','tecnico','2026-01-01')").lastrowid
            c.commit()
        return self.a, self.b

    def by_other(self, oid, comment='Avance ficticio del técnico', kind='follow_up'):
        with app.connect() as c:
            order_workspace.event(c, oid, self.other, app.reception_now(), kind, comment);c.commit()
            return c.execute('SELECT MAX(id) FROM order_history WHERE order_id=?', (oid,)).fetchone()[0]

    def unread(self, oid, user=None):
        with app.connect() as c:
            return hr.counts(c, user or self.me, [oid])[oid]

    def history_count(self):
        with app.connect() as c:
            return c.execute('SELECT COUNT(*) FROM order_history').fetchone()[0]


class ServerTests(Base):
    def test_antiguos_leidos_propios_excluidos_y_lectura_hasta_lo_cargado(self):
        a, b = self.seed()
        # Instalación: lo anterior cuenta como leído (nunca se notifica como novedad).
        rows = {r['id']: r for r in self.request('/api/tracking?phase=todas', cookie=self.cookie)['body']['rows']}
        self.assertEqual((rows[a]['unread'], rows[b]['unread']), (0, 0))
        self.assertTrue(self.request('/api/tracking', cookie=self.cookie)['body']['history_reads'])
        # Acción propia: no genera pendiente. Movimientos de otro usuario: sí.
        self.request('/api/order-status', {'id': str(a), 'status': 'reparacion', 'comment': 'Mía'}, cookie=self.cookie, csrf=self.csrf)
        self.assertEqual(self.unread(a), 0)
        first = self.by_other(a);second = self.by_other(a, 'Segundo avance ficticio')
        self.assertEqual(self.unread(a), 2)
        self.assertEqual(self.unread(a, self.other), 1)   # el técnico ve mi cambio de estado, pero no sus propios avances
        state = self.request('/api/tracking/%d' % a, cookie=self.cookie)['body']['reads']
        self.assertEqual((state['unread'], state['unread_ids'], state['available']), (2, [first, second], True))
        # Lectura solo hasta lo cargado: si llega otro movimiento mientras el panel estaba abierto, sigue pendiente.
        third = self.by_other(a, 'Tercero, posterior a la carga')
        before = self.history_count()
        done = self.request('/api/tracking/%d/read' % a, {'last_event_id': str(second)}, cookie=self.cookie, csrf=self.csrf)
        self.assertEqual(done['status'], 200, done);self.assertEqual(done['body']['reads']['unread_ids'], [third])
        # Nunca retrocede; persiste en la base (otro inicio de sesión ve lo mismo); no toca el historial.
        self.request('/api/tracking/%d/read' % a, {'last_event_id': str(first)}, cookie=self.cookie, csrf=self.csrf)
        cookie2, _ = self.login()
        self.assertEqual(self.request('/api/tracking/%d' % a, cookie=cookie2)['body']['reads']['unread_ids'], [third])
        self.assertEqual(self.history_count(), before)
        # Validaciones: evento de otra orden, inexistente o sin CSRF.
        self.assertEqual(self.request('/api/tracking/%d/read' % b, {'last_event_id': str(third)}, cookie=self.cookie, csrf=self.csrf)['status'], 400)
        self.assertEqual(self.request('/api/tracking/999999/read', {'last_event_id': '1'}, cookie=self.cookie, csrf=self.csrf)['status'], 404)
        self.assertEqual(self.request('/api/tracking/%d/read' % a, {'last_event_id': str(third)}, cookie=self.cookie)['status'], 403)
        self.assertEqual(self.request('/api/tracking/%d/read' % a, {'last_event_id': str(third)})['status'], 401)

    def test_entregada_sin_pendientes_reapertura_y_entrega_parcial(self):
        a, b = self.seed()
        self.request('/api/tracking', cookie=self.cookie)          # fija la línea base
        self.by_other(a);self.by_other(a)
        self.assertEqual(self.unread(a), 2)
        # Entregada: sin pendientes para nadie (también lo que ya estaba pendiente) y sin nuevas alertas mientras siga entregada.
        with app.connect() as c:
            c.execute("UPDATE orders SET status='entregado',delivered_at=? WHERE id=?", (app.reception_now().isoformat(), a))
            order_workspace.event(c, a, self.other, app.reception_now(), 'status', 'Entrega ficticia');c.commit()
        self.assertEqual(self.unread(a), 0);self.by_other(a, 'Nota posterior a la entrega');self.assertEqual(self.unread(a), 0)
        state = self.request('/api/tracking/%d' % a, cookie=self.cookie)['body']['reads']
        self.assertTrue(state['delivered']);self.assertGreater(state['total'], 4)          # los registros se conservan para consulta
        # Reapertura: solo cuentan los movimientos desde la reapertura, no los previos ni los antiguos pendientes.
        with app.connect() as c:
            c.execute("UPDATE orders SET status='revision_recurrente' WHERE id=?", (a,))
            order_workspace.event(c, a, self.other, app.reception_now(), 'status', 'Reapertura ficticia');c.commit()
        self.assertEqual(self.unread(a), 1)   # solo la reapertura: lo escrito mientras seguía entregada no se notifica
        # Entrega parcial: cada equipo es su propia fila; el entregado queda sin pendientes y el pendiente sigue activo.
        unit = self.request('/api/orders', self.order_data({'email': 'a2@example.invalid', 'brand': 'HP', 'model': 'Modelo u2', 'serial': 'HX-U2',
                                                           'request_key': 'hx60-order-0000u2', 'group_order_id': str(b), 'new_unit': '1'}), cookie=self.cookie, csrf=self.csrf)['body']['id']
        self.by_other(b);self.by_other(unit)
        with app.connect() as c:
            c.execute("UPDATE orders SET status='entregado',delivered_at=? WHERE id=?", (app.reception_now().isoformat(), b));c.commit()
        self.assertEqual((self.unread(b), self.unread(unit)), (0, 1))

    def test_pdf_segun_permisos_y_sin_migracion(self):
        a, _ = self.seed()
        self.by_other(a)
        import http.client
        server = ThreadingHTTPServer(('127.0.0.1', 0), app.Handler);Thread(target=server.serve_forever, daemon=True).start()
        try:
            get = lambda: (lambda conn: (conn.request('GET', '/api/tracking/%d/history.pdf' % a, headers={'Cookie': self.cookie}), conn.getresponse())[1])(http.client.HTTPConnection('127.0.0.1', server.server_port, timeout=30))
            r = get();body = r.read();self.assertEqual(r.status, 200);self.assertTrue(body.startswith(b'%PDF'))
            with app.connect() as c:
                self.assertEqual(c.execute("SELECT COUNT(*) FROM audit WHERE action='order_history_pdf'").fetchone()[0], 1)
            # Sin sesión no hay PDF (el sistema solo tiene administración y técnicos, ambos autorizados a imprimir).
            conn = http.client.HTTPConnection('127.0.0.1', server.server_port, timeout=30);conn.request('GET', '/api/tracking/%d/history.pdf' % a)
            r = conn.getresponse();r.read();self.assertEqual(r.status, 401)
        finally:
            server.shutdown();server.server_close()
        # Sin la migración 154: el historial funciona igual, sin contador y sin errores.
        with app.connect() as c:
            c.execute('DROP TABLE order_history_reads');c.commit()
            self.assertIsNone(hr.counts(c, self.me, [a]));self.assertFalse(hr.state(c, self.me, a)['available'])
        board = self.request('/api/tracking', cookie=self.cookie)['body'];self.assertFalse(board['history_reads'])
        self.assertIsNone(board['rows'][0]['unread'])
        self.assertEqual(self.request('/api/tracking/%d' % a, cookie=self.cookie)['status'], 200)
        last = self.by_other(a)
        self.assertEqual(self.request('/api/tracking/%d/read' % a, {'last_event_id': str(last)}, cookie=self.cookie, csrf=self.csrf)['status'], 409)

    def test_migracion_aditiva(self):
        import db_migrations
        from pathlib import Path
        ok, why = db_migrations.check(Path(app.__file__).resolve().parent / 'migrations' / '154_history_reads.sql')
        self.assertTrue(ok, why)


@unittest.skipUnless(sync_playwright, 'Playwright no está instalado')
class Capture(Base):
    def serve(self):
        server = ThreadingHTTPServer(('127.0.0.1', 0), app.Handler)
        Thread(target=server.serve_forever, daemon=True).start()
        self.addCleanup(server.server_close);self.addCleanup(server.shutdown)
        base = 'http://127.0.0.1:%s' % server.server_port
        os.environ['APP_URL'] = base
        return base

    def test_contador_rosado_panel_lectura_y_novedades(self):
        a, b = self.seed();os.makedirs(SHOTS, exist_ok=True)
        self.request('/api/tracking', cookie=self.cookie)          # línea base: lo anterior es antiguo
        self.by_other(a, 'Diagnóstico ficticio: se revisó la fuente de poder');self.by_other(a, 'Se solicitó repuesto ficticio')
        with app.connect() as c:
            order_workspace.event(c, a, None, app.reception_now(), 'payment', 'Pago ficticio registrado automáticamente');c.commit()
        base = self.serve();before = self.history_count()
        with sync_playwright() as pw:
            br = pw.chromium.launch()
            ctx = br.new_context(viewport={'width': 1366, 'height': 768}, reduced_motion='reduce')
            name, value = self.cookie.split('=', 1);ctx.add_cookies([{'name': name, 'value': value, 'url': base}])
            p = ctx.new_page();errors = []
            p.on('pageerror', lambda e: errors.append(str(e)));p.on('console', lambda m: errors.append('console: ' + m.text) if m.type == 'error' else None)
            p.goto(base + '/#home')
            row = lambda oid: p.locator('.tracking-row[data-order="%d"]' % oid)
            expect(row(a)).to_be_visible(timeout=20000)
            hist = row(a).locator('[data-action=historial]');count = hist.locator('.hx6-count')
            # Contador rosado: solo los 3 pendientes (no el total histórico); la otra orden no muestra contador.
            expect(count).to_have_text('3');expect(count).to_be_visible();self.assertIn('gradient', count.evaluate('n=>getComputedStyle(n).backgroundImage'))
            expect(row(b).locator('[data-action=historial] .hx6-count')).to_be_hidden()
            self.assertIn('3 sin leer', hist.get_attribute('aria-label'))
            root = p.locator('#operations-activity');root.evaluate('n=>n.scrollIntoView({block:"start"})');p.wait_for_timeout(300)
            p.screenshot(path=SHOTS + '/contador-1366.png')
            # Panel lateral: total dentro, agrupado por fecha, nuevos marcados, manual/automático, técnico y lectura automática.
            hist.click();drawer = p.locator('dialog.hx6-drawer[open]')
            expect(drawer.locator('.hx6-item').first).to_be_visible(timeout=15000)
            expect(drawer.locator('.hx6-total')).to_contain_text('movimientos');expect(drawer.locator('.hx6-day h3').first).to_have_text('Hoy')
            expect(drawer.locator('.hx6-item[data-unread=true]')).to_have_count(3)
            expect(drawer.locator('.hx6-tag[data-kind=auto]')).to_have_count(1)        # el pago registrado por el sistema
            expect(drawer.locator('.hx6-who').filter(has_text='Técnico Dos')).to_have_count(2)
            expect(drawer.locator('.hx6-read')).to_have_text('Leído · Todo leído', timeout=10000)
            expect(drawer.locator('.hx6-read svg')).to_have_count(1)
            p.wait_for_timeout(300);p.screenshot(path=SHOTS + '/panel-1366.png')
            # Búsqueda y filtros por categoría.
            drawer.locator('.hx6-search input').fill('repuesto');expect(drawer.locator('.hx6-item')).to_have_count(1)
            drawer.locator('.hx6-search input').fill('');drawer.locator('.hx6-cat[data-cat=pagos]').click();expect(drawer.locator('.hx6-item')).to_have_count(1)
            drawer.locator('.hx6-cat[data-cat=todos]').click()
            expect(drawer.get_by_role('link', name='Imprimir / PDF')).to_have_attribute('href', '/api/tracking/%d/history.pdf' % a)
            p.keyboard.press('Escape');expect(p.locator('dialog.hx6-drawer')).to_have_count(0)
            # Sin contador al cerrar y tras recargar (guardado en la base).
            expect(count).to_be_hidden(timeout=10000)
            p.reload();expect(row(a)).to_be_visible(timeout=20000);expect(row(a).locator('[data-action=historial] .hx6-count')).to_be_hidden()
            # Novedad real de otro usuario: reaparece sin recargar la página (sincronización).
            self.by_other(a, 'Novedad ficticia posterior')
            p.mouse.move(2, 2);p.evaluate('trackingView.refresh()')
            expect(row(a).locator('[data-action=historial] .hx6-count')).to_have_text('1', timeout=10000)
            # Entregada: botón neutro y sin contador.
            with app.connect() as c:
                c.execute("UPDATE orders SET status='entregado',delivered_at=? WHERE id=?", (app.reception_now().isoformat(), a))
                order_workspace.event(c, a, self.other, app.reception_now(), 'status', 'Entrega ficticia');c.commit()
            p.evaluate('trackingView.refresh()')
            p.locator('.tracking-phase[data-phase=todas]').click()
            expect(row(a).locator('[data-action=historial]')).to_have_attribute('data-delivered', 'true', timeout=10000)
            expect(row(a).locator('[data-action=historial] .hx6-count')).to_be_hidden()
            for w, h in ((390, 844), (320, 700)):
                p.set_viewport_size({'width': w, 'height': h});p.wait_for_timeout(300)
                more = row(b).locator('.tracking-more-actions');more.scroll_into_view_if_needed();p.wait_for_timeout(300);more.click()
                p.locator('.tracking-menu button', has_text='Historial').click()
                expect(p.locator('dialog.hx6-drawer .hx6-item').first).to_be_visible(timeout=10000)
                self.assertLessEqual(p.evaluate('document.documentElement.scrollWidth-innerWidth'), 0, w)
                self.assertLessEqual(p.locator('dialog.hx6-drawer').evaluate('n=>n.scrollWidth-n.clientWidth'), 0, w)
                p.screenshot(path=SHOTS + '/panel-%d.png' % w);p.keyboard.press('Escape')
            self.assertEqual([e for e in errors if 'favicon' not in e], [])
        self.assertEqual(self.history_count(), before + 2)   # solo los dos movimientos ficticios que añadió la prueba: nada se borra


if __name__ == '__main__':
    unittest.main()
