"""Notification Center Premium 6.0: fuentes nuevas de avisos (inventario, caja, facturación, ventas y seguridad), categorías, preferencias
validadas y permisos. Base temporal y datos ficticios; no envía nada."""
import time
import unittest
from datetime import timedelta
from unittest import mock

import app
import notification_engine
import notification_sources
import test_appointment_premium as tap


class SourcesTests(tap.Base):
    def seed(self):
        now = app.reception_now()
        iso = lambda d: d.isoformat(timespec='seconds')
        uid = app.connect().execute("SELECT id FROM users WHERE role='administrador' LIMIT 1").fetchone()[0]
        with app.connect() as c:
            reg = c.execute("INSERT INTO cash_registers(name,created_at) VALUES ('Caja ficticia',?)", (iso(now),)).lastrowid
            sid = c.execute("INSERT INTO cash_sessions(code,register_id,shift,cashier_id,opened_by,opened_at,opening_cents,status) VALUES ('CJ-F-1',?,'Mañana',?,?,?,0,'abierta')",
                            (reg, uid, uid, iso(now - timedelta(hours=20)))).lastrowid
            reg2 = c.execute("INSERT INTO cash_registers(name,created_at) VALUES ('Caja ficticia 2',?)", (iso(now),)).lastrowid
            sid2 = c.execute("INSERT INTO cash_sessions(code,register_id,shift,cashier_id,opened_by,opened_at,opening_cents,status) VALUES ('CJ-F-2',?,'Tarde',?,?,?,0,'cerrada')",
                             (reg2, uid, uid, iso(now - timedelta(days=1)))).lastrowid
            c.execute("INSERT INTO cash_session_closings(session_id,closed_at,closed_by,confirmed_name,expected_cash_cents,counted_cash_cents,difference_cents) VALUES (?,?,?,'Persona ficticia',1000,900,-100)",
                      (sid2, iso(now - timedelta(hours=3)), uid))
            c.execute("INSERT INTO invoices(source_kind,source_id,status,created_at,updated_at) VALUES ('orden',1,'rechazado',?,?)", (iso(now), iso(now)))
            c.execute("INSERT INTO invoices(source_kind,source_id,status,emitted_at,created_at,updated_at) VALUES ('orden',2,'enviado',?,?,?)",
                      (iso(now - timedelta(hours=5)), iso(now), iso(now)))
            for n in range(12):
                c.execute("INSERT INTO login_attempt_events(account_hash,ip_hash,result,created_at) VALUES (?,?,'failed',?)", ('a' * 64, 'b' * 64, int(time.time()) - 60))
            c.commit()
        return sid

    def keys(self, cookie):
        r = self.request('/api/notifications', cookie=cookie)
        self.assertEqual(r['status'], 200, r)
        return {item['key'].split(':')[1]: item for item in r['body']['items'] if item['key'].startswith('alert:')}

    def test_admin_sees_module_alerts_with_categories(self):
        self.seed()
        with mock.patch('inventory.alert_count', return_value=3):
            items = self.keys(self.cookie)
        expected = {'inventory-low': 'inventory', 'cash-open': 'cash', 'cash-difference': 'cash', 'invoice-rejected': 'invoicing',
                    'invoice-waiting': 'invoicing', 'login-failures': 'security'}
        for name, category in expected.items():
            self.assertIn(name, items)
            self.assertEqual(items[name]['category'], category, name)
        self.assertEqual(items['inventory-low']['title'], '3 artículos con existencia baja')
        self.assertEqual(items['invoice-rejected']['priority'], 'critica')       # un rechazo del SRI exige acción
        self.assertEqual(items['cash-open']['href'], '#cash')

    def test_sources_need_administration(self):
        added = []
        notification_sources.detect(None, {'role': 'tecnico'}, app.reception_now(), lambda *a: added.append(a), lambda n, a, b: a)
        self.assertEqual(added, [])

    def test_missing_table_skips_only_that_source(self):
        """Una tabla ausente (migración pendiente) no impide las demás fuentes."""
        class Broken:
            def __init__(self, real):
                self.real = real

            def execute(self, sql, args=()):
                if 'cash_sessions' in sql:
                    raise app.sqlite3.OperationalError('no such table: cash_sessions')
                return self.real.execute(sql, args)
        self.seed()
        added = []
        with app.connect() as c, mock.patch('inventory.alert_count', return_value=0):
            notification_sources.detect(Broken(c), {'role': 'administrador'}, app.reception_now(), lambda name, n, *rest: added.append(name) if n else None, lambda n, a, b: a if n == 1 else b)
        self.assertNotIn('cash-open', added)
        self.assertIn('invoice-rejected', added)

    def test_login_failures_below_limit_are_quiet(self):
        with app.connect() as c:
            for n in range(3):
                c.execute("INSERT INTO login_attempt_events(account_hash,ip_hash,result,created_at) VALUES (?,?,'failed',?)", ('a' * 64, 'b' * 64, int(time.time()) - 60))
            c.commit()
        self.assertNotIn('login-failures', self.keys(self.cookie))

    def test_prefs_are_validated(self):
        clean = notification_engine.clean_prefs({'live_min': True, 'volume': 250, 'mute': ['payment', 'otro'], 'sound': 'si'})
        self.assertEqual((clean['live_min'], clean['volume'], clean['mute'], clean['sound']), (True, 100, ['payment'], False))
        self.assertEqual(notification_engine.clean_prefs({'volume': True})['volume'], 70)
        r = self.request('/api/notifications/prefs', {'prefs': '{"live_min":true,"volume":40,"mute":["message"]}'}, cookie=self.cookie, csrf=self.csrf)
        self.assertEqual(r['status'], 200, r)
        prefs = self.request('/api/notifications', cookie=self.cookie)['body']['prefs']
        self.assertEqual((prefs['live_min'], prefs['volume'], prefs['mute']), (True, 40, ['message']))


if __name__ == '__main__':
    unittest.main()
