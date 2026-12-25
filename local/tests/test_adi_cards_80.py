"""ADI Assistant Premium 8.0 · fase 2: tarjetas inteligentes de órdenes con datos reales, prioridades, resumen, acciones,
búsqueda, filtro, orden, «ver más» y mensaje de WhatsApp solo preparado. Base temporal y datos ficticios."""
import os
import re
from datetime import timedelta
from http.server import ThreadingHTTPServer
from pathlib import Path
from threading import Thread
import unittest

import adi_cards
import app
import appointments
import test_app
try:
    from playwright.sync_api import sync_playwright, expect
except ImportError:
    sync_playwright = None

SHOTS = os.environ.get('ADI80_SHOTS')
SEED = [  # (marca, modelo, estado, días de atraso o None, cliente, identificación)
    ('HP', 'Pavilion 14-dv0503la', 'esperando_repuesto', 6, 'María Ficticia Uno', '0100000025'),
    ('Dell', 'Inspiron 3520', 'reparacion', 2, 'Pedro Ficticio Dos', '0100000033'),
    ('Lenovo', 'IdeaPad 3', 'diagnostico', 11, 'Ana Ficticia Tres', '0100000041'),
    ('Asus', 'VivoBook 15', 'presupuesto', 1, 'Luis Ficticio Cuatro', '0100000058'),
    ('Acer', 'Aspire 5', 'reparacion', 4, 'Rosa Ficticia Cinco', '0100000066'),
    ('Apple', 'MacBook Air', 'listo', None, 'Jorge Ficticio Seis', '0100000074'),
]


class PriorityTests(unittest.TestCase):
    def test_rules(self):
        self.assertEqual(adi_cards.priority('reparacion', 3), 'red')
        self.assertEqual(adi_cards.priority('reparacion', 0, 'alta'), 'red')
        self.assertEqual(adi_cards.priority('esperando_repuesto', 0), 'yellow')
        self.assertEqual(adi_cards.priority('listo', 0), 'green')
        self.assertEqual(adi_cards.priority('entregado', 9), 'gray')
        self.assertEqual(adi_cards.priority('reparacion', 0), 'blue')

    def test_summary_only_real_counts(self):
        chips = adi_cards.alert_summary({'entregas_vencidas': 1, 'citas_por_confirmar': 13, 'sin_movimiento': 0, 'ordenes_activas_sin_fecha_de_entrega': 1})
        self.assertEqual([(c['count'], c['label']) for c in chips], [(1, 'atrasada'), (13, 'citas por confirmar'), (1, 'sin fecha')])


class CardsServer(unittest.TestCase):
    setUpClass = classmethod(test_app.SecurityTests.setUpClass.__func__)
    setUp, tearDown = test_app.SecurityTests.setUp, test_app.SecurityTests.tearDown
    request, login = test_app.SecurityTests.request, test_app.SecurityTests.login
    order_data = test_app.SecurityTests.order_data

    def seed(self):
        cookie, csrf = self.login()
        today = appointments.now().date()
        ids = []
        for n, (brand, model, status, late, client, ident) in enumerate(SEED):
            data = self.order_data({'brand': brand, 'model': model, 'problem': 'Falla ficticia %d' % n, 'client': client, 'identification': ident,
                                    'request_key': 'adi-cards-80-order-%03d' % n})
            r = self.request('/api/orders', data, cookie=cookie, csrf=csrf)
            self.assertEqual(r['status'], 201, r)
            ids.append(r['body']['id'])
            with app.connect() as c:
                due = (today - timedelta(days=late)).isoformat() if late else ''
                c.execute('UPDATE orders SET status=?,estimated_delivery=? WHERE id=?', (status, due, ids[-1]))
                if n == 0:
                    c.execute("UPDATE orders SET assigned_to=(SELECT id FROM users ORDER BY id LIMIT 1) WHERE id=?", (ids[-1],))
                c.commit()
        return cookie, csrf, ids

    def test_alert_card_has_real_order_data(self):
        cookie, csrf, ids = self.seed()
        r = self.request('/api/adi/admin/alerts', cookie=cookie)
        self.assertEqual(r['status'], 200, r)
        card = r['body']['card']
        self.assertEqual(card['title'], 'Órdenes que requieren atención')
        self.assertIn({'count': 5, 'label': 'atrasadas', 'tone': 'red'}, card['summary'])
        orders = [item['order'] for item in card['items'] if 'order' in item]
        self.assertEqual(len({o['id'] for o in orders}), 5)
        first = next(o for o in orders if o['id'] == ids[2])
        self.assertEqual(first['late'], 11)
        self.assertEqual(first['priority'], 'red')
        self.assertEqual(first['client'], 'Ana Ficticia Tres')
        self.assertEqual(first['device'], 'Lenovo IdeaPad 3')
        self.assertRegex(first['due'], r'^\d{2}/\d{2}/\d{4}$')
        luis = next(o for o in orders if o['id'] == ids[3])            # dos avisos de la misma orden → una sola tarjeta con ambos motivos
        self.assertIn('Entrega vencida', luis['reason'])
        self.assertIn('sin presupuesto enviado', luis['reason'])
        self.assertEqual(card['orders'], 5)
        hp = next(o for o in orders if o['id'] == ids[0])
        self.assertTrue(hp['technician'])
        labels = [a['label'] for a in first['actions']]
        self.assertEqual(labels[:3], ['Abrir orden', 'Seguimiento', 'Cliente'])
        self.assertIn('WhatsApp', labels)
        self.assertEqual(first['actions'][0]['href'], '#orders?id=%d' % ids[2])
        wa = next(a for a in first['actions'] if a.get('action') == 'whatsapp')
        self.assertIn(first['code'], wa['text'])
        self.assertNotIn('0991234567', wa['text'])       # el texto no expone el teléfono
        # Las rutas de las acciones existen en la interfaz.
        js = (Path(app.__file__).parent / 'static/app.js').read_text(encoding='utf-8')
        self.assertIn("params.get('section')==='history'", js)
        self.assertIn("name==='clients'&&params.get('id')", js)

    def test_query_cards_are_enriched_and_admin_only(self):
        cookie, csrf, ids = self.seed()
        r = self.request('/api/adi/admin', {'message': '¿Qué órdenes están en proceso?'}, cookie=cookie, csrf=csrf)
        self.assertEqual(r['status'], 200, r)
        self.assertNotRegex(r['body']['answer'], r'\((?:s|es)\)')
        card = r['body']['cards'][0]
        self.assertTrue(all('order' in item for item in card['items']))
        self.assertEqual({item['order']['status_code'] for item in card['items']}, {'reparacion'})
        r = self.request('/api/adi/admin/alerts')
        self.assertIn(r['status'], (401, 403))


