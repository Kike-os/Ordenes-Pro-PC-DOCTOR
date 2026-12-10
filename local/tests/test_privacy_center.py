"""PC-DOCTOR Privacy Center 2.0 (ADI Privacy Guard 2.0). Base temporal, datos ficticios y API de Meta SIMULADA: ningún mensaje real sale ni
llega a clientes.

Cubre (orden de desarrollo §10): primer contacto por WhatsApp; cliente recurrente; webhooks duplicados; actualización de la política
(material y no material); registro de notificación, entrega, lectura y respuesta como eventos independientes; consentimiento específico;
revocación; exclusión publicitaria (BAJA/STOP); solicitudes de privacidad públicas; derivación a un asesor (botón y MIS DATOS); seguridad
de las rutas públicas; permisos administrativos; compatibilidad con la API de Meta (botones de respuesta, títulos ≤ 20, enlace en el
cuerpo); aviso apagado por defecto, modo de prueba y activación con revisión jurídica y confirmación; fallo de Meta sin duplicados; y
funcionamiento sin la migración 149."""
import hashlib
import hmac
import json
import re
import sqlite3
import unittest
from datetime import timedelta

import test_whatsapp_identity as ident
import app
import privacy_center
import whatsapp_adi
import whatsapp_business as wa

TITULAR = ident.TITULAR      # cliente ficticio con ficha (0991234567)
NUEVO = '593987650000'       # número sin ficha ni historial
SECTIONS = ('Declaración de privacidad', 'Protección de datos personales', 'Confidencialidad del servicio técnico', 'Privacidad en WhatsApp Business',
            'Uso responsable de inteligencia artificial', 'Derechos de los titulares', 'Preferencias de comunicaciones', 'Solicitudes de privacidad',
            'Historial de versiones', 'Preguntas frecuentes')


