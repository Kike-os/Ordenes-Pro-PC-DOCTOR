-- ADI Notification Intelligence 3.0: ciclo de vida de las alertas operativas (activa → resuelta). Aditiva: no toca avisos, lecturas ni ocultos.
CREATE TABLE IF NOT EXISTS notification_alerts (
 id INTEGER PRIMARY KEY,
 base TEXT NOT NULL,
 audience TEXT NOT NULL CHECK(audience IN ('personal','administrador','correo')),
 category TEXT NOT NULL,
 priority TEXT NOT NULL CHECK(priority IN ('critica','alta','media','baja')),
 title TEXT NOT NULL,
 detail TEXT NOT NULL DEFAULT '',
 href TEXT NOT NULL DEFAULT '',
 first_seen TEXT NOT NULL,
 last_seen TEXT NOT NULL,
 missing_since TEXT NOT NULL DEFAULT '',
 resolved_at TEXT NOT NULL DEFAULT ''
);
CREATE UNIQUE INDEX IF NOT EXISTS notification_alerts_active ON notification_alerts(base) WHERE resolved_at='';
CREATE INDEX IF NOT EXISTS notification_alerts_resolved ON notification_alerts(resolved_at);
CREATE TRIGGER IF NOT EXISTS notification_alerts_no_delete BEFORE DELETE ON notification_alerts BEGIN SELECT RAISE(ABORT,'El historial de alertas no se elimina'); END;
CREATE TRIGGER IF NOT EXISTS notification_alerts_closed BEFORE UPDATE ON notification_alerts WHEN OLD.resolved_at<>'' BEGIN SELECT RAISE(ABORT,'Una alerta resuelta no se modifica'); END;
