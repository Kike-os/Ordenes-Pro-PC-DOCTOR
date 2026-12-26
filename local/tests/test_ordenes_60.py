"""Órdenes de Reparación Premium 6.0 · Enterprise Compact: indicadores con contadores reales, buscador y filtros en una fila, tabla
rediseñada, acciones modernas, movimiento automático y actualización en vivo. El componente de Permanencia en taller NO cambia:
se compara su HTML y sus estilos antes y después. Base temporal y datos ficticios; no se envía nada."""
import os
import re
import time
import unittest

import app
import test_app

try:
    from playwright.sync_api import sync_playwright, expect
except ImportError:  # pragma: no cover
    sync_playwright = None
import test_agenda_pro_30 as ap

PLAN = [('pendiente', 'HP', 'HP Pavilion 15', 'portatil'), ('diagnostico', 'ASUS', 'ASUS VivoBook', 'portatil'), ('presupuesto', 'Lenovo', 'Lenovo IdeaPad 3', 'portatil'),
        ('esperando_cliente', 'Dell', 'Inspiron 3520', 'portatil'), ('reparacion', 'Epson', 'L3250', 'impresora'), ('esperando_repuesto', 'Samsung', 'Galaxy A54', 'celular'),
        ('pruebas', 'Apple', 'MacBook Air', 'portatil'), ('listo', 'HP', 'HP LaserJet', 'impresora'), ('espera_entrega', 'Acer', 'Aspire 5', 'portatil'),
        ('entregado', 'Lenovo', 'ThinkPad E14', 'portatil'), ('entregado', 'Xiaomi', 'Redmi Note 12', 'celular'), ('reparacion', 'MSI', 'Katana GF66', 'portatil')]


def seed_orders(case, plan=PLAN, old_days=(0, 2)):
    """Órdenes ficticias creadas con la API real y luego llevadas a cada estado (datos de prueba)."""
    ids = []
    for i, (status, brand, model, kind) in enumerate(plan):
        data = test_app.SecurityTests.order_data(case, {'client': 'Cliente Ficticio %02d de Prueba' % (i + 1), 'type': kind, 'brand': brand, 'model': model,
                                                        'serial': 'SN-FICT-%04d' % i, 'request_key': 'ordenes-60-%04d-%d' % (i, int(time.time() * 1000) % 100000)})
        r = case.request('/api/orders', data, cookie=case.cookie, csrf=case.csrf)
        assert r['status'] == 201, r
        ids.append(r['body']['id'])
    with app.connect() as c:
        for oid, (status, *_rest) in zip(ids, plan):
            c.execute('UPDATE orders SET status=? WHERE id=?', (status, oid))
        for k in old_days:   # dos órdenes activas con más de 120 días: plazo de permanencia vencido (condición adicional al estado)
            moment = app.reception_now() - app.appointments.timedelta(days=120)
            c.execute('UPDATE orders SET received_at=?, created_at=? WHERE id=?', (moment.isoformat(timespec='microseconds'), int(moment.timestamp()), ids[k]))
        c.commit()
    return ids


@unittest.skipUnless(sync_playwright, 'Playwright no está instalado')
class OrdersUiTests(ap.AgendaNextTests):
    test_next_appointment_countdown_and_highlight = test_states_in_progress_and_soon = test_empty_state_and_responsive = None
    SHOTS = os.getenv('ORD_CAPTURE_DIR')

    def open_orders(self, browser, base, width=1366, height=768, query=''):
        context = browser.new_context(viewport={'width': width, 'height': height})
        name, value = self.cookie.split('=', 1)
        context.add_cookies([{'name': name, 'value': value, 'url': base}])
        page = context.new_page()
        page.errors = []
        page.on('pageerror', lambda e: page.errors.append(str(e)))
        page.goto(base + '/#orders' + query)
        expect(page.locator('.order-table tbody tr').first).to_be_visible(timeout=30000)
        page.wait_for_timeout(700)
        return context, page

    def test_capture_before(self):
        seed_orders(self)
        base = self.serve()
        with sync_playwright() as playwright:
            browser = playwright.chromium.launch()
            for w, h in ((1366, 768), (390, 844)):
                context, page = self.open_orders(browser, base, w, h)
                geo = page.evaluate("""()=>{const t=document.querySelector('.order-table');const s=document.querySelector('.order-stay');
                    return {tableTop:Math.round(t.getBoundingClientRect().top),stay:s?[Math.round(s.getBoundingClientRect().width),Math.round(s.getBoundingClientRect().height)]:null,
                    rowH:Math.round(document.querySelector('.order-table tbody tr').getBoundingClientRect().height)}}""")
                print('GEO', w, geo, flush=True)
                if self.SHOTS and os.getenv('ORD_BEFORE') == '1':   # solo con el código publicado (referencia «antes»)
                    page.screenshot(path=os.path.join(self.SHOTS, 'antes-%d.png' % w))
                context.close()
            browser.close()


