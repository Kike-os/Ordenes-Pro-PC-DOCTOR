"""ADI Assistant Premium 8.0 · fase 3: categorías (7 + «Más»), modo automático por módulo, sugerencias con datos reales y memoria
de la lista mostrada («abre la segunda»). Base temporal y datos ficticios; ADI no envía mensajes ni modifica registros."""
import re
from http.server import ThreadingHTTPServer
from pathlib import Path
from threading import Thread
import unittest

import adi_cards
import adi_modes
import app
import test_adi_cards_80
try:
    from playwright.sync_api import sync_playwright, expect
except ImportError:
    sync_playwright = None

JS = (Path(app.__file__).parent / 'static/adi-widget.js').read_text(encoding='utf-8')
GENERIC = 'Puedo responder con datos reales del sistema sobre'


class ReferenceTests(unittest.TestCase):
    def test_reference_parsing(self):
        cases = {'abre la segunda': (2, 'open'), '¿Y la tercera?': (3, 'detail'), 'seguimiento de la primera': (1, 'history'),
                 'la última': (-1, 'detail'), 'abre el cliente de la cuarta': (4, 'client'), 'prepara el mensaje para la segunda': (2, 'whatsapp'),
                 'número 3': (3, 'detail'), 'abre la orden 2': (2, 'open'), 'Abre la segunda orden de la lista.': (2, 'open')}
        for text, expected in cases.items():
            self.assertEqual(adi_cards.reference(text), expected, text)
        for text in ('¿cuál es la segunda causa de falla?', '2', 'abre la 2', 'dame el resumen', 'la segunda batería falla'):
            self.assertIsNone(adi_cards.reference(text), text)

    def test_context_ids_are_validated(self):
        self.assertEqual(adi_cards.context_orders({'orders': [3, '4', 'x', -1, True, None, 5.5, '7a']}), [3, 4])
        self.assertEqual(adi_cards.context_orders({'orders': list(range(1, 90))})[-1], 50)
        self.assertEqual(adi_cards.context_orders('nada'), [])
        self.assertEqual(adi_cards.context_orders('12,5,x,7'), [12, 5, 7])
        self.assertEqual(adi_cards.context_orders('1,' * 400), [])

    def test_modes_and_categories(self):
        self.assertEqual(adi_modes.ORDER, tuple(adi_modes.MODES))
        self.assertEqual(adi_modes.normalize('finance'), 'finance')
        self.assertEqual(adi_modes.normalize('management'), 'management')
        self.assertEqual(adi_modes.normalize('otra'), 'personal')
        labels = re.findall(r"\['(\w+)','([^']+)','ADI", JS[JS.index('const CENTER_MODES'):JS.index('const MODE_SUGGESTIONS')])
        self.assertEqual([k for k, _ in labels], list(adi_modes.ORDER))
        self.assertEqual([v for _, v in labels], ['Personal', 'Gerencia', 'Técnico', 'Clientes', 'Finanzas', 'Educación', 'Negocios'])


def suggestions():
    block = JS[JS.index('const MODE_SUGGESTIONS'):JS.index('const MODULE_MODES')]
    out = {}
    for key, body in re.findall(r"(\w+):\[(\[.*?\])\]", block):
        out[key] = re.findall(r"\['[^']+','([^']+)'\]", body)
    return out


