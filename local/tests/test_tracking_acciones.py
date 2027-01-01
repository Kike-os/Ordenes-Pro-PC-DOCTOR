"""Seguimiento de Órdenes · columna Acciones Enterprise Compact Premium (v1.31.4). Base temporal y datos FICTICIOS: no se envían mensajes,
no se imprime ni se modifica nada. En 1280 × 720, 1366 × 768, 1440 × 900 y 1920 × 1080, con zoom 100 % y 125 % (viewport equivalente),
nombres largos y 12 novedades: columnas 24/18/17/23/18 %, cuatro botones de 34 × 34 px (iconos de 17 px, separación de 6 px, radio 8 px)
siempre dentro de su celda, contador de Historial en la esquina sin cambiar el ancho, descripción emergente y sin desplazamiento horizontal."""
import json
import os
import unittest

import app
import test_tracking_60 as t6

SHOTS = '/workspaces/respaldos-ordenes-pro/capturas/seguimiento-acciones'
LONG = 'María Alejandra de los Ángeles Villavicencio Montesdeoca Ficticia'
TIPS = {'ver': 'Ver orden', 'historial': 'Historial · 12 sin leer', 'qr': 'Código QR', 'ticket': 'Imprimir'}


@unittest.skipUnless(t6.sync_playwright, 'Playwright no está instalado')
class TrackingActions(t6.Base):
    serve = t6.Browser.serve
    page = t6.Browser.page

    def test_acciones_visibles_en_resoluciones_y_zoom(self):
        ids = self.seed60()
        with app.connect() as c:
            c.execute('UPDATE clients SET name=? WHERE id=(SELECT d.client_id FROM orders o JOIN devices d ON d.id=o.device_id WHERE o.id=?)', (LONG, ids['diagnostico']));c.commit()
        before = self.snapshot();base = self.serve();os.makedirs(SHOTS, exist_ok=True)
        with t6.sync_playwright() as pw:
            br = pw.chromium.launch()
            for w, h, z in ((1280, 720, 1), (1366, 768, 1), (1440, 900, 1), (1920, 1080, 1), (1366, 768, 1.25), (1920, 1080, 1.25)):
                ctx, p, errors = self.page(br, base, round(w / z), round(h / z))

                def unread(route):   # novedades simuladas solo en la respuesta (la base no cambia)
                    resp = route.fetch();body = resp.json()
                    for r in body.get('rows') or []:
                        if r['id'] == ids['diagnostico']:
                            r['unread'] = 12
                    route.fulfill(response=resp, body=json.dumps(body))
                p.route('**/api/tracking?*', unread)
                p.reload()   # la ruta simulada aplica desde la primera carga
                root = p.locator('#operations-activity.trk8');root.locator('.tracking-row').first.wait_for(timeout=20000);p.wait_for_timeout(900)
                tag = (w, z)
                self.assertLessEqual(p.evaluate('document.documentElement.scrollWidth-innerWidth'), 0, tag)
                self.assertLessEqual(root.locator('.tracking-carousel').evaluate('n=>n.scrollWidth-n.clientWidth'), 0, tag)
                boxes = root.evaluate("""n=>[...n.querySelectorAll('.tracking-row')].map(r=>{const td=r.querySelector('td:nth-child(7)').getBoundingClientRect();
                    return [...r.querySelectorAll('td:nth-child(7) button')].filter(b=>b.offsetParent).map(b=>{const x=b.getBoundingClientRect();
                    return {a:b.dataset.action,in:x.left>=td.left-0.5&&x.right<=td.right+0.5,w:x.width,h:x.height}})})""")
                for row in boxes:
                    self.assertEqual([b['a'] for b in row], ['ver', 'historial', 'qr', 'ticket'], tag)   # las cuatro acciones a la vista
                    for b in row:
                        self.assertTrue(b['in'], (tag, b))
                        self.assertEqual((round(b['h'])), 34, (tag, b))
                        if z == 1 and w < 1920 or z > 1:
                            self.assertEqual(round(b['w']), 34, (tag, b))
                r = root.locator('.tracking-row[data-order="%d"]' % ids['diagnostico'])
                if w / z >= 1280:   # tabla de cinco columnas: 24/18/17/23/18 % del ancho real
                    cols = r.evaluate("n=>['order','state','money','last','acts'].map((a,i)=>n.querySelector('td:nth-child('+[1,3,4,5,7][i]+')').getBoundingClientRect().width)")
                    total = sum(cols)
                    for got, want in zip(cols, (24, 18, 17, 23, 18)):
                        self.assertAlmostEqual(got / total * 100, want, delta=1.2, msg=(tag, cols))
                    heads = root.locator('thead th:visible').evaluate_all('n=>n.map(e=>e.getBoundingClientRect().width)')
                    self.assertAlmostEqual(heads[-1], cols[-1], delta=2, msg=(tag, heads, cols))   # encabezado alineado con la columna
                hist = r.locator('[data-action=historial]');count = hist.locator('.hx6-count')
                self.assertEqual(count.inner_text().strip(), '12')
                hb, cb = hist.bounding_box(), count.bounding_box()
                self.assertGreater(cb['x'] + cb['width'], hb['x'] + hb['width']);self.assertLess(cb['y'], hb['y'])   # esquina superior derecha
                self.assertLessEqual(cb['x'] + cb['width'] - (hb['x'] + hb['width']), 8)
                for name, tip in TIPS.items():
                    b = r.locator('[data-action=%s]' % name)
                    self.assertEqual(b.get_attribute('data-tip'), tip)
                    self.assertTrue(b.get_attribute('aria-label'))
                    self.assertIsNone(b.get_attribute('title'))      # sin descripción nativa duplicada
                    self.assertEqual(round(float(b.evaluate('n=>parseFloat(getComputedStyle(n).borderTopLeftRadius)'))), 8)
                    self.assertEqual(round(b.locator('svg').bounding_box()['width']), 17)
                ticket = r.locator('[data-action=ticket]');ticket.hover();p.wait_for_timeout(350)
                self.assertEqual(ticket.evaluate("n=>getComputedStyle(n,'::after').opacity"), '1')
                self.assertEqual(ticket.evaluate("n=>getComputedStyle(n,'::after').content"), '"Imprimir"')
                colors = {n: r.locator('[data-action=%s]' % n).evaluate('n=>getComputedStyle(n).borderColor') for n in TIPS}
                self.assertEqual(len(set(colors.values())), 4, colors)
                root.screenshot(path='%s/%d-%d.png' % (SHOTS, w, int(z * 100)))
                self.assertEqual([e for e in errors if 'favicon' not in e], [])
                ctx.close()
        self.assertEqual(self.snapshot(), before)


if __name__ == '__main__':
    unittest.main()