# Huella del componente de Permanencia en taller: estructura, clases, tamaños y estilos calculados de cada nodo (sin el texto,
# que depende de la hora). Se toma con el código publicado (04af757) y se compara con el nuevo: debe ser idéntica.
STAY_PRINT = """()=>{const P=['display','position','width','height','font-family','font-size','font-weight','line-height','color','background-color','background-image',
 'border-top-width','border-top-style','border-top-color','border-radius','padding-top','padding-right','padding-bottom','padding-left','gap','grid-template-columns','opacity','animation-name','transform','box-shadow'];
 const walk=n=>{const cs=getComputedStyle(n),r=n.getBoundingClientRect();return {tag:n.tagName,cls:n.getAttribute('class')||'',attrs:[...n.attributes].map(a=>a.name).filter(a=>!/^(style|class)$/.test(a)).sort().join(','),
  size:[Math.round(r.width*10)/10,Math.round(r.height*10)/10],css:Object.fromEntries(P.map(p=>[p,cs.getPropertyValue(p)])),kids:[...n.children].map(walk)};};
 return [...document.querySelectorAll('.order-table tbody tr')].slice(0,4).map(tr=>{const s=tr.querySelector('.order-stay');return s?walk(s):null;});}"""
STAY_FILE = os.path.join(os.getenv('ORD_STAY_DIR', '/workspaces/respaldos-ordenes-pro/capturas/ordenes-60'), 'permanencia-antes-%d.json')


def same_px(x, y):
    """Iguales, o iguales salvo diferencias de redondeo de subpíxel (≤ 0,15 px) en los números."""
    if x == y:
        return True
    nx, ny = re.findall(r'-?\d+(?:\.\d+)?', str(x)), re.findall(r'-?\d+(?:\.\d+)?', str(y))
    return (len(nx) == len(ny) and re.sub(r'-?\d+(?:\.\d+)?', '#', str(x)) == re.sub(r'-?\d+(?:\.\d+)?', '#', str(y))
            and all(abs(float(i) - float(j)) <= 0.15 for i, j in zip(nx, ny)))


def stay_diff(a, b, path='stay'):
    if a is None or b is None:
        return [] if a == b else ['%s: falta el componente' % path]
    out = []
    for key in ('tag', 'cls', 'attrs'):
        if a[key] != b[key]:
            out.append('%s.%s: %r != %r' % (path, key, a[key], b[key]))
    for key in ('size',):
        if not same_px(a[key], b[key]):
            out.append('%s.%s: %r != %r' % (path, key, a[key], b[key]))
    out += ['%s.css[%s]: %r != %r' % (path, p, v, b['css'].get(p)) for p, v in a['css'].items() if not same_px(v, b['css'].get(p))]
    if len(a['kids']) != len(b['kids']):
        out.append('%s: %d hijos != %d' % (path, len(a['kids']), len(b['kids'])))
    for i, (x, y) in enumerate(zip(a['kids'], b['kids'])):
        out += stay_diff(x, y, '%s>%s[%d]' % (path, x['tag'].lower(), i))
    return out


