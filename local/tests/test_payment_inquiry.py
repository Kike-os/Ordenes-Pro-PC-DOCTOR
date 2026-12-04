"""Consulta del cliente sobre su pago (payment_inquiry). Base temporal, datos ficticios y API de Meta SIMULADA: nada sale a clientes reales.

Cubre: la consulta queda en el Centro de Atenciones (solicitud ATN en «Esperan asesor») y el acuse sale con la plantilla
pcdoctor_consulta_pago y sus tres variables; sin plantilla asignada la consulta igual queda registrada y no se promete el mensaje;
repetir la consulta no duplica ni el mensaje ni la solicitud; la baja expresa del cliente bloquea el acuse; la ventana de 24 h no se
marca como abierta; la página de pago muestra el formulario en lugar del enlace wa.me."""
import json

import test_whatsapp_identity as ident
import app
import payment_inquiry
import payment_page
import whatsapp_business as wa

TITULAR = ident.TITULAR


class PaymentInquiryTests(ident.WhatsAppIdentityTests):
    def run(self, result=None):
        if not self._testMethodName.startswith('test_pi'):
            return result
        return super().run(result)

    def quote(self, qid=900001):
        return {'id': qid, 'order_id': self.oid, 'code': self.code + '-P1'}

    def assign_template(self):
        got = self.post('/api/whatsapp/settings', events={'consulta_pago': {'template': 'pcdoctor_consulta_pago', 'lang': 'es_EC'}})
        self.assertEqual(got['status'], 200, got['body'])

    def templates_sent(self):
        return [s[3] for s in self.meta.sends() if s[3].get('type') == 'template' and s[3]['template']['name'] == 'pcdoctor_consulta_pago']

    def test_pi01_registers_case_and_sends_template(self):
        self.assign_template()
        with app.connect() as c:
            result = payment_inquiry.register(c, self.quote(), self.now)
            c.commit()
            case = c.execute("SELECT * FROM adi_handoffs WHERE code=?", (result['code'],)).fetchone()
            link = c.execute('SELECT * FROM whatsapp_conversations WHERE conversation_id=?', (case['conversation_id'],)).fetchone()
            msgs = [r['content'] for r in c.execute("SELECT content FROM adi_messages WHERE conversation_id=? AND author='client'", (case['conversation_id'],))]
        self.assertTrue(result['recorded'] and result['notified'], result)
        self.assertEqual(case['status'], 'pendiente')
        self.assertEqual(case['order_id'], self.oid)
        self.assertEqual(link['wa_number'], TITULAR)
        self.assertEqual(link['last_client_at'], '')           # no se finge una ventana de 24 h abierta
        self.assertTrue(any(self.code + '-P1' in m for m in msgs))
        sent = self.templates_sent()
        self.assertEqual(len(sent), 1)
        params = [p['text'] for p in sent[0]['template']['components'][0]['parameters']]
        self.assertEqual(params[1:], [self.code, self.code + '-P1'])
        self.assertEqual(sent[0]['to'], TITULAR)

    def test_pi02_without_template_records_but_does_not_promise(self):
        with app.connect() as c:
            result = payment_inquiry.register(c, self.quote(), self.now)
            c.commit()
        self.assertTrue(result['recorded'])
        self.assertFalse(result['notified'])
        self.assertEqual(self.templates_sent(), [])
        self.assertNotIn('le enviamos un mensaje', payment_inquiry.notice(result))

    def test_pi03_repeated_click_does_not_duplicate(self):
        self.assign_template()
        with app.connect() as c:
            first = payment_inquiry.register(c, self.quote(), self.now)
            c.commit()
            second = payment_inquiry.register(c, self.quote(), self.now)
            c.commit()
            cases = c.execute("SELECT COUNT(*) FROM adi_handoffs WHERE status IN ('pendiente','asignada') AND order_id=?", (self.oid,)).fetchone()[0]
        self.assertEqual(first['code'], second['code'])
        self.assertTrue(second['repeated'])
        self.assertEqual(cases, 1)
        self.assertEqual(len(self.templates_sent()), 1)

    def test_pi04_opt_out_blocks_the_template(self):
        self.assign_template()
        with app.connect() as c:
            wa.record_consent(c, TITULAR, 'rechazado', 'mensaje', self.now)
            result = payment_inquiry.register(c, self.quote(), self.now)
            c.commit()
        self.assertTrue(result['recorded'])
        self.assertFalse(result['notified'])
        self.assertEqual(self.templates_sent(), [])

    def test_pi05_page_uses_form_not_wa_link(self):
        # La página completa depende de un presupuesto real con condiciones de pago; se comprueba el fragmento del botón.
        with open(payment_page.__file__, encoding='utf-8') as fh:
            src = fh.read()
        self.assertIn('name="consulta" value="1"', src)
        self.assertNotIn('href="%s" target="_blank" rel="noopener noreferrer">%s<span>Consultar sobre mi transferencia', src)

    def test_pi06_event_and_template_spec(self):
        self.assertIn('consulta_pago', wa.EVENTS)
        spec = wa.EVENT_TEMPLATES['consulta_pago']
        self.assertEqual(spec['category'], 'UTILITY')
        self.assertEqual(spec['body'].count('{{'), 3)
        self.assertEqual(len(spec['example']), 3)
