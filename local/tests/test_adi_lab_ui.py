"""Laboratorio ADI 8.0: pestañas, indicadores y conservación de datos en Chromium. Base temporal y datos ficticios."""
from http.server import ThreadingHTTPServer
import os
from threading import Thread
import unittest
from uuid import uuid4

import app
import test_app

try:
    from playwright.sync_api import sync_playwright, expect
except ImportError:
    sync_playwright = None

TABS = ['Diagnóstico', 'Visión', 'Mediciones', 'BIOS y UEFI', 'Conocimiento', 'Validación']


@unittest.skipUnless(sync_playwright, 'Playwright no está instalado')
class AdiLabUiTests(unittest.TestCase):
    setUpClass = classmethod(test_app.SecurityTests.setUpClass.__func__)
    setUp, tearDown = test_app.SecurityTests.setUp, test_app.SecurityTests.tearDown
    request, login, order_data = test_app.SecurityTests.request, test_app.SecurityTests.login, test_app.SecurityTests.order_data

    def test_tabs_indicators_and_drafts(self):
        cookie, csrf = self.login()
        oid = self.request('/api/orders', self.order_data({'request_key': str(uuid4()), 'brand': 'HP', 'model': 'ProBook'}), cookie=cookie, csrf=csrf)['body']['id']
        code = self.request('/api/orders/%d' % oid, cookie=cookie)['body']['order']['code']
        server = ThreadingHTTPServer(('127.0.0.1', 0), app.Handler)
        Thread(target=server.serve_forever, daemon=True).start()
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)
        base = f'http://127.0.0.1:{server.server_port}'
        app.os.environ['APP_URL'] = base  # setUp restaura el entorno al terminar
        shots = os.getenv('LAB_CAPTURE_DIR')
        with sync_playwright() as playwright:
            browser = playwright.chromium.launch()
            for index, (width, height) in enumerate(((1280, 900), (768, 1024), (390, 844), (320, 640))):
                with self.subTest(width=width):
                    context = browser.new_context(viewport={'width': width, 'height': height}, reduced_motion='reduce')
                    name, value = cookie.split('=', 1)
                    context.add_cookies([{'name': name, 'value': value, 'url': base}])
                    page = context.new_page()
                    errors = []
                    page.on('pageerror', lambda error: errors.append(str(error)))
                    page.goto(base + '/')
                    page.wait_for_load_state('networkidle')
                    page.evaluate('([id,code])=>adiLabDialog({id,code})', [oid, code])
                    dialog = page.get_by_role('dialog', name='Laboratorio ADI')
                    expect(dialog.locator('.adi-lab-order')).to_contain_text(code)
                    tabs = dialog.get_by_role('tab')
                    self.assertEqual(tabs.all_inner_texts(), TABS)
                    expect(dialog.get_by_role('tabpanel')).to_have_count(1)
                    chips = dialog.locator('.adi-lab-chips')
                    expect(chips).not_to_contain_text('Consultando')
                    expect(chips).to_contain_text('Sin consultar')  # aún no se pidieron fuentes: no se afirma evidencia
                    for label in TABS:
                        dialog.get_by_role('tab', name=label).click()
                        expect(dialog.get_by_role('tabpanel')).to_have_attribute('aria-labelledby', dialog.get_by_role('tab', selected=True).get_attribute('id'))
                        box = dialog.evaluate("d=>{const s=d.querySelector('.adi-lab-scroll');return [d.scrollWidth-d.clientWidth,s.scrollWidth-s.clientWidth,d.scrollHeight-d.clientHeight,s.clientHeight]}")
                        spill = dialog.evaluate("d=>[...d.querySelectorAll('.adi-lab-pane:not([hidden]) :is(.adi-lab-form,.adi-lab-tool,.adi-lab-body,.adi-lab-results,.adi-lab-document)')].filter(n=>n.scrollHeight>n.clientHeight+1).map(n=>n.className)")
                        self.assertEqual(spill, [], label)  # ningún bloque se superpone al siguiente
                        self.assertLessEqual(box[0], 0, label)
                        self.assertLessEqual(box[1], 0, label)
                        self.assertLessEqual(box[2], 0, label)  # una sola región desplazable
                        self.assertGreater(box[3], 150, label)
                        if shots:
                            page.screenshot(path=os.path.join(shots, f'lab-{width}-{TABS.index(label)}.png'))
                    expect(chips).to_contain_text('Sin validar' if index == 0 else '1 pendiente')
                    row = dialog.evaluate("d=>{const t=d.querySelector('.adi-lab-tabs');return [t.scrollWidth-t.clientWidth,Math.max(...[...d.querySelectorAll('.adi-lab-tab')].map(n=>n.offsetHeight))]}")
                    if width >= 768:  # en tableta y escritorio se ven las seis pestañas sin desplazar
                        self.assertLessEqual(row[0], 0)
                    else:
                        self.assertGreaterEqual(row[1], 44)  # área táctil
                    # Teclado: flechas, Inicio y Fin con foco itinerante.
                    dialog.get_by_role('tab', name='Diagnóstico').focus()
                    page.keyboard.press('ArrowLeft')
                    expect(dialog.get_by_role('tab', name='Validación')).to_be_focused()
                    page.keyboard.press('Home')
                    page.keyboard.press('ArrowRight')
                    expect(dialog.get_by_role('tab', name='Visión')).to_be_focused()
                    self.assertEqual(dialog.locator('[role=tab][tabindex="0"]').count(), 1)
                    # Lo escrito se conserva al cambiar de pestaña.
                    dialog.get_by_role('tab', name='Mediciones').click()
                    dialog.get_by_label('Punto de medición').fill('Línea ficticia')
                    dialog.get_by_role('tab', name='Validación').click()
                    dialog.get_by_role('tab', name='Mediciones').click()
                    expect(dialog.get_by_label('Punto de medición')).to_have_value('Línea ficticia')
                    dialog.get_by_label('Valor', exact=True).fill('19.1')
                    dialog.get_by_label('Condiciones').fill('Prueba ficticia')
                    dialog.get_by_role('button', name='Guardar medición').click()
                    expect(dialog.get_by_role('status')).to_have_text('Medición registrada.')
                    expect(dialog.get_by_role('status')).to_have_class(__import__('re').compile('success'))
                    total = len(self.request('/api/orders/%d/adi-lab' % oid, cookie=cookie)['body']['measurements'])
                    expect(chips).to_contain_text(f'{total} registrada')
                    expect(dialog.get_by_role('tabpanel')).to_contain_text('Línea ficticia · 19.1 V')
                    # La consulta de fuentes sin evidencia se informa como tal.
                    dialog.get_by_role('tab', name='Diagnóstico').click()
                    dialog.get_by_role('button', name='Preparar borrador').click()
                    expect(chips).to_contain_text('Sin evidencia')
                    expect(dialog.get_by_role('tabpanel')).to_contain_text('No hay evidencia aprobada para esta consulta.')
                    # Una propuesta propia queda pendiente y no puede autoaprobarse.
                    if index == 0:
                        dialog.get_by_role('tab', name='Validación').click()
                        expect(dialog.get_by_label('Síntomas registrados')).to_have_value('No enciende')  # lo reportado en la orden
                        dialog.get_by_label('Hipótesis de falla').fill('Hipótesis ficticia')
                        dialog.get_by_label('Pruebas recomendadas').fill('Prueba ficticia')
                        dialog.get_by_label('Nivel de confianza').select_option('alta')
                        dialog.get_by_label('Justificación de la confianza').fill('Justificación ficticia suficiente')
                        dialog.get_by_label('Advertencias y limitaciones').fill('Limitación ficticia')
                        dialog.get_by_label('Hallazgos confirmados').fill('Hallazgo ficticio')
                        dialog.get_by_label('Conclusión técnica').fill('Conclusión ficticia')
                        dialog.get_by_role('button', name='Enviar a revisión').click()
                        expect(dialog.get_by_role('status')).to_contain_text('confianza alta requiere')
                        expect(dialog.get_by_role('status')).not_to_have_class(__import__('re').compile('success'))
                        dialog.get_by_label('Nivel de confianza').select_option('media')
                        dialog.get_by_role('button', name='Enviar a revisión').click()
                        expect(chips).to_contain_text('1 pendiente')
                        dialog.get_by_text('Ficha profesional').click()
                        expect(dialog.get_by_role('tabpanel')).to_contain_text('Limitación ficticia')
                        if shots:
                            page.screenshot(path=os.path.join(shots, f'ficha-{width}.png'))
                        expect(dialog.get_by_role('tabpanel')).to_contain_text('Hallazgo ficticio')
                        expect(dialog.get_by_role('button', name='Aprobar y actualizar diagnóstico')).to_have_count(0)
                    self.assertEqual(errors, [])
                    page.keyboard.press('Escape')
                    expect(page.locator('dialog.adi-lab-dialog')).to_have_count(0)
                    context.close()
            browser.close()


if __name__ == '__main__':
    unittest.main()
