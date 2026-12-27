"""Panel Financiero Premium 5.0 · Enterprise Compact. Base temporal y datos FICTICIOS: no se emite, no se cobra, no se contacta a AZUR ni al SRI.
Servidor: exportación PDF/Excel del panel (solo administración, sin modificar facturas ni secuenciales).
Navegador: pestañas Resumen/Facturación/Anticipos/Caja, período, actualización automática, indicadores que abren sus movimientos, accesos
directos, alertas (rechazadas, pendientes, AZUR), gráfico con detalle al pasar el cursor y anchos 1920/1366/1024/768/390/320 sin desbordamiento."""
from http.server import ThreadingHTTPServer
from threading import Thread
import os
import unittest

import app
import test_app
import test_financial_dashboard as tfd

try:
    from playwright.sync_api import sync_playwright, expect
except ImportError:
    sync_playwright = None

SHOTS = '/workspaces/respaldos-ordenes-pro/capturas/finanzas-50'


class Base(unittest.TestCase):
    setUpClass = classmethod(test_app.SecurityTests.setUpClass.__func__)
    setUp, tearDown, request, login = test_app.SecurityTests.setUp, test_app.SecurityTests.tearDown, test_app.SecurityTests.request, test_app.SecurityTests.login
    seed = tfd.FinancialDashboardTests.seed

    def snapshot(self):
        with app.connect() as c:
            return (c.execute('SELECT COUNT(*),SUM(total_cents),GROUP_CONCAT(status) FROM invoices').fetchone()[:],
                    c.execute('SELECT COUNT(*) FROM invoice_sequences').fetchone()[0], c.execute('SELECT COUNT(*),SUM(amount_cents) FROM advances').fetchone()[:])


class ExportTests(Base):
    def test_export_pdf_excel_solo_lectura_y_solo_administracion(self):
        cookie, _ = self.login();self.seed()
        before = self.snapshot()
        import urllib.request
        for fmt, ctype in (('xlsx', 'spreadsheetml'), ('pdf', 'application/pdf')):
            r = self.raw('/api/invoicing/financial.%s?period=mes' % fmt, cookie)
            self.assertEqual(r[0], 200, fmt);self.assertIn(ctype, r[1]);self.assertGreater(len(r[2]), 800)
            self.assertTrue(r[2].startswith(b'%PDF') if fmt == 'pdf' else r[2].startswith(b'PK'))
        self.assertEqual(self.snapshot(), before)                 # no toca facturas, secuenciales ni anticipos
        with app.connect() as c:
            self.assertEqual(c.execute("SELECT COUNT(*) FROM audit WHERE action LIKE 'financial_panel_%'").fetchone()[0], 2)
            c.execute("UPDATE users SET role='tecnico' WHERE id=?", (self.uid,));c.commit()
        self.assertEqual(self.raw('/api/invoicing/financial.pdf', cookie)[0], 403)

    def test_filas_separan_periodo_acumulado_y_anticipos(self):
        import financial_dashboard as fd
        cookie, _ = self.login();self.seed()
        with app.connect() as c:
            d = fd.dashboard(c, app.reception_now(), 'mes')
        title, columns, rows, widths = fd.export_table(d)
        self.assertEqual(len(columns), len(widths))
        by = {r[2]: r for r in rows}
        self.assertEqual(by['Ventas brutas'][0], 'Período');self.assertEqual(by['Ventas brutas'][3], 35.0)
        self.assertEqual(by['Anticipos recibidos'][3], 40.0);self.assertEqual(by['Anticipos disponibles'][0], 'Acumulado')
        self.assertEqual(by['Cuentas por pagar'][3], 'No disponible')   # no se inventa un cero
        self.assertNotIn('Ventas + anticipos', by)                       # nunca se suman

    def raw(self, path, cookie):
        import http.client
        server = __import__('http.server').server.ThreadingHTTPServer(('127.0.0.1', 0), app.Handler)
        Thread(target=server.serve_forever, daemon=True).start()
        try:
            conn = http.client.HTTPConnection('127.0.0.1', server.server_port, timeout=30)
            conn.request('GET', path, headers={'Cookie': cookie});res = conn.getresponse()
            return res.status, res.getheader('Content-Type') or '', res.read()
        finally:
            server.shutdown();server.server_close()


