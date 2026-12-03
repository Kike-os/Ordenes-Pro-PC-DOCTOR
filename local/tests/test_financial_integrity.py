"""Fase 9 · protecciones financieras (migración 145) y validación de integridad de solo lectura (base temporal, datos ficticios)."""
import unittest

import app
import financial_integrity
import test_app


class FinancialIntegrityTests(unittest.TestCase):
    setUpClass = classmethod(test_app.SecurityTests.setUpClass.__func__)
    setUp, tearDown, request, login = test_app.SecurityTests.setUp, test_app.SecurityTests.tearDown, test_app.SecurityTests.request, test_app.SecurityTests.login

    def results(self):
        with app.connect() as c:
            return {x['code']: x for x in financial_integrity.run(c, app.reception_now())['checks']}

    def test_base_limpia_correcta_y_protegida(self):
        r = self.results()
        self.assertEqual([k for k, v in r.items() if v['status'] == 'revisar'], [])
        self.assertEqual(r['borrado']['status'], 'correcto')            # con la 145 aplicada, todas protegidas

    def test_protecciones_respetan_los_usos_legitimos(self):
        with app.connect() as c:
            now = app.reception_now().isoformat(timespec='seconds')
            draft = c.execute("INSERT INTO invoices(source_kind,source_id,status,environment,total_cents,created_at,updated_at) VALUES ('orden',910001,'borrador','1',1000,?,?)", (now, now)).lastrowid
            done = c.execute("INSERT INTO invoices(source_kind,source_id,status,environment,total_cents,created_at,updated_at,establishment,emission_point,sequential,doc_type) "
                             "VALUES ('orden',910002,'autorizado','1',1000,?,?,'001','001',7,'01')", (now, now)).lastrowid
            for inv in (draft, done):
                c.execute("INSERT INTO invoice_payments(invoice_id,method,sri_code,amount_cents) VALUES (?,'efectivo','01',1000)", (inv,))
            c.execute('DELETE FROM invoice_payments WHERE invoice_id=?', (draft,))       # borrador: se recalcula (permitido)
            with self.assertRaises(Exception):
                c.execute('DELETE FROM invoice_payments WHERE invoice_id=?', (done,))
            with self.assertRaises(Exception):
                c.execute('UPDATE invoice_payments SET amount_cents=1 WHERE invoice_id=?', (done,))
            c.execute("INSERT OR IGNORE INTO invoice_sequences(environment,establishment,emission_point,doc_type,last_number) VALUES ('2','002','002','01',0)")
            c.execute("UPDATE invoice_sequences SET last_number=100 WHERE environment='2' AND establishment='002'")
            c.execute("UPDATE invoice_sequences SET last_number=50 WHERE environment='2' AND establishment='002'")   # sin facturas: se corrige
            c.execute("INSERT OR IGNORE INTO invoice_sequences(environment,establishment,emission_point,doc_type,last_number) VALUES ('1','001','001','01',7)")
            with self.assertRaises(Exception):
                c.execute("UPDATE invoice_sequences SET last_number=3 WHERE environment='1' AND establishment='001' AND emission_point='001' AND doc_type='01'")
            with self.assertRaises(Exception):
                c.execute('DELETE FROM invoice_sequences')
            c.rollback()

    def test_detecta_inconsistencias_sin_corregir_nada(self):
        with app.connect() as c:
            now = app.reception_now().isoformat(timespec='seconds')
            uid = c.execute("SELECT id FROM users WHERE role='administrador' LIMIT 1").fetchone()[0]
            reg = c.execute('SELECT id FROM cash_registers LIMIT 1').fetchone()[0]
            sid = c.execute("INSERT INTO cash_sessions(code,register_id,shift,cashier_id,opened_by,opened_at,opening_cents,status) VALUES ('CJ-920001',?,'Tarde',?,?,?,0,'cerrada')",
                            (reg, uid, uid, now)).lastrowid
            c.execute("INSERT INTO cash_session_closings(session_id,closed_at,closed_by,confirmed_name,expected_cash_cents,counted_cash_cents,difference_cents,reserved_cents,withdrawn_cents) "
                      "VALUES (?,?,?,'Persona de prueba',1000,900,0,0,900)", (sid, now, uid))
            c.execute("INSERT INTO card_vouchers(code,issuer_bank,brand,tx_type,lot,reference,approval_code,paid_at,amount_cents,last4,status,commission_cents,net_cents,created_at,updated_at) "
                      "VALUES ('VC-MAL','Banco Ficticio','Visa','corriente','1','R','AP01',?,1000,'1234','liquidada',50,999,?,?)", (now, now, now))
            inv = c.execute("INSERT INTO invoices(source_kind,source_id,status,environment,total_cents,created_at,updated_at) VALUES ('orden',920001,'borrador','1',1000,?,?)", (now, now)).lastrowid
            c.execute("INSERT INTO invoice_payments(invoice_id,method,sri_code,amount_cents) VALUES (?,'efectivo','01',600)", (inv,))
            c.execute("UPDATE invoices SET status='autorizado' WHERE id=?", (inv,))
            c.commit()
            changes = c.total_changes
            r = {x['code']: x for x in financial_integrity.run(c, app.reception_now())['checks']}
            self.assertEqual(c.total_changes, changes)                     # solo lectura
        self.assertEqual((r['cierres_diferencia']['status'], r['cierres_diferencia']['examples']), ('revisar', ['CJ-%06d' % sid]))
        self.assertEqual(r['vouchers_neto']['examples'], ['VC-MAL'])
        self.assertEqual(r['factura_pagos']['status'], 'revisar')
        cookie, _ = self.login()
        api = self.request('/api/invoicing/integrity', cookie=cookie)
        self.assertEqual((api['status'], api['body']['ok']), (200, False))


if __name__ == '__main__':
    unittest.main()
