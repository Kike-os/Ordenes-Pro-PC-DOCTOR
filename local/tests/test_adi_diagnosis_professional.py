"""ADI 8.0: ficha profesional del diagnóstico. Evidencia obligatoria, sin autoaprobación y compatible sin migración 138."""
import unittest

import test_app
import app
import adi_lab

DETAILS = {'symptoms': 'No enciende', 'hypotheses': 'Hipótesis ficticia', 'recommended_tests': 'Prueba ficticia',
           'confidence': 'baja', 'confidence_reason': 'Solo se dispone del síntoma reportado.', 'limitations': 'Sin desmontaje.'}
BASE = {'action': 'diagnosis_submit', 'confirmed': 'Hallazgo', 'conclusion': 'Conclusión', 'pending_checks': ''}


class ProfessionalDiagnosisTests(unittest.TestCase):
    setUpClass = classmethod(test_app.SecurityTests.setUpClass.__func__)
    setUp, tearDown = test_app.SecurityTests.setUp, test_app.SecurityTests.tearDown
    request, login, order_data = test_app.SecurityTests.request, test_app.SecurityTests.login, test_app.SecurityTests.order_data

    def prepare(self):
        self.cookie, self.csrf = self.login()
        self.oid = self.request('/api/orders', self.order_data({'request_key': 'adi8-professional-order'}), cookie=self.cookie, csrf=self.csrf)['body']['id']
        self.path = '/api/orders/%d/adi-lab' % self.oid

    def post(self, body):
        return self.request(self.path, body, cookie=self.cookie, csrf=self.csrf)

    def propose(self, key, **changes):
        return self.post({**BASE, **DETAILS, 'request_key': key, **changes})

    def source(self, status='aprobado', visibility='tecnico'):
        with app.connect() as c:
            return c.execute("INSERT INTO adi_lab_knowledge(title,source,source_date,version,category,content,visibility,status,created_by,created_at) "
                             "VALUES ('Manual ficticio','Fabricante ficticio','2026-01-01','1','alimentacion','Contenido',?,?,?,?)",
                             (visibility, status, self.uid, '2026-01-01')).lastrowid

    def measure(self):
        self.assertEqual(self.post({'action': 'measure', 'point': 'Línea ficticia', 'value': '19.1', 'unit': 'V', 'conditions': 'Prueba', 'request_key': 'm1'})['status'], 201)

    def history(self):
        return self.request(self.path + '?diagnoses=1', cookie=self.cookie)['body']

    def test_confidence_and_expected_values_need_evidence(self):
        self.prepare()
        self.assertEqual(self.propose('k1', confidence='media')['status'], 400)
        self.assertEqual(self.propose('k1', confidence='alta')['status'], 400)
        self.assertEqual(self.propose('k1', confidence='total')['status'], 400)
        self.assertEqual(self.propose('k1', confidence_reason='corta')['status'], 400)
        self.assertEqual(self.propose('k1', expected_measurements='19 V en la entrada')['status'], 400)
        self.assertEqual(self.propose('k1', limitations='')['status'], 400)
        self.assertEqual(self.history()['rows'], [])  # ningún rechazo deja una propuesta a medias
        self.measure()
        self.assertEqual(self.propose('k1', confidence='alta')['status'], 400)
        source = self.source()
        made = self.propose('k1', confidence='alta', source_ids=str(source), expected_measurements='Según el manual ficticio')
        self.assertEqual(made['status'], 201, made)
        row = self.history()['rows'][0]['details']
        self.assertEqual((row['confidence'], row['evidence']['measurements'][0]['value'], row['evidence']['sources'][0]['id']), ('alta', '19.1', source))

    def test_sources_must_be_approved_visible_and_valid(self):
        self.prepare()
        pending, private = self.source('pendiente'), self.source(visibility='administrador')
        for value in (str(pending), '99999', '1;DROP', '1,', ','.join(['1'] * 13)):
            self.assertEqual(self.propose('k2', source_ids=value)['status'], 400, value)
        with app.connect() as c:
            c.execute("UPDATE users SET role='tecnico' WHERE id=?", (self.uid,))
        self.assertEqual(self.propose('k2', source_ids=str(private))['status'], 400)

    def test_idempotency_includes_the_professional_sheet(self):
        self.prepare()
        self.assertEqual(self.propose('k3')['status'], 201)
        self.assertEqual(self.propose('k3')['status'], 200)
        self.assertEqual(self.propose('k3', hypotheses='Otra')['status'], 409)
        self.assertEqual(self.post({**BASE, 'request_key': 'k3'})['status'], 409)
        self.assertEqual(len(self.history()['rows']), 1)

    def test_guardian_blocks_self_review_and_withdrawn_sources(self):
        self.prepare()
        source = self.source()
        did = self.propose('k4', source_ids=str(source), confidence='media')['body']['id']
        review = {'action': 'diagnosis_review', 'diagnosis_id': str(did), 'decision': 'aprobado', 'review_note': 'Revisado'}
        self.assertEqual(self.post(review)['status'], 403)
        with app.connect() as c:
            other = c.execute("INSERT INTO users(username,email,name,password_hash,role,created_at) VALUES ('otro','otro@example.invalid','Otro técnico',?,'tecnico',1)", (self.hash,)).lastrowid
            c.execute('UPDATE adi_lab_diagnoses SET created_by=? WHERE id=?', (other, did))
            c.execute("UPDATE adi_lab_knowledge SET status='sustituido' WHERE id=?", (source,))
        self.assertEqual(self.post(review)['status'], 409)
        with app.connect() as c:
            self.assertEqual(c.execute("SELECT COALESCE(findings,'') FROM orders WHERE id=?", (self.oid,)).fetchone()[0], '')
        self.assertEqual(self.post({**review, 'decision': 'devuelto'})['status'], 200)

    def test_previous_diagnoses_and_missing_migration_keep_working(self):
        self.prepare()
        self.assertEqual(self.post({**BASE, 'request_key': 'k5'})['status'], 201)
        self.assertIsNone(self.history()['rows'][0]['details'])
        with app.connect() as c:
            c.execute('DROP TABLE adi_lab_diagnosis_details')
        data = self.history()
        self.assertFalse(data['professional'])
        self.assertEqual(len(data['rows']), 1)
        self.assertEqual(self.post({**BASE, 'request_key': 'k6'})['status'], 201)
        self.assertEqual(self.propose('k7')['status'], 503)


if __name__ == '__main__':
    unittest.main()