@unittest.skipUnless(sync_playwright, 'Playwright no está instalado')
class Capture(Base):
    def serve(self):
        server = ThreadingHTTPServer(('127.0.0.1', 0), app.Handler)
        Thread(target=server.serve_forever, daemon=True).start()
        self.addCleanup(server.server_close);self.addCleanup(server.shutdown)
        base = 'http://127.0.0.1:%s' % server.server_port
        os.environ['APP_URL'] = base
        return base

    def page(self, browser, base, cookie, w=1366, h=768):
        ctx = browser.new_context(viewport={'width': w, 'height': h}, reduced_motion='reduce')
        name, value = cookie.split('=', 1)
        ctx.add_cookies([{'name': name, 'value': value, 'url': base}])
        p = ctx.new_page();errors = []
        p.on('pageerror', lambda e: errors.append(str(e)))
        p.goto(base + '/#invoicing?tab=panel')
        return ctx, p, errors

    @unittest.skipUnless(os.getenv('FIN50_BEFORE'), 'solo para la captura «antes»')
    def test_before(self):
        cookie, _ = self.login();self.seed();base = self.serve()
        with sync_playwright() as pw:
            br = pw.chromium.launch();ctx, p, e = self.page(br, base, cookie)
            p.wait_for_timeout(6000)
            p.screenshot(path=SHOTS + '/antes-1366.png')
            p.screenshot(path=SHOTS + '/antes-1366-completa.png', full_page=True)
            print('ALTO', p.evaluate('document.documentElement.scrollHeight'))

    def test_panel_pestanas_indicadores_alertas_exportar_y_anchos(self):
        cookie, _ = self.login();self.seed();base = self.serve();before = self.snapshot()
        with sync_playwright() as pw:
            br = pw.chromium.launch();ctx, p, errors = self.page(br, base, cookie)
            root = p.locator('.fx5')
            expect(root.locator('.fx5-kpi').first).to_be_visible(timeout=20000)
            expect(root.locator('.fx5-tab')).to_have_count(4)
            expect(root.locator('.fx5-tab[aria-selected=true]')).to_have_attribute('data-tab', 'resumen')
            main = root.locator('.fx5-kpis-main .fx5-kpi')
            expect(main).to_have_count(4)
            expect(main.nth(0)).to_contain_text('$35,00');expect(main.nth(0).locator('.fx5-scope')).to_have_text('Período')
            expect(main.nth(1)).to_contain_text('$40,00');expect(main.nth(2).locator('.fx5-scope')).to_have_text('Acumulado')
            # Alertas reales: rechazado, pendiente de autorización y AZUR sin configurar (base de prueba).
            alerts = root.locator('.fx5-alert')
            expect(alerts.filter(has_text='rechazado')).to_have_count(1)
            expect(alerts.filter(has_text='pendiente de autorización')).to_have_count(1)
            expect(alerts.filter(has_text='AZUR')).to_have_count(1)
            # Alto: al menos un 40 % menos que el panel anterior (1.735 px a 1366×768 con estos datos).
            p.wait_for_timeout(800)
            height = root.evaluate('e=>e.getBoundingClientRect().height')
            self.assertLessEqual(height, 1735 * 0.6, height)
            p.screenshot(path=SHOTS + '/resumen-1366.png')
            # Gráfico interactivo: detalle al pasar el cursor.
            plot = root.locator('.fx5-chart .fx5-plot')
            expect(plot).to_have_attribute('data-ready', 'true', timeout=20000)
            plot.scroll_into_view_if_needed();p.wait_for_timeout(300)
            pt = p.evaluate("""()=>{const d=document.querySelector('.fx5-chart .fx5-plot'),i=echarts.getInstanceByDom(d),o=i.getOption(),n=o.xAxis[0].data.length-1,
                v=o.series[0].data[n],xy=i.convertToPixel({seriesIndex:0},[n,v/2]),r=d.getBoundingClientRect();return [r.left+xy[0],r.top+xy[1]]}""")
            p.mouse.move(pt[0] - 30, pt[1] + 10);p.mouse.move(pt[0], pt[1], steps=4);expect(plot.locator('div').filter(has_text='Ventas emitidas').last).to_contain_text('$35,00', timeout=5000)
            p.screenshot(path=SHOTS + '/grafico-detalle-1366.png')
            # Período y actualización automática.
            root.locator('select.fx5-period').select_option('hoy')
            expect(root.locator('.fx5-stamp')).to_contain_text('Hoy', timeout=10000)
            auto = root.locator('.fx5-auto')
            expect(auto).to_have_attribute('aria-pressed', 'true');auto.click();expect(auto).to_have_attribute('aria-pressed', 'false')
            self.assertEqual(p.evaluate("localStorage.getItem('fx-fx5-auto')"), 'false');auto.click()
            with p.expect_response(lambda r: '/api/invoicing/financial?' in r.url):
                root.locator('.fx5-refresh').click()
            # Exportar.
            with p.expect_download() as dl:
                root.locator('.fx5-export').get_by_role('button', name='Exportar el panel a PDF').click()
            self.assertTrue(dl.value.suggested_filename.endswith('.pdf'))
            with p.expect_download() as dl:
                root.locator('.fx5-export').get_by_role('button', name='Exportar el panel a Excel').click()
            self.assertTrue(dl.value.suggested_filename.endswith('.xlsx'))
            # Pestañas con teclado y contenidos.
            root.locator('.fx5-tab[data-tab=resumen]').focus();p.keyboard.press('ArrowRight')
            expect(root.locator('.fx5-tab[aria-selected=true]')).to_have_attribute('data-tab', 'facturacion')
            expect(root.locator('.fx5-kpis-status .fx5-kpi')).to_have_count(4);expect(root.locator('.fx5-totals .fx5-total')).to_have_count(5)
            p.screenshot(path=SHOTS + '/facturacion-1366.png')
            root.locator('.fx5-tab[data-tab=anticipos]').click()
            expect(root.locator('.fx5-kpis-adv .fx5-kpi')).to_have_count(3);expect(root).to_contain_text('nunca se suman')
            p.screenshot(path=SHOTS + '/anticipos-1366.png')
            root.locator('.fx5-tab[data-tab=caja]').click()
            expect(root.locator('.fx5-kpis-cash .fx5-kpi')).to_have_count(5);expect(root.locator('.fx5-kpis-cash')).to_contain_text('No disponible')
            p.screenshot(path=SHOTS + '/caja-1366.png')
            # La pestaña elegida se recuerda; un indicador abre sus movimientos.
            p.reload();expect(p.locator('.fx5-tab[aria-selected=true]')).to_have_attribute('data-tab', 'caja', timeout=20000)
            p.locator('.fx5-tab[data-tab=facturacion]').click()
            p.locator('.fx5-kpis-status .fx5-kpi', has_text='Rechazadas').click()
            expect(p.locator('.fx-nav [aria-current=page]')).to_contain_text('Facturación electrónica', timeout=15000)
            expect(p.locator('.fxb-table tbody tr').first).to_be_visible(timeout=15000)
            # Acceso directo «Nueva factura»: abre el formulario; se cierra sin crear nada.
            p.locator('.fx-nav').get_by_text('Panel financiero', exact=True).click();expect(p.locator('.fx5-quick')).to_be_visible(timeout=20000)
            p.locator('.fx5-quick').get_by_role('button', name='Nueva factura').click()
            dlg = p.locator('dialog[open]').last;expect(dlg).to_be_visible(timeout=10000);p.keyboard.press('Escape')
            ok = p.locator('dialog[open]').filter(has_text='Descartar')
            if ok.count():ok.get_by_role('button', name='Descartar').click()
            self.assertEqual(errors, [])
            ctx.close()
            for w, h in ((1920, 1080), (1366, 768), (1024, 768), (768, 1024), (390, 844), (320, 640)):
                ctx, p, errors = self.page(br, base, cookie, w, h)
                p.evaluate("localStorage.setItem('fx-fx5-tab', JSON.stringify('resumen'))");p.reload()
                expect(p.locator('.fx5-kpi').first).to_be_visible(timeout=20000);p.wait_for_timeout(600)
                bad = p.evaluate("""()=>{const W=document.documentElement.clientWidth,out=[];document.querySelectorAll('.fx5 *').forEach(e=>{const r=e.getBoundingClientRect();if(r.width&&e.offsetParent!==null&&r.right>W+1&&!e.closest('.fx5-tabs'))out.push(e.className||e.tagName)});return {doc:document.documentElement.scrollWidth>W+1,bad:out.slice(0,5)}}""")
                self.assertFalse(bad['doc'] or bad['bad'], (w, bad))
                p.locator('.fx5').screenshot(path=SHOTS + '/w%d-resumen.png' % w)
                self.assertEqual(errors, [], w);ctx.close()
            br.close()
        self.assertEqual(self.snapshot(), before)

    @unittest.skipUnless(os.getenv('FIN50_LOOK'), 'vista rápida')
    def test_look(self):
        cookie, _ = self.login();self.seed();base = self.serve()
        with sync_playwright() as pw:
            br = pw.chromium.launch();ctx, p, e = self.page(br, base, cookie)
            expect(p.locator('.fx5-kpi').first).to_be_visible(timeout=20000);p.wait_for_timeout(2500)
            p.screenshot(path=SHOTS + '/look-resumen.png', full_page=True)
            for t in ('facturacion', 'anticipos', 'caja'):
                p.locator('.fx5-tab[data-tab=%s]' % t).click();p.wait_for_timeout(1500);p.screenshot(path=SHOTS + '/look-%s.png' % t, full_page=True)
            print('ALTO', p.evaluate('document.documentElement.scrollHeight'), 'ERR', e)


if __name__ == '__main__':
    unittest.main()
