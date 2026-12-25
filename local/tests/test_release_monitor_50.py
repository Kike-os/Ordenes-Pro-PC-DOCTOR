"""ADI Release Monitor Premium 5.0 · Enterprise Compact: ventana compacta, indicadores, diagnóstico de ADI y avisos.
Base temporal; las verificaciones son reales sobre esa base (no envían nada ni escriben fuera de ella)."""
import os
import unittest
from datetime import timedelta

from unittest.mock import patch

import app
import release_monitor
import stability
import test_app
from test_release_monitor import MAIL

try:
    from playwright.sync_api import sync_playwright, expect
except ImportError:  # pragma: no cover
    sync_playwright = None
import test_agenda_pro_30 as ap


def fail(c, now, code, hours=1):
    """Ejecución programada con resultados reales de la base temporal, marcando como fallida una comprobación (dato ficticio de prueba)."""
    results = [dict(r) for r in stability.run(c, now - timedelta(hours=hours + 1), 'manual', 'Persona de prueba')['results']]
    target = next(r for r in results if r['code'] == code)
    target.update(ok=False, status='error', detail='Fallo ficticio de prueba')
    return stability.finish(c, now - timedelta(hours=hours), 'programada', results, 10), target


def clean(c, now, hours):
    """Ejecución programada correcta (dato ficticio): los resultados reales de la base temporal con todas las comprobaciones superadas
    (en la base temporal el correo apunta a un servidor inexistente y falla de verdad)."""
    results = [dict(r, ok=True, status='ok') for r in stability.run(c, now - timedelta(hours=hours + 0.05), 'manual', 'Persona de prueba')['results']]
    return stability.finish(c, now - timedelta(hours=hours), 'programada', results, 10)


class MonitorApiTests(unittest.TestCase):
    setUpClass = classmethod(test_app.SecurityTests.setUpClass.__func__)
    setUp = test_app.SecurityTests.setUp
    tearDown = test_app.SecurityTests.tearDown
    request = test_app.SecurityTests.request
    login = test_app.SecurityTests.login

    def test_failed_and_critical_runs_notify_without_duplicates(self):
        now = app.reception_now()
        with patch.dict(app.os.environ, MAIL), app.connect() as c:
            stability.run(c, now - timedelta(hours=5), 'programada')
            version = stability.status(c, now)['version']
            noncritical = next(code for code, name, severity, _ in stability.checks(c) if severity != 'crítica')
            entry, _ = fail(c, now, noncritical)
            items = {i['key']: i for i in release_monitor.notifications(c, now)}
            key = 'release:failed:%s:%s' % (version, entry['at'])
            self.assertIn(key, items)
            self.assertEqual(items[key]['kind'], 'warning')
            self.assertEqual(items, {i['key']: i for i in release_monitor.notifications(c, now)})   # misma verificación, misma clave
            critical = next(code for code, name, severity, _ in stability.checks(c) if severity == 'crítica')
            entry2, _ = fail(c, now, critical, hours=0.5)
            items = {i['key']: i for i in release_monitor.notifications(c, now)}
            self.assertIn('release:critical:%s:%s' % (version, entry2['at']), items)
            self.assertNotIn(key, items)                                                         # solo la verificación más reciente
            clean(c, now, 0.1)
            self.assertFalse([k for k in (i['key'] for i in release_monitor.notifications(c, now)) if k.startswith(('release:failed', 'release:critical'))])
        cookie, _ = self.login()
        with patch.dict(app.os.environ, MAIL), app.connect() as c:
            fail(c, now, critical, hours=0.2)
        body = self.request('/api/notifications', cookie=cookie)['body']
        item = next(i for i in body['items'] if i['key'].startswith('release:critical:'))
        self.assertEqual((item['priority'], item['category']), ('critica', 'updates'))          # suena como alerta crítica

    def test_adi_diagnosis_explains_each_failure(self):
        cookie, _ = self.login()
        now = app.reception_now()
        with patch.dict(app.os.environ, MAIL), app.connect() as c:
            stability.run(c, now - timedelta(hours=3), 'programada')
            fail(c, now, 'backups')
        body = self.request('/api/system/release-monitor', cookie=cookie)['body']
        diag = next(d for d in body['diagnosis'] if d.get('code') == 'backups')
        self.assertTrue(diag['blocks'])
        self.assertIn(diag['level'], ('Crítica', 'Alta', 'Media'))
        self.assertIn('respaldo', diag['explanation'].lower())
        self.assertIn('Centro de Respaldos', diag['solution'])
        self.assertIn('Diagnóstico de ADI:', body['report'])
        linked = [i['code'] for i in body['detail_incidents'] if i.get('key') == 'check:backups' and i['status'] != 'resuelta']
        self.assertTrue(linked)                                                                  # AutoCare abrió su incidencia
        self.assertFalse([d for d in body['diagnosis'] if d['source'] == 'incidencia' and d['code'] in linked])   # unida a la prueba, sin repetir
        self.assertIn(linked[0], diag['impact'])
        with patch.dict(app.os.environ, MAIL), app.connect() as c:
            clean(c, now, 0.05)
        body = self.request('/api/system/release-monitor', cookie=cookie)['body']
        self.assertFalse([d for d in body['diagnosis'] if d['source'] == 'prueba' and d['blocks']])

    def test_timer_keeps_running_during_a_verification(self):
        now = app.reception_now()
        with patch.dict(app.os.environ, MAIL), app.connect() as c:
            stability.run(c, now - timedelta(hours=10), 'programada')
            before = stability.status(c, now)
            stability._save(c, 'stability_running', {'since': now.isoformat(timespec='seconds'), 'version': before['version']});c.commit()
            during = stability.status(c, now)
        self.assertEqual(during['state'], 'verifying')
        self.assertTrue(before['window_end'])
        self.assertEqual(during['window_end'], before['window_end'])                            # el cronómetro no se reinicia


