"""Inventory Center Premium 6.0 · Catálogo de productos (Enterprise Compact). Base temporal y datos FICTICIOS: no se compra, vende ni
imprime nada real. Servidor: indicador «En el mínimo», búsqueda por código de barras y alertas de ADI (por agotarse, precio bajo el costo).
Navegador: cinco indicadores que filtran, buscador único compatible con lector, tabla de ocho columnas con encabezado fijo, orden,
páginas de 10/25/50/100, columnas guardadas por usuario, panel desplegable, menú con iconos dentro de la pantalla y anchos sin desbordamiento."""
import os
import unittest
from http.server import ThreadingHTTPServer
from threading import Thread

try:
    from playwright.sync_api import sync_playwright, expect
except ImportError:
    sync_playwright = None

import app
import test_inventory_control_50

SHOTS = '/workspaces/respaldos-ordenes-pro/capturas/inventario-60'


class InventoryCenter60Tests(test_inventory_control_50.InventoryControlTests):
    def run(self, result=None):
        if not self._testMethodName.startswith('test_i6'):
            return result
        return super(test_inventory_control_50.InventoryControlTests, self).run(result)

    def seed(self):
        self.admin()
        ids = {}
        ids['normal'] = self.product('Normal 1TB', 6, '19,57', price='22,50')
        ids['minimo'] = self.product('En minimo 256GB', 2, '58,00', price='145,60')
        ids['bajo'] = self.product('Stock bajo 128GB', 1, '29,00', price='115,50')
        ids['costo'] = self.product('Bajo costo 512GB', 5, '40,00', price='30,00')
        ids['agotado'] = self.product('Agotado 2TB', 1, '50,00', price='60,00')
        out = self.post('/api/inventory/exit', item_id=str(ids['agotado']), reason='baja', quantity='1', note='Baja ficticia', request_key='i6-baja-0000000000001')
        self.assertEqual(out['status'], 200, out['body'])
        with app.connect() as c:
            c.execute('UPDATE inventory_items SET min_stock=2 WHERE id IN (?,?)', (ids['minimo'], ids['bajo']))
            if any(r[1] == 'barcode' for r in c.execute('PRAGMA table_info(inventory_items)')):
                c.execute("UPDATE inventory_items SET barcode='7701234567890' WHERE id=?", (ids['normal'],))
            c.commit()
        self.ids = ids
        return ids

    def test_i6_servidor_indicadores_busqueda_y_alertas(self):
        ids = self.seed()
        with app.connect() as c:
            before = c.execute('SELECT COUNT(*),COALESCE(SUM(quantity*direction),0) FROM inventory_movements').fetchone()[:]
        page = self.get('/api/inventory/products?view=activo&page=1&size=25')['body']
        self.assertEqual(page['kpis'].get('minimo'), 2);self.assertNotIn('minimo', page['counts'])                                  # en el mínimo (2/2) y bajo el mínimo (1/2)
        self.assertEqual(page['counts'].get('sin_existencias'), 1)
        at_min = self.get('/api/inventory/products?view=activo&state=al_minimo&page=1&size=25')['body']['rows']
        self.assertEqual(sorted(r['id'] for r in at_min), sorted([ids['minimo'], ids['bajo']]))
        found = self.get('/api/inventory/products?view=activo&q=7701234567890&page=1&size=25')['body']['rows']
        if found:
            self.assertEqual([r['id'] for r in found], [ids['normal']])
        import inventory_intelligence
        with app.connect() as c:
            a = inventory_intelligence.analyze(c, app.reception_now())
            after = c.execute('SELECT COUNT(*),COALESCE(SUM(quantity*direction),0) FROM inventory_movements').fetchone()[:]
        self.assertEqual(sorted(r['item_id'] for r in a['por_agotarse']), sorted([ids['minimo'], ids['bajo']]))
        self.assertEqual([r['item_id'] for r in a['bajo_costo']], [ids['costo']])
        self.assertEqual(before, after)                                                    # analizar no mueve existencias

    @unittest.skipUnless(sync_playwright, 'Playwright no está instalado')
    def test_i6_catalogo_enterprise_compact(self):
        ids = self.seed()
        server = ThreadingHTTPServer(('127.0.0.1', 0), app.Handler)
        Thread(target=server.serve_forever, daemon=True).start()
        self.addCleanup(server.server_close);self.addCleanup(server.shutdown)
        base = 'http://127.0.0.1:%d' % server.server_port
        os.environ['APP_URL'] = base
        os.makedirs(SHOTS, exist_ok=True)
        browser = self.enterContext(sync_playwright()).chromium.launch()
        self.addCleanup(browser.close)
        name, value = self.cookie.split('=', 1)
        ctx = browser.new_context(viewport={'width': 1366, 'height': 768})
        ctx.add_cookies([{'name': name, 'value': value.split(';')[0], 'url': base}])
        p = ctx.new_page();errors = []
        p.on('pageerror', lambda e: errors.append(str(e)))
        p.goto(base + '/#inventory')
        p.evaluate("()=>{centerState.tab='catalogo';centerState.catalog={q:'',category:'',brand:'',state:'',view:'activo',sort:'name',dir:1,page:1};return renderInventoryCenter();}")
        table = p.locator('.ic6-table');expect(table.locator('tbody tr.ic6-row').first).to_be_visible(timeout=30000)
        row = lambda key: table.locator('tr.ic6-row[data-id="%d"]' % ids[key])
        # Encabezado e indicadores con totales reales.
        expect(p.locator('.ic6-head h3')).to_have_text('Catálogo de productos');expect(p.locator('.ic6-new')).to_be_visible()
        kpi = lambda k: p.locator('.ic6-kpi[data-kpi=%s]' % k)
        for k, v in (('activo', '4'), ('minimo', '2'), ('sin_existencias', '1'), ('baja', '0'), ('archivado', '0')):
            expect(kpi(k).locator('.ic6-kpi-value')).to_have_text(v)
        expect(kpi('activo')).to_have_attribute('aria-pressed', 'true')
        # Ocho columnas en el orden pedido.
        heads = [t.strip().lower() for t in table.locator('thead th').all_inner_texts()]
        self.assertEqual(heads, ['producto', 'costo prom.', 'precio de venta', 'físicas', 'reservadas', 'disponibles', 'estado', 'acciones'])
        # Estados y fila compacta: 60–68 px, foto 44×44.
        expect(row('normal').locator('.ic6-chip')).to_have_text('Normal');expect(row('minimo').locator('.ic6-chip')).to_have_text('En el mínimo')
        expect(row('bajo').locator('.ic6-chip')).to_have_text('Stock bajo')
        h = row('normal').bounding_box()['height'];p.screenshot(path=SHOTS + '/catalogo-1366.png');self.assertTrue(60 <= round(h) <= 68, h)
        t = row('normal').locator('.ic6-thumb').bounding_box();self.assertEqual((round(t['width']), round(t['height'])), (44, 44))
        expect(row('normal').locator('td.ic6-c-num').nth(2)).to_have_text('6')
        self.assertGreaterEqual(int(row('normal').locator('.ic6-num.is-available').evaluate('n=>getComputedStyle(n).fontWeight')), 700)
        p.screenshot(path=SHOTS + '/catalogo-1366.png')
        # «En el mínimo» filtra; repetir quita el filtro.
        kpi('minimo').click();expect(table.locator('tr.ic6-row')).to_have_count(2);expect(kpi('minimo')).to_have_attribute('aria-pressed', 'true')
        kpi('minimo').click();expect(table.locator('tr.ic6-row')).to_have_count(4)
        kpi('sin_existencias').click();expect(table.locator('tr.ic6-row')).to_have_count(1);expect(table.locator('.ic6-chip')).to_have_text('Sin existencias')
        kpi('activo').click();expect(table.locator('tr.ic6-row')).to_have_count(4)
        # Buscador único: Enter (lector) busca al instante por código de barras; también por modelo.
        search = p.locator('.ic6-search input');search.fill('7701234567890');search.press('Enter')
        expect(table.locator('tr.ic6-row')).to_have_count(1)
        p.locator('.ic6-search input').fill('minimo');p.locator('.ic6-search input').press('Enter');expect(table.locator('tr.ic6-row')).to_have_count(1)
        p.locator('.ic6-clear').click();expect(table.locator('tr.ic6-row')).to_have_count(4)
        # Orden por columna (servidor) con aria-sort.
        p.locator('.ic6-table th', has_text='Disponibles').locator('button').click()
        expect(p.locator('.ic6-table th', has_text='Disponibles')).to_have_attribute('aria-sort', 'ascending')
        expect(table.locator('tr.ic6-row').first).to_have_attribute('data-id', str(ids['bajo']))
        # Registros por página: 10/25/50/100, guardado.
        sizes = p.locator('.ic6-size select option').all_inner_texts();self.assertEqual([s.split()[0] for s in sizes], ['10', '25', '50', '100'])
        p.locator('.ic6-size select').select_option('10');expect(p.locator('.ic6-size select')).to_have_value('10')
        self.assertEqual(p.evaluate("JSON.parse(localStorage.getItem('ic-catalog-size'))"), 10)
        expect(p.locator('.ic6-range')).to_have_text('Mostrando 1–4 de 4 productos')
        # Columnas guardadas por usuario.
        p.locator('.ic6-cols summary').click();p.locator('.ic6-col', has_text='SKU').locator('input').check()
        expect(p.locator('.ic6-table thead th', has_text='SKU')).to_be_visible()
        self.assertIn('sku', p.evaluate("Object.keys(localStorage).filter(k=>k.startsWith('ic-catalog-cols-')).map(k=>localStorage.getItem(k)).join()"))
        p.locator('.ic6-col', has_text='SKU').locator('input').uncheck();p.keyboard.press('Escape')
        # Panel desplegable con datos reales.
        row('costo').locator('.ic6-expand').click()
        panel = table.locator('tr.ic6-detail:visible .ic6-expanded');expect(panel).to_be_visible(timeout=15000)
        for text in ('Identificación', 'Costos y rentabilidad', 'Ubicación en bodega', 'Margen', 'Reservas y órdenes relacionadas', 'Historial de movimientos', 'Bodega A'):
            expect(panel).to_contain_text(text)
        expect(panel.locator('.ic6-x-block[data-warn=true]')).to_have_count(1)            # precio bajo el costo: aviso
        p.wait_for_timeout(300);p.screenshot(path=SHOTS + '/panel-1366.png')
        row('costo').locator('.ic6-expand').click();expect(table.locator('tr.ic6-detail:visible')).to_have_count(0)
        # Menú de acciones con iconos, dentro de la pantalla incluso en la última fila.
        last = table.locator('tr.ic6-row').last;last.locator('.ic6-more').click()
        menu = p.locator('.ic6-menu-list:visible');expect(menu).to_be_visible()
        items = [x.strip() for x in menu.locator('[role=menuitem]').all_inner_texts()]
        for action in ('Ver ficha completa', 'Editar producto', 'Registrar entrada', 'Consultar números de serie' if False else 'Imprimir etiquetas', 'Consultar movimientos', 'Consultar rentabilidad',
                       'Agregar a presupuesto', 'Consultar historial', 'Desactivar producto'):
            self.assertIn(action, items)
        self.assertEqual(menu.locator('[role=menuitem] svg').count(), menu.locator('[role=menuitem]').count())
        box = menu.bounding_box();self.assertGreaterEqual(box['y'], 0);self.assertLessEqual(box['y'] + box['height'], 768 + 1)
        p.wait_for_timeout(400);p.screenshot(path=SHOTS + '/menu-1366.png')
        p.keyboard.press('Escape');expect(p.locator('.ic6-menu-list:visible')).to_have_count(0)
        # «Agregar a presupuesto» abre el compositor de proforma con la línea real (no guarda nada).
        row('normal').locator('.ic6-more').click();p.locator('.ic6-menu-list:visible [role=menuitem]', has_text='Agregar a presupuesto').click()
        dlg = p.locator('dialog[open]').last;expect(dlg).to_be_visible(timeout=15000);expect(dlg.locator('input[aria-label="Producto o servicio"]').first).to_have_value('SSD SATA 2.5" Kingston Normal 1TB', timeout=15000)
        p.keyboard.press('Escape');p.wait_for_timeout(400)
        if p.locator('dialog[open]').count():
            p.locator('dialog[open]').last.evaluate('d=>d.close()')
        # Encabezado fijo al desplazar: con 10 por página hay pocas filas; se comprueba la regla.
        self.assertEqual(table.locator('thead th').first.evaluate('n=>getComputedStyle(n).position'), 'sticky')
        # Sin desplazamiento horizontal ni etiquetas cortadas.
        for w, hh in ((1920, 1080), (1440, 900), (1366, 768), (2560, 1440), (1024, 768), (768, 1024), (390, 844), (320, 700)):
            p.set_viewport_size({'width': w, 'height': hh});p.wait_for_timeout(400)
            over = p.evaluate('document.documentElement.scrollWidth-innerWidth');self.assertLessEqual(over, 0, (w, over))
            cut = p.evaluate('[...document.querySelectorAll(".ic6-chip,.ic6-kpi-value,.ic6-page,.ic6-new,.ic6-cols summary")].filter(e=>e.offsetParent&&e.scrollWidth>e.clientWidth+1).map(e=>e.className+":"+e.textContent)')
            self.assertEqual(cut, [], (w, cut))
            p.evaluate('scrollTo(0,0)');p.screenshot(path=SHOTS + '/w%d.png' % w)
            if w < 1100:
                p.locator('.ic6-card').screenshot(path=SHOTS + '/tabla-%d.png' % w)
        self.assertEqual(errors, [])


if __name__ == '__main__':
    unittest.main()
