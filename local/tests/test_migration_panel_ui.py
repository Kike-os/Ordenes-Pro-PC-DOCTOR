"""Panel de migraciones (ADI Database Guardian 5.0) en el navegador: el botón principal hace lo que corresponde y explica por escrito cuando
no puede (v1.24.1). Evita regresiones como la de v1.24.0, donde «Ejecutar ahora» quedaba desactivado sin motivo visible con una migración
que solo se aplicaba desde «Aprobar…». Chromium, base temporal y datos ficticios."""
from http.server import ThreadingHTTPServer
import os
from threading import Thread
import unittest

import app
import test_app
import test_db_migrations

try:
    from playwright.sync_api import sync_playwright
except ImportError:
    sync_playwright = None

GUARDS = ('invoice_payments_no_delete', 'invoice_payments_fixed', 'invoice_sequences_no_delete', 'invoice_sequences_no_back', 'credit_note_items_no_delete',
          'payment_commitments_no_delete')


@unittest.skipUnless(sync_playwright, 'Playwright no está instalado')
class MigrationPanelUiTests(unittest.TestCase):
    setUpClass = classmethod(test_app.SecurityTests.setUpClass.__func__)
    setUp, tearDown, request, login = test_app.SecurityTests.setUp, test_app.SecurityTests.tearDown, test_app.SecurityTests.request, test_app.SecurityTests.login
    verified_backup = test_db_migrations.DbMigrationsTests.verified_backup

    def test_aprobar_desde_el_boton_principal_y_motivo_visible(self):
        cookie, _ = self.login()
        with app.connect() as c:  # la 145 pendiente, como en producción tras publicar v1.24.0
            for name in GUARDS:
                c.execute('DROP TRIGGER IF EXISTS ' + name)
            c.execute("DELETE FROM migrations WHERE name='145_financial_delete_guards.sql'")
            c.commit()
        self.verified_backup()
        server = ThreadingHTTPServer(('127.0.0.1', 0), app.Handler)
        Thread(target=server.serve_forever, daemon=True).start()
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)
        base = 'http://127.0.0.1:%d' % server.server_port
        os.environ['APP_URL'] = base
        browser = self.enterContext(sync_playwright()).chromium.launch()
        self.addCleanup(browser.close)
        for width in (1440, 390):
            context = browser.new_context(viewport={'width': width, 'height': 900})
            self.addCleanup(context.close)
            name, value = cookie.split('=', 1)
            context.add_cookies([{'name': name, 'value': value, 'url': base}])
            page = context.new_page()
            errors = []
            page.on('pageerror', lambda e: errors.append(str(e)))
            page.goto(base + '/#system')
            page.wait_for_selector('.dg5-actions', timeout=30000)
            main = page.locator('.dg5-actions button').first
            if width == 1440:
                self.assertEqual(main.text_content().strip(), 'Aprobar y aplicar 145…')
                self.assertFalse(main.is_disabled())
                main.click()
                page.wait_for_selector('dialog[open] input', timeout=5000)
                page.locator('dialog[open] input').last.fill(' «aplicar 145» ')  # texto pegado con comillas y espacios
                page.locator('dialog[open] button.primary').last.click()
                page.wait_for_function("()=>document.querySelector('.dg5-runs>li .dg5-chip')?.textContent==='Correcta'", timeout=30000)
            main = page.locator('.dg5-actions button').first
            # v1.24.2: sin pendientes, el botón sigue activo («Comprobar ahora») y responde con el resultado.
            self.assertEqual(main.text_content().strip(), 'Comprobar ahora')
            self.assertFalse(main.is_disabled())
            self.assertEqual(page.locator('.dg5-why').text_content(), 'No hay migraciones pendientes: todo está aplicado.')
            main.click()
            page.wait_for_function("()=>[...document.querySelectorAll('.toast,[role=status],[role=alert]')].some(t=>t.textContent.includes('Todo al día'))", timeout=10000)
            self.assertEqual(page.evaluate('()=>document.documentElement.scrollWidth-innerWidth'), 0)
            self.assertEqual(errors, [])
        with app.connect() as c:
            self.assertTrue(c.execute("SELECT 1 FROM migrations WHERE name='145_financial_delete_guards.sql'").fetchone())


if __name__ == '__main__':
    unittest.main()
