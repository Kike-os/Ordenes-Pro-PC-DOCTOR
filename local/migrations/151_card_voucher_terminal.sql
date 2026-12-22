-- 1.30.6 · Voucher de tarjeta Premium 5.0: Terminal POS del comprobante. Aditiva: tabla nueva, no modifica card_vouchers ni ninguna otra
-- tabla; no cambia vouchers, importes, anticipos, caja, conciliación ni liquidaciones. Los vouchers existentes quedan sin terminal.
--  · terminal: identificador de la terminal POS impreso en el voucher (letras, números y guiones; hasta 20 caracteres).
CREATE TABLE IF NOT EXISTS card_voucher_terminals (
 voucher_id INTEGER PRIMARY KEY REFERENCES card_vouchers(id),
 terminal TEXT NOT NULL CHECK(length(terminal) BETWEEN 1 AND 20),
 created_at TEXT NOT NULL,
 updated_at TEXT NOT NULL
);
CREATE TRIGGER IF NOT EXISTS card_voucher_terminals_no_delete BEFORE DELETE ON card_voucher_terminals BEGIN SELECT RAISE(ABORT,'La terminal de un voucher no se elimina'); END;
