-- ADI Privacy Guard 1.0 · protección de datos personales y confidencialidad (PCD-POL-ST-001 v1.1).
-- Solo crea tablas e índices nuevos (aditiva). Conserva historial; no altera aceptaciones previas.

CREATE TABLE IF NOT EXISTS privacy_policy_versions (
 id TEXT PRIMARY KEY,
 code TEXT NOT NULL,
 version TEXT NOT NULL,
 effective_date TEXT NOT NULL,
 title TEXT NOT NULL,
 content_json TEXT NOT NULL,
 content_hash TEXT NOT NULL,
 published_at TEXT NOT NULL,
 published_by INTEGER REFERENCES users(id)
);
CREATE UNIQUE INDEX IF NOT EXISTS privacy_policy_versions_code_ver
 ON privacy_policy_versions(code, version);

CREATE TABLE IF NOT EXISTS order_privacy_authorizations (
 id INTEGER PRIMARY KEY,
 order_id INTEGER NOT NULL REFERENCES orders(id),
 client_id INTEGER REFERENCES clients(id),
 scope_key TEXT NOT NULL,
 status TEXT NOT NULL DEFAULT 'pending'
  CHECK(status IN ('pending','authorized','denied','revoked','not_required')),
 purpose TEXT NOT NULL DEFAULT '',
 evidence TEXT NOT NULL DEFAULT '',
 evidence_hash TEXT NOT NULL DEFAULT '',
 policy_version TEXT NOT NULL DEFAULT '',
 policy_hash TEXT NOT NULL DEFAULT '',
 granted_at TEXT NOT NULL DEFAULT '',
 revoked_at TEXT NOT NULL DEFAULT '',
 granted_by INTEGER REFERENCES users(id),
 revoked_by INTEGER REFERENCES users(id),
 technician_id INTEGER REFERENCES users(id),
 source TEXT NOT NULL DEFAULT 'staff'
  CHECK(source IN ('staff','client_link','system','import')),
 notes TEXT NOT NULL DEFAULT '',
 created_at TEXT NOT NULL,
 updated_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS order_privacy_authorizations_order
 ON order_privacy_authorizations(order_id, scope_key, id);
CREATE INDEX IF NOT EXISTS order_privacy_authorizations_status
 ON order_privacy_authorizations(status, updated_at);

CREATE TABLE IF NOT EXISTS privacy_audit_events (
 id INTEGER PRIMARY KEY,
 order_id INTEGER REFERENCES orders(id),
 client_id INTEGER REFERENCES clients(id),
 actor_id INTEGER REFERENCES users(id),
 event_type TEXT NOT NULL,
 detail TEXT NOT NULL DEFAULT '',
 ip_hash TEXT NOT NULL DEFAULT '',
 created_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS privacy_audit_events_order
 ON privacy_audit_events(order_id, id);
CREATE INDEX IF NOT EXISTS privacy_audit_events_type
 ON privacy_audit_events(event_type, created_at);

CREATE TABLE IF NOT EXISTS privacy_rights_requests (
 id INTEGER PRIMARY KEY,
 code TEXT NOT NULL UNIQUE,
 client_id INTEGER REFERENCES clients(id),
 order_id INTEGER REFERENCES orders(id),
 request_type TEXT NOT NULL
  CHECK(request_type IN (
   'access','rectification','update','erasure','opposition',
   'portability','suspension','consent_revocation'
  )),
 status TEXT NOT NULL DEFAULT 'received'
  CHECK(status IN ('received','in_review','in_progress','answered','closed','rejected')),
 requester_name TEXT NOT NULL DEFAULT '',
 requester_email TEXT NOT NULL DEFAULT '',
 requester_id_masked TEXT NOT NULL DEFAULT '',
 description TEXT NOT NULL DEFAULT '',
 response TEXT NOT NULL DEFAULT '',
 due_at TEXT NOT NULL DEFAULT '',
 assigned_to INTEGER REFERENCES users(id),
 created_at TEXT NOT NULL,
 updated_at TEXT NOT NULL,
 closed_at TEXT NOT NULL DEFAULT ''
);
CREATE INDEX IF NOT EXISTS privacy_rights_requests_status
 ON privacy_rights_requests(status, id);

CREATE TABLE IF NOT EXISTS privacy_incidents (
 id INTEGER PRIMARY KEY,
 code TEXT NOT NULL UNIQUE,
 severity TEXT NOT NULL DEFAULT 'medium'
  CHECK(severity IN ('low','medium','high','critical')),
 status TEXT NOT NULL DEFAULT 'open'
  CHECK(status IN ('open','contained','mitigated','closed')),
 category TEXT NOT NULL
  CHECK(category IN (
   'unauthorized_access','data_loss','unauthorized_disclosure',
   'data_leak','credential_exposure','security_breach','other'
  )),
 title TEXT NOT NULL,
 description TEXT NOT NULL DEFAULT '',
 containment TEXT NOT NULL DEFAULT '',
 evaluation TEXT NOT NULL DEFAULT '',
 mitigation TEXT NOT NULL DEFAULT '',
 legal_notice TEXT NOT NULL DEFAULT '',
 order_id INTEGER REFERENCES orders(id),
 client_id INTEGER REFERENCES clients(id),
 reported_by INTEGER REFERENCES users(id),
 assigned_to INTEGER REFERENCES users(id),
 detected_at TEXT NOT NULL,
 created_at TEXT NOT NULL,
 updated_at TEXT NOT NULL,
 closed_at TEXT NOT NULL DEFAULT ''
);
CREATE INDEX IF NOT EXISTS privacy_incidents_status
 ON privacy_incidents(status, severity, id);

CREATE TABLE IF NOT EXISTS privacy_credential_vault (
 id INTEGER PRIMARY KEY,
 order_id INTEGER NOT NULL REFERENCES orders(id),
 label TEXT NOT NULL DEFAULT '',
 ciphertext TEXT NOT NULL,
 nonce TEXT NOT NULL,
 key_id TEXT NOT NULL DEFAULT 'local',
 status TEXT NOT NULL DEFAULT 'active'
  CHECK(status IN ('active','viewed','expired','deleted')),
 created_by INTEGER REFERENCES users(id),
 created_at TEXT NOT NULL,
 expires_at TEXT NOT NULL DEFAULT '',
 last_viewed_at TEXT NOT NULL DEFAULT '',
 last_viewed_by INTEGER REFERENCES users(id),
 deleted_at TEXT NOT NULL DEFAULT '',
 deleted_by INTEGER REFERENCES users(id)
);
CREATE INDEX IF NOT EXISTS privacy_credential_vault_order
 ON privacy_credential_vault(order_id, status, id);

CREATE TABLE IF NOT EXISTS privacy_retention_policies (
 id INTEGER PRIMARY KEY,
 key TEXT NOT NULL UNIQUE,
 label TEXT NOT NULL,
 days INTEGER NOT NULL DEFAULT 0,
 applies_to TEXT NOT NULL DEFAULT '',
 legal_hold INTEGER NOT NULL DEFAULT 0 CHECK(legal_hold IN (0,1)),
 notes TEXT NOT NULL DEFAULT '',
 updated_at TEXT NOT NULL,
 updated_by INTEGER REFERENCES users(id)
);

CREATE TABLE IF NOT EXISTS privacy_deletion_evidence (
 id INTEGER PRIMARY KEY,
 order_id INTEGER REFERENCES orders(id),
 target_type TEXT NOT NULL,
 target_ref TEXT NOT NULL DEFAULT '',
 method TEXT NOT NULL DEFAULT '',
 evidence_hash TEXT NOT NULL DEFAULT '',
 verified INTEGER NOT NULL DEFAULT 0 CHECK(verified IN (0,1)),
 actor_id INTEGER REFERENCES users(id),
 created_at TEXT NOT NULL,
 notes TEXT NOT NULL DEFAULT ''
);
CREATE INDEX IF NOT EXISTS privacy_deletion_evidence_order
 ON privacy_deletion_evidence(order_id, id);
