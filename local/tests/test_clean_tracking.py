"""Smart Link Center 4.1 — dirección limpia /seguimiento (servidor HTTP real, base temporal, datos ficticios; nada se envía).

El enlace con token (QR, WhatsApp, correo, PDF) se canjea por una sesión protegida y el navegador queda exactamente en /seguimiento.
"""
import http.client
import unittest
from urllib.parse import urlencode

import app
import client_portal
import smart_links
from cre7_fixture import Fixture

BROWSER = {'Accept': 'text/html,application/xhtml+xml,*/*;q=0.8', 'Sec-Fetch-Mode': 'navigate'}


class CleanTrackingTests(Fixture, unittest.TestCase):
    def setUp(self):
        super().setUp()
        self.prepare()
        self.serve()
        self.jar = {}

    def http(self, method, path, form=None, headers=None):
        """Una petición sin seguir redirecciones; guarda las cookies como un navegador (por ruta)."""
        conn = http.client.HTTPConnection(self.url.split('//')[1], timeout=20)
        body = urlencode(form).encode() if form is not None else None
        sent = dict(BROWSER, **(headers or {}))
        cookies = '; '.join('%s=%s' % (name, value) for (name, where), value in self.jar.items()
                            if value and (path.split('?')[0] == where or path.split('?')[0].startswith(where.rstrip('/') + '/')))
        if cookies:
            sent['Cookie'] = cookies
        if body is not None:
            sent['Content-Type'] = 'application/x-www-form-urlencoded'
        conn.request(method, path, body=body, headers=sent)
        r = conn.getresponse()
        text = r.read().decode('utf-8', 'replace')
        for raw in r.headers.get_all('Set-Cookie') or []:
            parts = [p.strip() for p in raw.split(';')]
            name, _, value = parts[0].partition('=')
            attrs = {k.lower(): v for k, _, v in (p.partition('=') for p in parts[1:])}
            self.jar[(name, attrs.get('path', '/'))] = '' if attrs.get('max-age') == '0' else value
        conn.close()
        return r.status, r.headers, text, [c for c in (r.headers.get_all('Set-Cookie') or [])]

    def follow(self, method, path, form=None):
        status, headers, text, _ = self.http(method, path, form)
        hops = [path]
        while status in (301, 302, 303, 307, 308):
            path = headers['Location']
            hops.append(path)
            status, headers, text, _ = self.http('GET', path)
        return status, path, text, hops

    def test_token_links_end_on_clean_address(self):
        for link in ('/s/' + self.token, '/seguimiento/' + self.token, '/seguimiento-reparacion/' + self.token):
            self.jar = {}
            status, final, page, hops = self.follow('GET', link)
            self.assertEqual((status, final), (200, '/seguimiento'), link)
            self.assertNotIn(self.token, final)
            self.assertIn('Progreso del servicio', page)
            self.assertIn('data-state="/s/%s/estado"' % self.token, page, 'la actualización automática no depende de la dirección')
            self.assertIn('action="/seguimiento"', page, 'la verificación se pide sin salir de /seguimiento')

    def test_cookie_is_protected(self):
        _, _, _, cookies = self.http('GET', '/s/' + self.token)
        seg = [c for c in cookies if c.startswith(smart_links.CLEAN_COOKIE + '=')][0]
        for attr in ('HttpOnly', 'SameSite=Lax', 'Path=/seguimiento'):
            self.assertIn(attr, seg)

    def test_identity_verification_keeps_clean_address(self):
        self.follow('GET', '/s/' + self.token)
        status, _, form, _ = self.http('POST', '/seguimiento', {'accion': 'identidad'})
        self.assertEqual(status, 200)
        self.assertIn('name="last4"', form)
        self.assertNotIn('/s/' + self.token + '/cuenta"', form, 'el formulario no envía a la ruta con token')
        bad, _, text, _ = self.http('POST', '/seguimiento', {'accion': 'verificar', 'last4': '9999'})
        self.assertEqual(bad, 400)
        status, final, page, hops = self.follow('POST', '/seguimiento', {'accion': 'verificar', 'last4': '0017'})
        self.assertEqual((status, final), (200, '/seguimiento'))
        self.assertIn('data-cdi-refresh="/s/%s/cuenta/ficha"' % self.token, page, 'ficha verificada en la dirección limpia')
        self.assertIn('Salud de batería', page)
        # La ficha se actualiza con la misma sesión (copia de la cookie en la ruta del enlace).
        status, _, ficha, _ = self.http('GET', '/s/%s/cuenta/ficha' % self.token, headers={'Accept': '*/*', 'Sec-Fetch-Mode': 'cors'})
        self.assertEqual(status, 200)
        # Recargar sigue en /seguimiento y verificado.
        status, _, again, _ = self.http('GET', '/seguimiento')
        self.assertIn('data-cdi-refresh', again)

    def test_legacy_verified_link_redirects_to_clean(self):
        self.jar[(client_portal.COOKIE, '/s/%s/cuenta' % self.token)] = self.session
        status, final, page, hops = self.follow('GET', '/s/%s/cuenta/seguimiento' % self.token)
        self.assertEqual((status, final), (200, '/seguimiento'))
        self.assertIn('data-cdi-refresh', page)
        self.jar = {(client_portal.COOKIE, '/s/%s/cuenta' % self.token): self.session}
        status, final, page, _ = self.follow('GET', '/estado-de-cuenta/%s?ir=seguimiento' % self.token)
        self.assertEqual((status, final), (200, '/seguimiento'))

    def test_lookup_without_session(self):
        status, final, page, _ = self.follow('GET', '/seguimiento')
        self.assertEqual((status, final), (200, '/seguimiento'))
        self.assertIn('name="orden"', page)
        self.assertIn('og:title', page, 'Open Graph genérico en el HTML inicial')
        self.assertNotIn(self.token, page)
        code = self.c.execute("SELECT COALESCE(code,'OP-'||printf('%05d',id)) FROM orders WHERE id=?", (self.oid,)).fetchone()[0]
        for wrong in ({'orden': code, 'last4': '9999'}, {'orden': 'OP-99999', 'last4': '0017'}):
            status, _, text, _ = self.http('POST', '/seguimiento', dict(wrong, accion='consultar'))
            self.assertEqual(status, 400)
            self.assertIn('No encontramos una orden con esos datos', text, 'mismo mensaje genérico')
        status, final, page, _ = self.follow('POST', '/seguimiento', {'accion': 'consultar', 'orden': ' ' + code.lower() + ' ', 'last4': '0017'})
        self.assertEqual((status, final), (200, '/seguimiento'))
        self.assertIn('data-cdi-refresh', page, 'consulta con identidad comprobada abre la ficha verificada')

    def test_lookup_is_rate_limited(self):
        code = self.c.execute("SELECT COALESCE(code,'OP-'||printf('%05d',id)) FROM orders WHERE id=?", (self.oid,)).fetchone()[0]
        statuses = [self.http('POST', '/seguimiento', {'accion': 'consultar', 'orden': code, 'last4': '1111'})[0] for _ in range(8)]
        self.assertIn(429, statuses)
        self.assertEqual(self.http('POST', '/seguimiento', {'accion': 'consultar', 'orden': code, 'last4': '0017'})[0], 429, 'el límite no se salta con los dígitos correctos')

    def test_revoked_link_and_foreign_origin(self):
        self.follow('GET', '/s/' + self.token)
        self.c.execute("UPDATE order_tracking_links SET revoked_at='x' WHERE order_id=?", (self.oid,))
        self.c.commit()
        status, final, page, _ = self.follow('GET', '/seguimiento')
        self.assertEqual(status, 200)
        self.assertIn('name="orden"', page, 'enlace revocado: vuelve a la consulta, sin datos de la orden')
        self.assertNotIn('Progreso del servicio', page)
        self.assertEqual(self.http('POST', '/seguimiento', {'accion': 'consultar'}, headers={'Origin': 'https://ajeno.example.invalid'})[0], 403)
        self.assertEqual(self.http('POST', '/seguimiento', {'accion': 'consultar'}, headers={'Origin': 'null', 'Sec-Fetch-Site': 'cross-site'})[0], 403)
        # Con «no-referrer» el navegador envía Origin: null en el mismo sitio: debe aceptarse.
        self.assertNotEqual(self.http('POST', '/seguimiento', {'accion': 'consultar'}, headers={'Origin': 'null', 'Sec-Fetch-Site': 'same-origin'})[0], 403)

    def test_non_browser_requests_keep_legacy_behaviour(self):
        status, headers, page, _ = self.http('GET', '/s/' + self.token, headers={'Accept': '*/*', 'Sec-Fetch-Mode': ''})
        self.assertEqual(status, 200)
        self.assertIn('Progreso del servicio', page)
        self.assertEqual(self.http('GET', '/s/' + 'A' * 22)[0], 404, 'un enlace inexistente no abre sesión ni redirige')
        self.assertEqual(self.http('GET', '/s/%s/qr.svg' % self.token, headers={'Accept': 'image/*', 'Sec-Fetch-Mode': 'no-cors'})[0], 200)


if __name__ == '__main__':
    unittest.main()
