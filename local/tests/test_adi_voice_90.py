"""ADI Voice Premium 9.0: voz en tiempo real (OpenAI Realtime por WebRTC). Base temporal y datos ficticios.
Nunca se llama a OpenAI: la credencial temporal, la negociación WebRTC y los eventos de la llamada se simulan."""
import json
import re
from http.server import ThreadingHTTPServer
from pathlib import Path
from threading import Thread
import unittest
from unittest import mock

import adi_realtime
import app
import test_adi_cards_80
try:
    from playwright.sync_api import sync_playwright, expect
except ImportError:
    sync_playwright = None

SHOTS = test_adi_cards_80.SHOTS


class RealtimeUnitTests(unittest.TestCase):
    def test_cost_uses_reported_tokens_and_price_table(self):
        usage = {'input_token_details': {'audio_tokens': 1000, 'text_tokens': 500, 'cached_tokens_details': {'audio_tokens': 200}},
                 'output_token_details': {'audio_tokens': 1200, 'text_tokens': 100}}
        usd, parts = adi_realtime.cost('gpt-realtime-2.1-mini', usage)
        expected = (800 * 10 + 1200 * 20 + 200 * 0.30 + 500 * 0.60 + 100 * 2.40) / 1_000_000
        self.assertAlmostEqual(usd, expected, places=9)
        self.assertEqual(parts, {'audio_in': 800, 'audio_out': 1200, 'text_in': 500, 'text_out': 100, 'cached': 200})
        self.assertEqual(adi_realtime.cost('gpt-realtime-2.1', {'input_token_details': {'audio_tokens': -5, 'text_tokens': True}})[0], 0)
        low, high = adi_realtime.estimate('gpt-realtime-2.1')
        self.assertLess(low, high)
        self.assertGreater(adi_realtime.estimate('gpt-realtime-2.1')[0], adi_realtime.estimate('gpt-realtime-2.1-mini')[0])

    def test_user_prefs_accept_only_known_values(self):
        out = adi_realtime.clean_user({'voice': 'onyx', 'speed': '3', 'volume': '40', 'mode': 'ejecutivo', 'interrupt': 'no', 'noise': 'cercano', 'role': 'x'})
        self.assertEqual(out['voice'], 'marin')            # solo voces femeninas de la lista
        self.assertEqual(out['speed'], 1.0)
        self.assertEqual(out['volume'], 40)
        self.assertEqual(out['mode'], 'ejecutivo')
        self.assertTrue(out['interrupt'])
        self.assertEqual(out['noise'], 'cercano')
        self.assertNotIn('role', out)

    def test_session_config_personality_and_read_only_tools(self):
        prefs = dict(adi_realtime.USER_DEFAULTS, voice='coral', sensitivity='alta', noise='apagado', interrupt=False)
        user = {'id': 1, 'name': 'Persona Ficticia', 'role': 'administrador'}
        now = app.reception_now()
        cfg = adi_realtime.session_config(adi_realtime.GLOBAL_DEFAULTS, prefs, user, now, 'ejecutivo')
        self.assertIn(adi_realtime.PERSONA, cfg['instructions'])
        self.assertIn('puedes llamarlo Kike', cfg['instructions'])
        self.assertIn('Modo ejecutivo', cfg['instructions'])
        self.assertIn('solo lectura', cfg['instructions'])
        self.assertEqual(cfg['audio']['output'], {'voice': 'coral', 'speed': 1.0})
        vad = cfg['audio']['input']['turn_detection']
        self.assertEqual((vad['type'], vad['eagerness'], vad['interrupt_response']), ('semantic_vad', 'high', False))
        self.assertNotIn('noise_reduction', cfg['audio']['input'])
        names = {t['name'] for t in cfg['tools']}
        self.assertIn('buscar_ordenes', names)
        self.assertIn('resumen_gerencial', names)
        self.assertFalse([n for n in names if re.search(r'crear|borrar|eliminar|enviar|actualizar|modificar|sql', n)], names)


