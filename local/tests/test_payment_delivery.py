"""Smart Payment Delivery 4.0: anticipos, saldos, cuentas, comprobantes, retención y permisos. Datos ficticios, base temporal."""
from datetime import timedelta
import sqlite3
import unittest
from uuid import uuid4

import app
import banking
import equipment
import payment_delivery as pd
import quotes
import repair_status
import test_app
from reception import reception_now

PNG = b'\x89PNG\r\n\x1a\n' + b'comprobante ficticio ' * 10
ACCOUNT = {'bank': 'Banco Pichincha', 'account_type': 'ahorros', 'number': '2200000001', 'holder': 'Empresa Ficticia', 'holder_id': '0100000017'}


class Base(unittest.TestCase):
    setUpClass = classmethod(test_app.SecurityTests.setUpClass.__func__)
    setUp, tearDown = test_app.SecurityTests.setUp, test_app.SecurityTests.tearDown
    request, login, order_data = test_app.SecurityTests.request, test_app.SecurityTests.login, test_app.SecurityTests.order_data

    def prepare(self, prices=('100,00',), taxed=False):
        self.cookie, self.csrf = self.login()
        made = self.request('/api/orders', self.order_data({'request_key': str(uuid4()), 'email': 'cliente@example.invalid'}), cookie=self.cookie, csrf=self.csrf)
        self.assertIn(made['status'], (200, 201), made['body'])
        self.oid, self.now = made['body']['id'], reception_now()
        self.c = app.connect()
        self.addCleanup(self.c.close)
        self.user = dict(self.c.execute("SELECT * FROM users WHERE role='administrador' LIMIT 1").fetchone())
        self.accounts = []
        for n in range(3):
            self.accounts.append(banking.save(self.c, dict(ACCOUNT, number='220000000%d' % n), self.user, self.now))
        self.qid = self.quote(prices)

    def quote(self, prices, independent=False):
        qid = quotes.create(self.c, self.oid, self.user, self.now, independent=independent)
        items = [{'description': 'Servicio %d' % n, 'category': 'servicio', 'quantity': 1, 'unit_cents': equipment.cents_of(price), 'taxed': False} for n, price in enumerate(prices)]
        quotes.save(self.c, quotes.get(self.c, qid), {'items': items, 'notes': '', 'valid_until': ''}, self.user, self.now)
        return qid

    def terms(self, mode='porcentaje', qid=None, **fields):
        data = {'mode': mode, 'accounts': ','.join(map(str, self.accounts[:2])), 'main': str(self.accounts[1]), **fields}
        return pd.save_terms(self.c, 'presupuesto', qid or self.qid, data, self.user, self.now)

    def approve(self, qid=None, reject=()):
        qid = qid or self.qid
        self.token = quotes.send(self.c, quotes.get(self.c, qid), 'cliente@example.invalid', self.user, self.now)
        repair_status.auto(self.c, self.oid, 'quote_sent', self.now, self.user['id'])
        items = quotes.items_of(self.c, qid)
        quotes.decide(self.c, quotes.get(self.c, qid), {i['id']: 'rechazado' if n in reject else 'aprobado' for n, i in enumerate(items)}, self.now)

    def summary(self, qid=None):
        return pd.summary(self.c, quotes.get(self.c, qid or self.qid))

    def status(self):
        return self.c.execute('SELECT status FROM orders WHERE id=?', (self.oid,)).fetchone()[0]

    def proof(self, amount='50,00', reference='REF-1001', content=PNG, **fields):
        data = {'amount': amount, 'reference': reference, 'account': str(self.accounts[0]), 'paid_on': self.now.date().isoformat(), **fields}
        return pd.receive(self.c, quotes.get(self.c, self.qid), data, ('recibo.png', content), self.now)

    def review(self, pid, action, **fields):
        return pd.review(self.c, pid, {'action': action, **fields}, self.user, self.now)


