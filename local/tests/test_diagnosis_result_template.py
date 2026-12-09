"""Error #131008 de Meta en «Comunicación con el cliente → Diagnóstico técnico» (1.28.1). Datos ficticios, base temporal y WhatsApp simulado:
ningún mensaje sale. La plantilla aprobada pcdoctor_resultado_tecnico_v1 (es_EC) recibe exactamente cuatro variables no vacías: nombre,
número de orden, trabajo realizado y recomendación; sin datos suficientes no se llama a Meta."""
import json
import unittest
from unittest.mock import patch

import test_invoicing
import app
import order_followups

WA = {'WHATSAPP_TOKEN': 'token-ficticio', 'WHATSAPP_PHONE_NUMBER_ID': '123456', 'WHATSAPP_TEMPLATE_NAME': ''}


class DiagnosisResultTemplateTests(unittest.TestCase):
    Base = test_invoicing.InvoiceFlowTests
    setUpClass = classmethod(Base.setUpClass.__func__)
    setUp, tearDown, request, login, order_data = Base.setUp, Base.tearDown, Base.request, Base.login, Base.order_data
    form, prepare, paid_order = Base.form, Base.prepare, Base.paid_order

    def followup(self, post, oid, **extra):
        body = dict(kind='diagnostico', internal_note='', client_message='', priority='normal')
        body.update(extra)
        made = post('/api/orders/%d/followups' % oid, **body)
        self.assertEqual(made['status'], 201, made['body'])
        return made['body']['id']

    def send(self, post, oid, key, **extra):
        calls = []

        def fake(url, headers, payload):
            calls.append(payload)
            return 200, {'messages': [{'id': 'wamid.' + key}]}
        with patch.dict(app.os.environ, WA), patch.object(order_followups, 'TRANSPORT', fake):
            r = post('/api/orders/%d/messages' % oid, action='whatsapp', mode='template', recipient='0991234567', request_key='diag-' + key, **extra)
        return r, calls

    def test_resultado_tecnico_con_cuatro_variables_del_seguimiento(self):
        cookie, csrf, post, order = self.paid_order(10500, pay=False, key='d131a')
        oid = order['id']
        fid = self.followup(post, oid, internal_note='Nota interna: proveedor X cobra caro', client_message='Se limpió el sistema de\nventilación y se cambió la pasta térmica.',
                            recommendation='Usar el equipo sobre superficies firmes.')
        r, calls = self.send(post, oid, 'a0000001', template='diagnostico', sources=json.dumps([{'type': 'followup', 'id': fid}]))
        self.assertEqual((r['status'], r['body']['message']['status']), (200, 'enviado'), r['body'])
        tpl = calls[0]['template']
        self.assertEqual((tpl['name'], tpl['language']['code']), ('pcdoctor_resultado_tecnico_v1', 'es_EC'))
        params = [p['text'] for p in tpl['components'][0]['parameters']]
        self.assertEqual(len(params), 4)
        self.assertEqual(params[1], order['code'])
        self.assertEqual(params[2], 'Se limpió el sistema de ventilación y se cambió la pasta térmica.')   # sin saltos de línea
        self.assertEqual(params[3], 'Usar el equipo sobre superficies firmes.')
        self.assertTrue(all(p.strip() for p in params))
        self.assertNotIn('Nota interna', json.dumps(calls, ensure_ascii=False))                         # nunca notas internas

    def test_sin_recomendacion_no_se_llama_a_meta(self):
        cookie, csrf, post, order = self.paid_order(10500, pay=False, key='d131b')
        oid = order['id']
        fid = self.followup(post, oid, client_message='Se reemplazó el teclado.')
        with app.connect() as c:
            c.execute("UPDATE orders SET recommendations='' WHERE id=?", (oid,))
            c.commit()
        r, calls = self.send(post, oid, 'b0000001', template='diagnostico', sources=json.dumps([{'type': 'followup', 'id': fid}]))
        self.assertEqual(r['status'], 409)
        self.assertIn('la recomendación', r['body']['error'])
        self.assertEqual(calls, [])                                                                     # nada incompleto llega a Meta

    def test_usa_el_diagnostico_de_la_orden_y_el_nombre_anterior_de_la_plantilla(self):
        cookie, csrf, post, order = self.paid_order(10500, pay=False, key='d131c')
        oid = order['id']
        with app.connect() as c:
            c.execute("UPDATE orders SET findings=?,recommendations=? WHERE id=?", ('Disco con sectores dañados; se clonó a un SSD nuevo.', 'Hacer respaldos semanales.', oid))
            c.commit()
        r, calls = self.send(post, oid, 'c0000001', template='pcdoctor_diagnostico_tecnico')                  # borrador antiguo
        self.assertEqual(r['status'], 200, r['body'])
        tpl = calls[0]['template']
        self.assertEqual(tpl['name'], 'pcdoctor_resultado_tecnico_v1')
        self.assertEqual([p['text'] for p in tpl['components'][0]['parameters']][2:],
                         ['Disco con sectores dañados; se clonó a un SSD nuevo.', 'Hacer respaldos semanales.'])

    def test_otras_plantillas_conservan_su_nombre(self):
        self.assertEqual(order_followups.META_TEMPLATE_BY_KEY['estado'], 'pcdoctor_actualizacion_servicio')
        self.assertEqual(order_followups.META_TEMPLATE_BY_KEY['diagnostico'], 'pcdoctor_resultado_tecnico_v1')


if __name__ == '__main__':
    unittest.main()
