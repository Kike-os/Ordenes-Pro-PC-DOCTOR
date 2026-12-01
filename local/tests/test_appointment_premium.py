"""Appointment Management Premium 2.0: WhatsApp directo (Meta simulado), correo, ADI y centro de comunicaciones. Datos ficticios."""
import hashlib
import hmac
import json
import sqlite3
import unittest
from datetime import datetime, timedelta
from types import SimpleNamespace
from unittest.mock import patch

import app
import appointment_mail
import appointment_whatsapp as aw
import appointments
import mail_pro
import no_show
import test_app
import test_whatsapp_business as twb
import whatsapp_business as wa

FAKE, BASE, PHONE = twb.FAKE, 'https://ordenes-pro.ecuadorpcdoctor.com', '593991234567'
CFG = {'username': 'taller@example.invalid', 'password': 'x', 'smtp_host': 'smtp.invalid', 'smtp_port': 465}
APP = SimpleNamespace(**{k: getattr(test_app.SecurityTests, k) for k in ('setUp', 'tearDown', 'request', 'login')}, setUpClass=test_app.SecurityTests.setUpClass)


class Base(unittest.TestCase):
    setUpClass = classmethod(test_app.SecurityTests.setUpClass.__func__)
    request, login = APP.request, APP.login

    def setUp(self):
        APP.setUp(self)
        self.addCleanup(APP.tearDown, self)
        self.enterContext(patch.dict('os.environ', {**FAKE, 'PUBLIC_APP_URL': BASE}))
        self.enterContext(patch.object(wa, 'TRANSPORT', self.meta))
        self.sent, self.responses, self.catalog_code = [], [], 200
        self.templates = [dict(aw.template_definition(k, BASE), status='APPROVED') for k in aw.KINDS]
        self.cookie, self.csrf = self.login()
        self.now = app.reception_now()

    def meta(self, method, url, headers, body):
        self.assertNotIn(FAKE['WHATSAPP_TOKEN'], json.dumps(body or {}))
        if method == 'GET' and '/message_templates' in url:
            return self.catalog_code, {'data': self.templates}
        if method == 'POST' and url.endswith('/messages'):
            self.sent.append(body)
            return self.responses.pop(0) if self.responses else (200, {'messages': [{'id': 'wamid.cita.%d' % len(self.sent)}]})
        self.fail('Llamada inesperada: ' + url)

    def make(self, status='confirmada', hours=72, consent=1, phone='+593991234567', email='cliente@example.invalid', name='Ana Ficticia'):
        start = appointments.stamp(self.now + timedelta(hours=hours))
        with app.connect() as c:
            n = c.execute('SELECT COUNT(*) FROM appointments').fetchone()[0]
            aid = c.execute("INSERT INTO appointments(public_code,manage_token_hash,customer_name,identification,phone,email,device_type,brand,model,service_code,description,notes,starts_at,duration_minutes,status,"
                            "privacy_consent,communications_consent,created_at,updated_at) SELECT ?,?,?,'',?,?,'portatil','HP','X',code,'No enciende','',?,60,?,1,?,?,? FROM appointment_services LIMIT 1",
                            ('CIT-FICTICIA-%d' % n, 'h%d' % n, name, phone, email, start, status, consent, appointments.stamp(self.now), appointments.stamp(self.now))).lastrowid
            c.commit()
        return aid

    def post(self, aid, **body):
        return self.request('/api/appointments/%d' % aid, body, cookie=self.cookie, csrf=self.csrf)

    def preview(self, aid):
        out = self.post(aid, action='wa_preview')
        self.assertEqual(out['status'], 200, out['body'])
        return out['body']

    def kind(self, aid, kind):
        return next(k for k in self.preview(aid)['kinds'] if k['kind'] == kind)

    def send(self, aid, kind, **extra):
        return self.post(aid, **{'action': 'wa_send', 'kind': kind, 'recipient': '+' + PHONE, 'template': aw.name_of(kind), 'language': 'es', **extra})

    def webhook(self, status, provider='wamid.cita.1', **extra):
        raw = json.dumps({'entry': [{'changes': [{'value': {'statuses': [dict({'id': provider, 'status': status, 'recipient_id': PHONE}, **extra)]}}]}]}).encode()
        sign = 'sha256=' + hmac.new(FAKE['WHATSAPP_APP_SECRET'].encode(), raw, hashlib.sha256).hexdigest()
        with app.connect() as c:
            out = wa.webhook(c, raw, sign, self.now)
            c.commit()
        return out

    def detail(self, aid):
        return self.request('/api/appointments/%d' % aid, cookie=self.cookie)['body']['appointment']


