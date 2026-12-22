-- 1.30.9 · Seguimiento Técnico Premium 5.0: campos técnicos internos complementarios de cada seguimiento (procedimientos, componentes,
-- mediciones, pruebas, resultados, repuestos utilizados, recomendaciones técnicas y próximo procedimiento). Aditiva: tabla nueva, no
-- modifica order_followups ni ninguna otra tabla. Son datos internos del taller: nunca se publican ni se envían al cliente. Igual que el
-- seguimiento, no se modifican ni se eliminan (se corrigen con otro seguimiento).
CREATE TABLE IF NOT EXISTS order_followup_details (
 followup_id INTEGER PRIMARY KEY REFERENCES order_followups(id),
 procedures TEXT NOT NULL DEFAULT '',
 components TEXT NOT NULL DEFAULT '',
 measurements TEXT NOT NULL DEFAULT '',
 tests TEXT NOT NULL DEFAULT '',
 results TEXT NOT NULL DEFAULT '',
 parts_used TEXT NOT NULL DEFAULT '',
 tech_recommendations TEXT NOT NULL DEFAULT '',
 next_procedure TEXT NOT NULL DEFAULT '',
 created_at TEXT NOT NULL
);
CREATE TRIGGER IF NOT EXISTS order_followup_details_no_update BEFORE UPDATE ON order_followup_details BEGIN SELECT RAISE(ABORT,'Un seguimiento no se modifica: se corrige con otro seguimiento'); END;
CREATE TRIGGER IF NOT EXISTS order_followup_details_no_delete BEFORE DELETE ON order_followup_details BEGIN SELECT RAISE(ABORT,'Un seguimiento no se elimina'); END;
