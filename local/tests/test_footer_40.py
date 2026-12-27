"""Corporate Footer Premium 4.0 (docs/PIE-DE-PAGINA-4.0.md). Base temporal y datos ficticios; no se envía nada al exterior.

Comprueba:
- documentos públicos de /api/public/legal: solo contenido existente, sin datos personales ni secretos, condiciones sin publicar indicadas;
- el pie en el acceso (registro, recuperación) y en el interior, con los estilos y el script únicos;
- año automático con Intl y America/Guayaquil: cambia de 2026 a 2027 a las 00:00 del 1 de enero de Ecuador con la página abierta;
- enlaces funcionales en ventanas compactas (Escape cierra), idioma, ADI Privacy Guard, conexión real y versión instalada;
- sin desbordamiento ni superposición con el botón de ADI en 1366, 1920, 3840, 390 y 320 px; tema claro."""
from http.server import ThreadingHTTPServer
from pathlib import Path
from threading import Thread
import json
import os
import re
import unittest

import app
import test_app
import versioning

try:
    from playwright.sync_api import sync_playwright, expect
except ImportError:  # pragma: no cover
    sync_playwright = None

SHOTS = os.getenv('FOOTER_CAPTURE_DIR')
STATIC = Path(app.ROOT) / 'static'
TEMPLATES = Path(app.ROOT) / 'templates'


class Base(unittest.TestCase):
    setUpClass = classmethod(test_app.SecurityTests.setUpClass.__func__)
    setUp, tearDown, request, login, order_data = (test_app.SecurityTests.setUp, test_app.SecurityTests.tearDown, test_app.SecurityTests.request,
                                                   test_app.SecurityTests.login, test_app.SecurityTests.order_data)


class ServerTests(Base):
    def test_public_documents_are_real_and_safe(self):
        for doc in ('privacy', 'terms', 'warranty', 'data', 'legal', 'contact'):
            got = self.request('/api/public/legal?doc=' + doc)            # sin sesión: documentos públicos
            self.assertEqual(got['status'], 200, doc)
            body = got['body'];self.assertEqual(body['doc'], doc)
            text = json.dumps(body, ensure_ascii=False).lower()
            # La política habla de «tokens seguros»; lo prohibido son campos o valores secretos.
            self.assertIsNone(re.search(r'"[a-z_]*(token|password|csrf|secret|api_key)[a-z_]*":', text), doc)
            self.assertNotIn('csrf', text);self.assertIsNone(re.search(r'[a-f0-9]{32,}', text), doc)
            self.assertNotIn('{{', text)                                    # marcadores sustituidos
        w = self.request('/api/public/legal?doc=warranty')['body']
        self.assertTrue(any('Garantía' in p for s in w['sections'] for p in s['paragraphs']))
        import repair_policies
        self.assertEqual(w['version'], repair_policies.load()['version'])  # texto oficial, sin inventar
        t = self.request('/api/public/legal?doc=terms')['body']
        if not t['available']:
            self.assertIn('aún no han sido publicadas', t['notice']);self.assertEqual(t['sections'], [])
        d = self.request('/api/public/legal?doc=data')['body'];self.assertEqual(d['code'], 'PCD-POL-ST-001');self.assertTrue(d['sections'])
        legal = self.request('/api/public/legal?doc=legal')['body'];self.assertEqual(len(legal['documents']), 4)
        self.assertEqual(self.request('/api/public/legal?doc=otro')['status'], 404)
        self.assertEqual(self.request('/api/public/legal')['status'], 404)

    def test_light_connection_check(self):
        # Comprobación liviana del pie: pública, sin datos ni escrituras; el cliente lee el cuerpo para no dejar la petición abierta.
        got = self.request('/api/public/ping');self.assertEqual(got['status'], 200);self.assertEqual(set(got['body']), {'ok', 'server_time'})
        js = (STATIC / 'corporate-footer.js').read_text(encoding='utf-8')
        self.assertIn("fetch('/api/public/ping?n='", js);self.assertIn('await r.text()', js);self.assertNotIn('/api/public/version', js)

    def test_single_component_and_no_fixed_year(self):
        js = (STATIC / 'corporate-footer.js').read_text(encoding='utf-8')
        self.assertIn("timeZone:TZ", js);self.assertIn("const TZ='America/Guayaquil'", js)
        self.assertIsNone(re.search(r'©\s*20\d\d', js))                       # nunca un año fijo
        self.assertNotRegex(js, r"textContent\s*=\s*'20\d\d")
        for name in ('login', 'register', 'forgot', 'reset'):
            html = (TEMPLATES / (name + '.html')).read_text(encoding='utf-8')
            self.assertEqual(html.count('class="corp-footer" data-variant="public"'), 1, name)
            self.assertEqual(html.count('corporate-footer.js'), 1);self.assertEqual(html.count('corporate-footer.css'), 1)
        dash = (TEMPLATES / 'dashboard.html').read_text(encoding='utf-8')
        self.assertEqual(dash.count('class="corp-footer" data-variant="internal"'), 1);self.assertNotIn('system-footer', dash)
        for path in ('/static/corporate-footer.js', '/static/corporate-footer.css'):
            self.assertEqual(self.request(path)['status'], 200)


