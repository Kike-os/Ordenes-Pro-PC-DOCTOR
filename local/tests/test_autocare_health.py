"""ADI AutoCare Pro 6.0 · Fase 3: índice de salud ponderado con umbrales configurables y reglas que prevalecen."""
import sqlite3
import unittest
from datetime import datetime, timedelta

import autocare

NOW = datetime(2026, 12, 2, 12, 0)


def svc(code, severity, status):
    return {'code': code, 'severity': severity, 'status': status}


ALL_OK = [svc('database', 'crítica', 'ok'), svc('auth', 'crítica', 'ok'), svc('clients', 'alta', 'ok'), svc('mail', 'media', 'ok'), svc('integrations', 'baja', 'ok')]
FRESH = (NOW - timedelta(hours=2)).isoformat(timespec='seconds')


class HealthIndexTests(unittest.TestCase):
    def test_sin_verificacion_no_inventa_porcentaje(self):
        h = autocare.health([], [], '', NOW)
        self.assertIsNone(h['percent'])
        self.assertEqual(h['label'], 'Sin comprobar')

    def test_todo_correcto_y_reciente_es_optimo(self):
        h = autocare.health(ALL_OK, [], FRESH, NOW)
        self.assertEqual((h['percent'], h['level'], h['label']), (100, 'optimal', 'Óptimo'))
        self.assertEqual(h['operational'], 5)

    def test_error_en_servicio_critico_prevalece(self):
        services = ALL_OK[:-1] + [svc('orders', 'crítica', 'error')]
        h = autocare.health(services, [], FRESH, NOW)
        self.assertEqual(h['level'], 'critical')
        self.assertLess(h['percent'], 40)

    def test_incidencia_critica_abierta_prevalece_aunque_todo_este_correcto(self):
        h = autocare.health(ALL_OK, [{'severity': 'crítica'}], FRESH, NOW)
        self.assertEqual(h['level'], 'critical')
        self.assertLess(h['percent'], 40)

    def test_incidencia_alta_limita_a_requiere_atencion(self):
        h = autocare.health(ALL_OK, [{'severity': 'alta'}], FRESH, NOW)
        self.assertLess(h['percent'], 80)
        self.assertEqual(h['level'], 'attention')

    def test_nunca_100_con_critico_sin_comprobar_o_antiguo(self):
        pending = [svc('database', 'crítica', 'not_checked')] + ALL_OK[1:]
        self.assertLess(autocare.health(pending, [], FRESH, NOW)['percent'], 95)
        old = (NOW - timedelta(hours=30)).isoformat(timespec='seconds')
        h = autocare.health(ALL_OK, [], old, NOW)
        self.assertTrue(h['stale'])
        self.assertLess(h['percent'], 95)
        self.assertNotEqual(h['level'], 'optimal')

    def test_no_configurado_no_cuenta_como_operativo(self):
        services = ALL_OK + [svc('ai', 'media', 'unavailable')]
        h = autocare.health(services, [], FRESH, NOW)
        self.assertEqual(h['not_configured'], 1)
        self.assertEqual(h['operational'], 5)
        self.assertEqual(h['percent'], 100)
        # En un servicio de gravedad alta, «no disponible» sí cuenta como no operativo.
        h = autocare.health(ALL_OK + [svc('backups', 'alta', 'unavailable')], [], FRESH, NOW)
        self.assertEqual(h['down'], 1)
        self.assertLess(h['percent'], 100)

    def test_ponderacion_por_gravedad(self):
        low = autocare.health(ALL_OK[:-1] + [svc('integrations', 'baja', 'error')], [], FRESH, NOW)
        high = autocare.health([ALL_OK[0], ALL_OK[1], svc('clients', 'alta', 'error'), ALL_OK[3], ALL_OK[4]], [], FRESH, NOW)
        self.assertGreater(low['percent'], high['percent'])

    def test_umbrales_configurables(self):
        services = ALL_OK[:-1] + [svc('integrations', 'baja', 'warning')]
        default = autocare.health(services, [], FRESH, NOW)
        self.assertEqual(default['level'], 'optimal')
        strict = autocare.health(services, [], FRESH, NOW, {'optimal': 99, 'stable': 90, 'attention': 70, 'degraded': 50})
        self.assertEqual(strict['level'], 'stable')


class ThresholdSettingsTests(unittest.TestCase):
    def setUp(self):
        self.c = sqlite3.connect(':memory:')
        self.c.row_factory = sqlite3.Row
        self.c.execute('CREATE TABLE system_state(key TEXT PRIMARY KEY, value TEXT)')

    def test_valores_por_defecto(self):
        self.assertEqual(autocare.settings(self.c)['health'], autocare.HEALTH_DEFAULTS)

    def test_guardar_y_conservar_umbrales(self):
        autocare.save_settings(self.c, {'critical': True, 'health': {'optimal': 97, 'stable': 85, 'attention': 65, 'degraded': 45}})
        self.assertEqual(autocare.settings(self.c)['health']['optimal'], 97)
        # Guardar solo los avisos (interfaz anterior) no borra los umbrales.
        autocare.save_settings(self.c, {'critical': False})
        self.assertEqual(autocare.health_thresholds(self.c)['stable'], 85)

    def test_umbrales_invalidos_se_rechazan(self):
        for bad in ({'optimal': 80, 'stable': 90, 'attention': 60, 'degraded': 40}, {'optimal': 101, 'stable': 80, 'attention': 60, 'degraded': 40},
                    {'optimal': 'x', 'stable': 80, 'attention': 60, 'degraded': 40}, {'optimal': 95}):
            with self.assertRaises(ValueError):
                autocare.save_settings(self.c, {'health': bad})
        self.assertEqual(autocare.health_thresholds(self.c), autocare.HEALTH_DEFAULTS)


