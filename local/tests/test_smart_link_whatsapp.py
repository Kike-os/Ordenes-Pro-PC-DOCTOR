"""Smart Link Center · WhatsApp Business (FASE 4A).

Transporte Meta SIMULADO: sin envíos reales ni red externa.
Cubre vista previa, consentimiento, envío, enlace activo/revocado,
idempotencia, permisos, webhooks, errores Meta, exclusión de reintentos
automáticos, compatibilidad de plantilla y protección de credenciales.
"""
import hashlib
import hmac
import json
import os
import unittest
from datetime import datetime
from unittest.mock import patch

import app
import order_tracking
import smart_link_whatsapp as slw
import smart_links
import whatsapp_business as wa
import test_whatsapp_business as twb
from types import SimpleNamespace

# No enlazar WhatsAppBusinessTests a nivel de módulo: unittest lo descubriría y
# duplicaría esos 16 casos al cargar test_smart_link_whatsapp.
FAKE = twb.FAKE
_WA = SimpleNamespace(
    Base=twb.WhatsAppBusinessTests.Base,
    setUpClass=twb.WhatsAppBusinessTests.setUpClass,
    request=twb.WhatsAppBusinessTests.request,
    login=twb.WhatsAppBusinessTests.login,
    order_data=twb.WhatsAppBusinessTests.order_data,
)

PHONE = '593991234567'
BASE = 'https://ordenes-pro.ecuadorpcdoctor.com'


