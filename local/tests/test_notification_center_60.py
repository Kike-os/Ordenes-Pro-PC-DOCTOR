"""Notification Center Premium 6.0: fuentes nuevas de avisos (inventario, caja, facturación, ventas y seguridad), categorías, preferencias
validadas y permisos. Base temporal y datos ficticios; no envía nada."""
import time
import unittest
from datetime import timedelta
from unittest import mock

import app
import notification_engine
import notification_sources
import test_appointment_premium as tap


class SourcesTests(tap.Base):
    def seed(self):
        now = app.reception_now()
        iso = lambda d: d.isoformat(timespec='seconds')
        uid = app.connect().execute("SELECT id FROM users WHERE role='administrador' LIMIT 1").fetchone()[0]
        with app.connect() as c:
            reg = c.execute("INSERT INTO cash_registers(name,created_at) VALUES ('Caja ficticia',?)", (iso(now),)).lastrowid
            sid = c.execute("INSERT INTO cash_sessions(code,register_id,shift,cashier_id,opened_by,opened_at,opening_cents,status) VALUES ('CJ-F-1',?,'Mañana',?,?,?,0,'abierta')",
                            (reg, uid, uid, iso(now - timedelta(hours=20)))).lastrowid
            reg2 = c.execute("INSERT INTO cash_registers(name,created_at) VALUES ('Caja ficticia 2',?)", (iso(now),)).lastrowid
            sid2 = c.execute("INSERT INTO cash_sessions(code,register_id,shift,cashier_id,opened_by,opened_at,opening_cents,status) VALUES ('CJ-F-2',?,'Tarde',?,?,?,0,'cerrada')",
                             (reg2, uid, uid, iso(now - timedelta(days=1)))).lastrowid
            c.execute("INSERT INTO cash_session_closings(session_id,closed_at,closed_by,confirmed_name,expected_cash_cents,counted_cash_cents,difference_cents) VALUES (?,?,?,'Persona ficticia',1000,900,-100)",
                      (sid2, iso(now - timedelta(hours=3)), uid))
            c.execute("INSERT INTO invoices(source_kind,source_id,status,created_at,updated_at) VALUES ('orden',1,'rechazado',?,?)", (iso(now), iso(now)))
            c.execute("INSERT INTO invoices(source_kind,source_id,status,emitted_at,created_at,updated_at) VALUES ('orden',2,'enviado',?,?,?)",
                      (iso(now - timedelta(hours=5)), iso(now), iso(now)))
            for n in range(12):
                c.execute("INSERT INTO login_attempt_events(account_hash,ip_hash,result,created_at) VALUES (?,?,'failed',?)", ('a' * 64, 'b' * 64, int(time.time()) - 60))
            c.commit()
        return sid

    def keys(self, cookie):
        r = self.request('/api/notifications', cookie=cookie)
        self.assertEqual(r['status'], 200, r)
        return {item['key'].split(':')[1]: item for item in r['body']['items'] if item['key'].startswith('alert:')}

    def test_admin_sees_module_alerts_with_categories(self):
        self.seed()
        with mock.patch('inventory.alert_count', return_value=3):
            items = self.keys(self.cookie)
        expected = {'inventory-low': 'inventory', 'cash-open': 'cash', 'cash-difference': 'cash', 'invoice-rejected': 'invoicing',
                    'invoice-waiting': 'invoicing', 'login-failures': 'security'}
        for name, category in expected.items():
            self.assertIn(name, items)
            self.assertEqual(items[name]['category'], category, name)
        self.assertEqual(items['inventory-low']['title'], '3 artículos con existencia baja')
        self.assertEqual(items['invoice-rejected']['priority'], 'critica')       # un rechazo del SRI exige acción
        self.assertEqual(items['cash-open']['href'], '#cash')

    def test_sources_need_administration(self):
        added = []
        notification_sources.detect(None, {'role': 'tecnico'}, app.reception_now(), lambda *a: added.append(a), lambda n, a, b: a)
        self.assertEqual(added, [])

    def test_missing_table_skips_only_that_source(self):
        """Una tabla ausente (migración pendiente) no impide las demás fuentes."""
        class Broken:
            def __init__(self, real):
                self.real = real

            def execute(self, sql, args=()):
                if 'cash_sessions' in sql:
                    raise app.sqlite3.OperationalError('no such table: cash_sessions')
                return self.real.execute(sql, args)
        self.seed()
        added = []
        with app.connect() as c, mock.patch('inventory.alert_count', return_value=0):
            notification_sources.detect(Broken(c), {'role': 'administrador'}, app.reception_now(), lambda name, n, *rest: added.append(name) if n else None, lambda n, a, b: a if n == 1 else b)
        self.assertNotIn('cash-open', added)
        self.assertIn('invoice-rejected', added)

    def test_login_failures_below_limit_are_quiet(self):
        with app.connect() as c:
            for n in range(3):
                c.execute("INSERT INTO login_attempt_events(account_hash,ip_hash,result,created_at) VALUES (?,?,'failed',?)", ('a' * 64, 'b' * 64, int(time.time()) - 60))
            c.commit()
        self.assertNotIn('login-failures', self.keys(self.cookie))

    def chat(self, seen, minutes_after=5, text='Mensaje ficticio de prueba'):
        """Conversación ficticia con un mensaje del cliente; seen = última vez que el personal la vio ('' = nunca)."""
        with app.connect() as c:
            cid = c.execute("INSERT INTO adi_conversations(token_hash,mode,created_at,updated_at,last_seen_admin) VALUES (?,'adi','2026-01-01T10:00:00-05:00','2026-01-01T10:00:00-05:00',?)",
                            ('ficticio-%s-%d' % (seen, minutes_after), seen)).lastrowid
            mid = c.execute("INSERT INTO adi_messages(conversation_id,author,content,created_at) VALUES (?,'client',?,?)",
                            (cid, text, '2026-01-01T10:%02d:00-05:00' % minutes_after)).lastrowid
            c.commit()
        return cid, mid

    def chat_items(self):
        r = self.request('/api/notifications', cookie=self.cookie)
        self.assertEqual(r['status'], 200, r)
        return [item for item in r['body']['items'] if item['key'].startswith('chat:msg:')]

    def test_client_message_in_seen_conversation(self):
        """Campana 5.0: un mensaje nuevo en una conversación ya vista avisa con acceso directo y sin el texto del mensaje."""
        cid, mid = self.chat('2026-01-01T10:01:00-05:00', text='Texto privado ficticio')
        self.chat('')                                                           # nunca vista: la cuenta «conversaciones nuevas»
        items = self.chat_items()
        self.assertEqual([i['key'] for i in items], ['chat:msg:%d:%d' % (cid, mid)])
        item = items[0]
        self.assertEqual(item['href'], '#live?conversation=%d' % cid)
        self.assertEqual(item['category'], 'chat')
        self.assertTrue(item['title'].startswith('Mensaje nuevo de cliente'))
        self.assertNotIn('Texto privado ficticio', str(item))
        with app.connect() as c:
            c.execute("UPDATE adi_conversations SET last_seen_admin='2026-01-01T11:00:00-05:00' WHERE id=?", (cid,))
            c.commit()
        self.assertEqual(self.chat_items(), [])                                 # abrirla en Atención en vivo la retira

    def test_pending_survive_logout(self):
        """Campana 5.0: lo pendiente sigue pendiente al cerrar sesión y volver a entrar; lo leído sigue leído."""
        cid, mid = self.chat('2026-01-01T10:01:00-05:00')
        cid2, mid2 = self.chat('2026-01-01T10:01:00-05:00', minutes_after=7)
        read_key = 'chat:msg:%d:%d' % (cid2, mid2)
        r = self.request('/api/notifications/read', {'keys': read_key}, cookie=self.cookie, csrf=self.csrf)
        self.assertEqual(r['status'], 200, r)
        self.assertEqual(self.request('/api/logout', {}, cookie=self.cookie, csrf=self.csrf)['status'], 200)
        self.assertNotEqual(self.request('/api/notifications', cookie=self.cookie)['status'], 200)   # la sesión cerrada ya no sirve
        self.cookie, self.csrf = self.login()
        state = {i['key']: i['read'] for i in self.chat_items()}
        self.assertEqual(state, {'chat:msg:%d:%d' % (cid, mid): False, read_key: True})

    def test_prefs_are_validated(self):
        clean = notification_engine.clean_prefs({'live_min': True, 'volume': 250, 'mute': ['payment', 'otro'], 'sound': 'si'})
        self.assertEqual((clean['live_min'], clean['volume'], clean['mute'], clean['sound']), (True, 100, ['payment'], False))
        self.assertEqual(notification_engine.clean_prefs({'volume': True})['volume'], 70)
        r = self.request('/api/notifications/prefs', {'prefs': '{"live_min":true,"volume":40,"mute":["message"]}'}, cookie=self.cookie, csrf=self.csrf)
        self.assertEqual(r['status'], 200, r)
        prefs = self.request('/api/notifications', cookie=self.cookie)['body']['prefs']
        self.assertEqual((prefs['live_min'], prefs['volume'], prefs['mute']), (True, 40, ['message']))