class DirectWhatsAppTests(Base):
    def test_preview_uses_only_approved_templates_and_hides_private_data(self):
        aid = self.make()
        info = self.preview(aid)
        self.assertEqual((info['recipient'], info['reason'], info['template_state']), ('+' + PHONE, '', 'verificado'))
        k = self.kind(aid, 'confirmacion')
        self.assertEqual(k['blocked'], '')
        self.assertIn('Ana', k['templates'][0]['preview']['body'])
        self.assertIn('CIT-FICTICIA-0', k['templates'][0]['preview']['body'])
        self.assertIn('No corresponde', self.kind(aid, 'cancelacion')['blocked'])
        self.assertNotIn(FAKE['WHATSAPP_TOKEN'], json.dumps(info))
        for state in ('PENDING', 'REJECTED', 'PAUSED'):
            for t in self.templates:
                t['status'] = state
            blocked = self.kind(aid, 'confirmacion')['blocked']
            self.assertIn('bloqueado', blocked)
            self.assertIn(state, blocked)
            self.assertEqual(self.send(aid, 'confirmacion')['status'], 409)
        self.assertEqual(self.sent, [])

    def test_incompatible_templates_are_never_offered(self):
        good = aw.template_definition('confirmacion', BASE)
        self.assertTrue(aw.compatible(good, 'confirmacion', BASE))
        body = lambda text: dict(good, components=[{'type': 'BODY', 'text': text}])
        for bad in (dict(good, category='MARKETING'), dict(good, language='en_US'), dict(good, parameter_format='NAMED'), body('Hola {{1}} {{2}}'), body('Hola {{2}} {{1}} {{3}}'), body('Hola {{1}} {{2}} {{3}} {{4}}'),
                    dict(good, components=good['components'] + [{'type': 'HEADER', 'format': 'IMAGE'}]), dict(good, components=good['components'] + [{'type': 'CAROUSEL'}]),
                    dict(good, components=good['components'] + [{'type': 'BUTTONS', 'buttons': [{'type': 'URL', 'text': 'x', 'url': 'https://otro.invalid/{{1}}'}]}])):
            self.assertFalse(aw.compatible(bad, 'confirmacion', BASE), bad)
        link = aw.template_definition('enlace', BASE)
        self.assertTrue(aw.compatible(link, 'enlace', BASE))
        self.assertFalse(aw.compatible(aw.template_definition('confirmacion', BASE), 'enlace', BASE))
        evil = json.loads(json.dumps(link).replace(BASE, 'https://otro.invalid'))
        self.assertFalse(aw.compatible(evil, 'enlace', BASE))

    def test_send_once_accepted_is_not_delivered_and_webhook_advances(self):
        aid = self.make()
        out = self.send(aid, 'confirmacion')
        self.assertEqual(out['status'], 200, out['body'])
        self.assertEqual(out['body']['delivery']['label'], 'Aceptado por Meta')
        self.assertEqual(self.sent[0]['template']['name'], 'pcdoctor_cita_confirmacion_v1')
        self.assertEqual([p['text'] for p in self.sent[0]['template']['components'][0]['parameters']][1], 'CIT-FICTICIA-0')
        again = self.send(aid, 'confirmacion')
        self.assertTrue(again['body']['delivery']['duplicate'])
        self.assertEqual(len(self.sent), 1)
        label = lambda: next(m for m in self.detail(aid)['communications'] if m['channel'] == 'whatsapp')['status_label']
        self.assertEqual(label(), 'Aceptado por Meta')
        for status, expected in (('sent', 'Enviado'), ('delivered', 'Entregado'), ('read', 'Leído'), ('delivered', 'Leído')):
            self.webhook(status)
            self.assertEqual(label(), expected)
        self.assertEqual(self.webhook('read', provider='desconocido'), 0)

    def test_failed_webhook_and_controlled_retry(self):
        aid = self.make()
        self.responses = [(500, {'error': {'code': 131000}})]
        out = self.send(aid, 'confirmacion')['body']['delivery']
        self.assertEqual((out['status'], out['retry']), ('fallido', False))   # no se sabe si Meta lo aceptó: no se repite a ciegas
        self.assertEqual(self.send(aid, 'confirmacion')['status'], 409)
        other = self.make()
        self.responses = [(400, {'error': {'code': 130429}})]
        self.assertTrue(self.send(other, 'confirmacion')['body']['delivery']['retry'])
        self.assertEqual(self.send(other, 'confirmacion')['body']['delivery']['status'], 'enviado')
        with app.connect() as c:
            self.assertEqual(c.execute("SELECT COUNT(*) FROM whatsapp_outbox WHERE appointment_id=?", (other,)).fetchone()[0], 1)
        third = self.make()
        self.send(third, 'confirmacion')
        self.webhook('failed', provider='wamid.cita.%d' % len(self.sent), errors=[{'code': 131026, 'title': 'x'}])
        self.assertEqual(next(m for m in self.detail(third)['communications'] if m['channel'] == 'whatsapp')['status'], 'fallido')

    def test_lost_answer_is_recovered_by_the_webhook(self):
        aid = self.make()
        self.responses = [(0, {})]
        self.assertEqual(self.send(aid, 'confirmacion')['body']['delivery']['status'], 'fallido')
        with app.connect() as c:
            key = c.execute('SELECT dedupe_key FROM whatsapp_outbox WHERE appointment_id=?', (aid,)).fetchone()[0]
        self.webhook('delivered', provider='wamid.perdido', biz_opaque_callback_data=key)
        self.assertEqual(next(m for m in self.detail(aid)['communications'] if m['channel'] == 'whatsapp')['status'], 'entregado')

    def test_consent_optout_phone_and_permissions(self):
        no = self.make(consent=0)
        self.assertIn('no autorizó', self.preview(no)['reason'])
        self.assertEqual(self.send(no, 'confirmacion')['status'], 409)
        bad = self.make(phone='022345678')
        self.assertIn('celular válido', self.preview(bad)['reason'])
        ok = self.make()
        with app.connect() as c:
            wa.record_consent(c, PHONE, 'rechazado', 'baja', self.now)
            c.commit()
        self.assertIn('no recibir', self.preview(ok)['reason'])
        self.assertEqual(self.send(ok, 'confirmacion')['status'], 409)
        self.assertEqual(self.sent, [])
        with app.connect() as c:
            c.execute("UPDATE users SET role='tecnico'")
            c.commit()
        for action in ('wa_preview', 'wa_send', 'wa_status'):
            self.assertEqual(self.post(ok, action=action, kind='confirmacion')['status'], 403)

    def test_changed_recipient_or_template_is_rejected(self):
        aid = self.make()
        for extra in ({'recipient': '+593990000000'}, {'template': 'otra'}, {'language': 'es_MX'}):
            self.assertEqual(self.send(aid, 'confirmacion', **extra)['status'], 409)
        self.assertEqual(self.send(aid, 'inventado')['status'], 400)
        self.assertEqual(self.sent, [])

    def test_reschedule_link_is_private_single_and_revoked_when_rejected(self):
        aid = self.make(status='no_asistio', hours=-3)
        out = self.send(aid, 'enlace')
        self.assertEqual(out['status'], 200, out['body'])
        token = self.sent[0]['template']['components'][1]['parameters'][0]['text']
        with app.connect() as c:
            self.assertEqual(no_show.find(c, token, self.now)[0], 'ok')
            dump = json.dumps([tuple(r) for t in ('whatsapp_outbox', 'appointment_events', 'audit', 'appointment_reschedule_links') for r in c.execute('SELECT * FROM ' + t)], default=str)
        self.assertNotIn(token, dump)
        self.assertNotIn(token, json.dumps(out['body']) + json.dumps(self.detail(aid)))
        self.assertEqual(self.send(aid, 'enlace')['status'], 409)
        other = self.make(status='no_asistio', hours=-3)
        self.responses = [(400, {'error': {'code': 132001}})]
        self.assertEqual(self.send(other, 'enlace')['body']['delivery']['status'], 'fallido')
        token = self.sent[-1]['template']['components'][1]['parameters'][0]['text']
        with app.connect() as c:
            self.assertEqual(no_show.find(c, token, self.now)[0], 'invalid')

    def test_automatic_queue_never_takes_direct_messages_nor_repeats_them(self):
        aid = self.make()
        self.responses = [(400, {'error': {'code': 130429}})]
        self.send(aid, 'confirmacion')
        with app.connect() as c:
            nid = c.execute('SELECT id FROM whatsapp_outbox WHERE appointment_id=?', (aid,)).fetchone()[0]
            c.execute("UPDATE whatsapp_outbox SET next_attempt_at='2000-01-01' WHERE id=?", (nid,))
            self.assertNotIn(nid, wa.due_ids(c, self.now))
            self.assertFalse(wa.can_retry(c, c.execute('SELECT * FROM whatsapp_outbox WHERE id=?', (nid,)).fetchone()))
            c.commit()
        other = self.make()
        with app.connect() as c:
            c.execute("INSERT INTO whatsapp_outbox(dedupe_key,event,appointment_id,status,created_at,updated_at) VALUES (?,'cita_confirmada',?,'entregado','2026','2026')", ('cita:%d:1:cita_confirmada' % other, other))
            g = c.execute('SELECT generation FROM appointments WHERE id=?', (other,)).fetchone()[0]
            c.execute('UPDATE whatsapp_outbox SET dedupe_key=? WHERE appointment_id=?', ('cita:%d:%d:cita_confirmada' % (other, g), other))
            c.commit()
        self.assertIn('automático', self.send(other, 'confirmacion')['body']['error'])

    def test_meta_unavailable_blocks_whatsapp_but_not_mail(self):
        self.catalog_code = 500
        aid = self.make()
        self.assertEqual(self.preview(aid)['template_state'], 'sin_verificar')
        self.assertEqual(self.send(aid, 'confirmacion')['status'], 409)
        with patch.object(mail_pro, 'configured', return_value=True), patch.object(mail_pro, 'settings', return_value=CFG), patch.object(mail_pro, 'deliver', return_value={'refused': {}, 'dsn': False, 'trace': []}):
            self.assertEqual(self.post(aid, action='resend_mail')['body']['mail'], 'sent')

    def test_every_kind_and_the_general_template(self):
        for kind, (_, states, *_rest) in aw.KINDS.items():
            aid = self.make(status=states[0], hours=-3 if states[0] == 'no_asistio' else 72)
            if kind == 'reactivada':
                with app.connect() as c:
                    c.execute("INSERT INTO appointment_events(appointment_id,event,created_at) VALUES (?,'reactivated','2026-12-01')", (aid,))
                    c.commit()
            with self.subTest(kind=kind):
                self.assertEqual(self.send(aid, kind)['status'], 200)
        general = dict(aw.template_definition('confirmacion', BASE), name='aviso_general', status='APPROVED')
        self.templates = [general]
        aid = self.make()
        with app.connect() as c:
            cfg = wa.settings(c)
        cfg = dict(cfg, general_template='aviso_general')
        with patch.object(wa, 'settings', return_value=cfg):
            k = self.kind(aid, 'confirmacion')
            self.assertTrue(k['templates'][0]['general'])
            self.assertIn('está confirmada', k['templates'][0]['preview']['body'])
            self.assertEqual(self.kind(aid, 'recordatorio')['templates'], [])   # 4.1: sin su plantilla propia no se usa la general
            self.assertEqual(self.kind(aid, 'enlace')['templates'], [])


