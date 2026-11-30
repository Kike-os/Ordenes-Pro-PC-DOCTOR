-- ADI Privacy Guard 2.0 · Enterprise Security & Consent Management (PCD-POL-ST-001 v1.1).
-- Solo crea tablas e índices nuevos (aditiva). Conserva historial 1.0; no altera aceptaciones previas.

CREATE TABLE IF NOT EXISTS privacy_consent_links (
 id INTEGER PRIMARY KEY,
 order_id INTEGER NOT NULL REFERENCES orders(id),
 client_id INTEGER REFERENCES clients(id),
 token_hash TEXT NOT NULL UNIQUE,
 status TEXT NOT NULL DEFAULT 'active'
  CHECK(status IN ('active','used','expired','revoked')),
 expires_at TEXT NOT NULL,
 created_by INTEGER REFERENCES users(id),
 created_at TEXT NOT NULL,
 revoked_at TEXT NOT NULL DEFAULT '',
 revoked_by INTEGER REFERENCES users(id),
 last_access_at TEXT NOT NULL DEFAULT '',
 access_count INTEGER NOT NULL DEFAULT 0,
 verified_at TEXT NOT NULL DEFAULT '',
 client_name_masked TEXT NOT NULL DEFAULT '',
 policy_version TEXT NOT NULL DEFAULT '',
 notes TEXT NOT NULL DEFAULT ''
);
CREATE INDEX IF NOT EXISTS privacy_consent_links_order
 ON privacy_consent_links(order_id, status, id);
CREATE INDEX IF NOT EXISTS privacy_consent_links_status
 ON privacy_consent_links(status, expires_at);

CREATE TABLE IF NOT EXISTS privacy_consent_attempts (
 id INTEGER PRIMARY KEY,
 link_id INTEGER NOT NULL REFERENCES privacy_consent_links(id),
 order_id INTEGER REFERENCES orders(id),
 attempt_type TEXT NOT NULL DEFAULT 'identity'
  CHECK(attempt_type IN ('identity','decision','revoke_request','access')),
 success INTEGER NOT NULL DEFAULT 0 CHECK(success IN (0,1)),
 ip_hash TEXT NOT NULL DEFAULT '',
 detail TEXT NOT NULL DEFAULT '',
 created_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS privacy_consent_attempts_link
 ON privacy_consent_attempts(link_id, id);

CREATE TABLE IF NOT EXISTS privacy_security_alerts (
 id INTEGER PRIMARY KEY,
 order_id INTEGER REFERENCES orders(id),
 client_id INTEGER REFERENCES clients(id),
 alert_type TEXT NOT NULL,
 severity TEXT NOT NULL DEFAULT 'medium'
  CHECK(severity IN ('info','low','medium','high','critical')),
 status TEXT NOT NULL DEFAULT 'open'
  CHECK(status IN ('open','acknowledged','resolved','dismissed')),
 title TEXT NOT NULL,
 detail TEXT NOT NULL DEFAULT '',
 meta_json TEXT NOT NULL DEFAULT '',
 created_at TEXT NOT NULL,
 updated_at TEXT NOT NULL,
 resolved_at TEXT NOT NULL DEFAULT '',
 resolved_by INTEGER REFERENCES users(id)
);
CREATE INDEX IF NOT EXISTS privacy_security_alerts_order
 ON privacy_security_alerts(order_id, status, id);
CREATE INDEX IF NOT EXISTS privacy_security_alerts_status
 ON privacy_security_alerts(status, severity, created_at);

CREATE TABLE IF NOT EXISTS privacy_auth_history (
 id INTEGER PRIMARY KEY,
 order_id INTEGER NOT NULL REFERENCES orders(id),
 authorization_id INTEGER REFERENCES order_privacy_authorizations(id),
 scope_key TEXT NOT NULL,
 previous_status TEXT NOT NULL DEFAULT '',
 new_status TEXT NOT NULL,
 source TEXT NOT NULL DEFAULT 'staff'
  CHECK(source IN ('staff','client_link','system','import','client_portal')),
 actor_id INTEGER REFERENCES users(id),
 actor_label TEXT NOT NULL DEFAULT '',
 purpose TEXT NOT NULL DEFAULT '',
 evidence_hash TEXT NOT NULL DEFAULT '',
 policy_version TEXT NOT NULL DEFAULT '',
 detail TEXT NOT NULL DEFAULT '',
 created_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS privacy_auth_history_order
 ON privacy_auth_history(order_id, scope_key, id);
