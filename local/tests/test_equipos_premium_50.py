"""Equipos Premium 5.0: indicadores reales, filtros por fabricante, estado y sin serie, tabla de 6 columnas alineadas y menú ⋮.
Base temporal y datos ficticios."""
import json
import re
import unittest
from http.server import ThreadingHTTPServer
from pathlib import Path
from threading import Thread
from urllib.parse import quote

import app
import test_app
app.os.environ.setdefault('LOGIN_CAPTCHA', 'off')
try:
    from playwright.sync_api import sync_playwright, expect
except ImportError:
    sync_playwright = None

SEED = [  # (marca, modelo, serie, tipo, cliente, cédula)
    ('HP', 'HP 24-dp0009la', '8CC130109R', 'escritorio', 'Verónica Prueba Guaras', '0100000017'),
    ('ASUS', 'ASUS TUF GAMING A15', 'S1NRCX02K062026', 'portatil', 'Jesús Prueba Mestanza', '0100000025'),
    ('Lenovo', 'Lenovo IdeaPad Flex 5', '', 'portatil', 'Elizabeth Prueba Yepez de los Ángeles Martínez Villacís', '0100000033'),
    ('Lenovo', 'ThinkPad T14', 'DUP-0001', 'portatil', 'Cliente Ficticio Uno', '0100000041'),
    ('Dell', 'Inspiron 15 3520 con nombre de modelo muy largo para comprobar el recorte', 'DUP-0001', 'portatil', 'Cliente Ficticio Dos', '0100000058'),
]


class Base(unittest.TestCase):
    setUpClass = classmethod(test_app.SecurityTests.setUpClass.__func__)
    setUp = test_app.SecurityTests.setUp
    tearDown = test_app.SecurityTests.tearDown
    login = test_app.SecurityTests.login
    request = test_app.SecurityTests.request
    order_data = test_app.SecurityTests.order_data

    def seed(self):
        cookie, csrf = self.login()
        ids = []
        for n, (brand, model, serial, kind, client, ident) in enumerate(SEED):
            data = self.order_data({'type': kind, 'brand': brand, 'model': model, 'serial': serial, 'problem': 'Falla ficticia %d' % n,
                                    'request_key': 'equipos-premium-50-order-%03d' % n, 'client': client, 'identification': ident})
            r = self.request('/api/orders', data, cookie=cookie, csrf=csrf)
            self.assertEqual(r['status'], 201, r)
            ids.append(r['body']['id'])
        with app.connect() as c:
            c.execute("UPDATE orders SET status='entregado' WHERE id=?", (ids[1],))
            c.execute("UPDATE orders SET status='presupuesto' WHERE id=?", (ids[0],))
            c.commit()
            devices = [r[0] for r in c.execute('SELECT device_id FROM orders ORDER BY id')]
        return cookie, csrf, ids, devices


class ApiTests(Base):
    def test_stats_filters_and_safety(self):
        cookie, _, ids, devices = self.seed()
        body = self.request('/api/devices', cookie=cookie)['body']
        st = body['stats']
        self.assertEqual(st['total'], len(set(devices)))
        self.assertEqual(st['no_serial'], 1)
        self.assertEqual(st['duplicates'], 2)          # la serie vacía no cuenta como repetida
        self.assertEqual(st['delivered'], 1)
        self.assertEqual(st['in_service'], st['total'] - 1)
        self.assertIn('Lenovo', body['brands'])
        q = lambda s: self.request('/api/devices?' + s, cookie=cookie)['body']
        self.assertEqual({r['brand'] for r in q('brand=lenovo')['rows']}, {'Lenovo'})
        self.assertEqual([r['id'] for r in q('state=delivered')['rows']], [devices[1]])
        self.assertEqual([r['last_status'] for r in q('state=presupuesto')['rows']], ['presupuesto'])
        self.assertEqual([r['serial'] for r in q('no_serial=1')['rows']], [''])
        self.assertEqual(q('state=active')['total'], st['in_service'])
        self.assertEqual(self.request('/api/devices?state=x%27--', cookie=cookie)['status'], 400)
        self.assertEqual(q('brand=' + quote("x' OR '1'='1"))['total'], 0)   # parámetro, nunca SQL
        # Los datos guardados no cambian: la marca duplicada solo se quita en pantalla.
        with app.connect() as c:
            self.assertEqual(c.execute('SELECT model FROM devices WHERE id=?', (devices[0],)).fetchone()[0], 'HP 24-dp0009la')
        self.assertEqual(self.request('/api/devices')['status'], 401)


