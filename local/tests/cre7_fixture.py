"""Orden ficticia completa para el portal CRE 7.0 (base temporal): estados, seguimientos, batería, repuesto, presupuesto y pago."""
from http.server import ThreadingHTTPServer
from threading import Thread
from datetime import timedelta
from uuid import uuid4

import app
import client_portal
import customer_device
import equipment
import order_followups
import order_part_requests
import order_tracking
import quotes
import repair_status
import test_app
from reception import reception_now


class Fixture:
    setUpClass = classmethod(test_app.SecurityTests.setUpClass.__func__)
    setUp, tearDown = test_app.SecurityTests.setUp, test_app.SecurityTests.tearDown
    request, login, order_data = test_app.SecurityTests.request, test_app.SecurityTests.login, test_app.SecurityTests.order_data

    def order(self, kind='portatil', **extra):
        made = self.request('/api/orders', self.order_data({'type': kind, 'brand': 'Marca', 'model': 'Modelo 15', 'request_key': str(uuid4()), 'email': 'cliente@example.invalid', **extra}), cookie=self.cookie, csrf=self.csrf)
        assert made['status'] in (200, 201), made['body']
        return made['body']['id']

    def prepare(self, kind='portatil', *, battery='85', rich=True, share=('health', 'history', 'recommendation', 'explanation')):
        if not getattr(self, 'cookie', ''):
            self.cookie, self.csrf = self.login()
        self.now = reception_now()
        self.oid = self.order(kind)
        if battery is not None:
            data = {'revision': '0', 'status': 'evaluada', 'percent': battery, 'advanced': {'share': list(share), 'customer_recommendation': 'Evitar descargas completas.'}}
            r = self.request('/api/orders/%d/battery' % self.oid, data, cookie=self.cookie, csrf=self.csrf)
            assert r['status'] == 200, r['body']
        self.c = app.connect()
        self.addCleanup(self.c.close)
        self.user = dict(self.c.execute("SELECT * FROM users WHERE role='administrador' LIMIT 1").fetchone())
        client_portal.save_settings(self.c, {k: True for k in client_portal.DEFAULTS if k.startswith('cdi_')})
        customer_device.save(self.c, self.oid, {'device_approved': True, 'hardware_approved': True, 'report_approved': True, 'quote_approved': True,
                                                'processor': 'Core i5 ficticio', 'memory': '16 GB', 'storage': 'SSD 512 GB'})
        if rich:
            for n, status in enumerate(('diagnostico', 'reparacion', 'pruebas')):
                repair_status.change(self.c, self.oid, status, self.now + timedelta(minutes=n + 1), self.user['id'], 'Cambio ficticio de prueba.')
            for kind_, text, rec in (('diagnostico', 'Se confirmó una falla en el sistema de ventilación.', ''), ('reparacion', 'Limpieza interna y cambio de pasta térmica.', ''),
                                     ('repuesto', 'Ventilador interno reemplazado.', ''), ('pruebas', 'Prueba de temperatura superada durante dos horas.', ''),
                                     ('finalizado', 'El equipo quedó operativo.', 'Usar una base ventilada.')):
                order_followups.create(self.c, self.oid, {'kind': kind_, 'internal_note': 'NOTA INTERNA SECRETA', 'client_message': text, 'recommendation': rec, 'client_visible': '1'}, self.user, self.now)
            order_part_requests.create(self.c, self.oid, {'name': 'Ventilador interno', 'quantity': '1', 'public_visible': '1'}, self.user, self.now)
            self.qid = quotes.create(self.c, self.oid, self.user, self.now)
            quotes.save(self.c, quotes.get(self.c, self.qid), {'items': [{'description': 'Mantenimiento', 'category': 'servicio', 'quantity': 1, 'unit_cents': 8000, 'taxed': False}], 'notes': '', 'valid_until': ''}, self.user, self.now)
            quotes.send(self.c, quotes.get(self.c, self.qid), 'cliente@example.invalid', self.user, self.now)
            quotes.decide(self.c, quotes.get(self.c, self.qid), {i['id']: 'aprobado' for i in quotes.items_of(self.c, self.qid)}, self.now)
            equipment.add_payment(self.c, self.oid, {'method': 'efectivo', 'amount': '30.00', 'request_key': 'cre7-pago-ficticio-%d' % self.oid}, self.user, self.now)
        self.c.commit()
        active = order_tracking.active(self.c, self.oid)
        self.token = (active.get('qr_url') or order_tracking.create(self.c, self.oid, self.user['id'], self.now)).rsplit('/', 1)[1]
        self.session = client_portal.open_session(self.c, self.oid, self.token, reception_now(), '127.0.0.1')
        self.c.commit()
        return self.oid

    def serve(self):
        server = ThreadingHTTPServer(('127.0.0.1', 0), app.Handler)
        Thread(target=server.serve_forever, daemon=True).start()
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)
        self.url = 'http://127.0.0.1:%d' % server.server_port
        return self.url
