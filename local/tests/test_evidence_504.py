"""HTTP 504 al subir evidencias (v1.30.7). Base temporal y datos ficticios: nada se envía.
Causa: al abrir cada carga, la limpieza de cargas abandonadas recorría toda la tabla order_uploads y leía las miniaturas de todas las
evidencias (status y created_at van después de la miniatura en cada fila). Ahora sale solo del índice (order_id,status)."""
import base64
import hashlib
import json
import unittest
from datetime import timedelta

import test_followup_evidence as fe
import app
import order_evidence

KB, MB = 1024, 1024 * 1024


class Evidence504Tests(fe.FollowupEvidenceTests):
    def test_limpieza_y_autocare_no_leen_miniaturas(self):
        with app.connect() as c:
            plan = ' '.join(r[-1] for r in c.execute('EXPLAIN QUERY PLAN ' + order_evidence.PENDING_IDS))
            self.assertIn('COVERING INDEX order_uploads_order', plan)
            import autocare_checks, inspect
            self.assertIn('INDEXED BY order_uploads_order', inspect.getsource(autocare_checks.files))

    def test_tamanos_y_formatos_sin_duplicados(self):
        cookie, csrf, post, order = self.paid_order(10500, pay=False)
        oid = order['id']
        cases = [(fe.JPEG, 100 * KB, 'a.jpg'), (fe.PNG, 500 * KB, 'b.png'), (fe.WEBP, 1 * MB, 'c.webp'), (fe.JPEG, 2 * MB, 'd.jpg'), (fe.PNG, 5 * MB, 'e.png')]
        tokens = []
        for head, size, name in cases:
            raw = fe.blob(head, size)
            done, token = self.upload(post, oid, raw, name=name)
            self.assertEqual(done['status'], 200, (name, done['body']))
            self.assertEqual(done['body']['sha256'], hashlib.sha256(raw).hexdigest())
            # Reintentos tras un timeout: repetir la última parte y el cierre no duplica ni cambia nada.
            last = (len(raw) - 1) // order_evidence.PART_BYTES
            again = post('/api/orders/%d/uploads' % oid, action='part', token=token, index=str(last), data=base64.b64encode(raw[last * order_evidence.PART_BYTES:]).decode())
            self.assertIn(again['status'], (200, 409))
            self.assertEqual(post('/api/orders/%d/uploads' % oid, action='finish', token=token, thumb=fe.THUMB)['body']['sha256'], done['body']['sha256'])
            tokens.append(token)
        with app.connect() as c:
            ids = [c.execute('SELECT id FROM order_uploads WHERE token=?', (t,)).fetchone()[0] for t in tokens]
            for uid, (head, size, name) in zip(ids, cases):
                parts = c.execute('SELECT COUNT(*) FROM order_upload_parts WHERE upload_id=?', (uid,)).fetchone()[0]
                self.assertEqual(parts, -(-size // order_evidence.PART_BYTES), name)  # sin partes duplicadas
        # Se guardan las cinco como evidencias (3 por seguimiento según el límite por defecto: dos seguimientos).
        r1 = self.save(post, oid, [{'upload': t, 'visible': '1', 'filename': 'Placa %d' % i} for i, t in enumerate(tokens[:3])], 'evidencia-504-000001')
        r2 = self.save(post, oid, [{'upload': t, 'visible': '0'} for t in tokens[3:]], 'evidencia-504-000002')
        self.assertEqual((r1['status'], r2['status']), (201, 201), (r1['body'], r2['body']))
        with app.connect() as c:
            files = c.execute('SELECT upload_id,visible_to_client,name FROM order_followup_files WHERE order_id=? AND upload_id IS NOT NULL ORDER BY id', (oid,)).fetchall()
        self.assertEqual([f[0] for f in files], ids)  # cada archivo una sola vez y asociado a su orden
        self.assertEqual([f[1] for f in files], [1, 1, 1, 0, 0])  # «Visible para el cliente» respetado
        self.assertRegex(files[0][2], r'^Placa[-_ ]0')  # nombre personalizado respetado
        # Volver a guardar el mismo archivo no crea otra evidencia.
        self.assertNotEqual(self.save(post, oid, [{'upload': tokens[0], 'visible': '1'}], 'evidencia-504-000003')['status'], 201)

    def test_limpieza_borra_abandonadas_y_conserva_evidencias(self):
        cookie, csrf, post, order = self.paid_order(10500, pay=False)
        oid = order['id']
        kept, kept_tok = self.upload(post, oid, fe.blob(fe.JPEG, 50 * KB), name='usada.jpg')
        self.assertEqual(self.save(post, oid, [{'upload': kept_tok, 'visible': '1'}], 'evidencia-504-000004')['status'], 201)
        old, old_tok = self.upload(post, oid, fe.blob(fe.JPEG, 50 * KB), name='abandonada.jpg')
        fresh, fresh_tok = self.upload(post, oid, fe.blob(fe.JPEG, 50 * KB), name='reciente.jpg')
        with app.connect() as c:
            past = (app.reception_now() - timedelta(hours=30)).isoformat(timespec='seconds')
            c.execute('UPDATE order_uploads SET created_at=? WHERE token IN (?,?)', (past, old_tok, kept_tok))
            c.commit()
        raw = fe.blob(fe.PNG, 10 * KB)  # abrir otra carga dispara la limpieza
        self.assertEqual(post('/api/orders/%d/uploads' % oid, action='start', name='x.png', size=str(len(raw)), sha256=hashlib.sha256(raw).hexdigest())['status'], 200)
        with app.connect() as c:
            alive = {r[0] for r in c.execute('SELECT token FROM order_uploads WHERE token IN (?,?,?)', (kept_tok, old_tok, fresh_tok))}
        self.assertEqual(alive, {kept_tok, fresh_tok})  # la abandonada (>24 h) se limpia; la evidencia guardada y la reciente se conservan


if __name__ == '__main__':
    unittest.main()
