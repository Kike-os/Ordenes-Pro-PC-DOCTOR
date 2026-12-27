"""ADI Notification Intelligence 3.0 en el navegador: el panel ocupa su columna y nada queda debajo. Chromium, base temporal y datos ficticios."""
from http.server import ThreadingHTTPServer
import os
import time
import re
from threading import Thread
import unittest
from uuid import uuid4

import app
import test_app
from test_public_identity_visual import contrast

try:
    from playwright.sync_api import sync_playwright, expect
except ImportError:
    sync_playwright = None

MODULES = ('home', 'orders', 'clients', 'devices', 'deliveries', 'appointments', 'maintenance', 'inventory', 'sales', 'invoicing', 'licenses', 'pqrs', 'reports', 'system', 'settings', 'notices', 'activity')
# Contenido visible del área de trabajo que invade la columna del panel (ignora lo recortado por su propio contenedor con desplazamiento).
OVERLAP = """()=>{
  const panel=document.querySelector('#ani-panel'),edge=panel.hidden?innerWidth:panel.getBoundingClientRect().left,bad=[];
  for(const node of document.querySelectorAll('#ani-col button,#ani-col a,#ani-col input,#ani-col select,#ani-col textarea,#ani-col table,#ani-col h1,#ani-col h2,#ani-col article,#ani-col section')){
    if(!node.checkVisibility({checkOpacity:true,checkVisibilityCSS:true}))continue;
    const box=node.getBoundingClientRect();if(!box.width||!box.height||box.right<=edge+1)continue;
    let clip=Infinity;for(let up=node.parentElement;up&&up!==document.body;up=up.parentElement){const s=getComputedStyle(up);if(s.overflowX!=='visible')clip=Math.min(clip,up.getBoundingClientRect().right);}
    if(Math.min(box.right,clip)>edge+1)bad.push((node.id||node.className||node.tagName)+' '+Math.round(box.right)+'>'+Math.round(edge));
  }
  return {bad:bad.slice(0,6),scroll:document.documentElement.scrollWidth-document.documentElement.clientWidth,col:document.querySelector('#ani-col').getBoundingClientRect().right-edge};
}"""