class ContextServer(test_adi_cards_80.CardsServer):
    test_alert_card_has_real_order_data = test_query_cards_are_enriched_and_admin_only = None

    def ask(self, cookie, csrf, message, **extra):
        r = self.request('/api/adi/admin', {'message': message, **extra}, cookie=cookie, csrf=csrf)
        self.assertEqual(r['status'], 200, r)
        return r['body']

    def test_reference_resolves_against_shown_list(self):
        cookie, csrf, ids = self.seed()
        shown = [ids[2], ids[0], ids[4]]
        out = self.ask(cookie, csrf, 'abre la segunda', shown=','.join(map(str, shown)))
        self.assertEqual(out['navigate'], '#orders?id=%d' % ids[0])
        self.assertIn('María Ficticia Uno', out['answer'])
        self.assertEqual(out['source'], 'contexto')
        self.assertEqual(out['steps'], ['Usando la lista mostrada'])
        self.assertEqual(out['cards'][0]['items'][0]['order']['id'], ids[0])
        conv = str(out['conversation']['id'])
        out = self.ask(cookie, csrf, '¿y la última?', conversation_id=conv, shown=','.join(map(str, shown)))
        self.assertEqual(out['navigate'], '')
        self.assertIn('Rosa Ficticia Cinco', out['answer'])
        out = self.ask(cookie, csrf, 'seguimiento de la primera', conversation_id=conv, shown=','.join(map(str, shown)))
        self.assertEqual(out['navigate'], '#orders?id=%d&section=history' % ids[2])
        out = self.ask(cookie, csrf, 'prepara el mensaje para la tercera', conversation_id=conv, shown=','.join(map(str, shown)))
        self.assertTrue(out['draft'])
        self.assertIn('ADI no envía mensajes', out['answer'])
        out = self.ask(cookie, csrf, 'abre la quinta', conversation_id=conv, shown=','.join(map(str, shown)))
        self.assertIn('Solo hay 3 órdenes', out['answer'])
        self.assertEqual(out['navigate'], '')
        out = self.ask(cookie, csrf, 'abre la segunda', shown='x,-3')
        self.assertIn('No tengo una lista de órdenes', out['answer'])
        out = self.ask(cookie, csrf, 'abre la primera', shown='999999')
        self.assertIn('ya no está disponible', out['answer'])
        # La referencia queda en el historial de la conversación, como cualquier consulta.
        r = self.request('/api/adi/conversations/%s' % conv, cookie=cookie)
        self.assertEqual(r['status'], 200, r)
        texts = [m['content'] for m in r['body']['messages']]
        self.assertIn('abre la segunda', texts)

    def test_every_suggestion_answers_with_data(self):
        cookie, csrf, _ = self.seed()
        found = suggestions()
        self.assertEqual(set(found), set(adi_modes.ORDER))
        for mode, questions in found.items():
            self.assertGreaterEqual(len(questions), 3, mode)
            for q in questions:
                with self.subTest(mode=mode, q=q):
                    out = self.ask(cookie, csrf, q, mode=mode)
                    self.assertNotIn(GENERIC, out['answer'])
                    self.assertNotIn('No encontré una referencia técnica', out['answer'])
                    self.assertNotRegex(out['answer'], r'\((?:s|es)\)')

    def test_cartera_answer_uses_real_balances(self):
        cookie, csrf, ids = self.seed()
        out = self.ask(cookie, csrf, '¿Cuánto hay por cobrar en cartera?', mode='finance')
        self.assertTrue(out['answer'].startswith(('Saldo por cobrar:', 'No hay saldos pendientes')), out['answer'])
        self.assertIn({'label': 'Abrir cartera', 'href': '#invoicing?tab=cartera'} if out['answer'].startswith('Saldo') else {'label': 'Cartera', 'href': '#invoicing?tab=cartera'}, out['links'])


