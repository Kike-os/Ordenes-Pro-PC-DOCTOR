-- Inventory Control Premium 5.0 · Garantías de compra y reclamaciones. Aditiva: solo crea tablas nuevas; no cambia unidades ni movimientos.
-- Garantía de compra = la que el PROVEEDOR da a PC-DOCTOR por una unidad (distinta de la garantía otorgada al cliente, que ya existe en
-- inventory_units). Se registra con su documento; nunca se inventa. Las reclamaciones (del cliente o al proveedor) guardan su historial.
CREATE TABLE IF NOT EXISTS inventory_purchase_warranties (
 id INTEGER PRIMARY KEY,
 unit_id INTEGER NOT NULL UNIQUE REFERENCES inventory_units(id),
 supplier_id INTEGER REFERENCES suppliers(id),
 document TEXT NOT NULL DEFAULT '',
 starts_on TEXT NOT NULL CHECK(length(starts_on) = 10),
 ends_on TEXT NOT NULL CHECK(length(ends_on) = 10 AND ends_on >= starts_on),
 note TEXT NOT NULL DEFAULT '',
 recorded_by INTEGER NOT NULL REFERENCES users(id),
 recorded_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS inventory_warranty_claims (
 id INTEGER PRIMARY KEY,
 unit_id INTEGER NOT NULL REFERENCES inventory_units(id),
 kind TEXT NOT NULL CHECK(kind IN ('cliente','proveedor')),
 status TEXT NOT NULL DEFAULT 'abierta' CHECK(status IN ('abierta','en_proceso','resuelta','rechazada')),
 reason TEXT NOT NULL CHECK(length(reason) BETWEEN 5 AND 500),
 document TEXT NOT NULL DEFAULT '',
 resolution TEXT NOT NULL DEFAULT '',
 opened_by INTEGER NOT NULL REFERENCES users(id),
 opened_at TEXT NOT NULL,
 updated_by INTEGER REFERENCES users(id),
 updated_at TEXT NOT NULL DEFAULT '',
 request_key TEXT UNIQUE
);
CREATE TABLE IF NOT EXISTS inventory_warranty_claim_events (
 id INTEGER PRIMARY KEY,
 claim_id INTEGER NOT NULL REFERENCES inventory_warranty_claims(id),
 status TEXT NOT NULL,
 note TEXT NOT NULL DEFAULT '',
 actor_id INTEGER REFERENCES users(id),
 created_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS inventory_warranty_claims_unit ON inventory_warranty_claims(unit_id, opened_at);
CREATE INDEX IF NOT EXISTS inventory_warranty_claim_events_claim ON inventory_warranty_claim_events(claim_id, id);
CREATE TRIGGER IF NOT EXISTS inventory_warranty_claims_no_delete BEFORE DELETE ON inventory_warranty_claims
BEGIN SELECT RAISE(ABORT, 'Las reclamaciones de garantía no se eliminan.'); END;
CREATE TRIGGER IF NOT EXISTS inventory_warranty_claim_events_no_delete BEFORE DELETE ON inventory_warranty_claim_events
BEGIN SELECT RAISE(ABORT, 'El historial de una reclamación no se elimina.'); END;
CREATE TRIGGER IF NOT EXISTS inventory_warranty_claim_events_no_update BEFORE UPDATE ON inventory_warranty_claim_events
BEGIN SELECT RAISE(ABORT, 'El historial de una reclamación no se modifica.'); END;
