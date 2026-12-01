-- Smart Payment Delivery 4.0: condiciones de pago por documento, cuentas elegidas, comprobantes del cliente y excepciones.
-- Aditiva. No crea cuentas, pagos ni ingresos: reutiliza bank_accounts, payment_files, bank_transfers y order_payments.
CREATE TABLE IF NOT EXISTS payment_terms (
 id INTEGER PRIMARY KEY,
 doc_kind TEXT NOT NULL CHECK(doc_kind IN ('presupuesto','proforma')),
 doc_id INTEGER NOT NULL,
 mode TEXT NOT NULL DEFAULT 'sin_anticipo' CHECK(mode IN ('sin_anticipo','porcentaje','importe','total')),
 percent_bp INTEGER NOT NULL DEFAULT 0 CHECK(percent_bp BETWEEN 0 AND 10000),
 amount_cents INTEGER NOT NULL DEFAULT 0 CHECK(amount_cents>=0),
 uploads_closed INTEGER NOT NULL DEFAULT 0 CHECK(uploads_closed IN (0,1)),
 held_at TEXT NOT NULL DEFAULT '',
 released_at TEXT NOT NULL DEFAULT '',
 reminded_at TEXT NOT NULL DEFAULT '',
 updated_by INTEGER NOT NULL REFERENCES users(id),
 updated_at TEXT NOT NULL,
 UNIQUE(doc_kind,doc_id)
);
CREATE TRIGGER IF NOT EXISTS payment_terms_no_delete BEFORE DELETE ON payment_terms BEGIN SELECT RAISE(ABORT,'Las condiciones de pago no se eliminan'); END;
CREATE TABLE IF NOT EXISTS payment_terms_accounts (
 terms_id INTEGER NOT NULL REFERENCES payment_terms(id),
 account_id INTEGER NOT NULL REFERENCES bank_accounts(id),
 position INTEGER NOT NULL,
 is_main INTEGER NOT NULL DEFAULT 0 CHECK(is_main IN (0,1)),
 PRIMARY KEY(terms_id,account_id)
);
CREATE TABLE IF NOT EXISTS payment_terms_events (
 id INTEGER PRIMARY KEY,
 terms_id INTEGER NOT NULL REFERENCES payment_terms(id),
 event TEXT NOT NULL,
 detail TEXT NOT NULL DEFAULT '',
 actor_id INTEGER REFERENCES users(id),
 actor TEXT NOT NULL DEFAULT '',
 created_at TEXT NOT NULL
);
CREATE TRIGGER IF NOT EXISTS payment_terms_events_fixed BEFORE UPDATE ON payment_terms_events BEGIN SELECT RAISE(ABORT,'El historial no se modifica'); END;
CREATE TRIGGER IF NOT EXISTS payment_terms_events_no_delete BEFORE DELETE ON payment_terms_events BEGIN SELECT RAISE(ABORT,'El historial no se elimina'); END;
CREATE TABLE IF NOT EXISTS payment_proofs (
 id INTEGER PRIMARY KEY,
 code TEXT NOT NULL UNIQUE,
 quote_id INTEGER NOT NULL REFERENCES quotes(id),
 order_id INTEGER NOT NULL REFERENCES orders(id),
 file_id INTEGER NOT NULL REFERENCES payment_files(id),
 sha256 TEXT NOT NULL,
 account_id INTEGER REFERENCES bank_accounts(id),
 amount_cents INTEGER NOT NULL CHECK(amount_cents>0),
 reference TEXT NOT NULL CHECK(length(reference) BETWEEN 3 AND 60),
 paid_on TEXT NOT NULL,
 note TEXT NOT NULL DEFAULT '',
 status TEXT NOT NULL DEFAULT 'recibido' CHECK(status IN ('recibido','validacion','confirmado','rechazado')),
 duplicate_of INTEGER REFERENCES payment_proofs(id),
 review_note TEXT NOT NULL DEFAULT '',
 reviewed_by INTEGER REFERENCES users(id),
 reviewed_at TEXT NOT NULL DEFAULT '',
 payment_id INTEGER REFERENCES order_payments(id),
 transfer_id INTEGER REFERENCES bank_transfers(id),
 created_at TEXT NOT NULL
);
CREATE UNIQUE INDEX IF NOT EXISTS payment_proofs_same_file ON payment_proofs(quote_id,sha256) WHERE status!='rechazado';
CREATE UNIQUE INDEX IF NOT EXISTS payment_proofs_payment ON payment_proofs(payment_id) WHERE payment_id IS NOT NULL;
CREATE INDEX IF NOT EXISTS payment_proofs_status ON payment_proofs(status,created_at);
CREATE INDEX IF NOT EXISTS payment_proofs_sha ON payment_proofs(sha256);
CREATE TRIGGER IF NOT EXISTS payment_proofs_fixed BEFORE UPDATE OF code,quote_id,order_id,file_id,sha256,account_id,amount_cents,reference,paid_on,note,duplicate_of,created_at ON payment_proofs BEGIN SELECT RAISE(ABORT,'Un comprobante recibido no se modifica'); END;
CREATE TRIGGER IF NOT EXISTS payment_proofs_closed BEFORE UPDATE ON payment_proofs WHEN OLD.status IN ('confirmado','rechazado') BEGIN SELECT RAISE(ABORT,'Un comprobante ya resuelto no se modifica'); END;
CREATE TRIGGER IF NOT EXISTS payment_proofs_no_delete BEFORE DELETE ON payment_proofs BEGIN SELECT RAISE(ABORT,'Un comprobante no se elimina'); END;
CREATE TABLE IF NOT EXISTS payment_exceptions (
 id INTEGER PRIMARY KEY,
 quote_id INTEGER NOT NULL REFERENCES quotes(id),
 reason TEXT NOT NULL CHECK(length(reason)>=10),
 required_cents INTEGER NOT NULL,
 confirmed_cents INTEGER NOT NULL,
 created_by INTEGER NOT NULL REFERENCES users(id),
 created_at TEXT NOT NULL
);
CREATE TRIGGER IF NOT EXISTS payment_exceptions_fixed BEFORE UPDATE ON payment_exceptions BEGIN SELECT RAISE(ABORT,'Una excepción no se modifica'); END;
CREATE TRIGGER IF NOT EXISTS payment_exceptions_no_delete BEFORE DELETE ON payment_exceptions BEGIN SELECT RAISE(ABORT,'Una excepción no se elimina'); END;
