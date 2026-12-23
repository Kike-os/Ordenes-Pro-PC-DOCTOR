"""Backup Center Premium 5.0: estado por destino con datos reales, alerta de copia local atrasada y lanzador de la oficina."""
import re
import unittest
from datetime import timedelta
from pathlib import Path

import backups as bk
import backup_health as bh

ROOT = Path(__file__).resolve().parents[2]


def run(dest, hours_ago, now, **extra):
    at = bk.stamp(now - timedelta(hours=hours_ago))
    r = {'id': dest + str(hours_ago), 'kind': 'respaldo', 'destination': dest, 'status': 'correcto', 'started_at': at, 'finished_at': at, 'verified': True}
    r.update(extra)
    return r


class HealthTests(unittest.TestCase):
    def setUp(self):
        self.now = bk.now()
        self.link = {'status': 'vinculado'}

    def ev(self, **ov):
        ov.setdefault('link', self.link)
        return bh.evaluate(ov, self.now)

    def test_protected_only_with_both_destinations_and_restore(self):
        h = self.ev(last_drive=run('gdrive', 3, self.now), last_local=run('equipo', 5, self.now),
                    last_restore=run('gdrive', 48, self.now, kind='restauracion'))
        self.assertEqual(h['state'], 'protected')
        self.assertEqual(h['available'], 2)
        self.assertEqual(h['issues'], [])

    def test_stale_local_copy_is_partial_not_protected(self):
        # Caso real reportado: Drive 23/12 al día, copia local del 21/11 (32 días).
        h = self.ev(last_drive=run('gdrive', 3, self.now), last_local=run('equipo', 32 * 24, self.now),
                    last_restore=run('gdrive', 48, self.now, kind='restauracion'))
        self.assertEqual(h['state'], 'partial')
        self.assertEqual(h['destinations']['equipo']['state'], 'err')
        self.assertIn('32 días', h['issues'][0]['text'])

    def test_local_late_is_attention(self):
        h = self.ev(last_drive=run('gdrive', 3, self.now), last_local=run('equipo', 40, self.now),
                    last_restore=run('gdrive', 48, self.now, kind='restauracion'))
        self.assertEqual(h['state'], 'attention')

    def test_missing_restore_is_attention(self):
        h = self.ev(last_drive=run('gdrive', 3, self.now), last_local=run('equipo', 5, self.now))
        self.assertEqual(h['state'], 'attention')
        self.assertTrue(any(i['key'] == 'restore_pending' for i in h['issues']))

    def test_nothing_current_is_critical(self):
        h = self.ev(last_drive=run('gdrive', 200, self.now), last_local=run('equipo', 300, self.now))
        self.assertEqual(h['state'], 'critical')

    def test_no_data_is_unknown(self):
        self.assertEqual(bh.evaluate({}, self.now)['state'], 'unknown')

    def test_office_error_is_reported_once(self):
        err = {'at': bk.stamp(self.now), 'error': 'FileNotFoundError: vercel'}
        h = bh.evaluate({'link': self.link, 'last_drive': run('gdrive', 3, self.now), 'last_local': run('equipo', 32 * 24, self.now)}, self.now, office_error=err)
        keys = [i['key'] for i in h['issues']]
        self.assertEqual(len(keys), len(set(keys)))
        self.assertIn('local_error', keys)

    def test_mask_email(self):
        self.assertEqual(bh.mask_email('persona@example.com'), 'pe***@example.com')
        self.assertNotIn('persona', bh.mask_email('persona@example.com'))


class FilesTests(unittest.TestCase):
    def test_service_does_not_pin_node_version(self):
        unit = (ROOT / 'maintenance/ordenes-pro-respaldo.service').read_text()
        self.assertNotRegex(unit, r'node/\d+\.\d+\.\d+')
        self.assertIn('respaldo-oficina.sh', unit)
        script = (ROOT / 'maintenance/respaldo-oficina.sh').read_text()
        self.assertIn('respaldos.log', script)
        self.assertNotIn('rm ', script)

    def test_ui_uses_server_health_and_sized_icons(self):
        js = (ROOT / 'local/static/app.js').read_text()
        start = js.index('async function renderBackupSettings')
        block = js[start:js.index('async function renderWhatsAppSettings', start)]
        self.assertIn('d.health', block)
        self.assertNotRegex(block, r"size:(1[579]|2[13])\}")
        for text in ('Respaldar ahora', 'Historial', 'Configuración', 'Más opciones', 'Restauración comprobada', 'Ver detalles'):
            self.assertIn(text, block)
        self.assertNotIn("['Protegido','ok']", block)


class OverviewTests(unittest.TestCase):
    import test_app as _ta
    Base = _ta.SecurityTests
    setUpClass = classmethod(Base.setUpClass.__func__)

    def setUp(self):
        self.Base.setUp(self)

    def tearDown(self):
        if hasattr(self.Base, 'tearDown'):
            self.Base.tearDown(self)

    def test_overview_and_alerts_flag_stale_local_copy(self):
        import app
        import gdrive_backup as gd
        now = bk.now()
        with app.connect() as c:
            bk.set_state(c, 'backup_runs', [run('gdrive', 3, now, full=True, complete=True), run('equipo', 32 * 24, now)])
            bk.set_state(c, 'gdrive_link', {'status': 'vinculado', 'account': 'persona@example.com'})
            c.commit()
            ov = gd.overview(c)
            self.assertEqual(ov['health']['state'], 'partial')
            self.assertEqual(ov['link']['account'], 'pe***@example.com')
            titles = [a['title'] for a in gd.alerts(c)]
            self.assertIn('Copia local de la oficina desactualizada', titles)


if __name__ == '__main__':
    unittest.main()
