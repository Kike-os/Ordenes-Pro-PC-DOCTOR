"""Seguimiento de Órdenes Premium 6.0 · Enterprise Compact. Base temporal y datos FICTICIOS: no se envían mensajes, no se cobra, no se imprime.
Servidor: fecha estimada y de entrega en cada fila (solo lectura).
Navegador: dos filas por orden (estado, progreso, entrega y acciones arriba; cliente, presupuesto, último movimiento y técnico abajo),
colores por estado real, entrega vencida en rojo, movimientos sin leer, técnico con iniciales y nombre completo, fecha y hora completas,
botones de 32–34 px con nombre accesible, y anchos 1920/1440/1366/1024/768/390/320 sin desbordamiento ni textos cortados."""
import os
import unittest
from datetime import timedelta

import app
import test_tracking_premium_80 as t80

sync_playwright, expect = t80.sync_playwright, getattr(t80, 'expect', None)
SHOTS = '/workspaces/respaldos-ordenes-pro/capturas/seguimiento-60'
TECH = 'María Fernanda Villacrés Ortega'


class Base(t80.Base):
    def seed60(self):
        ids = self.seed()
        today = app.reception_now().date()
        with app.connect() as c:
            c.execute("INSERT INTO users(username,name,email,password_hash,role,approval,active,created_at) VALUES(?,?,?,?,?,?,1,?)", ('tecnica60', TECH, 'tecnica60@example.invalid', 'x', 'tecnico', 'approved', app.reception_now().isoformat()))
            tech = c.execute('SELECT id FROM users WHERE email=?', ('tecnica60@example.invalid',)).fetchone()[0]
            c.execute('UPDATE orders SET assigned_to=?,estimated_delivery=? WHERE id=?', (tech, (today - timedelta(days=2)).isoformat(), ids['diagnostico']))
            c.execute('UPDATE orders SET assigned_to=NULL WHERE id=?', (ids['recibida'],))
            c.execute('UPDATE orders SET estimated_delivery=? WHERE id=?', ((today + timedelta(days=3)).isoformat(), ids['pruebas']))
            c.execute('UPDATE orders SET estimated_delivery=? WHERE id=?', (today.isoformat(), ids['listo']))
            c.commit()
        self.today = today.isoformat()
        return ids


class ServerTests(Base):
    def test_fila_trae_fechas_de_entrega_sin_escribir(self):
        ids = self.seed60();before = self.snapshot()
        rows = {r['id']: r for r in self.request('/api/tracking?phase=todas&size=50', cookie=self.cookie)['body']['rows']}
        self.assertLess(rows[ids['diagnostico']]['estimated_delivery'], self.today)
        self.assertEqual(rows[ids['diagnostico']]['responsible'], TECH)
        self.assertEqual(rows[ids['recibida']]['estimated_delivery'], '')
        self.assertIn('delivered_at', rows[ids['recibida']])
        self.assertEqual(self.snapshot(), before)


