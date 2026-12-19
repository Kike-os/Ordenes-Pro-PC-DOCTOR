"""Permanencia en taller 4.0: fecha límite, etapas, mensaje del aviso, reintento manual, cierre de envíos interrumpidos,
próxima notificación y panel del listado. Datos ficticios y entrega simulada: no se envía ningún correo real."""
import unittest
from datetime import datetime, timedelta
from unittest.mock import patch
import test_app
import app, stay, stay_reminders
from reception import ECUADOR_TZ
from test_stay import StayRoutesTest

CONFIG = dict(stay.DEFAULTS)
NOW = datetime(2026, 6, 1, 12, 0, tzinfo=ECUADOR_TZ)


def info_at(days, hours=3, **extra):
    return stay.compute(dict({'received_at': (NOW - timedelta(days=days, hours=hours)).isoformat(), 'status_code': 'reparacion', 'delivered_at': None}, **extra), NOW, CONFIG)


class StayPremiumUnitTest(unittest.TestCase):
    def test_deadline_and_levels_for_every_state(self):
        # Ingreso hoy, a mitad del plazo, en aviso preventivo, en proximidad, el día límite y vencido: el nivel sale de los tramos configurados.
        for days, level in ((0, 'ok'), (45, 'ok'), (60, 'notice'), (75, 'near'), (90, 'overdue'), (97, 'overdue')):
            info = info_at(days)
            self.assertEqual(info['level'], level, days)
            self.assertEqual(datetime.fromisoformat(info['deadline_at']), datetime.fromisoformat(info['started_at']) + timedelta(days=90))
        # El caso de la captura: 48 días y 3 horas en taller está «Dentro del plazo» (no «Atención»); restan 42 días.
        sample = info_at(48)
        self.assertEqual((sample['level'], sample['remaining'], sample['percent']), ('ok', 42, 53))

    def test_stage_names(self):
        self.assertEqual([stay_reminders.stage_name(day, CONFIG) for day in CONFIG['mail_days']],
                         ['Recordatorio preventivo', 'Alerta de proximidad al vencimiento', 'Último recordatorio', 'Plazo vencido'])

    def test_message_has_facts_buttons_balance_and_no_sanctions(self):
        item = {'id': 1, 'code': 'PCD-0001', 'client': 'Cliente Ficticio', 'brand': 'HP', 'model': 'ProBook', 'status': 'listo'}
        subject, body = stay_reminders.message_for(item, info_at(76), CONFIG, {'stage': 75, 'status_label': 'Listo para entregar', 'balance_cents': 2550,
                                                                               'tracking': 'https://example.invalid/seguimiento/x', 'whatsapp': 'https://wa.me/593000000000'})
        self.assertIn('Aviso de permanencia · Alerta de proximidad al vencimiento', subject)
        for text in ('está listo', 'Orden: PCD-0001', 'Estado de la orden: Listo para entregar', 'Tiempo en taller: 76 días', 'Saldo pendiente: $25.50',
                     '[Consultar mi orden](https://example.invalid/seguimiento/x)', '[Coordinar el retiro](https://wa.me/593000000000)'):
            self.assertIn(text, body)
        for text in ('remat', 'recicl', 'desech', 'multa', 'sanci', 'abandon'):
            self.assertNotIn(text, body.lower())
        # En reparación no se dice que está listo; sin saldo ni enlaces no aparecen esas líneas.
        _, body = stay_reminders.message_for(dict(item, status='reparacion'), info_at(61), CONFIG, {'stage': 60})
        self.assertNotIn('está listo', body);self.assertNotIn('Saldo pendiente', body);self.assertNotIn('](', body)

    def test_schedule_states(self):
        on = dict(CONFIG, mail=True)
        self.assertEqual(stay_reminders.schedule(info_at(10), 'a@example.invalid', on)['state'], 'programado')
        self.assertEqual(stay_reminders.schedule(info_at(10), 'a@example.invalid', on)['day'], 60)
        self.assertEqual(stay_reminders.schedule(info_at(61), 'a@example.invalid', on)['state'], 'pendiente')
        self.assertEqual(stay_reminders.schedule(info_at(61), 'a@example.invalid', on, last_stage=60)['day'], 75)
        self.assertEqual(stay_reminders.schedule(info_at(95), 'a@example.invalid', on, last_stage=90)['state'], 'completo')
        self.assertEqual(stay_reminders.schedule(info_at(10), 'a@example.invalid', CONFIG)['state'], 'desactivado')
        self.assertEqual(stay_reminders.schedule(info_at(10), 'sin-correo', on)['state'], 'sin_canal')
        self.assertEqual(stay_reminders.schedule(info_at(10), 'a@example.invalid', on, extended=True)['state'], 'suspendido')
        self.assertEqual(stay_reminders.schedule(dict(info_at(10), closed=True), 'a@example.invalid', on)['state'], 'cancelado')