@unittest.skipUnless(sync_playwright, 'Playwright no está instalado')
class StayIntactTests(ap.AgendaNextTests):
    test_next_appointment_countdown_and_highlight = test_states_in_progress_and_soon = test_empty_state_and_responsive = None

    def test_stay_component_identical(self):
        import json
        seed_orders(self)
        base = self.serve()
        write = os.getenv('ORD_STAY_WRITE') == '1'
        with sync_playwright() as playwright:
            browser = playwright.chromium.launch()
            for w, h in ((1366, 768), (1920, 1080), (390, 844), (320, 640)):
                context, page = OrdersUiTests.open_orders(self, browser, base, w, h)
                page.wait_for_timeout(400)
                prints = page.evaluate(STAY_PRINT)
                context.close()
                self.assertTrue(prints and all(prints), 'sin componente de permanencia a %d px' % w)
                if write:
                    with open(STAY_FILE % w, 'w', encoding='utf-8') as f:
                        json.dump(prints, f, ensure_ascii=False)
                    continue
                if not os.path.exists(STAY_FILE % w):
                    self.skipTest('no hay huella de referencia (código publicado)')
                with open(STAY_FILE % w, encoding='utf-8') as f:
                    before = json.load(f)
                diffs = [d for i, (a, b) in enumerate(zip(before, prints)) for d in stay_diff(a, b, 'fila%d' % i)]
                self.assertEqual(diffs, [], 'Permanencia en taller cambió a %d px:\n' % w + '\n'.join(diffs[:25]))
            browser.close()


@unittest.skipUnless(sync_playwright, 'Playwright no está instalado')
class OrdersApiTests(ap.AgendaNextTests):
    test_next_appointment_countdown_and_highlight = test_states_in_progress_and_soon = test_empty_state_and_responsive = None

    def test_summary_counts_and_groups(self):
        seed_orders(self)
        r = self.request('/api/orders?size=10', cookie=self.cookie)
        self.assertEqual(r['status'], 200)
        summary = r['body']['summary']
        with app.connect() as c:
            by = dict(c.execute('SELECT status,COUNT(*) FROM orders GROUP BY status').fetchall())
        self.assertEqual(summary['total'], sum(by.values()))
        self.assertEqual(len(r['body']['rows']), 10)                       # el resumen cuenta TODO, no solo la página visible
        for key, codes in app.ORDER_GROUPS.items():
            self.assertEqual(summary[key], sum(by.get(code, 0) for code in codes), key)
            g = self.request('/api/orders?size=50&group=' + key, cookie=self.cookie)['body']
            self.assertEqual(g['total'], summary[key], key)
            self.assertTrue(all(row['status_code'] in codes for row in g['rows']), key)
        self.assertEqual(sorted(c for codes in app.ORDER_GROUPS.values() for c in codes), sorted(set(c for codes in app.ORDER_GROUPS.values() for c in codes)))
        self.assertEqual(summary['entregadas'], 2)
        overdue = self.request('/api/orders?stay=overdue', cookie=self.cookie)['body']
        self.assertEqual(summary['vencidas'], 2)
        self.assertEqual(overdue['total'], 2)
        self.assertTrue(all(row['status_code'] != 'entregado' for row in overdue['rows']))   # vencida es condición adicional, no cambia el estado
        self.assertEqual(self.request('/api/orders?group=inventado', cookie=self.cookie)['status'], 400)
        self.assertNotEqual(self.request('/api/orders')['status'], 200)                       # sin sesión no hay datos


