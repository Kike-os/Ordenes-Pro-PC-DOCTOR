"""Entrar al Directo: turnos públicos validados en el servidor, enlace de la videollamada solo para la persona aceptada, una sola persona a la
vez, panel solo para administración y borrado a los 30 días. Base temporal y datos ficticios."""
import json
import unittest
from datetime import timedelta

import test_app
import test_whatsapp_business as wab
import app
import live_guests

LINK = 'https://vmix.at/ficticio'


class LiveGuestsTests(unittest.TestCase):
    setUpClass = classmethod(test_app.SecurityTests.setUpClass.__func__)
    setUp = test_app.SecurityTests.setUp
    tearDown = test_app.SecurityTests.tearDown
    request = test_app.SecurityTests.request
    login = test_app.SecurityTests.login
    _w = vars(wab.WhatsAppBusinessTests)
    session, technician = _w['session'], _w['technician']

    def form(self, key='a', **extra):
        return dict({'name': 'Persona Ficticia ' + key, 'city': 'Otavalo', 'issue': 'Laptop de prueba no enciende', 'adult': True, 'consent': True,
                     'request_key': key * 24, 'token': key * 43}, **extra)

    def turn(self, key):
        with app.connect() as c:
            return live_guests.view(c, key * 43, app.reception_now())

    def opened(self):
        cookie, csrf, post = self.session()
        self.assertEqual(post('/api/live-guests', action='link', link=LINK)['status'], 200)
        self.assertEqual(post('/api/live-guests', action='open')['status'], 200)
        return cookie, csrf, post

    def join(self, key, **extra):
        return self.request('/api/public/live/join', self.form(key, **extra))

    def test_closed_by_default_and_needs_link_to_open(self):
        self.assertEqual(self.request('/api/public/live')['body'], {'open': False})
        self.assertEqual(self.join('a')['status'], 409)
        _, _, post = self.session()
        self.assertEqual(post('/api/live-guests', action='open')['status'], 409)
        for bad in ('http://vmix.at/x', 'https://vmix.at', 'https://vmix.at.malo.example/x', 'https://u:p@vmix.at/x', 'javascript:alert(1)', 'https://vmix.at:8443/x', 'https://vmix.at/"x', ''):
            self.assertEqual(post('/api/live-guests', action='link', link=bad)['status'], 400, bad)

    def test_link_only_for_the_accepted_person(self):
        cookie, _, post = self.opened()
        self.assertEqual(self.request('/api/public/live')['body'], {'open': True})
        first, second = self.join('a'), self.join('b')
        self.assertEqual((first['status'], first['body']['ahead'], second['body']['ahead']), (201, 0, 1))
        self.assertNotIn(LINK, json.dumps([first['body'], second['body']]))
        panel = self.request('/api/live-guests', cookie=cookie)['body']
        one, two = [r['id'] for r in panel['waiting']]
        self.assertEqual(post('/api/live-guests', action='accept', id=str(one))['body']['current']['id'], one)
        self.assertEqual(self.turn('a')['link'], LINK)
        self.assertNotIn('link', self.turn('b'))
        self.assertEqual(post('/api/live-guests', action='accept', id=str(two))['status'], 409)  # una persona a la vez
        self.assertEqual(post('/api/live-guests', action='finish', id=str(one))['status'], 200)
        self.assertEqual(self.turn('a'), {'status': 'atendido', 'name': 'Persona Ficticia a'})
        self.assertEqual(post('/api/live-guests', action='accept', id=str(two))['status'], 200)
        self.assertEqual(self.request('/api/public/live/leave', {'token': 'b' * 43})['status'], 200)
        self.assertNotIn('link', self.turn('b'))

    def test_validation_duplicates_and_private_token(self):
        self.opened()
        bad = self.join('a', name='', city='', issue='no', adult=False, consent=False)
        self.assertEqual((bad['status'], set(bad['body']['fields'])), (400, {'name', 'city', 'issue', 'adult', 'consent'}))
        self.assertEqual(self.join('a', name='<b>Ana</b>')['body']['name'], 'b Ana /b')
        self.assertEqual(self.join('a')['body']['ahead'], 0)  # reenvío: no duplica
        self.assertEqual(self.join('a', token='z' * 43)['status'], 400)
        with app.connect() as c:
            row = c.execute('SELECT COUNT(*) n,MIN(token_hash) t FROM live_guests').fetchone()
        self.assertEqual(row['n'], 1)
        self.assertNotIn('a' * 20, row['t'])
        self.assertEqual(self.request('/api/public/live/turn')['status'], 404)
        self.assertEqual(self.request('/api/public/live/leave', {'token': 'x' * 43})['status'], 404)

    def test_join_rate_limit(self):
        self.opened()
        codes = [self.join(k)['status'] for k in 'abcdefghi']
        self.assertEqual(codes, [201] * 8 + [429])

    def test_panel_is_admin_only_with_csrf(self):
        cookie, _, _ = self.opened()
        self.join('a')
        self.assertEqual(self.request('/api/live-guests')['status'], 401)
        self.assertEqual(self.request('/api/live-guests', {'action': 'close'}, cookie=cookie)['status'], 403)
        tech, tech_cookie = self.technician()
        self.assertEqual(self.request('/api/live-guests', cookie=tech_cookie)['status'], 403)
        self.assertEqual(tech('/api/live-guests', action='close')['status'], 403)
        for path in ('/directo', '/directo/control'):
            page = self.request(path)
            self.assertEqual(page['status'], 200)
            self.assertNotIn(LINK, page['body'])
            self.assertNotIn('{{', page['body'])

    def test_close_empties_the_list_and_old_turns_are_deleted(self):
        _, _, post = self.opened()
        self.join('a')
        self.assertEqual(post('/api/live-guests', action='close')['body']['waiting'], [])
        self.assertEqual(self.turn('a')['status'], 'descartado')
        with app.connect() as c:
            live_guests.purge(c, app.reception_now() + timedelta(days=29))
            self.assertEqual(c.execute('SELECT COUNT(*) FROM live_guests').fetchone()[0], 1)
            live_guests.purge(c, app.reception_now() + timedelta(days=31))
            self.assertEqual(c.execute('SELECT COUNT(*) FROM live_guests').fetchone()[0], 0)

    def test_without_the_table_nothing_breaks(self):
        cookie, _, post = self.session()
        with app.connect() as c:
            c.execute('DROP TABLE live_guests')
            c.commit()
        self.assertEqual(self.request('/api/public/live')['body'], {'open': False})
        self.assertEqual(self.join('a')['status'], 409)
        self.assertFalse(self.request('/api/live-guests', cookie=cookie)['body']['installed'])
        self.assertEqual(post('/api/live-guests', action='open')['status'], 409)


if __name__ == '__main__':
    unittest.main()