class StayPremiumRoutesTest(unittest.TestCase):
    setUpClass = classmethod(test_app.SecurityTests.setUpClass.__func__);setUp = test_app.SecurityTests.setUp;tearDown = test_app.SecurityTests.tearDown
    request = test_app.SecurityTests.request;login = test_app.SecurityTests.login;order_data = test_app.SecurityTests.order_data
    age = StayRoutesTest.age;order = StayRoutesTest.order

    def fail_once(self, oid):
        def broken(*_):
            raise RuntimeError('servidor no disponible')
        with app.connect() as c:
            stay_reminders.run(c, app.reception_now(), broken, limit=10)
            return dict(c.execute('SELECT stage,result FROM stay_reminders WHERE order_id=?', (oid,)).fetchone())

    def test_retry_is_single_admin_only_and_never_repeats(self):
        cookie, csrf = self.login();oid = self.order(cookie, csrf, 'p1');self.age(oid, 62)
        self.assertEqual(self.fail_once(oid), {'stage': 60, 'result': 'failed'})
        sent = []
        def deliver(recipient, subject, body):
            sent.append(subject);return '<reintento-%d@example.invalid>' % len(sent)
        payload = {'action': 'retry', 'order_id': str(oid), 'stage': '60'}
        with patch.object(app.mail_pro, 'configured', return_value=True), patch.object(app, 'stay_deliver', deliver):
            out = self.request('/api/stay/reminders', payload, cookie=cookie, csrf=csrf)
            self.assertEqual((out['status'], out['body']['result']), (200, 'sent'))
            self.assertEqual([(r['stage'], r['result'], r['stage_name']) for r in out['body']['reminders']], [(60, 'sent', 'Recordatorio preventivo')])
            # Un segundo clic no reenvía un aviso ya enviado.
            self.assertEqual(self.request('/api/stay/reminders', payload, cookie=cookie, csrf=csrf)['status'], 409)
            self.assertEqual(len(sent), 1)
            self.assertEqual(self.request('/api/stay/reminders', dict(payload, stage='x'), cookie=cookie, csrf=csrf)['status'], 400)
            with app.connect() as c:
                self.assertEqual(c.execute("SELECT COUNT(*) FROM audit WHERE action='stay_reminder_retry'").fetchone()[0], 1)
                c.execute("UPDATE users SET role='tecnico'")
            self.assertEqual(self.request('/api/stay/reminders', payload, cookie=cookie, csrf=csrf)['status'], 403)

    def test_retry_refused_after_delivery_and_without_mail(self):
        cookie, csrf = self.login();oid = self.order(cookie, csrf, 'p2');self.age(oid, 62);self.fail_once(oid)
        payload = {'action': 'retry', 'order_id': str(oid), 'stage': '60'}
        with patch.object(app.mail_pro, 'configured', return_value=False):
            self.assertEqual(self.request('/api/stay/reminders', payload, cookie=cookie, csrf=csrf)['status'], 409)
        self.request('/api/order-status', {'id': str(oid), 'status': 'entregado'}, cookie=cookie, csrf=csrf)
        with patch.object(app.mail_pro, 'configured', return_value=True), patch.object(app, 'stay_deliver', lambda *a: self.fail('no debe enviar')):
            self.assertEqual(self.request('/api/stay/reminders', payload, cookie=cookie, csrf=csrf)['status'], 409)
        with app.connect() as c:
            self.assertEqual(c.execute('SELECT result FROM stay_reminders WHERE order_id=?', (oid,)).fetchone()[0], 'failed')

    def test_interrupted_send_is_closed_not_resent(self):
        cookie, csrf = self.login();oid = self.order(cookie, csrf, 'p3');self.age(oid, 62)
        old = (app.reception_now() - timedelta(hours=1)).isoformat(timespec='seconds')
        with app.connect() as c:
            c.execute("INSERT INTO stay_reminders(order_id,stage,recipient,result,created_at) VALUES (?,60,'p3@example.invalid','processing',?)", (oid, old));c.commit()
            sent = []
            self.assertEqual(stay_reminders.run(c, app.reception_now(), lambda *a: sent.append(a) or '<x@example.invalid>', limit=10)['sent'], 0)
            row = c.execute('SELECT result,detail FROM stay_reminders WHERE order_id=?', (oid,)).fetchone()
        self.assertEqual((row['result'], sent), ('failed', []));self.assertIn('interrumpido', row['detail'])

    def test_list_panel_and_detail_show_real_notice_state(self):
        cookie, csrf = self.login();oid = self.order(cookie, csrf, 'p4');fresh = self.order(cookie, csrf, 'p5');self.age(oid, 62);self.fail_once(oid)
        rows = {row['id']: row for row in self.request('/api/orders?page=1', cookie=cookie)['body']['rows']}
        last = rows[oid]['stay']['last_notice']
        self.assertEqual((last['stage'], last['result_label'], last['name']), (60, 'Fallido', 'Recordatorio preventivo'))
        self.assertEqual(rows[oid]['stay']['next_notice']['state'], 'desactivado')
        self.assertNotIn('last_notice', rows[fresh]['stay']);self.assertTrue(rows[fresh]['stay']['deadline_at'])
        detail = self.request('/api/orders/' + str(oid), cookie=cookie)['body']['order']
        reminder = detail['stay_reminders'][0]
        # Sin verificación del seguimiento de correo no se muestra «Entregado» ni «Leído».
        self.assertEqual((reminder['result_label'], reminder['verified_label'], reminder['channel']), ('Fallido', '', 'correo'))
        self.assertEqual(detail['stay']['next_notice']['state'], 'desactivado')
        # Nada de esto cambia el estado de la orden.
        with app.connect() as c:
            self.assertEqual(c.execute('SELECT status FROM orders WHERE id=?', (oid,)).fetchone()[0], 'pendiente')


if __name__ == '__main__':
    unittest.main()
