"""Caja: reapertura autorizada (base temporal, datos ficticios). El cierre original no cambia; la caja continúa en una sesión vinculada."""
import unittest
from datetime import timedelta

import app
import cash_sessions
import test_cash_rules
import test_card_surcharge


class CashReopenTests(unittest.TestCase):
    locals().update(test_card_surcharge.helpers(test_cash_rules.CashRulesTests))

    def closed(self, reserved='20'):
        cookie, csrf, post, order = self.paid_order(1000, pay=False)
        reg = self.request('/api/caja/state', cookie=cookie)['body']['registers'][0]['id']
        counts = self.counts(cookie, {('billete', 2000): 2})
        sid = post('/api/caja/open', register_id=str(reg), shift='Tarde', counts=counts)['body']['session_id']
        r = post('/api/caja/close', session_id=str(sid), counts=counts, confirm='1', confirmed_name='Persona de prueba', reserved=reserved,
                 delivered_to='Administración (ficticio)')
        self.assertEqual(r['status'], 200, r['body'])
        return cookie, post, reg, sid

    def test_reabre_en_sesion_vinculada_sin_tocar_el_cierre(self):
        cookie, post, reg, sid = self.closed()
        with app.connect() as c:
            before = dict(c.execute('SELECT * FROM cash_session_closings WHERE session_id=?', (sid,)).fetchone())
        view = self.request('/api/caja/sessions/%d' % sid, cookie=cookie)['body']
        self.assertEqual(view['reopen_block'], '')
        reopen = lambda **kw: post('/api/caja/reopen', session_id=str(sid), **kw)
        self.assertEqual(reopen(reason='Faltó registrar un cobro (ficticio)')['status'], 400)            # sin confirmación
        self.assertEqual(reopen(reason='corto', confirm='1')['status'], 400)                               # motivo de 15+
        ok = reopen(reason='Faltó registrar un cobro (ficticio)', confirm='1', request_key='reapertura-caja-00001')
        self.assertEqual(ok['status'], 200, ok['body'])
        again = reopen(reason='Faltó registrar un cobro (ficticio)', confirm='1', request_key='reapertura-caja-00001')
        self.assertTrue(again['body'].get('repeated'))                                                     # doble clic
        new = ok['body']['session_id']
        with app.connect() as c:
            self.assertEqual(dict(c.execute('SELECT * FROM cash_session_closings WHERE session_id=?', (sid,)).fetchone()), before)  # intacto
            row = c.execute('SELECT status,opening_cents,fund_from_session_id,shift FROM cash_sessions WHERE id=?', (new,)).fetchone()
            self.assertEqual(tuple(row), ('abierta', 2000, sid, 'Tarde'))                                  # fondo reservado en el cajón
            self.assertEqual(c.execute('SELECT status FROM cash_sessions WHERE id=?', (sid,)).fetchone()[0], 'cerrada')
            with self.assertRaises(Exception):
                c.execute('DELETE FROM cash_session_reopenings')
        old = self.request('/api/caja/sessions/%d' % sid, cookie=cookie)['body']
        self.assertEqual(old['reopen']['reopened_to']['id'], new)
        self.assertEqual(self.request('/api/caja/sessions/%d' % new, cookie=cookie)['body']['reopen']['reopened_from']['id'], sid)
        # Una sola vez, y la nueva sesión se cierra normalmente.
        self.assertEqual(reopen(reason='Segunda reapertura no permitida (ficticio)', confirm='1')['status'], 409)
        self.assertEqual(post('/api/caja/close', session_id=str(new), counts=self.counts(cookie, {('billete', 2000): 1}), confirm='1',
                              confirmed_name='Persona de prueba', reserved='0', delivered_to='Administración (ficticio)')['status'], 200)

    def test_limites_permisos_y_antiguedad(self):
        cookie, post, reg, sid = self.closed(reserved='0')
        tcookie, tcsrf = self.tech()
        self.assertEqual(self.request('/api/caja/reopen', {'session_id': str(sid), 'reason': 'Intento de un técnico (ficticio)', 'confirm': '1'},
                                      cookie=tcookie, csrf=tcsrf)['status'], 403)
        # Un cierre de hace más de 48 horas no se reabre (se corrige con un ajuste posterior).
        with app.connect() as c:
            s = dict(c.execute('SELECT * FROM cash_sessions WHERE id=?', (sid,)).fetchone())
            self.assertIn('48 horas', cash_sessions.reopen_check(c, s, app.reception_now() + timedelta(hours=49)))
        # Si después se abrió otra caja, ya no es el último cierre.
        other = post('/api/caja/open', register_id=str(reg), shift='Noche', counts='[]')
        self.assertEqual(other['status'], 200, other['body'])
        r = post('/api/caja/reopen', session_id=str(sid), reason='Ya no es el último cierre (ficticio)', confirm='1')
        self.assertEqual(r['status'], 409)
        self.assertIn('último cierre', r['body']['error'])


if __name__ == '__main__':
    unittest.main()