@unittest.skipUnless(sync_playwright, 'Playwright no está instalado')
class ContextBrowser(ContextServer):
    test_reference_resolves_against_shown_list = test_every_suggestion_answers_with_data = test_cartera_answer_uses_real_balances = None
    test_cards_in_widget = None

    def test_categories_auto_mode_and_reference(self):
        cookie, csrf, ids = self.seed()
        server = ThreadingHTTPServer(('127.0.0.1', 0), app.Handler)
        Thread(target=server.serve_forever, daemon=True).start()
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)
        base = 'http://127.0.0.1:%s' % server.server_port
        old = app.os.environ.get('APP_URL')
        app.os.environ['APP_URL'] = base      # origen permitido de la prueba (servidor temporal)
        self.addCleanup(lambda: app.os.environ.__setitem__('APP_URL', old) if old is not None else app.os.environ.pop('APP_URL', None))
        with sync_playwright() as playwright:
            if not Path(playwright.chromium.executable_path).is_file():
                self.skipTest('Chromium no está instalado')
            browser = playwright.chromium.launch()
            for width, height in ((1366, 768), (390, 844), (320, 640)):
                with self.subTest(width=width):
                    context = browser.new_context(viewport={'width': width, 'height': height}, reduced_motion='reduce')
                    name, value = cookie.split('=', 1)
                    context.add_cookies([{'name': name, 'value': value, 'url': base}])
                    context.grant_permissions(['clipboard-read', 'clipboard-write'], origin=base)
                    page = context.new_page()
                    errors = []
                    page.on('pageerror', lambda e: errors.append(str(e)))
                    page.goto(base + '/#home')
                    expect(page.locator('#adi-widget')).to_have_class(re.compile(r'adi-center'))
                    page.locator('#adi-toggle').click()
                    panel = page.locator('#adi-panel')
                    expect(panel.locator('.adi-card-rich')).to_be_visible(timeout=15000)
                    radios = panel.locator('.adi-mode-radios .adi-mode')
                    expect(radios).to_have_count(7)
                    visible = radios.locator('visible=true').count()
                    more = panel.locator('.adi-mode-more')
                    expect(more).to_be_visible()
                    # Una sola fila, sin desbordar el panel.
                    box, bar = panel.bounding_box(), panel.locator('.adi-modes').bounding_box()
                    self.assertLessEqual(bar['height'], 48)
                    self.assertLessEqual(more.bounding_box()['x'] + more.bounding_box()['width'], box['x'] + box['width'] + 1)
                    self.assertGreaterEqual(visible, 2 if width <= 320 else 3)
                    more.click()
                    pop = panel.locator('.adi-mode-pop')
                    expect(pop).to_be_visible()
                    expect(pop.locator('.adi-mode-pop-item[role=menuitemradio]')).to_have_count(7 - visible)
                    if SHOTS and width == 390:
                        page.screenshot(path=str(Path(SHOTS) / 'categorias-mas-390.png'))
                    # Modo automático: en Inicio → Gerencia; en Facturación → Finanzas (con sus sugerencias).
                    pop.locator('.adi-mode-auto').click()
                    expect(pop.locator('.adi-mode-auto')).to_have_attribute('aria-checked', 'true')
                    expect(pop.locator('.adi-mode-auto')).to_contain_text('Ahora: Gerencia (Inicio)')
                    page.keyboard.press('Escape')
                    expect(pop).to_be_hidden()
                    expect(more).to_have_text('Auto')
                    page.evaluate("()=>{location.hash='#invoicing'}")
                    expect(panel.locator('.adi-mode[aria-checked=true]')).to_have_text('Finanzas')
                    expect(page.locator('#adi-widget')).to_have_attribute('data-adi-mode', 'finance')
                    expect(page.locator('#adi-quick button').first).to_have_text('Por cobrar')
                    # Elegir una categoría a mano desactiva el modo automático.
                    panel.locator('.adi-mode-radios .adi-mode[data-mode=personal]').click()
                    expect(more).to_have_text('Más')
                    expect(page.locator('#adi-widget')).to_have_attribute('data-adi-mode', 'personal')
                    stored = page.evaluate("()=>JSON.parse(localStorage.getItem('ordenes-pro:adi-chat')).auto")
                    self.assertFalse(stored)
                    # Memoria: «abre la segunda» abre la segunda orden visible de la última lista.
                    tiles = panel.locator('.adi-card-rich').first.locator('.adi-order:visible')
                    second = int(tiles.nth(1).get_attribute('data-id'))
                    page.locator('#adi-input').fill('abre la segunda')
                    page.keyboard.press('Enter')
                    expect(page).to_have_url(re.compile(r'#orders\?id=%d$' % second), timeout=15000)
                    if width > 640:
                        expect(panel.locator('#adi-messages')).to_contain_text('Abriendo la segunda orden de la lista')
                        page.locator('#adi-input').fill('prepara el mensaje para la primera')
                        page.keyboard.press('Enter')
                        expect(panel.locator('.adi-card-rich[data-kind=selection] .adi-wa-draft textarea').last).to_be_visible(timeout=15000)
                        if SHOTS:
                            page.screenshot(path=str(Path(SHOTS) / 'contexto-1366.png'))
                    self.assertEqual(errors, [])
                    context.close()
            browser.close()


SHOTS = test_adi_cards_80.SHOTS

if __name__ == '__main__':
    unittest.main()
