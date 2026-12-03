-- ADI Financial Management 5.0 · Fase 9: «prohibición de eliminar directamente movimientos financieros confirmados».
-- Solo agrega protecciones (no cambia ni borra datos). Riesgo MEDIO por proteger tablas existentes: se aplica con la aprobación de
-- administración en Sistema → Migraciones (Database Guardian 5.0). Se respetan los usos legítimos verificados en el código:
--  · los pagos de una factura se recalculan mientras está en BORRADOR (invoicing.refresh);
--  · el secuencial inicial de producción se puede corregir mientras no exista ninguna factura numerada con él.
CREATE TRIGGER IF NOT EXISTS invoice_payments_no_delete BEFORE DELETE ON invoice_payments
 WHEN (SELECT status FROM invoices WHERE id=OLD.invoice_id) IS NOT 'borrador'
 BEGIN SELECT RAISE(ABORT,'Los pagos de una factura emitida no se eliminan'); END;
CREATE TRIGGER IF NOT EXISTS invoice_payments_fixed BEFORE UPDATE ON invoice_payments
 WHEN (SELECT status FROM invoices WHERE id=OLD.invoice_id) IS NOT 'borrador'
 BEGIN SELECT RAISE(ABORT,'Los pagos de una factura emitida no se modifican'); END;
CREATE TRIGGER IF NOT EXISTS invoice_sequences_no_delete BEFORE DELETE ON invoice_sequences
 BEGIN SELECT RAISE(ABORT,'Un secuencial tributario no se elimina'); END;
CREATE TRIGGER IF NOT EXISTS invoice_sequences_no_back BEFORE UPDATE OF last_number ON invoice_sequences
 WHEN NEW.last_number < OLD.last_number AND EXISTS (SELECT 1 FROM invoices i WHERE i.environment=OLD.environment AND i.establishment=OLD.establishment
   AND i.emission_point=OLD.emission_point AND i.doc_type=OLD.doc_type AND i.sequential IS NOT NULL)
 BEGIN SELECT RAISE(ABORT,'Un secuencial tributario ya usado no retrocede'); END;
CREATE TRIGGER IF NOT EXISTS credit_note_items_no_delete BEFORE DELETE ON credit_note_items
 BEGIN SELECT RAISE(ABORT,'El detalle de una nota de crédito no se elimina'); END;
CREATE TRIGGER IF NOT EXISTS payment_commitments_no_delete BEFORE DELETE ON payment_commitments
 BEGIN SELECT RAISE(ABORT,'Un compromiso de pago no se elimina: se cierra con su estado'); END;
