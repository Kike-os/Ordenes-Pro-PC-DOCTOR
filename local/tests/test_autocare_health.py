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
