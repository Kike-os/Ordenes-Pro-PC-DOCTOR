"""ADI Financial Intelligence (Financial Management 5.0 · Fase 7): reglas de solo lectura en ADI Executive (base temporal, datos
ficticios; nada se envía ni se emite)."""
import unittest
from datetime import timedelta
from unittest.mock import patch

import adi_exec
import app
import test_app

KEYS = ('facturas_rechazadas', 'facturas_sin_autorizar', 'caja_abierta_prolongada', 'caja_en_revision', 'caja_faltantes_recurrentes',
        'caja_diferencias_registradas', 'caja_reserva_inconsistente', 'caja_egreso_sin_concepto',
        'anticipos_sin_aplicar', 'datafast_sin_liquidar', 'auditoria_financiera', 'anticipos_posible_duplicado',
        'transferencias_por_conciliar', 'azur_conectividad')


class FinancialIntelligenceTests(unittest.TestCase):
    setUpClass = classmethod(test_app.SecurityTests.setUpClass.__func__)
    setUp, tearDown, request, login = test_app.SecurityTests.setUp, test_app.SecurityTests.tearDown, test_app.SecurityTests.request, test_app.SecurityTests.login

    def keys(self):
        with app.connect() as c:
            return {i['key']: i for i in adi_exec.insights(c, app.reception_now())['items']}

    def test_sin_datos_no_inventa_alertas_financieras(self):
        found = self.keys()
        self.assertEqual([k for k in KEYS if k in found], [])

    def test_alerta_azur_usa_el_resultado_registrado(self):
        checked_at = app.reception_now().isoformat(timespec='seconds')
        state = {'configured': True, 'checked_at': checked_at, 'level': 'rojo'}
        with patch('fiscal_status.status', return_value=state):
            self.assertEqual(self.keys()['azur_conectividad']['records'], [checked_at])
        with patch('fiscal_status.status', return_value={**state, 'checked_at': ''}):
            self.assertNotIn('azur_conectividad', self.keys())

    def test_alerta_facturacion_requiere_borrador_y_cobro_vigente(self):
        cookie, csrf = self.login()
        data = test_app.SecurityTests.order_data(self, {'request_key': 'orden-fiscal-ficticia-01'})
        order = self.request('/api/orders', data, cookie=cookie, csrf=csrf)['body']['id']
        at = (app.reception_now() - timedelta(days=2)).isoformat(timespec='seconds')
        with app.connect() as c:
            draft = c.execute(
                "INSERT INTO invoices(source_kind,source_id,order_id,status,environment,total_cents,issue_date,created_at,updated_at) "
                "VALUES ('orden',?,?,'borrador','1',1000,?,?,?)", (order, order, at[:10], at, at),
            ).lastrowid
            c.commit()
        self.assertNotIn('cobros_con_factura_en_borrador', self.keys())
        with app.connect() as c:
            c.execute("INSERT INTO order_payments(order_id,amount_cents,method,created_at) VALUES (?,1000,'efectivo',?)", (order, at))
            c.commit()
        self.assertEqual(self.keys()['cobros_con_factura_en_borrador']['records'], ['Borrador #%d' % draft])

    def test_detecta_cada_situacion_con_sus_registros(self):
        now = app.reception_now()
        at = lambda **kw: (now - timedelta(**kw)).isoformat(timespec='seconds')
        with app.connect() as c:
            uid = c.execute("SELECT id FROM users WHERE role='administrador' LIMIT 1").fetchone()[0]
            reg = c.execute('SELECT id FROM cash_registers LIMIT 1').fetchone()[0]
            cid = c.execute("INSERT INTO clients(name,phone) VALUES ('Cliente ficticio','0990000000')").lastrowid
            c.execute("INSERT INTO invoices(source_kind,source_id,status,environment,total_cents,issue_date,created_at,updated_at,establishment,emission_point,sequential) "
                      "VALUES ('orden',900001,'rechazado','1',1000,?,?,?,'001','001',15)", (at(days=1)[:10], at(days=1), at(days=1)))
            c.execute("INSERT INTO invoices(source_kind,source_id,status,environment,total_cents,issue_date,created_at,updated_at,emitted_at,establishment,emission_point,sequential) "
                      "VALUES ('orden',900002,'enviado','1',2000,?,?,?,?,'001','001',16)", (at(days=2)[:10], at(days=2), at(days=2), at(days=2)))
            c.execute("INSERT INTO cash_sessions(code,register_id,shift,cashier_id,opened_by,opened_at,opening_cents,status) VALUES ('CJ-900001',?,'Mañana',?,?,?,0,'abierta')",
                      (reg, uid, uid, at(hours=20)))
            for n in range(3):
                sid = c.execute("INSERT INTO cash_sessions(code,register_id,shift,cashier_id,opened_by,opened_at,opening_cents,status) VALUES (?,?,'Tarde',?,?,?,0,?)",
                                ('CJ-90010%d' % n, reg, uid, uid, at(days=5 + n), 'revision' if n == 0 else 'cerrada_diferencia')).lastrowid
                c.execute("INSERT INTO cash_session_closings(session_id,closed_at,closed_by,confirmed_name,expected_cash_cents,counted_cash_cents,difference_cents,reserved_cents) VALUES (?,?,?,'Persona de prueba',1000,900,-100,?)",
                          (sid, at(days=5 + n), uid, 910 if n == 2 else 0))
            c.execute("INSERT INTO advances(code,client_id,method,amount_cents,paid_at,created_at) VALUES ('ANT-VIEJO',?,'efectivo',3000,?,?)", (cid, at(days=40), at(days=40)))
            for code in ('ANT-DUP1', 'ANT-DUP2'):
                c.execute("INSERT INTO advances(code,client_id,method,amount_cents,paid_at,created_at) VALUES (?,?,'efectivo',1500,?,?)", (code, cid, at(hours=3), at(hours=3)))
            c.execute("INSERT INTO card_vouchers(code,issuer_bank,brand,tx_type,lot,reference,approval_code,paid_at,amount_cents,last4,status,created_at,updated_at) "
                      "VALUES ('VC-VIEJO','Banco Ficticio','Visa','corriente','000777','R1','AP01',?,5000,'1234','autorizada',?,?)", (at(days=10), at(days=10), at(days=10)))
            mid = c.execute("INSERT INTO cash_movements(session_id,direction,kind,method,amount_cents,concept,created_by,created_at) VALUES (1,'egreso','gasto_operativo','efectivo',100,'Prueba ficticia',?,?)",
                            (uid, at(days=1))).lastrowid
            c.execute("UPDATE cash_movements SET voided_at=?,voided_by=?,void_reason='Anulación ficticia' WHERE id=?", (at(hours=2), uid, mid))
            c.execute("INSERT INTO cash_movements(session_id,direction,kind,method,amount_cents,concept,created_by,created_at) VALUES (?,?,?,?,?,'   ',?,?)",
                      (sid, 'egreso', 'gasto_operativo', 'efectivo', 100, uid, at(days=1)))
            c.commit()
        found = self.keys()
        self.assertEqual([k for k in KEYS if k not in found], ['transferencias_por_conciliar', 'azur_conectividad'])
        self.assertEqual(found['facturas_rechazadas']['records'], ['001-001-000000015'])
        self.assertEqual(found['caja_abierta_prolongada']['records'], ['CJ-900001'])
        self.assertEqual(found['caja_en_revision']['records'], ['CJ-900100'])
        self.assertEqual(found['caja_reserva_inconsistente']['records'], ['CJ-900102'])
        self.assertEqual(len(found['caja_egreso_sin_concepto']['records']), 1)
        self.assertIn('3 cierres', found['caja_faltantes_recurrentes']['records'][0])
        self.assertIn('ANT-VIEJO', found['anticipos_sin_aplicar']['records'][0])
        self.assertEqual(found['anticipos_posible_duplicado']['records'], ['ANT-DUP1, ANT-DUP2'])
        self.assertEqual(found['caja_abierta_prolongada']['department'], 'Caja')
        self.assertEqual(found['facturas_rechazadas']['level_label'], 'Alta')
        with app.connect() as c:  # solo lectura: no cambia nada
            before = c.total_changes
            adi_exec.insights(c, app.reception_now())
            self.assertEqual(c.total_changes, before)


if __name__ == '__main__':
    unittest.main()
