-- Inventory Control Premium 5.0 · Conteo físico y conciliación. Aditiva: solo crea tablas nuevas; no cambia existencias ni movimientos.
-- Una diferencia detectada NO modifica el inventario: solo un ajuste aprobado por administración genera movimientos compensatorios
-- (ajuste de entrada o de salida) que se enlazan aquí. Las sesiones y sus líneas no se borran.
CREATE TABLE IF NOT EXISTS inventory_counts (
 id INTEGER PRIMARY KEY,
 title TEXT NOT NULL CHECK(length(title) BETWEEN 3 AND 120),
 category_id INTEGER REFERENCES inventory_categories(id),
 status TEXT NOT NULL DEFAULT 'abierta' CHECK(status IN ('abierta','en_revision','aprobada','rechazada','anulada')),
 created_by INTEGER NOT NULL REFERENCES users(id),
 created_at TEXT NOT NULL,
 submitted_by INTEGER REFERENCES users(id),
 submitted_at TEXT NOT NULL DEFAULT '',
 decided_by INTEGER REFERENCES users(id),
 decided_at TEXT NOT NULL DEFAULT '',
 decision_reason TEXT NOT NULL DEFAULT '',
 note TEXT NOT NULL DEFAULT '',
 request_key TEXT UNIQUE
);
CREATE TABLE IF NOT EXISTS inventory_count_lines (
 id INTEGER PRIMARY KEY,
 count_id INTEGER NOT NULL REFERENCES inventory_counts(id),
 item_id INTEGER NOT NULL REFERENCES inventory_items(id),
 expected_qty INTEGER NOT NULL,
 counted_qty INTEGER CHECK(counted_qty IS NULL OR counted_qty >= 0),
 note TEXT NOT NULL DEFAULT '',
 counted_by INTEGER REFERENCES users(id),
 counted_at TEXT NOT NULL DEFAULT '',
 adjustment_movement_id INTEGER REFERENCES inventory_movements(id),
 UNIQUE(count_id, item_id)
);
CREATE TABLE IF NOT EXISTS inventory_count_units (
 id INTEGER PRIMARY KEY,
 count_id INTEGER NOT NULL REFERENCES inventory_counts(id),
 unit_id INTEGER NOT NULL REFERENCES inventory_units(id),
 scanned_by INTEGER REFERENCES users(id),
 scanned_at TEXT NOT NULL,
 UNIQUE(count_id, unit_id)
);
CREATE INDEX IF NOT EXISTS inventory_counts_status ON inventory_counts(status, created_at);
CREATE INDEX IF NOT EXISTS inventory_count_lines_count ON inventory_count_lines(count_id);
CREATE TRIGGER IF NOT EXISTS inventory_counts_no_delete BEFORE DELETE ON inventory_counts
BEGIN SELECT RAISE(ABORT, 'Los conteos físicos no se eliminan.'); END;
CREATE TRIGGER IF NOT EXISTS inventory_count_lines_no_delete BEFORE DELETE ON inventory_count_lines
BEGIN SELECT RAISE(ABORT, 'Las líneas de un conteo físico no se eliminan.'); END;
