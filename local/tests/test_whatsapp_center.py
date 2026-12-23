"""WhatsApp Business Center 4.1: motor único de plantillas, autorización, envío e historial. Meta simulada; datos ficticios."""
import json
import unittest
from datetime import timedelta
from unittest.mock import patch
from uuid import uuid4

import app
import appointment_whatsapp as aw
import order_tracking
import proforma_whatsapp as pw
import smart_link_whatsapp as slw
import test_app
import test_appointment_premium as tap
import whatsapp_business as wa
import whatsapp_center as wc

BASE, PHONE = tap.BASE, tap.PHONE


def simple(name, text='Hola {{1}}, orden {{2}}: {{3}}.', lang='es', **extra):
    return dict({'name': name, 'status': 'APPROVED', 'language': lang, 'category': 'UTILITY', 'parameter_format': 'POSITIONAL', 'components': [{'type': 'BODY', 'text': text}]}, **extra)


class Base(unittest.TestCase):
    setUpClass, setUp = classmethod(tap.Base.setUpClass.__func__), tap.Base.setUp
    request, login, meta, make = tap.Base.request, tap.Base.login, tap.Base.meta, tap.Base.make
    order_data = test_app.SecurityTests.order_data

    def post(self, action, module, ref, **extra):
        return self.request('/api/whatsapp/center', {'action': action, 'module': module, 'id': str(ref), **extra}, cookie=self.cookie, csrf=self.csrf)

    def preview(self, module, ref, **extra):
        out = self.post('preview', module, ref, **extra)
        self.assertEqual(out['status'], 200, out['body'])
        return out['body']

    def kind(self, info, code):
        return next(k for k in info['kinds'] if k['kind'] == code)

    def send(self, module, ref, code, **extra):
        info = self.preview(module, ref, **{k: v for k, v in extra.items() if k == 'token'})
        return self.post('send', module, ref, **{'kind': code, 'recipient': info['recipient'], 'mark': self.kind(info, code)['mark'], **extra})

    def order(self, status='listo', consent=True):
        out = self.request('/api/orders', self.order_data({'request_key': str(uuid4()), 'phone': '0991234567'}), cookie=self.cookie, csrf=self.csrf)
        self.assertIn(out['status'], (200, 201), out['body'])
        oid = out['body']['id']
        with app.connect() as c:
            c.execute('UPDATE orders SET status=? WHERE id=?', (status, oid))
            self.client = wa._order(c, oid)['client_id']
            if consent:
                wa.record_consent(c, PHONE, 'aceptado', 'presencial', self.now, client_id=self.client)
            c.commit()
        return oid

    def assign(self, **events):
        """Asigna plantillas a los avisos, como en Configuración → WhatsApp Business."""
        with app.connect() as c:
            wa._store(c, {'events': {k: {'on': True, 'template': v, 'lang': 'es'} for k, v in events.items()}})
            c.commit()


