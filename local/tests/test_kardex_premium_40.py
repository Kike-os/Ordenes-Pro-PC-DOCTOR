"""Kardex Inventory Premium 4.0: valor único en ficha y Kardex, paginación del servidor, exportación completa, responsable en el PDF,
cambio de precio sin efecto en costo ni existencias y tabla compacta en pantalla. Base temporal y datos ficticios."""
import os
import re
import unittest
import zlib
from http.server import ThreadingHTTPServer
from threading import Thread
from unittest.mock import patch

try:
    from playwright.sync_api import sync_playwright
except ImportError:
    sync_playwright = None

import app
import inventory
import inventory_center
import test_inventory_center


class KardexPremiumTests(test_inventory_center.InventoryCenterTests):
    def run(self, result=None):   # solo las pruebas de este archivo
        if not self._testMethodName.startswith('test_kx'):
            return result
        return super().run(result)

    def bulk(self, quantity, cost):
        made = self.new(self.category('SSD SATA 2.5"', 'Almacenamiento'), 'Kingston', 'A400 480 GB', quantity=quantity, cost=cost, tracking='granel')
        self.assertEqual(made['status'], 200, made['body'])
        return made['body']['item']['id']

    def test_kx1_valor_exacto_igual_en_ficha_y_kardex(self):
        self.admin()
        item = self.bulk(1, '3,33')
        self.assertEqual(self.more(item, quantity=2, cost='3,335', reason='compra')['status'], 400)   # solo dos decimales
        self.assertEqual(self.more(item, quantity=1, cost='3,33', reason='compra')['status'], 200)
        self.assertEqual(self.more(item, quantity=1, cost='3,34', reason='compra')['status'], 200)
        sheet = self.get('/api/inventory/products/%d/sheet' % item)['body']['product']
        kx = self.get('/api/inventory/kardex?item_id=%d' % item)['body']['totals']
        # (3,33 + 3,33 + 3,34) = 10,00 → promedio 3,33 (redondeado), pero el valor real del saldo es 10,00 en ambos lados.
        self.assertEqual((sheet['average_cost_cents'], sheet['value_cents'], kx['stock_cents']), (333, 1000, 1000))
        self.assertEqual(self.get('/api/inventory/reports')['body']['totals']['value_cents'], 1000)

    def test_kx2_cambio_de_precio_no_mueve_existencias_ni_costo(self):
        self.admin()
        item = self.bulk(2, '10,00')
        before = inventory.valuation(app.connect(), item)[-1][1:4]
        with app.connect() as c:
            catalog = c.execute('SELECT catalog_id FROM inventory_items WHERE id=?', (item,)).fetchone()[0]
            c.execute("INSERT INTO catalog_price_history(item_id,old_cents,new_cents,user_id,created_at) VALUES (?,3500,3900,?,?)", (catalog, self.uid, app.reception_now().isoformat(timespec='seconds')))
            c.commit()
        rows = self.get('/api/inventory/kardex?item_id=%d' % item)['body']['rows']
        price = [r for r in rows if r['type'] == 'precio']
        self.assertEqual(len(price), 1)
        self.assertEqual((price[0]['entry'], price[0]['exit'], price[0]['stock_effect'], price[0]['old_price_cents'], price[0]['new_price_cents']), (0, 0, False, 3500, 3900))
        self.assertEqual(inventory.valuation(app.connect(), item)[-1][1:4], before)
        totals = self.get('/api/inventory/kardex?item_id=%d' % item)['body']['totals']
        self.assertEqual((totals['entries'], totals['exits'], totals['stock_units'], totals['stock_cents']), (2, 0, 2, 2000))   # el evento no cuenta como entrada

    def test_kx3_paginacion_del_servidor_y_exportacion_completa(self):
        self.admin()
        item = self.bulk(1, '5,00')
        for n in range(11):
            self.assertEqual(self.more(item, quantity=1, cost='5,00', reason='compra', key='kx-page-key-%08d' % n)['status'], 200)
        page = self.get('/api/inventory/kardex?item_id=%d&page=2&size=10' % item)['body']
        self.assertEqual((page['total'], page['pages'], page['page'], len(page['rows'])), (12, 2, 2, 2))
        first = self.get('/api/inventory/kardex?item_id=%d&page=1&size=10' % item)['body']['rows']
        self.assertGreater(first[0]['movement_id'], first[-1]['movement_id'])                 # más recientes primero
        self.assertEqual(self.get('/api/inventory/kardex?item_id=%d&page=99&size=10' % item)['body']['page'], 2)
        with patch.object(inventory_center, 'SCREEN_LIMIT', 5):                                # aunque la lista rápida se recorte…
            self.assertTrue(self.get('/api/inventory/kardex?item_id=%d' % item)['body']['truncated'])
            csv = self.get('/api/inventory/report.csv?kind=general&item_id=%d' % item)['body'].decode('utf-8')
        self.assertEqual(len([line for line in csv.splitlines()[1:] if line.strip()]), 12)    # …la exportación lleva los 12 movimientos

    def test_kx4_pdf_identifica_a_quien_lo_genera(self):
        self.admin()
        self.bulk(1, '5,00')
        pdf = self.get('/api/inventory/report.pdf?kind=general')['body']
        text = b' '.join(zlib.decompress(m) for m in re.findall(rb'stream\r?\n(.*?)\r?\nendstream', pdf, re.S) if m[:1] == b'x').decode('cp1252', 'replace')
        with app.connect() as c:
            name = c.execute('SELECT name FROM users WHERE id=?', (self.uid,)).fetchone()[0]
        self.assertIn(' por ' + name, text)

    @unittest.skipUnless(sync_playwright, 'Playwright no está instalado')
    def test_kx5_tabla_compacta_series_plegadas_y_ficha_sin_columna_producto(self):
        self.admin()
        made = self.new(self.category('SSD SATA 2.5"', 'Almacenamiento'), 'Kingston', 'A400 960 GB', units=['KX-%02d' % n for n in range(6)], cost='20,00')
        self.assertEqual(made['status'], 200, made['body'])
        item = made['body']['item']['id']
        server = ThreadingHTTPServer(('127.0.0.1', 0), app.Handler)
        Thread(target=server.serve_forever, daemon=True).start()
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)
        base = 'http://127.0.0.1:%d' % server.server_port
        os.environ['APP_URL'] = base
        browser = self.enterContext(sync_playwright()).chromium.launch()
        self.addCleanup(browser.close)
        name, value = self.cookie.split('=', 1)
        shots = os.environ.get('KX_SHOTS')
        for width in (320, 390, 1024, 1366, 1920):
            context = browser.new_context(viewport={'width': width, 'height': 900})
            context.add_cookies([{'name': name, 'value': value.split(';')[0], 'url': base}])
            page = context.new_page()
            errors = []
            page.on('pageerror', lambda e: errors.append(str(e)))
            page.goto(base + '/#inventory')
            page.evaluate("()=>{centerState.tab='kardex';return renderInventoryCenter();}")
            page.wait_for_selector('.ic-kardex .ic-series summary', timeout=30000)
            self.assertEqual(page.locator('.ic-kardex .ic-series summary').first.text_content(), '6 series registradas')
            self.assertFalse(page.locator('.ic-kardex .ic-series ul').first.is_visible())          # plegadas: no alargan la tabla
            self.assertEqual(page.evaluate('()=>document.documentElement.scrollWidth-innerWidth'), 0)
            if shots:
                page.screenshot(path=os.path.join(shots, 'kardex-%d.png' % width), full_page=True)
            if width == 1366:   # filtros activos: contador, «Filtros avanzados (n)» y quitar uno por uno
                page.evaluate('([id,uid])=>{Object.assign(centerState.kardex,{item_id:String(id),user_id:String(uid),page:1});return renderInventoryCenter();}', [item, self.uid])
                page.wait_for_selector('.ic-filter-chips', timeout=30000)
                self.assertIn('2 filtros activos', page.locator('.ic-filter-chips').text_content())
                self.assertEqual(page.locator('.ic-kardex-more > summary').text_content(), 'Filtros avanzados (1)')
                page.get_by_role('button', name='Quitar filtro Responsable').click()
                page.wait_for_function("()=>document.querySelector('.ic-filter-chips')?.textContent.includes('1 filtro activo')", timeout=30000)
                page.get_by_role('button', name='Limpiar todo').click()
                page.wait_for_function("()=>!document.querySelector('.ic-filter-chips')&&document.querySelector('.ic-kardex')", timeout=30000)
            if width in (390, 1366):
                page.evaluate('id=>centerProductDialog(id,"kardex")', item)
                page.wait_for_selector('dialog[open] .ic-kardex.is-compact', timeout=30000)
                heads = page.locator('dialog[open] .ic-kardex.is-compact thead th').all_text_contents()
                self.assertNotIn('Producto', heads)
                self.assertEqual([h for h in heads if h and h != 'Detalle'][:8], ['Fecha y hora', 'Movimiento', 'Documento', 'Entrada', 'Salida', 'Saldo', 'Costo', 'Responsable'])
                if shots:
                    page.screenshot(path=os.path.join(shots, 'ficha-kardex-%d.png' % width))
            self.assertEqual(errors, [])
            context.close()


if __name__ == '__main__':
    unittest.main()
