"""ADI Financial Management 5.0 · Fase 9: validación de integridad financiera (SOLO LECTURA).

Cada comprobación usa los datos registrados y devuelve qué revisó, cuántos casos encontró y algunos registros de ejemplo. Nunca corrige
nada: una inconsistencia se informa para que administración la revise (las correcciones son operaciones autorizadas y auditadas).
Una tabla ausente (migración sin aplicar) se informa como «no disponible», nunca como correcta."""
import db_migrations

# Tablas financieras que deben impedir el borrado directo (prohibición de eliminar movimientos confirmados).
MUST_GUARD = ('advances', 'advance_refunds', 'bank_transfers', 'card_vouchers', 'cash_adjustments', 'cash_counts', 'cash_movements', 'cash_session_closings',
              'cash_session_reopenings', 'cash_sessions', 'credit_notes', 'credit_note_items', 'invoice_items', 'invoice_payments', 'invoice_sequences', 'invoices',
              'order_payments', 'payment_commitments', 'proformas', 'bank_statements', 'bank_statement_lines', 'payment_refund_requests')


def _tables(c):
    return {r[0] for r in c.execute("SELECT name FROM sqlite_master WHERE type='table'")}


def _cols(c, table):
    return {r[1] for r in c.execute('PRAGMA table_info("%s")' % table)}


