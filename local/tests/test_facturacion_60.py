"""Facturación Premium 6.0 · Enterprise Compact: botones de acciones por color, menú de acciones adicionales, estado sin cortes y
panel financiero. Base temporal y facturas ficticias en ambiente de PRUEBAS; no se emite, no se envía nada a AZUR, al SRI, por correo
ni por WhatsApp."""
import os
import re
import unittest

import app

try:
    from playwright.sync_api import sync_playwright, expect
except ImportError:  # pragma: no cover
    sync_playwright = None
import test_agenda_pro_30 as ap

STATES = ('autorizado', 'pendiente', 'enviado', 'rechazado', 'autorizado', 'autorizado', 'borrador', 'autorizado', 'pendiente', 'autorizado', 'autorizado', 'enviado')
METHODS = ('transferencia', 'tarjeta', 'efectivo')


def seed_invoices(n=12):
    """Facturas ficticias (ambiente de pruebas '1'): datos inventados, claves de acceso ficticias de 49 cifras."""
    ids = []
    with app.connect() as c:
        for i in range(n):
            status = STATES[i % len(STATES)]
            emitted = status != 'borrador'
            total = 1150 * (i + 3)
            iid = c.execute(
                "INSERT INTO invoices(source_kind,source_id,status,environment,buyer_id_type,buyer_id,buyer_name,buyer_email,buyer_phone,subtotal_cents,tax_cents,total_cents,"
                "establishment,emission_point,sequential,access_key,issue_date,authorized_at,created_at,updated_at) VALUES ('orden',?,?,'1','05',?,?,?,?,?,?,?,'001','001',?,?,?,?,?,?)",
                (900 + i, status, '17%08d' % (10000000 + i), 'Cliente Ficticio Número %d de Prueba' % (i + 1), 'cliente%d@example.invalid' % i, '0991234%03d' % i,
                 round(total / 1.15), total - round(total / 1.15), total, (i + 1) if emitted else None, ('%049d' % (i + 1)) if emitted else None,
                 '2026-12-%02d' % (10 + i) if emitted else '', '2026-12-%02dT10:00:00-05:00' % (10 + i) if status == 'autorizado' else '',
                 '2026-12-%02dT09:00:00-05:00' % (10 + i), '2026-12-%02dT09:00:00-05:00' % (10 + i))).lastrowid
            c.execute("INSERT INTO invoice_payments(invoice_id,method,sri_code,amount_cents) VALUES (?,?,?,?)", (iid, METHODS[i % 3], '20', total))
            ids.append(iid)
        c.commit()
    return ids


