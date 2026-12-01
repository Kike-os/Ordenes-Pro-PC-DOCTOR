"""Smart Payment Delivery 4.0: ventana del presupuesto y portal del cliente en Chromium. Datos ficticios, sin envíos."""
from http.server import ThreadingHTTPServer
import os
from pathlib import Path
from threading import Thread
import unittest
import unittest.mock

import app
import payment_delivery as pd
import quotes
import test_payment_delivery as base

try:
    from playwright.sync_api import sync_playwright, expect
except ImportError:
    sync_playwright = None
SHOTS = os.getenv('PAY4_SHOTS', '')


@unittest.skipUnless(sync_playwright, 'Playwright no está instalado')
class PaymentDeliveryUiTests(base.Base):
    def shot(self, page, name):
        if SHOTS and page.locator('.pay4').count():
            Path(SHOTS).mkdir(parents=True, exist_ok=True)
            page.locator('.pay4').evaluate("n=>{const b=[...document.querySelectorAll('dialog[open] *')].find(x=>x.contains(n)&&x.scrollHeight>x.clientHeight+40&&/auto|scroll/.test(getComputedStyle(x).overflowY));if(b)b.scrollTop+=n.getBoundingClientRect().top-b.getBoundingClientRect().top-90;}")
            page.wait_for_timeout(700)
            page.screenshot(path=str(Path(SHOTS) / (name + '.png')))
        elif SHOTS:
            Path(SHOTS).mkdir(parents=True, exist_ok=True)
            page.screenshot(path=str(Path(SHOTS) / (name + '.png')), full_page=True)

    def fits(self, page, selector, name):
        self.assertLessEqual(page.evaluate("s=>{const n=document.querySelector(s);return n.scrollWidth-n.clientWidth}", selector), 1, name + ': desborda')

    def setUp(self):
        super().setUp()
        self.prepare(('100,00', '50,00'))
        self.c.commit()
        self.pid = base.PaymentDeliveryTests.proforma(self) if 'proforma' in self._testMethodName else 0
        server = ThreadingHTTPServer(('127.0.0.1', 0), app.Handler)
        Thread(target=server.serve_forever, daemon=True).start()
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)
        self.url = 'http://127.0.0.1:%d' % server.server_port
        env = unittest.mock.patch.dict(os.environ, {'APP_URL': self.url})
        env.start()
        self.addCleanup(env.stop)

    def test_staff_defines_terms_and_confirms_a_proof(self):
        with sync_playwright() as playwright:
            browser = playwright.chromium.launch()
            context = browser.new_context(viewport={'width': 1280, 'height': 900})
            name, value = self.cookie.split('=', 1)
            context.add_cookies([{'name': name, 'value': value, 'url': self.url}])
            page = context.new_page()
            errors = []
            page.on('pageerror', lambda e: errors.append(str(e)))
            page.goto(self.url + '/')
            page.wait_for_function("()=>{try{return admin()}catch{return false}}")
            opened = "async([oid,qid])=>{document.querySelectorAll('dialog[open]').forEach(d=>d.close());const order=await api('/api/orders/'+oid);openQuoteEditor(order.order||order,qid);}"
            page.evaluate(opened, [self.oid, self.qid])
            block = page.locator('.pay4')
            expect(block.locator('.pay4-account')).to_have_count(3, timeout=15000)
            block.get_by_label('Modalidad').select_option('porcentaje')
            block.get_by_label('Porcentaje (1 a 99)').fill('50')
            block.locator('[name=pay4-account]').first.check()
            block.get_by_role('button', name='Guardar condiciones').click()
            expect(block.locator('.pay4-status')).to_have_text('Condiciones guardadas.')
            expect(block.locator('.pay4-facts')).to_contain_text('$75,00')
            block.get_by_text('Vista previa del mensaje al cliente').click()
            expect(block.locator('.pay4-letter')).to_contain_text('departamento administrativo verificará')
            self.shot(page, 'personal-1280')
            for width in (820, 390, 320):
                page.set_viewport_size({'width': width, 'height': 900})
                self.shot(page, 'personal-%d' % width)
                self.fits(page, '.pay4', str(width) + str(page.evaluate("()=>{const p=document.querySelector('.pay4'),r=p.getBoundingClientRect().right;return [...p.querySelectorAll('*')].filter(n=>n.getBoundingClientRect().right>r).map(n=>n.tagName+'.'+n.className+':'+Math.round(n.getBoundingClientRect().width)).slice(0,6)}")))
            page.set_viewport_size({'width': 1280, 'height': 900})
            heights = page.eval_on_selector_all('.pay4 .pay4-btn', 'n=>n.map(x=>x.getBoundingClientRect().height)')
            self.assertTrue(heights and all(34 <= h <= 38 for h in heights), heights)
            self.assertEqual(set(page.eval_on_selector_all('.pay4-field select,.pay4-field:not([hidden]) input', 'n=>n.map(x=>x.getBoundingClientRect().height)')), {38}, 'selectores de 38 px')
            chosen = pd.accounts(self.c, 'presupuesto', self.qid)[0]['id']
            self.approve()
            pid, _ = self.proof(amount='75,00', account=str(chosen))
            self.c.commit()
            page.evaluate(opened, [self.oid, self.qid])
            expect(block).to_contain_text('espera la confirmación')
            block.get_by_role('button', name='Confirmar pago').click()
            page.locator('dialog.confirm-mac-text').get_by_role('button', name='Confirmar pago').click()
            expect(block.locator('.pay4-head .pay4-pill')).to_have_text('Anticipo confirmado')
            self.shot(page, 'personal-confirmado')
            self.assertEqual(self.c.execute('SELECT COUNT(*) FROM order_payments WHERE order_id=?', (self.oid,)).fetchone()[0], 1)
            self.assertEqual(errors, [])
            browser.close()

    def test_proforma_accounts_and_adi_panel(self):
        pid = self.pid
        self.terms(percent='50')
        self.approve()
        self.proof()
        self.c.commit()
        with sync_playwright() as playwright:
            browser = playwright.chromium.launch()
            context = browser.new_context(viewport={'width': 1280, 'height': 900})
            name, value = self.cookie.split('=', 1)
            context.add_cookies([{'name': name, 'value': value, 'url': self.url}])
            page = context.new_page()
            errors = []
            page.on('pageerror', lambda e: errors.append(str(e)))
            page.goto(self.url + '/')
            page.wait_for_function("()=>{try{return admin()}catch{return false}}")
            page.evaluate("id=>{proformaDetail(id)}", pid)
            page.wait_for_timeout(3000)
            self.shot(page, 'proforma-detalle')
            page.get_by_role('button', name='Proforma y cobros').click()
            page.get_by_role('button', name='Cuentas para pagar').click()
            dialog = page.locator('.pay4-dialog')
            expect(dialog.locator('.pay4-account')).to_have_count(3)
            dialog.locator('[name=pay4-account]').nth(1).check()
            self.shot(page, 'proforma-1280')
            for width in (390, 320):
                page.set_viewport_size({'width': width, 'height': 900})
                self.fits(page, '.pay4-dialog .pay4', 'proforma %d' % width)
            self.shot(page, 'proforma-320')
            dialog.get_by_role('button', name='Guardar cuentas').click()
            expect(dialog).to_have_count(0)
            page.evaluate("()=>document.querySelectorAll('dialog[open]').forEach(d=>d.close())")
            page.set_viewport_size({'width': 1280, 'height': 900})
            page.evaluate("()=>{const m=document.createElement('div');m.id='pay4-prueba';document.getElementById('module-content').replaceChildren(m);document.getElementById('module-content').closest('section,main')?.removeAttribute('hidden');m.append(payIntelligence());}")
            panel = page.locator('#pay4-prueba .pay4-adi')
            expect(panel.locator('.pay4-facts')).to_contain_text('Comprobantes por verificar', timeout=10000)
            expect(panel.locator('.pay4-log')).to_contain_text('CP-000001')
            self.assertEqual(errors, [])
            browser.close()

    def test_client_sees_accounts_after_identity_and_uploads_the_proof(self):
        self.terms(percent='50')
        self.approve()
        self.c.commit()
        last4 = str(app.order_document(self.c, self.oid)['identification'])[-4:]
        with sync_playwright() as playwright:
            browser = playwright.chromium.launch()
            page = browser.new_context(viewport={'width': 390, 'height': 844}).new_page()
            errors = []
            page.on('pageerror', lambda e: errors.append(str(e)))
            page.goto(self.url + '/presupuesto/' + self.token)
            self.shot(page, 'portal-resultado')
            page.get_by_role('link', name='Ver cuentas y adjuntar comprobante').click()
            self.assertNotIn('2200000000', page.content(), 'sin identidad no hay cuentas')
            page.locator('.public-identity-panel input:visible').first.click()
            page.keyboard.type(last4)
            page.locator('.qp-id-form button[type=submit]').click()
            if page.locator('.qp-bank').count() == 0:
                page.locator('form button[type=submit]').last.click()
            expect(page.locator('.qp-bank')).to_have_count(2)
            expect(page.locator('.qp-bank [data-copy-bank]').first).to_be_visible()
            for width in (1280, 820, 390, 320):
                page.set_viewport_size({'width': width, 'height': 900})
                self.fits(page, 'html', 'portal %d' % width)
                self.shot(page, 'portal-%d' % width)
            page.locator('#p-date').fill(self.now.date().isoformat())
            page.locator('#p-ref').fill('REF-UI-1')
            page.locator('#p-file').set_input_files({'name': 'recibo.png', 'mimeType': 'image/png', 'buffer': base.PNG})
            page.get_by_role('button', name='Enviar comprobante').click()
            expect(page.locator('.qp-notice')).to_contain_text('Comprobante recibido')
            expect(page.locator('.qp-pay-state')).to_have_text('Comprobante recibido')
            self.shot(page, 'portal-recibido')
            self.assertEqual(self.c.execute('SELECT COUNT(*) FROM order_payments WHERE order_id=?', (self.oid,)).fetchone()[0], 0, 'recibir no acredita')
            self.assertEqual(errors, [])
            browser.close()




if __name__ == '__main__':
    unittest.main()