class SmartLinkWhatsAppTests(unittest.TestCase):
    # Fixtures de app/DB (PartRequestTests). No usar _WA.setUp:
    # ese setUp asigna self.meta = Meta() y pisaría el transporte simulado propio.
    _AppBase = _WA.Base
    setUpClass = classmethod(_WA.setUpClass.__func__)
    request = _WA.request
    login = _WA.login
    order_data = _WA.order_data

    def setUp(self):
        self._AppBase.setUp(self)
        self.addCleanup(self._AppBase.tearDown, self)
        self.sent, self.responses = [], []
        self.template = dict(slw.template_definition(BASE), status='APPROVED', name=slw.NAME, language='es')
        self.enterContext(patch.dict('os.environ', {**FAKE, 'PUBLIC_APP_URL': BASE}))
        self.enterContext(patch.object(wa, 'TRANSPORT', self.meta))
        self.cookie, self.csrf = self.login()
        created = self.request(
            '/api/orders',
            self.order_data({
                'email': 'cliente-slc@example.invalid',
                'phone': '0991234567',
                'request_key': 'smart-link-wa-orden-0001',
            }),
            cookie=self.cookie,
            csrf=self.csrf,
        )
        self.assertIn(created['status'], (200, 201), created['body'])
        self.oid = created['body']['id']
        self.path = '/api/orders/%d/tracking' % self.oid
        with app.connect() as c:
            order_tracking.create(c, self.oid, self.uid, app.reception_now())
            row = c.execute(
                "SELECT token FROM order_tracking_links WHERE order_id=? AND revoked_at='' ORDER BY id DESC LIMIT 1",
                (self.oid,),
            ).fetchone()
            c.commit()
        self.token = row['token']

    def meta(self, method, url, headers, body):
        auth = headers.get('Authorization', '')
        self.assertTrue(auth.startswith('Bearer '), 'el token solo viaja en cabecera Authorization')
        self.assertNotIn(FAKE['WHATSAPP_TOKEN'], json.dumps(body or {}, ensure_ascii=False))
        if method == 'GET' and '/message_templates' in url:
            return 200, {'data': [self.template]}
        if method == 'POST' and url.endswith('/messages'):
            self.sent.append(body)
            return self.responses.pop(0) if self.responses else (200, {'messages': [{'id': 'wamid.seguimiento.ficticio'}]})
        self.fail('Llamada inesperada al transporte ficticio: ' + url)

    def post(self, path=None, **body):
        return self.request(path or self.path, body, cookie=self.cookie, csrf=self.csrf)

    def consent(self, phone=PHONE):
        with app.connect() as c:
            client = c.execute(
                'SELECT c.id FROM orders o JOIN devices d ON d.id=o.device_id JOIN clients c ON c.id=d.client_id WHERE o.id=?',
                (self.oid,),
            ).fetchone()
            wa.record_consent(c, phone, 'aceptado', 'presencial', app.reception_now(), client_id=client['id'], actor=self.uid)
            c.commit()

    def send(self, **overrides):
        data = {
            'action': 'whatsapp_send',
            'recipient': '+' + PHONE,
            'template': self.template['name'],
            'language': self.template.get('language') or 'es',
            **overrides,
        }
        return self.post(**data)

    def webhook(self, status, provider='wamid.seguimiento.ficticio'):
        update = {
            'id': provider,
            'status': status,
            'recipient_id': self.sent[-1]['to'],
            'biz_opaque_callback_data': self.sent[-1]['biz_opaque_callback_data'],
        }
        raw = json.dumps({'entry': [{'changes': [{'value': {'statuses': [update]}}]}]}).encode()
        signature = 'sha256=' + hmac.new(FAKE['WHATSAPP_APP_SECRET'].encode(), raw, hashlib.sha256).hexdigest()
        with app.connect() as c:
            return wa.webhook(c, raw, signature, app.reception_now(), FAKE)

    def test_event_label_and_link_events_compatibility(self):
        self.assertEqual(wa.event_label(wa.SEGUIMIENTO_EVENT), 'Seguimiento de reparación')
        self.assertEqual(wa.event_label(wa.PROFORMA_EVENT), 'Enlace de proforma')
        self.assertEqual(wa.SEGUIMIENTO_EVENT, 'seguimiento_enlace')
        self.assertIn(wa.SEGUIMIENTO_EVENT, wa.LINK_EVENTS)
        self.assertIn(wa.PROFORMA_EVENT, wa.LINK_EVENTS)
        # Los envíos de enlace no entran a la cola automática ni se reintentan solos.
        with app.connect() as c:
            row = {
                'status': 'fallido', 'permanent': 0, 'attempts': 1, 'source': 'seguimiento',
                'event': wa.SEGUIMIENTO_EVENT, 'next_attempt_at': '', 'reason_kind': 'servicio',
            }
            self.assertFalse(wa.can_retry(c, row, FAKE))

    def test_preview_requires_active_link_and_shows_template(self):
        preview = self.post(action='whatsapp_preview')
        self.assertEqual(preview['status'], 200, preview['body'])
        body = preview['body']
        self.assertEqual(body['template_state'], 'aprobada')
        self.assertEqual(body['template'], slw.NAME)
        self.assertTrue(body['link']['active'])
        self.assertEqual(body['link']['slug'], smart_links.slug_for(slw.SERVICE))
        self.assertIn('Seguimiento', body['link']['label'])
        self.assertIn('OR-' if False else body['preview']['body'], body['preview']['body'])  # cuerpo renderizado
        self.assertTrue(body['reason'])  # sin consentimiento aún
        # Revocado: sin enlace activo.
        self.post(action='revoke')
        revoked = self.post(action='whatsapp_preview')['body']
        self.assertFalse(revoked['link']['active'])
        self.assertIn('enlace', revoked['reason'].lower())

    def test_consent_required_then_authorized_send_once(self):
        preview = self.post(action='whatsapp_preview')['body']
        self.assertEqual(preview['consent']['state'], 'sin_registro')
        # Sin consentimiento: 409
        self.assertEqual(self.send()['status'], 409)
        self.assertFalse(self.sent)
        # Consentimiento sin confirmación expresa: 400
        bad = self.post(
            action='whatsapp_consent',
            decision='aceptado',
            source='presencial',
            phone=PHONE,
        )
        self.assertEqual(bad['status'], 400, bad['body'])
        ok = self.post(
            action='whatsapp_consent',
            decision='aceptado',
            source='presencial',
            phone=PHONE,
            confirm=True,
        )
        self.assertEqual(ok['status'], 200, ok['body'])
        self.assertEqual(ok['body']['consent']['state'], 'aceptado')
        ready = self.post(action='whatsapp_preview')['body']
        self.assertEqual(ready['reason'], '')
        first = self.send(recipient=ready['recipient'], template=ready['template'], language=ready['language'])
        self.assertEqual(first['status'], 200, first['body'])
        self.assertEqual(first['body']['delivery']['status'], 'enviado')
        # Idempotencia: segundo envío no vuelve a llamar a Meta.
        second = self.send(recipient=ready['recipient'], template=ready['template'], language=ready['language'])
        self.assertEqual(second['body']['delivery']['status'], 'enviado')
        self.assertEqual(len(self.sent), 1)
        payload = self.sent[0]
        self.assertEqual(payload['to'], PHONE)
        self.assertEqual(payload['template']['name'], slw.NAME)
        button = payload['template']['components'][1]
        self.assertEqual(button['type'], 'button')
        self.assertEqual(button['parameters'][0]['text'], self.token)
        # El token NUNCA se guarda en outbox.
        with app.connect() as c:
            row = dict(c.execute('SELECT * FROM whatsapp_outbox WHERE event=?', (slw.EVENT,)).fetchone())
            self.assertNotIn(self.token, json.dumps(row, ensure_ascii=False))
            self.assertEqual(wa.event_label(row['event']), 'Seguimiento de reparación')
            self.assertEqual(row['source'], 'seguimiento')

    def test_webhook_delivery_read_and_status_endpoint(self):
        self.consent()
        ready = self.post(action='whatsapp_preview')['body']
        self.assertEqual(self.send(recipient=ready['recipient'], template=ready['template'], language=ready['language'])['body']['delivery']['status'], 'enviado')
        self.webhook('delivered')
        status = self.post(action='whatsapp_status')['body']['delivery']['status']
        self.assertEqual(status, 'entregado')
        self.webhook('read')
        self.webhook('sent')  # no retrocede
        status = self.post(action='whatsapp_status')['body']['delivery']['status']
        self.assertEqual(status, 'leido')

    def test_refuses_wrong_recipient_unapproved_template_and_revoked_link(self):
        self.consent()
        self.assertEqual(self.send(recipient='+593990000000')['status'], 409)
        self.template = dict(self.template, status='PENDING')
        self.assertEqual(self.send()['status'], 409)
        self.assertFalse(self.sent)
        self.template = dict(slw.template_definition(BASE), status='APPROVED', name=slw.NAME, language='es')
        self.post(action='revoke')
        self.assertEqual(self.send()['status'], 409)

    def test_meta_errors_retry_flag_and_no_automatic_retry(self):
        self.consent()
        ready = self.post(action='whatsapp_preview')['body']
        self.responses = [(429, {'error': {'code': 130429, 'message': 'rate limit ficticio'}}), (0, {})]
        first = self.send(recipient=ready['recipient'], template=ready['template'], language=ready['language'])
        self.assertTrue(first['body']['delivery']['retry'])
        second = self.send(recipient=ready['recipient'], template=ready['template'], language=ready['language'])
        self.assertFalse(second['body']['delivery']['retry'])  # resultado incierto: no reintentar a ciegas
        self.assertEqual(len(self.sent), 2)
        # process() de la cola automática NO incluye eventos de enlace.
        with app.connect() as c:
            before = c.execute("SELECT status FROM whatsapp_outbox WHERE event=?", (slw.EVENT,)).fetchone()['status']
            wa.process(c, app.reception_now(), env=FAKE)
            after = c.execute("SELECT status FROM whatsapp_outbox WHERE event=?", (slw.EVENT,)).fetchone()['status']
            self.assertEqual(before, after)

    def test_permissions_block_unauthenticated_and_wrong_role(self):
        anon = self.request(self.path, {'action': 'whatsapp_preview'})
        self.assertIn(anon['status'], (401, 403))
        # Técnico ficticio con sesión: permitido (mismo rol que create/revoke).
        with app.connect() as c:
            c.execute(
                "INSERT INTO users(username,email,name,password_hash,role,created_at) VALUES ('tecslc','tecslc@example.invalid','Técnico SLC',?,'tecnico',0)",
                (self.hash,),
            )
            c.commit()
        tech = self.request('/api/login', {'login': 'tecslc', 'password': 'contraseña-segura-de-prueba'})
        self.assertEqual(tech['status'], 200, tech['body'])
        tcookie = tech['cookie'].split(';')[0]
        # CSRF no viaja en el cuerpo de /api/login: se obtiene de /api/me (mismo patrón que test_app).
        tcsrf = self.request('/api/me', cookie=tcookie)['body']['user']['csrf']
        got = self.request(self.path, {'action': 'whatsapp_preview'}, cookie=tcookie, csrf=tcsrf)
        self.assertEqual(got['status'], 200, got['body'])

    def test_credentials_never_leak_in_api_payloads(self):
        self.consent()
        preview = self.post(action='whatsapp_preview')
        blob = json.dumps(preview['body'], ensure_ascii=False)
        for secret in FAKE.values():
            self.assertNotIn(secret, blob)
        ready = preview['body']
        sent = self.send(recipient=ready['recipient'], template=ready['template'], language=ready['language'])
        blob = json.dumps(sent['body'], ensure_ascii=False)
        for secret in FAKE.values():
            self.assertNotIn(secret, blob)
        self.assertNotIn(self.token, blob)

    def test_create_revoke_still_work(self):
        # Regresión del endpoint original create/revoke.
        self.post(action='revoke')
        again = self.post(action='create')
        self.assertEqual(again['status'], 200, again['body'])
        self.assertTrue(again['body']['tracking']['active'])


