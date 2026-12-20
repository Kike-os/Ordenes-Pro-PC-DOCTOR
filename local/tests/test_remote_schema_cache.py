"""Caché de consultas al catálogo en el adaptador Turso: evita leer sqlite_master en cada petición (cuota de filas leídas)."""
import sys
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import remote_db

EXISTS = "SELECT 1 FROM sqlite_master WHERE type='table' AND name=?"
RESULT = {'cols': [{'name': '1'}], 'rows': [[{'type': 'integer', 'value': '1'}]]}


class SchemaCacheTests(unittest.TestCase):
    def setUp(self):
        remote_db.clear_schema_cache()
        self.sent = []

        def fake_send(conn, requests, retry=None):
            self.sent.append(requests)
            return [RESULT if r.get('type') == 'execute' else {} for r in requests]

        patcher = mock.patch.object(remote_db.Connection, '_send', fake_send)
        patcher.start()
        self.addCleanup(patcher.stop)
        self.addCleanup(remote_db.clear_schema_cache)

    def connect(self):
        return remote_db.Connection('https://ejemplo.invalid', '')

    def test_repeated_existence_checks_hit_turso_once(self):
        for _ in range(5):
            row = self.connect().execute(EXISTS, ('orders',)).fetchone()
            self.assertEqual(row[0], 1)
        self.assertEqual(len(self.sent), 1)
        self.connect().execute(EXISTS, ('clients',)).fetchone()
        self.assertEqual(len(self.sent), 2)  # otros parámetros, otra entrada

    def test_cached_cursor_is_independent(self):
        c = self.connect()
        first = c.execute(EXISTS, ('orders',))
        self.assertIsNotNone(first.fetchone())
        self.assertIsNotNone(c.execute(EXISTS, ('orders',)).fetchone())

    def test_ddl_and_scripts_clear_the_cache(self):
        c = self.connect()
        c.execute(EXISTS, ('orders',))
        c.execute('CREATE TABLE IF NOT EXISTS x(id INTEGER)')
        c.execute(EXISTS, ('orders',))
        c.executescript('CREATE TABLE y(id INTEGER);')
        c.execute(EXISTS, ('orders',))
        lookups = [r for r in self.sent if r[0].get('stmt', {}).get('sql') == EXISTS]
        self.assertEqual(len(lookups), 3)

    def test_ttl_expires(self):
        c = self.connect()
        with mock.patch.object(remote_db.time, 'monotonic', return_value=1000.0):
            c.execute(EXISTS, ('orders',))
        with mock.patch.object(remote_db.time, 'monotonic', return_value=1000.0 + remote_db.SCHEMA_TTL + 1):
            c.execute(EXISTS, ('orders',))
        self.assertEqual(len(self.sent), 2)

    def test_not_used_inside_transactions_and_normal_queries_untouched(self):
        c = self.connect()
        c.in_transaction = True
        c._baton = 'b'
        c.execute(EXISTS, ('orders',))
        c.execute(EXISTS, ('orders',))
        self.assertEqual(len(self.sent), 2)
        c._release()
        c.execute('SELECT id FROM orders')
        c.execute('SELECT id FROM orders')
        self.assertEqual(len(self.sent), 4)


if __name__ == '__main__':
    unittest.main()