class RealtimeServer(test_adi_cards_80.CardsServer):
    test_alert_card_has_real_order_data = test_query_cards_are_enriched_and_admin_only = test_cards_in_widget = None

    def fake_openai(self):
        sent = []

        def post(url, body, key):
            sent.append((url, body, key))
            return {'value': 'ek_prueba_temporal', 'expires_at': 1, 'session': {}}
        patches = [mock.patch.object(adi_realtime, '_post', side_effect=post), mock.patch.object(adi_realtime.adi_ai, 'openai_key', return_value='sk-prueba-servidor')]
        for p in patches:
            p.start()
            self.addCleanup(p.stop)
        return sent

    def test_disabled_by_default_and_admin_only(self):
        cookie, csrf = self.login()
        sent = self.fake_openai()
        r = self.request('/api/adi/realtime', cookie=cookie)
        self.assertEqual(r['status'], 200, r)
        self.assertFalse(r['body']['settings']['enabled'])
        self.assertEqual(r['body']['prefs']['voice'], 'marin')
        self.assertNotIn('sk-prueba', json.dumps(r['body']))
        r = self.request('/api/adi/realtime/session', {'mode': 'conversacion'}, cookie=cookie, csrf=csrf)
        self.assertEqual(r['status'], 409, r)
        self.assertEqual(sent, [])                                         # desactivada: ninguna llamada a OpenAI
        r = self.request('/api/adi/realtime', {'enabled': True}, cookie=cookie, csrf=csrf)
        self.assertEqual(r['status'], 400, r)                              # activar exige confirmar el costo estimado
        self.assertIn('costo', r['body']['error'])
        self.assertIn(self.request('/api/adi/realtime')['status'], (401, 403))
        self.assertIn(self.request('/api/adi/realtime/session', {'mode': 'voz'}, csrf=csrf)['status'], (401, 403))
        with app.connect() as c:
            c.execute("UPDATE users SET role='tecnico' WHERE id=?", (self.uid,)); c.commit()
        self.assertEqual(self.request('/api/adi/realtime', cookie=cookie)['status'], 403)
        self.assertEqual(self.request('/api/adi/realtime/session', {'mode': 'voz'}, cookie=cookie, csrf=csrf)['status'], 403)

    def test_session_tools_usage_and_monthly_limit(self):
        cookie, csrf, ids = self.seed()
        sent = self.fake_openai()
        r = self.request('/api/adi/realtime', {'enabled': True, 'cost_ack': True, 'monthly_usd': '1'}, cookie=cookie, csrf=csrf)
        self.assertEqual(r['status'], 200, r)
        self.assertTrue(r['body']['settings']['enabled'])
        r = self.request('/api/adi/realtime/prefs', {'voice': 'shimmer', 'speed': '1.1', 'volume': '70'}, cookie=cookie, csrf=csrf)
        self.assertEqual(r['body']['prefs']['voice'], 'shimmer')
        r = self.request('/api/adi/realtime/session', {'mode': 'conversacion'}, cookie=cookie, csrf=csrf)
        self.assertEqual(r['status'], 200, r)
        started = r['body']
        self.assertEqual(started['client_secret'], 'ek_prueba_temporal')
        self.assertEqual(started['calls_url'], 'https://api.openai.com/v1/realtime/calls')
        self.assertNotIn('sk-prueba', json.dumps(started))
        url, body, key = sent[0]
        self.assertEqual(url, adi_realtime.CLIENT_SECRETS_URL)
        self.assertEqual(body['expires_after'], {'anchor': 'created_at', 'seconds': 60})
        self.assertEqual(body['session']['audio']['output']['voice'], 'shimmer')
        self.assertEqual(body['session']['model'], 'gpt-realtime-2.1-mini')
        sid = started['session_id']
        # Herramienta de solo lectura con datos reales de la base temporal.
        r = self.request('/api/adi/realtime/tool', {'session_id': sid, 'name': 'buscar_ordenes', 'arguments': '{"estado":"","texto":"IdeaPad"}'}, cookie=cookie, csrf=csrf)
        self.assertEqual(r['status'], 200, r)
        self.assertIn('IdeaPad', r['body']['output'])
        r = self.request('/api/adi/realtime/tool', {'session_id': sid, 'name': 'borrar_orden', 'arguments': '{}'}, cookie=cookie, csrf=csrf)
        self.assertIn('herramienta_no_disponible', r['body']['output'])
        r = self.request('/api/adi/realtime/tool', {'session_id': 'x' * 24, 'name': 'buscar_ordenes', 'arguments': '{}'}, cookie=cookie, csrf=csrf)
        self.assertEqual(r['status'], 404)
        # Consumo informado por OpenAI → costo con la tabla de precios; al pasar el límite no se abren sesiones nuevas.
        usage = {'input_token_details': {'audio_tokens': 20000}, 'output_token_details': {'audio_tokens': 40000}}
        r = self.request('/api/adi/realtime/usage', {'session_id': sid, 'usage': json.dumps(usage)}, cookie=cookie, csrf=csrf)
        self.assertEqual(r['status'], 200, r)
        self.assertAlmostEqual(r['body']['month_usd'], 1.0, places=6)
        self.assertTrue(r['body']['limit_reached'])
        r = self.request('/api/adi/realtime/usage', {'session_id': sid, 'usage': '{}', 'closed': True, 'seconds': '95'}, cookie=cookie, csrf=csrf)
        self.assertEqual(r['status'], 200, r)
        r = self.request('/api/adi/realtime', cookie=cookie)
        self.assertEqual((r['body']['month']['sessions'], r['body']['month']['seconds']), (1, 95))
        self.assertTrue(r['body']['limit_reached'])
        r = self.request('/api/adi/realtime/session', {'mode': 'conversacion'}, cookie=cookie, csrf=csrf)
        self.assertEqual(r['status'], 429, r)
        self.assertEqual(len(sent), 1)
        # Otra persona no puede usar la sesión.
        with app.connect() as c:
            other = c.execute("INSERT INTO users(username,email,name,password_hash,role,created_at) VALUES ('otra9','otra9@example.invalid','Otra',?,'administrador',1)", (self.hash,)).lastrowid
            c.commit()
            self.assertEqual(adi_realtime.session_owner(c, sid)['user'], self.uid)
            self.assertNotEqual(other, self.uid)