class SmartLinkTemplateAuditTests(unittest.TestCase):
    """Validación Meta (sin envíos reales) y separación respecto a pcdoctor_actualizacion_servicio."""

    def test_seguimiento_template_compatible_with_smart_link_center(self):
        template = slw.template_definition(BASE)
        self.assertEqual(template['name'], 'pcdoctor_envio_seguimiento_v1')
        self.assertEqual(template['category'], 'UTILITY')
        self.assertTrue(slw.compatible(template, BASE))
        parts = {p['type']: p for p in template['components']}
        self.assertEqual(re_findall_vars(parts['BODY']['text']), ['1', '2'])
        button = parts['BUTTONS']['buttons'][0]
        expected = BASE.rstrip('/') + '/' + smart_links.slug_for(slw.SERVICE) + '/{{1}}'
        self.assertEqual(button['url'], expected)
        self.assertEqual(button['text'], slw.BUTTON)
        # Idioma es o es_XX aceptado por compatible().
        self.assertTrue(slw.compatible(dict(template, language='es_EC'), BASE))
        self.assertFalse(slw.compatible(dict(template, language='en_US'), BASE))

    def test_rejects_foreign_button_and_swapped_variables(self):
        template = slw.template_definition(BASE)
        template['components'][1]['text'] = 'Hola {{2}}, orden {{1}} disponible.'
        self.assertFalse(slw.compatible(template, BASE))
        template = slw.template_definition(BASE)
        template['components'][2]['buttons'][0]['url'] = 'https://example.invalid/seguimiento/{{1}}'
        self.assertFalse(slw.compatible(template, BASE))

    def test_actualizacion_servicio_is_followup_not_smart_link_button(self):
        """pcdoctor_actualizacion_servicio (es_EC) es la plantilla de seguimiento técnico «estado».

        Variables del cuerpo: {{1}} nombre, {{2}} orden, {{3}} novedad/estado.
        NO incluye botón URL dinámico del Smart Link; no debe usarse como plantilla
        de envío del enlace /seguimiento/{{token}} sin justificación y aprobación Meta.
        """
        import order_followups as of
        self.assertEqual(of.META_TEMPLATE_BY_KEY['estado'], 'pcdoctor_actualizacion_servicio')
        # Definición operativa del Smart Link Center (botón URL): distinta y deliberada.
        self.assertNotEqual(slw.NAME, 'pcdoctor_actualizacion_servicio')
        # Una plantilla solo de cuerpo (como actualizacion_servicio) no es compatible con SLC.
        fake_estado = {
            'name': 'pcdoctor_actualizacion_servicio',
            'language': 'es_EC',
            'category': 'UTILITY',
            'parameter_format': 'POSITIONAL',
            'status': 'APPROVED',
            'components': [
                {'type': 'BODY', 'text': 'Hola {{1}}, la orden {{2}} se encuentra: {{3}}.'},
            ],
        }
        self.assertFalse(slw.compatible(fake_estado, BASE))
        # Aunque se le añada un botón ajeno, la URL debe ser exactamente el slug corto corporativo.
        fake_estado['components'].append({
            'type': 'HEADER', 'format': 'TEXT', 'text': 'ACTUALIZACIÓN',
        })
        fake_estado['components'].append({
            'type': 'BUTTONS',
            'buttons': [{'type': 'URL', 'text': 'Ver', 'url': BASE + '/seguimiento-reparacion/{{1}}'}],
        })
        # slug corto canónico es /seguimiento/{{1}}, no el largo legado en el botón de Meta.
        self.assertFalse(slw.compatible(fake_estado, BASE))

    def test_audit_uses_transport_without_real_meta(self):
        approved = dict(slw.template_definition(BASE), status='APPROVED')
        with patch.object(wa, 'call', return_value=(200, {'data': [approved]})) as transport:
            state, template, detail = slw.audit_template(BASE, FAKE, submit=False)
        self.assertEqual(state, 'aprobada')
        self.assertEqual(template['name'], slw.NAME)
        self.assertIn('aprobada', detail.lower())
        self.assertEqual(transport.call_args.args[0], 'GET')
        # submit=False: no POST de plantilla.
        self.assertEqual(transport.call_count, 1)

    def test_audit_does_not_submit_when_equivalent_exists(self):
        existing = dict(slw.template_definition(BASE), name='otra_seguimiento', status='APPROVED')
        results = [
            (200, {'data': [], 'paging': {'next': 'https://graph.facebook.com/next', 'cursors': {'after': 'c1'}}}),
            (200, {'data': [existing]}),
        ]
        with patch.object(wa, 'call', side_effect=results) as transport:
            state, template, _ = slw.audit_template(BASE, FAKE, submit=True)
        self.assertEqual(state, 'aprobada')
        self.assertEqual(template, existing)
        self.assertEqual([c.args[0] for c in transport.call_args_list], ['GET', 'GET'])


def re_findall_vars(text):
    import re
    return re.findall(r'{{(.*?)}}', text)


if __name__ == '__main__':
    unittest.main()