@unittest.skipIf(sync_playwright is None, 'Playwright no está instalado')
class Capture(Base):
    def serve(self):
        server = ThreadingHTTPServer(('127.0.0.1', 0), app.Handler)
        Thread(target=server.serve_forever, daemon=True).start()
        self.addCleanup(server.server_close);self.addCleanup(server.shutdown)
        base = 'http://127.0.0.1:%s' % server.server_port
        os.environ['APP_URL'] = base
        return base

    def overflow(self, p):
        return p.evaluate("""()=>{const out=[];if(document.documentElement.scrollWidth>innerWidth+1)out.push('page '+document.documentElement.scrollWidth);
          const f=document.querySelector('.corp-footer');for(const n of f.querySelectorAll('.cf-link,.cf-copy,.cf-conn')){const b=n.getBoundingClientRect();if(b.right>innerWidth+1||b.left<-1)out.push(n.textContent+' '+Math.round(b.right));}
          const fb=f.getBoundingClientRect();const h=Math.round(fb.height);const inner=Math.round(f.querySelector('.cf-inner').getBoundingClientRect().height);
          const adi=document.querySelector('#adi-toggle');if(adi){const a=adi.getBoundingClientRect();for(const n of f.querySelectorAll('.cf-link,.cf-copy,.cf-conn')){const b=n.getBoundingClientRect();if(b.width&&a.width&&b.left<a.right&&b.right>a.left&&b.top<a.bottom&&b.bottom>a.top)out.push('ADI tapa '+n.textContent);}}
          const sides=[...f.querySelectorAll('.cf-inner>*')].map(x=>{const b=x.getBoundingClientRect();return x.tagName+'.'+x.className+' '+Math.round(b.left)+','+Math.round(b.top)+' '+Math.round(b.width)+'x'+Math.round(b.height)+' '+getComputedStyle(x).display});return {issues:out,h,inner,sides,iw:Math.round(f.querySelector('.cf-inner').getBoundingClientRect().width)};}""")

    def test_public_footer_year_rollover_and_documents(self):
        base = self.serve()
        with sync_playwright() as pw:
            br = pw.chromium.launch()
            ctx = br.new_context(viewport={'width': 1366, 'height': 768}, reduced_motion='reduce')
            p = ctx.new_page();errors = []
            p.on('pageerror', lambda e: errors.append(str(e)));p.on('console', lambda m: errors.append('console: ' + m.text) if m.type == 'error' and 'favicon' not in m.text else None)
            # 31/12/2026 23:59:50 en Ecuador continental (UTC−5).
            p.clock.install(time='2026-12-31T23:59:50-05:00')
            p.goto(base + '/login')
            f = p.locator('footer.corp-footer')
            expect(f.locator('.cf-year')).to_have_text('2026', timeout=15000)
            expect(f.locator('.cf-copy')).to_have_text('© 2026 PC-DOCTOR S.A.')
            for label in ('Español (Ecuador)', 'Preferencias de privacidad', 'Protección de datos personales', 'Contáctanos', 'Privacidad', 'Aviso legal', 'Términos y condiciones', 'Garantías'):
                expect(f.get_by_role('button', name=label, exact=True)).to_be_visible()
            p.clock.run_for(15000)                                          # pasa la medianoche de Ecuador con la página abierta
            expect(f.locator('.cf-year')).to_have_text('2027', timeout=5000)
            # Al recuperar el foco se revalida (vuelta de suspensión): sigue 2027.
            p.evaluate("dispatchEvent(new Event('focus'))");expect(f.locator('.cf-year')).to_have_text('2027')
            m = self.overflow(p)
            self.assertEqual(m['issues'], []);self.assertTrue(48 <= m['h'] <= 52, m);self.assertTrue(32 <= m['inner'] <= 36, m)
            if SHOTS:
                os.makedirs(SHOTS, exist_ok=True);p.screenshot(path=SHOTS + '/acceso-1366.png')
            # Documentos en ventana compacta; Escape cierra y el foco vuelve al enlace.
            for label, expect_text in (('Garantías', 'Garantía'), ('Protección de datos personales', 'PCD-POL-ST-001'), ('Privacidad', 'Versión'), ('Contáctanos', 'WhatsApp'), ('Aviso legal', 'Documentos vigentes'), ('Términos y condiciones', 'condiciones')):
                f.get_by_role('button', name=label, exact=True).click()
                d = p.locator('dialog.cf-modal[open]')
                expect(d).to_contain_text(expect_text, timeout=10000);expect(d).not_to_contain_text('Cargando', timeout=10000)
                if SHOTS and label == 'Garantías':
                    p.screenshot(path=SHOTS + '/ventana-garantias.png')
                p.keyboard.press('Escape');expect(p.locator('dialog.cf-modal')).to_have_count(0)
                expect(f.get_by_role('button', name=label, exact=True)).to_be_focused()
            # Aviso legal → abre cada documento.
            f.get_by_role('button', name='Aviso legal', exact=True).click()
            p.locator('dialog.cf-modal .cf-doc').filter(has_text='Garantías').click()
            expect(p.locator('dialog.cf-modal[open] h2')).to_have_text('Garantías y políticas de reparaciones', timeout=10000)
            p.keyboard.press('Escape')
            # Preferencias de privacidad: cuenta las preferencias reales y las borra con confirmación.
            p.evaluate("localStorage.setItem('ordenes-pro:prueba','1')")
            f.get_by_role('button', name='Preferencias de privacidad', exact=True).click()
            d = p.locator('dialog.cf-modal[open]');expect(d).to_contain_text('ADI Privacy Guard')
            d.get_by_role('button', name=re.compile('Borrar las preferencias')).click();d.get_by_role('button', name=re.compile('Confirmar')).click()
            self.assertIsNone(p.evaluate("localStorage.getItem('ordenes-pro:prueba')"))
            p.keyboard.press('Escape')
            # Idioma: menú con los idiomas existentes.
            f.get_by_role('button', name='Español (Ecuador)').click()
            expect(f.locator('.cf-lang-menu [role=menuitemradio]')).to_have_count(2)
            p.keyboard.press('Escape');expect(f.locator('.cf-lang-menu')).to_have_count(0)
            for w, h in ((1920, 1080), (3840, 2160), (390, 844), (320, 640)):
                p.set_viewport_size({'width': w, 'height': h});p.wait_for_timeout(200)
                p.evaluate('window.scrollTo(0,document.body.scrollHeight)');p.wait_for_timeout(150)
                self.assertEqual(self.overflow(p)['issues'], [], w)
                if SHOTS and w in (1920, 390, 320):
                    p.screenshot(path=SHOTS + '/acceso-%d.png' % w)
            # La recuperación lleva el mismo componente.
            for path in ('/forgot',):
                p.goto(base + path);expect(p.locator('footer.corp-footer .cf-copy')).to_contain_text('PC-DOCTOR S.A.', timeout=10000)
            self.assertEqual(errors, [])
            br.close()

    def test_internal_footer_connection_version_and_modules(self):
        cookie, _ = self.login();base = self.serve()
        installed = versioning.load()['releases'][0]['version']
        with sync_playwright() as pw:
            br = pw.chromium.launch()
            ctx = br.new_context(viewport={'width': 1366, 'height': 768}, reduced_motion='reduce')
            name, value = cookie.split('=', 1);ctx.add_cookies([{'name': name, 'value': value, 'url': base}])
            p = ctx.new_page();errors = []
            p.on('pageerror', lambda e: errors.append(str(e)));# ERR_INTERNET_DISCONNECTED lo provoca la propia prueba al simular el corte de red.
            p.on('console', lambda m: errors.append('console: ' + m.text) if m.type == 'error' and 'ERR_INTERNET_DISCONNECTED' not in m.text else None)
            p.goto(base + '/#home')
            f = p.locator('footer.corp-footer[data-variant=internal]')
            expect(f.locator('.cf-conn')).to_have_attribute('data-state', 'online', timeout=20000)
            expect(f.locator('.cf-conn')).to_contain_text('Conectado')
            expect(f.locator('.cf-version')).to_have_text('v' + installed)
            expect(f.locator('.cf-version')).to_have_attribute('href', '/novedades')
            expect(f.locator('.cf-copy')).to_contain_text('PC-DOCTOR S.A.')
            for label in ('Español (Ecuador)', 'ADI Privacy Guard', 'Soporte técnico', 'Privacidad', 'Aviso legal'):
                expect(f.get_by_role('button', name=label, exact=True)).to_be_visible()
            # Conexión real: sin red se indica al momento.
            ctx.set_offline(True);p.evaluate("dispatchEvent(new Event('offline'))")
            expect(f.locator('.cf-conn')).to_have_attribute('data-state', 'offline');expect(f.locator('.cf-conn')).to_contain_text('Sin conexión a internet')
            ctx.set_offline(False);p.evaluate("dispatchEvent(new Event('online'))")
            expect(f.locator('.cf-conn')).to_have_attribute('data-state', 'online', timeout=10000)
            f.get_by_role('button', name='Soporte técnico', exact=True).click()
            expect(p.locator('dialog.cf-modal[open]')).to_contain_text('WhatsApp', timeout=10000);p.keyboard.press('Escape')
            # Administración: ADI Privacy Guard abre su panel en Configuración.
            f.get_by_role('button', name='ADI Privacy Guard', exact=True).click()
            p.wait_for_function("location.hash.startsWith('#settings')", timeout=10000)
            self.assertIn('tab=privacy', p.evaluate('location.hash'))
            # Presente y sin desbordar en los módulos principales.
            for module in ('home', 'orders', 'clients', 'devices', 'invoicing', 'reports', 'inventory', 'settings'):
                p.goto(base + '/#' + module);expect(f.locator('.cf-copy')).to_be_visible(timeout=20000)
                p.evaluate('window.scrollTo(0,document.body.scrollHeight)');p.wait_for_timeout(250)
                m = self.overflow(p);self.assertEqual(m['issues'], [], module);self.assertTrue(48 <= m['h'] <= 52, (module, m))
                self.assertEqual(p.locator('footer.corp-footer').count(), 1)
            p.goto(base + '/#home');expect(f.locator('.cf-copy')).to_be_visible(timeout=20000)
            p.evaluate('window.scrollTo(0,document.body.scrollHeight)');p.wait_for_timeout(300)
            if SHOTS:
                p.screenshot(path=SHOTS + '/interior-1366.png')
            for w, h in ((1920, 1080), (3840, 2160), (390, 844), (320, 640)):
                p.set_viewport_size({'width': w, 'height': h});p.wait_for_timeout(300)
                p.locator('footer.corp-footer').scroll_into_view_if_needed();p.wait_for_timeout(200)
                self.assertEqual(self.overflow(p)['issues'], [], w)
                if w <= 860:   # la barra fija de ADI (64 px) no tapa el pie
                    low = p.evaluate("Math.max(...[...document.querySelectorAll('.corp-footer .cf-link,.corp-footer .cf-copy')].map(n=>n.getBoundingClientRect().bottom))");self.assertLessEqual(low, h - 64, w)
                if SHOTS and w in (1920, 390, 320):
                    p.screenshot(path=SHOTS + '/interior-%d.png' % w)
            # Tema claro.
            p.set_viewport_size({'width': 1366, 'height': 768})
            p.evaluate("document.documentElement.dataset.theme='light'")
            bg = p.evaluate("getComputedStyle(document.querySelector('.corp-footer')).backgroundColor")
            self.assertTrue(bg.startswith('rgba(248, 250, 252') or bg.startswith('rgb(248, 250, 252'), bg)
            p.evaluate("delete document.documentElement.dataset.theme")
            self.assertEqual(errors, [])
            br.close()


if __name__ == '__main__':
    unittest.main()
