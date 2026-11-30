"""ADI Privacy Guard 2.0: historial, alertas de seguridad y enlaces seguros de consentimiento.

Base temporal y datos ficticios. No envía mensajes: el enlace solo se devuelve al personal.
"""
import io
import unittest
from datetime import timedelta
from email.message import Message
from urllib.parse import urlencode

import test_app
import app
import adi_privacy_guard as privacy

app.os.environ.setdefault('LOGIN_CAPTCHA', 'off')
LAST4 = '0017'  # identificación ficticia 0100000017 de test_app.order_data


class PrivacyGuard2Tests(unittest.TestCase):
    setUpClass = classmethod(test_app.SecurityTests.setUpClass.__func__)
    setUp = test_app.SecurityTests.setUp
    tearDown = test_app.SecurityTests.tearDown
    login = test_app.SecurityTests.login
    request = test_app.SecurityTests.request
    order_data = test_app.SecurityTests.order_data

    def public(self, path, fields=None, ip='203.0.113.7'):
        """Navegador del cliente: sin sesión, sin JSON."""
        handler = object.__new__(app.Handler)
        handler.path = path
        handler.client_address = (ip, 40000)
        handler.headers = Message()
        result = {}
        handler.reply = lambda status, body, content_type=None, cookie=None, filename=None: result.update(status=status, body=body, type=content_type)
        if fields is None:
            handler.do_GET()
        else:
            raw = urlencode(fields).encode()
            handler.headers['Content-Type'] = 'application/x-www-form-urlencoded'
            handler.headers['Content-Length'] = str(len(raw))
            handler.rfile = io.BytesIO(raw)
            handler.do_POST()
        return result

    def new_order(self, cookie, csrf, key):
        return self.request('/api/orders', self.order_data({'request_key': key}), cookie=cookie, csrf=csrf)['body']['id']

    def new_link(self, cookie, csrf, oid):
        made = self.request('/api/orders/%d/privacy/link' % oid, {'op': 'create'}, cookie=cookie, csrf=csrf)
        self.assertEqual(made['status'], 200, made)
        url = made['body']['url']
        self.assertIn('/consentimiento/', url)
        self.assertNotIn('token_hash', made['body']['link'])
        return url.rsplit('/', 1)[1], made['body']['link']

    def statuses(self, oid):
        with app.connect() as c:
            return {r['scope_key']: r['status'] for r in c.execute(
                'SELECT scope_key,status FROM order_privacy_authorizations WHERE order_id=?', (oid,)).fetchall()}

    def test_migration_137_tables(self):
        with app.connect() as c:
            names = {r[0] for r in c.execute("SELECT name FROM sqlite_master WHERE type='table'").fetchall()}
            for table in ('privacy_consent_links', 'privacy_consent_attempts', 'privacy_security_alerts', 'privacy_auth_history'):
                self.assertIn(table, names)
                self.assertTrue(privacy.v2_ready(c, table))
        self.assertEqual(privacy.MODULE, 'ADI Privacy Guard 2.0')

    def test_staff_changes_are_recorded_in_history(self):
        cookie, csrf = self.login()
        oid = self.new_order(cookie, csrf, 'privacy-guard-2-history-0001')
        for status in ('authorized', 'revoked'):
            r = self.request('/api/orders/%d/privacy/authorize' % oid, {
                'scope_key': 'backup', 'status': status, 'purpose': 'Respaldo de documentos del cliente',
                'notes': 'clave: Secreta-123'}, cookie=cookie, csrf=csrf)
            self.assertEqual(r['status'], 200, r)
        hist = self.request('/api/orders/%d/privacy/history' % oid, cookie=cookie)
        self.assertEqual(hist['status'], 200, hist)
        rows = hist['body']['history']
        self.assertEqual([(h['previous_status'], h['new_status']) for h in rows], [('authorized', 'revoked'), ('pending', 'authorized')])
        self.assertTrue(all(h['source'] == 'staff' and len(h['evidence_hash']) == 64 for h in rows))
        self.assertEqual(rows[0]['actor_label'], 'Persona de prueba')
        self.assertNotIn('Secreta-123', str(rows))

    def test_consent_link_full_flow_without_personal_data(self):
        cookie, csrf = self.login()
        oid = self.new_order(cookie, csrf, 'privacy-guard-2-link-0001')
        token, meta = self.new_link(cookie, csrf, oid)
        self.assertEqual(meta['status'], 'active')
        page = self.public('/consentimiento/' + token)
        self.assertEqual(page['status'], 200, page)
        html = page['body']
        self.assertIn('logo-original.png', html)
        self.assertIn('name="scope_backup"', html)
        self.assertNotIn('value="authorized"> Autorizo</label><label><input type="radio" name="scope_format_reinstall"', html)
        for secret in ('0100000017', 'Cliente ficticio', '0991234567', 'Dirección ficticia'):
            self.assertNotIn(secret, html)
        # La ruta larga resuelve al mismo controlador.
        self.assertEqual(self.public('/consentimiento-privacidad/' + token)['status'], 200)

        # Sin confirmación: no se registra nada.
        r = self.public('/consentimiento/' + token, {'last4': LAST4, 'scope_backup': 'authorized'})
        self.assertEqual(r['status'], 400)
        self.assertEqual(self.statuses(oid)['backup'], 'pending')
        # Una operación irreversible no se puede autorizar desde el enlace.
        r = self.public('/consentimiento/' + token, {'last4': LAST4, 'confirm': '1', 'scope_authorized_deletion': 'authorized'})
        self.assertEqual(r['status'], 400)
        self.assertEqual(self.statuses(oid)['authorized_deletion'], 'pending')

        r = self.public('/consentimiento/' + token, {
            'last4': LAST4, 'confirm': '1', 'scope_backup': 'authorized',
            'scope_format_reinstall': 'denied', 'scope_os_access': ''})
        self.assertEqual(r['status'], 200, r)
        self.assertIn('Sus decisiones quedaron registradas', r['body'])
        st = self.statuses(oid)
        self.assertEqual((st['backup'], st['format_reinstall'], st['os_access']), ('authorized', 'denied', 'pending'))
        hist = self.request('/api/orders/%d/privacy/history' % oid, cookie=cookie)['body']['history']
        client = [h for h in hist if h['source'] == 'client_link']
        self.assertEqual({h['scope_key'] for h in client}, {'*', 'backup', 'format_reinstall'})
        self.assertTrue(all(h['actor_label'] == 'Cliente (enlace seguro)' for h in client))
        self.assertEqual([h['new_status'] for h in hist if h['scope_key'] == '*'], ['used', 'active'])
        with app.connect() as c:  # segundo envío simultáneo con la fila leída antes de usarse
            stale = dict(c.execute('SELECT * FROM privacy_consent_links WHERE order_id=?', (oid,)).fetchone(), status='active')
            state = privacy.consent_submit(c, stale, app.order_document(c, oid), {'last4': LAST4, 'confirm': '1', 'scope_clone': 'authorized'}, '', app.reception_now())
            self.assertEqual((state[0], state[2]), ('locked', []))
        self.assertEqual(self.statuses(oid)['clone'], 'pending')
        # Un solo uso.
        self.assertEqual(self.public('/consentimiento/' + token)['status'], 404)
        links = self.request('/api/orders/%d/privacy/links' % oid, cookie=cookie)['body']['links']
        self.assertEqual(links[0]['status'], 'used')
        self.assertNotIn('token_hash', links[0])
        with app.connect() as c:
            stored = c.execute('SELECT token_hash FROM privacy_consent_links WHERE order_id=?', (oid,)).fetchone()[0]
        self.assertNotEqual(stored, token)

    def test_client_revocation_raises_alert(self):
        cookie, csrf = self.login()
        oid = self.new_order(cookie, csrf, 'privacy-guard-2-revoke-0001')
        self.request('/api/orders/%d/privacy/authorize' % oid, {
            'scope_key': 'os_access', 'status': 'authorized', 'purpose': 'Pruebas con la sesión del cliente'}, cookie=cookie, csrf=csrf)
        token, _ = self.new_link(cookie, csrf, oid)
        self.assertIn('value="revoked"', self.public('/consentimiento/' + token)['body'])
        r = self.public('/consentimiento/' + token, {'last4': LAST4, 'confirm': '1', 'scope_os_access': 'revoked'})
        self.assertEqual(r['status'], 200, r)
        self.assertEqual(self.statuses(oid)['os_access'], 'revoked')
        alerts = self.request('/api/privacy/alerts', cookie=cookie)['body']['alerts']
        self.assertEqual([a['alert_type'] for a in alerts], ['consent_revoked_by_client'])

    def test_failed_identity_locks_link_and_opens_alert(self):
        cookie, csrf = self.login()
        oid = self.new_order(cookie, csrf, 'privacy-guard-2-lock-0001')
        token, _ = self.new_link(cookie, csrf, oid)
        for attempt in range(privacy.CONSENT_MAX_FAILURES):
            r = self.public('/consentimiento/' + token, {'last4': '9999', 'confirm': '1', 'scope_backup': 'authorized'}, ip='203.0.113.%d' % (20 + attempt))
            self.assertEqual(r['status'], 403 if attempt == privacy.CONSENT_MAX_FAILURES - 1 else 400, (attempt, r['status']))
        self.assertEqual(self.statuses(oid)['backup'], 'pending')
        # Bloqueado: ni siquiera los dígitos correctos sirven.
        self.assertEqual(self.public('/consentimiento/' + token, {'last4': LAST4, 'confirm': '1', 'scope_backup': 'authorized'})['status'], 404)
        dash = self.request('/api/privacy/dashboard', cookie=cookie)['body']
        self.assertEqual(dash['counts']['open_alerts'], 1)
        alert = dash['v2']['alerts'][0]
        self.assertEqual((alert['alert_type'], alert['severity']), ('consent_link_locked', 'high'))
        self.assertNotIn('meta_json', alert)
        with app.connect() as c:
            attempts = c.execute("SELECT COUNT(*),SUM(ip_hash LIKE '203.%') FROM privacy_consent_attempts WHERE attempt_type='identity'").fetchone()
        self.assertEqual(attempts[0], privacy.CONSENT_MAX_FAILURES)
        self.assertEqual(attempts[1], 0)  # IP solo como huella
        # Resolver la alerta (administración).
        upd = self.request('/api/privacy/alert/%d' % alert['id'], {'status': 'resolved', 'note': 'Cliente contactado'}, cookie=cookie, csrf=csrf)
        self.assertEqual(upd['status'], 200, upd)
        self.assertEqual(upd['body']['alert']['status'], 'resolved')
        self.assertEqual(self.request('/api/privacy/alerts', cookie=cookie)['body']['alerts'], [])

    def test_new_link_replaces_previous_and_staff_can_revoke(self):
        cookie, csrf = self.login()
        oid = self.new_order(cookie, csrf, 'privacy-guard-2-replace-0001')
        first, _ = self.new_link(cookie, csrf, oid)
        second, meta = self.new_link(cookie, csrf, oid)
        self.assertEqual(self.public('/consentimiento/' + first)['status'], 404)
        self.assertEqual(self.public('/consentimiento/' + second)['status'], 200)
        r = self.request('/api/orders/%d/privacy/link' % oid, {'op': 'revoke', 'id': meta['id']}, cookie=cookie, csrf=csrf)
        self.assertEqual(r['status'], 200, r)
        self.assertEqual(r['body']['link']['status'], 'revoked')
        self.assertEqual(self.public('/consentimiento/' + second)['status'], 404)
        # Otro pedido no puede revocar enlaces ajenos.
        other = self.new_order(cookie, csrf, 'privacy-guard-2-replace-0002')
        self.assertEqual(self.request('/api/orders/%d/privacy/link' % other, {'op': 'revoke', 'id': meta['id']}, cookie=cookie, csrf=csrf)['status'], 404)

    def test_expired_link_is_unavailable(self):
        cookie, csrf = self.login()
        oid = self.new_order(cookie, csrf, 'privacy-guard-2-expired-0001')
        token, meta = self.new_link(cookie, csrf, oid)
        with app.connect() as c:
            c.execute('UPDATE privacy_consent_links SET expires_at=? WHERE id=?',
                      ((app.reception_now() - timedelta(days=30)).isoformat(timespec='seconds'), meta['id']))
            c.commit()
        links = self.request('/api/orders/%d/privacy/links' % oid, cookie=cookie)['body']['links']
        self.assertEqual(links[0]['status'], 'expired')  # sin necesidad de que el cliente lo abra
        self.assertEqual(self.public('/consentimiento/' + token)['status'], 404)

    def test_alerts_from_incidents_and_repeated_credential_views(self):
        cookie, csrf = self.login()
        oid = self.new_order(cookie, csrf, 'privacy-guard-2-alerts-0001')
        inc = self.request('/api/orders/%d/privacy/incident' % oid, {
            'category': 'data_leak', 'severity': 'critical', 'title': 'Posible filtración ficticia de prueba'}, cookie=cookie, csrf=csrf)
        self.assertEqual(inc['status'], 200, inc)
        stored = self.request('/api/orders/%d/privacy/credential' % oid, {
            'op': 'store', 'label': 'PIN ficticio', 'temporary_code': '1234-ficticio', 'ttl_hours': 2}, cookie=cookie, csrf=csrf)
        self.assertEqual(stored['status'], 200, stored)
        vid = stored['body']['credential']['id']
        for _ in range(privacy.REPEATED_VIEW_LIMIT):
            self.assertEqual(self.request('/api/orders/%d/privacy/credential' % oid, {'op': 'reveal', 'id': vid}, cookie=cookie, csrf=csrf)['status'], 200)
        alerts = self.request('/api/orders/%d/privacy/alerts' % oid, cookie=cookie)['body']['alerts']
        self.assertEqual({a['alert_type'] for a in alerts}, {'incident_critical', 'credential_repeated_view'})
        self.assertEqual(alerts[0]['severity'], 'critical')
        self.assertNotIn('1234-ficticio', str(alerts))
        # Caducada sin eliminar: la revisión del centro la detecta una sola vez.
        with app.connect() as c:
            c.execute('UPDATE privacy_credential_vault SET expires_at=? WHERE id=?', ((app.reception_now() - timedelta(hours=1)).isoformat(timespec='seconds'), vid))
            c.commit()
        for _ in range(2):
            self.request('/api/privacy/dashboard', cookie=cookie)
        kinds = [a['alert_type'] for a in self.request('/api/privacy/alerts', cookie=cookie)['body']['alerts']]
        self.assertEqual(kinds.count('credential_expired_not_deleted'), 1)
        active = self.request('/api/privacy/alerts', cookie=cookie)['body']['alerts']
        aid = next(a['id'] for a in active if a['alert_type'] == 'credential_expired_not_deleted')
        self.request('/api/privacy/alert/%d' % aid, {'status': 'dismissed'}, cookie=cookie, csrf=csrf)
        self.request('/api/privacy/dashboard', cookie=cookie)
        kinds = [a['alert_type'] for a in self.request('/api/privacy/alerts', cookie=cookie)['body']['alerts']]
        self.assertNotIn('credential_expired_not_deleted', kinds)
        made = self.request('/api/privacy/alert', {'title': 'Alerta manual ficticia', 'severity': 'low', 'order_id': oid}, cookie=cookie, csrf=csrf)
        self.assertEqual((made['status'], made['body']['alert']['alert_type']), (200, 'manual'))

    def test_technician_limits_and_missing_identification(self):
        cookie, csrf = self.login()
        oid = self.new_order(cookie, csrf, 'privacy-guard-2-tech-0001')
        with app.connect() as c:
            c.execute("UPDATE users SET role='tecnico' WHERE id=?", (self.uid,))
            c.commit()
        self.assertEqual(self.request('/api/privacy/alerts', cookie=cookie)['status'], 403)
        self.assertEqual(self.request('/api/privacy/alert', {'title': 'Alerta manual ficticia'}, cookie=cookie, csrf=csrf)['status'], 403)
        self.assertEqual(self.request('/api/privacy/alert/1', {'status': 'resolved'}, cookie=cookie, csrf=csrf)['status'], 403)
        # El técnico sí genera enlaces para sus órdenes.
        self.new_link(cookie, csrf, oid)
        # Sin identificación registrada no hay con qué comprobar la identidad: no se emite el enlace.
        with app.connect() as c:
            with self.assertRaises(privacy.PrivacyError):
                privacy.create_consent_link(c, {'id': oid, 'identification': ''}, {'id': self.uid, 'role': 'tecnico'}, app.reception_now())

    def test_public_preview_has_og_without_token(self):
        for slug in ('consentimiento', 'consentimiento-privacidad'):
            page = self.public('/' + slug)
            self.assertEqual(page['status'], 200)
            body = page['body'] if isinstance(page['body'], str) else page['body'].decode()
            # Los metadatos OG se añaden en la capa WSGI: test_smart_links los comprueba para cada servicio.
            self.assertIn('Consentimiento de Privacidad', body)
            self.assertIn('logo-original.png', body)

    def test_unavailable_tables_degrade_gracefully(self):
        with app.connect() as c:
            c.execute('DROP TABLE privacy_auth_history')
            c.execute('DROP TABLE privacy_consent_attempts')
            c.execute('DROP TABLE privacy_consent_links')
            c.execute('DROP TABLE privacy_security_alerts')
            c.commit()
        cookie, csrf = self.login()
        oid = self.new_order(cookie, csrf, 'privacy-guard-2-degrade-0001')
        r = self.request('/api/orders/%d/privacy/authorize' % oid, {
            'scope_key': 'backup', 'status': 'authorized', 'purpose': 'Respaldo de documentos del cliente'}, cookie=cookie, csrf=csrf)
        self.assertEqual(r['status'], 200, r)
        self.assertEqual(self.request('/api/orders/%d/privacy/history' % oid, cookie=cookie)['body']['history'], [])
        dash = self.request('/api/privacy/dashboard', cookie=cookie)
        self.assertEqual(dash['status'], 200)
        self.assertFalse(dash['body']['v2']['ready'])
        self.assertEqual(self.request('/api/orders/%d/privacy/link' % oid, {'op': 'create'}, cookie=cookie, csrf=csrf)['status'], 503)
        self.assertEqual(self.public('/consentimiento/' + 'x' * 43)['status'], 404)


if __name__ == '__main__':
    unittest.main()
