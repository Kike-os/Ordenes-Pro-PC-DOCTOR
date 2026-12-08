"""Inventory Control Premium 5.0 · catálogo y ficha: orden y página en el servidor, margen frente a recargo, acciones contextuales por
rol, archivo auditado desde el catálogo y pestaña «Compras y costos». Base temporal y datos ficticios."""
import json
import os
import unittest
from http.server import ThreadingHTTPServer
from threading import Thread

try:
    from playwright.sync_api import sync_playwright
except ImportError:
    sync_playwright = None

import app
import test_inventory_center
import test_purchase_intake


class InventoryControlTests(test_inventory_center.InventoryCenterTests):
    def run(self, result=None):
        if not self._testMethodName.startswith('test_ic'):
            return result
        return super().run(result)

    def product(self, model, quantity, cost, price='35,00'):
        made = self.new(self.category('SSD SATA 2.5"', 'Almacenamiento'), 'Kingston', model, quantity=quantity, cost=cost, tracking='granel')
        self.assertEqual(made['status'], 200, made['body'])
        item = made['body']['item']['id']
        if price != '35,00':
            self.assertEqual(self.post('/api/inventory/products', action='pricing', id=str(item), price=price, min_price='', max_discount='0')['status'], 200)
        return item

    def test_ic1_catalogo_ordenado_y_paginado_en_el_servidor(self):
        self.admin()
        for n in range(7):
            self.product('Modelo %02d' % n, n + 1, '10,00')
        page = self.get('/api/inventory/products?view=activo&page=2&size=5&sort=stock&dir=-1')['body']
        self.assertEqual((page['total'], page['pages'], page['page'], len(page['rows'])), (7, 2, 2, 2))
        first = self.get('/api/inventory/products?view=activo&page=1&size=5&sort=stock&dir=-1')['body']['rows']
        self.assertEqual([r['stock'] for r in first], [7, 6, 5, 4, 3])                # orden de TODO el catálogo, no de la página visible
        self.assertEqual([r['stock'] for r in page['rows']], [2, 1])
        self.assertEqual(self.get('/api/inventory/products?view=activo&page=50&size=5')['body']['page'], 2)
        self.assertNotIn('page', self.get('/api/inventory/products?view=activo')['body'])   # sin «page»: respuesta anterior (otras pantallas)

    def test_ic2_margen_y_recargo_son_distintos(self):
        self.admin()
        item = self.product('Margen', 1, '20,00', price='30,00')
        pr = self.get('/api/inventory/products/%d/sheet' % item)['body']['pricing']
        net = pr['net_cents']
        self.assertEqual(pr['margin_cents'], net - 2000)
        self.assertEqual(pr['margin_bp'], (net - 2000) * 10000 // net)                  # utilidad ÷ precio sin IVA
        self.assertEqual(pr['markup_bp'], (net - 2000) * 10000 // 2000)                 # utilidad ÷ costo
        self.assertNotEqual(pr['margin_bp'], pr['markup_bp'])
        cheap = self.product('Sin costo', 1, '0,00')
        self.assertIsNone(self.get('/api/inventory/products/%d/sheet' % cheap)['body']['pricing']['markup_bp'])   # sin costo: no se inventa

    @unittest.skipUnless(sync_playwright, 'Playwright no está instalado')
    def test_ic3_acciones_del_catalogo_archivo_y_compras_y_costos(self):
        self.admin()
        keep = self.product('Con existencias', 2, '12,00')
        empty = self.product('Para archivar', 1, '12,00')
        out = self.post('/api/inventory/exit', item_id=str(empty), reason='baja', quantity='1', note='Baja ficticia por daño', request_key='ic3-baja-000000000001')
        self.assertEqual(out['status'], 200, out['body'])
        # Archivar desde el catálogo: motivo y palabra de confirmación; el Kardex se conserva.
        preview = self.get('/api/inventory/archive')['body']
        done = self.post('/api/inventory/archive', item_ids=str(empty), catalog_ids='', reason='Producto descontinuado (ficticio)', confirm=preview['word'], request_key='ic3-archive-000000000001')
        self.assertEqual(done['status'], 200, done['body'])
        self.assertEqual(len(self.get('/api/inventory/kardex?item_id=%d' % empty)['body']['rows']), 2)
        with app.connect() as c:
            c.execute("UPDATE users SET role='tecnico' WHERE id=?", (self.uid,))
            c.commit()
        self.assertEqual(self.post('/api/inventory/archive', item_ids=str(keep), catalog_ids='', reason='Intento sin permiso', confirm=preview['word'])['status'], 403)
        with app.connect() as c:
            c.execute("UPDATE users SET role='administrador' WHERE id=?", (self.uid,))
            c.commit()
        server = ThreadingHTTPServer(('127.0.0.1', 0), app.Handler)
        Thread(target=server.serve_forever, daemon=True).start()
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)
        base = 'http://127.0.0.1:%d' % server.server_port
        os.environ['APP_URL'] = base
        browser = self.enterContext(sync_playwright()).chromium.launch()
        self.addCleanup(browser.close)
        name, value = self.cookie.split('=', 1)
        shots = os.environ.get('IC_SHOTS')
        for width in (390, 1366):
            context = browser.new_context(viewport={'width': width, 'height': 900})
            context.add_cookies([{'name': name, 'value': value.split(';')[0], 'url': base}])
            page = context.new_page()
            errors = []
            page.on('pageerror', lambda e: errors.append(str(e)))
            page.goto(base + '/#inventory')
            page.evaluate("()=>{centerState.tab='catalogo';centerState.catalog.view='activo';return renderInventoryCenter();}")
            page.wait_for_selector('.ic-catalog tbody tr', timeout=30000)
            heads = ' '.join(page.locator('.ic-catalog thead th').all_text_contents())
            for col in ('Físicas', 'Reservadas', 'Disponibles'):
                self.assertIn(col, heads)
            page.get_by_role('button', name='Acciones de SSD SATA 2.5" Kingston Con existencias').click()
            items = page.locator('.ic-menu-list:visible [role=menuitem]').all_text_contents()
            for action in ('Ver producto', 'Editar información', 'Registrar entrada', 'Registrar salida', 'Consultar Kardex', 'Consultar garantía', 'Imprimir etiqueta', 'Archivar producto'):
                self.assertIn(action, items)
            page.keyboard.press('Escape')
            self.assertEqual(page.evaluate('()=>document.documentElement.scrollWidth-innerWidth'), 0)
            if shots:
                page.screenshot(path=os.path.join(shots, 'catalogo-%d.png' % width), full_page=True)
            page.evaluate('id=>centerProductDialog(id,"compras")', keep)
            page.wait_for_selector('dialog[open] [role=tab][aria-selected=true]', timeout=30000)
            self.assertEqual(page.locator('dialog[open] [role=tab][aria-selected=true]').text_content(), 'Compras y costos')
            pane = page.locator('dialog[open] .ic-sheet-pane').text_content()
            self.assertIn('Costo promedio ponderado', pane)
            self.assertIn('Inventario inicial', pane)                                                 # las entradas están aquí…
            page.locator('dialog[open] [role=tab]', has_text='Kardex e historial').click()
            self.assertEqual(page.locator('dialog[open] .ic-sheet-pane h4').all_text_contents(), ['Kardex del producto'])   # …y ya no se repiten en el Kardex
            if shots:
                page.screenshot(path=os.path.join(shots, 'ficha-compras-%d.png' % width))
            self.assertEqual(errors, [])
            context.close()

    def test_ic4_trazabilidad_de_series_historial_y_duplicados(self):
        self.admin()
        made = self.new(self.category('SSD M.2 NVMe', 'Almacenamiento'), 'Samsung', '990 EVO', units=['TR-1', 'TR-2', 'TR-3', 'TR-4'], warranty_store_qty='1',
                        warranty_store_unit='anios', warranty_store_from='entrega')
        item = made['body']['item']['id']
        u = [x['id'] for x in made['body']['units']]
        client = self.client()
        today = app.reception_now().date()
        self.assertEqual(self.post('/api/inventory/exit', item_id=str(item), reason='venta', unit_ids=json.dumps([u[0]]), client_id=str(client), delivered='0')['status'], 200)
        self.assertEqual(self.post('/api/inventory/exit', item_id=str(item), reason='venta', unit_ids=json.dumps([u[1]]), client_id=str(client), delivered='0')['status'], 200)
        self.assertEqual(self.post('/api/inventory/delivery', unit_ids=json.dumps([u[1]]), delivered_at=today.isoformat())['status'], 200)
        order = self.order('trace-0000001')
        self.assertEqual(self.post('/api/inventory/exit', item_id=str(item), reason='uso_orden', unit_ids=json.dumps([u[2]]), order_code=order['code'])['status'], 200)
        trace = {r['id']: r['trace'] for r in self.get('/api/inventory/units?item=%d' % item)['body']['rows']}
        self.assertEqual([trace[i] for i in u], ['vendido', 'en_garantia', 'instalado', 'disponible'])   # derivado; el estado guardado no cambia
        with app.connect() as c:
            self.assertEqual(c.execute('SELECT status FROM inventory_units WHERE id=?', (u[1],)).fetchone()[0], 'vendida')
            c.execute("UPDATE inventory_units SET store_warranty_to=? WHERE id=?", ((today.replace(year=today.year - 1)).isoformat(), u[1]))
            c.commit()
        detail = self.get('/api/inventory/units/%d' % u[1])['body']
        self.assertEqual((detail['trace'], detail['trace_label']), ('entregado', 'Entregado'))          # garantía vencida: entregado
        stamps = [t['at'] for t in detail['timeline']]
        self.assertEqual(stamps, sorted(stamps))                                                          # historial cronológico
        self.assertIn('Venta', [t['label'] for t in detail['timeline']])
        serials = self.get('/api/inventory/serials?view=todas')['body']
        self.assertEqual(serials['duplicates'], [])
        with app.connect() as c:                                                                           # caso histórico: misma serie en otra unidad ya vendida
            c.execute("UPDATE inventory_units SET serial='TR-4',serial_key='' WHERE id=?", (u[0],))
            c.commit()
        dupes = self.get('/api/inventory/serials?view=todas')['body']['duplicates']
        self.assertEqual([(d['serial'], d['n']) for d in dupes], [('TR-4', 2)])

    @unittest.skipUnless(sync_playwright, 'Playwright no está instalado')
    def test_ic5_compra_muestra_costo_anterior_y_margen_sin_iva(self):
        self.admin()
        item = self.product('Costo anterior', 1, '10,00')
        self.assertEqual(self.more(item, quantity=1, cost='10,00', reason='compra')['status'], 200)
        made = self.post('/api/inventory/suppliers', action='save', name='Proveedor Ficticio', identification=test_purchase_intake.RUC)
        self.assertEqual(made['status'], 200, made['body'])
        server = ThreadingHTTPServer(('127.0.0.1', 0), app.Handler)
        Thread(target=server.serve_forever, daemon=True).start()
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)
        base = 'http://127.0.0.1:%d' % server.server_port
        os.environ['APP_URL'] = base
        browser = self.enterContext(sync_playwright()).chromium.launch()
        self.addCleanup(browser.close)
        name, value = self.cookie.split('=', 1)
        context = browser.new_context(viewport={'width': 1366, 'height': 900})
        context.add_cookies([{'name': name, 'value': value.split(';')[0], 'url': base}])
        page = context.new_page()
        errors = []
        page.on('pageerror', lambda e: errors.append(str(e)))
        page.goto(base + '/#inventory')
        page.wait_for_selector('.ic-shell', timeout=30000)
        page.evaluate('([id,sid])=>purchaseEditor({supplier:{id:sid,name:"Proveedor Ficticio"},source:"sin_factura",done:()=>{}}).then(()=>{})', [item, made['body']['id']])
        page.wait_for_selector('.pi-line select[data-k=item_id]', timeout=30000)
        page.locator('.pi-line select[data-k=item_id]').first.select_option(str(item))
        hint = page.locator('.pi-line .pi-cost-hint').first
        self.assertEqual(hint.text_content(), 'Último costo $10,00 · promedio $10,00')
        page.locator('.pi-line [data-k=unit_cost]').first.fill('13,00')
        self.assertEqual(hint.get_attribute('data-warn'), 'true')
        self.assertIn('diferencia de +30,0 %', hint.text_content())
        page.locator('.pi-line [data-k=sale_price]').first.fill('23,00')                     # 23,00 con IVA 15 % → 20,00 sin IVA
        self.assertEqual(page.locator('.pi-line .pi-margin').first.text_content(), 'Precio sin IVA $20,00 · utilidad $7,00 · margen 35,0 % · recargo 53,8 %')
        if os.environ.get('IC_SHOTS'):
            page.screenshot(path=os.path.join(os.environ['IC_SHOTS'], 'compra-costo-anterior.png'))
        self.assertEqual(errors, [])


if __name__ == '__main__':
    unittest.main()
