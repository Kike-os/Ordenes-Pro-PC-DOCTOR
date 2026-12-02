"""ADI Financial Management 5.0 · Fase 2: panel financiero con datos reales (base temporal, datos ficticios; nada se emite ni se cobra)."""
import unittest
from datetime import date

import app
import financial_dashboard as fd
import test_app

TODAY = date(2026, 12, 2)  # miércoles


class PeriodTests(unittest.TestCase):
    def test_periodos(self):
        cases = {'hoy': ('2026-12-02', '2026-12-02'), 'ayer': ('2026-12-01', '2026-12-01'), 'semana': ('2026-11-30', '2026-12-02'),
                 'mes': ('2026-12-01', '2026-12-02'), 'anterior': ('2026-11-01', '2026-11-30'), 'anio': ('2026-01-01', '2026-12-02')}
        for key, (a, b) in cases.items():
            start, end = fd.period_range(key, TODAY)
            self.assertEqual((start.isoformat(), end.isoformat()), (a, b), key)

    def test_rango_personalizado_y_invalido(self):
        start, end = fd.period_range('rango', TODAY, '2026-10-31', '2026-10-01')
        self.assertEqual((start.isoformat(), end.isoformat()), ('2026-10-01', '2026-10-31'))  # se ordena
        start, end = fd.period_range('rango', TODAY, 'x', '2026-10-01')
        self.assertEqual(start.isoformat(), '2026-12-01')  # inválido: mes en curso
        self.assertEqual(fd.period_range('anterior', date(2026, 1, 15))[0].isoformat(), '2025-12-01')


class FinancialDashboardTests(unittest.TestCase):
    setUpClass = classmethod(test_app.SecurityTests.setUpClass.__func__)
    setUp = test_app.SecurityTests.setUp
    tearDown = test_app.SecurityTests.tearDown
    request = test_app.SecurityTests.request
    login = test_app.SecurityTests.login

    def seed(self):
        now = app.reception_now()
        day = now.date().isoformat()
        stamp = now.isoformat(timespec='seconds')
        with app.connect() as c:
            cid = c.execute("INSERT INTO clients(name,phone,email) VALUES ('Cliente ficticio','0990000000','ficticio@example.invalid')").lastrowid
            for n, (status, cents) in enumerate((('pendiente', 1000), ('autorizado', 2500), ('rechazado', 9900), ('borrador', 700))):
                c.execute("INSERT INTO invoices(source_kind,source_id,status,environment,total_cents,issue_date,created_at,updated_at) VALUES ('orden',?,?,'1',?,?,?,?)",
                          (900000 + n, status, cents, day, stamp, stamp))
            c.execute("INSERT INTO advances(code,client_id,method,amount_cents,paid_at,created_at) VALUES ('ANT-F1',?,'efectivo',4000,?,?)", (cid, stamp, stamp))
            c.execute("INSERT INTO advances(code,client_id,method,amount_cents,paid_at,created_at,voided_at,void_reason) VALUES ('ANT-F2',?,'efectivo',600,?,?,?,'prueba')",
                      (cid, stamp, stamp, stamp))
            c.commit()

    def test_panel_con_datos_reales_y_solo_lectura(self):
        cookie, _ = self.login()
        self.seed()
        with app.connect() as c:
            before = c.total_changes, c.execute('SELECT COUNT(*),SUM(total_cents) FROM invoices').fetchone()[:]
        d = self.request('/api/invoicing/financial?period=hoy', cookie=cookie)['body']
        ip, td = d['in_period'], d['to_date']
        self.assertEqual(d['period']['key'], 'hoy')
        self.assertEqual(ip['gross_sales_cents'], 3500)               # pendiente + autorizada; sin rechazadas ni borradores
        self.assertEqual(ip['invoices']['rechazado'], 1)
        self.assertEqual(ip['advances_received'], {'count': 1, 'cents': 4000})   # el anulado no cuenta
        self.assertEqual(td['advances']['available'], {'count': 1, 'cents': 4000})
        self.assertFalse(ip['credit_notes']['available'])
        self.assertIn('AZUR', ip['credit_notes']['reason'])
        self.assertFalse(td['payable']['available'])                  # no se inventa un cero
        self.assertEqual(len(d['monthly']), 6)
        self.assertIn(d['fiscal']['level'], ('verde', 'amarillo', 'rojo', 'gris'))
        old = self.request('/api/invoicing/financial?period=rango&from=2001-01-01&to=2001-01-31', cookie=cookie)['body']
        self.assertEqual((old['in_period']['gross_sales_cents'], old['in_period']['advances_received']['cents']), (0, 0))
        self.assertEqual(old['to_date']['advances']['available']['cents'], 4000)  # el acumulado no depende del período
        with app.connect() as c:
            self.assertEqual(c.execute('SELECT COUNT(*),SUM(total_cents) FROM invoices').fetchone()[:], before[1])

    def test_solo_administracion(self):
        cookie, _ = self.login()
        with app.connect() as c:
            c.execute("UPDATE users SET role='tecnico' WHERE id=?", (self.uid,))
            c.commit()
        self.assertEqual(self.request('/api/invoicing/financial', cookie=cookie)['status'], 403)

    def test_tabla_ausente_no_rompe_el_panel(self):
        with app.connect() as c:
            c.execute('ALTER TABLE advances RENAME TO advances_fuera')
            try:
                d = fd.dashboard(c, app.reception_now(), 'mes')
            finally:
                c.execute('ALTER TABLE advances_fuera RENAME TO advances')
        self.assertIsNone(d['in_period']['advances_received'])
        self.assertIsNone(d['to_date']['advances'])


if __name__ == '__main__':
    unittest.main()