class MailAndInsightTests(Base):
    def mail(self, aid, **patches):
        base = dict(configured=lambda *a: True, settings=lambda *a: CFG, deliver=lambda *a, **k: {'refused': {}, 'dsn': False, 'trace': []})
        base.update(patches)
        with patch.multiple(mail_pro, **base):
            return self.post(aid, action='resend_mail')['body']['mail']

    def reason(self, aid):
        return self.detail(aid)['mails'][0]['detail']

    def test_bad_address_is_explained_and_can_be_fixed(self):
        aid = self.make(email='a@[example.com')
        self.assertEqual(self.mail(aid), 'failed')
        self.assertIn('dirección de correo', self.reason(aid))
        out = self.post(aid, action='edit', name='Ana Ficticia', phone='+593991234567', email='ana..x@example.com', device_type='portatil', brand='HP', model='X', description='No enciende', notes='')
        self.assertIn('email', out['body']['fields'])
        out = self.post(aid, action='edit', name='Ana Ficticia', phone='+593991234567', email='ana@example.com', device_type='portatil', brand='HP', model='X', description='No enciende', notes='')
        self.assertEqual(out['status'], 200, out['body'])
        self.assertEqual(self.mail(aid), 'sent')

    def test_broken_signature_never_blocks_the_notice(self):
        aid = self.make()
        self.assertEqual(self.mail(aid, signature_part=lambda *a: (_ for _ in ()).throw(KeyError('firma')), load_signature=lambda *a: {'enabled': True}), 'sent')

    def test_database_failure_names_the_step_and_keeps_the_appointment(self):
        import mailing
        aid = self.make()
        with patch.object(mailing, 'archive', side_effect=sqlite3.OperationalError('stream was idle')):
            self.assertEqual(self.mail(aid), 'failed')
        self.assertIn('registro de la copia', self.reason(aid))
        self.assertNotIn('No se pudo preparar', self.reason(aid))
        self.assertEqual(self.detail(aid)['status'], 'confirmada')
        self.assertEqual(self.mail(aid), 'sent')
        self.assertEqual(self.mail(aid), 'sent')   # sin duplicar
        with app.connect() as c:
            self.assertEqual(c.execute('SELECT COUNT(*) FROM appointment_mail').fetchone()[0], 1)

    def test_insights_follow_real_facts(self):
        keys = lambda aid: {i['key'] for i in self.detail(aid)['insights']}
        self.assertIn('vencida', keys(self.make(hours=-5)))
        self.assertIn('contacto', keys(self.make(email='')))
        self.assertIn('consentimiento', keys(self.make(consent=0)))
        gone = self.make(status='no_asistio', hours=-30)
        self.assertIn('inasistencia', keys(gone))
        with app.connect() as c:
            row = c.execute('SELECT * FROM appointments WHERE id=?', (gone,)).fetchone()
            no_show.issue(c, row, self.now, no_show.settings(c), 'manual')
            c.commit()
        self.assertIn('enlace_vigente', keys(gone))
        with app.connect() as c:
            c.execute("UPDATE appointment_reschedule_links SET expires_at='2020-01-01T00:00:00-05:00'")
            c.commit()
        self.assertIn('enlace_vencido', keys(gone))
        with app.connect() as c:
            no_show.revoke(c, gone, self.now)
            c.commit()
        self.assertIn('enlace_revocado', keys(gone))
        self.assertIn('recomendacion', keys(self.make()))
        with app.connect() as c:
            found = aw.overview(c, self.now)
            import adi_exec
            items = {i['key'] for i in adi_exec.insights(c, self.now)['items']}
        self.assertTrue(found['vencidas'] and found['contacto'] and found['inasistencias'])
        self.assertIn('citas_vencidas', items)
        self.assertEqual(self.sent, [])   # ADI nunca envía

    def test_unified_center_has_channel_actor_and_no_tokens(self):
        aid = self.make()
        self.mail(aid)
        self.send(aid, 'confirmacion')
        rows = self.detail(aid)['communications']
        self.assertEqual({r['channel'] for r in rows}, {'correo', 'whatsapp'})
        for r in rows:
            for key in ('label', 'status', 'status_label', 'created_at', 'actor', 'detail'):
                self.assertIn(key, r)
        self.assertNotIn(PHONE, json.dumps(rows))


if __name__ == '__main__':
    unittest.main()
