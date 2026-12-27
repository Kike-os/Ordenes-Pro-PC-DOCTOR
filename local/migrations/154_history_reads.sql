-- Historial Inteligente Premium 6.0 (v1.30.39): hasta qué movimiento leyó cada usuario el historial de cada orden.
-- Solo añade una tabla. El historial (order_history) no cambia ni se borra: esta tabla guarda únicamente el último evento leído.
-- Los movimientos anteriores a la instalación cuentan como leídos (línea base en system_state, la escribe la aplicación): nunca se
-- notifican como novedades. Sin esta tabla, el historial funciona igual, sin contador de pendientes.
-- Reversión (antes de usarla): DROP TABLE order_history_reads.
CREATE TABLE IF NOT EXISTS order_history_reads (
 user_id INTEGER NOT NULL REFERENCES users(id),
 order_id INTEGER NOT NULL REFERENCES orders(id),
 last_event_id INTEGER NOT NULL DEFAULT 0 CHECK(last_event_id>=0),
 read_at TEXT NOT NULL,
 PRIMARY KEY(user_id,order_id)
);
CREATE INDEX IF NOT EXISTS order_history_reads_order ON order_history_reads(order_id);
