"""Catálogo único de tamaños de etiqueta (docs/ETIQUETAS-TAMANOS.md). Base temporal y datos ficticios; no se imprime nada.

Comprueba los 7 tamaños (6 fijos + personalizado) en la etiqueta del equipo y en la de inventario, el tamaño físico de cada PDF,
la conservación de 100 × 80 mm para la etiqueta del equipo y que la lista del navegador sea la misma que la del servidor."""
from pathlib import Path
import json
import re
import os
import unittest
from http.server import ThreadingHTTPServer
from threading import Thread

import app
import label_pdf
import label_sizes
import test_inventory_center

try:
    from playwright.sync_api import sync_playwright, expect
except ImportError:  # pragma: no cover
    sync_playwright = None
SHOTS = os.getenv('LABEL_CAPTURE_DIR')

MM = 72 / 25.4
ORDER = {'code': 'PCD-2026-000123', 'received_at': '2026-12-27T10:15:00-05:00', 'client': 'Cliente Ficticio de Prueba', 'type': 'laptop',
         'device_code': 'EQ-000045', 'brand': 'HP', 'model': 'ProBook 450 G8', 'serial': '5CD1234XYZ', 'qr_url': 'https://ejemplo.invalid/seguimiento/abc'}


def media_boxes(pdf):
    return [tuple(round(float(v), 1) for v in box) for box in re.findall(rb'/MediaBox\s*\[\s*0 0 ([0-9.]+) ([0-9.]+)\s*\]', pdf)]


class CatalogTests(unittest.TestCase):
    def test_presets_custom_and_legacy(self):
        self.assertEqual([k for k, *_ in label_sizes.PRESETS], ['100x60', '100x50', '80x50', '60x40', '50x30', '40x30'])
        self.assertEqual(dict((k, use) for k, _, _, use in label_sizes.PRESETS)['50x30'], 'Repuestos')
        self.assertEqual(label_sizes.resolve('custom', '45', '35'), (45.0, 35.0))
        for bad in (('custom', '39', '35'), ('custom', '45', '29'), ('custom', '121', '50'), ('custom', 'x', ''), ('70x70', '', '')):
            with self.assertRaises(ValueError):
                label_sizes.resolve(*bad)
        with self.assertRaises(ValueError):
            label_sizes.resolve('100x80')                       # solo la etiqueta del equipo conserva el tamaño anterior
        self.assertEqual(label_sizes.resolve('100x80', legacy=True), (100, 80))
        self.assertEqual(label_pdf.dimensions({'size': ['100x80']}), (100, 80))

    def test_browser_list_matches_server(self):
        js = (Path(app.ROOT) / 'static' / 'app.js').read_text(encoding='utf-8')
        raw = re.search(r'window\.LABEL_SIZES=(\{.*?\});\n', js).group(1)
        data = json.loads(re.sub(r'(\w+):', r'"\1":', raw).replace("'", '"'))
        self.assertEqual([tuple(p) for p in data['presets']], [tuple(p) for p in label_sizes.PRESETS])
        self.assertEqual({k: tuple(v) for k, v in data['custom'].items()}, label_sizes.CUSTOM)
        self.assertEqual([p[0] for p in data['legacy']], list(label_sizes.LEGACY))
        inv = (Path(app.ROOT) / 'static' / 'inventory.js').read_text(encoding='utf-8')
        self.assertIn('labelSizeOptions()', inv);self.assertNotIn("['50x30','50 × 30 mm']", inv)   # sin listas propias

    def test_order_label_every_size_has_exact_physical_size(self):
        for key, w, h, _ in label_sizes.PRESETS + (('100x80', 100, 80, ''), ('custom', 45, 35, '')):
            for client in (False, True):
                pdf = label_pdf.render_label(dict(ORDER), w, h, client)
                self.assertTrue(pdf.startswith(b'%PDF-'), key)
                self.assertEqual(media_boxes(pdf), [(round(w * MM, 1), round(h * MM, 1))], key)


