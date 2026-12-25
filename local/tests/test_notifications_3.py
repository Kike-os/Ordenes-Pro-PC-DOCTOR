"""ADI Notification Intelligence 3.0: clasificación, contadores, alertas activas y resueltas, preferencias y permisos. Datos ficticios."""
import json
import sqlite3
import unittest
from datetime import timedelta
from uuid import uuid4

import app
import notification_engine as engine
import notifications
import test_app


class NotificationEngineTests(unittest.TestCase):
    setUpClass = classmethod(test_app.SecurityTests.setUpClass.__func__)
    setUp, tearDown = test_app.SecurityTests.setUp, test_app.SecurityTests.tearDown
    request, login, order_data = test_app.SecurityTests.request, test_app.SecurityTests.login, test_app.SecurityTests.order_data

    def order(self, **extra):
        out = self.request('/api/orders', self.order_data({'request_key': str(uuid4()), **extra}), cookie=self.cookie, csrf=self.csrf)
        self.assertIn(out['status'], (200, 201), out['body'])
        return out['body']['id']

    def enter(self):
        self.cookie, self.csrf = self.login()
        with app.connect() as c:
            self.user = dict(c.execute("SELECT * FROM users WHERE role='administrador' LIMIT 1").fetchone())
        self.now = app.reception_now()

    def get(self, query=''):
        out = self.request('/api/notifications' + query, cookie=self.cookie)
        self.assertEqual(out['status'], 200, out['body'])
        return out['body']

    def test_classification_rules(self):
        cases = {'alert:overdue:2026-12-01:3': 'orders', 'alert:ready:2026-12-01:1': 'deliveries', 'ready:order:4:2026': 'deliveries', 'quote:5:enviado:x': 'quotes', 'alert:quotes-waiting:2026-12-01:2': 'quotes',
                 'appointment:4': 'appointments', 'alert:chats:2026-12-01:1': 'chat', 'alert:whatsapp-failed:2026-12-01:1': 'whatsapp', 'mail:new:1:2': 'mail', 'maildelivery:4:rebotado': 'mail', 'alert:licenses:2026-12-01:2': 'licenses',
                 'alert:accounts:2026-12-01:1': 'security', 'version:1.0.0': 'updates', 'update:1.1.0': 'updates', 'autocare:errors:1:x': 'adi', 'backup:late:2026-12-01': 'system', 'storage:local': 'system', 'event:4': 'orders',
                 'maintenance:due:1:1:7': 'followups', 'part-received:1:x': 'followups', 'payment:4': 'payments', 'otra:cosa': 'alerts'}
        for key, expected in cases.items():
            self.assertEqual(engine.category({'key': key}), expected, key)
        self.assertEqual(engine.priority({'key': 'storage:local', 'kind': 'warning', 'group': 'alert'}), 'critica')
        self.assertEqual(engine.priority({'key': 'a:b', 'kind': 'error', 'group': 'event'}), 'critica')
        self.assertEqual(engine.priority({'key': 'a:b', 'kind': 'warning', 'group': 'alert'}), 'alta')
        self.assertEqual(engine.priority({'key': 'a:b', 'kind': 'warning', 'group': 'event'}), 'media')
        self.assertEqual(engine.priority({'key': 'a:b', 'kind': 'success', 'group': 'event'}), 'baja')
        self.assertEqual(engine.base('alert:overdue:2026-12-01:3'), 'alert:overdue')
        self.assertEqual(engine.base('backup:late:2026-12-01'), 'backup:late')
        self.assertEqual(engine.base('storage:local'), 'storage:local')

    def test_duplicates_are_removed_and_counters_are_real(self):
        items = engine.classify([{'key': 'event:1', 'group': 'event'}, {'key': 'event:1', 'group': 'event'}, {'key': 'event:2', 'group': 'event'}])
        self.assertEqual([i['key'] for i in items], ['event:1', 'event:2'])
        self.enter()
        for _ in range(30):
            self.order()
        with app.connect() as c:
            oid = c.execute('SELECT MAX(id) FROM orders').fetchone()[0]
            for n in range(60):
                c.execute("INSERT INTO order_history(order_id,actor_id,event,status_label,comment,occurred_at) VALUES (?,NULL,'follow_up','x',?,?)", (oid, 'nota %d' % n, self.now.isoformat()))
            c.commit()
        short, full = self.get(), self.get('?all=1')
        self.assertLessEqual(len(short['items']), 40)
        self.assertEqual(short['total'], len(full['items']))
        self.assertEqual(short['unread'], sum(1 for i in full['items'] if not i['read']))
        self.assertEqual(short['active_alerts'], sum(1 for i in full['items'] if i['operational']))
        for item in full['items']:
            self.assertIn(item['category'], engine.CATEGORIES)
            self.assertIn(item['priority'], engine.PRIORITIES)
        self.assertEqual(self.request('/api/notifications/read', {'all': True}, cookie=self.cookie, csrf=self.csrf)['body']['unread'], 0)
        self.assertEqual(self.get()['unread'], 0)

    def test_read_is_not_resolved_and_resolution_follows_the_source(self):
        self.enter()
        oid = self.order()
        with app.connect() as c:
            c.execute("UPDATE orders SET estimated_delivery='2020-01-01' WHERE id=?", (oid,))
            c.commit()
        alert = next(i for i in self.get()['items'] if i['key'].startswith('alert:overdue'))
        self.assertTrue(alert['operational'])
        self.request('/api/notifications/read', {'keys': alert['key']}, cookie=self.cookie, csrf=self.csrf)
        again = next(i for i in self.get()['items'] if i['key'].startswith('alert:overdue'))
        self.assertTrue(again['read'])                  # leída…
        self.assertGreater(self.get()['active_alerts'], 0)   # …pero sigue activa
        self.assertEqual([r for r in self.get('?all=1')['resolved'] if 'vencida' in r['title']], [])
        with app.connect() as c:
            c.execute("UPDATE orders SET estimated_delivery='2099-01-01' WHERE id=?", (oid,))
            c.commit()
        self.get()
        with app.connect() as c:
            row = c.execute("SELECT * FROM notification_alerts WHERE base='alert:overdue'").fetchone()
            self.assertTrue(row['missing_since'])
            self.assertEqual(row['resolved_at'], '')    # falta confirmarlo en una segunda revisión
            c.execute('UPDATE notification_alerts SET missing_since=? WHERE id=?', ((self.now - timedelta(minutes=5)).isoformat(timespec='seconds'), row['id']))
            c.commit()
        self.get()
        done = [r for r in self.get('?all=1')['resolved'] if 'vencida' in r['title']]
        self.assertEqual(len(done), 1)
        self.assertTrue(done[0]['first_seen'] and done[0]['resolved_at'])
        with app.connect() as c:
            with self.assertRaises(sqlite3.IntegrityError):
                c.execute('DELETE FROM notification_alerts')
            with self.assertRaises(sqlite3.IntegrityError):
                c.execute("UPDATE notification_alerts SET title='x' WHERE resolved_at!=''")
            # Si la condición vuelve, se abre una alerta nueva: el historial no se reescribe.
            c.execute("UPDATE orders SET estimated_delivery='2020-01-01' WHERE id=?", (oid,))
            c.commit()
        self.get()
        with app.connect() as c:
            self.assertEqual(c.execute("SELECT COUNT(*) FROM notification_alerts WHERE base='alert:overdue'").fetchone()[0], 2)

    def test_sync_writes_only_when_something_changes_and_survives_a_blip(self):
        self.enter()
        with app.connect() as c:
            item = {'key': 'alert:demo:2026-12-01:1', 'group': 'alert', 'kind': 'warning', 'title': 'Demo', 'href': '#x'}
            items = engine.classify([dict(item)])
            engine.sync(c, items, self.user, self.now, False)
            before = c.total_changes
            engine.sync(c, items, self.user, self.now, False)
            self.assertEqual(c.total_changes, before)
            private = engine.classify([{'key': 'alert:privado:2026-12-01:1', 'group': 'alert', 'kind': 'warning', 'title': 'Fallo con cliente.ficticio@example.com', 'href': ''}])
            engine.sync(c, items + private, self.user, self.now, False)
            self.assertNotIn('cliente.ficticio', c.execute("SELECT title FROM notification_alerts WHERE base='alert:privado'").fetchone()[0])
            self.assertNotIn('_title', private[0])
            engine.sync(c, [], self.user, self.now, False)
            engine.sync(c, engine.classify([dict(item, key='alert:demo:2026-12-02:1')]), self.user, self.now + timedelta(seconds=45), False)
            row = c.execute("SELECT * FROM notification_alerts WHERE base='alert:demo'").fetchall()
            self.assertEqual((len(row), row[0]['missing_since'], row[0]['resolved_at']), (1, '', ''))
            c.execute("INSERT INTO notification_alerts(base,audience,category,priority,title,first_seen,last_seen) VALUES ('maildelivery:x','correo','mail','alta','Correo','a','a')")
            engine.sync(c, items, self.user, self.now, False)
            self.assertEqual(c.execute("SELECT missing_since FROM notification_alerts WHERE base='maildelivery:x'").fetchone()[0], '')   # sin acceso al correo no se juzga
            self.assertEqual(engine.sync(c, [], dict(self.user, role='tecnico'), self.now, False), 0)

    def test_technician_sees_only_shared_resolutions(self):
        self.enter()
        with app.connect() as c:
            for n, who in enumerate(('personal', 'administrador', 'correo')):
                c.execute('INSERT INTO notification_alerts(base,audience,category,priority,title,first_seen,last_seen,resolved_at) VALUES (?,?,?,?,?,?,?,?)',
                          ('b%d' % n, who, 'orders', 'alta', who, self.now.isoformat(), self.now.isoformat(), self.now.isoformat()))
            self.assertEqual([r['title'] for r in engine.resolved(c, dict(self.user, role='tecnico'), self.now, False)], ['personal'])
            self.assertEqual({r['title'] for r in engine.resolved(c, self.user, self.now, True)}, {'personal', 'administrador', 'correo'})
            c.rollback()
        self.assertEqual(self.request('/api/notifications?all=1')['status'], 401)

    def test_preferences_are_validated_and_private(self):
        self.enter()
        self.assertIsNone(self.get()['prefs'])
        save = lambda value: self.request('/api/notifications/prefs', {'prefs': value}, cookie=self.cookie, csrf=self.csrf)
        out = save(json.dumps({'sound': False, 'silent': True, 'pinned': True, 'collapsed': 'si', 'open': True, 'folded': ['orders', '<img>', 'x'], 'otro': '<script>'}))
        self.assertEqual(out['body']['prefs'], {'sound': False, 'silent': True, 'pinned': True, 'collapsed': False, 'open': True, 'folded': ['orders'],
                                               'live_min': False, 'desktop': False, 'volume': 70, 'mute': []})   # 6.0: barra en vivo, volumen y sonidos silenciados
        self.assertEqual(self.get()['prefs'], out['body']['prefs'])
        for bad in ('[]', '{', '1'):
            self.assertEqual(save(bad)['status'], 400)
        self.assertEqual(self.request('/api/notifications/prefs', {'prefs': '{}'}, cookie=self.cookie)['status'], 403)
        with app.connect() as c:
            self.assertIsNone(engine.prefs(c, {'id': 99999}))

    def test_detection_uses_real_records(self):
        self.enter()
        with app.connect() as c:
            c.execute("INSERT INTO whatsapp_outbox(dedupe_key,event,status,created_at,updated_at) VALUES ('x','prueba','fallido',?,?)", (self.now.isoformat(), self.now.isoformat()))
            c.commit()
        item = next(i for i in self.get('?all=1')['items'] if i['key'].startswith('alert:whatsapp-failed'))
        self.assertEqual((item['category'], item['priority'], item['operational']), ('whatsapp', 'alta', True))
        with app.connect() as c:
            c.execute("UPDATE whatsapp_outbox SET status='enviado'")
            c.commit()
        self.assertFalse([i for i in self.get('?all=1')['items'] if i['key'].startswith('alert:whatsapp-failed')])

    def test_missing_migration_keeps_the_center_working(self):
        self.enter()
        with app.connect() as c:
            c.execute('DROP TABLE notification_alerts')
            c.commit()
        out = self.get('?all=1')
        self.assertEqual(out['resolved'], [])
        self.assertTrue(out['items'])


if __name__ == '__main__':
    unittest.main()