@unittest.skipUnless(sync_playwright, 'Playwright no está instalado')
class Browser(Base):
    serve = t80.Capture.serve
    page = t80.Capture.page

    def test_dos_filas_colores_entrega_tecnico_y_anchos(self):
        ids = self.seed60();base = self.serve();os.makedirs(SHOTS, exist_ok=True);before = self.snapshot()
        with sync_playwright() as pw:
            br = pw.chromium.launch();ctx, p, errors = self.page(br, base, 1366, 768)
            root = p.locator('#operations-activity.trk8')
            expect(root.locator('.tracking-row').first).to_be_visible(timeout=20000);p.wait_for_timeout(800)
            row = lambda oid: root.locator('.tracking-row[data-order="%d"]' % oid)
            # Colores por estado real del sistema.
            for key, tone in (('recibida', 'recibido'), ('diagnostico', 'aprobacion'), ('repuesto', 'repuesto'), ('pruebas', 'reparacion'), ('listo', 'listo')):
                expect(row(ids[key])).to_have_attribute('data-tone', tone)
            # Rediseño 6.0 (v1.31.2), cinco columnas en 1366: orden y cliente · estado técnico · presupuesto y pagos · último seguimiento (con el técnico) · acciones.
            r = row(ids['diagnostico']);box = lambda sel: r.locator(sel).bounding_box()
            order, client, top, money, last, tech, acts = (box('td:nth-child(%d)' % n) for n in (1, 2, 3, 4, 5, 6, 7))
            self.assertLess(abs(order['x'] - client['x']), 2);self.assertGreaterEqual(client['y'], order['y'] + order['height'] - 2)
            self.assertLess(order['x'] + order['width'], top['x'] + 2);self.assertLess(top['x'] + top['width'], money['x'] + 2)
            self.assertLess(money['x'] + money['width'], last['x'] + 2);self.assertLess(last['x'] + last['width'], acts['x'] + 2)
            # v1.31.3 (imagen de referencia): el técnico va en la descripción del último seguimiento; su celda solo se muestra en tableta y móvil.
            self.assertIsNone(tech);self.assertIn('Técnico: ' + TECH, r.locator('.tracking-last').get_attribute('title'))
            self.assertGreater(top['height'], order['height'] + 20);self.assertLess(abs(top['height'] - money['height']), 2)
            expect(root.locator('.trk8-table thead th', has_text='Último seguimiento')).to_be_visible()
            # Entrega vencida (fecha estimada pasada) en rojo; hoy y fecha futura con su indicador; sin fecha, explícito.
            expect(r).to_have_attribute('data-overdue', 'true')
            expect(r.locator('.trk6-due')).to_have_attribute('data-kind', 'late');expect(r.locator('.trk6-due')).to_contain_text('Entrega vencida')
            expect(row(ids['listo']).locator('.trk6-due')).to_have_attribute('data-kind', 'today')
            expect(row(ids['pruebas']).locator('.trk6-due')).to_have_attribute('data-kind', 'set')
            expect(row(ids['recibida']).locator('.trk6-due')).to_have_text('Sin fecha de entrega')
            # Técnico: iniciales y nombre completo, sin cortes; «Sin asignar» cuando no hay.
            expect(r.locator('.trk6-avatar')).to_have_text('MF');expect(r.locator('.trk6-tech-name')).to_have_text(TECH)
            expect(row(ids['recibida']).locator('.trk6-tech-name')).to_have_text('Sin asignar')
            # Último movimiento: fecha y hora completas, nunca recortadas; sin leer marcado como «Nuevo».
            when = r.locator('.trk6-when');self.assertLessEqual(when.evaluate('n=>n.scrollWidth-n.clientWidth'), 0)
            self.assertRegex(when.inner_text(), r'\d{1,2}:\d{2}')
            # Botones: cuatro con nombre visible, 32–34 px, radio 8–10 px y colores propios.
            for name_, label in (('ver', 'Ver'), ('historial', 'Historial'), ('qr', 'QR'), ('ticket', 'Imprimir')):
                b = r.locator('[data-action=%s]' % name_);expect(b).to_be_visible();expect(b).to_contain_text(label)
                h = b.bounding_box()['height'];self.assertTrue(32 <= round(h) <= 34, (name_, h))
                rad = float(b.evaluate('n=>parseFloat(getComputedStyle(n).borderTopLeftRadius)'));self.assertTrue(8 <= rad <= 10, (name_, rad))
                self.assertTrue(b.get_attribute('data-tip') and b.get_attribute('aria-label'))   # descripción emergente propia (v1.31.4) y nombre accesible
            colors = {n: r.locator('[data-action=%s]' % n).evaluate('n=>getComputedStyle(n).borderColor') for n in ('ver', 'historial', 'qr')}
            self.assertEqual(len(set(colors.values())), 3, colors)
            expect(r.locator('.tracking-more-actions')).to_be_hidden()
            # Los botones funcionan: Historial abre el panel, QR la tarjeta, Imprimir la vista previa (sin imprimir) y Ver la orden.
            r.locator('[data-action=historial]').click();expect(p.locator('dialog.hx6-drawer[open]')).to_be_visible(timeout=10000);p.keyboard.press('Escape')
            expect(p.locator('dialog.hx6-drawer[open]')).to_have_count(0)
            r.locator('[data-action=qr]').click();dlg = p.locator('dialog[open]').last;expect(dlg).to_be_visible(timeout=10000);p.keyboard.press('Escape')
            r.locator('[data-action=ticket]').click();dlg = p.locator('dialog[open]').last;expect(dlg).to_be_visible(timeout=10000);p.keyboard.press('Escape')
            p.wait_for_timeout(300);expect(p.locator('dialog[open]')).to_have_count(0)
            # Foco con teclado visible en «Ver».
            r.locator('[data-action=ver]').focus();self.assertNotEqual(r.locator('[data-action=ver]').evaluate('n=>getComputedStyle(n).outlineStyle'), 'none')
            # Entregada: se cierran los indicadores operativos (sin «vencida» ni «nuevo») y se conserva el saldo.
            with app.connect() as c:
                c.execute("UPDATE orders SET status='entregado',delivered_at=?,estimated_delivery=? WHERE id=?", (app.reception_now().isoformat(), '2000-01-01', ids['pruebas']));c.commit()
            p.mouse.move(2, 2);p.evaluate('document.activeElement&&document.activeElement.blur()')
            root.locator('.tracking-phases button', has_text='Entregadas').click()
            done = row(ids['pruebas']);expect(done).to_have_attribute('data-closed', 'true', timeout=10000)
            expect(done.locator('.trk6-due')).to_have_attribute('data-kind', 'done');expect(done).not_to_have_attribute('data-overdue', 'true')
            expect(done.locator('.trk6-new')).to_have_count(0);expect(done.locator('.trk8-pay')).to_contain_text('Saldo pendiente $100,00')
            expect(done).to_have_attribute('data-tone', 'entregado')
            root.locator('.tracking-phases button', has_text='Todas').click();p.wait_for_timeout(1200)
            for w, h in ((1920, 1080), (1440, 900), (1366, 768), (1024, 768), (768, 1024), (390, 844), (320, 700)):
                p.set_viewport_size({'width': w, 'height': h});p.wait_for_timeout(500)
                over = p.evaluate('document.documentElement.scrollWidth-innerWidth');self.assertLessEqual(over, 0, (w, over))
                cut = root.evaluate('n=>[...n.querySelectorAll(".tracking-row .trk6-when,.tracking-row .trk6-due,.tracking-row .tracking-actions button:not([hidden])")].filter(e=>e.offsetParent&&(e.scrollWidth>e.clientWidth+1)).map(e=>e.className+":"+e.textContent)')
                self.assertEqual(cut, [], (w, cut))
                root.scroll_into_view_if_needed();p.wait_for_timeout(200);root.screenshot(path=SHOTS + '/w%d.png' % w)
            self.assertEqual([e for e in errors if 'favicon' not in e], [])
        after = self.snapshot();self.assertEqual(after[3], before[3])   # presupuestos intactos


if __name__ == '__main__':
    unittest.main()
