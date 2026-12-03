-- ADI Financial Management 5.0 · Advance Payments: devoluciones autorizadas de anticipos.
-- Aditiva: no modifica anticipos existentes. Una devolución no se modifica ni se elimina. El límite (no devolver más que el saldo ni un
-- anticipo anulado) se aplica en la misma sentencia INSERT … SELECT … WHERE de advance_center.refund, también con solicitudes simultáneas;
-- no se usa un disparador con subconsultas porque la aplicación automática solo admite protecciones simples.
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
