"""Seguimiento de Órdenes · Enterprise Compact Premium (v1.31.2). Base temporal y datos FICTICIOS: no se envían mensajes ni se modifica nada.
En 1366 × 768 y 1920 × 1080, vistas Activas, Entregadas y Todas: nombres largos completos (dos líneas), último movimiento con fecha, hora y autor
sin cortes, insignia pequeña «NUEVO» junto al título (no una barra), contador de Historial intacto, filas de altura uniforme para que el
desplazamiento automático muestre órdenes completas y sin barras horizontales."""
import json
import os
import unittest

import app
import test_tracking_60 as t6

expect = t6.expect

SHOTS = '/workspaces/respaldos-ordenes-pro/capturas/seguimiento-ecp'
LONG = 'María Alejandra de los Ángeles Villavicencio Montesdeoca Ficticia'


@unittest.skipUnless(t6.sync_playwright, 'Playwright no está instalado')
class TrackingEnterpriseCompact(t6.Base):
    serve = t6.Browser.serve
    page = t6.Browser.page

    def test_sin_cortes_insignia_nuevo_y_filas_completas(self):
        ids = self.seed60()
        with app.connect() as c:
            c.execute('UPDATE clients SET name=? WHERE id=(SELECT d.client_id FROM orders o JOIN devices d ON d.id=o.device_id WHERE o.id=?)', (LONG, ids['diagnostico']))
            c.commit()
        before = self.snapshot();base = self.serve();os.makedirs(SHOTS, exist_ok=True)
        with t6.sync_playwright() as pw:
            br = pw.chromium.launch()
            for w, h in ((1366, 768), (1920, 1080)):
                ctx, p, errors = self.page(br, base, w, h)

                fake = {'on': True}

                def unread(route):   # movimientos sin leer simulados solo en la respuesta (la base no cambia)
                    resp = route.fetch();body = resp.json()
                    for r in body.get('rows') or []:
                        if r['id'] == ids['diagnostico'] and fake['on']:
                            r['unread'] = 3
                    route.fulfill(response=resp, body=json.dumps(body))
                p.route('**/api/tracking?*', unread)
                root = p.locator('#operations-activity.trk8')
                root.locator('.tracking-row').first.wait_for(timeout=20000);p.wait_for_timeout(800)
                for view in ('Activas', 'Entregadas', 'Todas'):
                    if view != 'Activas':
                        tab = root.get_by_role('tab', name=view)
                        (tab if tab.count() else root.get_by_role('button', name=view)).first.click();p.wait_for_timeout(900)
                    rows = root.locator('.tracking-row')
                    if not rows.count():
                        continue
                    cut = p.evaluate("""[...document.querySelectorAll('#operations-activity.trk8 .tracking-row td *')].filter(n=>n.children.length===0&&n.textContent.trim()
                        &&getComputedStyle(n).overflow!=='visible'&&(n.scrollWidth>n.clientWidth+1||n.scrollHeight>n.clientHeight+1)).map(n=>n.className+': '+n.textContent.trim().slice(0,50))""")
                    self.assertEqual(cut, [], (w, view))
                    heights = {round(rows.nth(i).bounding_box()['height']) for i in range(rows.count())}
                    self.assertEqual(len(heights), 1, (w, view, heights))                 # altura uniforme
                    carousel = root.locator('.tracking-carousel').evaluate('n=>[n.clientHeight-(n.querySelector("thead")?.getBoundingClientRect().height>2?n.querySelector("thead").getBoundingClientRect().height:0),n.scrollWidth-n.clientWidth]')
                    hh = rows.nth(0).bounding_box()['height'];self.assertLess(abs(carousel[0] / hh - round(carousel[0] / hh)), 0.05, (w, view, carousel, hh))   # solo órdenes completas a la vista
                    self.assertLessEqual(carousel[1], 0)
                    self.assertLessEqual(p.evaluate('document.documentElement.scrollWidth-innerWidth'), 0)
                    root.screenshot(path='%s/%s-%d.png' % (SHOTS, view.lower(), w))
                    if view == 'Todas' or view == 'Activas':
                        r = root.locator('.tracking-row[data-order="%d"]' % ids['diagnostico'])
                        self.assertEqual(r.locator('.tracking-client').inner_text(), LONG)
                        badge = r.locator('.tracking-last .trk-ecp-head .trk6-new')
                        self.assertEqual(badge.inner_text().strip().upper(), 'NUEVO')
                        bb, cell = badge.bounding_box(), r.locator('td:nth-child(5)').bounding_box()
                        self.assertLess(bb['width'], 70);self.assertLessEqual(bb['height'], 18)        # insignia, no barra de toda la columna
                        self.assertLess(bb['width'], cell['width'] / 3)
                        self.assertEqual(badge.get_attribute('title'), '3 movimientos pendientes de leer')
                        title = r.locator('.trk-ecp-head strong').bounding_box()
                        self.assertLess(bb['y'] - title['y'], 40);self.assertGreaterEqual(bb['x'], title['x'])   # junto al título (misma línea o a continuación)
                        self.assertEqual(r.locator('button[data-action=historial] .hx6-count').inner_text().strip(), '3')
                        self.assertRegex(r.locator('.tracking-last small').inner_text(), r'\d{1,2}:\d{2}')
                # Cabecera: título, estado en vivo con hora y botón de historial completo con icono.
                head = p.locator('section.tracking-pro>header')
                self.assertGreaterEqual(float(head.locator('h2').evaluate('n=>parseFloat(getComputedStyle(n).fontSize)')), 18)
                self.assertRegex(head.locator('.tracking-status').inner_text(), r'\d{1,2}:\d{2}')
                expect(head.locator('a[href="#activity"]')).to_have_text('Historial completo')
                # Al leer el historial desaparecen la insignia «NUEVO» y el contador.
                if w == 1366:
                    root.get_by_role('button', name='Todas').first.click() if not root.get_by_role('tab', name='Todas').count() else root.get_by_role('tab', name='Todas').first.click()
                    p.wait_for_timeout(800)

                    def detail(route):   # el panel de historial ve los 3 pendientes simulados; marcar como leído responde 0
                        if route.request.method == 'POST':
                            fake['on'] = False
                            route.fulfill(status=200, content_type='application/json', body=json.dumps({'reads': {'available': True, 'unread': 0, 'last_read_id': 999999, 'unread_ids': []}}))
                            return
                        resp = route.fetch();body = resp.json()
                        body['reads'] = {'available': True, 'unread': 3, 'last_read_id': 0, 'unread_ids': [x['id'] for x in body.get('rows', [])][:3]}
                        route.fulfill(response=resp, body=json.dumps(body))
                    p.route('**/api/tracking/%d' % ids['diagnostico'], detail);p.route('**/api/tracking/%d/read' % ids['diagnostico'], detail)
                    r = root.locator('.tracking-row[data-order="%d"]' % ids['diagnostico'])
                    r.locator('button[data-action=historial]').click();expect(p.locator('dialog.hx6-drawer[open]')).to_be_visible(timeout=10000)
                    expect(p.locator('dialog.hx6-drawer .hx6-read')).to_contain_text('Leído', timeout=10000)   # el panel marcó los movimientos como leídos
                    p.keyboard.press('Escape');p.wait_for_timeout(1200)
                    r = root.locator('.tracking-row[data-order="%d"]' % ids['diagnostico'])
                    expect(r.locator('.trk6-new')).to_have_count(0, timeout=10000)
                    expect(r.locator('button[data-action=historial] .hx6-count')).to_be_hidden()
                self.assertEqual([e for e in errors if 'favicon' not in e], [])
                ctx.close()
        self.assertEqual(self.snapshot(), before)


if __name__ == '__main__':
    unittest.main()