class InventoryLabelTests(unittest.TestCase):
    setUpClass = classmethod(test_inventory_center.test_app.SecurityTests.setUpClass.__func__)
    setUp, tearDown, request, login, order_data = (test_inventory_center.InventoryCenterTests.setUp, test_inventory_center.InventoryCenterTests.tearDown,
                                                   test_inventory_center.InventoryCenterTests.request, test_inventory_center.InventoryCenterTests.login,
                                                   test_inventory_center.InventoryCenterTests.order_data)
    admin, category, new, ssd = (test_inventory_center.InventoryCenterTests.admin, test_inventory_center.InventoryCenterTests.category,
                                 test_inventory_center.InventoryCenterTests.new, test_inventory_center.InventoryCenterTests.ssd)

    def test_every_size_and_custom(self):
        self.admin()
        _, unit = self.ssd()
        for key, w, h, _ in label_sizes.PRESETS:
            got = self.get('/api/inventory/labels.pdf?units=%d&size=%s' % (unit, key))
            self.assertEqual(got['status'], 200, key);self.assertEqual(media_boxes(got['body']), [(round(w * MM, 1), round(h * MM, 1))], key)
        got = self.get('/api/inventory/labels.pdf?units=%d&size=custom&width=70&height=45' % unit)
        self.assertEqual(media_boxes(got['body']), [(round(70 * MM, 1), round(45 * MM, 1))])
        self.assertEqual(self.get('/api/inventory/labels.pdf?units=%d' % unit)['status'], 200)          # sin tamaño: 60 × 40 mm
        for bad in ('size=custom&width=10&height=45', 'size=100x80', 'size=otro'):
            got = self.get('/api/inventory/labels.pdf?units=%d&%s' % (unit, bad));self.assertEqual(got['status'], 400, bad)


    @unittest.skipIf(sync_playwright is None, 'Playwright no está instalado')
    def test_selectors_in_browser(self):
        self.admin()
        _, unit = self.ssd()
        oid = self.request('/api/orders', self.order_data(), cookie=self.cookie, csrf=self.csrf)['body']['id']
        server = ThreadingHTTPServer(('127.0.0.1', 0), app.Handler)
        Thread(target=server.serve_forever, daemon=True).start()
        self.addCleanup(server.server_close);self.addCleanup(server.shutdown)
        base = 'http://127.0.0.1:%s' % server.server_port;app.os.environ['APP_URL'] = base
        expected = [w and '%d × %d mm · %s' % (w, h, use) for _, w, h, use in label_sizes.PRESETS]
        with sync_playwright() as pw:
            br = pw.chromium.launch()
            for width in (1366, 390):
                ctx = br.new_context(viewport={'width': width, 'height': 860}, reduced_motion='reduce')
                name, value = self.cookie.split('=', 1);ctx.add_cookies([{'name': name, 'value': value, 'url': base}])
                p = ctx.new_page();errors = [];p.on('pageerror', lambda e: errors.append(str(e)))
                p.goto(base + '/#home');p.wait_for_function("typeof showDocumentPreview==='function' && document.body.dataset.role", timeout=20000)
                # Etiqueta del equipo: 6 tamaños + anterior + personalizado; un tamaño pequeño genera su PDF.
                p.evaluate('id=>showDocumentPreview(id,"label")', oid)
                sel = p.locator('select[name=label_size]');expect(sel).to_be_visible(timeout=15000)
                labels = sel.locator('option').all_inner_texts()
                self.assertEqual(labels[:6], expected);self.assertEqual(labels[6:], ['100 × 80 mm · Tamaño anterior', 'Personalizado · ancho y alto configurables'])
                with p.expect_response(lambda r: '/label.pdf' in r.url and 'size=50x30' in r.url, timeout=20000) as got:
                    sel.select_option('50x30')
                self.assertEqual(got.value.status, 200, p.locator('.document-status').all_inner_texts())
                self.assertEqual(got.value.body()[:5], b'%PDF-')
                sel.select_option('custom');expect(p.locator('input[name=label_width]')).to_be_visible()
                self.assertEqual(p.evaluate("document.documentElement.scrollWidth<=innerWidth+1"), True)
                if SHOTS:
                    os.makedirs(SHOTS, exist_ok=True);p.screenshot(path=SHOTS + '/equipo-%d.png' % width)
                p.keyboard.press('Escape')
                # Inventario → Configuración → Etiquetas: misma lista, personalizado guardado en este equipo.
                p.evaluate("()=>{const d=document.createElement('div');d.id='lbl-test';d.className='inv-panel';document.querySelector('#view-module,main').prepend(d);return centerConfig(d);}")
                isel = p.locator('#lbl-test select[name=label_size]');expect(isel).to_be_visible(timeout=15000)
                self.assertEqual(isel.locator('option').all_inner_texts(), expected + ['Personalizado · ancho y alto configurables'])
                expect(p.locator('#lbl-test input[name=label_width]')).to_be_hidden()
                isel.select_option('custom');p.locator('#lbl-test input[name=label_width]').fill('70');p.locator('#lbl-test input[name=label_width]').dispatch_event('change')
                p.locator('#lbl-test input[name=label_height]').fill('45');p.locator('#lbl-test input[name=label_height]').dispatch_event('change')
                self.assertEqual(p.evaluate("[localStorage.getItem('ic-label-size'),localStorage.getItem('ic-label-w'),localStorage.getItem('ic-label-h')]"), ['custom', '70', '45'])
                href = p.evaluate("()=>{let h='';const o=HTMLAnchorElement.prototype.click;HTMLAnchorElement.prototype.click=function(){h=this.href;};centerLabels({units:[%d]});HTMLAnchorElement.prototype.click=o;return h;}" % unit)
                self.assertIn('size=custom', href);self.assertIn('width=70', href);self.assertIn('height=45', href)
                self.assertEqual(self.get(href.replace(base, ''))['status'], 200)
                if SHOTS:
                    p.locator('#lbl-test select[name=label_size]').scroll_into_view_if_needed();p.screenshot(path=SHOTS + '/inventario-%d.png' % width)
                self.assertEqual(errors, [])
                ctx.close()
            br.close()


if __name__ == '__main__':
    unittest.main()