class CenterTests(Base):
    def test_the_engine_picks_the_template_for_each_kind(self):
        aid = self.make()
        info = self.preview('cita', aid)
        self.assertNotIn('templates', json.dumps(info['kinds']))          # no hay nada que elegir
        for kind in ('confirmacion', 'recordatorio'):
            k = self.kind(info, kind)
            self.assertTrue(k['can_send'], k)
            self.assertNotIn('{{', json.dumps(k['preview']))
            self.assertEqual(self.send('cita', aid, kind)['status'], 200)
        self.assertEqual([m['template']['name'] for m in self.sent], ['pcdoctor_cita_confirmacion_v1', 'pcdoctor_cita_recordatorio_v1'])
        oid = self.order()
        self.templates = [simple('aviso_listo'), simple('aviso_entregado'), simple('otra_cosa')]
        self.assign(listo='aviso_listo', entregado='aviso_entregado')
        out = self.send('orden', oid, 'listo')
        self.assertEqual(out['status'], 200, out['body'])
        self.assertEqual(self.sent[-1]['template']['name'], 'aviso_listo')
        self.assertEqual(self.kind(self.preview('orden', oid), 'entregado')['applies'], False)

    def test_unavailable_templates_block_with_the_exact_message(self):
        aid, oid = self.make(), self.order()
        for status in ('PENDING', 'REJECTED', 'PAUSED', 'DISABLED'):
            self.templates = [dict(t, status=status) for t in self.templates]
            k = self.kind(self.preview('cita', aid), 'confirmacion')
            self.assertEqual((k['blocked'], k['can_send'], k['preview']), (wc.NO_TEMPLATE, False, None))
        self.assign(listo='aviso_listo')
        for bad in ([], [simple('aviso_listo', lang='en_US')], [simple('aviso_listo', lang='es_MX')], [simple('aviso_listo', text='Hola {{1}}')], [simple('aviso_listo', category='MARKETING')], [simple('aviso_listo', status='PENDING')]):
            self.templates = bad
            k = self.kind(self.preview('orden', oid), 'listo')
            self.assertEqual((k['blocked'], k['can_send']), (wc.NO_TEMPLATE, False), bad)
            self.assertEqual(self.send('orden', oid, 'listo')['status'], 409)
        self.assertEqual(self.sent, [])
        self.catalog_code = 500
        info = self.preview('orden', oid)
        self.assertIn('No se pudo consultar', info['template_detail'])
        self.assertFalse(any(k['can_send'] for k in info['kinds']))

    def test_general_template_is_never_borrowed_by_payment_or_license(self):
        oid = self.order()
        self.templates = [simple('general')]
        with app.connect() as c:
            wa._store(c, {'general_template': 'general', 'general_lang': 'es'})
            c.execute("INSERT INTO order_budget(order_id,labor_cents,parts_cents,services_cents,digital_cents) VALUES (?,10000,0,0,0) ON CONFLICT(order_id) DO UPDATE SET labor_cents=10000", (oid,))
            c.commit()
        info = self.preview('orden', oid)
        self.assertTrue(self.kind(info, 'listo')['available'])
        k = self.kind(info, 'pago_recordatorio')
        self.assertEqual((k['applies'], k['blocked']), (True, wc.NO_TEMPLATE))
        self.templates.append(simple('cobro', 'Hola {{1}}, tu orden {{2}} tiene un saldo de {{3}}.'))
        self.assign(pago_recordatorio='cobro')
        k = self.kind(self.preview('orden', oid), 'pago_recordatorio')
        self.assertIn('$100,00', k['preview']['body'])                    # importe real, no inventado
        self.assertEqual(self.send('orden', oid, 'pago_recordatorio')['status'], 200)
        self.assertEqual(self.kind(info, 'pago_confirmado')['applies'], False)
        self.assertEqual(self.kind(info, 'licencia_entregada')['applies'], False)

    def test_order_template_may_show_the_amount_before_the_order(self):
        """Confirmación de pago real: «{{1}} … {{3}} … {{2}}». Meta rellena por número; el orden en el texto no la invalida."""
        oid = self.order()
        text = 'Hola {{1}}, registramos su pago de {{3}} en la orden {{2}}. Gracias por su confianza en PC-DOCTOR S.A.'
        self.templates = [simple('pago_ok', text)]
        self.assign(pago_confirmado='pago_ok')
        with app.connect() as c:
            code = wa._order(c, oid)['code']
            c.execute("INSERT INTO order_payments(order_id,amount_cents,method,kind,scope,created_at) VALUES (?,2500,'efectivo','pago','equipo',?)", (oid, self.now.isoformat()))
            c.commit()
        k = self.kind(self.preview('orden', oid), 'pago_confirmado')
        self.assertTrue(k['can_send'], k)
        self.assertIn('su pago de $25,00 en la orden %s.' % code, k['preview']['body'])
        self.assertEqual(self.send('orden', oid, 'pago_confirmado')['status'], 200)
        params = [p['text'] for p in self.sent[-1]['template']['components'][0]['parameters']]
        self.assertEqual((params[1], params[2]), (code, '$25,00'))
        for bad in ('Hola {{1}} {{3}} {{3}}', 'Hola {{1}} {{3}}', 'Hola {{1}} {{3}} {{2}} {{4}}'):
            self.templates = [simple('pago_ok', bad)]
            self.assertEqual(self.kind(self.preview('orden', oid), 'pago_confirmado')['blocked'], wc.NO_TEMPLATE, bad)

    def test_consent_states_and_read_only(self):
        oid = self.order(consent=False)
        self.templates = [simple('aviso_listo')]
        self.assign(listo='aviso_listo')
        info = self.preview('orden', oid)
        self.assertEqual((info['consent']['state'], info['consent']['label']), ('sin_autorizacion', 'Sin autorización'))
        k = self.kind(info, 'listo')
        self.assertTrue(k['preview'])                                     # se puede consultar…
        self.assertFalse(k['can_send'])                                   # …pero no enviar
        self.assertEqual(self.send('orden', oid, 'listo')['status'], 409)
        with app.connect() as c:
            self.assertEqual(c.execute('SELECT COUNT(*) FROM whatsapp_consents').fetchone()[0], 0)
            other = c.execute("INSERT INTO clients(name,identification,created_at) SELECT 'Otra persona','0100000025',created_at FROM clients LIMIT 1").lastrowid
            wa.record_consent(c, PHONE, 'aceptado', 'presencial', self.now, client_id=other)
            c.commit()
        self.assertEqual(self.preview('orden', oid)['consent']['state'], 'pendiente')
        with app.connect() as c:
            wa.record_consent(c, PHONE, 'aceptado', 'presencial', self.now, client_id=self.client)
            c.commit()
        self.assertEqual(self.preview('orden', oid)['consent']['state'], 'autorizado')
        with app.connect() as c:
            wa.record_consent(c, PHONE, 'rechazado', 'baja', self.now)
            c.commit()
        info = self.preview('orden', oid)
        self.assertEqual((info['consent']['state'], info['consent']['label']), ('revocada', 'Autorización revocada'))
        self.assertEqual(self.send('orden', oid, 'listo')['status'], 409)
        self.assertEqual(self.sent, [])

    def test_backend_revalidates_and_never_duplicates(self):
        oid = self.order()
        self.templates = [simple('aviso_listo')]
        self.assign(listo='aviso_listo')
        info = self.preview('orden', oid)
        k = self.kind(info, 'listo')
        for extra in ({'mark': 'otra'}, {'mark': ''}, {'recipient': '+593990000000'}):
            self.assertEqual(self.post('send', 'orden', oid, **{'kind': 'listo', 'recipient': info['recipient'], 'mark': k['mark'], **extra})['status'], 409)
        self.templates[0]['components'][0]['text'] = 'Hola {{1}}, cambio {{2}} {{3}}.'
        self.templates[0]['name'] = 'aviso_listo_2'
        self.assign(listo='aviso_listo_2')
        self.assertEqual(self.post('send', 'orden', oid, kind='listo', recipient=info['recipient'], mark=k['mark'])['status'], 409)   # la plantilla cambió desde la vista previa
        self.assertEqual(self.send('orden', oid, 'listo')['status'], 200)
        again = self.send('orden', oid, 'listo')
        self.assertEqual(again['status'], 409)
        self.assertEqual(len(self.sent), 1)
        self.assertEqual(self.post('send', 'orden', oid, kind='inventado', recipient=info['recipient'], mark='x')['status'], 400)
        self.assertEqual(self.post('preview', 'otro', oid)['status'], 400)
        self.assertEqual(self.post('borrar', 'orden', oid)['status'], 400)

    def test_tracking_link_uses_its_own_template_and_hides_the_token(self):
        oid = self.order()
        with app.connect() as c:
            order_tracking.create(c, oid, self.uid, self.now)
            token = c.execute("SELECT token FROM order_tracking_links WHERE order_id=? AND revoked_at='' ORDER BY id DESC LIMIT 1", (oid,)).fetchone()[0]
            c.commit()
        self.templates = [dict(slw.template_definition(BASE), status='APPROVED')]
        info = self.preview('orden', oid)
        self.assertTrue(self.kind(info, 'seguimiento')['can_send'])
        self.assertNotIn(token, json.dumps(info))
        out = self.send('orden', oid, 'seguimiento')
        self.assertEqual(out['status'], 200, out['body'])
        self.assertEqual(self.sent[0]['template']['components'][1]['parameters'][0]['text'], token)
        with app.connect() as c:
            self.assertNotIn(token, json.dumps([tuple(r) for r in c.execute('SELECT * FROM whatsapp_outbox')], default=str))
        self.assertEqual(self.send('orden', oid, 'seguimiento')['status'], 409)
        self.assertEqual(len(self.sent), 1)

    def test_history_states_and_technical_details_by_role(self):
        oid = self.order()
        self.templates = [simple('aviso_listo')]
        self.assign(listo='aviso_listo')
        self.send('orden', oid, 'listo')
        with app.connect() as c:
            c.execute("INSERT INTO whatsapp_outbox(dedupe_key,event,order_id,status,reason_kind,created_at,updated_at) VALUES ('x1','listo',?,'omitido','interrumpido','2026','2026')", (oid,))
            c.execute("INSERT INTO whatsapp_outbox(dedupe_key,event,order_id,status,created_at,updated_at) VALUES ('x2','listo',?,'fallido','2026','2026')", (oid,))
            c.commit()
        rows = self.preview('orden', oid)['history']
        self.assertEqual([r['status_label'] for r in rows], ['Fallido', 'Cancelado', 'Enviado'])
        sent = rows[-1]
        self.assertEqual((sent['technical']['template'], sent['technical']['language'], sent['technical']['message_id']), ('aviso_listo', 'es', 'wamid.cita.1'))
        self.assertTrue(sent['actor'])
        for state, label in (('delivered', 'Entregado'), ('read', 'Leído')):
            tap.Base.webhook(self, state)
            self.assertEqual(self.post('status', 'orden', oid)['body']['history'][-1]['status_label'], label)
        with app.connect() as c:
            c.execute("UPDATE users SET role='tecnico'")
            c.commit()
        rows = self.preview('orden', oid)['history']
        self.assertFalse(any('technical' in r for r in rows))
        self.assertNotIn('wamid', json.dumps(rows))
        self.assertEqual(self.post('preview', 'cita', self.make())['status'], 403)
        self.assertEqual(self.post('status', 'cita', 1)['status'], 403)

    def test_parts_and_quotes_follow_their_real_stage(self):
        oid = self.order('presupuesto')
        with app.connect() as c:
            q = c.execute("INSERT INTO quotes(order_id,version,code,status,tax_rate_bp,created_by,created_at,updated_at) VALUES (?,1,'X-P1','enviado',1500,?,'2026','2026')", (oid, self.uid)).lastrowid
            c.commit()
        info = self.preview('orden', oid)
        self.assertTrue(self.kind(info, 'presupuesto_pendiente')['applies'])
        self.assertFalse(self.kind(info, 'presupuesto_aprobado')['applies'])
        self.assertFalse(self.kind(info, 'repuesto_recibido')['applies'])
        with app.connect() as c:
            c.execute("UPDATE quotes SET status='aprobado' WHERE id=?", (q,))
            c.commit()
        self.assertTrue(self.kind(self.preview('orden', oid), 'presupuesto_aprobado')['applies'])

    def test_every_requested_event_is_mapped(self):
        oid, aid = self.order(), self.make()
        order = {k['kind'] for k in self.preview('orden', oid)['kinds']}
        date = {k['kind'] for k in self.preview('cita', aid)['kinds']}
        self.assertLessEqual({'confirmacion', 'recordatorio', 'reprogramacion', 'cancelacion'}, date)
        self.assertLessEqual({'seguimiento', 'reparacion_iniciada', 'presupuesto_pendiente', 'anticipo_solicitado', 'pago_recordatorio', 'pago_confirmado', 'listo', 'licencia_entregada', 'licencia_renovacion', 'repuesto_recibido'}, order)

    def test_unfilled_variables_are_never_shown_nor_sent(self):
        t = simple('x')
        self.assertIsNone(wc.show(t, ['Ana', 'OR-1']))
        self.assertIsNone(wc.show(t, ['Ana', 'OR-1', '']))
        self.assertEqual(wc.show(t, ['Ana', 'OR-1', 'HP'])['body'], 'Hola Ana, orden OR-1: HP.')


if __name__ == '__main__':
    unittest.main()
