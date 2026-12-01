-- License Management Pro 5.0: política, garantía por licencia y casos. Aditiva; no crea ventas, cobros ni garantías por sí sola.
CREATE TABLE IF NOT EXISTS license_warranty_policies (
 id INTEGER PRIMARY KEY,
 months INTEGER NOT NULL CHECK(months BETWEEN 1 AND 60),
 coverage TEXT NOT NULL,
 exclusions TEXT NOT NULL,
 covers_delivered INTEGER NOT NULL DEFAULT 0 CHECK(covers_delivered IN (0,1)),
 published_by INTEGER NOT NULL REFERENCES users(id),
 published_at TEXT NOT NULL
);
CREATE TRIGGER IF NOT EXISTS license_warranty_policies_fixed BEFORE UPDATE ON license_warranty_policies BEGIN SELECT RAISE(ABORT,'La política publicada no se modifica'); END;
CREATE TRIGGER IF NOT EXISTS license_warranty_policies_no_delete BEFORE DELETE ON license_warranty_policies BEGIN SELECT RAISE(ABORT,'La política publicada no se elimina'); END;
CREATE TABLE IF NOT EXISTS license_warranties (
 unit_id INTEGER PRIMARY KEY REFERENCES license_units(id),
 policy_id INTEGER NOT NULL REFERENCES license_warranty_policies(id),
 origin_unit_id INTEGER NOT NULL REFERENCES license_units(id),
 starts_on TEXT NOT NULL,
 ends_on TEXT NOT NULL,
 created_at TEXT NOT NULL
);
CREATE TRIGGER IF NOT EXISTS license_warranties_fixed BEFORE UPDATE ON license_warranties BEGIN SELECT RAISE(ABORT,'La garantía registrada no se modifica'); END;
CREATE TRIGGER IF NOT EXISTS license_warranties_no_delete BEFORE DELETE ON license_warranties BEGIN SELECT RAISE(ABORT,'La garantía registrada no se elimina'); END;
CREATE TABLE IF NOT EXISTS license_warranty_cases (
 id INTEGER PRIMARY KEY,
 code TEXT NOT NULL UNIQUE,
 unit_id INTEGER NOT NULL REFERENCES license_units(id),
 kind TEXT NOT NULL CHECK(kind IN ('clave_invalida','activacion','revocada','producto_equivocado','otro')),
 detail TEXT NOT NULL,
 status TEXT NOT NULL DEFAULT 'abierto' CHECK(status IN ('abierto','aprobado','rechazado')),
 decision_note TEXT NOT NULL DEFAULT '',
 replacement_unit_id INTEGER REFERENCES license_units(id),
 opened_by INTEGER NOT NULL REFERENCES users(id),
 opened_at TEXT NOT NULL,
 decided_by INTEGER REFERENCES users(id),
 decided_at TEXT NOT NULL DEFAULT ''
);
CREATE UNIQUE INDEX IF NOT EXISTS license_warranty_cases_open ON license_warranty_cases(unit_id) WHERE status='abierto';
CREATE TRIGGER IF NOT EXISTS license_warranty_cases_no_delete BEFORE DELETE ON license_warranty_cases BEGIN SELECT RAISE(ABORT,'Los casos de garantía no se eliminan'); END;
CREATE TRIGGER IF NOT EXISTS license_warranty_cases_once BEFORE UPDATE ON license_warranty_cases WHEN OLD.status<>'abierto' BEGIN SELECT RAISE(ABORT,'El caso de garantía ya fue decidido'); END;
CREATE TRIGGER IF NOT EXISTS license_warranty_cases_fixed BEFORE UPDATE OF code,unit_id,kind,detail,opened_by,opened_at ON license_warranty_cases BEGIN SELECT RAISE(ABORT,'Los datos del caso no se modifican'); END;