@unittest.skipUnless(sync_playwright, 'Playwright no está instalado')
class BrowserTests(Base):
    def test_table_alignment_menu_and_responsive(self):
        cookie, _, ids, devices = self.seed()
        server = ThreadingHTTPServer(('127.0.0.1', 0), app.Handler)
        Thread(target=server.serve_forever, daemon=True).start()
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)
        base = 'http://127.0.0.1:%s' % server.server_port
        with sync_playwright() as p:
            if not Path(p.chromium.executable_path).is_file():
                self.skipTest('Chromium no está instalado')
            browser = p.chromium.launch()
            for width, height in ((1920, 1080), (1366, 768), (1280, 720), (820, 1180), (390, 844), (320, 640)):
                with self.subTest(width=width):
                    ctx = browser.new_context(viewport={'width': width, 'height': height}, reduced_motion='reduce')
                    name, value = cookie.split('=', 1)
                    ctx.add_cookies([{'name': name, 'value': value, 'url': base}])
                    page = ctx.new_page()
                    errors = []
                    page.on('pageerror', lambda e: errors.append(str(e)))
                    # Los 403 de /api/session/activity y /api/system/check vienen de reutilizar en el navegador una sesión creada por el cliente
                    # de pruebas (no dependen de este módulo); se vigilan los errores de JavaScript y cualquier fallo de /api/devices.
                    page.on('console', lambda m: m.type == 'error' and 'Failed to load resource' not in m.text and errors.append(m.text))
                    page.on('response', lambda r: r.status >= 400 and '/api/devices' in r.url and errors.append('HTTP %d %s' % (r.status, r.url)))
                    page.goto(base + '/#devices')
                    rows = page.locator('.dv-table tbody tr')
                    expect(rows).to_have_count(len(SEED))
                    names = rows.locator('.dv-device-text strong').all_inner_texts()
                    self.assertIn('HP 24-dp0009la', names)
                    self.assertIn('ASUS TUF Gaming A15', names)
                    self.assertIn('Lenovo IdeaPad Flex 5', names)
                    self.assertEqual(page.locator('.dv-noserial').count(), 1)
                    self.assertEqual(page.evaluate('document.documentElement.scrollWidth-innerWidth'), 0)
                    if width > 820:
                        self.assertEqual(page.locator('.dv-table thead th').all_inner_texts(), ['EQUIPO', 'SERIE', 'CLIENTE', 'ÓRDENES', 'ESTADO ACTUAL', 'ACCIONES'])
                        lefts = page.evaluate("()=>[...document.querySelectorAll('.dv-table tbody tr')].map(r=>[...r.cells].map(c=>Math.round(c.getBoundingClientRect().left)).join(','))")
                        self.assertEqual(len(set(lefts)), 1, lefts)       # columnas idénticas en todas las filas
                        heights = page.evaluate("()=>[...document.querySelectorAll('.dv-table tbody tr')].map(r=>Math.round(r.getBoundingClientRect().height))")
                        self.assertEqual(len(set(heights)), 1, heights)  # misma altura con o sin reingreso
                    # Menú ⋮: Reingresar solo para el equipo cuya última orden está entregada; Escape cierra y devuelve el foco.
                    delivered = page.locator('.dv-table tbody tr[data-id="%d"] .dv-more' % devices[1])
                    delivered.click()
                    expect(page.locator('.dv-menu')).to_be_visible()
                    expect(page.locator('.dv-menu')).to_contain_text('Reingresar equipo')
                    expect(page.locator('.dv-menu-item').first).to_be_focused()
                    box = page.locator('.dv-menu').bounding_box()
                    self.assertTrue(box['x'] >= 0 and box['x'] + box['width'] <= width and box['y'] >= 0 and box['y'] + box['height'] <= height, box)
                    page.keyboard.press('Escape')
                    expect(page.locator('.dv-menu')).to_have_count(0)
                    expect(delivered).to_be_focused()
                    page.locator('.dv-table tbody tr[data-id="%d"] .dv-more' % devices[0]).click()
                    expect(page.locator('.dv-menu')).not_to_contain_text('Reingresar equipo')
                    page.keyboard.press('Escape')
                    # Indicador «Sin serie» filtra; la búsqueda se aplica sola (300 ms) y conserva el foco.
                    page.locator('.dv-kpi', has_text='Sin serie').click()
                    expect(rows).to_have_count(1)
                    page.locator('.dv-clear').click()
                    expect(rows).to_have_count(len(SEED))
                    page.locator('.dv-search input').fill('DUP-0001')
                    expect(rows).to_have_count(2)
                    expect(page.locator('.dv-search input')).to_be_focused()
                    self.assertEqual(errors, [])
                    ctx.close()
            browser.close()


if __name__ == '__main__':
    unittest.main()
