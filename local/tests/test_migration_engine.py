"""ADI Database Guardian 5.0: motor autónomo de migraciones (base temporal y copia temporal de la carpeta de migraciones; datos
ficticios; nada se envía ni se emite)."""
import json
import shutil
import tempfile
import time
import unittest
from pathlib import Path

import app
import db_guardian
import db_migrations
import migration_engine as engine
import test_db_migrations

M115 = test_db_migrations.M115


class MigrationEngineTests(unittest.TestCase):
    setUpClass = classmethod(test_db_migrations.test_app.SecurityTests.setUpClass.__func__)
    request, login = test_db_migrations.DbMigrationsTests.request, test_db_migrations.DbMigrationsTests.login
    unapply_115, verified_backup = test_db_migrations.DbMigrationsTests.unapply_115, test_db_migrations.DbMigrationsTests.verified_backup

    def setUp(self):
        test_db_migrations.DbMigrationsTests.setUp(self)
        # Copia temporal de las migraciones: las pruebas agregan o alteran archivos sin tocar los reales.
        self.tmp = Path(tempfile.mkdtemp())
        shutil.copytree(db_migrations.ROOT / 'migrations', self.tmp / 'migrations')
        self.saved = (db_migrations.ROOT, db_guardian.MIGRATIONS, db_guardian.MANIFEST)
        db_migrations.ROOT, db_guardian.MIGRATIONS, db_guardian.MANIFEST = self.tmp, self.tmp / 'migrations', self.tmp / 'migrations' / 'MANIFEST.json'

    def tearDown(self):
        db_migrations.ROOT, db_guardian.MIGRATIONS, db_guardian.MANIFEST = self.saved
        shutil.rmtree(self.tmp, ignore_errors=True)
        test_db_migrations.DbMigrationsTests.tearDown(self)

    def add_migration(self, name, sql, authorize=True):
        path = self.tmp / 'migrations' / name
        path.write_text(sql, encoding='utf-8')
        if authorize:  # como al registrar una versión: entra al manifiesto con su checksum
            data = json.loads(db_guardian.MANIFEST.read_text(encoding='utf-8'))
            data[name] = db_guardian.checksum(path)
            db_guardian.MANIFEST.write_text(json.dumps(data), encoding='utf-8')
        return path

    def run_scheduled(self):
        with app.connect() as c:
            return engine.scheduled(c, app.reception_now(), 'prueba')

    def applied(self, name):
        with app.connect() as c:
            return bool(c.execute('SELECT 1 FROM migrations WHERE name=?', (name,)).fetchone())

    # ---- Detección y aplicación automática -----------------------------------------------------------------------------------------

    def test_aplica_sola_con_respaldo_simulacion_y_verificacion(self):
        self.unapply_115()
        self.verified_backup()
        record = self.run_scheduled()
        self.assertEqual(record['result'], 'correcta', record)
        self.assertEqual(record['applied'], [M115])
        self.assertEqual(record['verified'], [M115])
        self.assertTrue(record['sandbox']['ok'])
        self.assertEqual(record['financial']['changes'], [])
        self.assertEqual([s['ok'] for s in record['steps']], [True] * len(record['steps']))
        self.assertTrue(self.applied(M115))
        with app.connect() as c:
            self.assertEqual(db_migrations.pending(c)[0], [])  # el contador coincide con las registradas
            self.assertEqual(c.execute('SELECT result FROM migration_ledger WHERE name=?', (M115,)).fetchone()[0], 'aplicada y verificada')
        self.assertEqual(self.run_scheduled()['result'], 'sin_pendientes')  # idempotente: no repite ni llena el historial
        with app.connect() as c:
            self.assertEqual(len(engine.runs(c)), 1)

    def test_sin_respaldo_no_aplica_y_no_llena_el_historial(self):
        self.unapply_115()
        self.assertEqual(self.run_scheduled()['result'], 'sin_respaldo')
        self.assertEqual(self.run_scheduled()['result'], 'sin_respaldo')
        self.assertFalse(self.applied(M115))
        with app.connect() as c:
            items = engine.runs(c)
            self.assertEqual((len(items), items[0]['repeats']), (1, 2))
        self.verified_backup(hours_ago=30)  # respaldo demasiado antiguo
        self.assertEqual(self.run_scheduled()['result'], 'sin_respaldo')
        self.assertFalse(self.applied(M115))

    def test_modos_mantenimiento_y_supervisado_con_permisos_y_auditoria(self):
        self.unapply_115()
        self.verified_backup()
        cookie, csrf = self.login()
        change = lambda mode, reason='Cambio de prueba con motivo (ficticio)', **kw: self.request('/api/system/migrations/mode', {'mode': mode, 'reason': reason}, cookie=kw.get('cookie', cookie), csrf=kw.get('csrf', csrf))
        self.assertEqual(change('mantenimiento', reason='corto')['status'], 400)
        self.assertEqual(change('otro')['status'], 400)
        self.assertEqual(change('mantenimiento')['status'], 200)
        self.assertEqual(self.run_scheduled()['result'], 'suspendida')
        self.assertEqual(self.request('/api/system/migrations/run', {'confirm': 'APLICAR'}, cookie=cookie, csrf=csrf)['status'], 409)
        self.assertEqual(change('supervisado')['status'], 200)
        self.assertEqual(self.run_scheduled()['result'], 'pendiente_aprobacion')
        self.assertFalse(self.applied(M115))
        # En supervisado, administración la aplica con «Ejecutar ahora» (mismas validaciones).
        done = self.request('/api/system/migrations/run', {'confirm': 'APLICAR'}, cookie=cookie, csrf=csrf)
        self.assertEqual((done['status'], done['body']['result']['result']), (200, 'correcta'), done['body'])
        engine_state = self.request('/api/system/migrations/engine', cookie=cookie)['body']
        self.assertEqual(engine_state['mode']['mode'], 'supervisado')
        self.assertEqual([m['mode'] for m in engine_state['mode_log']], ['supervisado', 'mantenimiento'])
        with app.connect() as c:
            self.assertTrue(c.execute("SELECT 1 FROM audit WHERE action='migration_engine_mode'").fetchone())

    def test_permisos_solo_administracion(self):
        with app.connect() as c:
            c.execute("INSERT INTO users(username,email,name,password_hash,role,created_at) VALUES ('tecmig','tecmig@example.invalid','Técnico ficticio',?,'tecnico',0)", (self.hash,))
            c.commit()
        result = self.request('/api/login', {'login': 'tecmig', 'password': 'contraseña-segura-de-prueba'})
        cookie = result['cookie'].split(';')[0]
        csrf = self.request('/api/me', cookie=cookie)['body']['user']['csrf']
        for path in ('/api/system/migrations/engine', '/api/system/migrations/report.txt'):
            self.assertEqual(self.request(path, cookie=cookie)['status'], 403)
        for path, body in (('/api/system/migrations/run', {'confirm': 'APLICAR'}), ('/api/system/migrations/mode', {'mode': 'mantenimiento', 'reason': 'Intento de un técnico (ficticio)'}),
                           ('/api/system/migrations/approve', {'name': M115, 'confirm': 'APLICAR ' + M115})):
            self.assertEqual(self.request(path, body, cookie=cookie, csrf=csrf)['status'], 403)

    # ---- Versión autorizada, checksum, triggers y riesgo -----------------------------------------------------------------------------

    def test_trigger_de_validacion_se_aplica_solo_y_una_alterada_o_no_autorizada_no(self):
        self.verified_backup()
        self.add_migration('901_prueba_validacion.sql', "CREATE TABLE IF NOT EXISTS prueba_vales(id INTEGER PRIMARY KEY, monto INTEGER NOT NULL);\n"
                           "CREATE TRIGGER IF NOT EXISTS prueba_vales_limite BEFORE INSERT ON prueba_vales WHEN NEW.monto > (SELECT 100) "
                           "BEGIN SELECT RAISE(ABORT,'Supera el límite'); END;")
        record = self.run_scheduled()
        self.assertEqual(record['result'], 'correcta', record)
        with app.connect() as c:
            with self.assertRaises(Exception):  # el trigger quedó activo
                c.execute('INSERT INTO prueba_vales(monto) VALUES (500)')
        path = self.add_migration('902_prueba_alterada.sql', 'CREATE TABLE IF NOT EXISTS prueba_alterada(id INTEGER PRIMARY KEY);')
        path.write_text('CREATE TABLE IF NOT EXISTS prueba_alterada(id INTEGER PRIMARY KEY, x TEXT);', encoding='utf-8')  # cambió tras publicarse
        record = self.run_scheduled()
        self.assertIn(record['result'], ('requiere_aprobacion', 'bloqueada'))
        self.assertFalse(self.applied('902_prueba_alterada.sql'))
        path.unlink()
        self.add_migration('903_prueba_sin_manifiesto.sql', 'CREATE TABLE IF NOT EXISTS prueba_sin_manifiesto(id INTEGER PRIMARY KEY);', authorize=False)
        record = self.run_scheduled()
        self.assertEqual(record['result'], 'requiere_aprobacion')
        self.assertIn('manifiesto', record['detail'])
        self.assertFalse(self.applied('903_prueba_sin_manifiesto.sql'))

    def test_riesgo_medio_requiere_aprobacion_escrita_y_critico_nunca(self):
        self.verified_backup()
        self.add_migration('904_prueba_columna.sql', 'ALTER TABLE clients ADD COLUMN prueba_nota TEXT NOT NULL DEFAULT \'\';')
        self.assertEqual(self.run_scheduled()['result'], 'requiere_aprobacion')
        self.assertFalse(self.applied('904_prueba_columna.sql'))
        cookie, csrf = self.login()
        approve = lambda confirm: self.request('/api/system/migrations/approve', {'name': '904_prueba_columna.sql', 'confirm': confirm}, cookie=cookie, csrf=csrf)
        self.assertEqual(approve('APLICAR')['status'], 400)
        done = approve('APLICAR 904_prueba_columna.sql')
        self.assertEqual((done['status'], done['body']['result']['result']), (200, 'correcta'), done['body'])
        with app.connect() as c:
            self.assertIn('prueba_nota', {r[1] for r in c.execute('PRAGMA table_info(clients)')})
        self.add_migration('905_prueba_borrado.sql', 'DELETE FROM clients WHERE id=1;')
        record = self.run_scheduled()
        self.assertEqual(record['result'], 'requiere_aprobacion')
        self.assertEqual(approve('x')['status'], 404)  # 904 ya no está pendiente
        crit = self.request('/api/system/migrations/approve', {'name': '905_prueba_borrado.sql', 'confirm': 'APLICAR 905_prueba_borrado.sql'}, cookie=cookie, csrf=csrf)
        self.assertEqual(crit['status'], 409)
        self.assertIn('crítico', crit['body']['error'])
        # Una migración crítica pendiente sí es un fallo para el monitor de estabilidad; una de riesgo medio, solo advertencia.
        import stability
        saved, stability.ROOT = stability.ROOT, self.tmp
        try:
            with app.connect() as c:
                database = next(test for code, _, _, test in stability.checks(c) if code == 'database')
                with self.assertRaises(RuntimeError) as failure:
                    database()
                self.assertIn('905_prueba_borrado.sql', str(failure.exception))
                (self.tmp / 'migrations' / '905_prueba_borrado.sql').unlink()
                self.add_migration('910_prueba_columna2.sql', 'ALTER TABLE clients ADD COLUMN prueba_nota2 TEXT;')
                status, detail = database()
                self.assertEqual(status, 'warning')
                self.assertIn('requieren aprobación', detail)
        finally:
            stability.ROOT = saved

    def test_confirmacion_tolera_copiar_y_pegar_pero_exige_el_numero(self):
        n = '145_financial_delete_guards.sql'
        for ok in ('APLICAR 145', 'aplicar 145', ' `APLICAR 145_financial_delete_guards.sql` ', '«APLICAR 145_financial_delete_guards.sql»', 'APLICAR  145_financial_delete_guards'):
            self.assertTrue(engine.confirmed(ok, n), ok)
        for bad in ('APLICAR', 'APLICAR 144', '145', 'borrar 145', ''):
            self.assertFalse(engine.confirmed(bad, n), bad)
        import autocare
        cause, action = autocare.guide('database', '143 de 144 migraciones verificadas · requieren aprobación de administración en Sistema: 145_financial_delete_guards.sql')
        self.assertIn('responde bien', cause)
        self.assertIn('APLICAR 145', action)
        self.assertIn('no responde', autocare.guide('database', 'Sin conexión')[0])

    # ---- Fallos, reintentos, simultaneidad e interrupciones --------------------------------------------------------------------------

    def test_fallo_en_simulacion_no_toca_la_base_y_limita_reintentos(self):
        self.verified_backup()
        self.add_migration('906_prueba_rota.sql', 'CREATE TABLE IF NOT EXISTS prueba_rota(id INTEGER PRIMARY KEY);\nCREATE INDEX IF NOT EXISTS prueba_rota_x ON prueba_rota(no_existe);')
        for attempt in range(1, engine.MAX_AUTO_ATTEMPTS + 1):
            record = self.run_scheduled()
            self.assertEqual(record['result'], 'fallida', record)
        with app.connect() as c:
            self.assertFalse(c.execute("SELECT 1 FROM sqlite_master WHERE name='prueba_rota'").fetchone())  # la simulación no tocó la base real
            item = engine.queue(c)['items'][0]
            self.assertEqual(item['attempts'], engine.MAX_AUTO_ATTEMPTS)
            self.assertIn('ya no la reintenta', item['blockers'][0])
            inc = next(i for i in db_guardian._get(c, db_guardian.INC_KEY, []) if i['code'] == 'MIG-AUTO')
            self.assertEqual(inc['status'], 'intervencion')
        self.assertEqual(self.run_scheduled()['result'], 'requiere_aprobacion')  # ya no reintenta solo
        cookie, csrf = self.login()
        self.assertEqual(self.request('/api/system/migrations/retry', {'name': '906_prueba_rota.sql'}, cookie=cookie, csrf=csrf)['status'], 200)
        with app.connect() as c:
            self.assertEqual(engine.queue(c)['items'][0]['attempts'], 0)

    def test_fallo_al_aplicar_revierte_y_detiene_la_cola(self):
        self.verified_backup()
        self.add_migration('907_prueba_a.sql', 'CREATE TABLE IF NOT EXISTS prueba_a(id INTEGER PRIMARY KEY);')
        self.add_migration('908_prueba_b.sql', 'CREATE TABLE IF NOT EXISTS prueba_b(id INTEGER PRIMARY KEY);')
        original = engine.sandbox
        engine.sandbox = lambda c, names: {'ok': True, 'results': [], 'objects': 0, 'skipped': [], 'ms': 0}  # simula una base que difiere de la simulación
        real = db_migrations.apply_names

        def broken(c, names, owner, now, risks=('bajo',)):
            (self.tmp / 'migrations' / '908_prueba_b.sql').write_text('CREATE TABLE IF NOT EXISTS prueba_b(id INTEGER PRIMARY KEY);\nINSERT INTO tabla_inexistente VALUES (1);')
            return real(c, names, owner, now, risks=('bajo', 'medio'))
        db_migrations.apply_names = broken
        try:
            record = self.run_scheduled()
        finally:
            engine.sandbox, db_migrations.apply_names = original, real
        self.assertEqual(record['result'], 'fallida', record)
        self.assertEqual(record['applied'], ['907_prueba_a.sql'])
        with app.connect() as c:
            self.assertTrue(c.execute("SELECT 1 FROM sqlite_master WHERE name='prueba_a'").fetchone())
            self.assertFalse(c.execute("SELECT 1 FROM sqlite_master WHERE name='prueba_b'").fetchone())  # revertida entera
            self.assertFalse(c.execute("SELECT 1 FROM migrations WHERE name='908_prueba_b.sql'").fetchone())

    def test_ejecuciones_simultaneas_y_recuperacion_tras_interrupcion(self):
        self.unapply_115()
        self.verified_backup()
        with app.connect() as c:
            self.assertTrue(db_guardian.acquire(c, 'otra instancia', app.reception_now()))  # otra ejecución en curso
        record = self.run_scheduled()
        self.assertEqual(record['result'], 'omitida')
        self.assertFalse(self.applied(M115))
        with app.connect() as c:
            db_guardian.release(c)
            c.commit()
            # Una ejecución que quedó «en curso» por un reinicio se marca interrumpida y el motor continúa.
            db_guardian._set(c, engine.RUNS_KEY, [{'id': 'r-viejo', 'result': 'en_curso', 'epoch': time.time() - 3600, 'pending': [M115], 'trigger': 'programada'}])
            c.commit()
            self.assertEqual(engine.overview(c, app.reception_now())['runs'][0]['result'], 'interrumpida')
        self.assertEqual(self.run_scheduled()['result'], 'correcta')
        self.assertTrue(self.applied(M115))

    # ---- Financial Guardian e informe ------------------------------------------------------------------------------------------------

    def test_financial_guardian_detecta_cambios_en_datos_financieros(self):
        self.verified_backup()
        with app.connect() as c:
            cid = c.execute("INSERT INTO clients(name,phone) VALUES ('Cliente ficticio','0990000000')").lastrowid
            c.execute("INSERT INTO advances(code,client_id,method,amount_cents,paid_at,created_at) VALUES ('ANT-FG',?,'efectivo',2000,'2026-12-02','2026-12-02')", (cid,))
            c.commit()
            before = engine.financial_snapshot(c)
        self.assertEqual(before['advances'], {'count': 1, 'sum': 2000})
        # Los anticipos ya están protegidos por la base (no se modifican): un UPDATE así falla y se revierte entero.
        self.add_migration('909_prueba_financiera.sql', "UPDATE advances SET amount_cents=1 WHERE code='ANT-FG';")
        cookie, csrf = self.login()
        blocked = self.request('/api/system/migrations/approve', {'name': '909_prueba_financiera.sql', 'confirm': 'APLICAR 909_prueba_financiera.sql'}, cookie=cookie, csrf=csrf)
        self.assertEqual(blocked['body']['result']['result'], 'fallida')
        with app.connect() as c:
            self.assertEqual(engine.financial_snapshot(c)['advances'], {'count': 1, 'sum': 2000})
        (self.tmp / 'migrations' / '909_prueba_financiera.sql').unlink()
        # Una migración que agrega filas a una tabla financiera sin protección: se aplica (aprobada), pero el Financial Guardian lo detecta.
        self.add_migration('911_prueba_financiera.sql', "INSERT INTO invoice_sequences(environment,establishment,emission_point,doc_type,last_number) VALUES ('9','999','999','99',0);")
        with app.connect() as c:
            self.assertEqual(engine.queue(c)['items'][0]['risk'], 'alto')
            self.assertTrue(engine.queue(c)['items'][0]['financial'])
        done = self.request('/api/system/migrations/approve', {'name': '911_prueba_financiera.sql', 'confirm': 'APLICAR 911_prueba_financiera.sql'}, cookie=cookie, csrf=csrf)
        self.assertEqual(done['body']['result']['result'], 'revision', done['body'])
        self.assertTrue(done['body']['result']['financial']['changes'])
        with app.connect() as c:
            inc = next(i for i in db_guardian._get(c, db_guardian.INC_KEY, []) if i['code'] == 'MIG-FIN')
            self.assertEqual(inc['status'], 'intervencion')
        self.assertEqual(engine.financial_compare({'a': {'count': 1, 'sum': 5}}, {'a': {'count': 1, 'sum': 5}}), [])

    def test_informe_tecnico_sin_secretos(self):
        cookie, csrf = self.login()
        r = self.request('/api/system/migrations/report.txt', cookie=cookie)
        self.assertEqual(r['status'], 200)
        text = r['body'].decode('utf-8')
        self.assertIn('ADI Database Guardian 5.0', text)
        self.assertIn('ADI Financial Guardian 2.0', text)
        for secret in (cookie.split('=', 1)[-1], csrf, 'password', 'token', 'TURSO'):
            self.assertNotIn(secret, text)


if __name__ == '__main__':
    unittest.main()
