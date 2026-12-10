-- PC-DOCTOR Privacy Center 2.0 (ADI Privacy Guard 2.0): versiones públicas de la política, trazabilidad del aviso de privacidad por
-- WhatsApp y preferencias de comunicación. Aditiva: no modifica tablas existentes. Reutiliza privacy_rights_requests (solicitudes),
-- privacy_audit_events (auditoría) y whatsapp_consents (BAJA/STOP). Los números se guardan como huella (HMAC) y enmascarados.
-- Ningún registro de estas tablas se elimina; una versión publicada no se modifica.

CREATE TABLE IF NOT EXISTS privacy_center_versions (
 id INTEGER PRIMARY KEY,
 version TEXT NOT NULL UNIQUE CHECK(length(version) BETWEEN 1 AND 20),
 title TEXT NOT NULL CHECK(length(title) BETWEEN 3 AND 160),
 changes TEXT NOT NULL DEFAULT '',
 content_json TEXT NOT NULL,
 content_hash TEXT NOT NULL,
 material INTEGER NOT NULL DEFAULT 0 CHECK(material IN (0,1)),
 requires_consent INTEGER NOT NULL DEFAULT 0 CHECK(requires_consent IN (0,1)),
 legal_review TEXT NOT NULL DEFAULT 'pendiente' CHECK(legal_review IN ('pendiente','revisada')),
 status TEXT NOT NULL DEFAULT 'borrador' CHECK(status IN ('borrador','publicada')),
 created_by INTEGER REFERENCES users(id),
 created_at TEXT NOT NULL,
 updated_at TEXT NOT NULL,
 published_by INTEGER REFERENCES users(id),
 published_at TEXT NOT NULL DEFAULT ''
);
CREATE INDEX IF NOT EXISTS privacy_center_versions_status ON privacy_center_versions(status, id);
CREATE TRIGGER IF NOT EXISTS privacy_center_versions_no_delete BEFORE DELETE ON privacy_center_versions
BEGIN SELECT RAISE(ABORT, 'Las versiones de la política no se eliminan.'); END;
CREATE TRIGGER IF NOT EXISTS privacy_center_versions_frozen BEFORE UPDATE ON privacy_center_versions WHEN OLD.status='publicada'
BEGIN SELECT RAISE(ABORT, 'Una versión publicada no se modifica: crea una versión nueva.'); END;

-- Estado por contacto: qué versión se le informó y cuándo. Evita avisos duplicados.
CREATE TABLE IF NOT EXISTS privacy_contact_state (
 recipient_hash TEXT PRIMARY KEY,
 channel TEXT NOT NULL DEFAULT 'whatsapp' CHECK(channel IN ('whatsapp','web')),
 phone_masked TEXT NOT NULL DEFAULT '',
 client_id INTEGER REFERENCES clients(id),
 contact_kind TEXT NOT NULL DEFAULT 'nuevo' CHECK(contact_kind IN ('nuevo','existente')),
 first_seen_at TEXT NOT NULL,
 notified_version TEXT NOT NULL DEFAULT '',
 notified_at TEXT NOT NULL DEFAULT '',
 pending_message TEXT NOT NULL DEFAULT '',
 last_choice TEXT NOT NULL DEFAULT '',
 last_choice_at TEXT NOT NULL DEFAULT '',
 updated_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS privacy_contact_state_version ON privacy_contact_state(notified_version);
CREATE INDEX IF NOT EXISTS privacy_contact_state_client ON privacy_contact_state(client_id);

-- Eventos independientes del aviso: enviado, entregado, leído, respuesta, fallido u omitido. Leído NO es consentimiento.
-- UNIQUE(meta_message_id,event) hace idempotente el webhook (Meta reintenta los mismos estados).
CREATE TABLE IF NOT EXISTS privacy_notice_events (
 id INTEGER PRIMARY KEY,
 recipient_hash TEXT NOT NULL,
 channel TEXT NOT NULL DEFAULT 'whatsapp',
 client_id INTEGER REFERENCES clients(id),
 policy_version TEXT NOT NULL DEFAULT '',
 notice_kind TEXT NOT NULL DEFAULT 'bienvenida' CHECK(notice_kind IN ('bienvenida','actualizacion','consulta')),
 event TEXT NOT NULL CHECK(event IN ('enviado','entregado','leido','respuesta','fallido','omitido')),
 meta_message_id TEXT,
 related_message_id TEXT NOT NULL DEFAULT '',
 purpose TEXT NOT NULL DEFAULT '',
 legal_basis TEXT NOT NULL DEFAULT '',
 detail TEXT NOT NULL DEFAULT '',
 created_at TEXT NOT NULL,
 UNIQUE(meta_message_id, event)
);
CREATE INDEX IF NOT EXISTS privacy_notice_events_recipient ON privacy_notice_events(recipient_hash, id);
CREATE INDEX IF NOT EXISTS privacy_notice_events_event ON privacy_notice_events(event, id);
CREATE TRIGGER IF NOT EXISTS privacy_notice_events_no_delete BEFORE DELETE ON privacy_notice_events
BEGIN SELECT RAISE(ABORT, 'Los eventos de privacidad no se eliminan.'); END;
CREATE TRIGGER IF NOT EXISTS privacy_notice_events_no_update BEFORE UPDATE ON privacy_notice_events
BEGIN SELECT RAISE(ABORT, 'Los eventos de privacidad no se modifican.'); END;

-- Preferencias y consentimientos específicos (registro inmutable: la decisión vigente es la más reciente por contacto y finalidad).
CREATE TABLE IF NOT EXISTS privacy_communication_preferences (
 id INTEGER PRIMARY KEY,
 recipient_hash TEXT NOT NULL,
 phone_masked TEXT NOT NULL DEFAULT '',
 client_id INTEGER REFERENCES clients(id),
 channel TEXT NOT NULL DEFAULT 'whatsapp' CHECK(channel IN ('whatsapp','correo')),
 purpose TEXT NOT NULL CHECK(purpose IN ('avisos_servicio','publicidad')),
 decision TEXT NOT NULL CHECK(decision IN ('aceptado','rechazado','revocado')),
 source TEXT NOT NULL CHECK(source IN ('presencial','telefono','mensaje','formulario','baja','solicitud')),
 policy_version TEXT NOT NULL DEFAULT '',
 legal_basis TEXT NOT NULL DEFAULT '',
 detail TEXT NOT NULL DEFAULT '',
 recorded_at TEXT NOT NULL,
 actor_id INTEGER REFERENCES users(id)
);
CREATE INDEX IF NOT EXISTS privacy_communication_preferences_recipient ON privacy_communication_preferences(recipient_hash, purpose, id);
CREATE INDEX IF NOT EXISTS privacy_communication_preferences_client ON privacy_communication_preferences(client_id, id);
CREATE TRIGGER IF NOT EXISTS privacy_communication_preferences_no_delete BEFORE DELETE ON privacy_communication_preferences
BEGIN SELECT RAISE(ABORT, 'Las preferencias registradas no se eliminan.'); END;
CREATE TRIGGER IF NOT EXISTS privacy_communication_preferences_no_update BEFORE UPDATE ON privacy_communication_preferences
BEGIN SELECT RAISE(ABORT, 'Las preferencias registradas no se modifican.'); END;
