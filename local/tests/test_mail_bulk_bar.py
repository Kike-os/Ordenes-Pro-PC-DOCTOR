"""Mail Pro · barra de selección sin superposición. Respuestas del servidor de correo SIMULADAS con datos ficticios (no se conecta a
ningún buzón ni se mueve o elimina ningún correo). Comprueba en todas las carpetas: contador completo, 8 px de separación, sin cortes ni
desplazamiento horizontal; en paneles estrechos solo iconos de 32 × 32 con descripción; confirmación antes de eliminar definitivamente."""
import json
import os
import re
import unittest
from http.server import ThreadingHTTPServer
from threading import Thread

try:
    from playwright.sync_api import sync_playwright, expect
except ImportError:
    sync_playwright = None

from unittest.mock import patch

import app
import test_app

FAKE_ENV = {'MAIL_IMAP_HOST': 'imap.example.invalid', 'MAIL_SMTP_HOST': 'smtp.example.invalid', 'MAIL_USERNAME': 'buzon@example.invalid', 'MAIL_PASSWORD': 'clave-ficticia'}

SHOTS = '/workspaces/respaldos-ordenes-pro/capturas/mail-seleccion'
FOLDERS = [{'id': 'INBOX', 'name': 'Bandeja de entrada', 'role': 'inbox', 'special': True}, {'id': 'INBOX.Sent', 'name': 'Enviados', 'role': 'sent', 'special': True},
           {'id': 'INBOX.Drafts', 'name': 'Borradores', 'role': 'drafts', 'special': True}, {'id': 'INBOX.Archive', 'name': 'Archivados', 'role': 'archive', 'special': True},
           {'id': 'INBOX.Junk', 'name': 'Spam', 'role': 'junk', 'special': True}, {'id': 'INBOX.Trash', 'name': 'Papelera', 'role': 'trash', 'special': True},
           {'id': 'INBOX.Proveedores', 'name': 'Proveedores', 'role': '', 'special': False}]
for f in FOLDERS:
    f.update(total=3, unread=1, uidnext=10, uidvalidity=7)


def rows(folder):
    return [{'uid': n, 'subject': 'Asunto ficticio %d' % n, 'from': [{'name': 'Cliente Ficticio %d' % n, 'address': 'cliente%d@example.invalid' % n}],
             'to': [{'name': 'PC-DOCTOR', 'address': 'taller@example.invalid'}], 'date': '2026-12-28T10:0%d:00-05:00' % n, 'seen': n != 1, 'flagged': False,
             'attachments': False, 'preview': 'Texto ficticio', 'size': 1200} for n in (1, 2, 3)]