if __name__ == '__main__':
    unittest.main()


try:
    from playwright.sync_api import sync_playwright, expect
except ImportError:  # pragma: no cover
    sync_playwright = None
import os
import re
import test_agenda_pro_30 as ap


@unittest.skipUnless(sync_playwright, 'Playwright no está instalado')
class LiveBarTests(ap.AgendaNextTests):
    test_next_appointment_countdown_and_highlight = test_states_in_progress_and_soon = test_empty_state_and_responsive = None
    SHOTS = os.getenv('NOTIF_CAPTURE_DIR')

    def page(self, browser, base, width=1366, height=768, context=None):
        context = context or browser.new_context(viewport={'width': width, 'height': height})
        name, value = self.cookie.split('=', 1)
        context.add_cookies([{'name': name, 'value': value, 'url': base}])
        page = context.new_page()
        page.errors = []
        page.on('pageerror', lambda e: page.errors.append(str(e)))
        page.goto(base + '/#home')
        expect(page.locator('.ncx-live')).to_be_visible(timeout=15000)
        return context, page

    def seed(self, n=4):
        for i in range(n):
            self.make(status='solicitada', hours=20 + i * 5, name='Cliente Ficticio %d' % i)

    def test_live_bar_is_part_of_the_layout_and_rotates(self):
        self.seed()
        base = self.serve()
        with sync_playwright() as playwright:
            browser = playwright.chromium.launch()
            for width, height in ((1366, 768), (1920, 1080), (390, 844)):
                with self.subTest(width=width):
                    context, page = self.page(browser, base, width, height)
                    geo = page.evaluate("""()=>{const l=document.querySelector('.ncx-live').getBoundingClientRect(),h=document.querySelector('#ani-col>header.command-bar').getBoundingClientRect(),
                        next=document.querySelector('.ncx-live').nextElementSibling.getBoundingClientRect(),b=document.getElementById('notify-toggle').getBoundingClientRect();
                        return {h:l.height,top:Math.round(l.top),headBottom:Math.round(h.bottom),nextTop:Math.round(next.top),bottom:Math.round(l.bottom),bell:[b.width,b.height],over:document.documentElement.scrollWidth>innerWidth}}""")
                    self.assertTrue(32 <= geo['h'] <= 36, geo)
                    self.assertEqual(geo['top'], geo['headBottom'])           # debajo de la cabecera, dentro del flujo
                    self.assertGreaterEqual(geo['nextTop'], geo['bottom'])      # empuja el contenido: nada queda debajo
                    self.assertEqual(geo['bell'], [36, 36])
                    self.assertFalse(geo['over'])
                    if self.SHOTS:
                        page.screenshot(path=os.path.join(self.SHOTS, 'barra-%d.png' % width))
                    self.assertEqual(page.errors, [])
                    context.close()
            context, page = self.page(browser, base)
            count = page.locator('.ncx-live-count')
            expect(count).to_have_text(re.compile(r'^\d+/\d+$'))
            first = count.inner_text()
            expect(count).not_to_have_text(first, timeout=15000)               # rota cada 5 s (margen para equipos cargados)
            page.locator('.ncx-live-track').hover()
            held = count.inner_text()
            page.wait_for_timeout(6000)
            self.assertEqual(count.inner_text(), held)                          # pausada con el cursor encima
            expect(page.locator('#notify-toggle')).to_have_attribute('data-tone', re.compile('critical|warning|info|normal|ok|adi'))
            context.close()
            browser.close()

    def test_minimize_history_and_open(self):
        self.seed()
        base = self.serve()
        with sync_playwright() as playwright:
            browser = playwright.chromium.launch()
            context, page = self.page(browser, base)
            live = page.locator('.ncx-live')
            page.get_by_role('button', name='Minimizar la barra').click()
            expect(live).to_have_attribute('data-min', 'true')
            expect(live.locator('.ncx-live-mini')).to_contain_text('novedad')
            page.wait_for_timeout(1200)                                          # se guarda en la cuenta
            page.reload()
            expect(page.locator('.ncx-live')).to_have_attribute('data-min', 'true', timeout=15000)
            page.get_by_role('button', name='Expandir la barra de novedades').click()
            expect(live).to_have_attribute('data-min', 'false')
            page.get_by_role('button', name='Ver historial de notificaciones').click()
            page.wait_for_function("()=>location.hash.startsWith('#notices?vista=notificaciones')")
            expect(page.locator('.pc3-kpis')).to_be_hidden()
            expect(page.locator('.activity-tab', has_text='Críticas')).to_be_visible()
            page.evaluate("location.hash='home'")
            item = page.locator('.ncx-live-item')
            href_key = item.get_attribute('data-key')
            item.click()
            page.wait_for_function("()=>!location.hash.startsWith('#home')")
            self.assertTrue(href_key)
            self.assertEqual(page.errors, [])
            context.close()
            browser.close()

    def test_archived_tab_restores(self):
        self.seed(2)
        base = self.serve()
        with sync_playwright() as playwright:
            browser = playwright.chromium.launch()
            context, page = self.page(browser, base)
            page.evaluate("location.hash='notices?vista=notificaciones'")
            row = page.locator('.activity-row').filter(has=page.locator('[aria-label^="Ocultar"]')).first
            expect(row).to_be_visible(timeout=15000)
            title = row.locator('.activity-open strong').inner_text()
            row.locator('[aria-label^="Ocultar"]').click()
            tab = page.locator('.activity-tab', has_text='Archivadas')
            expect(tab.locator('b')).to_have_text('1')
            tab.click()
            archived = page.locator('.activity-row', has_text=title)
            expect(archived).to_be_visible()
            archived.get_by_role('button', name=re.compile('^Volver a mostrar')).click()
            expect(page.locator('.activity-row', has_text=title)).to_have_count(0)
            page.locator('.activity-tab', has_text='Todas').click()
            expect(page.locator('.activity-row', has_text=title)).to_be_visible()
            self.assertEqual(page.errors, [])
            context.close()
            browser.close()

    def test_event_sounds_once_across_tabs(self):
        """Campana 5.0: aunque dos pestañas reciban el mismo evento por separado, suena una sola vez."""
        self.seed(2)
        base = self.serve()
        with sync_playwright() as playwright:
            browser = playwright.chromium.launch()
            context = browser.new_context(viewport={'width': 1366, 'height': 768})
            context.add_init_script("delete window.BroadcastChannel;window.tones=0;const _s=OscillatorNode.prototype.start;OscillatorNode.prototype.start=function(...a){window.tones++;return _s.apply(this,a);};")
            _, a = self.page(browser, base, context=context)
            _, b = self.page(browser, base, context=context)
            for p in (a, b):
                p.mouse.click(5, 300)                                           # gesto del usuario: el navegador permite el audio
                p.wait_for_timeout(500)
            self.assertEqual(a.evaluate('tones') + b.evaluate('tones'), 0)     # abrir no repite avisos antiguos
            self.make(status='solicitada', hours=70, name='Cliente Sonido Ficticio')
            a.evaluate("document.dispatchEvent(new CustomEvent('notices:changed'))")
            a.wait_for_function('()=>window.tones>0', timeout=15000)
            b.wait_for_timeout(7000)                                            # pasa el intervalo mínimo entre sonidos
            b.evaluate("document.dispatchEvent(new CustomEvent('notices:changed'))")
            b.wait_for_timeout(5000)
            self.assertEqual(b.evaluate('tones'), 0)                            # la segunda pestaña no lo repite
            user = a.evaluate("Object.keys(localStorage).find(k=>k.startsWith('ordenes-pro:avisos:sonados:'))")
            self.assertTrue(user)
            self.assertEqual(a.errors + b.errors, [])
            context.close()
            browser.close()

    def test_tabs_sync_reconnect_and_no_duplicates(self):
        self.seed(3)
        base = self.serve()
        with sync_playwright() as playwright:
            browser = playwright.chromium.launch()
            context, a = self.page(browser, base)
            _, b = self.page(browser, base, context=context)
            calls = []
            b.on('request', lambda r: calls.append(r.url) if r.url.endswith('/api/notifications') else None)
            badge_b = b.locator('#notify-badge')
            expect(badge_b).to_be_visible()
            before = badge_b.inner_text()
            a.locator('#notify-toggle').click()
            a.get_by_role('button', name=re.compile('Marcar todas como leídas')).click()
            expect(badge_b).to_be_hidden(timeout=15000)                         # la otra pestaña se entera sin esperar su turno
            self.assertNotEqual(before, '')
            # Reconexión: sin servidor la barra lo indica y al volver se recupera sola.
            a.route('**/api/notifications', lambda route: route.abort())
            a.evaluate("window.dispatchEvent(new Event('offline'))")
            expect(a.locator('.ncx-live, .ncx-live[hidden]').first).to_have_attribute('data-online', 'false', timeout=15000)
            a.unroute('**/api/notifications')
            a.evaluate("window.dispatchEvent(new Event('online'))")
            expect(a.locator('.ncx-live').first).to_have_attribute('data-online', 'true', timeout=20000)
            # Una cita nueva aparece una sola vez en la barra y no se repite en la franja superior.
            self.make(status='solicitada', hours=60, name='Cliente Nuevo Ficticio')
            a.evaluate("document.dispatchEvent(new CustomEvent('notices:changed'))")
            expect(a.locator('.ncx-live')).to_be_visible(timeout=10000)
            self.assertEqual(a.locator('.ani-strip:not([hidden])').count(), 0)
            self.assertEqual([s for s in self.sent if '/messages' in str(s)], [])
            self.assertEqual(a.errors + b.errors, [])
            context.close()
            browser.close()
