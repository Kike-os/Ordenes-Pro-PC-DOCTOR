"""Enlace del presupuesto con el número de orden visible (v1.24.1): /presupuesto/<orden>/<identificador>. La seguridad sigue en el
identificador; si no corresponde a esa orden no abre nada. Los enlaces anteriores siguen funcionando. Base temporal, datos ficticios."""
import unittest

import app
import smart_links
import test_quote_premium


class QuoteDescriptiveLinkTests(unittest.TestCase):
    Base = test_quote_premium.QuotePremiumTests  # solo sus ayudantes: sus pruebas no se repiten aquí
    setUpClass = classmethod(Base.Base.setUpClass.__func__)
    setUp, tearDown, request, login, order_data, form, build = Base.setUp, Base.tearDown, Base.request, Base.login, Base.order_data, Base.form, Base.build

    def test_enlace_con_numero_de_orden_y_comprobacion(self):
        legacy, quote, order, post, catalog = self.build([('Mantenimiento ficticio', 'servicio', '25.00', True, 1)], key='9101')
        token = legacy.rsplit('/', 1)[1]
        with app.connect() as c:
            code = c.execute('SELECT code FROM orders WHERE id=?', (order['id'],)).fetchone()[0]
        link = smart_links.quote_url(token, code)
        self.assertTrue(link.endswith('/presupuesto/%s/%s' % (code, token)))
        nice = '/presupuesto/%s/%s' % (code, token)
        page = self.request(nice)
        self.assertEqual(page['status'], 200)
        self.assertIn(code, page['body'] if isinstance(page['body'], str) else page['body'].decode())
        # Servidor real: la página que recibe el cliente conserva el número de orden en sus formularios y botones.
        from http.server import ThreadingHTTPServer
        from threading import Thread
        from urllib.request import urlopen
        server = ThreadingHTTPServer(('127.0.0.1', 0), app.Handler)
        Thread(target=server.serve_forever, daemon=True).start()
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)
        html = urlopen('http://127.0.0.1:%d%s' % (server.server_port, nice)).read().decode()
        self.assertIn('action="/presupuesto/%s/%s"' % (code, token), html)
        self.assertNotIn('action="/presupuesto/%s"' % token, html)
        self.assertEqual(self.request(legacy)['status'], 200)                    # el enlace anterior sigue funcionando
        # Otro número de orden con el mismo identificador: no abre nada (misma respuesta que un enlace inexistente).
        other = self.request('/presupuesto/PCD-20200101-9999/%s' % token)
        self.assertEqual(other['status'], 404)
        legacy_pay = self.request(legacy + '/pago')['status']                    # la página de pago responde igual por ambas direcciones
        self.assertEqual(self.request('/presupuesto/%s/%s/pago' % (code, token))['status'], legacy_pay)
        self.assertEqual(self.request('/presupuesto/PCD-20200101-9999/%s/pago' % token)['status'], 404)


if __name__ == '__main__':
    unittest.main()
