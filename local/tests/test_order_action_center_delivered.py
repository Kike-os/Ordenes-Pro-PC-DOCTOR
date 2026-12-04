"""Centro de acciones con una orden ENTREGADA (más acciones: entrega, ticket de entrega, reingreso): ningún botón se corta ni se encima
en anchos de escritorio (regresión de v1.24.0). Chromium, base temporal y datos ficticios."""
from http.server import ThreadingHTTPServer
import os
from threading import Thread
import unittest
from uuid import uuid4

import app
import test_app

try:
    from playwright.sync_api import sync_playwright
except ImportError:
    sync_playwright = None

MEASURE = """(nav)=>{const n=nav.getBoundingClientRect();
 const cut=[...nav.querySelectorAll('.action-center-control,.action-center-trigger')].filter(b=>b.offsetParent).filter(b=>{const r=b.getBoundingClientRect();
   return b.scrollWidth>b.clientWidth+1||r.right>n.right-1||r.left<n.left+1}).map(b=>b.textContent.trim());
 const g=[...nav.querySelectorAll('.action-center-group')].map(x=>x.getBoundingClientRect());let over=0;
 for(let i=0;i<g.length;i++)for(let j=i+1;j<g.length;j++)if(g[i].left<g[j].right-1&&g[j].left<g[i].right-1&&g[i].top<g[j].bottom-1&&g[j].top<g[i].bottom-1)over++;
 return {cut,over,scroll:nav.scrollWidth-nav.clientWidth};}"""


@unittest.skipUnless(sync_playwright, 'Playwright no está instalado')
class DeliveredActionCenterTests(unittest.TestCase):
    setUpClass = classmethod(test_app.SecurityTests.setUpClass.__func__)
    setUp, tearDown, request, login, order_data = (test_app.SecurityTests.setUp, test_app.SecurityTests.tearDown, test_app.SecurityTests.request,
                                                   test_app.SecurityTests.login, test_app.SecurityTests.order_data)

    def test_orden_entregada_sin_botones_cortados(self):
        cookie, csrf = self.login()
        oid = self.request('/api/orders', self.order_data({'request_key': str(uuid4())}), cookie=cookie, csrf=csrf)['body']['id']
        with app.connect() as c:
            c.execute("UPDATE orders SET status='entregado' WHERE id=?", (oid,))
            c.commit()
        server = ThreadingHTTPServer(('127.0.0.1', 0), app.Handler)
        Thread(target=server.serve_forever, daemon=True).start()
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)
        base = 'http://127.0.0.1:%d' % server.server_port
        os.environ['APP_URL'] = base
        browser = self.enterContext(sync_playwright()).chromium.launch()
        self.addCleanup(browser.close)
        context = browser.new_context(viewport={'width': 1920, 'height': 1000})
        self.addCleanup(context.close)
        name, value = cookie.split('=', 1)
        context.add_cookies([{'name': name, 'value': value, 'url': base}])
        page = context.new_page()
        errors = []
        page.on('pageerror', lambda e: errors.append(str(e)))
        page.goto(base + '/#orders?id=%d' % oid)
        page.wait_for_selector('.action-center', timeout=30000)
        self.assertTrue(page.get_by_role('button', name='Reingresar equipo').count() or page.locator('.action-center', has_text='Reingresar').count())
        for width in (1920, 1600, 1440, 1366, 1280, 1100):
            page.set_viewport_size({'width': width, 'height': 1000})
            page.wait_for_timeout(200)
            found = page.locator('.action-center').evaluate(MEASURE)
            self.assertEqual((found['cut'], found['over'], found['scroll']), ([], 0, 0), '%d px: %s' % (width, found))
        self.assertEqual(errors, [])


if __name__ == '__main__':
    unittest.main()