@unittest.skipUnless(sync_playwright, 'Playwright no está instalado')
class MailBulkBarTests(unittest.TestCase):
    setUpClass = classmethod(test_app.SecurityTests.setUpClass.__func__)
    setUp, tearDown, request, login = test_app.SecurityTests.setUp, test_app.SecurityTests.tearDown, test_app.SecurityTests.request, test_app.SecurityTests.login

    def test_barra_de_seleccion_en_todas_las_carpetas_y_anchos(self):
        env = patch.dict(app.os.environ, FAKE_ENV);env.start();self.addCleanup(env.stop)
        cookie, _ = self.login()
        server = ThreadingHTTPServer(('127.0.0.1', 0), app.Handler)
        Thread(target=server.serve_forever, daemon=True).start()
        self.addCleanup(server.server_close);self.addCleanup(server.shutdown)
        base = 'http://127.0.0.1:%d' % server.server_port
        os.environ['APP_URL'] = base
        os.makedirs(SHOTS, exist_ok=True)
        calls = []

        def fake(route):
            url = route.request.url
            path = url.split('?')[0].split('/api/mail/')[1]
            if route.request.method != 'GET':
                calls.append(path)
            if path == 'overview':
                body = {'folders': FOLDERS, 'checked': '2026-12-28T10:00:00-05:00', 'quota': None}
            elif path == 'messages':
                folder = re.search(r'folder=([^&]+)', url)
                fid = __import__('urllib.parse').parse.unquote(folder[1]) if folder else 'INBOX'
                body = {'rows': rows(fid), 'total': 3, 'page': 1, 'pages': 1, 'uidvalidity': 7, 'folder': next(f for f in FOLDERS if f['id'] == fid)}
            else:
                body = {'rows': [], 'labels': [], 'ok': True}
            route.fulfill(status=200, content_type='application/json', body=json.dumps(body))

        with sync_playwright() as pw:
            br = pw.chromium.launch()
            ctx = br.new_context(viewport={'width': 1366, 'height': 768})
            name, value = cookie.split('=', 1)
            ctx.add_cookies([{'name': name, 'value': value.split(';')[0], 'url': base}])
            p = ctx.new_page();errors = []
            p.on('pageerror', lambda e: errors.append(str(e)))
            p.route('**/api/mail/**', fake)

            def check_bar(tag, compact):
                bar = p.locator('.mail-bulk');expect(bar).to_have_attribute('data-active', 'true')
                label = bar.locator('.mail-bulk-label');lb = label.bounding_box()
                self.assertRegex(label.inner_text().strip(), r'^\d+ seleccionados?$')
                self.assertLessEqual(label.evaluate('n=>n.scrollWidth-n.clientWidth'), 0, tag)
                buttons = bar.locator('.mail-bulk-actions > .mail-bulk-button:visible')
                boxes = [buttons.nth(i).bounding_box() for i in range(buttons.count())]
                self.assertTrue(boxes, tag)
                self.assertGreaterEqual(min(b['x'] for b in boxes) - (lb['x'] + lb['width']), 8 - 0.5, (tag, lb, boxes))   # nada sobre el contador
                for a, b in zip(boxes, boxes[1:]):
                    self.assertGreaterEqual(b['x'] - (a['x'] + a['width']), 8 - 0.5, tag)
                bb = bar.bounding_box();self.assertLessEqual(max(b['x'] + b['width'] for b in boxes), bb['x'] + bb['width'] + 0.5, tag)
                if compact:
                    for b in boxes:
                        self.assertEqual((round(b['width']), round(b['height'])), (32, 32), tag)
                for i in range(buttons.count()):
                    self.assertTrue(buttons.nth(i).get_attribute('title'), tag)
                self.assertLessEqual(p.evaluate('document.documentElement.scrollWidth-innerWidth'), 0, tag)

            p.goto(base + '/#mail?folder=INBOX.Trash')
            expect(p.locator('.mail-row').first).to_be_visible(timeout=20000)
            bar = p.locator('.mail-bulk')
            expect(bar).to_have_attribute('data-active', 'false');expect(bar.locator('.mail-bulk-actions')).to_be_hidden()   # sin selección: sin acciones
            # Papelera, 1366 × 768: «3 seleccionados», Restaurar y Eliminar definitivamente.
            p.locator('.mail-bulk .mail-check').check()
            check_bar('papelera-1366', False)
            acts = [x.strip() for x in bar.locator('.mail-bulk-actions > .mail-bulk-button:visible').evaluate_all('ns=>ns.map(n=>n.getAttribute("aria-label")||n.textContent)')]
            self.assertEqual(acts[:2], ['Restaurar', 'Eliminar definitivamente'])
            bar.screenshot(path=SHOTS + '/papelera-1366-barra.png');p.screenshot(path=SHOTS + '/papelera-1366.png')
            # Confirmación antes de eliminar definitivamente (se cancela: nada se elimina).
            bar.locator('[data-kind=danger]').click()
            dlg = p.locator('dialog[open]').last;expect(dlg).to_be_visible(timeout=5000)
            p.keyboard.press('Escape');p.wait_for_timeout(300)
            self.assertNotIn('batch', calls)
            # Paneles de 320, 360 y 400 px: el ancho real de la bandeja se fija con su divisor guardado.
            for w in (400, 360, 320):
                p.set_viewport_size({'width': w, 'height': 760});p.wait_for_timeout(400)
                if not p.locator('.mail-bulk .mail-check').is_checked():
                    p.locator('.mail-bulk .mail-check').check()
                p.locator('.mail-row .mail-check').nth(0).uncheck();p.locator('.mail-row .mail-check').nth(0).check()   # repinta con 3 seleccionados
                check_bar('papelera-%d' % w, True)
                bar.screenshot(path=SHOTS + '/papelera-%d-barra.png' % w)
                p.locator('.mail-row .mail-check').nth(1).uncheck();p.locator('.mail-row .mail-check').nth(2).uncheck()
                check_bar('papelera-%d-uno' % w, True);expect(bar.locator('.mail-bulk-label')).to_have_text('1 seleccionado')
                bar.screenshot(path=SHOTS + '/papelera-%d-uno.png' % w)
            # Más opciones: se abre dentro de la pantalla.
            more = bar.locator('.mail-bulk-more:visible')
            if more.count():
                more.click();menu = p.locator('.mail-bulk-menu:visible');expect(menu).to_be_visible();p.wait_for_timeout(450)
                mb = menu.bounding_box();self.assertGreaterEqual(mb['x'], 0);self.assertLessEqual(mb['x'] + mb['width'], 320 + 0.5)
                p.screenshot(path=SHOTS + '/papelera-320-menu.png');p.keyboard.press('Escape');p.mouse.click(5, 300)
            # Resto de carpetas, en 1366 y en 360.
            for fid in ('INBOX', 'INBOX.Sent', 'INBOX.Drafts', 'INBOX.Archive', 'INBOX.Junk', 'INBOX.Proveedores'):
                for w, compact in ((1366, False), (360, True)):
                    p.set_viewport_size({'width': w, 'height': 768});p.goto(base + '/#mail?folder=' + fid);p.reload()
                    expect(p.locator('.mail-row').first).to_be_visible(timeout=20000)
                    p.locator('.mail-bulk .mail-check').check()
                    check_bar('%s-%d' % (fid, w), compact)
                    if fid == 'INBOX':
                        p.locator('.mail-bulk').screenshot(path=SHOTS + '/entrada-%d-barra.png' % w)
            self.assertEqual([e for e in errors if 'favicon' not in e], [])
            self.assertNotIn('batch', calls)                                  # ninguna acción sobre correos


if __name__ == '__main__':
    unittest.main()
