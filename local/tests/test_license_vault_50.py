"""License Management Pro 5.0 · License Vault: el texto buscado (que puede ser una clave) no viaja en la URL, los costos siguen
protegidos y las respuestas no incluyen credenciales. Base temporal y datos ficticios."""
import json
import re
import unittest
from pathlib import Path

import test_license_enterprise
from lic50_fixture import Fixture

JS = (Path(__file__).resolve().parents[1] / 'static' / 'licenses.js').read_text(encoding='utf-8')


class LicenseVaultTests(Fixture, unittest.TestCase):
    def test_search_by_key_uses_request_body_and_hides_costs(self):
        self.seed()
        found = self.post('/api/licenses/units/search', q='FICT-0002-LIC5')
        self.assertEqual(found['status'], 200, found['body'])
        self.assertEqual([r['product'] for r in found['body']['rows']], ['Kaspersky Plus ficticio'], 'encuentra por la huella de la clave')
        text = json.dumps(found['body'], ensure_ascii=False)
        self.assertNotIn('FICT-0002-LIC5', text, 'la respuesta no devuelve la clave')
        self.assertFalse(test_license_enterprise.contains_cost(found['body']), 'sin costos salvo petición autorizada')
        self.assertEqual(self.request('/api/licenses/units/search', {'q': 'x'})['status'], 401)

    def test_interface_never_puts_the_search_text_in_a_url(self):
        self.assertNotIn("api('/api/licenses/units?'+query", JS)
        self.assertIn("api('/api/licenses/units/search',Object.fromEntries(query))", JS)
        self.assertIn("if(s.q)query.delete('q');", JS, 'la exportación usa los identificadores, no el texto buscado')
        self.assertFalse(re.search(r"wa\.me/[^'\"]*(secret|key|clave)", JS))


if __name__ == '__main__':
    unittest.main()


class LicenseNewRoutesPermissionTests(Fixture, unittest.TestCase):
    """Auditoría (Fase 7): las rutas nuevas de la 5.0 son solo de administración."""
    technician = test_license_enterprise.LicenseEnterpriseTests.technician

    def test_technician_cannot_use_new_routes(self):
        self.seed()
        tech = self.technician()
        for path in ('/api/licenses/intelligence', '/api/licenses/renewal-center', '/api/licenses/whatsapp?licencia=%d' % self.units[1],
                     '/api/licenses/reports/asignadas?cliente=ana'):
            self.assertEqual(self.request(path, cookie=tech)['status'], 403, path)
        self.assertEqual(self.request('/api/licenses/units/search', {'q': 'FICT'}, cookie=tech)['status'], 403)