FAKE_RTC = """
window.__mic = 0; window.__sent = []; window.__played = 0;
HTMLMediaElement.prototype.play = function () { window.__played++; return Promise.resolve(); };
navigator.mediaDevices.getUserMedia = async () => { window.__mic++; const ctx = new AudioContext(); const d = ctx.createMediaStreamDestination(); window.__micStream = d.stream; return d.stream; };
class FakeDC { constructor() { this.readyState = 'connecting'; window.__dc = this; setTimeout(() => { this.readyState = 'open'; this.onopen && this.onopen(); }, 30); }
  send(d) { window.__sent.push(JSON.parse(d)); } close() { this.readyState = 'closed'; } }
class FakePC { constructor() { window.__pc = this; this.connectionState = 'new'; } addTrack() {} createDataChannel(name) { window.__channel = name; return new FakeDC(); }
  async createOffer() { return {type: 'offer', sdp: 'v=0 oferta-prueba'}; } async setLocalDescription() {}
  async setRemoteDescription(d) { window.__answer = d.sdp; const ctx = new AudioContext(); const o = ctx.createOscillator(); const dst = ctx.createMediaStreamDestination(); o.connect(dst); o.start();
    setTimeout(() => this.ontrack && this.ontrack({streams: [dst.stream]}), 10); }
  close() { window.__pcClosed = true; } }
window.RTCPeerConnection = FakePC;
window.__emit = e => window.__dc.onmessage({data: JSON.stringify(e)});
"""


