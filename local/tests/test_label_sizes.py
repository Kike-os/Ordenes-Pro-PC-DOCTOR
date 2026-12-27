"""Catálogo único de tamaños de etiqueta (docs/ETIQUETAS-TAMANOS.md). Base temporal y datos ficticios; no se imprime nada.

Comprueba los 7 tamaños (6 fijos + personalizado) en la etiqueta del equipo y en la de inventario, el tamaño físico de cada PDF,
la conservación de 100 × 80 mm para la etiqueta del equipo y que la lista del navegador sea la misma que la del servidor."""
from pathlib import Path
import json
import re
import unittest

import app
import label_pdf
import label_sizes
import test_inventory_center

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


if __name__ == '__main__':
    unittest.main()