@unittest.skipUnless(sync_playwright, 'Playwright no está instalado')
class CardsBrowser(CardsServer):
    test_alert_card_has_real_order_data = test_query_cards_are_enriched_and_admin_only = None

    def test_cards_in_widget(self):
        cookie, csrf, ids = self.seed()
        server = ThreadingHTTPServer(('127.0.0.1', 0), app.Handler)
        Thread(target=server.serve_forever, daemon=True).start()
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)
        base = 'http://127.0.0.1:%s' % server.server_port
        with sync_playwright() as playwright:
            if not Path(playwright.chromium.executable_path).is_file():
                self.skipTest('Chromium no está instalado')
            browser = playwright.chromium.launch()
            for width, height in ((1366, 768), (390, 844), (320, 640)):
                with self.subTest(width=width):
                    context = browser.new_context(viewport={'width': width, 'height': height}, reduced_motion='reduce')
                    name, value = cookie.split('=', 1)
                    context.add_cookies([{'name': name, 'value': value, 'url': base}])
                    page = context.new_page()
                    errors = []
                    page.on('pageerror', lambda e: errors.append(str(e)))
                    page.goto(base + '/#orders')
                    expect(page.locator('#adi-widget')).to_have_class(re.compile(r'adi-center'))
                    page.locator('#adi-toggle').click()
                    panel = page.locator('#adi-panel')
                    card = panel.locator('.adi-card-rich')
                    expect(card).to_be_visible(timeout=15000)
                    expect(panel.locator('#adi-messages')).to_contain_text('Tienes 5 órdenes que requieren atención.')
                    expect(card.locator('.adi-chip').first).to_contain_text('5')
                    expect(card.locator('.adi-chip').first).to_contain_text('atrasadas')
                    tiles = card.locator('.adi-order:visible')
                    expect(tiles).to_have_count(4)
                    # Prioridad por atraso: la de 11 días primero; color, texto e icono.
                    expect(tiles.first.locator('.adi-order-code')).to_have_text(re.compile(r'.+'))
                    expect(tiles.first).to_contain_text('Ana Ficticia Tres')
                    expect(tiles.first.locator('.adi-order-badge')).to_have_text('Urgente')
                    expect(tiles.first).to_contain_text('11 días')
                    if SHOTS and width == 1366:
                        Path(SHOTS).mkdir(parents=True, exist_ok=True)
                        page.screenshot(path=str(Path(SHOTS) / 'tarjetas-1366.png'))
                    card.locator('.adi-card-more').click()
                    expect(card.locator('.adi-order:visible')).to_have_count(5)
                    card.locator('.adi-card-tools input').fill('pavilion')
                    expect(card.locator('.adi-order:visible')).to_have_count(1)
                    expect(card.locator('.adi-order:visible')).to_contain_text('María Ficticia Uno')
                    card.locator('.adi-card-tools input').fill('')
                    card.locator('.adi-card-tools select').nth(1).select_option('due')
                    expect(card.locator('.adi-order:visible').first).to_contain_text('Ana Ficticia Tres')
                    # Detalles: responsable y motivo; WhatsApp solo prepara el texto.
                    hp = card.locator('.adi-order', has_text='María Ficticia Uno')
                    hp.locator('.adi-order-more').click()
                    expect(hp.locator('.adi-order-details')).to_be_visible()
                    expect(hp.locator('.adi-order-details')).to_contain_text('Responsable')
                    hp.locator('.adi-order-act', has_text='WhatsApp').click()
                    expect(hp.locator('.adi-wa-draft textarea')).to_have_value(re.compile(r'PC-DOCTOR S\.A\..*orden'))
                    if SHOTS and width == 1366:
                        page.screenshot(path=str(Path(SHOTS) / 'tarjeta-detalle-1366.png'))
                    overflow = panel.evaluate("n=>{const w=n.getBoundingClientRect().right+1;return [...n.querySelectorAll('.adi-card-rich *')].filter(x=>x.getClientRects().length&&x.getBoundingClientRect().right>w).length}")
                    self.assertEqual(overflow, 0)
                    hp.locator('.adi-order-act', has_text='Abrir orden').click()
                    expect(page).to_have_url(re.compile(r'#orders\?id=%d$' % ids[0]))
                    self.assertEqual(errors, [])
                    context.close()
            browser.close()


if __name__ == '__main__':
    unittest.main()
