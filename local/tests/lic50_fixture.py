"""License Management Pro 5.0: inventario ficticio en todos los estados (base temporal; nada se envía)."""
from datetime import timedelta
from http.server import ThreadingHTTPServer
from threading import Thread

import app
import licenses
import test_app
import test_licenses


class Fixture:
    setUpClass = classmethod(test_app.SecurityTests.setUpClass.__func__)
    setUp, tearDown, request, login = test_app.SecurityTests.setUp, test_app.SecurityTests.tearDown, test_app.SecurityTests.request, test_app.SecurityTests.login
    _B = test_licenses.LicenseProTests
    admin, today, new_product, order_data = _B.admin, _B.today, _B.new_product, _B.order_data
    del _B

    def unit_state(self, unit, status, days=None, activated=True, client='Cliente ficticio'):
        today = self.today()
        with app.connect() as c:
            cid = c.execute("INSERT INTO clients(name,phone,email) VALUES (?,?,?)", (client, '0991234567', 'licencia@example.invalid')).lastrowid
            now = licenses.stamp(app.reception_now())
            if status == 'reservada':
                c.execute("UPDATE license_units SET status='reservada',client_id=?,reserved_at=? WHERE id=?", (cid, licenses.stamp(app.reception_now() - timedelta(days=5)), unit))
            else:
                c.execute("UPDATE license_units SET status='entregada',client_id=?,activated=?,activated_at=?,expires_at=?,delivered_at=? WHERE id=?",
                          (cid, 1 if activated else 0, (today - timedelta(days=300)).isoformat() if activated else '',
                           (today + timedelta(days=days)).isoformat() if activated and days is not None else '', now, unit))

    def seed(self):
        """Seis productos: inventario disponible, reservas, activas, por vencer, vencidas, sin activar y uno agotado."""
        self.admin()
        made = {}
        for n, (name, brand) in enumerate((('ESET NOD32 Antivirus ficticio', 'ESET'), ('Microsoft 365 Personal ficticio', 'Microsoft'),
                                            ('Kaspersky Plus ficticio', 'Kaspersky'), ('Windows 11 Pro ficticio', 'Microsoft'),
                                            ('Norton 360 ficticio', 'Norton'), ('Office Hogar ficticio', 'Microsoft'))):
            made[name] = self.new_product(name=name, brand=brand, key='FICT-%04d-LIC5' % n,
                                          duration='perpetua' if 'Windows' in name else 'anual')
        units = [m['unit_id'] for m in made.values()]
        # Más unidades del primer producto para tener disponibles; el último queda agotado al entregarse.
        extra = [self.post('/api/licenses/units', product_id=str(made['ESET NOD32 Antivirus ficticio']['product_id']), key='FICT-9%03d-EXTRA' % i)['body'] for i in range(4)]
        self.unit_state(units[1], 'entregada', days=12, client='Cliente ficticio Ana')
        self.unit_state(units[2], 'entregada', days=-4, client='Cliente ficticio Luis')
        self.unit_state(units[3], 'entregada', days=None, client='Cliente ficticio Marta')
        self.unit_state(units[4], 'reservada', client='Cliente ficticio Pedro')
        self.unit_state(units[5], 'entregada', days=200, client='Cliente ficticio Sofía')
        self.made, self.units, self.extra = made, units, extra
        return made

    def serve(self):
        server = ThreadingHTTPServer(('127.0.0.1', 0), app.Handler)
        Thread(target=server.serve_forever, daemon=True).start()
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)
        self.base = 'http://127.0.0.1:%d' % server.server_port
        return self.base

    def browser_page(self, browser, width, height=900):
        context = browser.new_context(viewport={'width': width, 'height': height})
        name, value = self.cookie.split(';')[0].split('=', 1)
        context.add_cookies([{'name': name, 'value': value, 'url': self.base}])
        page = context.new_page()
        self.errors = []
        page.on('pageerror', lambda e: self.errors.append(str(e)))
        page.goto(self.base + '/#licenses')
        page.wait_for_selector('.license-stats strong, .license-indicators strong', timeout=20000)
        page.wait_for_timeout(800)
        return page
