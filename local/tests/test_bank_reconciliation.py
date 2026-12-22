"""Fase 6 · conciliación bancaria por extractos CSV (base temporal, datos ficticios; sin conexión con bancos ni envíos)."""
import unittest

import adi_exec
import app
import bank_reconciliation as recon
import test_card_surcharge
import test_cash_rules

CSV = ('Banco Ficticio S.A. · Estado de cuenta\n'
       'Fecha;Descripción;Documento;Débito;Crédito;Saldo\n'
       '01/12/2026;TRANSFERENCIA RECIBIDA CLIENTE FICTICIO;174067550;;142,50;1.142,50\n'
       '02/12/2026;COMISION BANCARIA;;0,45;;1.142,05\n'
       '03/12/2026;DEPOSITO SIN IDENTIFICAR;998877;;20,00;1.162,05\n'
       'TOTAL;;;0,45;162,50;\n')


class BankReconciliationTests(unittest.TestCase):
    locals().update(test_card_surcharge.helpers(test_cash_rules.CashRulesTests))

    def setup_transfer(self):
        cookie, csrf, post, order = self.paid_order(14250, pay=False)
        reg = self.request('/api/caja/state', cookie=cookie)['body']['registers'][0]['id']
        post('/api/caja/open', register_id=str(reg), shift='Tarde', counts='[]')
        acc = self.account(post, bank='Banco Pichincha', number='2211992424')
        r = post('/api/orders/%d/payments' % order['id'], amount='142,50', method='transferencia', bank_account_id=str(acc), reference='174067550', paid_at='2026-12-01T10:00')
        self.assertEqual(r['status'], 201, r['body'])
        with app.connect() as c:
            tid = c.execute("SELECT id FROM bank_transfers WHERE reference='174067550'").fetchone()[0]
        return cookie, csrf, post, acc, tid

    def test_importa_sugiere_y_concilia_con_la_verificacion_existente(self):
        cookie, csrf, post, acc, tid = self.setup_transfer()
        prev = post('/api/bank/statements/preview', bank_account_id=str(acc), content=CSV, file_name='extracto.csv')
        self.assertEqual(prev['status'], 200, prev['body'])
        self.assertEqual((prev['body']['total_lines'], prev['body']['skipped_count'], prev['body']['credits_cents'], prev['body']['debits_cents']), (3, 1, 16250, 45))
        imp = post('/api/bank/statements/import', bank_account_id=str(acc), content=CSV, file_name='extracto.csv', request_key='extracto-ficticio-0001')
        self.assertEqual(imp['status'], 200, imp['body'])
        self.assertTrue(post('/api/bank/statements/import', bank_account_id=str(acc), content=CSV, request_key='extracto-ficticio-0001')['body'].get('repeated'))
        dup = post('/api/bank/statements/import', bank_account_id=str(acc), content=CSV, file_name='otra-vez.csv')
        self.assertEqual(dup['status'], 409)                                          # el mismo archivo no se importa dos veces
        sid = imp['body']['id']
        # La transferencia sigue «pendiente de verificar»: no se sugiere todavía, se avisa.
        line = next(l for l in self.request('/api/bank/statements/%d' % sid, cookie=cookie)['body']['lines'] if l['amount_cents'] == 14250)
        self.assertEqual((line['suggestions']['items'], line['suggestions']['waiting']), ([], 1))
        self.assertEqual(post('/api/bank/transfers/%d' % tid, action='confirmar')['status'], 200)
        with app.connect() as c:
            alerts = {item['key']: item for item in adi_exec.insights(c, app.reception_now())['items']}
            code = c.execute('SELECT code FROM bank_transfers WHERE id=?', (tid,)).fetchone()[0]
            self.assertEqual(alerts['transferencias_por_conciliar']['records'], [code])
        d = self.request('/api/bank/statements/%d' % sid, cookie=cookie)['body']
        line = next(l for l in d['lines'] if l['amount_cents'] == 14250)
        self.assertEqual([(i['kind'], i['id'], i['safe']) for i in line['suggestions']['items']], [('transferencia', tid, True)])
        self.assertEqual(d['safe'], 1)
        self.assertEqual(post('/api/bank/statements/reconcile-safe', statement_id=str(sid))['status'], 400)   # sin confirmación
        done = post('/api/bank/statements/reconcile-safe', statement_id=str(sid), confirm='1')
        self.assertEqual((done['status'], done['body']['reconciled']), (200, 1), done['body'])
        with app.connect() as c:
            self.assertEqual(c.execute('SELECT status FROM bank_transfers WHERE id=?', (tid,)).fetchone()[0], 'conciliado')
            alert_keys = {item['key'] for item in adi_exec.insights(c, app.reception_now())['items']}
            self.assertNotIn('transferencias_por_conciliar', alert_keys)
            self.assertEqual(c.execute("SELECT status,match_kind,match_id FROM bank_statement_lines WHERE amount_cents=14250").fetchone()[:], ('conciliada', 'transferencia', tid))
            with self.assertRaises(Exception):                                         # una línea conciliada no cambia
                c.execute("UPDATE bank_statement_lines SET status='pendiente' WHERE amount_cents=14250")
            with self.assertRaises(Exception):
                c.execute('DELETE FROM bank_statements')
        # Cargo bancario: se ignora con motivo; un abono sin identificar queda marcado y se puede reabrir.
        lines = {l['amount_cents']: l for l in self.request('/api/bank/statements/%d' % sid, cookie=cookie)['body']['lines']}
        resolve = lambda line_id, **kw: post('/api/bank/statements/resolve', line_id=str(line_id), **kw)
        self.assertEqual(resolve(lines[-45]['id'], action='ignorada', note='x')['status'], 400)
        self.assertEqual(resolve(lines[-45]['id'], action='ignorada', note='Comisión bancaria del mes (ficticio)')['status'], 200)
        self.assertEqual(resolve(lines[2000]['id'], action='no_identificada', note='Cliente sin identificar (ficticio)')['status'], 200)
        self.assertEqual(resolve(lines[2000]['id'], action='reabrir')['status'], 200)
        self.assertEqual(resolve(lines[14250]['id'], action='no_identificada', note='No debe cambiar (ficticio)')['status'], 409)
        totals = self.request('/api/bank/statements/%d' % sid, cookie=cookie)['body']['totals']
        self.assertEqual((totals['conciliada']['count'], totals['ignorada']['count'], totals['pendiente']['count']), (1, 1, 1))

    def test_no_concilia_importes_o_cuentas_distintas_ni_dos_veces(self):
        cookie, csrf, post, acc, tid = self.setup_transfer()
        self.assertEqual(post('/api/bank/transfers/%d' % tid, action='confirmar')['status'], 200)
        sid = post('/api/bank/statements/import', bank_account_id=str(acc), content=CSV)['body']['id']
        lines = {l['amount_cents']: l for l in self.request('/api/bank/statements/%d' % sid, cookie=cookie)['body']['lines']}
        wrong = post('/api/bank/statements/resolve', line_id=str(lines[2000]['id']), action='conciliar', kind='transferencia', target_id=str(tid))
        self.assertEqual(wrong['status'], 409)                                         # importe distinto
        ok = post('/api/bank/statements/resolve', line_id=str(lines[14250]['id']), action='conciliar', kind='transferencia', target_id=str(tid))
        self.assertEqual(ok['status'], 200, ok['body'])
        # Otro extracto (otro archivo) con la misma transferencia: no se concilia dos veces.
        other = CSV.replace('1.162,05', '1.162,06')
        sid2 = post('/api/bank/statements/import', bank_account_id=str(acc), content=other)['body']['id']
        line2 = next(l for l in self.request('/api/bank/statements/%d' % sid2, cookie=cookie)['body']['lines'] if l['amount_cents'] == 14250)
        self.assertEqual(line2['suggestions']['items'], [])
        self.assertEqual(post('/api/bank/statements/resolve', line_id=str(line2['id']), action='conciliar', kind='transferencia', target_id=str(tid))['status'], 409)

    def test_liquidacion_datafast_por_lote_neto(self):
        cookie, csrf, post, acc, tid = self.setup_transfer()
        with app.connect() as c:
            for n, (gross, net) in enumerate(((10000, 9530), (5000, 4765))):
                c.execute("INSERT INTO card_vouchers(code,issuer_bank,brand,tx_type,lot,reference,approval_code,paid_at,amount_cents,last4,status,commission_cents,net_cents,settled_at,created_at,updated_at) "
                          "VALUES (?,'Banco Ficticio','Visa','corriente','000123',?,'AP01','2026-11-29T10:00',?,'1234','liquidada',?,?,'2026-11-30','2026-11-29','2026-11-30')",
                          ('VC-F%d' % n, 'R%d' % n, gross, gross - net, net))
            c.commit()
        text = 'Fecha;Descripción;Documento;Crédito\n01/12/2026;DATAFAST LIQ LOTE 000123;55;142,95\n'
        sid = post('/api/bank/statements/import', bank_account_id=str(acc), content=text)['body']['id']
        line = self.request('/api/bank/statements/%d' % sid, cookie=cookie)['body']['lines'][0]
        self.assertEqual([(i['kind'], i['id'], i['safe']) for i in line['suggestions']['items']], [('datafast', '000123', True)])
        ok = post('/api/bank/statements/resolve', line_id=str(line['id']), action='conciliar', kind='datafast', target_id='000123')
        self.assertEqual(ok['status'], 200, ok['body'])
        with app.connect() as c:
            self.assertEqual(c.execute('SELECT COUNT(*) FROM bank_line_vouchers').fetchone()[0], 2)
            self.assertEqual(c.execute("SELECT COUNT(*) FROM payment_events WHERE event='conciliado'").fetchone()[0], 2)
        # Otro extracto con el mismo abono: el lote ya no se sugiere ni se concilia dos veces.
        sid2 = post('/api/bank/statements/import', bank_account_id=str(acc), content=text + '02/12/2026;OTRO;1;1,00\n')['body']['id']
        line2 = next(l for l in self.request('/api/bank/statements/%d' % sid2, cookie=cookie)['body']['lines'] if l['amount_cents'] == 14295)
        self.assertEqual(line2['suggestions']['items'], [])
        self.assertEqual(post('/api/bank/statements/resolve', line_id=str(line2['id']), action='conciliar', kind='datafast', target_id='000123')['status'], 409)

    def test_columnas_manuales_permisos_y_errores(self):
        cookie, csrf, post, acc, tid = self.setup_transfer()
        plain = 'A,B,C\n2026-12-01,Pago ficticio,"1,234.56"\n'
        self.assertEqual(post('/api/bank/statements/preview', bank_account_id=str(acc), content=plain)['status'], 400)  # sin encabezados reconocibles
        mapped = post('/api/bank/statements/preview', bank_account_id=str(acc), content=plain, mapping='{"date":0,"description":1,"amount":2}')
        self.assertEqual((mapped['status'], mapped['body']['credits_cents']), (200, 123456), mapped['body'])
        self.assertEqual(post('/api/bank/statements/preview', bank_account_id='999', content=CSV)['status'], 400)
        tcookie, tcsrf = self.tech()
        self.assertEqual(self.request('/api/bank/statements', cookie=tcookie)['status'], 403)
        self.assertEqual(self.request('/api/bank/statements/import', {'bank_account_id': str(acc), 'content': CSV}, cookie=tcookie, csrf=tcsrf)['status'], 403)

    def test_archivos_ilegibles_dan_un_mensaje_y_no_un_error_interno(self):
        # INC-20261222-001: un extracto que el lector CSV no podía leer terminaba en «Error» interno (bank_reconciliation._rows).
        for raw in ('PK\x03\x04 contenido de Excel ficticio', '%PDF-1.7 extracto ficticio', 'Fecha;Detalle\x00;Valor\n01/12/2026;X;1,00\n',
                    'Fecha;Descripción;Crédito\n01/12/2026;"' + 'x' * 140000 + '";1,00\n'):
            with self.assertRaises(recon.ReconError):
                recon.parse(raw)
        # Un extracto en UTF-16 leído como texto (un nulo tras cada carácter) se lee igual que el original.
        wide = ''.join(ch + '\x00' for ch in CSV.replace('Descripción', 'Descripcion'))
        self.assertEqual(len(recon.parse(wide)['lines']), len(recon.parse(CSV)['lines']))
        cookie, csrf, post, acc, tid = self.setup_transfer()
        r = post('/api/bank/statements/preview', bank_account_id=str(acc), content='PK\x03\x04 Excel ficticio', file_name='extracto.xlsx')
        self.assertEqual(r['status'], 400)
        self.assertIn('CSV', r['body']['error'])


if __name__ == '__main__':
    unittest.main()
