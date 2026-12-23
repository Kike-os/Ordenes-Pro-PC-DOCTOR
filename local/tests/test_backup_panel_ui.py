"""Respaldos: el panel se actualiza solo al terminar y no revive un paso ya concluido. Chromium, datos ficticios; sin Google Drive."""
from datetime import timedelta
from http.server import ThreadingHTTPServer
from threading import Thread
import unittest

import app
import backups as bk
import test_app

try:
    from playwright.sync_api import sync_playwright, expect
except ImportError:
    sync_playwright = None


@unittest.skipUnless(sync_playwright, 'Playwright no está instalado')
class BackupPanelTests(unittest.TestCase):
    setUpClass = classmethod(test_app.SecurityTests.setUpClass.__func__)
    setUp, tearDown = test_app.SecurityTests.setUp, test_app.SecurityTests.tearDown
    request, login = test_app.SecurityTests.request, test_app.SecurityTests.login

    def test_panel_finishes_by_itself(self):
        cookie, _ = self.login()
        with app.connect() as c:
            run = dict(bk.new_run('respaldo', 'manual', 'gdrive'), runner='servidor', stage='subida', stage_label='Subida a Google Drive')
            self.assertTrue(bk.acquire_lock(c, run['id']))
            bk.save_run(c, run)
        server = ThreadingHTTPServer(('127.0.0.1', 0), app.Handler)
        Thread(target=server.serve_forever, daemon=True).start()
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)
        base = f'http://127.0.0.1:{server.server_port}'
        with sync_playwright() as playwright:
            browser = playwright.chromium.launch()
            context = browser.new_context(viewport={'width': 1280, 'height': 900})
            name, value = cookie.split('=', 1)
            context.add_cookies([{'name': name, 'value': value, 'url': base}])
            page = context.new_page()
            page.goto(base + '/')
            page.wait_for_function("typeof renderBackupSettings==='function'")
            page.evaluate("()=>{const p=document.createElement('div');p.id='respaldos-prueba';document.body.append(p);renderBackupSettings(p);}")
            panel = page.locator('#respaldos-prueba')
            expect(panel.locator('.bk-progress')).to_be_visible()
            expect(panel.locator('.bk-progress')).to_contain_text('Subida a Google Drive')
            expect(panel.locator('.bk-health')).to_contain_text('Respaldo en curso')
            with app.connect() as c:
                run.update(status='correcto', verified=True, complete=True, full=True, stage='', finished_at=bk.stamp(), file='ficticio.enc', bytes=1000)
                bk.save_run(c, run)
                bk.release_lock(c, run['id'])
            expect(panel.locator('.bk-progress')).to_be_hidden(timeout=9000)
            expect(panel.locator('.bk-health')).not_to_contain_text('Respaldo en curso')
            expect(panel.locator('.bk-stages li', has_text='Integridad verificada')).to_have_attribute('data-state', 'ok')
            with self.subTest('interrumpido'):
                with app.connect() as c:
                    dead = dict(bk.new_run('respaldo', 'manual', 'gdrive'), runner='servidor', stage='subida', started_at=bk.stamp(bk.now() - timedelta(minutes=20)))
                    bk.acquire_lock(c, dead['id'])
                    bk.save_run(c, dead)
                panel.get_by_role('button', name='Actualizar el estado de los respaldos').click()
                expect(panel.locator('.bk-issues')).to_contain_text('Falló el último intento')
                expect(panel.locator('.bk-progress')).to_be_hidden()
            with self.subTest('atrasado'):
                with app.connect() as c:
                    bk.set_state(c, 'backup_runs', [])
                    old = dict(run, finished_at=bk.stamp(bk.now() - timedelta(hours=60)), started_at=bk.stamp(bk.now() - timedelta(hours=60, minutes=2)), requested_at=bk.stamp(bk.now() - timedelta(hours=60)))
                    c.execute("DELETE FROM system_state WHERE key='backup_lock'")
                    bk.save_run(c, old)
                panel.get_by_role('button', name='Actualizar el estado de los respaldos').click()
                expect(panel.locator('.bk-issues')).to_contain_text('Google Drive tiene 60 horas')
                expect(panel.locator('.bk-health')).not_to_contain_text('Protegido')
            browser.close()


if __name__ == '__main__':
    unittest.main()