def run(c, now):
    tables = _tables(c)
    out = []

    def check(code, title, needs, query, detail_ok, detail_bad, fmt=lambda r: str(r[0])):
        missing = [t for t in needs if t not in tables]
        if missing:
            out.append({'code': code, 'title': title, 'status': 'no_disponible', 'count': 0, 'detail': 'Tabla no instalada: ' + ', '.join(missing) + '.', 'examples': []})
            return
        rows = c.execute(query).fetchall()
        out.append({'code': code, 'title': title, 'status': 'correcto' if not rows else 'revisar', 'count': len(rows),
                    'detail': detail_ok if not rows else detail_bad % len(rows), 'examples': [fmt(r) for r in rows[:5]]})

    # Protección contra borrado directo.
    guarded = {r[0] for r in c.execute("SELECT tbl_name FROM sqlite_master WHERE type='trigger' AND upper(sql) LIKE '%BEFORE DELETE%'")}
    present = [t for t in MUST_GUARD if t in tables]
    open_ = [t for t in present if t not in guarded]
    out.append({'code': 'borrado', 'title': 'Protección contra el borrado de registros financieros', 'status': 'correcto' if not open_ else 'revisar',
                'count': len(open_), 'detail': ('%d tablas protegidas en la base.' % len(present)) if not open_ else
                ('%d tabla(s) sin protección contra borrado (la migración 145 las protege; requiere aprobación en Sistema).' % len(open_)), 'examples': open_[:8]})
    check('anticipos_devoluciones', 'Devoluciones dentro del importe de cada anticipo', ('advances', 'advance_refunds'),
          'SELECT a.code FROM advances a JOIN advance_refunds r ON r.advance_id=a.id GROUP BY a.id HAVING SUM(r.amount_cents)>a.amount_cents',
          'Ninguna devolución supera su anticipo.', '%d anticipo(s) con devoluciones mayores que el importe recibido.')
    check('anticipos_anulados', 'Sin devoluciones sobre anticipos anulados', ('advances', 'advance_refunds'),
          "SELECT DISTINCT a.code FROM advances a JOIN advance_refunds r ON r.advance_id=a.id WHERE a.voided_at<>''",
          'Ningún anticipo anulado tiene devoluciones.', '%d anticipo(s) anulados con devoluciones.')
    check('factura_pagos', 'Formas de pago de cada factura iguales a su total', ('invoices', 'invoice_payments'),
          "SELECT i.id,i.total_cents,SUM(p.amount_cents) FROM invoices i JOIN invoice_payments p ON p.invoice_id=i.id WHERE i.status IN ('pendiente','enviado','autorizado') "
          "GROUP BY i.id HAVING SUM(p.amount_cents)<>i.total_cents",
          'Las formas de pago suman el total en todas las facturas emitidas.', '%d factura(s) emitidas cuyas formas de pago no suman su total.',
          lambda r: 'factura %d: total %d, pagos %d centavos' % (r[0], r[1], r[2]))
    if 'invoices' in tables and 'doc_type' in _cols(c, 'invoices'):
        check('secuenciales', 'Secuenciales tributarios sin duplicados', ('invoices',),
              "SELECT environment,establishment,emission_point,sequential FROM invoices WHERE sequential IS NOT NULL "
              "GROUP BY environment,establishment,emission_point,doc_type,sequential HAVING COUNT(*)>1",
              'Ningún número de comprobante se repite.', '%d número(s) de comprobante repetidos.', lambda r: '%s-%s-%s (ambiente %s)' % (r[1], r[2], str(r[3]).zfill(9), r[0]))
        check('secuencial_contador', 'Contador de secuenciales al día', ('invoices', 'invoice_sequences'),
              "SELECT s.establishment,s.emission_point,s.last_number,MAX(i.sequential) FROM invoice_sequences s JOIN invoices i ON i.environment=s.environment AND "
              "i.establishment=s.establishment AND i.emission_point=s.emission_point AND i.doc_type=s.doc_type WHERE i.sequential IS NOT NULL "
              "GROUP BY s.environment,s.establishment,s.emission_point,s.doc_type HAVING MAX(i.sequential)>s.last_number",
              'Cada contador está en o por encima del último número emitido.', '%d contador(es) por debajo del último número emitido.',
              lambda r: '%s-%s: contador %s, emitido %s' % r)
    check('cierres_diferencia', 'Diferencia de cada cierre = contado − esperado', ('cash_session_closings',),
          'SELECT session_id FROM cash_session_closings WHERE difference_cents<>counted_cash_cents-expected_cash_cents',
          'Todas las diferencias de cierre cuadran.', '%d cierre(s) con la diferencia mal calculada.', lambda r: 'CJ-%06d' % r[0])
    check('cierres_reserva', 'Reserva y entrega dentro de lo contado', ('cash_session_closings',),
          'SELECT session_id FROM cash_session_closings WHERE reserved_cents+withdrawn_cents<>counted_cash_cents',
          'Lo reservado más lo entregado coincide con lo contado.', '%d cierre(s) donde reserva + entrega no coincide con lo contado.', lambda r: 'CJ-%06d' % r[0])
    check('movimientos_huerfanos', 'Movimientos de caja con su sesión', ('cash_movements', 'cash_sessions'),
          'SELECT m.id FROM cash_movements m LEFT JOIN cash_sessions s ON s.id=m.session_id WHERE s.id IS NULL',
          'Cada movimiento pertenece a una sesión de caja existente.', '%d movimiento(s) sin sesión de caja.', lambda r: 'movimiento %d' % r[0])
    check('vouchers_neto', 'Neto de cada voucher liquidado', ('card_vouchers',),
          "SELECT code FROM card_vouchers WHERE status='liquidada' AND net_cents IS NOT NULL AND net_cents<>amount_cents-commission_cents-commission_tax_cents-withholding_cents",
          'El neto de cada voucher es el bruto menos comisión, IVA y retenciones.', '%d voucher(s) con el neto mal calculado.')
    check('conciliacion_estado', 'Líneas conciliadas con transferencias conciliadas', ('bank_statement_lines', 'bank_transfers'),
          "SELECT l.id FROM bank_statement_lines l JOIN bank_transfers t ON t.id=l.match_id WHERE l.match_kind='transferencia' AND l.status='conciliada' AND t.status<>'conciliado'",
          'Cada línea conciliada apunta a una transferencia conciliada.', '%d línea(s) conciliadas con transferencias en otro estado.', lambda r: 'línea %d' % r[0])
    check('transferencias_duplicadas', 'Referencias bancarias únicas por cuenta', ('bank_transfers',),
          "SELECT reference FROM bank_transfers WHERE status<>'rechazado' GROUP BY bank_account_id,reference HAVING COUNT(*)>1",
          'Ninguna referencia bancaria se repite en la misma cuenta.', '%d referencia(s) repetidas (posibles duplicados).', lambda r: 'ref. %s' % r[0])
    counts = {k: sum(1 for x in out if x['status'] == k) for k in ('correcto', 'revisar', 'no_disponible')}
    return {'checks': out, 'summary': counts, 'ok': counts['revisar'] == 0, 'checked_at': now.isoformat(timespec='seconds'),
            'financial_tables': sorted(db_migrations.FINANCIAL & tables)}