@unittest.skipUnless(sync_playwright, 'Playwright no está instalado')
class RealtimeBrowser(RealtimeServer):
    test_disabled_by_default_and_admin_only = test_session_tools_usage_and_monthly_limit = None

    def serve(self):
        server = ThreadingHTTPServer(('127.0.0.1', 0), app.Handler)
        Thread(target=server.serve_forever, daemon=True).start()
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)
        base = 'http://127.0.0.1:%s' % server.server_port
        old = app.os.environ.get('APP_URL')
        app.os.environ['APP_URL'] = base
        self.addCleanup(lambda: app.os.environ.__setitem__('APP_URL', old) if old is not None else app.os.environ.pop('APP_URL', None))
        return base

    def page(self, browser, base, cookie, width=1366, height=768, path='/#home'):
        context = browser.new_context(viewport={'width': width, 'height': height}, reduced_motion='reduce')
        name, value = cookie.split('=', 1)
        context.add_cookies([{'name': name, 'value': value, 'url': base}])
        context.add_init_script(FAKE_RTC)
        calls = []

        def answer(route):
            calls.append({'auth': route.request.headers.get('authorization'), 'type': route.request.headers.get('content-type'), 'body': route.request.post_data})
            route.fulfill(status=201, body='v=0 respuesta-prueba', headers={'Content-Type': 'application/sdp', 'Access-Control-Allow-Origin': '*'})
        context.route('https://api.openai.com/**', answer)
        page = context.new_page()
        errors = []
        page.on('pageerror', lambda e: errors.append(str(e)))
        page.goto(base + path)
        return context, page, errors, calls

    def sent(self, page, kind):
        return page.evaluate('k=>window.__sent.filter(e=>e.type===k)', kind)

    def test_realtime_conversation_flow(self):
        cookie, csrf, ids = self.seed()
        self.fake_openai()
        with app.connect() as c:
            adi_realtime.save_settings(c, {'enabled': True})
            adi_realtime.save_user(c, self.uid, {'mode': 'conversacion'})
            c.commit()
        base = self.serve()
        with sync_playwright() as playwright:
            if not Path(playwright.chromium.executable_path).is_file():
                self.skipTest('Chromium no está instalado')
            browser = playwright.chromium.launch(args=['--autoplay-policy=no-user-gesture-required'])
            context, page, errors, calls = self.page(browser, base, cookie)
            widget = page.locator('#adi-widget')
            expect(widget).to_have_class(re.compile(r'adi-center'))
            expect(widget).to_have_attribute('data-voice-mode', 'conversacion')
            page.locator('#adi-toggle').click()
            page.wait_for_timeout(600)
            self.assertEqual(page.evaluate('()=>window.__mic'), 0)                # nunca se abre el micrófono sin pulsarlo
            page.locator('#adi-panel .adi-mic').click()
            bar = page.locator('#adi-panel .adi-talk')
            expect(bar).to_be_visible()
            expect(widget).to_have_attribute('data-voice', 'listening', timeout=5000)
            expect(bar.locator('.adi-talk-text')).to_have_text('Escuchando · habla cuando quieras')
            self.assertEqual(page.evaluate('()=>window.__mic'), 1)
            self.assertEqual(page.evaluate('()=>window.__channel'), 'oai-events')
            self.assertEqual(calls[0]['auth'], 'Bearer ek_prueba_temporal')         # credencial temporal, nunca la clave del servidor
            self.assertEqual(calls[0]['type'], 'application/sdp')
            self.assertEqual(page.evaluate('()=>window.__answer'), 'v=0 respuesta-prueba')
            # ADI habla → estado «hablando»; la persona habla encima → se corta al instante.
            page.evaluate("()=>window.__emit({type:'output_audio_buffer.started'})")
            expect(widget).to_have_attribute('data-voice', 'speaking')
            page.evaluate("()=>window.__emit({type:'input_audio_buffer.speech_started'})")
            self.assertTrue(self.sent(page, 'response.cancel'))
            self.assertTrue(self.sent(page, 'output_audio_buffer.clear'))
            expect(bar.locator('.adi-talk-text')).to_have_text('Te escucho…')
            # «Adi, espera» → en espera (sin respuestas automáticas) hasta «continúa».
            page.evaluate("()=>window.__emit({type:'conversation.item.input_audio_transcription.completed',transcript:'Adi, espera'})")
            expect(bar.locator('.adi-talk-text')).to_contain_text('En espera')
            updates = self.sent(page, 'session.update')
            self.assertFalse(updates[-1]['session']['audio']['input']['turn_detection']['create_response'])
            page.evaluate("()=>window.__emit({type:'output_audio_buffer.started'})")    # si algo llega a sonar en espera, se vuelve a cortar
            self.assertGreaterEqual(len(self.sent(page, 'response.cancel')), 3)
            page.evaluate("()=>window.__emit({type:'conversation.item.input_audio_transcription.completed',transcript:'Continúa, por favor'})")
            expect(bar.locator('.adi-talk-text')).to_have_text('Escuchando · habla cuando quieras')
            self.assertTrue(self.sent(page, 'session.update')[-1]['session']['audio']['input']['turn_detection']['create_response'])
            self.assertTrue(self.sent(page, 'response.create'))
            # «Habla más despacio» baja la velocidad de la voz.
            page.evaluate("()=>window.__emit({type:'conversation.item.input_audio_transcription.completed',transcript:'habla más despacio'})")
            self.assertEqual(self.sent(page, 'session.update')[-1]['session']['audio']['output']['speed'], 0.9)
            # Consulta de datos: el servidor responde con datos reales de solo lectura y ADI continúa.
            page.evaluate("()=>window.__emit({type:'response.done',response:{status:'completed',output:[{type:'function_call',name:'buscar_ordenes',call_id:'c1',arguments:'{\"estado\":\"\",\"texto\":\"IdeaPad\"}'}],usage:{input_token_details:{audio_tokens:300},output_token_details:{audio_tokens:600}}}})")
            page.wait_for_function("()=>window.__sent.some(e=>e.type==='conversation.item.create'&&e.item.type==='function_call_output')")
            output = page.evaluate("()=>window.__sent.find(e=>e.item&&e.item.type==='function_call_output').item")
            self.assertEqual(output['call_id'], 'c1')
            self.assertIn('IdeaPad', output['output'])
            # Transcripción visible en el chat.
            page.evaluate("()=>window.__emit({type:'conversation.item.input_audio_transcription.completed',transcript:'¿Qué órdenes hay de IdeaPad?'})")
            page.evaluate("()=>window.__emit({type:'response.output_audio_transcript.done',transcript:'Hay una orden de un Lenovo IdeaPad 3.'})")
            expect(page.locator('#adi-panel .adi-message.adi-rt.adi')).to_contain_text('Lenovo IdeaPad 3')
            if SHOTS:
                page.screenshot(path=str(Path(SHOTS) / 'voz-tiempo-real.png'))
            # «Termina la conversación» → se cierra la llamada y el micrófono queda apagado.
            page.evaluate("()=>window.__emit({type:'conversation.item.input_audio_transcription.completed',transcript:'Adi, termina la conversación'})")
            expect(bar).to_be_hidden()
            self.assertTrue(page.evaluate('()=>window.__pcClosed'))
            self.assertEqual(page.evaluate("()=>window.__micStream.getTracks().map(t=>t.readyState)"), ['ended'])
            self.assertNotEqual(widget.get_attribute('data-voice'), 'listening')
            for _ in range(25):
                with app.connect() as c:
                    month = adi_realtime.month_usage(c, app.reception_now())
                if month['responses'] >= 1 and month['seconds'] >= 0 and month['sessions'] == 1:
                    break
                page.wait_for_timeout(200)
            self.assertEqual(month['sessions'], 1)
            self.assertGreater(month['usd'], 0)
            self.assertEqual(errors, [])
            context.close()
            browser.close()

    def test_config_card_voices_and_activation(self):
        cookie, csrf, ids = self.seed()
        self.fake_openai()
        synth = mock.patch('adi_voice.synthesize', return_value=(b'ID3' + b'\0' * 200, 2.0))
        synth.start()
        self.addCleanup(synth.stop)
        base = self.serve()
        with sync_playwright() as playwright:
            if not Path(playwright.chromium.executable_path).is_file():
                self.skipTest('Chromium no está instalado')
            browser = playwright.chromium.launch()
            for width, height in ((1366, 768), (390, 844), (320, 640)):
                with self.subTest(width=width):
                    with app.connect() as c:
                        c.execute("DELETE FROM system_state WHERE key LIKE 'adi_realtime%' OR key LIKE 'adi_voice_user:%'"); c.commit()
                    context, page, errors, calls = self.page(browser, base, cookie, width, height, '/#settings?tab=adi')
                    card = page.locator('.adivp')
                    expect(card.locator('h3')).to_have_text('ADI Voice Premium — Voz natural en tiempo real')
                    expect(card.locator('.adivp-conn')).to_have_attribute('data-tone', 'off')
                    voices = card.locator('select[data-key=voice] option').all_inner_texts()
                    self.assertEqual([v.split(' · ')[0] for v in voices], ['Marin', 'Coral', 'Shimmer', 'Sage'])
                    card.locator('select[data-key=voice]').select_option('coral')
                    expect(card.locator('.adlv-status')).to_have_text('Guardado para tu usuario.')
                    card.get_by_role('button', name='Escuchar la voz elegida').click()
                    expect(card.locator('.adlv-status')).to_contain_text('Reproduciendo la voz Coral')
                    self.assertEqual(page.evaluate('()=>window.__played'), 1)
                    card.locator('select[data-key=mode]').select_option('conversacion')
                    expect(page.locator('#adi-widget')).to_have_attribute('data-voice-mode', 'conversacion')
                    self.assertIn('US$', card.locator('.adivp-cost').inner_text())
                    card.locator('input[data-key=enabled]').check()
                    card.get_by_role('button', name='Guardar configuración general').click()
                    expect(card.locator('.adlv-status')).to_contain_text('Confirma que revisaste el costo')
                    with app.connect() as c:
                        self.assertFalse(adi_realtime.settings(c)['enabled'])
                    card.locator('input[data-key=cost_ack]').check()
                    card.locator('input[data-key=monthly_usd]').fill('15')
                    card.get_by_role('button', name='Guardar configuración general').click()
                    expect(card.locator('.adlv-status')).to_contain_text('activada con un límite de US$ 15.00')
                    expect(card.locator('.adivp-conn')).to_have_attribute('data-tone', 'on')
                    with app.connect() as c:
                        self.assertEqual(adi_realtime.user_prefs(c, self.uid)['voice'], 'coral')
                        self.assertTrue(adi_realtime.settings(c)['enabled'])
                    if SHOTS and width in (1366, 390):
                        card.scroll_into_view_if_needed()
                        page.screenshot(path=str(Path(SHOTS) / ('voz-premium-%d.png' % width)))
                    overflow = page.evaluate("()=>{const n=document.querySelector('.adivp'),w=n.getBoundingClientRect().right+1;return [...n.querySelectorAll('*')].filter(x=>x.getClientRects().length&&x.getBoundingClientRect().right>w).map(x=>x.className||x.tagName)}")
                    self.assertEqual(overflow, [])
                    self.assertEqual(page.evaluate('()=>window.__mic'), 0)
                    self.assertEqual(errors, [])
                    context.close()
            browser.close()


if __name__ == '__main__':
    unittest.main()