@unittest.skipUnless(sync_playwright, 'Playwright no está instalado')
class NotificationPanelTests(unittest.TestCase):
    setUpClass = classmethod(test_app.SecurityTests.setUpClass.__func__)
    setUp, tearDown = test_app.SecurityTests.setUp, test_app.SecurityTests.tearDown
    request, login, order_data = test_app.SecurityTests.request, test_app.SecurityTests.login, test_app.SecurityTests.order_data

    def start(self):
        self.cookie, self.csrf = self.login()
        self.orders = []
        for _ in range(6):
            out = self.request('/api/orders', self.order_data({'request_key': str(uuid4())}), cookie=self.cookie, csrf=self.csrf)
            self.orders.append(out['body']['id'])
        with app.connect() as c:
            c.execute("UPDATE orders SET estimated_delivery='2020-01-01' WHERE id=?", (self.orders[0],))
            c.execute("INSERT INTO order_history(order_id,actor_id,event,status_label,comment,occurred_at) VALUES (?,NULL,'follow_up','x',?,?)", (self.orders[0], '<img src=x onerror=alert(1)> nota ficticia', app.reception_now().isoformat()))
            c.commit()
        server = ThreadingHTTPServer(('127.0.0.1', 0), app.Handler)
        Thread(target=server.serve_forever, daemon=True).start()
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)
        self.base = f'http://127.0.0.1:{server.server_port}'
        os.environ['APP_URL'] = self.base
        playwright = self.enterContext(sync_playwright())
        self.browser = playwright.chromium.launch()
        self.addCleanup(self.browser.close)
        self.shots = os.getenv('NOTIF_CAPTURE_DIR')

    def page(self, width, height=900, **extra):
        context = self.browser.new_context(viewport={'width': width, 'height': height}, **extra)
        self.addCleanup(context.close)
        name, value = self.cookie.split('=', 1)
        context.add_cookies([{'name': name, 'value': value, 'url': self.base}])
        page = context.new_page()
        self.errors = []
        page.on('pageerror', lambda error: self.errors.append(str(error)))
        page.on('dialog', lambda dialog: (self.errors.append('dialog ' + dialog.message), dialog.dismiss()))
        page.goto(self.base + '/')
        expect(page.locator('#notify-badge')).to_be_visible(timeout=15000)
        return page

    def test_authorization_panel_validates_and_drafts_from_signed_evidence(self):
        self.start()
        for width in (320, 390, 768, 1366):
            with self.subTest(width=width):
                page = self.page(width, height=640, reduced_motion='reduce')
                page.evaluate("""async () => {
                    await openAccessAuthorization({
                        id: -1, code: 'OP-FICTICIA', terms: true,
                        client_authorization: {
                            signed_at: '2026-12-05T12:00:00-05:00',
                            evidence: {decisions: {operating_system: 'authorized', files: 'denied'},
                                       comment: 'Solo pruebas de arranque.'}
                        }
                    });
                }""")
                modal = page.locator('.authorization-editor')
                save = modal.get_by_role('button', name='Guardar decisión')
                calls = []
                page.route('**/api/orders/-1/authorizations', lambda route: (calls.append(True), route.abort()))
                save.click()
                summary = modal.get_by_role('region', name='Errores de validación')
                expect(summary).to_be_focused()
                expect(summary).to_contain_text('2 campos pendientes')
                expect(summary).to_contain_text('Selecciona expresamente')
                self.assertTrue(summary.evaluate("""panel => {
                    const css = getComputedStyle(panel);
                    return css.borderRadius === '10px' && css.animationName === 'none' &&
                      css.position === 'static' && css.overflowY === 'visible' &&
                      panel.scrollWidth <= panel.clientWidth &&
                      panel.nextElementSibling.nextElementSibling.tagName === 'FOOTER';
                }"""))
                colors = summary.evaluate("""panel => ({
                    background: getComputedStyle(panel).backgroundColor,
                    text: getComputedStyle(panel).color,
                    action: getComputedStyle(panel.querySelector('button')).color
                })""")
                self.assertGreaterEqual(contrast(colors['text'], colors['background']), 4.5)
                self.assertGreaterEqual(contrast(colors['action'], colors['background']), 4.5)
                correct = summary.get_by_role('button', name='Corregir Autorizo el acceso técnico')
                correct.focus()
                page.keyboard.press('Enter')
                expect(modal.locator('[name=technical_access][value=authorized]')).to_be_focused()
                modal.locator('[name=technical_access][value=denied]').check()
                expect(summary).to_contain_text('1 campo pendiente')
                modal.locator('[name=access_confirmed]').check()
                expect(summary).to_have_count(0)
                modal.get_by_role('button', name='Redactar alcance con ADI').click()
                draft = modal.get_by_role('textbox', name='Borrador de alcance basado en la decisión firmada')
                expect(draft).to_be_focused()
                value = draft.input_value()
                self.assertIn('Acceso al sistema operativo — autorizado', value)
                self.assertIn('Archivos y respaldos — denegado', value)
                self.assertIn('Solo pruebas de arranque.', value)
                self.assertNotIn('Formateo', value)
                expect(modal.locator('[name=technical_access][value=denied]')).to_be_checked()
                self.assertEqual(calls, [])
                self.assertEqual(self.errors, [])
                page.close()

    def test_quote_reports_all_invalid_fields_in_a_line(self):
        self.start()
        page = self.page(390, height=740, reduced_motion='reduce')
        page.evaluate("id => openQuoteEditor({id, code:'OP-FICTICIA'})", self.orders[0])
        modal = page.locator('.quote-dialog')
        modal.get_by_role('button', name='+ Línea libre').click()
        modal.get_by_role('button', name='Guardar borrador').click()
        panel = modal.get_by_role('region', name='Errores de validación')
        expect(panel).to_contain_text('2 campos pendientes')
        expect(panel).to_contain_text('Partidas del presupuesto')
        description = modal.locator('.quote-row textarea')
        description.fill('Partida ficticia')
        expect(panel).to_contain_text('1 campo pendiente')
        panel.get_by_role('button', name='Corregir', exact=False).click()
        price = modal.locator('.quote-field-price input')
        expect(price).to_be_focused()
        price.fill('25.00')
        expect(panel).to_have_count(0)
        self.assertEqual(self.errors, [])

    def test_sale_draft_shows_contextual_errors(self):
        self.start()
        page = self.page(390, height=740, reduced_motion='reduce')
        page.evaluate("() => invoiceComposer()")
        modal = page.locator('.fx-composer')
        modal.get_by_role('button', name='Guardar borrador').click()
        panel = modal.get_by_role('region', name='Errores de validación')
        expect(panel).to_contain_text('2 campos pendientes')
        expect(panel).to_contain_text('razón social del cliente')
        self.assertTrue(panel.evaluate("""node =>
            node.getBoundingClientRect().bottom <=
            node.parentElement.querySelector('.fxc-actions').getBoundingClientRect().top
        """))
        panel.get_by_role('button', name='Corregir', exact=False).click()
        customer = modal.locator('[name=client_name]')
        expect(customer).to_be_focused()
        customer.fill('Cliente ficticio')
        expect(panel).to_contain_text('1 campo pendiente')
        expect(panel).to_contain_text('Agrega al menos un producto')
        self.assertEqual(self.errors, [])

    def test_cash_count_reports_invalid_quantity_and_clears_after_correction(self):
        self.start()
        page = self.page(390, height=740, reduced_motion='reduce')
        page.evaluate("""() => cashCountDialog(
            {counts:{}, session:{id:-1}, summary:{expected_cash_cents:0}},
            {denominations:[{id:'test', kind:'moneda', value_cents:100}]}, () => {}
        )""")
        modal = page.locator('.cj-count-dialog')
        quantity = modal.get_by_role('textbox', name='Cantidad de monedas', exact=False)
        quantity.fill('-1')
        modal.get_by_role('button', name='Guardar arqueo').click()
        panel = modal.get_by_role('region', name='Errores de validación')
        expect(panel).to_contain_text('Conteo de efectivo')
        expect(panel).to_contain_text('cantidad entera de 0 a 100000')
        panel.get_by_role('button', name='Corregir', exact=False).click()
        expect(quantity).to_be_focused()
        quantity.fill('3')
        expect(panel).to_have_count(0)
        self.assertEqual(self.errors, [])

    def test_premium_toast_wraps_and_validation_returns_focus(self):
        self.start()
        for width in (320, 390, 768, 1366):
            with self.subTest(width=width):
                page = self.page(width, height=640, reduced_motion='reduce')
                page.evaluate("""() => {
                    const text = 'Referencia de prueba ' + 'X'.repeat(350);
                    toast(text, 'error');
                    toast(text, 'error');
                }""")
                toast_card = page.locator('#toast-region .toast')
                expect(toast_card).to_have_count(1)
                expect(toast_card.get_by_role('alert')).to_contain_text('X' * 350)
                self.assertTrue(toast_card.evaluate("""node => {
                    const copy = node.querySelector('.toast-copy');
                    const bounds = node.getBoundingClientRect();
                    return copy.scrollWidth <= copy.clientWidth &&
                           bounds.left >= 0 && bounds.right <= innerWidth &&
                           getComputedStyle(node).borderRadius === '10px' &&
                           getComputedStyle(node).animationName === 'none';
                }"""))
                toast_card.get_by_role('button', name='Cerrar aviso').focus()
                page.keyboard.press('Escape')
                expect(toast_card).to_have_count(0)

                page.evaluate("""() => {
                    const dialog = document.createElement('dialog');
                    dialog.id = 'notice-test-dialog';
                    dialog.innerHTML = '<form><label>Referencia <input name="reference" required></label>' +
                        '<label>Detalle <input name="detail" required></label><button>Guardar</button></form>';
                    document.body.append(dialog);
                    dialog.showModal();
                }""")
                modal = page.locator('#notice-test-dialog')
                modal.get_by_role('button', name='Guardar').click()
                summary = modal.get_by_role('region', name='Errores de validación')
                expect(summary.get_by_role('button')).to_have_count(1)
                first = modal.get_by_role('textbox', name='Referencia')
                expect(first).to_be_focused()
                summary.get_by_text('Ver los demás campos').click()
                expect(summary.get_by_role('button')).to_have_count(2)
                summary.get_by_role('button', name='Corregir Referencia').focus()
                page.keyboard.press('Enter')
                expect(first).to_be_focused()
                expect(summary).to_contain_text('2 campos pendientes')
                first.fill('Referencia ficticia')
                expect(summary).to_contain_text('1 campo pendiente')
                modal.get_by_role('textbox', name='Detalle').fill('Detalle ficticio')
                expect(summary).to_have_count(0)
                if width == 1366:
                    modal.evaluate('node => node.close()')
                    page.locator('#notify-toggle').click()
                    panel = page.locator('#ani-panel')
                    expect(panel).to_be_visible()
                    page.evaluate("toast('Aviso junto al panel', 'info')")
                    expect(toast_card).to_be_visible()
                    self.assertLessEqual(toast_card.bounding_box()['x'] + toast_card.bounding_box()['width'],
                                         panel.bounding_box()['x'])
                    page.locator('#notify-toggle').click()
                    toast_card.get_by_role('button', name='Cerrar aviso').click()
                    page.evaluate("location.hash = 'adi'")
                    state = page.locator('.ax-presence')
                    expect(state).to_have_text('Disponible')
                    page.evaluate("""() => {
                        window.noticeSpeech = 0;
                        window.speechSynthesis.speak = () => { window.noticeSpeech++; };
                        toast('Aviso emocional ficticio', 'warning');
                    }""")
                    expect(state).to_have_text('Preocupada')
                    self.assertEqual(page.evaluate('noticeSpeech'), 0)
                self.assertEqual(self.errors, [])

    def test_panel_never_covers_any_module(self):
        self.start()
        found = {}
        for width in (1280, 1366, 1440, 1920):
            page = self.page(width)
            page.locator('#notify-toggle').click()
            panel = page.locator('#ani-panel')
            expect(panel).to_be_visible()
            self.assertEqual(page.locator('.notify-backdrop').count(), 0)
            box = panel.bounding_box()
            self.assertTrue(320 <= box['width'] <= 360)
            self.assertAlmostEqual(box['x'] + box['width'], page.evaluate('document.documentElement.clientWidth'), delta=1)
            for module in MODULES:
                page.evaluate("name=>{location.hash=name}", module)
                page.wait_for_timeout(450)
                info = page.evaluate(OVERLAP)
                if info['bad'] or info['scroll'] > 0 or info['col'] > 1:
                    found['%d %s' % (width, module)] = info
                expect(panel).to_be_visible()
                if self.shots and module in ('home', 'orders', 'invoicing'):
                    page.screenshot(path=os.path.join(self.shots, f'{module}-{width}.png'))
            # El mismo módulo sin panel recupera todo el ancho.
            page.evaluate("location.hash='orders'")
            page.wait_for_timeout(300)
            narrow = page.evaluate("document.querySelector('#ani-col').getBoundingClientRect().width")
            page.locator('#notify-toggle').click()
            expect(panel).to_be_hidden()
            wide = page.evaluate("document.querySelector('#ani-col').getBoundingClientRect().width")
            self.assertAlmostEqual(wide - narrow, 340, delta=2)
            self.assertEqual(self.errors, [])
        self.assertEqual(found, {})

    def test_controls_preferences_groups_and_sync(self):
        self.start()
        page = self.page(1366)
        panel = page.locator('#ani-panel')
        # Notification Center 6.0: la barra en vivo sustituye al resumen «Tienes N notificaciones» (sin duplicar) y está en el flujo,
        # justo debajo de la cabecera: empuja el contenido, no lo tapa.
        live = page.locator('.ncx-live')
        expect(live).to_be_visible()
        expect(page.locator('.ani-strip')).to_be_hidden()
        s = live.bounding_box()
        head = page.locator('.premium-header').bounding_box()
        self.assertAlmostEqual(s['y'], head['y'] + head['height'], delta=1)
        page.locator('#notify-toggle').click()
        expect(panel).to_be_visible()
        # El panel se sincroniza con el servidor en su ciclo de consulta (30 s); con el equipo cargado el servidor puede
        # tener avisos nuevos que el panel aún no consultó. Se espera la sincronización real, sin rebajar la comprobación.
        pills = panel.locator('.ani-pills')
        deadline = time.monotonic() + 45
        while True:
            server = self.request('/api/notifications', cookie=self.cookie)['body']
            text = pills.inner_text()
            if ('%d sin leer' % server['unread']) in text and ('%d en total' % server['total']) in text:
                break
            self.assertLess(time.monotonic(), deadline, 'el panel no se sincronizó con el servidor: %r frente a %r' % (text, server['unread']))
            page.wait_for_timeout(1000)
        expect(pills).to_contain_text('%d sin leer' % server['unread'])
        expect(pills).to_contain_text('%d en total' % server['total'])
        expect(page.locator('#notify-badge')).to_have_text(str(server['unread']) if server['unread'] < 100 else '99+')
        # El contenido sigue utilizable y el panel no atrapa el foco ni se cierra al trabajar.
        page.evaluate("location.hash='orders'")
        page.locator('#main').click(position={'x': 5, 'y': 5})
        expect(panel).to_be_visible()
        # Sin HTML inyectado.
        self.assertEqual(panel.locator('img').count(), 0)
        # Categorías reales, sin vacías; se pliegan.
        groups = panel.locator('.ani-ghead')
        self.assertGreater(groups.count(), 0)
        for n in range(groups.count()):
            self.assertGreater(panel.locator('.ani-group').nth(n).locator('.ani-card').count(), 0)
        first = groups.first
        label = first.get_attribute('data-cat')
        first.click()
        expect(panel.locator(f'.ani-ghead[data-cat={label}]')).to_have_attribute('aria-expanded', 'false')
        panel.locator(f'.ani-ghead[data-cat={label}]').click()
        # Leer no resuelve: la alerta sigue en el panel.
        alert = panel.locator('.ani-card', has_text='entrega vencida')
        expect(alert).to_contain_text('Pendiente')
        panel.get_by_role('button', name='Marcar todas como leídas').click()
        expect(panel.locator('.ani-pills')).to_contain_text('0 sin leer')
        expect(page.locator('#notify-badge')).to_be_hidden()
        expect(panel.locator('.ani-card', has_text='entrega vencida')).to_be_visible()
        # Fijar, sonido, contraer y configuración; se conservan al volver a entrar (también desde el servidor).
        panel.get_by_role('button', name='Fijar el panel').click()
        panel.get_by_role('button', name='Configuración de notificaciones').click()
        panel.get_by_label('Modo silencioso').check()
        page.keyboard.press('Escape')
        expect(page.locator('#ani-settings')).to_be_hidden()
        expect(panel).to_be_visible()
        panel.get_by_role('button', name='Contraer el panel').click()
        self.assertAlmostEqual(panel.bounding_box()['width'], 52, delta=1)
        self.assertEqual(page.evaluate(OVERLAP)['bad'], [])
        page.wait_for_timeout(1100)
        page.evaluate('localStorage.clear()')
        page.reload()
        expect(panel).to_be_visible()
        expect(panel).to_have_attribute('data-collapsed', 'true')
        panel.locator('.ani-rail').click()
        expect(panel.get_by_role('button', name='Dejar de fijar el panel')).to_be_visible()
        expect(panel.get_by_role('button', name='Modo silencioso activo')).to_be_disabled()
        # Con el panel fijo, abrir un aviso navega y el panel permanece.
        panel.locator('.ani-card', has_text='entrega vencida').click()
        page.wait_for_function("()=>location.hash.startsWith('#deliveries')")
        expect(panel).to_be_visible()
        # Ventanas de órdenes, citas y presupuestos: el panel no las tapa.
        page.evaluate("id=>{location.hash='orders?id='+id}", self.orders[1])
        page.locator('.workspace-header').wait_for()
        for opener in ("openAgendaBooking(()=>{})", "openQuoteEditor({id:%d,code:'X',client:'Cliente ficticio'})" % self.orders[1]):
            page.evaluate('()=>{%s}' % opener)
            dialog = page.locator('dialog[open]').last
            expect(dialog).to_be_visible()
            page.wait_for_timeout(500)
            on_top = dialog.evaluate("d=>{const b=d.getBoundingClientRect();return [[b.left+8,b.top+8],[b.right-8,b.top+8],[b.right-8,b.bottom-8],[b.left+b.width/2,b.top+b.height/2]].every(([x,y])=>{const n=document.elementFromPoint(x,y);return n&&(d===n||d.contains(n));})&&b.right<=innerWidth+1&&b.left>=-1;}")
            self.assertTrue(on_top, opener)
            self.assertLessEqual(dialog.evaluate('d=>d.scrollWidth-d.clientWidth'), 1)
            page.evaluate("document.querySelectorAll('dialog[open]').forEach(d=>{d.beforeClose=null;d.close();})")
        self.assertEqual(self.errors, [])

    def test_small_screens_use_an_independent_view(self):
        self.start()
        for width, height in ((1024, 768), (768, 1024), (390, 844), (320, 640)):
            with self.subTest(width=width):
                page = self.page(width, height)
                page.locator('#notify-toggle').click()
                page.wait_for_function("()=>location.hash.startsWith('#notices')")
                expect(page.locator('#ani-panel')).to_be_hidden()
                expect(page.locator('.activity-row').first).to_be_visible()
                expect(page.locator('.pc3-kpis')).to_be_hidden()   # la lista se ve directamente, sin los indicadores delante
                expect(page.locator('.ani-strip')).to_be_hidden()
                self.assertLessEqual(page.evaluate('document.documentElement.scrollWidth-document.documentElement.clientWidth'), 0)
                if self.shots:
                    page.screenshot(path=os.path.join(self.shots, f'historial-{width}.png'))
                self.assertEqual(self.errors, [])

    def test_history_filters_and_pagination(self):
        self.start()
        with app.connect() as c:
            for n in range(45):
                c.execute('INSERT INTO notification_alerts(base,audience,category,priority,title,detail,first_seen,last_seen,resolved_at) VALUES (?,?,?,?,?,?,?,?,?)',
                          ('demo%d' % n, 'administrador', 'licenses', 'alta', 'Alerta ficticia resuelta %02d' % n, '', '2026-11-20T10:00:00-05:00', '2026-11-20T10:00:00-05:00', app.reception_now().isoformat()))
            c.commit()
        page = self.page(1366)
        page.evaluate("location.hash='notices?vista=notificaciones'")
        page.get_by_role('button', name=re.compile('^Resueltas')).click()
        expect(page.locator('.activity-row')).to_have_count(20)
        expect(page.locator('.ani-pager')).to_contain_text('Página 1 de 3')
        page.locator('.ani-pager').get_by_role('button', name='Siguiente').click()
        expect(page.locator('.ani-pager')).to_contain_text('Página 2 de 3')
        page.get_by_label('Buscar en las notificaciones').fill('resuelta 07')
        expect(page.locator('.activity-row')).to_have_count(1)
        page.get_by_label('Buscar en las notificaciones').fill('')
        page.get_by_label('Categoría').select_option('quotes')
        expect(page.locator('.activity-row')).to_have_count(0)
        page.get_by_label('Categoría').select_option('licenses')
        page.get_by_label('Prioridad', exact=True).select_option('baja')
        expect(page.locator('.activity-row')).to_have_count(0)
        page.get_by_label('Prioridad', exact=True).select_option('')
        page.get_by_label('Hasta la fecha').fill('2020-01-01')
        expect(page.locator('.activity-row')).to_have_count(0)
        page.get_by_label('Hasta la fecha').fill('')
        page.get_by_label('Categoría').select_option('')
        page.get_by_role('button', name=re.compile('^Activas')).click()
        expect(page.locator('.activity-row', has_text='entrega vencida')).to_be_visible()
        if self.shots:
            page.screenshot(path=os.path.join(self.shots, 'historial-1366.png'))
        self.assertEqual(self.errors, [])

    def test_sound_rules(self):
        self.start()
        page = self.page(1366, reduced_motion='reduce')
        page.evaluate("()=>{window.tones=0;const real=OscillatorNode.prototype.start;OscillatorNode.prototype.start=function(...a){window.tones++;return real.apply(this,a);};}")
        page.locator('#notify-toggle').click()
        panel = page.locator('#ani-panel')
        self.assertEqual(page.evaluate('tones'), 0)   # abrir o recargar no reproduce avisos antiguos
        refresh = lambda: (page.evaluate("document.dispatchEvent(new CustomEvent('notices:changed'))"), page.wait_for_timeout(4000))
        new = lambda text: self.note(text)
        new('novedad uno')
        refresh()
        first = page.evaluate('tones')
        self.assertGreater(first, 0)
        refresh()
        self.assertEqual(page.evaluate('tones'), first)   # el mismo aviso no suena otra vez
        page.evaluate("localStorage.setItem('ordenes-pro:avisos:ultimo-sonido','0')")
        panel.get_by_role('button', name='Silenciar sonido').click()
        before = page.evaluate('tones')
        new('novedad dos')
        refresh()
        self.assertEqual(page.evaluate('tones'), before)
        self.assertEqual(panel.evaluate("n=>getComputedStyle(n.firstElementChild).animationName"), 'none')
        self.assertEqual(self.errors, [])

    def note(self, text):
        with app.connect() as c:
            c.execute("INSERT INTO order_history(order_id,actor_id,event,status_label,comment,occurred_at) VALUES (?,NULL,'follow_up','x',?,?)", (self.orders[0], text, app.reception_now().isoformat()))
            c.commit()


if __name__ == '__main__':
    unittest.main()