class PaymentDeliveryTests(Base):
    def test_required_amounts_have_no_rounding_errors(self):
        for mode, bp, fixed, total, expected in (('sin_anticipo', 0, 0, 10000, 0), ('porcentaje', 5000, 0, 10001, 5001), ('porcentaje', 3333, 0, 10000, 3333), ('porcentaje', 1250, 0, 99999, 12500),
                                                 ('importe', 0, 4000, 10000, 4000), ('importe', 0, 20000, 10000, 10000), ('total', 0, 0, 12345, 12345), ('porcentaje', 5000, 0, 0, 0)):
            self.assertEqual(pd.required_cents(mode, bp, fixed, total), expected)

    def test_quote_without_terms_behaves_as_before(self):
        self.prepare()
        self.approve()
        s = self.summary()
        self.assertFalse(s['configured'])
        self.assertEqual((s['state'], s['required_cents'], s['held']), ('sin_anticipo', 0, False))
        self.assertNotEqual(self.status(), 'presupuesto')
        self.assertEqual(pd.held(self.c, self.oid), [])

    def test_percentage_holds_until_confirmed_and_proof_credits_nothing(self):
        self.prepare()
        self.terms(percent='50')
        self.approve()
        s = self.summary()
        self.assertEqual((s['total_cents'], s['required_cents'], s['missing_cents'], s['balance_cents'], s['state']), (10000, 5000, 5000, 10000, 'pendiente'))
        self.assertTrue(s['held'])
        self.assertEqual(self.status(), 'presupuesto')
        self.assertIn('no está confirmado', repair_status.check(self.c, self.oid, 'presupuesto', 'reparacion'))
        pid, dup = self.proof()
        self.assertFalse(dup)
        s = self.summary()
        self.assertEqual((s['state'], s['confirmed_cents']), ('comprobante_recibido', 0))
        self.assertEqual(self.c.execute('SELECT COUNT(*) FROM order_payments').fetchone()[0], 0)
        self.review(pid, 'validar')
        self.assertEqual(self.summary()['state'], 'en_validacion')
        out = self.review(pid, 'confirmar')
        self.assertEqual(out['amount_cents'], 5000)
        self.assertTrue(out['released'])
        s = self.summary()
        self.assertEqual((s['state'], s['confirmed_cents'], s['missing_cents'], s['balance_cents'], s['held']), ('anticipo_confirmado', 5000, 0, 5000, False))
        self.assertNotEqual(self.status(), 'presupuesto')
        self.assertEqual(repair_status.check(self.c, self.oid, 'diagnostico', 'reparacion'), '')
        row = self.c.execute('SELECT t.status,t.file_id,p.file_id proof_file FROM bank_transfers t JOIN payment_proofs p ON p.transfer_id=t.id').fetchone()
        self.assertEqual((row['status'], row['file_id']), ('confirmado', row['proof_file']))

    def test_confirming_twice_never_duplicates_the_payment(self):
        self.prepare()
        self.terms(percent='50')
        self.approve()
        pid, _ = self.proof()
        self.review(pid, 'confirmar')
        with self.assertRaises(pd.PaymentError):
            self.review(pid, 'confirmar')
        self.assertEqual(self.c.execute('SELECT COUNT(*),SUM(amount_cents) FROM order_payments').fetchone()[:], (1, 5000))
        with self.assertRaises(sqlite3.IntegrityError):
            self.c.execute("UPDATE payment_proofs SET status='recibido' WHERE id=?", (pid,))

    def test_same_file_and_same_reference_are_not_credited_twice(self):
        self.prepare()
        self.terms(percent='80')
        self.approve()
        pid, _ = self.proof()
        self.assertEqual(self.proof(), (pid, True))
        other, _ = self.proof(content=PNG + b'otro', reference='ref-1001')
        self.assertTrue(pd.proof_warnings(self.c, pd.get_proof(self.c, other)))
        self.review(pid, 'confirmar')
        with self.assertRaises(pd.PaymentError) as caught:
            self.review(other, 'confirmar')
        self.assertEqual(caught.exception.status, 409)
        self.assertEqual(self.c.execute('SELECT COUNT(*) FROM order_payments').fetchone()[0], 1)

    def test_payment_already_registered_by_staff_is_linked(self):
        self.prepare()
        self.terms(percent='50')
        self.approve()
        status, out = equipment.add_payment(self.c, self.oid, {'method': 'transferencia', 'amount': '50.00', 'bank_account_id': str(self.accounts[0]), 'reference': 'REF-1001', 'request_key': str(uuid4())}, self.user, self.now)
        self.assertEqual(status, 201, out)
        self.assertEqual(self.summary()['confirmed_cents'], 0)   # transferencia sin verificar: no es un abono confirmado
        self.assertTrue(self.summary()['held'])
        pid, _ = self.proof()
        self.assertEqual(self.review(pid, 'confirmar')['payment_id'], out['id'])
        self.assertEqual(self.c.execute('SELECT COUNT(*) FROM order_payments').fetchone()[0], 1)
        self.assertEqual(self.summary()['state'], 'anticipo_confirmado')

    def test_rejection_requires_reason_and_allows_a_new_proof(self):
        self.prepare()
        self.terms(percent='50')
        self.approve()
        pid, _ = self.proof()
        with self.assertRaises(pd.PaymentError):
            self.review(pid, 'rechazar', note='no')
        self.review(pid, 'rechazar', note='No consta en el banco')
        s = self.summary()
        self.assertEqual((s['state'], s['confirmed_cents'], s['held']), ('comprobante_rechazado', 0, True))
        again, dup = self.proof()
        self.assertFalse(dup)
        self.assertNotEqual(again, pid)

    def test_partial_then_total_and_message_never_asks_for_confirmed_money(self):
        self.prepare()
        self.terms(mode='importe', amount='60,00')
        self.approve()
        self.assertEqual(pd.message(self.summary()), list(pd.ADVANCE_TEXT))
        pid, _ = self.proof(amount='20,00')
        self.review(pid, 'confirmar')
        s = self.summary()
        self.assertEqual((s['state'], s['missing_cents'], s['balance_cents'], s['held']), ('parcial', 4000, 8000, True))
        self.assertIn('$40,00', pd.message(s)[0])
        pid, _ = self.proof(amount='80,00', reference='REF-2', content=PNG + b'2')
        self.review(pid, 'confirmar')
        s = self.summary()
        self.assertEqual((s['state'], s['balance_cents'], s['held']), ('total_confirmado', 0, False))
        self.assertIn('No necesita realizar', pd.message(s)[0])
        with self.assertRaises(pd.PaymentError):
            self.proof(reference='REF-3', content=PNG + b'3')

    def test_no_advance_and_total_messages(self):
        self.prepare()
        self.terms(mode='sin_anticipo')
        self.assertIn('no requiere anticipo', pd.message(self.summary())[0])
        self.terms(mode='total')
        self.assertIn('el pago total indicado', pd.message(self.summary())[0])
        self.assertEqual(self.summary()['required_cents'], 10000)

    def test_cash_payment_and_center_confirmation_also_release(self):
        self.prepare()
        self.terms(percent='50')
        self.approve()
        status, out = equipment.add_payment(self.c, self.oid, {'method': 'transferencia', 'amount': '50.00', 'bank_account_id': str(self.accounts[0]), 'reference': 'REF-9', 'request_key': str(uuid4())}, self.user, self.now)
        tid = self.c.execute('SELECT id FROM bank_transfers').fetchone()[0]
        banking.transfer_action(self.c, tid, 'confirmar', '', self.user, self.now)
        self.assertFalse(self.summary()['held'])

    def test_partial_approval_uses_only_the_approved_total(self):
        self.prepare(('100,00', '50,00'))
        self.terms(percent='50')
        self.assertEqual(self.summary()['required_cents'], 7500)
        self.approve(reject=(1,))
        self.assertEqual((self.summary()['total_cents'], self.summary()['required_cents']), (10000, 5000))

    def test_two_quotes_share_confirmed_money_in_order(self):
        self.prepare()
        self.terms(percent='50')
        self.approve()
        second = self.quote(('40,00',), independent=True)
        self.terms(percent='50', qid=second)
        self.now += timedelta(minutes=1)
        self.approve(second)
        pid, _ = self.proof(amount='100,00')
        self.review(pid, 'confirmar')
        self.assertEqual(self.summary()['state'], 'total_confirmado')
        self.assertEqual((self.summary(second)['confirmed_cents'], self.summary(second)['held']), (0, True))
        self.assertTrue(pd.held(self.c, self.oid))

    def test_exception_is_admin_only_audited_and_releases(self):
        self.prepare()
        self.terms(percent='50')
        self.approve()
        quote = quotes.get(self.c, self.qid)
        with self.assertRaises(pd.PaymentError):
            pd.authorize_exception(self.c, quote, 'Cliente frecuente autorizado', dict(self.user, role='tecnico'), self.now)
        with self.assertRaises(pd.PaymentError):
            pd.authorize_exception(self.c, quote, 'corto', self.user, self.now)
        pd.authorize_exception(self.c, quote, 'Cliente corporativo con convenio', self.user, self.now)
        s = self.summary()
        self.assertEqual((s['held'], s['missing_cents'], s['confirmed_cents']), (False, 5000, 0))
        self.assertTrue(s['exception'])
        with self.assertRaises(sqlite3.IntegrityError):
            self.c.execute('DELETE FROM payment_exceptions')

    def test_only_active_verified_accounts_and_main_order(self):
        self.prepare()
        self.terms(percent='50')
        self.assertEqual([(a['id'], a['is_main']) for a in pd.accounts(self.c, 'presupuesto', self.qid)], [(self.accounts[1], True), (self.accounts[0], False)])
        banking.set_state(self.c, self.accounts[1], False, self.user, self.now)
        self.assertEqual([(a['id'], a['is_main']) for a in pd.accounts(self.c, 'presupuesto', self.qid)], [(self.accounts[0], True)])
        with self.assertRaises(pd.PaymentError):
            self.terms(percent='50')
        self.c.execute('UPDATE bank_accounts SET verified=0 WHERE id=?', (self.accounts[0],))
        self.assertEqual(pd.accounts(self.c, 'presupuesto', self.qid), [])

    def test_terms_are_admin_only_and_frozen_after_decision(self):
        self.prepare()
        with self.assertRaises(pd.PaymentError):
            pd.save_terms(self.c, 'presupuesto', self.qid, {'mode': 'total'}, dict(self.user, role='tecnico'), self.now)
        for bad in ({'mode': 'x'}, {'mode': 'porcentaje', 'percent': '0'}, {'mode': 'porcentaje', 'percent': '100'}, {'mode': 'importe', 'amount': '-1'}, {'mode': 'importe', 'amount': '500'}):
            with self.assertRaises(pd.PaymentError):
                self.terms(**bad)
        self.terms(percent='50')
        self.approve()
        with self.assertRaises(pd.PaymentError):
            self.terms(percent='80')
        self.terms(percent='50', accounts=str(self.accounts[2]))
        self.assertEqual([a['id'] for a in pd.accounts(self.c, 'presupuesto', self.qid)], [self.accounts[2]])

    def test_new_version_keeps_terms_without_proofs(self):
        self.prepare()
        self.terms(percent='30')
        quotes.send(self.c, quotes.get(self.c, self.qid), 'cliente@example.invalid', self.user, self.now)
        new = quotes.create(self.c, self.oid, self.user, self.now, base=quotes.get(self.c, self.qid))
        s = self.summary(new)
        self.assertEqual((s['configured'], s['percent'], s['required_cents']), (True, '30', 3000))
        self.assertEqual(len(pd.accounts(self.c, 'presupuesto', new)), 2)

    def test_files_are_checked_by_content(self):
        good = b'%PDF-1.4\n' + b'x' * 100 + b'\n%%EOF'
        self.assertEqual(pd.check_file(good), 'application/pdf')
        for bad in (b'', b'MZ' + b'0' * 200, b'<html>' + b'0' * 200, b'%PDF-1.4' + b'x' * 100, good.replace(b'xxx', b'/JavaScript ', 1), PNG[:10], b'\xff\xd8\xff' + b'0' * (pd.FILE_LIMIT + 1)):
            with self.assertRaises(pd.PaymentError):
                pd.check_file(bad)

    def test_receive_validates_fields_and_limits(self):
        self.prepare()
        self.terms(percent='50')
        with self.assertRaises(pd.PaymentError):
            self.proof()   # todavía sin aprobar: no hay nada que cobrar
        self.approve()
        for fields in ({'amount': '0'}, {'reference': 'x'}, {'account': str(self.accounts[2])}, {'paid_on': '2099-01-01'}, {'content': b'nada'}):
            with self.assertRaises(pd.PaymentError):
                self.proof(**fields)
        for n in range(pd.MAX_OPEN):
            self.proof(reference='R-%d00' % n, content=PNG + b'%d' % n)
        with self.assertRaises(pd.PaymentError):
            self.proof(reference='R-900', content=PNG + b'z')
        pd.set_uploads(self.c, quotes.get(self.c, self.qid), True, self.user, self.now)
        self.assertFalse(pd.can_upload(self.c, quotes.get(self.c, self.qid)))

    def test_intelligence_and_reminders_use_real_facts(self):
        self.prepare()
        self.terms(percent='50')
        self.approve()
        info = pd.intelligence(self.c, self.now)
        self.assertEqual((len(info['pending_advance']), len(info['authorizations']), len(info['reminders'])), (1, 1, 0))
        pd.set_reminder_days(self.c, '2', self.user)
        later = self.now + timedelta(days=3)
        self.assertEqual(len(pd.intelligence(self.c, later)['reminders']), 1)
        pd.mark_reminded(self.c, quotes.get(self.c, self.qid), self.user, later)
        with self.assertRaises(pd.PaymentError):
            pd.mark_reminded(self.c, quotes.get(self.c, self.qid), self.user, later)
        self.proof()
        self.assertEqual(pd.intelligence(self.c, later + timedelta(days=9))['reminders'], [])   # con un comprobante en revisión no se vuelve a pedir
        self.assertEqual(len(pd.intelligence(self.c, later)['proofs']), 1)

    def test_staff_api_is_admin_only_and_confirms_once(self):
        self.prepare()
        def post(path, data, cookie=None, csrf=None):
            return self.request(path, data, cookie=cookie or self.cookie, csrf=csrf or self.csrf)
        self.c.commit()
        bad = post('/api/quotes/%d' % self.qid, {'action': 'payment_terms', 'mode': 'porcentaje', 'percent': '50', 'accounts': ''})
        self.assertEqual((bad['status'], list(bad['body']['fields'])), (400, ['accounts']), bad['body'])
        ok = post('/api/quotes/%d' % self.qid, {'action': 'payment_terms', 'mode': 'porcentaje', 'percent': '50', 'accounts': str(self.accounts[0])})
        self.assertEqual((ok['status'], ok['body']['quote']['payment']['required_cents']), (200, 5000), ok['body'])
        self.approve()
        self.assertEqual(pd.order_missing(self.c, self.oid), 5000)
        pid, _ = self.proof()
        self.c.commit()
        self.assertEqual(self.request('/api/payments/proofs/%d/file' % pid)['status'], 401)
        self.assertEqual(post('/api/payments/proofs/%d' % pid, {'action': 'confirmar'}, csrf='x')['status'], 403)
        self.assertEqual(self.request('/api/payments/proofs/%d/file' % pid, cookie=self.cookie)['status'], 200)
        self.assertEqual(self.request('/api/payments/intelligence', cookie=self.cookie)['body']['proofs'][0]['id'], pid)
        first = post('/api/payments/proofs/%d' % pid, {'action': 'confirmar'})
        self.assertEqual((first['status'], first['body']['quote']['payment']['state']), (200, 'anticipo_confirmado'), first['body'])
        self.assertEqual(post('/api/payments/proofs/%d' % pid, {'action': 'confirmar'})['status'], 409)
        self.assertEqual(self.c.execute('SELECT COUNT(*) FROM order_payments WHERE order_id=?', (self.oid,)).fetchone()[0], 1)
        self.assertEqual(pd.order_missing(self.c, self.oid), 0)

    def test_pdf_mail_and_notices_show_the_real_situation(self):
        import quote_pdf
        from unittest.mock import patch
        self.prepare()
        self.terms(percent='50')
        self.approve()
        pid, _ = self.proof()
        self.c.commit()
        detail = quotes.detail(self.c, quotes.get(self.c, self.qid))
        self.assertTrue(quote_pdf.render(quotes.with_pdf_photos(self.c, detail), app.order_document(self.c, self.oid), None).startswith(b'%PDF'))
        feed = self.request('/api/notifications', cookie=self.cookie)
        self.assertEqual(feed['status'], 200)
        self.assertIn('1 comprobante de pago por verificar', str(feed['body']))
        sent = []
        with patch.object(app.mail_pro, 'configured', return_value=True), patch.object(app, 'send_institutional', side_effect=lambda *a, **k: sent.append(a)):
            r = self.request('/api/payments/proofs/%d' % pid, {'action': 'confirmar'}, cookie=self.cookie, csrf=self.csrf)
        self.assertEqual((r['status'], r['body']['result']['mail'], len(sent)), (200, 'sent', 1), r['body'])
        self.assertIn('se autoriza la continuación', sent[0][5])
        self.assertNotIn('2200000', sent[0][5])
        self.assertNotIn('por verificar', str(self.request('/api/notifications', cookie=self.cookie)['body']))

    def proforma(self):
        import json
        from test_proforma_orders import CLIENT, ITEMS
        made = self.request('/api/proformas', dict(CLIENT, items=json.dumps(ITEMS), request_key='proforma-pay4-000001'), cookie=self.cookie, csrf=self.csrf)
        self.assertEqual(made['status'], 200, made['body'])
        return made['body']['id']

    def test_proforma_accounts_show_on_page_and_pdf_without_touching_money(self):
        import invoicing
        import proformas
        from unittest.mock import patch
        self.prepare()
        self.c.commit()
        pid = self.proforma()
        path = '/api/proformas/%d' % pid
        post = lambda **d: self.request(path, dict(d, action='payment_accounts'), cookie=self.cookie, csrf=self.csrf)
        before = self.request(path, cookie=self.cookie)['body']
        self.assertEqual((before['payment_accounts'], before['payment_ready']), ([], True))
        self.assertEqual(post(accounts='999999')['status'], 409)
        done = post(accounts=','.join(map(str, self.accounts[:2])), main=str(self.accounts[1]))
        self.assertEqual(done['status'], 200, done['body'])
        self.assertEqual([a['id'] for a in done['body']['payment_accounts']], [self.accounts[1], self.accounts[0]])
        for key in ('totals', 'paid_cents', 'balance_cents', 'advances'):
            self.assertEqual(done['body'][key], before[key], key)
        self.assertEqual(pd.terms(self.c, 'proforma', pid)['mode'], 'sin_anticipo', 'la proforma conserva sus anticipos de siempre')
        with patch.object(invoicing, 'TEST_MODE', False):
            html = str(proformas.decision_page(self.c, 'x' * 40, 'k', proformas.get(self.c, pid)))
        self.assertIn('2200000000', html)
        self.assertIn('2200000001', html)
        self.assertNotIn('2200000002', html)
        self.assertTrue(self.request(path + '.pdf', cookie=self.cookie)['body'].startswith(b'%PDF'))
        banking.set_state(self.c, self.accounts[1], False, self.user, self.now)
        self.c.commit()
        self.assertEqual([(a['id'], a['is_main']) for a in self.request(path, cookie=self.cookie)['body']['payment_accounts']], [(self.accounts[0], True)])

    def test_missing_migration_keeps_quotes_working(self):
        self.prepare()
        for table in ('payment_proofs', 'payment_exceptions', 'payment_terms_events', 'payment_terms_accounts', 'payment_terms'):
            self.c.execute('DROP TABLE ' + table)
        self.approve()
        self.assertFalse(self.summary()['configured'])
        self.assertNotEqual(self.status(), 'presupuesto')
        with self.assertRaises(pd.PaymentError) as caught:
            self.terms(percent='50')
        self.assertEqual(caught.exception.status, 503)


if __name__ == '__main__':
    unittest.main()
