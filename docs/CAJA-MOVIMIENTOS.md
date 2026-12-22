# Movimientos de Caja Premium 4.0

Ventana «Ver movimientos» de una sesión de caja (Facturación → Caja). Solo consulta y presenta: no cambia importes, anticipos,
facturas, proformas ni conciliaciones, y conserva la anulación de movimientos manuales para administración.

## Qué muestra

- **Indicadores** (mismas cifras del resumen de la sesión que calcula el servidor; no dependen de los filtros):
  ingresos, egresos, efectivo (entradas y salidas en efectivo), tarjetas (débito + crédito), pendientes de voucher
  (cobros con tarjeta sin voucher liquidado) y saldo de caja (fondo + entradas − salidas en efectivo).
- **Filtros**: búsqueda sin tildes (referencia, cliente, documento, voucher, responsable…), tipo, método, estado,
  rango de fechas y «Limpiar». Al pulsar un indicador se aplica su filtro.
- **Tabla**: fecha y hora en dos líneas, referencia con acceso al detalle, método con icono, documento con acceso a la
  orden o proforma, importe alineado a la derecha, estado completo, encabezado fijo y menú de acciones por fila.
  En móvil y tableta cada movimiento es una tarjeta, sin desplazamiento horizontal.
- **Detalle lateral**: cliente o beneficiario, referencia y documento, fecha y hora, responsable, método, valor,
  estado de conciliación, voucher asociado e historial (registro, anulación y eventos del voucher o la transferencia).
- **Exportación**: PDF (A4 horizontal con el logo original) y Excel con los mismos filtros; los anulados se listan pero
  no suman en los totales.

## Servidor

- `cash_sessions.filter_movements`, `movement_detail` y `movements_export` usan las filas de `summary()`.
- Rutas (GET, mismos permisos que la sesión): `/api/caja/sessions/<id>/movements/<ref>`,
  `/api/caja/sessions/<id>/movements.pdf` y `.xlsx` (`q`, `type`, `method`, `state`, `from`, `to`).
- Las filas añaden campos informativos: `order_id`, `proforma_id`, `sale_id`, `payer`, `voucher_*` y `transfer_*`.

Pruebas: `local/tests/test_cash_movements_40.py`. Sin migraciones.
