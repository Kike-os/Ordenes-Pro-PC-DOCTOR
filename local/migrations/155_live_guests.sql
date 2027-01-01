-- Entrar al Directo: turnos de los seguidores que piden participar por videollamada en las transmisiones en vivo.
-- Solo añade una tabla. El enlace de la videollamada no se guarda aquí (lo configura administración en system_state) y el identificador
-- privado del seguidor se guarda como huella SHA-256. Los turnos se borran solos a los 30 días.
-- Sin esta tabla, /directo muestra que no hay turnos abiertos y el resto del sistema funciona igual.
-- Reversión (antes de usarla): DROP TABLE live_guests.
CREATE TABLE IF NOT EXISTS live_guests (
 id INTEGER PRIMARY KEY,
 token_hash TEXT NOT NULL UNIQUE,
 request_hash TEXT NOT NULL UNIQUE,
 name TEXT NOT NULL,
 city TEXT NOT NULL,
 issue TEXT NOT NULL,
 status TEXT NOT NULL DEFAULT 'esperando' CHECK(status IN ('esperando','aceptado','atendido','descartado','retirado')),
 consent_at TEXT NOT NULL,
 created_at TEXT NOT NULL,
 seen_at TEXT NOT NULL,
 accepted_at TEXT NOT NULL DEFAULT '',
 closed_at TEXT NOT NULL DEFAULT '',
 staff_id INTEGER REFERENCES users(id)
);
CREATE INDEX IF NOT EXISTS live_guests_status ON live_guests(status,id);
