"""ADI Live Support Premium 6.0 · Enterprise Compact. Base temporal, clientes/órdenes/conversaciones FICTICIOS; nada sale por WhatsApp ni correo.
Servidor: duración legible, estadísticas, ficha comercial (dinero solo para administración), configuración protegida.
Navegador (Chromium): indicadores que filtran, banda de control humano «ADI en pausa», Reanudar ADI, respuestas rápidas, configuración en dos
columnas que guarda, estadísticas, ficha plegable, y ausencia de desbordamiento a 1920/1366/1024/768/390/320 px."""
from http.server import ThreadingHTTPServer
from datetime import timedelta
from threading import Thread
import os
import secrets
import unittest

import app
import live_support
import support_sessions as ss
import test_app

try:
    from playwright.sync_api import sync_playwright, expect
except ImportError:
    sync_playwright = None

SHOTS = '/workspaces/respaldos-ordenes-pro/capturas/live-support-60'
NOW = app.reception_now().replace(microsecond=0)


class Base(unittest.TestCase):
    setUpClass = classmethod(test_app.SecurityTests.setUpClass.__func__)
    setUp, tearDown, request, login = test_app.SecurityTests.setUp, test_app.SecurityTests.tearDown, test_app.SecurityTests.request, test_app.SecurityTests.login

    def seed(self, name, mode, msgs, order=False, minutes_ago=10):
        """msgs: lista de (author, texto, minutos atrás)."""
        with app.connect() as c:
            cl = c.execute("INSERT INTO clients(name,phone,email,created_at) VALUES (?,?,?,?)", (name, '0990000%03d' % secrets.randbelow(999), 'ficticio@example.invalid', 0)).lastrowid
            oid = None
            if order:
                dev = c.execute("INSERT INTO devices(client_id,type,category,kind,brand,model) VALUES (?,'portatil','portatil','portatil','HP','Pavilion 15 Ficticio')", (cl,)).lastrowid
                oid = c.execute("INSERT INTO orders(device_id,status,problem,created_by,created_at,code,received_at) VALUES (?,'diagnostico','Ficticia',?,0,?,?)",
                                (dev, self.uid, 'PCD-2099%04d' % secrets.randbelow(9999), NOW.isoformat())).lastrowid
                c.execute("INSERT INTO quotes(order_id,version,code,status,tax_rate_bp,created_by,created_at,updated_at) VALUES (?,1,?,'enviado',1500,?,'2026','2026')", (oid, 'P-%d' % oid, self.uid))
            t0 = (NOW - timedelta(minutes=minutes_ago)).isoformat()
            cid = c.execute("INSERT INTO adi_conversations(token_hash,mode,created_at,updated_at,client_id,order_id) VALUES (?,?,?,?,?,?)", (secrets.token_hex(8), mode, t0, t0, cl, oid)).lastrowid
            for author, text, ago in msgs:
                c.execute("INSERT INTO adi_messages(conversation_id,author,content,created_at) VALUES (?,?,?,?)", (cid, author, text, (NOW - timedelta(minutes=ago)).isoformat()))
            c.commit()
        return cid


class ServerTests(Base):
    def test_duration_text(self):
        d = live_support.duration_text
        self.assertEqual(d(1969 * 60), '1 día, 8 horas y 49 minutos')
        self.assertEqual((d(59), d(3600), d(5405)), ('59 s', '1 hora', '1 hora y 30 minutos'))

    def test_stats_route_and_permissions(self):
        cookie, csrf = self.login()
        self.seed('Ana Ficticia', 'adi', [('client', 'Hola', 9), ('adi', 'Hola, soy ADI', 8)])
        self.seed('Luis Ficticio', 'human', [('client', 'Necesito un asesor', 5)])
        got = self.request('/api/adi/live/stats', cookie=cookie)
        self.assertEqual(got['status'], 200, got['body'])
        s = got['body']['stats'] if 'stats' in got['body'] else got['body']
        self.assertGreaterEqual(s['received'], 2)
        self.assertIn('avg_first_response_text', s)
        self.assertEqual(self.request('/api/adi/live/stats?from=no-fecha', cookie=cookie)['status'], 400)

    def test_detail_commerce_money_only_admin(self):
        cid = self.seed('Marta Ficticia', 'human', [('client', '¿Cómo va mi equipo?', 3)], order=True)
        cookie, csrf = self.login()
        body = self.request('/api/adi/live/%d' % cid, cookie=cookie)['body']
        self.assertEqual(body['commerce']['quote']['status_label'], 'Pendiente de aprobación')
        self.assertIsNotNone(body['commerce']['money'])
        with app.connect() as c:
            c.execute("UPDATE users SET role='tecnico' WHERE id=?", (self.uid,));c.commit()
        body = self.request('/api/adi/live/%d' % cid, cookie=cookie)['body']
        self.assertIsNone(body['commerce']['money'])