@unittest.skipUnless(sync_playwright, 'Playwright no está instalado')
class OrdersScreenTests(ap.AgendaNextTests):
    test_next_appointment_countdown_and_highlight = test_states_in_progress_and_soon = test_empty_state_and_responsive = None
    open_orders = OrdersUiTests.open_orders

    def test_kpis_filters_search_and_table(self):
        ids = seed_orders(self)
        base = self.serve()
        with sync_playwright() as playwright:
            browser = playwright.chromium.launch()
            context, page = self.open_orders(browser, base)
            kpi = lambda k: page.locator('.ord6-kpi[data-kpi=%s]' % k)
            expect(kpi('total').locator('strong')).to_have_text('12')
            for k, n in (('diagnostico', 2), ('aprobar', 2), ('reparacion', 4), ('retirar', 2), ('vencidas', 2), ('entregadas', 2)):
                expect(kpi(k).locator('strong')).to_have_text(str(n))
            self.assertEqual(page.locator('#module-title').inner_text().strip(), 'Órdenes de reparación')
            expect(page.locator('#module-add.ord6-new')).to_contain_text('Nueva orden')
            self.assertEqual(page.locator('.ord6-table thead th').all_inner_texts(), ['Orden / Equipo', 'Cliente', 'Estado', 'Pago', 'Ingreso', 'Permanencia en taller', 'Técnico', 'Acciones'])
            text = page.locator('.ord6-table tbody').inner_text()
            for dup in ('HP HP', 'ASUS ASUS', 'Lenovo Lenovo'):
                self.assertNotIn(dup, text)
            self.assertIn('HP Pavilion 15', text)
            with app.connect() as c:                                         # solo pantalla: los datos guardados no cambian
                self.assertEqual(c.execute('SELECT d.brand,d.model FROM orders o JOIN devices d ON d.id=o.device_id WHERE o.id=?', (ids[0],)).fetchone()[:2], ('HP', 'HP Pavilion 15'))
            # Ninguna orden activa aparece como entregada.
            rows = page.evaluate("()=>[...document.querySelectorAll('.ord6-table tbody tr')].map(tr=>[tr.dataset.status,tr.querySelector('.ord6-status').innerText])")
            self.assertEqual(len(rows), 12)
            for status, label in rows:
                self.assertEqual(status == 'entregado', 'Entregad' in label, (status, label))
            self.assertEqual(page.locator('.ord6-table tbody tr').first.locator('.ord6-act').count(), 4)
            self.assertEqual(page.locator('.ord6-table tbody tr .ord6-pay').count(), 12)
            self.assertEqual(page.locator('.ord6-table tbody tr .ord6-avatar').count(), 12)
            # Clic filtra; segundo clic quita el filtro.
            kpi('aprobar').click()
            expect(page.locator('.ord6-table tbody tr')).to_have_count(2)
            expect(kpi('aprobar')).to_have_attribute('aria-pressed', 'true')
            self.assertIn('group=aprobar', page.url)
            kpi('aprobar').click()
            expect(page.locator('.ord6-table tbody tr')).to_have_count(12)
            expect(kpi('total')).to_have_attribute('aria-pressed', 'true')
            kpi('vencidas').click()
            expect(page.locator('.ord6-table tbody tr')).to_have_count(2)
            self.assertTrue(all(s != 'entregado' for s in page.evaluate("()=>[...document.querySelectorAll('.ord6-table tbody tr')].map(t=>t.dataset.status)")))
            kpi('vencidas').click()
            expect(page.locator('.ord6-table tbody tr')).to_have_count(12)
            # Búsqueda inteligente (300 ms): serie, marca y cliente.
            search = page.locator('.ord6-search input')
            for value, n in (('SN-FICT-0004', 1), ('Epson', 1), ('Cliente Ficticio', 12)):
                search.fill(value)
                expect(page.locator('.ord6-table tbody tr')).to_have_count(n, timeout=10000)
            search.fill('')
            expect(page.locator('.ord6-table tbody tr')).to_have_count(12, timeout=10000)
            # Selector de estado, «Solo activas» y panel de filtros.
            page.locator('.ord6-bar select.ord6-select').select_option('entregado')
            expect(page.locator('.ord6-table tbody tr')).to_have_count(2)
            page.locator('.ord6-clear').click()
            expect(page.locator('.ord6-table tbody tr')).to_have_count(12)
            page.locator('.ord6-switch').click()
            expect(page.locator('.ord6-table tbody tr')).to_have_count(10)
            page.locator('.ord6-filters-btn').click()
            drawer = page.locator('dialog.ord6-drawer')
            expect(drawer).to_be_visible()
            drawer.locator('input[name=equipment]').fill('MacBook')
            drawer.locator('button[type=submit]').click()
            expect(page.locator('.ord6-table tbody tr')).to_have_count(1)
            expect(page.locator('.ord6-filters-btn .ord6-count')).to_have_text('1')
            page.locator('.ord6-filters-btn').click()
            page.keyboard.press('Escape')
            expect(page.locator('dialog.ord6-drawer')).to_have_count(0)
            page.locator('.ord6-clear').click()
            expect(page.locator('.ord6-table tbody tr')).to_have_count(12)
            self.assertEqual(page.errors, [])
            context.close()
            browser.close()

    def test_actions_motion_live_and_pagination(self):
        ids = seed_orders(self)
        base = self.serve()
        with sync_playwright() as playwright:
            browser = playwright.chromium.launch()
            context, page = self.open_orders(browser, base)
            row = page.locator('.ord6-table tbody tr').first
            # Ticket: abre la vista previa (sin imprimir).
            row.locator('.ord6-act[data-act=ticket]').click()
            expect(page.locator('#receipt-dialog')).to_be_visible()
            expect(page.locator('#receipt-title')).to_have_text('Imprimir ticket')
            page.keyboard.press('Escape')
            # WhatsApp: abre el centro oficial con confirmación; no se envía nada.
            row.locator('.ord6-act[data-act=whatsapp]').click()
            expect(page.locator('dialog.wac-dialog')).to_be_visible()
            page.keyboard.press('Escape')
            with app.connect() as c:
                try:
                    sent = c.execute("SELECT COUNT(*) FROM whatsapp_messages WHERE direction='out'").fetchone()[0]
                except Exception:
                    sent = 0
            self.assertEqual(sent, 0)
            # Más opciones conserva todas las acciones.
            row.locator('.ord6-act[data-act=mas]').click()
            menu = page.locator('.orders-action-menu:popover-open')
            expect(menu).to_be_visible()
            items = menu.inner_text()
            for label in ('Ver historial', 'Reimprimir comprobante', 'Compartir', 'Etiqueta de servicio', 'Tarjeta de seguimiento', 'Agregar equipo'):
                self.assertIn(label, items)
            page.keyboard.press('Escape')
            # Doble clic: una sola ejecución.
            page.evaluate("()=>{window.__runs=0;const b=document.querySelector('.ord6-table tbody tr .ord6-act[data-act=ticket]');const o=window.showDocumentPreview;window.__orig=o;}")
            busy = page.evaluate("""async()=>{const b=document.querySelector('.ord6-table tbody tr .ord6-act[data-act=ticket]');b.click();const during=b.dataset.busy==='1'&&b.getAttribute('aria-busy')==='true';b.click();return during;}""")
            self.assertTrue(busy)
            page.keyboard.press('Escape')
            # Movimiento automático: controles al pie, velocidad y pausa con el cursor encima.
            foot = page.locator('.ord6-foot .ord6-motion .cascade-ctl')
            expect(foot).to_be_visible()
            self.assertEqual(page.locator('.module-heading .cascade-ctl').count(), 0)
            speed = foot.locator('select.cascade-speed')
            speed.select_option('30')
            self.assertEqual(page.evaluate("()=>localStorage.getItem('ordenes-pro:cascada:orders:velocidad')"), '30')
            page.locator('.ord6-table tbody tr').nth(2).hover()
            expect(foot.locator('.cascade-state')).not_to_have_text('', timeout=5000)
            # Actualización en vivo: un cambio de estado resalta su fila 2 s sin mover la posición.
            wrap = page.locator('.ord6 .order-table-wrap')
            page.evaluate("()=>{const w=document.querySelector('.ord6 .order-table-wrap');w.scrollTop=40;}")
            top = page.evaluate("()=>document.querySelector('.ord6 .order-table-wrap').scrollTop")
            with app.connect() as c:
                c.execute("UPDATE orders SET status='listo' WHERE id=?", (ids[4],))
                c.commit()
            page.mouse.move(5, 5)
            page.locator('.ord6-refresh').click()
            expect(page.locator('.ord6-table tbody tr.ord6-flash')).to_have_count(1, timeout=10000)
            expect(page.locator('.ord6-kpi[data-kpi=retirar] strong')).to_have_text('3')
            self.assertLessEqual(abs(page.evaluate("()=>document.querySelector('.ord6 .order-table-wrap').scrollTop") - top), 30)
            page.wait_for_timeout(2300)
            expect(page.locator('.ord6-table tbody tr.ord6-flash')).to_have_count(0)
            # Posición al volver de una orden.
            page.evaluate("()=>{document.querySelector('.ord6 .order-table-wrap').scrollTop=60;}")
            page.locator('.ord6-table tbody tr').nth(3).locator('.ord6-act[data-act=ver]').click()
            expect(page.locator('#module-title')).to_have_text('Detalle de la Orden', timeout=15000)
            self.assertEqual(page.locator('#view-module.ord6-view').count(), 0)
            page.go_back()
            expect(page.locator('.ord6-table tbody tr').first).to_be_visible(timeout=15000)
            page.wait_for_timeout(300)
            self.assertGreaterEqual(page.evaluate("()=>document.querySelector('.ord6 .order-table-wrap').scrollTop"), 40)
            # Paginación: 10 por página.
            page.locator('.ord6-per').select_option('10')
            expect(page.locator('.ord6-table tbody tr')).to_have_count(10)
            expect(page.locator('.ord6-range')).to_have_text('1–10 de 12 órdenes')
            page.locator('.ord6-pager button[aria-label="Página siguiente"]').click()
            expect(page.locator('.ord6-table tbody tr')).to_have_count(2)
            expect(page.locator('.ord6-kpi[data-kpi=total] strong')).to_have_text('12')
            self.assertEqual(page.errors, [])
            context.close()
            browser.close()

    def test_responsive_and_compact_controls(self):
        seed_orders(self)
        base = self.serve()
        shots = os.getenv('ORD_CAPTURE_DIR')
        with sync_playwright() as playwright:
            browser = playwright.chromium.launch()
            for w, h in ((1366, 768), (1440, 900), (1536, 864), (1920, 1080), (1024, 768), (768, 1024), (390, 844), (320, 640)):
                context, page = self.open_orders(browser, base, w, h)
                geo = page.evaluate("""()=>{const d=document.documentElement,t=document.querySelector('.order-table'),s=document.querySelector('.order-stay'),r=s.getBoundingClientRect();
                  const cut=[...document.querySelectorAll('.ord6 button,.ord6 select,.ord6 input,#module-add')].filter(b=>b.offsetParent).filter(b=>{const q=b.getBoundingClientRect();return q.right>innerWidth+1||q.left<-1;}).length;
                  const tw=document.querySelector('.ord6 .order-table-wrap');
                  return {over:d.scrollWidth-d.clientWidth,tableTop:Math.round(t.getBoundingClientRect().top),stayVisible:r.width>100&&r.right<=innerWidth+1&&r.left>=0,cut,hscroll:tw.scrollWidth-tw.clientWidth}}""")
                print('GEO', w, geo, flush=True)
                self.assertLessEqual(geo['over'], 0, w)
                self.assertEqual(geo['cut'], 0, w)
                self.assertLessEqual(geo['hscroll'], 1, w)
                self.assertTrue(geo['stayVisible'], w)
                if w == 1366:
                    # Antes la tabla empezaba en 594 px y los controles ocupaban unos 250 px; ahora deben ocupar al menos un 40 % menos.
                    self.assertLessEqual(geo['tableTop'], 594 - 100, geo)
                    sticky = page.evaluate("()=>getComputedStyle(document.querySelector('.ord6-table thead th')).position")
                    self.assertEqual(sticky, 'sticky')
                if shots:
                    page.screenshot(path=os.path.join(shots, 'despues-%d.png' % w))
                self.assertEqual(page.errors, [], w)
                context.close()
            browser.close()
