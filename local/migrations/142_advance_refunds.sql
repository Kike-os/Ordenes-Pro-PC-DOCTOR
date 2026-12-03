-- ADI Financial Management 5.0 · Advance Payments: devoluciones autorizadas de anticipos.
-- Aditiva: no modifica anticipos existentes. Una devolución no se modifica ni se elimina, y la base impide devolver más que el anticipo
-- (también con solicitudes simultáneas) o devolver un anticipo anulado.
CREATE TABLE IF NOT EXISTS advance_refunds (
 id INTEGER PRIMARY KEY,
 code TEXT NOT NULL UNIQUE,
 advance_id INTEGER NOT NULL REFERENCES advances(id),
 amount_cents INTEGER NOT NULL CHECK(amount_cents>0),
 method TEXT NOT NULL CHECK(method IN ('efectivo','transferencia','deposito')),
 bank_account_id INTEGER REFERENCES bank_accounts(id),
 reference TEXT NOT NULL DEFAULT '',
 reason TEXT NOT NULL CHECK(length(reason) BETWEEN 10 AND 300),
 cash_movement_id INTEGER REFERENCES cash_movements(id),
 authorized_by INTEGER NOT NULL REFERENCES users(id),
 request_key TEXT UNIQUE,
 created_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS advance_refunds_advance ON advance_refunds(advance_id);
CREATE TRIGGER IF NOT EXISTS advance_refunds_fixed BEFORE UPDATE ON advance_refunds BEGIN SELECT RAISE(ABORT,'Una devolución de anticipo no se modifica'); END;
CREATE TRIGGER IF NOT EXISTS advance_refunds_no_delete BEFORE DELETE ON advance_refunds BEGIN SELECT RAISE(ABORT,'Una devolución de anticipo no se elimina'); END;
CREATE TRIGGER IF NOT EXISTS advance_refunds_limit BEFORE INSERT ON advance_refunds
 WHEN (SELECT voided_at FROM advances WHERE id=NEW.advance_id)!=''
   OR NEW.amount_cents > (SELECT amount_cents FROM advances WHERE id=NEW.advance_id)
                         - (SELECT COALESCE(SUM(amount_cents),0) FROM advance_refunds WHERE advance_id=NEW.advance_id)
 BEGIN SELECT RAISE(ABORT,'La devolución supera el saldo del anticipo'); END;