@unittest.skipUnless(sync_playwright, 'Playwright no está instalado')
class MonitorUiTests(ap.AgendaNextTests):
    test_next_appointment_countdown_and_highlight = test_states_in_progress_and_soon = test_empty_state_and_responsive = None
    SHOTS = os.getenv('RM_CAPTURE_DIR')

    def runs(self, hours=(20, 10)):
        now = app.reception_now()
        with app.connect() as c:
            for h in hours:
                stability.run(c, now - timedelta(hours=h), 'programada')

    def open_monitor(self, browser, base, width=1366, height=768):
        context = browser.new_context(viewport={'width': width, 'height': height})
        name, value = self.cookie.split('=', 1)
        context.add_cookies([{'name': name, 'value': value, 'url': base}])
        page = context.new_page()
        page.errors = []
        page.on('pageerror', lambda e: page.errors.append(str(e)))
        page.goto(base + '/#home')
        chip = page.locator('#release-chip')
        expect(page.locator('#notify-toggle')).to_be_visible(timeout=15000)
        if chip.is_visible():
            chip.click()
        else:                                                                   # en móvil el indicador va dentro del menú
            page.evaluate("()=>loadStability().then(()=>stabilityDetails())")
        dialog = page.locator('dialog.rm-dialog')
        expect(dialog).to_be_visible(timeout=15000)
        expect(dialog.locator('.rm-block[data-key=adi]')).to_be_visible(timeout=15000)   # detalle de administración cargado
        page.wait_for_timeout(800)
        return context, page, dialog

    def test_compact_window_indicators_and_diagnosis(self):
        with patch.dict(app.os.environ, MAIL):
            self.runs()
        base = self.serve()
        with sync_playwright() as playwright:
            browser = playwright.chromium.launch()
            for w, h in ((1366, 768), (768, 1024), (390, 844), (320, 640)):
                with self.subTest(width=w):
                    context, page, dialog = self.open_monitor(browser, base, w, h)
                    geo = dialog.evaluate("""d=>{const r=d.getBoundingClientRect(),k=[...d.querySelectorAll('.rm-kpis li')].map(n=>n.getBoundingClientRect());
                        return {w:r.width,top:Math.round(r.top),kpis:k.length,cols:new Set(k.map(b=>Math.round(b.top))).size,over:d.scrollWidth>d.clientWidth+1,
                        timer:d.querySelector('.rm-count').textContent,sync:d.querySelector('.rm-sync-chip').textContent,
                        open:d.querySelector('.rm-block[data-key=adi]').open,heroBottom:d.querySelector('.rm-facts').getBoundingClientRect().bottom-r.top}}""")
                    self.assertEqual(geo['kpis'], 4)
                    self.assertFalse(geo['over'], geo)
                    self.assertRegex(geo['timer'], r'^\d{2}:\d{2}:\d{2}$')
                    self.assertIn('Sincronizado', geo['sync'])
                    self.assertTrue(geo['open'])                                    # el correo de la base temporal falla: ADI lo explica
                    expect(dialog.locator('.rm-diag li').first).to_contain_text('Posible solución')
                    if w == 1366:
                        self.assertEqual(geo['cols'], 1)                            # 4 indicadores en una sola fila
                        self.assertLess(geo['heroBottom'], 330, geo)                # estado, cronómetro, barra, indicadores y datos (antes ~400 px)
                        t1 = dialog.locator('.rm-count').inner_text()
                        page.wait_for_timeout(2100)
                        self.assertNotEqual(dialog.locator('.rm-count').inner_text(), t1)   # el cronómetro avanza en tiempo real
                    page.keyboard.press('Escape')
                    expect(dialog).to_be_hidden()
                    if self.SHOTS:
                        context2, page2, _ = self.open_monitor(browser, base, w, h)
                        page2.screenshot(path=os.path.join(self.SHOTS, 'despues-%d.png' % w))
                        context2.close()
                    self.assertEqual(page.errors, [])
                    context.close()
            browser.close()
