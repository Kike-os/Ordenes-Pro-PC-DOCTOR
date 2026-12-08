-- Payment & Balance Premium 4.0 · Refund & Credit Control: solicitudes de devolución con aprobación administrativa.
-- Aditiva. La solicitud nunca modifica el pago original: al aprobarse se registra una devolución nueva (movimiento compensatorio) y
-- se enlaza aquí. Una solicitud decidida no vuelve a cambiar; no se borran.
CREATE TABLE IF NOT EXISTS payment_refund_requests (
 id INTEGER PRIMARY KEY,
 order_id INTEGER NOT NULL REFERENCES orders(id),
 payment_id INTEGER NOT NULL REFERENCES order_payments(id),
 amount_cents INTEGER NOT NULL CHECK(amount_cents > 0),
 method TEXT NOT NULL,
 reason TEXT NOT NULL CHECK(length(reason) BETWEEN 5 AND 300),
 status TEXT NOT NULL DEFAULT 'pendiente' CHECK(status IN ('pendiente','aprobada','rechazada','anulada')),
 requested_by INTEGER NOT NULL REFERENCES users(id),
 requested_at TEXT NOT NULL,
 decided_by INTEGER REFERENCES users(id),
 decided_at TEXT NOT NULL DEFAULT '',
 decision_reason TEXT NOT NULL DEFAULT '',
 refund_payment_id INTEGER REFERENCES order_payments(id),
 request_key TEXT UNIQUE
);
CREATE INDEX IF NOT EXISTS payment_refund_requests_order ON payment_refund_requests(order_id, status);
CREATE INDEX IF NOT EXISTS payment_refund_requests_payment ON payment_refund_requests(payment_id);
CREATE TRIGGER IF NOT EXISTS payment_refund_requests_no_delete BEFORE DELETE ON payment_refund_requests
BEGIN SELECT RAISE(ABORT, 'Las solicitudes de devolución no se eliminan.'); END;