@unittest.skipUnless(sync_playwright, 'Playwright no está instalado')
class BrowserTests(Base):
    def serve(self):
        server = ThreadingHTTPServer(('127.0.0.1', 0), app.Handler)
        Thread(target=server.serve_forever, daemon=True).start()
        self.addCleanup(server.server_close);self.addCleanup(server.shutdown)
        base = 'http://127.0.0.1:%s' % server.server_port
        os.environ['APP_URL'] = base
        return base

    def data(self):
        a = self.seed('Ana Torres Ficticia', 'human', [('client', 'Hola, quiero hablar con un asesor', 14)], order=True, minutes_ago=15)
        b = self.seed('Carlos Ruiz Ficticio', 'adi', [('client', '¿Cuál es el horario?', 6), ('adi', 'Atendemos de lunes a viernes.', 5), ('client', 'Gracias', 4)])
        self.seed('Daniela Paz Ficticia', 'adi', [('client', 'Buenas tardes', 30), ('adi', '¡Hola! ¿En qué te ayudo?', 29)], minutes_ago=31)
        return a, b

    def page(self, browser, base, w, h, cookie):
        ctx = browser.new_context(viewport={'width': w, 'height': h}, reduced_motion='reduce')
        name, value = cookie.split('=', 1)
        ctx.add_cookies([{'name': name, 'value': value, 'url': base}])
        p = ctx.new_page();errors = []
        p.on('pageerror', lambda e: errors.append(str(e)))
        p.goto(base + '/#live')
        expect(p.locator('.lv6-head')).to_be_visible(timeout=20000)
        return ctx, p, errors

    def overflow(self, p):
        return p.evaluate("""()=>{const W=document.documentElement.clientWidth,bad=[];
          document.querySelectorAll('.live-pro *').forEach(e=>{const r=e.getBoundingClientRect();if(r.width&&e.offsetParent!==null&&r.right>W+1)bad.push(e.className||e.tagName)});
          return {doc:document.documentElement.scrollWidth>W+1,bad:bad.slice(0,6)}}""")

    def test_center_flow_and_widths(self):
        cookie, csrf = self.login()
        a, b = self.data()
        base = self.serve()
        with sync_playwright() as pw:
            browser = pw.chromium.launch()
            ctx, p, errors = self.page(browser, base, 1366, 768, cookie)
            cards = p.locator('.live-cards .lv6-card-row')
            expect(cards).to_have_count(3, timeout=15000)
            # Indicador «Esperan asesor» filtra la bandeja y se puede quitar.
            kpi = p.locator('.lv6-kpi[data-filter=waiting]')
            expect(kpi.locator('strong')).to_have_text('1')
            kpi.click()
            expect(kpi).to_have_attribute('aria-pressed', 'true')
            expect(cards).to_have_count(1)
            p.screenshot(path=SHOTS + '/01-filtro-esperan-1366.png')
            kpi.click();expect(cards).to_have_count(3)
            # Búsqueda por cliente.
            p.locator('.lv6-search input').fill('Carlos')
            expect(cards).to_have_count(1);p.locator('.lv6-search input').fill('')
            # Abrir la conversación que espera asesor → banda ámbar → tomar control.
            p.goto(base + '/#live?conversation=%d' % a)
            band = p.locator('.lv6-band')
            expect(band).to_be_visible(timeout=15000)
            expect(p.locator('.lv6-order-code')).to_be_visible()
            expect(p.locator('.lv6-order')).to_contain_text('Pendiente de aprobación')
            p.screenshot(path=SHOTS + '/02-chat-esperando-1366.png')
            band.get_by_role('button', name='Atender ahora').click()
            expect(band).to_contain_text('ADI en pausa', timeout=15000)
            expect(band).to_contain_text('Estás atendiendo')
            p.screenshot(path=SHOTS + '/03-adi-en-pausa-1366.png')
            # Respuestas rápidas: solo insertan texto, no envían.
            before = p.locator('.live-log-area .live-bubble').count()
            p.locator('.lv6-compose-tools').get_by_role('button', name='Respuestas rápidas').click()
            p.locator('.lv6-quick button, .lv6-quick [role=menuitem]').first.click()
            self.assertTrue(p.locator('.live-compose textarea').input_value().strip())
            self.assertEqual(p.locator('.live-log-area .live-bubble').count(), before)
            # El estado persiste al recargar.
            p.reload();expect(p.locator('.lv6-band')).to_contain_text('ADI en pausa', timeout=15000)
            p.locator('.lv6-band').get_by_role('button', name='Reanudar ADI').click()
            expect(p.locator('.lv6-band')).not_to_contain_text('ADI en pausa', timeout=15000)
            with app.connect() as c:
                self.assertEqual(c.execute('SELECT mode FROM adi_conversations WHERE id=?', (a,)).fetchone()[0], 'adi')
            # Ficha plegable.
            p.locator('.lv6-collapse').first.click()
            expect(p.locator('.live-pro')).to_have_attribute('data-info', 'closed')
            p.locator('.lv6-collapse').first.click()
            expect(p.locator('.live-pro')).to_have_attribute('data-info', 'open')
            # Estadísticas.
            p.locator('.lv6-stats-btn').click()
            dlg = p.locator('.lv6-stats-dialog')
            expect(dlg.locator('.lv6-stat').first).to_be_visible(timeout=15000)
            p.screenshot(path=SHOTS + '/04-estadisticas-1366.png')
            p.keyboard.press('Escape');expect(dlg).to_have_count(0, timeout=5000)
            # Configuración en dos columnas: guarda y persiste (sin activar el cierre automático).
            p.locator('.lv6-head-tools').get_by_role('button', name='Configuración').click()
            st = p.locator('dialog.lv6-settings')
            expect(st).to_be_visible(timeout=15000)
            cols = st.locator('.lv6-cols > .lv6-card')
            expect(cols.first).to_be_visible(timeout=15000)
            self.assertGreaterEqual(cols.count(), 2)
            boxes = [cols.nth(i).bounding_box() for i in range(2)]
            self.assertLess(abs(boxes[0]['y'] - boxes[1]['y']), 2)              # lado a lado a 1366
            self.assertTrue(st.locator('.lv6-switch[data-locked=true] input').first.is_disabled())
            p.screenshot(path=SHOTS + '/05-configuracion-1366.png')
            st.locator('select[name=idle_min]').select_option('45')
            st.get_by_role('button', name='Guardar').click()
            expect(st).to_have_count(0, timeout=15000)
            with app.connect() as c:
                self.assertEqual(ss.settings(c)['idle_seconds'], 2700)
                self.assertFalse(ss.settings(c).get('enabled'))
            self.assertEqual(errors, [])
            ctx.close()
            # Anchos.
            for w, h in ((1920, 1080), (1366, 768), (1024, 768), (768, 1024), (390, 844), (320, 640)):
                ctx, p, errors = self.page(browser, base, w, h, cookie)
                expect(p.locator('.live-cards .lv6-card-row').first).to_be_visible(timeout=15000)
                p.screenshot(path=SHOTS + '/w%d-bandeja.png' % w)
                o = self.overflow(p);self.assertFalse(o['doc'] or o['bad'], (w, o))
                p.goto(base + '/#live?conversation=%d' % b)
                expect(p.locator('.lv6-band')).to_be_visible(timeout=15000)
                p.screenshot(path=SHOTS + '/w%d-chat.png' % w, full_page=w < 800)
                o = self.overflow(p);self.assertFalse(o['doc'] or o['bad'], (w, o))
                self.assertEqual(errors, [], w)
                ctx.close()
            browser.close()


if __name__ == '__main__':
    unittest.main()