if __name__ == '__main__':
    unittest.main()


def run(at, source='programada', **status):
    results = [{'code': 'database', 'name': 'Base de datos', 'ok': True, 'status': 'ok', 'ms': status.pop('db_ms', 100)},
               {'code': 'mail', 'name': 'Correo', 'ok': status.get('mail', 'ok') != 'error', 'status': status.get('mail', 'ok'), 'ms': 500}]
    return {'at': at.isoformat(timespec='seconds'), 'source': source, 'results': results}


class PredictiveTests(unittest.TestCase):
    def test_historial_corto_datos_insuficientes(self):
        out = autocare.predictive([run(NOW - timedelta(hours=h)) for h in (1, 2, 3)], NOW)
        self.assertFalse(out['enough'])
        self.assertEqual(out['message'], 'Datos insuficientes para análisis predictivo')
        out = autocare.predictive([run(NOW - timedelta(hours=h)) for h in range(10)], NOW)  # muchas, pero en menos de 3 días
        self.assertFalse(out['enough'])

    def test_historial_estable_sin_hallazgos_y_sin_garantias(self):
        history = [run(NOW - timedelta(hours=12 * i)) for i in range(10)]
        out = autocare.predictive(history, NOW)
        self.assertTrue(out['enough'])
        self.assertEqual(out['findings'], [])
        self.assertIn('no garantizan', out['note'])
        self.assertTrue(out['not_evaluated'])

    def test_latencia_en_aumento_y_fallos_recurrentes(self):
        history = [run(NOW - timedelta(hours=12 * i), db_ms=4000 if i < 5 else 200, mail='error' if i < 4 else 'ok') for i in range(10)]
        kinds = {(f['kind'], f['code']) for f in autocare.predictive(history, NOW)['findings']}
        self.assertIn(('latency', 'database'), kinds)
        self.assertIn(('recurrent', 'mail'), kinds)

    def test_tareas_programadas_faltantes(self):
        history = [run(NOW - timedelta(hours=12 * i), source='manual') for i in range(10)]
        self.assertIn('scheduled', {f['kind'] for f in autocare.predictive(history, NOW)['findings']})


class GuardianTests(unittest.TestCase):
    def setUp(self):
        self.c = sqlite3.connect(':memory:')
        self.c.row_factory = sqlite3.Row
        self.c.executescript("CREATE TABLE system_state(key TEXT PRIMARY KEY, value TEXT);"
                             "CREATE TABLE users(id INTEGER PRIMARY KEY, role TEXT, active INTEGER);"
                             "CREATE TABLE sessions(token_hash TEXT, user_id INTEGER, csrf TEXT, expires INTEGER);"
                             "INSERT INTO users(role,active) VALUES ('administrador',1);")

    def put_runs(self, items):
        import json
        self.c.execute("INSERT OR REPLACE INTO system_state VALUES ('backup_runs',?)", (json.dumps(items),))

    def test_sin_respaldo_no_se_declara_recuperable(self):
        import autocare_guardians as g
        out = g.backup(self.c, NOW)
        self.assertEqual(out['state'], 'error')
        self.assertFalse(out['recoverable'])

    def test_recuperable_solo_con_restauracion_reciente(self):
        import autocare_guardians as g
        done = {'kind': 'respaldo', 'status': 'correcto', 'verified': True, 'finished_at': (NOW - timedelta(hours=3)).isoformat(), 'destination': 'gdrive', 'bytes': 1048576}
        self.put_runs([done])
        out = g.backup(self.c, NOW)
        self.assertTrue(out['verified'])
        self.assertFalse(out['recoverable'])
        self.assertEqual(out['state'], 'warning')
        self.put_runs([done, {'kind': 'restauracion', 'status': 'correcto', 'finished_at': (NOW - timedelta(days=2)).isoformat()}])
        out = g.backup(self.c, NOW)
        self.assertTrue(out['recoverable'])
        self.assertEqual(out['state'], 'ok')
        self.assertTrue(out['next_at'])  # hora de la tarea programada de respaldo

    def test_seguridad_sin_afirmar_ausencia_de_vulnerabilidades(self):
        import autocare_guardians as g
        out = g.security(self.c, NOW)
        self.assertEqual(out['admins'], 1)
        self.assertIn('no certifica', out['scanner'])
        self.assertNotIn('sin vulnerabilidades', out['label'].lower())

    def test_version_y_sin_consultas_externas(self):
        import autocare_guardians as g
        out = g.release(self.c, NOW, {'commit': 'abc1234'})
        self.assertTrue(out['installed'])
        self.assertEqual(out['commit'], 'abc1234')
        self.assertIn('autorización administrativa', out['remote'])

    def test_proxima_ejecucion_en_guayaquil(self):
        import autocare_guardians as g
        at = g.next_run('0 7 * * *', datetime(2026, 12, 2, 1, 0))  # 01:00 Guayaquil = 06:00 UTC → 07:00 UTC = 02:00 Guayaquil
        self.assertTrue(at.startswith('2026-12-02T02:00:00-05:00'))
