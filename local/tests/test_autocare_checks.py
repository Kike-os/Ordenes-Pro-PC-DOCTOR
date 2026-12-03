"""ADI AutoCare Pro 6.0 · Fase 3: comprobaciones nuevas (solo lectura) sobre una base temporal con datos ficticios."""
import base64
import hashlib
import unittest

import test_app
import app
import autocare_checks as checks
import stability
from reception import reception_now


class AutoCareChecksTests(unittest.TestCase):
    setUpClass = classmethod(test_app.SecurityTests.setUpClass.__func__)
    setUp = test_app.SecurityTests.setUp
    tearDown = test_app.SecurityTests.tearDown

    def run_all(self, deep=False):
        with app.connect() as c:
            before = c.total_changes
            out = {code: stability.execute(code, name, severity, fn) for code, name, severity, fn in checks.bind(c, reception_now(), deep)}
            self.assertEqual(c.total_changes, before, 'Una comprobación modificó datos.')
        return out

    def test_base_vacia_correcta_y_sin_modificar_datos(self):
        out = self.run_all(deep=True)
        self.assertEqual(set(out), {code for code, *_ in checks.CHECKS})
        for code, result in out.items():
            self.assertEqual(result['status'], 'ok', code + ': ' + result['detail'])
        self.assertIn('AZUR no está habilitada', out['credit_notes']['detail'])
        self.assertIn('sin conexión con DATAFAST', out['datafast']['detail'])

    def test_incluidas_en_la_verificacion_completa(self):
        with app.connect() as c:
            codes = [code for code, *_ in stability.checks(c)]
        for code, *_ in checks.CHECKS:
            self.assertIn(code, codes)
        self.assertEqual(len(codes), 28)

    def test_tabla_ausente_es_advertencia_no_operativo(self):
        class Fake:
            def execute(self, *a):
                class R:
                    def __iter__(self):
                        return iter([])
                return R()
        result = stability.execute('advances', 'Anticipos', 'alta', checks.bind(Fake(), reception_now())[0][3])
        self.assertEqual(result['status'], 'warning')
        self.assertIn('migración pendiente', result['detail'])

    def test_evidencia_alterada_se_detecta(self):
        with app.connect() as c:
            uid = c.execute('SELECT MIN(id) FROM users').fetchone()[0]
            data = b'contenido ficticio'
            oid = c.execute('SELECT MAX(id) FROM orders').fetchone()[0] or 999999
            c.execute('PRAGMA foreign_keys=OFF')  # base temporal: evidencia ficticia sin crear una orden completa
            c.execute("INSERT INTO order_uploads(order_id,token,name,size,sha256,parts,mime,thumb,status,created_by,created_at) VALUES (?,?,?,?,?,?,?,?,?,?,?)",
                      (oid, 'tok-ficticio', 'a.txt', len(data), hashlib.sha256(b'otro').hexdigest(), 1, 'text/plain', '', 'usada', uid, '2026-12-01T10:00:00'))
            up = c.execute('SELECT MAX(id) FROM order_uploads').fetchone()[0]
            c.execute('INSERT INTO order_upload_parts(upload_id,idx,data) VALUES (?,?,?)', (up, 0, base64.b64encode(data).decode()))
            c.commit()
        self.assertEqual(self.run_all()['files']['status'], 'ok')
        result = self.run_all(deep=True)['files']
        self.assertEqual(result['status'], 'error')
        self.assertIn('SHA-256', result['detail'])


    def test_tipos_de_diagnostico_parciales_no_cuentan_como_verificacion_completa(self):
        now = reception_now()
        with app.connect() as c:
            runs_before = len(stability._load(c, 'stability_runs', []))
            started = stability.start_manual(c, now, 'Persona de prueba', 'financiero')
            self.assertEqual([p['code'] for p in started['plan']], ['sales', 'invoicing', 'advances', 'credit_notes', 'cash', 'datafast'])
            for item in started['plan']:
                out = stability.step_manual(c, now, started['id'], item['code'])
            self.assertTrue(out['done'] and out['entry']['partial'])
            self.assertEqual(len(stability._load(c, 'stability_runs', [])), runs_before)
            self.assertEqual(stability._load(c, 'autocare_partial_runs', [])[-1]['kind'], 'financiero')
            self.assertGreaterEqual(len(stability._load(c, 'stability_rechecks', [])), 6)
            self.assertFalse(stability._running(c, now))
            with self.assertRaises(ValueError):
                stability.start_manual(c, now, 'x', 'personalizado', ['no_existe'])
            with self.assertRaises(ValueError):
                stability.start_manual(c, now, 'x', 'otro')
            custom = stability.start_manual(c, now, 'x', 'personalizado', ['battery', 'files'])
            self.assertEqual(len(custom['plan']), 2)
            c.execute("DELETE FROM system_state WHERE key IN ('stability_manual','stability_running')")
            c.commit()


    def test_privacy_indica_tipo_y_gravedad_de_la_alerta(self):
        with app.connect() as c:
            c.execute("INSERT INTO privacy_security_alerts(alert_type,severity,status,title,created_at,updated_at) VALUES ('consent_link_locked','high','open','x','2026-12-02T10:00:00','2026-12-02T10:00:00')")
            c.commit()
        result = self.run_all()['privacy']
        self.assertEqual(result['status'], 'warning')
        self.assertIn('1 alta: Enlace de consentimiento bloqueado por intentos fallidos', result['detail'])


if __name__ == '__main__':
    unittest.main()
