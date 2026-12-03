-- ADI Financial Management 5.0 · Caja: reapertura autorizada (decisión de administración, 02/12/2026).
-- Aditiva. El cierre original no se modifica ni se elimina: la reapertura continúa en una sesión nueva vinculada, con motivo,
-- autorización y fecha. Cada cierre se reabre una sola vez y una reapertura no se modifica ni se elimina.
CREATE TABLE IF NOT EXISTS cash_session_reopenings (
 id INTEGER PRIMARY KEY,
 session_id INTEGER NOT NULL UNIQUE REFERENCES cash_sessions(id),
 new_session_id INTEGER NOT NULL UNIQUE REFERENCES cash_sessions(id),
 reason TEXT NOT NULL CHECK(length(reason) BETWEEN 15 AND 300),
 authorized_by INTEGER NOT NULL REFERENCES users(id),
 request_key TEXT UNIQUE,
 created_at TEXT NOT NULL
);
CREATE TRIGGER IF NOT EXISTS cash_session_reopenings_fixed BEFORE UPDATE ON cash_session_reopenings BEGIN SELECT RAISE(ABORT,'Una reapertura de caja no se modifica'); END;
CREATE TRIGGER IF NOT EXISTS cash_session_reopenings_no_delete BEFORE DELETE ON cash_session_reopenings BEGIN SELECT RAISE(ABORT,'Una reapertura de caja no se elimina'); END;
