-- ADI Financial Management 5.0 · Fase 6: conciliación bancaria por importación de extractos (CSV). Sin conexión con bancos.
-- Aditiva. Un extracto importado y sus líneas no se modifican ni se eliminan; solo cambia la resolución de cada línea (conciliada,
-- no identificada o ignorada) y una línea conciliada ya no cambia. Cada transferencia o depósito se concilia con una sola línea.
CREATE TABLE IF NOT EXISTS bank_statements (
 id INTEGER PRIMARY KEY,
 code TEXT NOT NULL UNIQUE,
 bank_account_id INTEGER NOT NULL REFERENCES bank_accounts(id),
 file_name TEXT NOT NULL DEFAULT '',
 file_sha256 TEXT NOT NULL,
 period_from TEXT NOT NULL DEFAULT '',
 period_to TEXT NOT NULL DEFAULT '',
 lines INTEGER NOT NULL DEFAULT 0,
 credits_cents INTEGER NOT NULL DEFAULT 0,
 debits_cents INTEGER NOT NULL DEFAULT 0,
 mapping TEXT NOT NULL DEFAULT '{}',
 imported_by INTEGER NOT NULL REFERENCES users(id),
 imported_at TEXT NOT NULL,
 request_key TEXT UNIQUE,
 UNIQUE(bank_account_id,file_sha256)
);
CREATE TABLE IF NOT EXISTS bank_statement_lines (
 id INTEGER PRIMARY KEY,
 statement_id INTEGER NOT NULL REFERENCES bank_statements(id),
 line_no INTEGER NOT NULL,
 posted_on TEXT NOT NULL,
 description TEXT NOT NULL DEFAULT '',
 reference TEXT NOT NULL DEFAULT '',
 amount_cents INTEGER NOT NULL CHECK(amount_cents<>0),
 balance_cents INTEGER,
 status TEXT NOT NULL DEFAULT 'pendiente' CHECK(status IN ('pendiente','conciliada','no_identificada','ignorada')),
 match_kind TEXT NOT NULL DEFAULT '' CHECK(match_kind IN ('','transferencia','deposito','datafast')),
 match_id INTEGER,
 note TEXT NOT NULL DEFAULT '',
 resolved_by INTEGER REFERENCES users(id),
 resolved_at TEXT NOT NULL DEFAULT '',
 UNIQUE(statement_id,line_no)
);
-- Liquidación DATAFAST: un abono del banco = neto de los vouchers liquidados de un lote; cada voucher se concilia una sola vez.
CREATE TABLE IF NOT EXISTS bank_line_vouchers (
 line_id INTEGER NOT NULL REFERENCES bank_statement_lines(id),
 voucher_id INTEGER NOT NULL UNIQUE REFERENCES card_vouchers(id),
 PRIMARY KEY(line_id,voucher_id)
);
CREATE TRIGGER IF NOT EXISTS bank_line_vouchers_fixed BEFORE UPDATE ON bank_line_vouchers BEGIN SELECT RAISE(ABORT,'Una conciliación DATAFAST no se modifica'); END;
CREATE TRIGGER IF NOT EXISTS bank_line_vouchers_no_delete BEFORE DELETE ON bank_line_vouchers BEGIN SELECT RAISE(ABORT,'Una conciliación DATAFAST no se elimina'); END;
CREATE INDEX IF NOT EXISTS bank_statement_lines_statement ON bank_statement_lines(statement_id,status);
CREATE UNIQUE INDEX IF NOT EXISTS bank_statement_lines_match ON bank_statement_lines(match_kind,match_id) WHERE match_kind IN ('transferencia','deposito');
CREATE TRIGGER IF NOT EXISTS bank_statements_fixed BEFORE UPDATE ON bank_statements BEGIN SELECT RAISE(ABORT,'Un extracto importado no se modifica'); END;
CREATE TRIGGER IF NOT EXISTS bank_statements_no_delete BEFORE DELETE ON bank_statements BEGIN SELECT RAISE(ABORT,'Un extracto importado no se elimina'); END;
CREATE TRIGGER IF NOT EXISTS bank_statement_lines_fixed BEFORE UPDATE OF statement_id,line_no,posted_on,description,reference,amount_cents,balance_cents ON bank_statement_lines
 BEGIN SELECT RAISE(ABORT,'Una línea del extracto no se modifica'); END;
CREATE TRIGGER IF NOT EXISTS bank_statement_lines_reconciled BEFORE UPDATE ON bank_statement_lines WHEN OLD.status='conciliada'
 BEGIN SELECT RAISE(ABORT,'Una línea conciliada no cambia'); END;
CREATE TRIGGER IF NOT EXISTS bank_statement_lines_no_delete BEFORE DELETE ON bank_statement_lines BEGIN SELECT RAISE(ABORT,'Una línea del extracto no se elimina'); END;
