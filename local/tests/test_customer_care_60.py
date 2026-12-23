"""Customer Care Center Premium 6.0 · fase 1 (docs/CUSTOMER-CARE-6.0.md). Base temporal, datos ficticios y API de Meta SIMULADA:
ningún mensaje real sale ni llega a clientes.

Cubre: un asesor interviene mientras ADI prepara la respuesta → ADI no envía y deja una sugerencia privada; la respuesta manual
silencia a ADI y queda registrada; Reactivar ADI; reapertura que respeta una solicitud humana abierta; «Gracias» tras el cierre no
reabre; un caso nuevo no desasigna al asesor; el cierre por inactividad lo aplica el servidor sin navegador (y no cierra si el cliente
espera al personal); reconciliación segura con simulación y confirmación; notas internas fuera del historial de la IA y del chat web."""
import unittest
from datetime import timedelta
from unittest.mock import patch

import test_whatsapp_identity as ident
import app
import adi
import support_sessions
import whatsapp_adi
import whatsapp_handoff as handoff

TITULAR = ident.TITULAR


class CustomerCare60Tests(ident.WhatsAppIdentityTests):
    def run(self, result=None):
        if not self._testMethodName.startswith('test_cc'):
            return result
        return super().run(result)

    def conv_id(self, sender=TITULAR):
        with app.connect() as c:
            return c.execute('SELECT conversation_id FROM whatsapp_conversations WHERE wa_number=?', (sender,)).fetchone()[0]

    def live(self, conv, **body):
        return self.request('/api/adi/live/%d' % conv, body, cookie=self.cookie, csrf=self.csrf)

    def conv(self, conv):
        with app.connect() as c:
            return c.execute('SELECT * FROM adi_conversations WHERE id=?', (conv,)).fetchone()

    def enable_auto_close(self):
        with app.connect() as c:
            cfg = support_sessions.settings(c)
            cfg['enabled'] = True
            c.execute('INSERT INTO system_state(key,value) VALUES (?,?) ON CONFLICT(key) DO UPDATE SET value=excluded.value',
                      (support_sessions.KEY, app.json.dumps(cfg)))
            c.commit()

    # 2 · El asesor responde mientras ADI genera: ADI no envía (sin respuestas simultáneas) y queda una sugerencia privada.
    def test_cc01_takeover_during_generation_cancels_adi_reply(self):
        self.say('Hola, ¿qué horario tienen?')
        conv = self.conv_id()
        state = {}

        def slow_reply(*args, **kwargs):
            got = self.live(conv, action='reply', message='Le atiendo yo, un momento por favor.')
            state['status'] = got['status']
            return 'Respuesta de ADI que ya no debe salir.'

        with patch.object(whatsapp_adi.adi, 'reply', side_effect=slow_reply):
            self.say('¿Y los sábados?')
        self.assertEqual(state['status'], 200)
        bodies = [s[3]['text']['body'] for s in self.meta.sends() if s[3].get('type') == 'text']
        self.assertIn('Le atiendo yo, un momento por favor.', bodies)
        self.assertNotIn('Respuesta de ADI que ya no debe salir.', bodies)
        with app.connect() as c:
            self.assertEqual(c.execute('SELECT mode FROM adi_conversations WHERE id=?', (conv,)).fetchone()['mode'], 'human')
            note = c.execute("SELECT content FROM adi_messages WHERE conversation_id=? AND author='adi' AND visibility='internal'", (conv,)).fetchone()
            self.assertIn('Sugerencia privada de ADI', note['content'])
            row = c.execute("SELECT status,detail FROM whatsapp_adi_inbound WHERE conversation_id=? ORDER BY received_at DESC,rowid DESC LIMIT 1", (conv,)).fetchone()
            self.assertEqual(row['status'], 'omitido')
            if support_sessions.installed(c):
                kinds = [r[0] for r in c.execute('SELECT kind FROM support_events WHERE conversation_id=?', (conv,))]
                self.assertIn('adi_silenciada', kinds)
                self.assertIn('atencion_humana', kinds)

    # 3–5 · Tras la respuesta manual ADI no vuelve a responder; «Reactivar ADI» devuelve el control.
    def test_cc02_manual_reply_silences_adi_until_resumed(self):
        self.say('Hola')
        conv = self.conv_id()
        self.assertEqual(self.live(conv, action='reply', message='Buenas tardes, le saluda el gerente.')['status'], 200)
        with patch.object(whatsapp_adi.adi, 'reply') as reply:
            self.assertEqual(self.say('Gracias, tengo otra consulta'), '')
            reply.assert_not_called()
        self.assertEqual(self.conv(conv)['assigned_to'] is not None, True)
        self.assertEqual(self.live(conv, action='resume')['status'], 200)
        self.assertEqual(self.say('¿Qué horario tienen?'), 'Respuesta general de ADI.')

    # 6 · Reapertura: con una solicitud humana abierta vuelve al personal, no a ADI.
    def test_cc03_reopen_keeps_human_request(self):
        self.say('ASESOR')
        conv = self.conv_id()
        self.assertEqual(self.live(conv, action='takeover')['status'], 200)
        with app.connect() as c:
            agent = c.execute('SELECT assigned_to FROM adi_conversations WHERE id=?', (conv,)).fetchone()[0]
            c.execute("UPDATE adi_conversations SET mode='closed',assigned_to=NULL WHERE id=?", (conv,))   # cierre por inactividad
            c.commit()
        with patch.object(whatsapp_adi.adi, 'reply') as reply:
            self.assertEqual(self.say('Sigo esperando el diagnóstico'), '')
            reply.assert_not_called()
        row = self.conv(conv)
        self.assertEqual((row['mode'], row['assigned_to']), ('human', agent))

    # 8 · «Gracias» o un emoji después del cierre se guardan sin reabrir ni responder.
    def test_cc04_ack_after_close_does_not_reopen(self):
        self.say('Hola')
        conv = self.conv_id()
        with app.connect() as c:
            c.execute("UPDATE adi_conversations SET mode='closed' WHERE id=?", (conv,))
            c.commit()
        before = len(self.meta.sends())
        with patch.object(whatsapp_adi.adi, 'reply') as reply:
            self.assertEqual(self.say('Muchas gracias!'), '')
            self.assertEqual(self.say('👍'), '')
            reply.assert_not_called()
        self.assertEqual(len(self.meta.sends()), before)
        self.assertEqual(self.conv(conv)['mode'], 'closed')
        with app.connect() as c:
            texts = [r[0] for r in c.execute("SELECT content FROM adi_messages WHERE conversation_id=? AND author='client'", (conv,))]
        self.assertIn('Muchas gracias!', texts)
        self.assertTrue(whatsapp_adi.is_ack('Listo'))
        self.assertTrue(whatsapp_adi.is_ack('entendido.'))
        self.assertFalse(whatsapp_adi.is_ack('Gracias, pero mi laptop no enciende'))
        self.assertFalse(whatsapp_adi.is_ack('ok?'.replace('?', ' cuánto cuesta')))
        # Una consulta real sí reabre la conversación con ADI.
        self.assertEqual(self.say('¿Cuánto cuesta un mantenimiento?'), 'Respuesta general de ADI.')

    # Un caso nuevo en una conversación con asesor no la desasigna.
    def test_cc05_new_case_keeps_assigned_advisor(self):
        self.say('Hola')
        conv = self.conv_id()
        self.assertEqual(self.live(conv, action='reply', message='Le atiendo yo.')['status'], 200)
        agent = self.conv(conv)['assigned_to']
        self.assertIsNotNone(agent)
        with app.connect() as c:
            c.execute("UPDATE adi_handoffs SET status='cerrada' WHERE conversation_id=?", (conv,))
            handoff.request(c, conv, self.now, 'Mensaje del cliente con un asesor', 'normal', [])
            c.commit()
        row = self.conv(conv)
        self.assertEqual((row['mode'], row['assigned_to']), ('human', agent))

    # 7–9, 12 y 14 · El servidor cierra por inactividad sin navegador; no cierra si el cliente espera al personal.
    def test_cc06_server_auto_close_and_waiting_customer(self):
        with app.connect() as c:
            if not support_sessions.installed(c):
                self.skipTest('migración 123 no disponible')
        self.enable_auto_close()
        self.say('Hola')                                 # el cliente escribe y ADI responde: se espera al cliente
        conv = self.conv_id()
        self.say('Hola', ident.STRANGER)
        other = self.conv_id(ident.STRANGER)
        with app.connect() as c:
            c.execute("UPDATE support_sessions SET last_activity_by='client' WHERE conversation_id=?", (other,))   # sin respuesta del personal
            c.commit()
            later = self.now + timedelta(seconds=support_sessions.settings(c)['idle_seconds'] + 60)
            result = support_sessions.sweep(c, later, force=True)
            c.commit()
            self.assertGreaterEqual(result['closed'], 1)
            s = support_sessions.session(c, conv)
            self.assertEqual((s['status'], s['close_kind']), ('cerrada', 'automatico'))
            self.assertEqual(s['effective_close_at'], s['expires_at'])                    # hora exacta aunque el barrido llegue tarde
            self.assertEqual(c.execute('SELECT mode FROM adi_conversations WHERE id=?', (conv,)).fetchone()['mode'], 'closed')
            self.assertEqual(support_sessions.session(c, other)['status'], 'activa')     # espera al personal: no se cierra
            self.assertGreater(c.execute('SELECT COUNT(*) FROM adi_messages WHERE conversation_id=?', (conv,)).fetchone()[0], 0)  # historial intacto
            timer = support_sessions.timer(c, other, later)
            self.assertTrue(timer['waiting_staff'])

    # Reconciliación: simulación, confirmación obligatoria, pasa al personal sin cerrar ni borrar.
    def test_cc07_reconcile_stuck_conversations_safely(self):
        with app.connect() as c:
            if not support_sessions.installed(c):
                self.skipTest('migración 123 no disponible')
        self.enable_auto_close()
        self.say('Hola')
        conv = self.conv_id()
        old = (self.now - timedelta(hours=30)).isoformat(timespec='seconds')
        with app.connect() as c:
            c.execute("UPDATE support_sessions SET last_activity_by='client',last_activity_at=?,expires_at=? WHERE conversation_id=?", (old, old, conv))
            c.execute("UPDATE adi_handoffs SET status='cerrada' WHERE conversation_id=?", (conv,))
            messages = c.execute('SELECT COUNT(*) FROM adi_messages WHERE conversation_id=?', (conv,)).fetchone()[0]
            c.commit()
        sim = self.request('/api/adi/live/settings', {'action': 'reconcile'}, cookie=self.cookie, csrf=self.csrf)
        self.assertEqual(sim['status'], 200, sim['body'])
        self.assertEqual(sim['body']['to_staff'], 1)
        self.assertFalse(sim['body']['applied'])
        bad = self.request('/api/adi/live/settings', {'action': 'reconcile', 'apply': True, 'confirm': 'si'}, cookie=self.cookie, csrf=self.csrf)
        self.assertEqual(bad['status'], 400)
        done = self.request('/api/adi/live/settings', {'action': 'reconcile', 'apply': True, 'confirm': 'RECONCILIAR'}, cookie=self.cookie, csrf=self.csrf)
        self.assertEqual(done['status'], 200, done['body'])
        with app.connect() as c:
            case = c.execute("SELECT * FROM adi_handoffs WHERE conversation_id=? AND status='pendiente'", (conv,)).fetchone()
            self.assertIsNotNone(case)
            self.assertEqual(c.execute('SELECT mode FROM adi_conversations WHERE id=?', (conv,)).fetchone()['mode'], 'human')
            self.assertEqual(support_sessions.session(c, conv)['status'], 'activa')
            self.assertEqual(c.execute('SELECT COUNT(*) FROM adi_messages WHERE conversation_id=?', (conv,)).fetchone()[0], messages)

    # 16 · Permisos: la reconciliación es solo de administración.
    def test_cc08_reconcile_requires_admin(self):
        got = self.request('/api/adi/live/settings', {'action': 'reconcile'}, cookie='', csrf='')
        self.assertIn(got['status'], (401, 403))

    # Privacidad: las notas internas no viajan a la IA ni aparecen en el chat web.
    def test_cc09_internal_notes_stay_private(self):
        with app.connect() as c:
            conv = c.execute("INSERT INTO adi_conversations(token_hash,mode,created_at,updated_at) VALUES (?,?,?,?)", (app.digest('token-web-cc09'), 'adi', 'x', 'x')).lastrowid
            c.execute("INSERT INTO adi_messages(conversation_id,author,content,created_at) VALUES (?,'client','Hola',?)", (conv, 'x'))
            c.execute("INSERT INTO adi_messages(conversation_id,author,visibility,content,created_at) VALUES (?,'operator','internal','NOTA-SECRETA-INTERNA',?)", (conv, 'x'))
            c.execute("INSERT INTO adi_messages(conversation_id,author,content,created_at) VALUES (?,'client','¿Siguen ahí?',?)", (conv, 'x'))
            c.commit()
            history = adi._history({'c': c, 'conversation_id': conv})
        self.assertNotIn('NOTA-SECRETA-INTERNA', str(history))
        got = self.request('/api/public/adi/message', {'message': '¿Qué horario tienen?'}, cookie='pcdoctor_adi=token-web-cc09')
        self.assertIn(got['status'], (200, 201), got['body'])
        self.assertNotIn('NOTA-SECRETA-INTERNA', str(got['body']))

    # Chat web: si un asesor toma la conversación mientras ADI genera, la respuesta no se publica.
    def test_cc10_web_takeover_during_generation(self):
        with app.connect() as c:
            conv = c.execute("INSERT INTO adi_conversations(token_hash,mode,created_at,updated_at) VALUES (?,?,?,?)", (app.digest('token-web-cc10'), 'adi', 'x', 'x')).lastrowid
            c.commit()

        def slow_reply(*args, **kwargs):
            self.assertEqual(self.live(conv, action='takeover')['status'], 200)
            return 'Respuesta web que ya no debe publicarse.'

        with patch.object(adi, 'reply', side_effect=slow_reply):
            got = self.request('/api/public/adi/message', {'message': 'Necesito ayuda con mi equipo'}, cookie='pcdoctor_adi=token-web-cc10')
        self.assertIn(got['status'], (200, 201), got['body'])
        self.assertNotIn('Respuesta web que ya no debe publicarse.', str(got['body']))
        with app.connect() as c:
            public = [r[0] for r in c.execute("SELECT content FROM adi_messages WHERE conversation_id=? AND visibility='public'", (conv,))]
            private = [r[0] for r in c.execute("SELECT content FROM adi_messages WHERE conversation_id=? AND visibility='internal'", (conv,))]
        self.assertNotIn('Respuesta web que ya no debe publicarse.', public)
        self.assertTrue(any('Respuesta web que ya no debe publicarse.' in p for p in private))


if __name__ == '__main__':
    unittest.main()