class PrivacyCenterTests(ident.WhatsAppIdentityTests):
    def run(self, result=None):
        if not self._testMethodName.startswith('test_pc'):
            return result
        return super().run(result)

    # ---- ayudantes ----
    def signed(self, payload):
        raw = json.dumps(payload).encode()
        return raw, 'sha256=' + hmac.new(ident.FAKE['WHATSAPP_APP_SECRET'].encode(), raw, hashlib.sha256).hexdigest()

    def inbound(self, msg, minutes=0):
        raw, sign = self.signed({'entry': [{'changes': [{'value': {'messages': [msg]}}]}]})
        before = len(self.meta.sends())
        with app.connect() as c:
            whatsapp_adi.handle(c, raw, sign, self.now + timedelta(minutes=minutes), ident.ENV)
        return self.meta.sends()[before:]

    def text(self, body, sender=NUEVO, mid=None):
        self.seq += 1
        return self.inbound({'id': mid or 'wamid.PC-%d-%d' % (id(self), self.seq), 'from': sender, 'type': 'text', 'text': {'body': body}})

    def tap(self, button_id, sender=NUEVO, context=''):
        self.seq += 1
        title = dict(privacy_center.BUTTONS)[button_id]
        return self.inbound({'id': 'wamid.BTN-%d-%d' % (id(self), self.seq), 'from': sender, 'type': 'interactive', 'context': {'id': context},
                             'interactive': {'type': 'button_reply', 'button_reply': {'id': button_id, 'title': title}}})

    def webhook(self, value):
        raw, sign = self.signed({'entry': [{'changes': [{'value': value}]}]})
        with app.connect() as c:
            wa.webhook(c, raw, sign, self.now, ident.ENV)
            c.commit()

    def notices(self, sends):
        return [s[3] for s in sends if s[3].get('type') == 'interactive']

    def version(self, number, *, material=False, review='revisada', changes='Primera versión del Centro de Privacidad.'):
        got = self.post('/api/privacy/center/version', version=number, title='Política de privacidad', changes=changes,
                        material=material, legal_review=review)
        self.assertEqual(got['status'], 200, got['body'])
        vid = got['body']['version']['id']
        got = self.post('/api/privacy/center/version/%d/publish' % vid, confirm='PUBLICAR')
        self.assertEqual(got['status'], 200, got['body'])
        return vid

    def activate(self):
        got = self.post('/api/privacy/center/mode', mode='activo', confirm='ACTIVAR')
        self.assertEqual(got['status'], 200, got['body'])

    def events(self, event=None):
        with app.connect() as c:
            sql = 'SELECT * FROM privacy_notice_events' + (' WHERE event=?' if event else '') + ' ORDER BY id'
            return [dict(r) for r in c.execute(sql, (event,) if event else ()).fetchall()]

    def state(self, number):
        with app.connect() as c:
            row = c.execute('SELECT * FROM privacy_contact_state WHERE recipient_hash=?', (privacy_center.recipient_hash(number),)).fetchone()
            return dict(row) if row else None

    # ---- 1. primer contacto, formato Meta y apagado por defecto ----
    def test_pc01_first_contact_sends_meta_compatible_notice_once(self):
        # Apagado por defecto: aunque haya versión publicada, nadie recibe el aviso.
        self.version('2.0')
        self.assertEqual(self.notices(self.text('Hola')), [])
        self.assertIsNone(self.state(NUEVO))
        self.activate()
        sends = self.text('Hola, necesito revisar mi laptop', sender='593987650011')
        notice = self.notices(sends)
        self.assertEqual(len(notice), 1)
        msg = notice[0]
        self.assertEqual(msg['interactive']['type'], 'button')
        body = msg['interactive']['body']['text']
        self.assertIn('¡Bienvenido a PC-DOCTOR S.A.!', body)
        self.assertIn('Soy ADI, tu asistente virtual.', body)
        self.assertIn('/privacidad', body)
        self.assertLessEqual(len(body), 1024)
        buttons = msg['interactive']['action']['buttons']
        self.assertEqual([b['reply']['title'] for b in buttons], ['Consultar privacidad', 'Continuar atención', 'Hablar con un asesor'])
        self.assertTrue(all(b['type'] == 'reply' and len(b['reply']['title']) <= 20 and len(b['reply']['id']) <= 256 for b in buttons))
        # La consulta del cliente se sigue atendiendo después del aviso.
        self.assertTrue([s for s in sends if s[3].get('type') == 'text'])
        st = self.state('593987650011')
        self.assertEqual((st['contact_kind'], st['notified_version'], st['phone_masked']), ('nuevo', '2.0', '•••• 0011'))
        sent = self.events('enviado')
        self.assertEqual(len(sent), 1)
        self.assertEqual((sent[0]['policy_version'], sent[0]['notice_kind']), ('2.0', 'bienvenida'))
        self.assertTrue(sent[0]['purpose'] and sent[0]['legal_basis'])
        # Ni el número completo ni el texto del cliente se guardan en los eventos.
        with app.connect() as c:
            dump = json.dumps([dict(r) for r in c.execute('SELECT * FROM privacy_notice_events').fetchall()] +
                              [dict(r) for r in c.execute('SELECT * FROM privacy_contact_state').fetchall()])
        self.assertNotIn('593987650011', dump)

    # ---- 2. cliente recurrente y cliente existente ----
    def test_pc02_recurring_contact_is_not_notified_twice_and_existing_client_is_detected(self):
        self.version('2.0')
        self.activate()
        self.assertEqual(len(self.notices(self.text('Hola', sender=TITULAR))), 1)
        self.assertEqual(self.notices(self.text('¿Cuál es el horario?', sender=TITULAR)), [])
        self.assertEqual(self.notices(self.text('Gracias', sender=TITULAR)), [])
        st = self.state(TITULAR)
        self.assertEqual(st['contact_kind'], 'existente')
        self.assertIsNotNone(st['client_id'])
        self.assertEqual(len(self.events('enviado')), 1)

    # ---- 3. webhooks duplicados ----
    def test_pc03_duplicate_webhooks_are_idempotent_and_read_is_not_consent(self):
        self.version('2.0')
        self.activate()
        mid = 'wamid.DUPLICADO-%d' % id(self)
        first = self.text('Hola', mid=mid)
        again = self.text('Hola', mid=mid)            # Meta reintenta el mismo mensaje
        self.assertEqual(len(self.notices(first)), 1)
        self.assertEqual(again, [])
        provider = self.events('enviado')[0]['meta_message_id']
        for _ in range(2):
            self.webhook({'statuses': [{'id': provider, 'status': 'delivered', 'recipient_id': NUEVO}]})
            self.webhook({'statuses': [{'id': provider, 'status': 'read', 'recipient_id': NUEVO}]})
        self.assertEqual(len(self.events('entregado')), 1)
        self.assertEqual(len(self.events('leido')), 1)
        self.assertIn('no constituye consentimiento', self.events('leido')[0]['detail'])
        with app.connect() as c:
            self.assertEqual(c.execute('SELECT COUNT(*) FROM privacy_communication_preferences').fetchone()[0], 0)
            self.assertFalse(privacy_center.advertising_allowed(c, NUEVO))

    # ---- 4. actualización de la política ----
    def test_pc04_only_material_updates_notify_again(self):
        self.version('2.0')
        self.activate()
        self.text('Hola')
        self.version('2.1', changes='Corrección de redacción.')
        self.assertEqual(self.notices(self.text('Hola otra vez')), [])
        self.version('2.2', material=True, changes='Nuevo proveedor de mensajería.')
        notice = self.notices(self.text('Buenas'))
        self.assertEqual(len(notice), 1)
        body = notice[0]['interactive']['body']['text']
        self.assertIn('Actualizamos nuestra Política de Privacidad', body)
        self.assertIn('2.2', body)
        self.assertIn('Nuevo proveedor de mensajería.', body)
        self.assertEqual(self.notices(self.text('Ok')), [])
        self.assertEqual(self.state(NUEVO)['notified_version'], '2.2')
        self.assertEqual([e['notice_kind'] for e in self.events('enviado')], ['bienvenida', 'actualizacion'])
        # Versiones anteriores intactas; una publicada no se edita (API y base de datos).
        page = self.request('/api/privacy/center', cookie=self.cookie)['body']
        self.assertEqual([v['version'] for v in page['versions']], ['2.2', '2.1', '2.0'])
        old = page['versions'][-1]['id']
        self.assertEqual(self.post('/api/privacy/center/version/%d' % old, version='2.0', title='Cambio', changes='Cambio indebido')['status'], 409)
        with app.connect() as c:
            with self.assertRaises(sqlite3.DatabaseError):
                c.execute("UPDATE privacy_center_versions SET title='x' WHERE id=?", (old,))
            with self.assertRaises(sqlite3.DatabaseError):
                c.execute('DELETE FROM privacy_center_versions WHERE id=?', (old,))
        # Una versión menor o igual a la vigente no se acepta.
        self.assertEqual(self.post('/api/privacy/center/version', version='2.1', title='Política', changes='Retroceso')['status'], 400)

    # ---- 5. respuestas: continuar, consultar y asesor ----
    def test_pc05_responses_are_events_and_continue_is_not_advertising_consent(self):
        self.version('2.0')
        self.activate()
        self.text('Hola')
        provider = self.events('enviado')[0]['meta_message_id']
        answer = [s[3]['text']['body'] for s in self.tap('priv_continue', context=provider) if s[3].get('type') == 'text']
        self.assertIn('continuemos', answer[-1])
        resp = self.events('respuesta')
        self.assertEqual(len(resp), 1)
        self.assertEqual(resp[0]['related_message_id'], provider)
        self.assertIn('no es consentimiento publicitario', resp[0]['detail'])
        with app.connect() as c:
            self.assertEqual(c.execute('SELECT COUNT(*) FROM privacy_communication_preferences').fetchone()[0], 0)
            self.assertFalse(privacy_center.advertising_allowed(c, NUEVO))
        info = [s[3]['text']['body'] for s in self.tap('priv_info', context=provider) if s[3].get('type') == 'text'][-1]
        self.assertIn('Soy ADI, la asistente virtual', info)
        self.assertIn('/privacidad', info)
        self.assertIn('nunca te pediremos contraseñas', info.lower())
        self.assertEqual(self.state(NUEVO)['last_choice'], 'consultar')

    def test_pc06_human_button_and_my_data_route_to_staff(self):
        self.version('2.0')
        self.activate()
        self.text('Hola')
        handoff = [s[3]['text']['body'] for s in self.tap('priv_human') if s[3].get('type') == 'text'][-1]
        with app.connect() as c:
            conv = c.execute('SELECT conversation_id FROM whatsapp_conversations WHERE wa_number=?', (NUEVO,)).fetchone()[0]
            case = c.execute('SELECT * FROM adi_handoffs WHERE conversation_id=? ORDER BY id DESC', (conv,)).fetchone()
            self.assertIsNotNone(case)
            self.assertIn(case['code'], handoff)
            self.assertIn('aviso de privacidad', case['reason'])
        # MIS DATOS desde otro número: deriva y nunca muestra datos de órdenes.
        mine = [s[3]['text']['body'] for s in self.text('MIS DATOS', sender=TITULAR) if s[3].get('type') == 'text'][-1]
        self.assertIn('verificar tu identidad', mine)
        self.assertIn('/privacidad#solicitudes', mine)
        self.assertPrivate(mine)
        self.assertNotIn(self.code, mine)
        with app.connect() as c:
            conv = c.execute('SELECT conversation_id FROM whatsapp_conversations WHERE wa_number=?', (TITULAR,)).fetchone()[0]
            self.assertIn('MIS DATOS', c.execute('SELECT reason FROM adi_handoffs WHERE conversation_id=? ORDER BY id DESC', (conv,)).fetchone()['reason'])
        # PRIVACIDAD funciona aunque el aviso esté apagado (es una consulta del cliente).
        self.post('/api/privacy/center/mode', mode='apagado')
        summary = [s[3]['text']['body'] for s in self.text('Privacidad', sender='593987650022') if s[3].get('type') == 'text'][-1]
        self.assertIn('Política de Privacidad', summary)

    # ---- 6. consentimiento específico, revocación y BAJA ----
    def test_pc07_specific_consent_revocation_and_optout(self):
        self.version('2.0')
        with app.connect() as c:
            cid = c.execute("SELECT id FROM clients WHERE phone LIKE '%991234567' LIMIT 1").fetchone()['id']
        got = self.post('/api/privacy/center/preference', client_id=str(cid), purpose='publicidad', decision='aceptado', source='presencial')
        self.assertEqual(got['status'], 400)
        self.assertIn('detail', got['body']['fields'])
        self.assertEqual(self.post('/api/privacy/center/preference', client_id=str(cid), purpose='publicidad', decision='aceptado', source='baja',
                                   detail='x' * 10)['status'], 400)
        got = self.post('/api/privacy/center/preference', client_id=str(cid), purpose='publicidad', decision='aceptado', source='formulario',
                        detail='Formulario firmado en recepción')
        self.assertEqual(got['status'], 200, got['body'])
        with app.connect() as c:
            self.assertTrue(privacy_center.advertising_allowed(c, TITULAR))
        self.post('/api/privacy/center/preference', client_id=str(cid), purpose='publicidad', decision='revocado', source='telefono', detail='Llamó para retirarla')
        with app.connect() as c:
            self.assertFalse(privacy_center.advertising_allowed(c, TITULAR))
        self.post('/api/privacy/center/preference', client_id=str(cid), purpose='publicidad', decision='aceptado', source='formulario', detail='Nuevo formulario')
        # BAJA por WhatsApp: revoca avisos y publicidad una sola vez, aunque Meta reintente.
        for _ in range(2):
            self.webhook({'messages': [{'id': 'wamid.BAJA-%d' % id(self), 'from': TITULAR, 'type': 'text', 'text': {'body': 'BAJA'}}]})
        with app.connect() as c:
            self.assertFalse(privacy_center.advertising_allowed(c, TITULAR))
            rows = c.execute("SELECT purpose,decision FROM privacy_communication_preferences WHERE source='baja' ORDER BY id").fetchall()
            self.assertEqual([tuple(r) for r in rows], [('avisos_servicio', 'revocado'), ('publicidad', 'revocado')])
            self.assertEqual(wa.consent_state(c, TITULAR)['state'], 'rechazado')
            with self.assertRaises(sqlite3.DatabaseError):
                c.execute('DELETE FROM privacy_communication_preferences')
        prefs = self.request('/api/privacy/center/preferences?purpose=publicidad', cookie=self.cookie)['body']['items']
        self.assertEqual(prefs[0]['decision'], 'revocado')
        self.assertNotIn('991234567', json.dumps(prefs))

    # ---- 7. solicitudes públicas y seguridad de rutas públicas ----
    def test_pc08_public_page_and_requests(self):
        page = self.request('/privacidad')
        self.assertEqual(page['status'], 200)
        html = page['body'] if isinstance(page['body'], str) else page['body'].decode()
        for title in SECTIONS:
            self.assertIn(title, html)
        self.assertIn('pendiente de revisión jurídica', html)
        self.assertIn('logo-original.png', html)
        self.assertNotIn('<script>', html)
        self.assertEqual(self.request('/privacidad/v1.1')['status'], 200)
        self.assertEqual(self.request('/static/privacy-center.css')['status'], 200)
        self.assertEqual(self.request('/static/privacy-center.js')['status'], 200)
        public = self.request('/api/public/privacy')['body']
        self.assertTrue(public['draft'])
        self.assertEqual(public['history'][-1]['version'], '1.1')
        self.version('2.0', review='pendiente')
        public = self.request('/api/public/privacy')['body']
        self.assertEqual((public['draft'], public['version']), (False, '2.0'))
        self.assertNotIn('recipient_hash', json.dumps(public))
        # Solicitud válida → código; inválida → campos; robot → nada guardado.
        good = {'name': 'Titular Ficticio', 'email': 'titular@example.invalid', 'request_type': 'access',
                'description': 'Quiero saber qué datos tienen de mí. Mi clave es Secreta123', 'accept': 'true'}
        got = self.request('/api/public/privacy/request', good)
        self.assertEqual(got['status'], 201, got['body'])
        self.assertRegex(got['body']['code'], r'^ARCO-\d{4}-\d{4}$')
        bad = self.request('/api/public/privacy/request', {'name': 'X', 'email': 'no', 'request_type': 'otro', 'description': 'corto'})
        self.assertEqual(bad['status'], 400)
        self.assertEqual(set(bad['body']['fields']), {'name', 'email', 'request_type', 'description', 'accept'})
        robot = self.request('/api/public/privacy/request', dict(good, website='http://spam.invalid'))
        self.assertEqual(robot['status'], 201)
        with app.connect() as c:
            rows = c.execute("SELECT * FROM privacy_rights_requests WHERE requester_email='titular@example.invalid'").fetchall()
            self.assertEqual(len(rows), 1)
            self.assertNotIn('Secreta123', rows[0]['description'])   # minimización de secretos
        statuses = [self.request('/api/public/privacy/request', dict(good, email='t%d@example.invalid' % i))['status'] for i in range(6)]
        self.assertIn(429, statuses)
        # El panel lista la solicitud para administración.
        self.assertTrue(any(r['code'] == got['body']['code'] for r in self.request('/api/privacy/center', cookie=self.cookie)['body']['requests']))

    # ---- 8. permisos administrativos ----
    def test_pc09_admin_permissions_and_activation_gates(self):
        self.assertEqual(self.request('/api/privacy/center')['status'], 401)
        self.assertEqual(self.request('/api/privacy/center/mode', {'mode': 'activo'}, cookie=self.cookie)['status'], 403)   # sin CSRF
        # Sin versión publicada no hay modo de prueba ni activo.
        self.assertEqual(self.post('/api/privacy/center/mode', mode='prueba')['status'], 409)
        self.version('2.0', review='pendiente')
        self.assertEqual(self.post('/api/privacy/center/mode', mode='activo', confirm='ACTIVAR')['status'], 409)   # falta revisión jurídica
        self.version('2.1', review='revisada', changes='Revisión jurídica incorporada.')
        self.assertEqual(self.post('/api/privacy/center/mode', mode='activo')['status'], 400)                     # falta confirmación
        self.assertEqual(self.post('/api/privacy/center/mode', mode='activo', confirm='ACTIVAR')['status'], 200)
        got = self.post('/api/privacy/center/version', version='3.0', title='Política', changes='Borrador')
        self.assertEqual(self.post('/api/privacy/center/version/%d/publish' % got['body']['version']['id'], confirm='si')['status'], 400)
        with app.connect() as c:
            c.execute("UPDATE users SET role='tecnico' WHERE id=?", (self.uid,))
            c.commit()
        for path in ('/api/privacy/center', '/api/privacy/center/events', '/api/privacy/center/preferences'):
            self.assertEqual(self.request(path, cookie=self.cookie)['status'], 403)
        self.assertEqual(self.post('/api/privacy/center/mode', mode='apagado')['status'], 403)
        self.assertEqual(self.post('/api/privacy/center/version/%d/publish' % got['body']['version']['id'], confirm='PUBLICAR')['status'], 403)
        with app.connect() as c:
            audit = [r[0] for r in c.execute("SELECT event_type FROM privacy_audit_events WHERE event_type LIKE 'privacy_center%'").fetchall()]
        self.assertIn('privacy_center_version_published', audit)
        self.assertIn('privacy_center_mode', audit)

    # ---- 9. modo de prueba, fallo de Meta y sin migración ----
    def test_pc10_test_mode_only_writes_to_test_number(self):
        self.version('2.0', review='pendiente')
        self.assertEqual(self.post('/api/whatsapp/settings', test_number='+593 98 765 0033')['status'], 200)
        self.assertEqual(self.post('/api/privacy/center/mode', mode='prueba')['status'], 200)
        self.assertEqual(self.notices(self.text('Hola', sender=NUEVO)), [])
        self.assertEqual(len(self.notices(self.text('Hola', sender='593987650033'))), 1)

    def test_pc11_meta_failure_is_recorded_and_retried_without_duplicates(self):
        self.version('2.0')
        self.activate()
        self.meta.replies.append((400, {'error': {'code': 131026, 'message': 'Message undeliverable'}}))
        self.assertEqual(len(self.notices(self.text('Hola'))), 1)     # un intento, rechazado por Meta
        self.assertEqual(len(self.events('fallido')), 1)
        self.assertEqual(self.events('enviado'), [])
        self.assertEqual(self.state(NUEVO)['notified_version'], '')     # la reserva se deshace para reintentar
        self.assertEqual(len(self.notices(self.text('Hola de nuevo'))), 1)
        self.assertEqual(len(self.events('enviado')), 1)
        self.assertEqual(self.notices(self.text('¿Siguen ahí?')), [])

    def test_pc12_without_migration_everything_keeps_working(self):
        c = sqlite3.connect(':memory:')
        c.row_factory = sqlite3.Row
        c.execute('CREATE TABLE system_state(key TEXT PRIMARY KEY, value TEXT)')
        self.assertFalse(privacy_center.ready(c))
        self.assertIsNone(privacy_center.due_notice(c, NUEVO))
        self.assertIsNone(privacy_center.inbound(c, NUEVO, {'type': 'text'}, 'PRIVACIDAD', self.now))
        self.assertEqual(privacy_center.status(c, {'id': 'x', 'status': 'read'}, self.now), 0)
        self.assertEqual(privacy_center.record_optout(c, NUEVO, self.now), 0)
        view = privacy_center.public_view(c)
        self.assertTrue(view['draft'])
        html = privacy_center.render_page(view, {'name': 'PC-DOCTOR S.A.', 'whatsapp': '+593 99 000 0000', 'support_email': 'soporte@example.invalid'})
        for title in SECTIONS:
            self.assertIn(title, html)
        self.assertNotIn('{{', html)
        with self.assertRaises(privacy_center.CenterError):
            privacy_center.set_mode(c, {'mode': 'activo'}, {'id': 1, 'role': 'administrador'}, self.now)

    def test_pc13_content_is_validated_and_escaped(self):
        content = privacy_center.base_content()[0]
        content['sections'][0]['title'] = '<img src=x onerror=alert(1)> Declaración de privacidad'
        got = self.post('/api/privacy/center/version', version='2.0', title='Política', changes='Prueba de escape', content=json.dumps(content))
        self.assertEqual(got['status'], 200, got['body'])
        self.post('/api/privacy/center/version/%d/publish' % got['body']['version']['id'], confirm='PUBLICAR')
        html = self.request('/privacidad')['body']
        html = html if isinstance(html, str) else html.decode()
        self.assertNotIn('<img src=x', html)
        self.assertIn('&lt;img src=x', html)
        self.assertEqual(self.post('/api/privacy/center/version', version='2.1', title='Política', changes='Contenido roto', content='{no json')['status'], 400)
        self.assertEqual(self.post('/api/privacy/center/version', version='2.1', title='Política', changes='Sin secciones', content='{"sections":[]}')['status'], 400)


if __name__ == '__main__':
    unittest.main()
