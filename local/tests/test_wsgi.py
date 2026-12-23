import io
import json
import unittest
from wsgiref.util import setup_testing_defaults
from wsgiref.validate import validator

from unittest.mock import patch

import test_app
import app
# wsgi_app carga local/.env al importarse. En las pruebas no debe entrar ninguna credencial real (correo, IA…).
with patch.object(app,'load_env'):
    import wsgi_app


class WSGITests(unittest.TestCase):
    setUpClass = classmethod(test_app.SecurityTests.setUpClass.__func__)
    setUp = test_app.SecurityTests.setUp
    tearDown = test_app.SecurityTests.tearDown

    def call_wsgi(self, path, method='GET', body=None, cookie=''):
        env = {}
        setup_testing_defaults(env)
        raw = json.dumps(body or {}).encode()
        route,_,query=path.partition('?')
        env.update(PATH_INFO=route, REQUEST_METHOD=method, CONTENT_TYPE='application/json',
                   CONTENT_LENGTH=str(len(raw)), HTTP_ORIGIN='http://127.0.0.1:8010',
                   HTTP_COOKIE=cookie, QUERY_STRING=query, **{'wsgi.input': io.BytesIO(raw)})
        result = {}
        def start(status, headers, exc_info=None):
            result.update(status=status, headers=dict(headers))
        response = validator(wsgi_app.app)(env, start)
        try:
            result['body'] = b''.join(response)
        finally:
            response.close()
        return result

    def test_wsgi_login_and_private_route(self):
        response = self.call_wsgi('/api/me')
        self.assertTrue(response['status'].startswith('401'))
        response = self.call_wsgi('/api/login', 'POST', {'login':'demo', 'password':'contraseña-segura-de-prueba'})
        self.assertTrue(response['status'].startswith('200'))
        cookie = response['headers']['Set-Cookie'].split(';')[0]
        self.assertTrue(self.call_wsgi('/api/me', cookie=cookie)['status'].startswith('200'))

    def test_wsgi_page_static_and_method(self):
        self.assertIn(b'<!', self.call_wsgi('/')['body'])
        self.assertTrue(self.call_wsgi('/static/app.js')['status'].startswith('200'))
        validation = self.call_wsgi('/static/notice-validation.js')
        self.assertTrue(validation['status'].startswith('200'))
        self.assertIn('javascript', validation['headers']['Content-Type'])
        self.assertIn(b'const noticeValidation', validation['body'])
        validation_style = self.call_wsgi('/static/notice-validation.css')
        self.assertTrue(validation_style['status'].startswith('200'))
        self.assertIn('text/css', validation_style['headers']['Content-Type'])
        self.assertIn(b'.notice-validation', validation_style['body'])
        model = self.call_wsgi('/static/adi-crystal/adi.glb?v=5.0')
        self.assertTrue(model['status'].startswith('200'))
        self.assertEqual(model['headers']['Content-Type'], 'model/gltf-binary')
        self.assertEqual(model['body'][:4], b'glTF')
        # ADI 6.0: la robot se construye en avatar.js con el motor three.js propio (adi.glb queda solo por compatibilidad).
        robot = self.call_wsgi('/static/adi-crystal/avatar.js?v=6.0')
        self.assertIn(b'ADI Robot', robot['body'])
        self.assertNotIn(b'adi.glb', robot['body'])
        engine = self.call_wsgi('/static/adi-crystal/engine.js?v=6.0')
        self.assertTrue(engine['status'].startswith('200'))
        self.assertIn(b'CapsuleGeometry', engine['body'])
        portrait = self.call_wsgi('/static/adi-crystal/adi.webp')
        self.assertEqual(portrait['headers']['Content-Type'], 'image/webp')
        self.assertEqual(portrait['body'][8:12], b'WEBP')
        asleep = self.call_wsgi('/static/adi-crystal/adi-sleep.webp?v=5.2')  # v1.25.8: respaldo con los ojos cerrados
        self.assertEqual((asleep['headers']['Content-Type'], asleep['body'][8:12]), ('image/webp', b'WEBP'))
        self.assertTrue(self.call_wsgi('/.env')['status'].startswith('401'))
        self.assertTrue(self.call_wsgi('/', 'DELETE')['status'].startswith('405'))
        self.assertEqual(self.call_wsgi('/', 'HEAD')['body'], b'')

    def test_wsgi_reception_catalogs_and_complete_order(self):
        login=self.call_wsgi('/api/login','POST',{'login':'demo','password':'contraseña-segura-de-prueba'})
        cookie=login['headers']['Set-Cookie'].split(';')[0]
        for path,size in [('/api/reception-options',None),('/api/geo/provinces',24),('/api/geo/cantons?province=01',15),('/api/geo/parishes?province=01&canton=0101',None),('/api/geo/localities?canton=0101&parish=010101',None)]:
            response=self.call_wsgi(path,cookie=cookie)
            self.assertTrue(response['status'].startswith('200'),(path,response))
            data=json.loads(response['body'])
            if size is not None:self.assertEqual(len(data['rows']),size)
            if path=='/api/reception-options':
                self.assertEqual(len(data['device_types']),21)  # 16 + monitor, mouse, teclado, HDD y SSD (1.5.224)
                self.assertGreater(len(data['brands']),70)
            else:self.assertIsInstance(data['rows'],list)
        # POST through Passenger with the same CSRF and session protection.
        csrf=json.loads(self.call_wsgi('/api/me',cookie=cookie)['body'])['user']['csrf']
        # The helper adds the token to every request below, without changing production behavior.
        import io
        from wsgiref.util import setup_testing_defaults
        env={};setup_testing_defaults(env)
        raw=json.dumps(test_app.SecurityTests.order_data(self)).encode()
        env.update(PATH_INFO='/api/orders',REQUEST_METHOD='POST',HTTP_COOKIE=cookie,
                   HTTP_ORIGIN='http://127.0.0.1:8010',HTTP_X_CSRF_TOKEN=csrf,
                   CONTENT_TYPE='application/json',CONTENT_LENGTH=str(len(raw)),
                   **{'wsgi.input':io.BytesIO(raw)})
        result={}
        response=wsgi_app.application(env,lambda status,headers:result.update(status=status))
        order=json.loads(b''.join(response));self.assertTrue(result['status'].startswith('201'),order)
        self.assertRegex(order['code'],r'^PCD-[0-9]{8}-0001$')
        for suffix in ['', '/qr.png','/receipt.pdf']:
            response=self.call_wsgi('/api/orders/'+str(order['id'])+suffix,cookie=cookie)
            self.assertTrue(response['status'].startswith('200'),response)
        # El adaptador que usa la nube también entrega el nombre del archivo con el número de la orden.
        self.assertEqual(self.call_wsgi('/api/orders/'+str(order['id'])+'/receipt.pdf',cookie=cookie)['headers'].get('Content-Disposition'),'inline; filename="'+order['code']+'-COMPROBANTE-DE-RECEPCION.pdf"')
        ticket=self.call_wsgi('/api/orders/'+str(order['id'])+'/thermal.pdf',cookie=cookie)
        self.assertEqual(ticket['headers'].get('Content-Disposition'),'inline; filename="TICKET-'+order['code']+'.pdf"')
        # Producción (WSGI en Vercel) y el servidor local aplican la misma política: ninguna respuesta se incrusta en marcos.
        self.assertIn("frame-ancestors 'none'",ticket['headers'].get('Content-Security-Policy'))
        draft=self.call_wsgi('/api/conditions/draft.pdf',cookie=cookie);self.assertTrue(draft['status'].startswith('200'),draft['status']);self.assertEqual(draft['headers'].get('Content-Disposition'),'inline; filename="BORRADOR---CONDICIONES-DE-RECEPCION-Y-SERVICIOS.pdf"; filename*=UTF-8\'\'BORRADOR%20-%20CONDICIONES%20DE%20RECEPCI%C3%93N%20Y%20SERVICIOS.pdf')
        self.assertTrue(self.call_wsgi('/api/order-by-code/'+order['code'],cookie=cookie)['status'].startswith('200'))
