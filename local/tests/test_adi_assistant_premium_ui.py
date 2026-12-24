"""Regresión del asistente administrativo con Chromium y una base temporal."""
import base64
from http.server import ThreadingHTTPServer
from io import BytesIO
from pathlib import Path
from threading import Thread
import unittest
import wave
import app
import test_app
try:
    from playwright.sync_api import sync_playwright, expect
except ImportError:
    sync_playwright = None

@unittest.skipUnless(sync_playwright, 'Playwright no está instalado')
class AssistantBrowser(unittest.TestCase):
    setUpClass = classmethod(test_app.SecurityTests.setUpClass.__func__)
    setUp, tearDown = test_app.SecurityTests.setUp, test_app.SecurityTests.tearDown
    request, login = test_app.SecurityTests.request, test_app.SecurityTests.login

    def test_customer_crystal_portrait_and_keyboard(self):
        server = ThreadingHTTPServer(('127.0.0.1', 0), app.Handler)
        Thread(target=server.serve_forever, daemon=True).start()
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)
        base = f'http://127.0.0.1:{server.server_port}'
        app.os.environ['APP_URL'] = base
        with sync_playwright() as playwright:
            if not Path(playwright.chromium.executable_path).is_file():
                self.skipTest('Chromium no está instalado')
            browser = playwright.chromium.launch()
            for width in (320, 390, 768, 1366):
                with self.subTest(width=width):
                    page = browser.new_page(viewport={'width': width, 'height': 900}, reduced_motion='reduce')
                    try:
                        page.goto(base + '/citas')
                        toggle = page.locator('#adi-toggle')
                        expect(toggle.locator('.adi-crystal-still')).to_be_visible()
                        expect(page.locator('#adi-widget canvas')).to_have_count(0)
                        toggle.focus()
                        page.keyboard.press('Enter')
                        expect(page.locator('#adi-input')).to_be_focused()
                        expect(page.locator('#adi-panel header .adi-crystal-still')).to_be_visible()
                        expect(page.locator('#adi-widget canvas')).to_have_count(0)
                        self.assertTrue(page.locator('#adi-panel header').evaluate('n=>n.scrollWidth<=n.clientWidth'))
                        page.keyboard.press('Escape')
                        expect(toggle).to_be_focused()
                        expect(toggle).to_have_attribute('aria-expanded', 'false')
                    finally:
                        page.close()
            browser.close()

    def test_sixteen_states_follow_real_connection(self):
        """ADI 6.0: AVAILABLE tras actividad, IDLE a los 30 s, OFFLINE solo con 3 fallos reales de conexión y vuelta al recuperar."""
        cookie, _ = self.login()
        server = ThreadingHTTPServer(('127.0.0.1', 0), app.Handler)
        Thread(target=server.serve_forever, daemon=True).start()
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)
        base = 'http://127.0.0.1:%s' % server.server_port
        with sync_playwright() as playwright:
            if not Path(playwright.chromium.executable_path).is_file():
                self.skipTest('Chromium no está instalado')
            browser = playwright.chromium.launch()
            context = browser.new_context(viewport={'width': 1366, 'height': 900}, reduced_motion='reduce')
            name, value = cookie.split('=', 1)
            context.add_cookies([{'name': name, 'value': value, 'url': base}])
            page = context.new_page()
            page.clock.install()
            page.goto(base + '/#adi')
            orb = page.locator('.ax-head .ax-orb')
            status = page.locator('.ax-presence')
            expect(status).to_have_text('Disponible')
            page.clock.run_for(2000)
            expect(orb).to_have_attribute('data-adi-state', 'AVAILABLE')
            page.clock.run_for(32000)
            expect(orb).to_have_attribute('data-adi-state', 'IDLE')
            self.assertNotEqual(orb.get_attribute('data-state'), 'listening')  # nunca «escuchando» sin micrófono activo
            page.route('**/api/adi/admin', lambda route: route.abort())
            # Margen de tiempo simulado: con la espera progresiva (30, 60 y 120 s) y consultas aún en curso, el tercer fallo real puede tardar más de 12 vueltas.
            for _ in range(20):
                page.clock.run_for(31000)
                if orb.get_attribute('data-adi-state') == 'OFFLINE':
                    break
            expect(orb).to_have_attribute('data-adi-state', 'OFFLINE')
            expect(status).to_have_text('Sin conexión')
            page.unroute('**/api/adi/admin')
            for _ in range(20):
                page.clock.run_for(31000)
                if orb.get_attribute('data-adi-state') != 'OFFLINE':
                    break
            self.assertIn(orb.get_attribute('data-adi-state'), ('AVAILABLE', 'IDLE'))
            browser.close()

    def test_assistant(self):
        cookie, _ = self.login()
        server = ThreadingHTTPServer(('127.0.0.1', 0), app.Handler)
        Thread(target=server.serve_forever, daemon=True).start()
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)
        base = 'http://127.0.0.1:%s' % server.server_port
        app.os.environ['APP_URL'] = base
        with sync_playwright() as playwright:
            if not Path(playwright.chromium.executable_path).is_file():
                self.skipTest('Chromium no está instalado')
            browser = playwright.chromium.launch()
            for width in (320, 390, 768, 1366):
                with self.subTest(width=width):
                    context = browser.new_context(viewport={'width': width, 'height': 900}, reduced_motion='reduce')
                    name, value = cookie.split('=', 1)
                    context.add_cookies([{'name': name, 'value': value, 'url': base}])
                    page = context.new_page()
                    page.add_init_script('''window.speechSynthesis.getVoices = () => [];
                        window.SpeechRecognition = class {
                            start() { window.adiRecognition = this; }
                            stop() { this.onend(); }
                            abort() { this.onend(); }
                        };
                    ''')
                    errors = []
                    page.on('pageerror', lambda error: errors.append(str(error)))
                    if width == 1366:
                        page.clock.install()
                    page.goto(base + '/#adi')
                    expect(page.get_by_role('heading', name='ADI · Asistente inteligente')).to_be_visible()
                    status = page.locator('.ax-presence')
                    expect(status).to_have_text('Disponible')
                    self.assertEqual(page.locator('.ax-head .ax-orb').evaluate("n=>getComputedStyle(n).animationName"), 'none')
                    expect(page.locator('.ax-head .ax-orb .adi-crystal-still')).to_be_visible()
                    expect(page.locator('.ax-head .ax-orb canvas')).to_have_count(0)
                    self.assertEqual(page.locator('.ax-head .ax-eye').count(), 2)
                    self.assertEqual(page.locator('.ax-head .ax-eye').first.evaluate(
                        "n=>getComputedStyle(n).animationName"), 'none')
                    self.assertTrue(page.locator('.ax-head').evaluate('n=>n.scrollWidth<=n.clientWidth'))
                    full = page.get_by_role('button', name='Pantalla completa (ADI Executive Workspace)')
                    full.focus()
                    page.keyboard.press('Enter')
                    expect(full).to_have_attribute('aria-pressed', 'true')
                    page.keyboard.press('Escape')
                    expect(full).to_be_focused()
                    expect(full).to_have_attribute('aria-pressed', 'false')
                    prefs = page.get_by_role('button', name='Preferencias de sonido y voz')
                    prefs.click()
                    expect(page.get_by_label('Permitir síntesis remota con el texto de la respuesta')).not_to_be_checked()
                    prefs.click()
                    if width == 1366:
                        expect(page.locator('.ax-conn')).to_contain_text('Información actualizada')
                        # ADI 6.0: valores predeterminados indicados por administración: descanso 2 min y sueño 10 min.
                        slider=lambda name:page.evaluate("(n)=>[...document.querySelectorAll('.ax-prefs label.ai-range')].find(l=>l.textContent.trim()===n).querySelector('input').value",name)
                        self.assertEqual((slider('Descanso'),slider('Dormida')),('2','10'))
                        # El aviso de cierre de sesión aparece a los 13 min sin actividad: el ciclo completo se recorre con tiempos cortos.
                        setr="""([n,v])=>{const r=[...document.querySelectorAll('.ax-prefs label.ai-range')].find(l=>l.textContent.trim()===n).querySelector('input');r.value=v;r.dispatchEvent(new Event('input'))}"""
                        page.evaluate(setr,['Dormida','3']);page.evaluate(setr,['Sueños','5'])
                        page.clock.fast_forward(125000)
                        expect(status).to_have_text('Descansando')  # 2 min
                        expect(page.locator('.ax-orb').first).to_have_attribute('data-adi-state', 'RESTING')
                        page.wait_for_function("()=>getComputedStyle(document.querySelector('.ax-orb-hero .ax-cup')).opacity==='1'")
                        page.clock.fast_forward(60000)
                        expect(status).to_have_text('Durmiendo')  # 3 min
                        expect(page.locator('.ax-orb').first).to_have_attribute('data-adi-state', 'SLEEPING')
                        expect(page.locator('.ax-orb-hero')).to_have_attribute('data-state', 'sleep')  # el avatar grande sigue el mismo estado
                        page.clock.fast_forward(120000)
                        expect(status).to_have_text('Soñando')  # sueños animados
                        expect(page.locator('.ax-orb-hero')).to_have_attribute('data-dream', '1')
                        page.wait_for_function("()=>getComputedStyle(document.querySelector('.ax-orb-hero .ax-dreams')).opacity==='1'")
                        expect(page.locator('.ax-activity-text')).to_contain_text('Modo descanso automático')  # v1.25.9: panel derecho
                        expect(page.locator('.ax-activity-text')).to_contain_text('El monitoreo continúa activo.')
                        expect(page.locator('a.ax-int')).to_have_count(3)
                        expect(page.locator('a.ax-int[data-state=ok]')).to_have_count(0)  # sin comprobaciones guardadas: nunca «Operativo»
                        page.wait_for_timeout(400)
                        with page.expect_request(lambda req: req.url.endswith('/api/adi/admin')):
                            page.clock.run_for(31000)
                        # «Despertar ante alertas: Sí»: un error real la despierta incluso soñando.
                        page.evaluate("""document.dispatchEvent(new CustomEvent('ordenes:notice', {detail:{kind:'error'}}))""")
                        expect(status).to_have_text('Error')
                        expect(page.locator('.ax-orb').first).to_have_attribute('data-adi-state', 'ERROR')
                        # Para no superar los 15 min de sesión, el segundo descanso se configura a 1 min.
                        page.evaluate("""()=>{const r=[...document.querySelectorAll('.ax-prefs label.ai-range')].find(l=>l.textContent.trim()==='Descanso').querySelector('input');r.value='1';r.dispatchEvent(new Event('input'))}""")
                        page.clock.fast_forward(65000)
                        expect(status).to_have_text('Descansando')
                        prefs.click()
                        expect(status).to_have_text('Despertando')
                        page.get_by_label('Permitir síntesis remota con el texto de la respuesta').check()
                        prefs.click()
                        page.route('**/api/adi/speech', lambda route: route.fulfill(
                            status=503, json={'error': 'Voz remota no disponible'}
                        ))
                        composer = page.get_by_role('textbox', name='Mensaje para ADI')
                        composer.fill('¿Cuántas órdenes tenemos?')
                        composer.press('Enter')
                        listen = page.locator('.ax-actions .ai-listen').last
                        with page.expect_response(lambda response: response.url.endswith('/api/adi/speech')):
                            listen.click()
                        expect(listen).to_have_attribute('data-state', 'idle')
                        expect(listen).to_have_text('Escuchar')
                        page.evaluate("""() => {
                            const fetchReal = window.fetch;
                            window.adiSpeechRequests = 0;
                            window.adiSpeechAborts = 0;
                            window.fetch = (url, options) => {
                                if (url !== '/api/adi/speech') return fetchReal(url, options);
                                window.adiSpeechRequests++;
                                return new Promise((resolve, reject) => {
                                    options.signal.addEventListener('abort', () => {
                                        window.adiSpeechAborts++;
                                        reject(new DOMException('Cancelada', 'AbortError'));
                                    }, {once: true});
                                });
                            };
                        }""")
                        listen.click()
                        expect(listen).to_have_attribute('data-state', 'loading')
                        page.keyboard.press('Escape')
                        expect(listen).to_have_attribute('data-state', 'idle')
                        self.assertEqual(page.evaluate('[adiSpeechRequests, adiSpeechAborts]'), [1, 1])
                        listen.click()
                        expect(listen).to_have_attribute('data-state', 'loading')
                        composer.fill('Nueva consulta')
                        expect(listen).to_have_attribute('data-state', 'idle')
                        self.assertEqual(page.evaluate('[adiSpeechRequests, adiSpeechAborts]'), [2, 2])
                        composer.fill('')
                        listen.click()
                        expect(listen).to_have_attribute('data-state', 'loading')
                        mic = page.get_by_role('button', name='Dictar el mensaje')
                        mic.click()
                        page.get_by_role('button', name='Activar micrófono').click()
                        expect(mic).to_have_attribute('aria-pressed', 'true')
                        expect(status).to_have_text('Escuchando')
                        expect(listen).to_have_attribute('data-state', 'idle')
                        self.assertEqual(page.evaluate('[adiSpeechRequests, adiSpeechAborts]'), [3, 3])
                        page.clock.run_for(6500)
                        expect(mic).to_have_attribute('aria-pressed', 'false')
                        page.evaluate("adiRecognition.onresult({results:[[{transcript:'evento tardío'}]]})")
                        expect(composer).to_have_value('')
                        wav = BytesIO()
                        with wave.open(wav, 'wb') as audio:
                            audio.setparams((1, 1, 8000, 0, 'NONE', ''))
                            audio.writeframes(bytes([128]) * 160000)
                        sample = base64.b64encode(wav.getvalue()).decode('ascii')
                        page.evaluate("""audio => {
                            const fetchReal = window.fetch;
                            const NativeAudio = window.Audio;
                            window.Audio = function (src) {
                                window.adiTestAudio = new NativeAudio(src);
                                return window.adiTestAudio;
                            };
                            window.fetch = (url, options) => url === '/api/adi/speech'
                                ? Promise.resolve(Response.json({mime: 'audio/wav', audio}))
                                : fetchReal(url, options);
                        }""", sample)
                        listen.click()
                        expect(status).to_have_text('Hablando')
                        self.assertFalse(page.evaluate('adiTestAudio.paused'))
                        listen.click()
                        expect(listen).to_have_attribute('data-state', 'paused')
                        self.assertTrue(page.evaluate('adiTestAudio.paused'))
                        listen.click()
                        expect(status).to_have_text('Hablando')
                        self.assertFalse(page.evaluate('adiTestAudio.paused'))
                        page.keyboard.press('Escape')
                        expect(listen).to_have_attribute('data-state', 'idle')
                        self.assertTrue(page.evaluate("adiTestAudio.paused && !adiTestAudio.hasAttribute('src')"))
                    self.assertEqual(errors, [])
                    context.close()

if __name__ == '__main__':
    unittest.main()
