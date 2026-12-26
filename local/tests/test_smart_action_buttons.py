"""Smart Action Buttons 4.0: componente reutilizable, capa global del panel y botones del Resumen del presupuesto.
Chromium con base temporal y datos ficticios; no se envía ningún mensaje."""
from http.server import ThreadingHTTPServer
from pathlib import Path
from threading import Thread
from unittest.mock import patch
import unittest
import app
import test_app
import test_quotes
try:
    from playwright.sync_api import sync_playwright
except ImportError:
    sync_playwright = None


@unittest.skipUnless(sync_playwright, 'Playwright no está instalado')
class SmartActionButtons(unittest.TestCase):
    setUpClass = classmethod(test_app.SecurityTests.setUpClass.__func__)
    setUp, tearDown = test_app.SecurityTests.setUp, test_app.SecurityTests.tearDown
    request, login, order_data = test_app.SecurityTests.request, test_app.SecurityTests.login, test_app.SecurityTests.order_data

    def test_component_global_layer_and_budget_actions(self):
        cookie, csrf = self.login()
        post = lambda path, **body: self.request(path, body, cookie=cookie, csrf=csrf)
        order = self.request('/api/orders', self.order_data({'email': 'cliente@example.invalid', 'request_key': 'sab-test-request-0001'}), cookie=cookie, csrf=csrf)['body']
        quote = post('/api/orders/%d/quote' % order['id'])['body']['id']
        post('/api/quotes/%d' % quote, action='save', items=[{'description': 'Mantenimiento ficticio', 'category': 'servicio', 'quantity': 1, 'unit_cents': 3000, 'taxed': True}])
        with patch.object(app.mail_pro, 'configured', return_value=False):
            post('/api/quotes/%d' % quote, action='send')
        server = ThreadingHTTPServer(('127.0.0.1', 0), app.Handler)
        Thread(target=server.serve_forever, daemon=True).start()
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)
        base = f'http://127.0.0.1:{server.server_port}'
        name, value = cookie.split(';')[0].split('=', 1)
        with sync_playwright() as playwright:
            if not Path(playwright.chromium.executable_path).is_file():
                self.skipTest('Chromium no está instalado')
            browser = playwright.chromium.launch()
            for width in (390, 1366):
                with self.subTest(width=width):
                    context = browser.new_context(viewport={'width': width, 'height': 900})
                    context.add_cookies([{'name': name, 'value': value, 'url': base}])
                    page = context.new_page()
                    errors = []
                    page.on('pageerror', lambda e: errors.append(str(e)))
                    page.goto(base + '/#orders?id=%d' % order['id'])
                    group = page.locator('.equip-budget-actions.sab-group')
                    group.wait_for()
                    # Cuatro acciones con su tono, icono e información; mismas funciones y permisos.
                    tones = group.locator('.sab').evaluate_all('n=>n.map(b=>[b.querySelector(".sab-label").textContent,b.dataset.tone,!!b.dataset.tip,Math.round(b.getBoundingClientRect().height)])')
                    self.assertEqual([t[:2] for t in tones], [['Presupuesto', 'blue'], ['Historial', 'violet'], ['WhatsApp', 'whatsapp'], ['PDF', 'pdf']])
                    self.assertTrue(all(t[2] for t in tones))
                    self.assertTrue(all(44 <= t[3] <= 48 for t in tones), tones)
                    self.assertEqual(group.locator('.sab[data-tone=pdf]').get_attribute('href'), '/api/quotes/%d/pdf' % quote)
                    self.assertEqual(group.locator('.sab[data-tone=whatsapp] svg path').count(), 1)
                    # WhatsApp abre el compositor con la plantilla del presupuesto; no se registra ni envía ningún mensaje.
                    group.locator('.sab[data-tone=whatsapp]').click()
                    page.wait_for_function("()=>document.querySelector('select[name=template]')?.value==='presupuesto'")
                    self.assertEqual(page.evaluate("()=>document.querySelector('input[name=channel]:checked')?.value"), 'whatsapp')
                    with app.connect() as c:
                        self.assertEqual(c.execute('SELECT COUNT(*) FROM order_messages').fetchone()[0], 0)
                    page.keyboard.press('Escape')
                    # Capa global: tono semántico por acción y bloqueo de clics repetidos mientras la acción está en curso.
                    result = page.evaluate("""async()=>{const host=document.querySelector('main');const made={};
                      for(const t of ['Guardar cambios','Eliminar partida','Cancelar','Ver historial','Enviar por WhatsApp','Abrir equipo'])host.append(made[t]=button(t,()=>{},'secondary'));
                      let calls=0;let release;const slow=button('Registrar pago',()=>{calls++;return new Promise(r=>release=r);},'primary');host.append(slow);
                      await new Promise(r=>requestAnimationFrame(()=>requestAnimationFrame(r)));
                      slow.click();slow.click();slow.click();const busy=slow.getAttribute('aria-busy');release();await new Promise(r=>setTimeout(r,20));
                      const out={tones:Object.fromEntries(Object.entries(made).map(([k,b])=>[k,b.dataset.sab])),calls,busy,after:slow.getAttribute('aria-busy'),slow:slow.dataset.sab,
                        h:Math.round(made['Cancelar'].getBoundingClientRect().height)};for(const b of [...Object.values(made),slow])b.remove();return out;}""")
                    # Premium Soft 6.0: Guardar va en azul (crear/guardar) y Abrir/Ver en celeste (consultar).
                    self.assertEqual(result['tones'], {'Guardar cambios': 'blue', 'Eliminar partida': 'danger', 'Cancelar': 'neutral', 'Ver historial': 'violet', 'Enviar por WhatsApp': 'whatsapp', 'Abrir equipo': 'info'})
                    self.assertEqual((result['calls'], result['busy'], result['after'], result['slow']), (1, 'true', None, 'success'))
                    self.assertTrue(36 <= result['h'] <= 42, result)
                    self.assertEqual(page.evaluate('document.documentElement.scrollWidth-innerWidth'), 0)
                    self.assertEqual(errors, [])
                    context.close()
            # Las páginas públicas no reciben la capa del panel.
            page = browser.new_page()
            page.goto(base + '/login')
            page.wait_for_timeout(300)
            self.assertEqual(page.locator('[data-sab]').count(), 0)
            browser.close()


if __name__ == '__main__':
    unittest.main()
