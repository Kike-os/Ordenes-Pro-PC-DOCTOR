"""Seguimiento Técnico Premium 5.0 (v1.30.9), datos ficticios y base temporal: tipos nuevos que no cambian el estado de la orden,
campos técnicos complementarios en su tabla aparte (migración 152), borrador con esos campos, y privacidad: nada de lo interno
llega al enlace público ni a los mensajes para el cliente. Sin la tabla, el seguimiento se guarda igual."""
import unittest
from datetime import datetime

import test_order_followups as base
import app
import order_followups


class FollowupPremium50Tests(unittest.TestCase):
    Base = base.OrderFollowupTests
    setUpClass = classmethod(Base.setUpClass.__func__)
    setUp, tearDown, request, login, order_data = Base.setUp, Base.tearDown, Base.request, Base.login, Base.order_data
    form, prepare, paid_order, configure = Base.form, Base.prepare, Base.paid_order, Base.configure

    def test_tipos_nuevos_detalles_internos_y_privacidad(self):
        cookie, csrf, post, order = self.paid_order(10500, pay=False)
        oid = order['id']
        with app.connect() as c:
            before = c.execute('SELECT status FROM orders WHERE id=?', (oid,)).fetchone()[0]
        data = self.request('/api/orders/%d/followups' % oid, cookie=cookie)['body']
        for k in ('diagnostico_electronico', 'placa_madre', 'control_calidad', 'notificacion_retiro', 'seguimiento_pago'):
            self.assertIn(k, data['kinds'])
            self.assertEqual(data['kinds'][k]['status'], '', k)
        self.assertEqual(set(data['detail_fields']), set(order_followups.DETAIL_FIELDS))
        # Solo con campos complementarios ya es un seguimiento válido.
        made = post('/api/orders/%d/followups' % oid, kind='placa_madre', procedures='Reflujo del chip PWM (solo taller).',
                    measurements='VCORE 0,9 V; 19 V en la entrada', parts_used='MOSFET ficticio Q-77', request_key='premium-cincuenta-0001')
        self.assertEqual(made['status'], 201, made['body'])
        fu = self.request('/api/orders/%d/followups' % oid, cookie=cookie)['body']['followups'][0]
        self.assertEqual(fu['kind_label'], 'Reparación de placa madre')
        self.assertEqual(fu['details'], {'procedures': 'Reflujo del chip PWM (solo taller).', 'measurements': 'VCORE 0,9 V; 19 V en la entrada', 'parts_used': 'MOSFET ficticio Q-77'})
        with app.connect() as c:
            self.assertEqual(c.execute('SELECT status FROM orders WHERE id=?', (oid,)).fetchone()[0], before)  # el tipo no cambia el estado
            # Inmutable: la tabla rechaza cambios y borrados.
            for sql in ("UPDATE order_followup_details SET procedures='x'", 'DELETE FROM order_followup_details'):
                with self.assertRaises(Exception):
                    c.execute(sql)
        # Límite de longitud por campo (igual que los campos existentes: se recorta al máximo; el navegador no deja pasar de él).
        long = post('/api/orders/%d/followups' % oid, kind='bios', next_procedure='x' * 501, request_key='premium-cincuenta-0002')
        self.assertEqual(long['status'], 201, long['body'])
        self.assertEqual(len(self.request('/api/orders/%d/followups' % oid, cookie=cookie)['body']['followups'][0]['details']['next_procedure']), 500)
        # Vacío: sigue rechazándose.
        self.assertEqual(post('/api/orders/%d/followups' % oid, kind='bios', request_key='premium-cincuenta-0003')['status'], 400)
        # Borrador con campos complementarios.
        self.assertEqual(post('/api/orders/%d/followups/draft' % oid, kind='bios', tests='Prueba de estrés 30 min (borrador)')['status'], 200)
        self.assertEqual(self.request('/api/orders/%d/followups' % oid, cookie=cookie)['body']['followup_draft']['data']['tests'], 'Prueba de estrés 30 min (borrador)')
        # Privacidad: el enlace público no muestra nada interno.
        with app.connect() as c:
            import order_tracking
            order_tracking.create(c, oid, self.uid, datetime.now().astimezone())
            link = c.execute("SELECT token FROM order_tracking_links WHERE order_id=? AND revoked_at=''", (oid,)).fetchone()[0]
            c.commit()
        page = self.request('/s/' + link)['body']
        for secret in ('PWM', 'VCORE', 'Q-77'):
            self.assertNotIn(secret, page)
        # Sin sesión no se ve el listado.
        self.assertIn(self.request('/api/orders/%d/followups' % oid)['status'], (401, 403))

    def test_sin_la_tabla_se_guarda_igual(self):
        cookie, csrf, post, order = self.paid_order(10500, pay=False)
        oid = order['id']
        with app.connect() as c:
            c.execute('DROP TRIGGER IF EXISTS order_followup_details_no_update');c.execute('DROP TRIGGER IF EXISTS order_followup_details_no_delete')
            c.execute('DROP TABLE order_followup_details');c.commit()
        data = self.request('/api/orders/%d/followups' % oid, cookie=cookie)['body']
        self.assertEqual(data['detail_fields'], {})
        made = post('/api/orders/%d/followups' % oid, kind='software', internal_note='Reinstalación de controladores', procedures='ignorado sin tabla', request_key='premium-cincuenta-0004')
        self.assertEqual(made['status'], 201, made['body'])
        self.assertEqual(self.request('/api/orders/%d/followups' % oid, cookie=cookie)['body']['followups'][0]['details'], {})

    def test_tarjeta_de_presupuesto_solo_lectura_y_datos_de_empresa(self):
        cookie, csrf, post, order = self.paid_order(10500, pay=True)
        oid = order['id']
        with app.connect() as c:
            before = [tuple(r) for r in c.execute('SELECT id,amount_cents FROM order_payments ORDER BY id')]
            import quotes
            expected = quotes.summary(c, oid, app.reception_now())
        data = self.request('/api/orders/%d/followups' % oid, cookie=cookie)['body']
        row = data['budget']['rows'][0]
        # Las cifras son exactamente las del resumen del servidor (no se recalculan aquí).
        self.assertEqual({k: row[k] for k in ('quoted_cents', 'authorized_cents', 'paid_cents', 'balance_cents')},
                         {k: expected['rows'][0][k] for k in ('quoted_cents', 'authorized_cents', 'paid_cents', 'balance_cents')})
        self.assertEqual(data['budget']['totals'], expected['totals'])
        self.assertEqual((row['paid_cents'], row['balance_cents'], row['payment']), (10500, 0, 'pagado'))
        with app.connect() as c:
            self.assertEqual([tuple(r) for r in c.execute('SELECT id,amount_cents FROM order_payments ORDER BY id')], before)  # consultar no toca pagos
        self.assertEqual(data['company']['name'], 'PC-DOCTOR S.A.')
        self.assertTrue(data['company']['address'] and data['company']['whatsapp'])
        # La hoja del informe A4 se sirve (CSP: estilos solo desde /static).
        self.assertEqual(self.request('/static/seguimiento-informe-a4.css')['status'], 200)

    def test_privacy_guard_en_lo_que_ve_el_cliente(self):
        cookie, csrf, post, order = self.paid_order(10500, pay=False)
        oid = order['id']
        for n, (field, text) in enumerate((('client_message', 'Su clave del BIOS: 1234'), ('recommendation', 'Contraseña de Windows = hola'), ('client_message', 'Tarjeta 4111 1111'))):
            r = post('/api/orders/%d/followups' % oid, kind='novedad', **{field: text}, request_key='privacy-guard-00000%d' % n)
            self.assertEqual(r['status'], 400, r['body'])
            self.assertIn(field, r['body']['fields'])
            self.assertNotIn('1234', r['body']['error'])  # el error no repite el dato
        # Lo interno puede registrar datos técnicos; teléfonos, series, IMEI y precios no se bloquean en el mensaje.
        ok = post('/api/orders/%d/followups' % oid, kind='novedad', internal_note='Revisión del firmware BIOS (solo taller)',
                  client_message='Recomendamos cambiar la contraseña de su correo. IMEI 356938035643809. Llámenos al 0987460591. Precio: $40.', request_key='privacy-guard-000009')
        self.assertEqual(ok['status'], 201, ok['body'])
        with app.connect() as c:
            self.assertEqual(c.execute('SELECT COUNT(*) FROM order_followups WHERE order_id=?', (oid,)).fetchone()[0], 1)

    def test_clasificacion_descripcion_y_orden_de_evidencias(self):
        import json
        import test_followup_evidence as ev
        cookie, csrf, post, order = self.paid_order(10500, pay=False)
        oid = order['id']
        up = lambda name: ev.FollowupEvidenceTests.upload(self, post, oid, ev.blob(ev.JPEG, 1500), name)[1]
        tokens = [up('a.jpg'), up('b.jpg'), up('c.jpg')]
        files = [{'upload': tokens[2], 'visible': '', 'category': 'despues', 'description': 'Placa limpia (ficticio)'},
                 {'upload': tokens[0], 'visible': '1', 'category': 'antes', 'description': 'Óxido junto al conector (ficticio)'},
                 {'upload': tokens[1], 'visible': '', 'category': 'inventada', 'description': ''}]
        made = post('/api/orders/%d/followups' % oid, kind='placa_madre', internal_note='Limpieza de placa', files=json.dumps(files), request_key='evidencia-clase-00001')
        self.assertEqual(made['status'], 201, made['body'])
        data = self.request('/api/orders/%d/followups' % oid, cookie=cookie)['body']
        got = [(f['category'], f['description'], f['position']) for f in data['followups'][0]['files']]
        self.assertEqual(got, [('despues', 'Placa limpia (ficticio)', 0), ('antes', 'Óxido junto al conector (ficticio)', 1), ('', '', 2)])  # orden elegido; categoría no válida se descarta
        self.assertEqual(data['followups'][0]['files'][1]['category_label'], 'Antes')
        self.assertIn('calidad', data['evidence_categories'])
        self.assertIn('battery', data)
        with app.connect() as c:
            for sql in ("UPDATE order_followup_file_meta SET description='x'", 'DELETE FROM order_followup_file_meta'):
                with self.assertRaises(Exception):
                    c.execute(sql)
            import order_tracking
            order_tracking.create(c, oid, self.uid, datetime.now().astimezone())
            link = c.execute("SELECT token FROM order_tracking_links WHERE order_id=? AND revoked_at=''", (oid,)).fetchone()[0]
            c.commit()
        page = self.request('/s/' + link)['body']
        self.assertNotIn('Óxido junto al conector', page)  # la descripción es interna
        # Sin la tabla (migración 153 sin aplicar) se guarda igual, sin clasificación.
        with app.connect() as c:
            c.execute('DROP TRIGGER order_followup_file_meta_no_update');c.execute('DROP TRIGGER order_followup_file_meta_no_delete');c.execute('DROP TABLE order_followup_file_meta');c.commit()
        again = post('/api/orders/%d/followups' % oid, kind='novedad', internal_note='Otra foto', files=json.dumps([{'upload': up('d.jpg'), 'visible': '', 'category': 'antes'}]), request_key='evidencia-clase-00002')
        self.assertEqual(again['status'], 201, again['body'])
        data = self.request('/api/orders/%d/followups' % oid, cookie=cookie)['body']
        self.assertEqual((data['evidence_categories'], data['followups'][0]['files'][0]['category']), ({}, ''))


if __name__ == '__main__':
    unittest.main()
