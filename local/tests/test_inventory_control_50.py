"""Inventory Control Premium 5.0 · catálogo y ficha: orden y página en el servidor, margen frente a recargo, acciones contextuales por
rol, archivo auditado desde el catálogo y pestaña «Compras y costos». Base temporal y datos ficticios."""
import json
import os
import sqlite3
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
            page.wait_for_selector('.ic6-table tbody tr', timeout=30000)
            heads = ' '.join(page.locator('.ic6-table thead th').all_text_contents())
            for col in ('Físicas', 'Reservadas', 'Disponibles'):
                self.assertIn(col, heads)
            page.get_by_role('button', name='Acciones de SSD SATA 2.5" Kingston Con existencias').click()
            items = page.locator('.ic6-menu-list:visible [role=menuitem]').all_text_contents()
            # Inventory Center 6.0: mismas acciones con los nombres del menú nuevo.
            for action in ('Ver ficha completa', 'Editar producto', 'Registrar entrada', 'Registrar salida', 'Consultar movimientos', 'Consultar garantía', 'Imprimir etiquetas', 'Archivar producto'):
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

    def count_rest(self, url, items, lines):
        for item in items:                                     # el resto de productos de la base de prueba, sin diferencias
            if lines[item]['tracking'] == 'serie':
                for unit in lines[item]['missing_units']:
                    self.assertEqual(self.post(url, action='record', scan=unit['internal_code'])['status'], 200)
                self.assertEqual(self.post(url, action='record', item_id=str(item), done='1')['status'], 200)
            else:
                self.assertEqual(self.post(url, action='record', item_id=str(item), counted=str(lines[item]['expected']))['status'], 200)

    def test_ic6_conteo_fisico_concilia_y_ajusta_solo_al_aprobar(self):
        self.admin()
        bulk = self.product('Conteo granel', 10, '10,00')
        made = self.new(self.category('SSD M.2 NVMe', 'Almacenamiento'), 'Samsung', 'Conteo serie', units=['CF-1', 'CF-2', 'CF-3'], cost='30,00')
        serial_item = made['body']['item']['id']
        units = {x['serial']: x['id'] for x in made['body']['units']}
        stock = lambda item: self.get('/api/inventory/products/%d' % item)['body']['product']['stock']
        self.assertEqual(self.post('/api/inventory/counts', title='x')['status'], 400)
        created = self.post('/api/inventory/counts', title='Conteo de prueba', request_key='conteo-prueba-000001')
        self.assertEqual(created['status'], 200, created['body'])
        cid = created['body']['id']
        again = self.post('/api/inventory/counts', title='Conteo de prueba', request_key='conteo-prueba-000001')['body']
        self.assertEqual((again['id'], again.get('duplicate')), (cid, True))                             # reintento: no se duplica
        url = '/api/inventory/counts/%d' % cid
        rep = self.get(url)['body']
        lines = {ln['item_id']: ln for ln in rep['lines']}
        self.assertEqual((lines[bulk]['expected'], lines[serial_item]['expected']), (10, 3))
        self.assertEqual(self.post(url, action='record', item_id=str(serial_item), counted='3')['status'], 409)   # con serie: se escanea
        self.assertEqual(self.post(url, action='record', item_id=str(bulk), counted='-1')['status'], 400)
        self.assertEqual(self.post(url, action='record', item_id=str(bulk), counted='8', note='Dos cajas vacías')['status'], 200)
        for serial in ('CF-1', ' cf-2 '):
            self.assertEqual(self.post(url, action='record', scan=serial)['status'], 200)
        self.assertEqual(self.post(url, action='record', scan='NO-EXISTE')['status'], 404)
        others = [ln['item_id'] for ln in rep['lines'] if ln['item_id'] not in (bulk, serial_item)]
        self.assertEqual(self.post(url, action='record', item_id=str(serial_item), done='1')['status'], 200)
        if others:
            self.assertEqual(self.post(url, action='submit')['status'], 409)                            # faltan productos por contar
        self.count_rest(url, others, lines)
        self.assertEqual((stock(bulk), stock(serial_item)), (10, 3))                                    # contar no cambia existencias
        rep = self.get(url)['body']
        lines = {ln['item_id']: ln for ln in rep['lines']}
        self.assertEqual((lines[bulk]['difference'], lines[bulk]['difference_cents']), (-2, -2000))
        self.assertEqual([u['serial'] for u in lines[serial_item]['missing_units']], ['CF-3'])
        self.assertEqual((rep['totals']['shortage'], rep['totals']['shortage_cents']), (3, 5000))
        csv = self.request(url + '.csv', cookie=self.cookie)
        self.assertEqual(csv['status'], 200)
        sub = self.post(url, action='submit')
        self.assertEqual(sub['status'], 200, sub['body'])
        self.assertEqual(self.post(url, action='submit')['status'], 409)                                # ya enviado
        self.assertEqual(self.post(url, action='record', item_id=str(bulk), counted='9')['status'], 409)  # congelado en revisión
        self.assertEqual(self.post(url, action='approve', reason='')['status'], 400)                     # motivo obligatorio
        tech = self.technician()
        self.assertEqual(self.request(url, {'action': 'approve', 'reason': 'Revisado'}, cookie=tech[0], csrf=tech[1])['status'], 403)
        done = self.post(url, action='approve', reason='Revisión mensual de bodega')
        self.assertEqual(done['status'], 200, done['body'])
        self.assertEqual(len(done['body']['movements']), 2)
        self.assertEqual((stock(bulk), stock(serial_item)), (8, 2))                                     # ajustes compensatorios
        with app.connect() as c:
            self.assertNotIn(c.execute('SELECT status FROM inventory_units WHERE id=?', (units['CF-3'],)).fetchone()[0], ('disponible', 'reservada'))
            kinds = [r[0] for r in c.execute('SELECT reason FROM inventory_movements WHERE id IN (%s)' % ','.join(map(str, done['body']['movements'])))]
            self.assertEqual(sorted(kinds), ['ajuste_salida', 'ajuste_salida'])
            with self.assertRaises(sqlite3.DatabaseError):
                c.execute('DELETE FROM inventory_counts WHERE id=?', (cid,))
        again = self.post(url, action='approve', reason='Revisión mensual de bodega')
        self.assertEqual(again['status'], 409)                                                          # no se ajusta dos veces
        self.assertEqual((stock(bulk), stock(serial_item)), (8, 2))
        listing = self.get('/api/inventory/counts')['body']['rows']
        self.assertEqual((listing[0]['code'], listing[0]['status']), ('CF-%06d' % cid, 'aprobada'))

    def test_ic7_conteo_pide_recontar_si_las_existencias_cambiaron(self):
        self.admin()
        bulk = self.product('Cambia', 5, '10,00')
        cid = self.post('/api/inventory/counts', title='Conteo con cambios')['body']['id']
        url = '/api/inventory/counts/%d' % cid
        lines = {ln['item_id']: ln for ln in self.get(url)['body']['lines']}
        self.assertEqual(self.post(url, action='record', item_id=str(bulk), counted='6')['status'], 200)
        self.count_rest(url, [i for i in lines if i != bulk], lines)
        self.assertEqual(self.post(url, action='submit')['status'], 200)
        self.assertEqual(self.more(bulk, quantity=2, cost='10,00')['status'], 200)                     # entra mercadería después de contar
        refused = self.post(url, action='approve', reason='Aprobación de prueba')
        self.assertEqual(refused['status'], 409)
        self.assertIn('vuelve a contar', refused['body']['error'])
        self.assertEqual(self.get('/api/inventory/products/%d' % bulk)['body']['product']['stock'], 7)
        self.assertEqual(self.post(url, action='reject', reason='Recontar tras la compra')['status'], 200)
        self.assertEqual(self.get(url)['body']['count']['status'], 'rechazada')

    @unittest.skipUnless(sync_playwright, 'Playwright no está instalado')
    def test_ic8_pantalla_de_conteo_fisico(self):
        self.admin()
        bulk = self.product('Pantalla granel', 4, '10,00')
        made = self.new(self.category('SSD M.2 NVMe', 'Almacenamiento'), 'Samsung', 'Pantalla serie', units=['PS-1', 'PS-2'], cost='30,00')
        server = ThreadingHTTPServer(('127.0.0.1', 0), app.Handler)
        Thread(target=server.serve_forever, daemon=True).start()
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)
        base = 'http://127.0.0.1:%d' % server.server_port
        os.environ['APP_URL'] = base
        browser = self.enterContext(sync_playwright()).chromium.launch()
        self.addCleanup(browser.close)
        name, value = self.cookie.split('=', 1)
        errors = []
        for width in (1366, 390, 320):
            context = browser.new_context(viewport={'width': width, 'height': 900})
            context.add_cookies([{'name': name, 'value': value.split(';')[0], 'url': base}])
            page = context.new_page()
            page.on('pageerror', lambda e: errors.append(str(e)))
            page.goto(base + '/#inventory')
            page.wait_for_selector('.ic-shell', timeout=30000)
            page.evaluate('()=>{countOpen=null;centerGo("conteo")}')
            page.wait_for_selector('.inv-section-head h3:text("Conteo físico")', timeout=30000)
            if width == 1366:
                page.get_by_role('button', name='Nuevo conteo').click()
                page.locator('dialog[open] [name=title]').fill('Conteo de pantalla')
                page.get_by_role('button', name='Crear conteo').click()
                page.wait_for_selector('.ic-count-scan input', timeout=30000)
                page.locator('.ic-count-scan input').fill('PS-1')
                page.locator('.ic-count-scan input').press('Enter')
                page.wait_for_selector('.ic-count-live[data-tone=ok]', timeout=30000)
                self.assertIn('PS-1 registrada', page.locator('.ic-count-live').text_content())
                field = page.locator('.ic-count-table tr', has_text='Pantalla granel').locator('input')
                field.fill('3')
                field.dispatch_event('change')
                page.wait_for_selector('tr[data-diff=faltante]', timeout=30000)
            else:
                page.get_by_role('button', name='Abrir el conteo CF-', exact=False).first.click()
                page.wait_for_selector('.ic-count-table', timeout=30000)
            overflow = page.evaluate('()=>document.documentElement.scrollWidth-document.documentElement.clientWidth')
            self.assertLessEqual(overflow, 0, 'desbordamiento horizontal a %d px' % width)
            if os.environ.get('IC_SHOTS'):
                page.screenshot(path=os.path.join(os.environ['IC_SHOTS'], 'conteo-%d.png' % width), full_page=True)
                page.locator('.ic-count-table').screenshot(path=os.path.join(os.environ['IC_SHOTS'], 'conteo-tabla-%d.png' % width))
            context.close()
        self.assertEqual(self.get('/api/inventory/products/%d' % bulk)['body']['product']['stock'], 4)   # contar no cambia existencias
        self.assertEqual(errors, [])

    def test_ic9_garantias_de_compra_cliente_y_reclamaciones(self):
        self.admin()
        made = self.new(self.category('SSD M.2 NVMe', 'Almacenamiento'), 'Samsung', 'Garantía', units=['GW-1', 'GW-2'], warranty_store_qty='1',
                        warranty_store_unit='anios', warranty_store_from='venta')
        item = made['body']['item']['id']
        u = [x['id'] for x in made['body']['units']]
        client = self.client()
        self.assertEqual(self.post('/api/inventory/exit', item_id=str(item), reason='venta', unit_ids=json.dumps([u[0]]), client_id=str(client), delivered='0')['status'], 200)
        found = self.get('/api/inventory/search?q=%s' % 'Garant')['body']
        self.assertIn('purchases', found)
        today = app.reception_now().date()
        bad = self.post('/api/inventory/units/%d' % u[1], action='purchase_warranty', starts_on=today.isoformat(), ends_on='2000-01-01')
        self.assertEqual((bad['status'], list(bad['body']['fields'])), (400, ['ends_on']))
        soon = today.fromordinal(today.toordinal() + 10).isoformat()
        self.assertEqual(self.post('/api/inventory/units/%d' % u[1], action='purchase_warranty', starts_on=today.isoformat(), ends_on=soon, document='FAC-PROV-1')['status'], 200)
        supplier = self.post('/api/inventory/suppliers', action='save', name='Proveedor Garantías', identification=test_purchase_intake.RUC)['body']['id']
        self.assertEqual(self.post('/api/inventory/units/%d' % u[1], action='purchase_warranty', starts_on=today.isoformat(), ends_on=soon, document='FAC-PROV-1',
                                   supplier_id=str(supplier))['status'], 200)                            # corrección (misma unidad, sin duplicar)
        sheet = self.get('/api/inventory/suppliers/%d' % supplier)['body']['warranties']
        self.assertEqual([(w['unit_id'], w['coverage']['state']) for w in sheet], [(u[1], 'por_vencer')])
        sup = self.get('/api/inventory/warranties?view=proveedor')['body']
        self.assertEqual([(r['unit_id'], r['document'], r['coverage']['state']) for r in sup['rows']], [(u[1], 'FAC-PROV-1', 'por_vencer')])
        self.assertTrue(sup['rows'][0]['responsible'])
        cli = self.get('/api/inventory/warranties?view=cliente')['body']
        row = next(r for r in cli['rows'] if r['unit_id'] == u[0])
        self.assertTrue(row['responsible'])                                                              # quien registró la venta
        self.assertNotIn(u[1], [r['unit_id'] for r in cli['rows']])                                      # la de compra no se mezcla
        self.assertEqual(self.post('/api/inventory/units/%d' % u[1], action='claim', kind='cliente', reason='No enciende')['status'], 409)   # no se entregó a un cliente
        opened = self.post('/api/inventory/units/%d' % u[0], action='claim', kind='cliente', reason='No enciende', request_key='reclamo-prueba-0001')
        self.assertEqual(opened['status'], 200, opened['body'])
        again = self.post('/api/inventory/units/%d' % u[0], action='claim', kind='cliente', reason='No enciende', request_key='reclamo-prueba-0001')['body']
        self.assertEqual(again['id'], opened['body']['id'])
        url = '/api/inventory/warranty-claims/%d' % opened['body']['id']
        self.assertEqual(self.post(url, status='resuelta', note='')['status'], 400)                       # resolución obligatoria
        self.assertEqual(self.post(url, status='en_proceso', note='Enviado al proveedor')['status'], 200)
        self.assertEqual(self.post(url, status='abierta')['status'], 409)
        self.assertEqual(self.post(url, status='resuelta', note='Reemplazo entregado')['status'], 200)
        claims = next(r for r in self.get('/api/inventory/warranties?view=cliente')['body']['rows'] if r['unit_id'] == u[0])['claims']
        self.assertEqual([e['status'] for e in claims[0]['history']], ['abierta', 'en_proceso', 'resuelta'])
        self.assertEqual((claims[0]['status'], claims[0]['resolution']), ('resuelta', 'Reemplazo entregado'))
        tech = self.technician()
        self.assertEqual(self.request('/api/inventory/units/%d' % u[0], {'action': 'claim', 'kind': 'cliente', 'reason': 'Prueba técnica'}, cookie=tech[0], csrf=tech[1])['status'], 403)
        with app.connect() as c:
            with self.assertRaises(sqlite3.DatabaseError):
                c.execute('DELETE FROM inventory_warranty_claim_events')
            import inventory_warranties
            self.assertEqual(inventory_warranties.expiring(c, today)['proveedor'], 1)

    @unittest.skipUnless(sync_playwright, 'Playwright no está instalado')
    def test_ic10_pantalla_de_garantias(self):
        self.admin()
        made = self.new(self.category('SSD M.2 NVMe', 'Almacenamiento'), 'Samsung', 'Pantalla garantía', units=['PG-1', 'PG-2'], warranty_store_qty='1',
                        warranty_store_unit='anios', warranty_store_from='venta')
        item = made['body']['item']['id']
        u = [x['id'] for x in made['body']['units']]
        self.assertEqual(self.post('/api/inventory/exit', item_id=str(item), reason='venta', unit_ids=json.dumps([u[0]]), client_id=str(self.client()), delivered='0')['status'], 200)
        self.assertEqual(self.post('/api/inventory/units/%d' % u[0], action='claim', kind='cliente', reason='Pantalla con líneas verticales')['status'], 200)
        server = ThreadingHTTPServer(('127.0.0.1', 0), app.Handler)
        Thread(target=server.serve_forever, daemon=True).start()
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)
        base = 'http://127.0.0.1:%d' % server.server_port
        os.environ['APP_URL'] = base
        browser = self.enterContext(sync_playwright()).chromium.launch()
        self.addCleanup(browser.close)
        name, value = self.cookie.split('=', 1)
        errors = []
        for width in (1366, 390, 320):
            context = browser.new_context(viewport={'width': width, 'height': 900})
            context.add_cookies([{'name': name, 'value': value.split(';')[0], 'url': base}])
            page = context.new_page()
            page.on('pageerror', lambda e: errors.append(str(e)))
            page.goto(base + '/#inventory')
            page.wait_for_selector('.ic-shell', timeout=30000)
            page.evaluate('()=>{centerState.warranty={view:"cliente",state:"",q:""};centerGo("garantias")}')
            page.wait_for_selector('.ic-claims', timeout=30000)
            self.assertIn('Pantalla con líneas verticales', page.locator('.ic-claim').first.text_content())
            if width == 1366:
                page.get_by_role('button', name='De compra (proveedor)').click()
                page.get_by_role('button', name='Registrar garantía de compra').click()
                page.locator('dialog[open] [name=unit]').fill('PG-2')
                page.locator('dialog[open] [name=starts_on]').fill('2026-01-01')
                page.locator('dialog[open] [name=ends_on]').fill('2028-01-01')
                page.locator('dialog[open] button[type=submit]').click()
                page.wait_for_selector('.ic-war-list li', timeout=30000)
                self.assertIn('Garantía del proveedor', page.locator('.ic-war-list').text_content())
                page.get_by_role('button', name='Otorgadas al cliente').click()
                page.wait_for_selector('.ic-claims', timeout=30000)
            overflow = page.evaluate('()=>document.documentElement.scrollWidth-document.documentElement.clientWidth')
            self.assertLessEqual(overflow, 0, 'desbordamiento horizontal a %d px' % width)
            if os.environ.get('IC_SHOTS'):
                page.locator('.ic-war-list').screenshot(path=os.path.join(os.environ['IC_SHOTS'], 'garantias-%d.png' % width))
            context.close()
        self.assertEqual(errors, [])

    def test_ic11_adi_inventory_intelligence_solo_lectura(self):
        self.admin()
        low = self.product('Bajo mínimo', 1, '10,00')                                              # mínimo 1 del ayudante: subo el mínimo
        with app.connect() as c:
            c.execute('UPDATE inventory_items SET min_stock=5 WHERE id=?', (low,))
            c.commit()
        jump = self.product('Costo variable', 2, '10,00')
        self.assertEqual(self.more(jump, quantity=1, cost='15,00', reason='compra')['status'], 200)
        made = self.new(self.category('SSD M.2 NVMe', 'Almacenamiento'), 'Samsung', 'Inteligencia', units=['AI-1', 'AI-2'])
        serial_item = made['body']['item']['id']
        sold = made['body']['units'][0]['id']
        self.assertEqual(self.post('/api/inventory/exit', item_id=str(serial_item), reason='venta', unit_ids=json.dumps([sold]), client_id=str(self.client()), delivered='0')['status'], 200)
        with app.connect() as c:                                                                       # caso histórico: serie repetida en una unidad vendida
            c.execute("UPDATE inventory_units SET serial='AI-2',serial_key='' WHERE id=?", (sold,))
            c.commit()
            import inventory_intelligence
            before = (c.execute('SELECT COUNT(*) FROM inventory_movements').fetchone()[0], c.total_changes)
            a = inventory_intelligence.analyze(c, app.reception_now())
            self.assertEqual(c.execute('SELECT COUNT(*) FROM inventory_movements').fetchone()[0], before[0])
            self.assertEqual(c.total_changes, before[1])                                               # solo lectura
        rep = {r['item_id']: r for r in a['reposicion']}
        self.assertEqual((rep[low]['suggested'], rep[low]['consumption']), (4, 0))                     # 5 − 1 + 0
        self.assertIn('Mínimo 5', rep[low]['basis'])
        self.assertIn(jump, [r['item_id'] for r in a['variaciones_costo']])
        change = next(r for r in a['variaciones_costo'] if r['item_id'] == jump)
        self.assertEqual((change['previous_cents'], change['last_cents'], change['change_bp']), (1000, 1500, 5000))
        self.assertIn('AI-2', [r['serial'] for r in a['series_repetidas']])
        self.assertNotIn(serial_item, [r['item_id'] for r in a['inconsistencias']])                   # 1 en existencia = 1 unidad
        api = self.get('/api/inventory/intelligence')['body']
        self.assertEqual(api['resumen']['productos'], a['resumen']['productos'])
        import adi_exec
        with app.connect() as c:
            keys = {i['key'] for i in adi_exec.insights(c, app.reception_now())['items']}
            tool = adi_exec.inventario_bajo(c, app.reception_now())
        self.assertTrue({'inventario_series_repetidas', 'inventario_variacion_costo', 'inventario_reposicion'} <= keys)
        self.assertIn('nota', tool['inteligencia'])
        self.assertNotIn('KASP', json.dumps(tool))                                                     # sin claves de licencias
        tech = self.technician()
        self.assertEqual(self.request('/api/inventory/intelligence', cookie=tech[0])['status'], 403)

    @unittest.skipUnless(sync_playwright, 'Playwright no está instalado')
    def test_ic12_alertas_con_adi_inventory_intelligence(self):
        self.admin()
        low = self.product('Alerta intel', 1, '10,00')
        with app.connect() as c:
            c.execute('UPDATE inventory_items SET min_stock=6 WHERE id=?', (low,))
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
        errors = []
        for width in (1366, 320):
            context = browser.new_context(viewport={'width': width, 'height': 900})
            context.add_cookies([{'name': name, 'value': value.split(';')[0], 'url': base}])
            page = context.new_page()
            page.on('pageerror', lambda e: errors.append(str(e)))
            page.goto(base + '/#inventory')
            page.wait_for_selector('.ic-shell', timeout=30000)
            page.evaluate('()=>centerGo("alertas")')
            page.wait_for_selector('.ic-intel', timeout=30000)
            page.locator('.ic-intel-group summary', has_text='Reposición sugerida').click()
            self.assertIn('Alerta intel: 5 u.', page.locator('.ic-intel').text_content())
            self.assertLessEqual(page.evaluate('()=>document.documentElement.scrollWidth-document.documentElement.clientWidth'), 0)
            if os.environ.get('IC_SHOTS'):
                page.locator('.ic-intel').screenshot(path=os.path.join(os.environ['IC_SHOTS'], 'intel-%d.png' % width))
            context.close()
        self.assertEqual(errors, [])

    def test_ic13_rentabilidad_auditoria_y_graficos_con_datos_reales(self):
        self.admin()
        item = self.product('Rentable', 4, '10,00', price='23,00')                                    # 23,00 con IVA 15 % → 20,00 sin IVA
        sold = self.post('/api/inventory/exit', item_id=str(item), reason='venta', quantity='2', unit_price='23,00', client_id=str(self.client()))
        self.assertEqual(sold['status'], 200, sold['body'])
        prof = self.get('/api/inventory/profitability')['body']
        row = next(r for r in prof['rows'] if r['item_id'] == item)
        self.assertEqual((row['units'], row['revenue_cents'], row['cost_cents'], row['profit_cents'], row['margin_bp']), (2, 4000, 2000, 2000, 5000))
        self.assertEqual(self.get('/api/inventory/profitability?from=2000-01-01&to=2000-01-31')['body']['rows'], [])
        audit = self.get('/api/inventory/audit')['body']
        self.assertGreater(audit['total'], 0)
        self.assertEqual(audit['rows'], sorted(audit['rows'], key=lambda r: -r['id']))
        self.assertLessEqual(self.get('/api/inventory/audit?q=zzzz-no-existe')['body']['total'], 0)
        panel = self.get('/api/inventory/center')['body']
        self.assertEqual(panel['cards']['physical'] - panel['cards']['reserved'] >= 0, True)
        charts = panel['charts']
        self.assertEqual(charts['moves'], [])                                                          # un solo mes con datos: sin gráfico
        self.assertTrue(all(v['value_cents'] > 0 for v in charts['value']))
        tech = self.technician()
        for path in ('/api/inventory/profitability', '/api/inventory/audit'):
            self.assertEqual(self.request(path, cookie=tech[0])['status'], 403)

    @unittest.skipUnless(sync_playwright, 'Playwright no está instalado')
    def test_ic14_menu_por_grupos_y_secciones_nuevas(self):
        self.admin()
        item = self.product('Menú', 3, '10,00')
        self.assertEqual(self.post('/api/inventory/exit', item_id=str(item), reason='ajuste_salida', quantity='1', note='Prueba de ajuste')['status'], 200)
        server = ThreadingHTTPServer(('127.0.0.1', 0), app.Handler)
        Thread(target=server.serve_forever, daemon=True).start()
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)
        base = 'http://127.0.0.1:%d' % server.server_port
        os.environ['APP_URL'] = base
        browser = self.enterContext(sync_playwright()).chromium.launch()
        self.addCleanup(browser.close)
        name, value = self.cookie.split('=', 1)
        errors = []
        for width in (1366, 320):
            context = browser.new_context(viewport={'width': width, 'height': 900})
            context.add_cookies([{'name': name, 'value': value.split(';')[0], 'url': base}])
            page = context.new_page()
            page.on('pageerror', lambda e: errors.append(str(e)))
            page.goto(base + '/#inventory')
            page.wait_for_selector('.ic-shell', timeout=30000)
            groups = page.locator('.ic-nav-title').all_text_contents()
            self.assertEqual(groups, ['Resumen', 'Productos', 'Compras', 'Operaciones', 'Control y análisis'])
            tabs = page.evaluate('()=>[...document.querySelectorAll(".ic-nav-item")].map(b=>b.dataset.tab)')
            self.assertEqual(len(tabs), len(set(tabs)))                                                 # sin opciones duplicadas
            for tab, text in (('ajustes', 'Ajustes registrados'), ('auditoria', 'Auditoría'), ('rentabilidad', 'Rentabilidad'), ('movimientos', 'Reservas y traslados')):
                page.evaluate('t=>centerGo(t)', tab)
                page.wait_for_selector('.inv-section-head h3:text("%s"), .ic-card-head:has-text("%s")' % (text, text), timeout=30000)
                self.assertLessEqual(page.evaluate('()=>document.documentElement.scrollWidth-document.documentElement.clientWidth'), 0, '%s a %d px' % (tab, width))
                if os.environ.get('IC_SHOTS'):
                    page.screenshot(path=os.path.join(os.environ['IC_SHOTS'], 'menu-%s-%d.png' % (tab, width)))
            self.assertEqual(page.evaluate('()=>centerState.tab'), 'reservas')                           # el acceso anterior lleva a la misma pantalla
            context.close()
        self.assertEqual(errors, [])

    @unittest.skipUnless(sync_playwright, 'Playwright no está instalado')
    def test_ic15_graficos_del_panel(self):
        self.admin()
        item = self.product('Gráfico', 6, '10,00')
        self.assertEqual(self.post('/api/inventory/exit', item_id=str(item), reason='venta', quantity='2', unit_price='35,00', client_id=str(self.client()))['status'], 200)
        other = self.product('Gráfico B', 3, '20,00')
        self.assertEqual(self.post('/api/inventory/exit', item_id=str(other), reason='venta', quantity='1', unit_price='35,00', client_id=str(self.client()))['status'], 200)
        with app.connect() as c:                                                                      # base temporal: la primera entrada fue el mes anterior
            first = c.execute('SELECT MIN(id) FROM inventory_movements WHERE item_id=?', (item,)).fetchone()[0]
            c.execute('DROP TRIGGER IF EXISTS inventory_movements_no_update')
            before = (app.reception_now().replace(day=1) - __import__('datetime').timedelta(days=3)).isoformat(timespec='seconds')
            c.execute('UPDATE inventory_movements SET created_at=? WHERE id=?', (before, first))
            c.commit()
        charts = self.get('/api/inventory/center')['body']['charts']
        self.assertEqual(sum(1 for m in charts['moves'] if m['entries'] or m['exits']), 2)
        self.assertEqual(len(charts['rotation']), 2)
        server = ThreadingHTTPServer(('127.0.0.1', 0), app.Handler)
        Thread(target=server.serve_forever, daemon=True).start()
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)
        base = 'http://127.0.0.1:%d' % server.server_port
        os.environ['APP_URL'] = base
        browser = self.enterContext(sync_playwright()).chromium.launch()
        self.addCleanup(browser.close)
        name, value = self.cookie.split('=', 1)
        errors = []
        for width in (1366, 390, 320):
            context = browser.new_context(viewport={'width': width, 'height': 900})
            context.add_cookies([{'name': name, 'value': value.split(';')[0], 'url': base}])
            page = context.new_page()
            page.on('pageerror', lambda e: errors.append(str(e)))
            page.goto(base + '/#inventory')
            page.wait_for_selector('.ic-charts', timeout=30000)
            self.assertEqual(page.locator('.ic-chart').count(), sum(1 for k in ('moves', 'value', 'rotation') if charts[k]))   # sin datos suficientes, sin gráfico
            self.assertEqual(page.locator('.ic-chart').first.locator('.ic-chart-legend span').all_text_contents(), ['Entradas', 'Salidas'])
            self.assertLessEqual(page.evaluate('()=>document.documentElement.scrollWidth-document.documentElement.clientWidth'), 0)
            if os.environ.get('IC_SHOTS'):
                page.locator('.ic-charts').screenshot(path=os.path.join(os.environ['IC_SHOTS'], 'charts-%d.png' % width))
            context.close()
        self.assertEqual(errors, [])


if __name__ == '__main__':
    unittest.main()
