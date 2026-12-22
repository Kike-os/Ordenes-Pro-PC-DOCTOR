-- Seguimiento Técnico Premium 5.0 · fase 4 (v1.30.12): clasificación, descripción y orden de cada evidencia.
-- Solo añade una tabla. Las evidencias (order_followup_files) no cambian: esta tabla se escribe una vez al guardar el seguimiento
-- y, como las evidencias, no admite cambios ni borrados. Sin ella, el seguimiento se guarda igual (sin clasificación).
-- Reversión (antes de usarla): DROP TABLE order_followup_file_meta.
CREATE TABLE IF NOT EXISTS order_followup_file_meta (
 file_id INTEGER PRIMARY KEY REFERENCES order_followup_files(id),
 category TEXT NOT NULL DEFAULT '' CHECK(category IN ('','antes','durante','despues','danado','nuevo','prueba','calidad')),
 description TEXT NOT NULL DEFAULT '' CHECK(length(description)<=300),
 position INTEGER NOT NULL DEFAULT 0 CHECK(position BETWEEN 0 AND 99),
 created_at TEXT NOT NULL
);
CREATE TRIGGER IF NOT EXISTS order_followup_file_meta_no_update BEFORE UPDATE ON order_followup_file_meta BEGIN SELECT RAISE(ABORT,'Una evidencia no se modifica'); END;
CREATE TRIGGER IF NOT EXISTS order_followup_file_meta_no_delete BEFORE DELETE ON order_followup_file_meta BEGIN SELECT RAISE(ABORT,'Una evidencia no se elimina'); END;
