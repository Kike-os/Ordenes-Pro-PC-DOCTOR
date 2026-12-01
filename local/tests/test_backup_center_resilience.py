"""Centro de Respaldos: fallos que no deben perder ni disfrazar un respaldo. Datos FICTICIOS; imita Google Drive en local, sin internet."""
import http.client
import re
import unittest
from datetime import timedelta
from unittest.mock import patch

import app
import backup_runner
import backups as bk
import gdrive_backup as gd
import test_gdrive_backup as drive


@unittest.skipUnless(drive.HAS_CRYPTO, 'necesita cryptography')
class BackupResilienceTests(unittest.TestCase):
    Base = drive.GoogleDriveBackupTests.Base
    setUpClass = classmethod(Base.setUpClass.__func__)
    for _name in ('request', 'login', 'setUp', 'tearDown', 'configure', 'connect', 'backup', 'state', 'runs', 'titles', 'cron'):
        locals()[_name] = getattr(drive.GoogleDriveBackupTests, _name)

    def test_a_cleanup_failure_never_discards_a_verified_backup(self):
        cookie, csrf, _ = self.connect()
        with patch.object(gd, 'list_backups', side_effect=gd.BackupError('Sin conexión con Google: TimeoutError.', 502)):
            r = self.backup(cookie, csrf)
        self.assertEqual(r['status'], 200, r['body'])
        run = r['body']['run']
        self.assertEqual((run['status'], run['verified']), ('correcto', True))
        self.assertIn('Sin conexión', run['retention']['error'])
        self.assertTrue(r['body']['backups']['protected'])
        self.assertFalse(r['body']['backups']['busy'])
        with app.connect() as c:
            self.assertTrue(gd.verified_today(c))

    def test_the_copy_keeps_the_numbering_counters(self):
        with app.connect() as c:
            c.execute('CREATE TABLE contador_ficticio (id INTEGER PRIMARY KEY AUTOINCREMENT, t TEXT)')
            c.executemany('INSERT INTO contador_ficticio(t) VALUES (?)', [('a',), ('b',), ('c',)])
            c.execute('DELETE FROM contador_ficticio WHERE id=3')
        import sqlite3
        import tempfile
        from pathlib import Path
        with tempfile.TemporaryDirectory() as folder:
            target = Path(folder) / 'copia.sqlite3'
            backup_runner.snapshot(target)
            copy = sqlite3.connect(target)
            copy.execute("INSERT INTO contador_ficticio(t) VALUES ('d')")
            self.assertEqual(copy.execute('SELECT MAX(id) FROM contador_ficticio').fetchone()[0], 4, 'un número ya usado no se repite al restaurar')
            copy.close()

    def test_google_is_consulted_without_holding_the_write_lock(self):
        cookie, csrf, _ = self.connect()
        for name, path in (('check_connection', 'check'), ('create_folder', 'folder')):
            seen = []
            real = getattr(gd, name)
            with patch.object(gd, name, side_effect=lambda c, real=real: (seen.append(c.in_transaction), real(c))[1]):
                r = self.request('/api/backups/google/' + path, {}, cookie=cookie, csrf=csrf)
            self.assertEqual((r['status'], seen), (200, [False]), path)

    def test_an_old_backup_is_not_shown_as_protected(self):
        cookie, csrf, _ = self.connect()
        self.assertEqual(self.backup(cookie, csrf)['status'], 200)
        with app.connect() as c:
            self.assertFalse(gd.overview(c)['stale'])
            run = bk.runs(c)[0]
            run['finished_at'] = bk.stamp(bk.now() - timedelta(hours=40))
            bk.save_run(c, run)
            state = gd.overview(c)
            self.assertTrue(state['stale'])
            self.assertFalse(state['protected'])
            self.assertEqual(state['last_full']['id'], run['id'])

    def test_an_interrupted_run_raises_the_alert(self):
        self.connect()
        with app.connect() as c:
            dead = dict(bk.new_run('respaldo', 'programado', 'gdrive'), runner='servidor', started_at=bk.stamp(bk.now() - timedelta(minutes=20)))
            bk.save_run(c, dead)
            stuck = dict(bk.new_run('verificacion', 'manual', 'gdrive'), runner='equipo-local', started_at=bk.stamp(bk.now() - timedelta(hours=2)))
            bk.save_run(c, stuck)
            self.assertIsNone(gd.overview(c)['running'])
        self.assertIn('Falló el último respaldo en Google Drive', self.titles())

    def test_the_weekly_restore_waits_for_its_own_execution(self):
        self.connect()
        seen = []
        with patch.object(backup_runner, 'weekly_restore_test', side_effect=lambda: seen.append(self.state('backup_cron'))):
            with patch.object(gd, 'RESTORE_BUDGET', 0):
                self.cron()
                self.assertEqual(seen, [], 'sin tiempo suficiente no se arriesga el resultado del respaldo')
                self.assertEqual(self.state('backup_cron')['status'], 'correcto')
            self.cron('/api/cron/backup-reintento-1')
        self.assertEqual([item['status'] for item in seen], ['innecesario'], 'el resultado queda anotado antes de la prueba')

    def test_upload_resumes_from_what_google_received(self):
        blob = bytes(range(256)) * 8
        got, calls = bytearray(), []

        def fake(method, url, data=None, headers=None, **kw):
            if method == 'POST':
                return 200, {'Location': 'http://subida'}, b''
            start = int(headers['Content-Range'].split()[1].split('-')[0])
            calls.append(start)
            self.assertEqual(start, len(got))
            got.extend(data if len(calls) != 1 else data[:256])   # la primera parte llega incompleta
            if len(got) < len(blob):
                return 308, {'range': 'bytes=0-%d' % (len(got) - 1)}, b''
            return 200, {}, b'{"id":"x","size":"%d"}' % len(got)
        with patch.object(gd, 'http', fake), patch.object(gd, 'CHUNK', 512):
            self.assertEqual(gd.upload('t', 'f', 'n', blob, 'sha')['id'], 'x')
        self.assertEqual(bytes(got), blob)

    def test_a_cut_download_is_retried(self):
        answers = [http.client.IncompleteRead(b'x'), b'completo']

        class Response:
            status, headers = 200, {}
            def __enter__(self): return self
            def __exit__(self, *a): return False
            def read(self):
                value = answers.pop(0)
                if isinstance(value, Exception):
                    raise value
                return value
        with patch('urllib.request.urlopen', lambda *a, **k: Response()):
            self.assertEqual(gd.http('GET', 'http://127.0.0.1/x')[2], b'completo')

    def test_restore_works_with_pending_migrations(self):
        cookie, csrf, _ = self.connect()
        with app.connect() as c:
            c.commit()
            c.execute('PRAGMA foreign_keys=OFF')
            for path in sorted((app.ROOT / 'migrations').glob('1[34][0-9]_*.sql')):
                if path.name < '139':
                    continue
                for table in re.findall(r'CREATE TABLE IF NOT EXISTS (\w+)', path.read_text()):
                    c.execute('DROP TABLE IF EXISTS ' + table)
                c.execute('DELETE FROM migrations WHERE name=?', (path.name,))
            c.commit()
        run = self.backup(cookie, csrf)['body']['run']
        self.assertEqual(run['status'], 'correcto', run)
        r = self.request('/api/backups/run', {'kind': 'restauracion', 'file': run['file'], 'confirm': 'RESTAURAR'}, cookie=cookie, csrf=csrf)
        self.assertEqual(r['status'], 200, r['body'])
        self.assertEqual(r['body']['run']['status'], 'correcto', r['body']['run'].get('error'))


if __name__ == '__main__':
    unittest.main()