@unittest.skipUnless(sync_playwright, 'Playwright no está instalado')
class InvoiceListUiTests(ap.AgendaNextTests):
    test_next_appointment_countdown_and_highlight = test_states_in_progress_and_soon = test_empty_state_and_responsive = None
    SHOTS = os.getenv('FX_CAPTURE_DIR')

    def open_list(self, browser, base, width=1366, height=768):
        context = browser.new_context(viewport={'width': width, 'height': height}, accept_downloads=True)
        name, value = self.cookie.split('=', 1)
        context.add_cookies([{'name': name, 'value': value, 'url': base}])
        page = context.new_page()
        page.errors = []
        page.on('pageerror', lambda e: page.errors.append(str(e)))
        page.goto(base + '/#invoicing')
        # Espera a que el módulo termine de dibujarse antes de cambiar de sección (en equipos cargados tarda más).
        expect(page.locator('.fx-nav')).to_be_visible(timeout=30000)
        page.evaluate("()=>invoiceGo('facturas')")
        expect(page.locator('.fxb-table tbody tr').first).to_be_visible(timeout=30000)
        page.wait_for_timeout(600)
        return context, page

    def proforma_invoice(self):
        """Proforma ficticia convertida en factura (ambiente de pruebas) para el acceso «Ver la proforma»."""
        with app.connect() as c:
            pid = c.execute("INSERT INTO proformas(code,origin,client_name,issue_date,valid_until,status,tax_rate_bp,created_at,updated_at) "
                            "VALUES ('PF-FICT-0001','directa','Cliente Proforma Ficticio','2026-12-01','2026-12-31','convertida',1500,'2026-12-01T09:00:00-05:00','2026-12-01T09:00:00-05:00')").lastrowid
            iid = c.execute("INSERT INTO invoices(source_kind,source_id,status,environment,buyer_name,total_cents,establishment,emission_point,sequential,access_key,issue_date,created_at,updated_at) "
                            "VALUES ('proforma',?,'autorizado','1','Cliente Proforma Ficticio',2300,'001','001',99,?,'2026-12-24','2026-12-24T09:00:00-05:00','2026-12-24T09:00:00-05:00')",
                            (pid, '%049d' % 99)).lastrowid
            c.commit()
        return pid, iid

    def test_buttons_states_and_layout(self):
        seed_invoices()
        base = self.serve()
        with sync_playwright() as playwright:
            browser = playwright.chromium.launch()
            for w, h in ((1366, 768), (1920, 1080), (768, 1024), (390, 844), (320, 640)):
                with self.subTest(width=w):
                    context, page = self.open_list(browser, base, w, h)
                    geo = page.evaluate("""()=>{const rows=[...document.querySelectorAll('.fxb-table tbody tr')];
                        const btn=rows[0].querySelectorAll('.fx6-btn'),b=btn[0].getBoundingClientRect(),cs=getComputedStyle(btn[0]),ic=btn[0].querySelector('svg').getBoundingClientRect();
                        const chips=[...document.querySelectorAll('.fxb-table .inv-chip')].map(n=>({t:n.textContent,cut:n.scrollWidth>n.clientWidth+1,h:n.getBoundingClientRect().height}));
                        return {acts:[...btn].map(n=>n.dataset.act),size:[Math.round(b.width),Math.round(b.height)],radius:cs.borderRadius,icon:Math.round(ic.width),
                          colors:new Set([...btn].map(n=>getComputedStyle(n).color)).size,chips,over:document.documentElement.scrollWidth>innerWidth,
                          sticky:getComputedStyle(document.querySelector('.fxb-table thead th')).position,rowH:Math.round(rows[1].getBoundingClientRect().height)}}""")
                    self.assertEqual(geo['acts'], ['ver', 'imprimir', 'descargar', 'mas'])
                    self.assertEqual(geo['size'], [34, 34])
                    self.assertEqual(geo['radius'], '8px')
                    self.assertEqual(geo['icon'], 17)
                    self.assertEqual(geo['colors'], 4)                                   # un color por función
                    self.assertFalse(geo['over'], geo)
                    for chip in geo['chips']:
                        self.assertFalse(chip['cut'], chip)
                        self.assertLess(chip['h'], 30, chip)                             # una sola línea: «Autorizado» completo
                    if w >= 1366:
                        self.assertEqual(geo['sticky'], 'sticky')                       # encabezados fijos
                        self.assertLess(geo['rowH'], 70, geo)
                    if self.SHOTS:
                        page.locator('.fxb-card').scroll_into_view_if_needed()
                        page.screenshot(path=os.path.join(self.SHOTS, 'despues-%d.png' % w))
                    self.assertEqual(page.errors, [])
                    context.close()
            browser.close()

    def test_tooltips_menu_and_actions(self):
        ids = seed_invoices()
        pid, piid = self.proforma_invoice()
        base = self.serve()
        with sync_playwright() as playwright:
            browser = playwright.chromium.launch()
            context, page = self.open_list(browser, base)
            downloads = []
            page.on('download', lambda d: downloads.append(d.url))
            row = page.locator('.fxb-table tbody tr', has_text='001-001-000000099')
            # Descripción emergente con el cursor y con el teclado; Escape la cierra.
            row.locator('[data-act=ver]').hover()
            expect(page.locator('#fx6-tip')).to_have_text('Ver factura')
            row.locator('[data-act=imprimir]').hover()
            expect(page.locator('#fx6-tip')).to_have_text('Imprimir comprobante')
            row.locator('[data-act=descargar]').focus()
            page.keyboard.press('Shift+Tab'); page.keyboard.press('Tab')
            expect(page.locator('#fx6-tip')).to_have_text('Descargar RIDE y XML')
            page.keyboard.press('Escape')
            expect(page.locator('#fx6-tip')).to_have_count(0)
            # Descargar RIDE y XML: dos archivos del mismo comprobante.
            row.locator('[data-act=descargar]').click()
            page.wait_for_timeout(2500)
            self.assertEqual(sorted(u.rsplit('/', 1)[1] for u in downloads), ['comprobante.xml', 'ride.pdf'])
            self.assertTrue(all('/api/invoicing/%d/' % piid in u for u in downloads))
            # Más opciones: todas las acciones pedidas.
            row.locator('[data-act=mas]').click()
            menu = page.locator('.fxb-menu')
            for label in ('Enviar por WhatsApp', 'Enviar por correo electrónico', 'Descargar RIDE y XML', 'Copiar clave de acceso', 'Consultar autorización SRI',
                          'Ver la proforma PF-FICT-0001', 'Nota de crédito'):
                expect(menu.get_by_role('menuitem', name=re.compile(re.escape(label)))).to_have_count(1)
            menu.get_by_role('menuitem', name=re.compile('Ver la proforma')).click()
            expect(page).to_have_url(re.compile(r'#invoicing\?proforma=%d$' % pid), timeout=10000)
            detail = page.locator('dialog[open]', has_text='PF-FICT-0001')
            expect(detail).to_be_visible(timeout=10000)                            # se abre el detalle de la proforma vinculada
            page.keyboard.press('Escape')
            expect(page.locator('dialog[open]')).to_have_count(0, timeout=5000)
            # Nota de crédito: abre el formulario con su confirmación; se cierra sin emitir.
            page.evaluate("()=>invoiceGo('facturas')")
            row = page.locator('.fxb-table tbody tr', has_text='001-001-000000099')
            expect(row).to_be_visible(timeout=15000)
            row.locator('[data-act=mas]').click()
            page.locator('.fxb-menu').get_by_role('menuitem', name=re.compile('Nota de crédito')).click()
            dialog = page.locator('dialog[open]', has_text='Nota de crédito')
            expect(dialog).to_be_visible(timeout=10000)
            page.keyboard.press('Escape')
            # Borrador: las acciones que necesitan número o clave quedan deshabilitadas con el motivo.
            draft = page.locator('.fxb-table tbody tr', has_text='Borrador').first
            expect(draft.locator('[data-act=imprimir]')).to_be_disabled()
            expect(draft.locator('[data-act=descargar]')).to_be_disabled()
            draft.locator('[data-act=mas]').click()
            expect(page.locator('.fxb-menu').get_by_role('menuitem', name=re.compile('Nota de crédito'))).to_have_attribute('aria-disabled', 'true')
            page.keyboard.press('Escape')
            # Correo y WhatsApp piden confirmación; al cancelar no se envía ni se abre nada.
            page.evaluate("()=>{window.opened=0;window.open=()=>{window.opened++;}}")
            row = page.locator('.fxb-table tbody tr', has_text='001-001-000000012')
            for label in ('Enviar por correo electrónico', 'Enviar por WhatsApp'):
                row.locator('[data-act=mas]').click()
                page.locator('.fxb-menu').get_by_role('menuitem', name=re.compile(label)).click()
                confirm = page.locator('dialog[open]').last
                expect(confirm).to_be_visible(timeout=10000)
                page.keyboard.press('Escape')
                expect(page.locator('dialog[open]')).to_have_count(0, timeout=5000)
            self.assertEqual(page.evaluate('window.opened'), 0)
            with app.connect() as c:
                self.assertEqual(c.execute("SELECT COUNT(*) FROM invoice_events WHERE event LIKE '%envi%'").fetchone()[0], 0)
            self.assertEqual(page.errors, [])
            context.close()
            browser.close()

    def test_invoicing_stays_admin_only(self):
        seed_invoices(2)
        r = self.request('/api/invoicing', cookie=self.cookie)
        self.assertEqual(r['status'], 200)
        self.assertIn('source_id', r['body']['rows'][0])
        with app.connect() as c:
            c.execute("UPDATE users SET role='tecnico'"); c.commit()
        self.assertEqual(self.request('/api/invoicing', cookie=self.cookie)['status'], 403)
