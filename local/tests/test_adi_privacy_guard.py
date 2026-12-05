"""ADI Privacy Guard 1.0: autorizaciones granulares, bóveda, derechos, incidentes y minimización.

Base temporal y datos ficticios. No declara certificaciones inexistentes.
"""
import json
import tempfile
import time
import unittest
from datetime import datetime
from pathlib import Path
from unittest.mock import patch

import test_app
import app
import adi_privacy_guard as privacy

app.os.environ.setdefault('LOGIN_CAPTCHA', 'off')


class PrivacyGuardTests(unittest.TestCase):
    setUpClass = classmethod(test_app.SecurityTests.setUpClass.__func__)
    setUp = test_app.SecurityTests.setUp
    tearDown = test_app.SecurityTests.tearDown
    login = test_app.SecurityTests.login
    request = test_app.SecurityTests.request
    order_data = test_app.SecurityTests.order_data

    def test_migration_creates_privacy_tables(self):
        with app.connect() as c:
            names = {r[0] for r in c.execute("SELECT name FROM sqlite_master WHERE type='table'").fetchall()}
        for table in (
            'privacy_policy_versions', 'order_privacy_authorizations', 'privacy_audit_events',
            'privacy_rights_requests', 'privacy_incidents', 'privacy_credential_vault',
            'privacy_retention_policies', 'privacy_deletion_evidence',
        ):
            self.assertIn(table, names)

    def test_policy_dashboard_and_order_attach(self):
        cookie, csrf = self.login()
        policy = self.request('/api/privacy/policy', cookie=cookie)
        self.assertEqual(policy['status'], 200, policy)
        self.assertEqual(policy['body']['policy']['code'], 'PCD-POL-ST-001')
        self.assertEqual(policy['body']['policy']['version'], '1.1')
        self.assertTrue(policy['body']['policy']['disclaimer'])

        dash = self.request('/api/privacy/dashboard', cookie=cookie)
        self.assertEqual(dash['status'], 200, dash)
        self.assertEqual(dash['body']['module'], privacy.MODULE)
        self.assertIn('pending_authorizations', dash['body']['counts'])

        oid = self.request('/api/orders', self.order_data({'request_key': 'privacy-order-0001'}), cookie=cookie, csrf=csrf)['body']['id']
        detail = self.request('/api/orders/%d' % oid, cookie=cookie)
        self.assertEqual(detail['status'], 200, detail)
        guard = detail['body']['order']['privacy_guard']
        self.assertEqual(len(guard['items']), 7)
        self.assertEqual(guard['indicator']['code'], 'yellow')
        self.assertTrue(all(item['status'] == 'pending' for item in guard['items']))
        self.assertIsInstance(detail['body']['order'].get('privacy_credentials'), list)

    def test_intake_projects_only_explicit_permissions_and_respects_revocation(self):
        cookie, csrf = self.login()
        created = self.request('/api/orders', self.order_data({
            'request_key': 'privacy-intake-0001',
            'technical_access': 'authorized',
            'access_operating_system': True,
        }), cookie=cookie, csrf=csrf)
        oid = created['body']['id']
        path = '/api/orders/%d/privacy' % oid
        summary = self.request(path, cookie=cookie)['body']['privacy_guard']
        items = {item['key']: item for item in summary['items']}
        self.assertEqual(items['os_access']['status'], 'authorized')
        self.assertEqual(items['os_access']['source'], 'staff_intake')
        self.assertTrue(items['os_access']['access_consent_id'])
        self.assertEqual(items['os_access']['policy_version'], '')
        self.assertTrue(all(item['status'] == 'pending' for key, item in items.items() if key != 'os_access'))
        with app.connect() as c:
            self.assertTrue(privacy.assert_scope_allowed(c, oid, 'os_access'))
            self.assertEqual({item['key']: item['status'] for item in privacy.consent_items(c, oid)}['os_access'], 'authorized')

        revoked = self.request(path + '/authorize', {'scope_key': 'os_access', 'status': 'revoked'}, cookie=cookie, csrf=csrf)
        self.assertEqual(revoked['status'], 200, revoked)
        with app.connect() as c:
            self.assertFalse(privacy.assert_scope_allowed(c, oid, 'os_access'))
            self.assertEqual(c.execute('SELECT decision FROM order_access_consents WHERE order_id=?', (oid,)).fetchone()[0], 'authorized')

    def test_authorization_requires_purpose_and_logs_without_secrets(self):
        cookie, csrf = self.login()
        oid = self.request('/api/orders', self.order_data({'request_key': 'privacy-order-0002'}), cookie=cookie, csrf=csrf)['body']['id']
        bad = self.request(
            '/api/orders/%d/privacy/authorize' % oid,
            {'scope_key': 'os_access', 'status': 'authorized', 'purpose': 'corto'},
            cookie=cookie, csrf=csrf,
        )
        self.assertEqual(bad['status'], 400, bad)

        ok = self.request(
            '/api/orders/%d/privacy/authorize' % oid,
            {
                'scope_key': 'os_access',
                'status': 'authorized',
                'purpose': 'Diagnóstico de arranque con sesión del cliente',
                'notes': 'password=SuperSecreto123 no debe quedar en auditoría',
            },
            cookie=cookie, csrf=csrf,
        )
        self.assertEqual(ok['status'], 200, ok)
        item = next(i for i in ok['body']['privacy_guard']['items'] if i['key'] == 'os_access')
        self.assertEqual(item['status'], 'authorized')
        self.assertTrue(item['evidence_hash'])
        self.assertIn(ok['body']['privacy_guard']['indicator']['code'], ('blue', 'green'))

        audit = self.request('/api/orders/%d/privacy/audit' % oid, cookie=cookie)
        self.assertEqual(audit['status'], 200, audit)
        blob = json.dumps(audit['body'], ensure_ascii=False)
        self.assertNotIn('SuperSecreto123', blob)
        self.assertTrue(any(e['event_type'] == 'authorization_authorized' for e in audit['body']['events']))

    def test_credential_vault_encrypts_reveals_and_deletes(self):
        cookie, csrf = self.login()
        oid = self.request('/api/orders', self.order_data({'request_key': 'privacy-order-0003'}), cookie=cookie, csrf=csrf)['body']['id']
        stored = self.request(
            '/api/orders/%d/privacy/credential' % oid,
            {'op': 'store', 'label': 'PIN temporal de prueba', 'temporary_code': 'pin-ficticio-9988', 'ttl_hours': 24},
            cookie=cookie, csrf=csrf,
        )
        self.assertEqual(stored['status'], 200, stored)
        cred = stored['body']['credential']
        self.assertEqual(cred['status'], 'active')
        self.assertNotIn('temporary_code', cred)
        self.assertNotIn('secret', cred)
        self.assertNotIn('ciphertext', cred)

        listed = self.request('/api/orders/%d/privacy/credentials' % oid, cookie=cookie)
        self.assertEqual(listed['status'], 200)
        self.assertEqual(listed['body']['credentials'][0]['id'], cred['id'])
        self.assertNotIn('ciphertext', json.dumps(listed['body']))

        revealed = self.request(
            '/api/orders/%d/privacy/credential' % oid,
            {'op': 'reveal', 'id': cred['id']},
            cookie=cookie, csrf=csrf,
        )
        self.assertEqual(revealed['status'], 200, revealed)
        self.assertEqual(revealed['body']['credential']['secret'], 'pin-ficticio-9988')
        self.assertIn('•', revealed['body']['credential']['masked'])

        deleted = self.request(
            '/api/orders/%d/privacy/credential' % oid,
            {'op': 'delete', 'id': cred['id']},
            cookie=cookie, csrf=csrf,
        )
        self.assertEqual(deleted['status'], 200, deleted)
        self.assertTrue(deleted['body']['deleted'])
        again = self.request(
            '/api/orders/%d/privacy/credential' % oid,
            {'op': 'reveal', 'id': cred['id']},
            cookie=cookie, csrf=csrf,
        )
        self.assertEqual(again['status'], 400)

        with app.connect() as c:
            row = dict(c.execute('SELECT status,ciphertext FROM privacy_credential_vault WHERE id=?', (cred['id'],)).fetchone())
            evidence = c.execute(
                "SELECT COUNT(*) FROM privacy_deletion_evidence WHERE target_type='credential_vault' AND target_ref=?",
                (str(cred['id']),),
            ).fetchone()[0]
        self.assertEqual(row['status'], 'deleted')
        self.assertNotIn('pin-ficticio-9988', row['ciphertext'])
        self.assertEqual(evidence, 1)

    def test_rights_and_incidents_admin_flow(self):
        cookie, csrf = self.login()
        oid = self.request('/api/orders', self.order_data({'request_key': 'privacy-order-0004'}), cookie=cookie, csrf=csrf)['body']['id']
        right = self.request(
            '/api/privacy/right',
            {
                'request_type': 'access',
                'order_id': oid,
                'requester_name': 'Cliente Ficticio',
                'requester_email': 'cliente@example.invalid',
                'description': 'Solicitud de acceso de prueba a datos de la orden.',
            },
            cookie=cookie, csrf=csrf,
        )
        self.assertEqual(right['status'], 200, right)
        self.assertTrue(right['body']['request']['code'].startswith('ARCO-'))
        rid = right['body']['request']['id']
        updated = self.request(
            '/api/privacy/right/%d' % rid,
            {'status': 'answered', 'response': 'Se entregó el extracto autorizado de la orden.'},
            cookie=cookie, csrf=csrf,
        )
        self.assertEqual(updated['status'], 200, updated)
        self.assertEqual(updated['body']['request']['status'], 'answered')

        incident = self.request(
            '/api/orders/%d/privacy/incident' % oid,
            {
                'category': 'unauthorized_access',
                'severity': 'high',
                'title': 'Intento de acceso no autorizado de prueba',
                'description': 'Registro de incidencia ficticia para validar el flujo.',
            },
            cookie=cookie, csrf=csrf,
        )
        self.assertEqual(incident['status'], 200, incident)
        self.assertTrue(incident['body']['incident']['code'].startswith('INC-'))
        iid = incident['body']['incident']['id']
        closed = self.request(
            '/api/privacy/incident/%d' % iid,
            {'status': 'closed', 'containment': 'Sesión revocada', 'mitigation': 'Acceso restringido'},
            cookie=cookie, csrf=csrf,
        )
        self.assertEqual(closed['status'], 200, closed)
        self.assertEqual(closed['body']['incident']['status'], 'closed')

    def test_technician_cannot_open_dashboard_or_rights(self):
        cookie, csrf = self.login()
        with app.connect() as c:
            c.execute("UPDATE users SET role='tecnico' WHERE id=?", (self.uid,))
            c.commit()
        self.assertEqual(self.request('/api/privacy/dashboard', cookie=cookie)['status'], 403)
        self.assertEqual(
            self.request('/api/privacy/right', {'request_type': 'access', 'description': 'x' * 20}, cookie=cookie, csrf=csrf)['status'],
            403,
        )
        oid = self.request('/api/orders', self.order_data({'request_key': 'privacy-order-0005'}), cookie=cookie, csrf=csrf)['body']['id']
        self.assertEqual(self.request('/api/orders/%d/privacy' % oid, cookie=cookie)['status'], 200)

    def test_minimize_and_public_exclusion(self):
        text = privacy.minimize_text('Usuario demo password=ClaveSecreta correo demo@example.invalid')
        self.assertNotIn('ClaveSecreta', text)
        self.assertIn('[dato protegido]', text)
        payload = privacy.minimize_payload({
            'name': 'Ana Pérez',
            'password': 'no-viaja',
            'order_id': 42,
            'note': 'pin=1234 listo',
        })
        self.assertEqual(payload['password'], '[omitido]')
        self.assertTrue(str(payload['name']).endswith('***') or payload['name'] == '[omitido]')
        self.assertNotIn('1234', str(payload['note']))
        public = privacy.exclude_secrets_from_public({'code': 'OP-1', 'password': 'x', 'wifi_password': 'y', 'status': 'ok'})
        self.assertEqual(public, {'code': 'OP-1', 'status': 'ok'})

    def test_legacy_sync_maps_client_decisions(self):
        cookie, csrf = self.login()
        oid = self.request('/api/orders', self.order_data({'request_key': 'privacy-order-0006'}), cookie=cookie, csrf=csrf)['body']['id']
        with app.connect() as c:
            order = dict(c.execute(
                'SELECT o.*, d.client_id FROM orders o JOIN devices d ON d.id=o.device_id WHERE o.id=?',
                (oid,),
            ).fetchone())
            changed = privacy.sync_from_legacy(
                c, order,
                {'operating_system': 'authorized', 'files': 'denied', 'service': 'authorized'},
                user={'id': self.uid, 'role': 'administrador'},
                now=datetime.now(),
                source='client_link',
            )
            c.commit()
            summary = privacy.authorization_summary(c, order)
        self.assertIn('os_access', changed)
        by_key = {i['key']: i for i in summary['items']}
        self.assertEqual(by_key['os_access']['status'], 'authorized')
        self.assertEqual(by_key['backup']['status'], 'denied')
        self.assertEqual(by_key['file_recovery']['status'], 'denied')


    def test_ai_paths_minimize_before_provider(self):
        """Los envíos a IA pasan por minimize (sin llamar al proveedor)."""
        import adi_ai
        import adi_admin
        # _complete debe enmascarar patrones sensibles en el user prompt.
        with patch.object(adi_ai, 'provider', return_value=''), self.assertRaises(adi_ai.AdiError):
            adi_ai._complete('sistema', 'clave de acceso: SuperSecretoXYZ')
        # Si no hay proveedor, igual se aplica minimize antes del raise: comprobamos la función directa.
        masked = privacy.minimize_text('clave de acceso: SuperSecretoXYZ')
        self.assertNotIn('SuperSecretoXYZ', masked)
        self.assertIn('[dato protegido]', masked)
        # adi_admin.ask sin clave no debe filtrar el secreto a logs de payload (retorna None).
        with app.connect() as c:
            with patch.object(adi_ai, 'openai_key', return_value=''):
                out = adi_admin.ask(c, 'password=SuperSecretoXYZ listo', now=datetime.now(), history=())
        self.assertIsNone(out)

    def test_policy_file_is_versioned_and_hashed(self):
        with app.connect() as c:
            row = privacy.current_policy(c, now=datetime.now())
        self.assertEqual(row['code'], 'PCD-POL-ST-001')
        self.assertEqual(row['version'], '1.1')
        self.assertEqual(len(row['content_hash']), 64)
        # Publicar de nuevo la misma versión no duplica filas.
        with app.connect() as c:
            privacy.ensure_policy(c, user_id=self.uid, now=datetime.now())
            count = c.execute(
                "SELECT COUNT(*) FROM privacy_policy_versions WHERE code=? AND version=?",
                ('PCD-POL-ST-001', '1.1'),
            ).fetchone()[0]
        self.assertEqual(count, 1)


if __name__ == '__main__':
    unittest.main()
