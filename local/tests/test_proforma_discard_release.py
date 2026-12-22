"""Descartar el borrador de factura de una proforma la deja disponible para facturar de nuevo (v1.30.1). Base temporal y datos
ficticios: nada se emite ni se envía. Caso real que lo originó: proforma con tarjeta de crédito, anticipo con tarjeta, borrador con
el recargo, borrador descartado y la proforma quedaba «Convertida» sin poder facturar, registrar ni anular anticipos."""
import json
import unittest

import test_cash_rules
import test_card_surcharge
import app
import proformas

ITEMS = test_card_surcharge.ITEMS  # 100,00 con IVA incluido
CARD = test_card_surcharge.CARD


class ProformaDiscardReleaseTests(unittest.TestCase):
    locals().update(test_card_surcharge.helpers(test_cash_rules.CashRulesTests))
    locals().update({k: v for k, v in test_card_surcharge.helpers(test_card_surcharge.CardSurchargeTests).items() if k in ('setup_surcharge', 'items')})

    def card_case(self, key):
        cookie, csrf, post, _ = self.paid_order(1000, pay=False)
        self.setup_surcharge()
        self.configure(post)
        made = post('/api/proformas', origin='cliente', items=ITEMS, client_name='Cliente Ficticio', client_identification='0100000017',
                    payment_method='credito_corriente', request_key='descarte-proforma-' + key, **CARD)
        self.assertEqual(made['status'], 200, made['body'])
        pid = made['body']['id']
        self.assertEqual(post('/api/proformas/%d' % pid, action='decide', decision='aprobada', note='Aprobada por el cliente por teléfono (ficticio)')['status'], 200)
        r = post('/api/proformas/%d' % pid, action='advance', method='credito', amount='100', reference='001003', request_key='descarte-anticipo-' + key)
        self.assertEqual(r['status'], 200, r['body'])
        inv = post('/api/proformas/%d' % pid, action='convert')
        self.assertEqual(inv['status'], 200, inv['body'])
        self.assertEqual(inv['body']['invoice']['total_cents'], 10900)  # 100,00 + recargo 9 %
        return cookie, post, pid, inv['body']['invoice_id']

    def detail(self, cookie, pid):
        return self.request('/api/proformas/%d' % pid, cookie=cookie)['body']

    def test_descartar_libera_proforma_y_anticipos_y_permite_refacturar(self):
        cookie, post, pid, iid = self.card_case('01')
        gone = post('/api/invoicing/%d' % iid, action='discard')
        self.assertEqual(gone['status'], 200, gone['body'])
        code = self.detail(cookie, pid)['proforma']['code']
        self.assertEqual(gone['body']['released_proforma'], code)  # el aviso solo se muestra si se liberó de verdad
        d = self.detail(cookie, pid)
        self.assertEqual((d['proforma']['status'], d['proforma']['invoice_id'], d['invoice'], d['can_convert']), ('aprobada', None, None, True))
        self.assertEqual([(a['amount_cents'], a['voided_at']) for a in d['advances']], [(10000, '')])  # el anticipo no cambia
        self.assertEqual(d['balance_cents'], 900)  # el recargo sigue en la proforma: falta 9,00
        self.assertIn('liberada', [e['event'] for e in d['events']])
        with app.connect() as c:
            self.assertEqual(c.execute("SELECT status FROM invoices WHERE id=?", (iid,)).fetchone()['status'], 'descartado')  # historial intacto
            self.assertEqual(c.execute("SELECT COUNT(*) FROM audit WHERE action='proforma_released' AND entity_id=?", (code,)).fetchone()[0], 1)
            self.assertIn('proforma_liberada', [r['event'] for r in c.execute('SELECT event FROM invoice_events WHERE invoice_id=?', (iid,))])
        # Anticipos de nuevo disponibles: no supera el saldo, se registra la diferencia y también se puede anular (administración).
        self.assertEqual(post('/api/proformas/%d' % pid, action='advance', method='credito', amount='9.01', reference='001003')['status'], 400)
        extra = post('/api/proformas/%d' % pid, action='advance', method='credito', amount='9', reference='001003', request_key='descarte-diferencia-01')
        self.assertEqual(extra['status'], 200, extra['body'])
        first = self.detail(cookie, pid)['advances'][0]['id']
        self.assertEqual(post('/api/proformas/%d' % pid, action='void_advance', advance_id=str(first), reason='Se registra el pago completo en un solo anticipo (ficticio)')['status'], 200)
        self.assertEqual(post('/api/proformas/%d' % pid, action='advance', method='credito', amount='100', reference='001003', request_key='descarte-reemplazo-01')['status'], 200)
        # Se factura de nuevo: un borrador nuevo, sin duplicar el recargo, con lo pagado igual a lo facturado.
        again = post('/api/proformas/%d' % pid, action='convert')
        self.assertEqual(again['status'], 200, again['body'])
        self.assertNotEqual(again['body']['invoice_id'], iid)
        self.assertEqual(again['body']['invoice']['total_cents'], 10900)
        self.assertEqual(len([r for r in self.items(pid) if r['code'] == proformas.SURCHARGE_CODE]), 1)
        with app.connect() as c:
            paid = c.execute('SELECT COALESCE(SUM(amount_cents),0) FROM invoice_payments WHERE invoice_id=?', (again['body']['invoice_id'],)).fetchone()[0]
        self.assertEqual(paid, 10900)
        self.assertEqual(self.detail(cookie, pid)['proforma']['status'], 'convertida')

    def test_proforma_bloqueada_antes_de_la_correccion_se_repara_sola(self):
        # Registros que quedaron bloqueados con la versión anterior (borrador descartado sin liberar la proforma).
        cookie, post, pid, iid = self.card_case('02')
        with app.connect() as c:
            c.execute("UPDATE invoices SET status='descartado' WHERE id=?", (iid,))
            c.commit()
        rows = self.request('/api/proformas', cookie=cookie)['body']
        row = [r for r in rows.get('rows', rows if isinstance(rows, list) else []) if r['id'] == pid]
        if row:
            self.assertEqual(row[0]['status'], 'aprobada')  # el listado ya la muestra liberada
        d = self.detail(cookie, pid)
        self.assertEqual((d['proforma']['status'], d['can_convert']), ('aprobada', True))
        events = [e for e in d['events'] if e['event'] == 'liberada']
        self.assertEqual(len(events), 1)  # una sola vez, aunque se consulte varias veces
        self.detail(cookie, pid)
        self.assertEqual(len([e for e in self.detail(cookie, pid)['events'] if e['event'] == 'liberada']), 1)
        self.assertEqual(post('/api/proformas/%d' % pid, action='advance', method='credito', amount='9', reference='001003', request_key='descarte-antiguo-01')['status'], 200)
        self.assertEqual(post('/api/proformas/%d' % pid, action='convert')['status'], 200)

    def test_no_libera_con_factura_emitida_ni_otra_vigente(self):
        cookie, post, pid, iid = self.card_case('03')
        with app.connect() as c:
            c.execute("UPDATE invoices SET status='pendiente' WHERE id=?", (iid,))
            c.commit()
        self.assertEqual(post('/api/invoicing/%d' % iid, action='discard')['status'], 409)  # emitida: no se descarta
        d = self.detail(cookie, pid)
        self.assertEqual((d['proforma']['status'], d['proforma']['invoice_id']), ('convertida', iid))
        self.assertEqual(post('/api/proformas/%d' % pid, action='advance', method='credito', amount='1', reference='001003')['status'], 409)
        # Una proforma con otra factura vigente no se libera aunque apunte a una descartada.
        with app.connect() as c:
            c.execute("UPDATE invoices SET status='descartado' WHERE id=?", (iid,))
            c.execute("INSERT INTO invoices(status,environment,source_kind,source_id,subtotal_cents,discount_cents,tax_cents,total_cents,created_at,updated_at) "
                              "SELECT 'pendiente',environment,'proforma',source_id,0,0,0,0,created_at,updated_at FROM invoices WHERE id=?", (iid,)).lastrowid
            import datetime
            self.assertEqual(proformas.release_discarded(c, datetime.datetime(2026, 12, 21, 12, 0)), [])
            c.rollback()  # nada de esto se guarda

    def test_documento_de_prueba_retirado_tambien_libera(self):
        cookie, post, pid, iid = self.card_case('04')
        with app.connect() as c:
            c.execute("UPDATE invoices SET status='rechazado',environment='1' WHERE id=?", (iid,))
            c.commit()
        r = post('/api/invoicing/%d' % iid, action='retire_test', reason='Documento de prueba antes de facturar en real (ficticio)')
        self.assertEqual(r['status'], 200, r['body'])
        self.assertTrue(r['body']['released_proforma'])
        self.assertEqual(self.detail(cookie, pid)['proforma']['status'], 'aprobada')

    def test_venta_directa_descartada_no_duplica_cobros(self):
        cookie, csrf, post, _ = self.paid_order(1000, pay=False)
        pid = post('/api/proformas', origin='directa', items=ITEMS, client_name='Cliente Ficticio', client_identification='0100000017', request_key='descarte-directa-01')['body']['id']
        pays = json.dumps([{'method': 'efectivo', 'amount': '100,00'}])
        sold = post('/api/proformas/%d' % pid, action='checkout', payments=pays, request_key='descarte-directa-cobro-1')
        self.assertEqual(sold['status'], 200, sold['body'])
        self.assertEqual(post('/api/invoicing/%d' % sold['body']['invoice_id'], action='discard')['status'], 200)
        again = post('/api/proformas/%d' % pid, action='checkout', payments=pays, request_key='descarte-directa-cobro-2')
        self.assertEqual(again['body'].get('invoice_id', sold['body']['invoice_id']), sold['body']['invoice_id'], again['body'])  # sin nuevo cobro ni nueva factura
        with app.connect() as c:
            self.assertEqual(c.execute("SELECT COUNT(*) FROM advances WHERE proforma_id=? AND voided_at=''", (pid,)).fetchone()[0], 1)
        # Anular una venta directa la deja «Anulada» (no vuelve a facturarse ni sale del historial de ventas).
        self.assertEqual(post('/api/proformas/%d' % pid, action='convert')['body'].get('invoice_id'), sold['body']['invoice_id'])  # devuelve la misma, no crea otra
        with app.connect() as c:
            self.assertEqual(tuple(c.execute('SELECT status,invoice_id FROM proformas WHERE id=?', (pid,)).fetchone()), ('convertida', sold['body']['invoice_id']))
        rows = [r for r in self.request('/api/sales/history', cookie=cookie)['body']['rows'] if r['id'] == pid]
        self.assertEqual([r['state'] for r in rows], ['anulada'])

    def test_venta_directa_liberada_por_error_se_restaura(self):
        # Estado que dejaron v1.30.1–v1.30.4: venta directa anulada «liberada» como proforma aprobada.
        cookie, post, pid, iid = self.card_case('07')
        self.assertEqual(post('/api/invoicing/%d' % iid, action='discard')['status'], 200)  # proforma normal: se libera
        cookie2, post2, pid2, iid2 = self.card_case('08')
        self.assertEqual(post2('/api/invoicing/%d' % iid2, action='discard')['status'], 200)
        with app.connect() as c:
            c.execute("UPDATE proformas SET origin='directa' WHERE id IN (?,?)", (pid, pid2))
            self.assertEqual(c.execute('SELECT status FROM proformas WHERE id=?', (pid,)).fetchone()[0], 'aprobada')
            proformas.event(c, pid2, 'anticipo', 'Actividad posterior (ficticia).', app.reception_now())  # tuvo actividad después: no se toca
            c.commit()
        rows = {r['id']: r for r in self.request('/api/sales/history', cookie=cookie)['body']['rows']}
        self.assertEqual(rows[pid]['state'], 'anulada')
        self.assertNotIn(pid2, rows)
        with app.connect() as c:
            self.assertEqual(tuple(c.execute('SELECT status,invoice_id FROM proformas WHERE id=?', (pid,)).fetchone()), ('convertida', iid))
            self.assertEqual(c.execute('SELECT status FROM proformas WHERE id=?', (pid2,)).fetchone()[0], 'aprobada')
            self.assertEqual(c.execute("SELECT event FROM proforma_events WHERE proforma_id=? ORDER BY id DESC LIMIT 1", (pid,)).fetchone()[0], 'restaurada')
            self.assertEqual(c.execute("SELECT COUNT(*) FROM advances WHERE proforma_id=? AND COALESCE(voided_at,'')=''", (pid,)).fetchone()[0], 1)  # anticipos intactos
        self.assertEqual(proformas.restore_direct_sales(app.connect(), app.reception_now()), [])  # idempotente


if __name__ == '__main__':
    unittest.main()
