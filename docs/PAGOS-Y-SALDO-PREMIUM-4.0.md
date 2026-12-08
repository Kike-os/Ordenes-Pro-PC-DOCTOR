# Payment & Balance Premium 4.0 · Pagos y saldo

Pedido del 08/12/2026. Rama `feature/payment-balance-premium-4.0` desde **v1.25.9** (`55d1869`). Reversión: volver a publicar la
etiqueta anterior; ninguna fase borra ni reescribe movimientos (las correcciones son movimientos compensatorios).

## Corrección crítica (adelantada a v1.25.10, rama `fix-1-25-10`)

«Saldo pendiente $105,67» junto a «Facturación electrónica · Orden totalmente pagada» venía de un **texto fijo** en la tarjeta de
facturación de la orden: se mostraba siempre que la factura podía generarse, aunque el servidor (desde v1.2x) permite facturar con
saldo como venta a crédito. Ahora `GET /api/invoicing/eligibility` devuelve `payment` calculado con `equipment.money` (la misma fuente de
«Pagos y saldo») y el ambiente real (`test_mode`); la interfaz ya no decide si la orden está pagada.

## Fase 1 — Auditoría (08/12/2026)

| Pedido | Existe hoy | Dónde | Falta |
|---|---|---|---|
| §4 Motor financiero en centavos | Saldo = exigible − pagos netos, en centavos; saldo a favor sin negativos; estados sin_cargos, pendiente, parcial, pagado, credito | `equipment.summary/money/finance` | Estados «en procesamiento», «en revisión» (transferencias por verificar), «saldo vencido», «devolución parcial/total» como subestados calculados |
| §5 Registrar pago | Pago, abono, pago mixto (varias formas), general de la orden o por equipo; clave de idempotencia (`request_key`) y transacción de escritura; caja abierta; transferencias por verificar; comprobante | `equipment.add_payment`, `PAY_METHODS` | Botones 25 % / 50 % / saldo completo, resumen previo «nuevo saldo», Datafast como método visible |
| §6 Historial | Lista de movimientos con recibo PDF, envío por correo, anulación con motivo (solo administración); nada se borra | `equipment.payments`, `payment_pdf`, `/payments/receipt-mail` | Tabla compacta con filtros; tarjetas en móvil; envío por WhatsApp (requiere plantilla de Meta) |
| §7 Devoluciones | Devolución directa por administración, anulaciones con motivo; devoluciones de anticipos con tope | `equipment.add_payment(kind='devolucion')`, `advance_center` | Flujo solicitud → aprobación/rechazo, tope por transacción original, enlace con nota de crédito |
| §8 AZUR | Emisión idempotente, consulta antes de reintentar, ambientes separados, bloqueo de emisión, RIDE/XML, notas de crédito registradas, Fiscal Status | `azur_invoicing`, `azur_client`, `fiscal_status`, `invoicing` | Panel unificado en la orden con estado SRI, última sincronización e incidencias |
| §9 Entrega con saldo | Bloqueo de entrega con saldo y autorización excepcional de administración | `payment_delivery.block_message/authorize_exception` | Vigencia y estado de uso de la autorización (revisar), mensaje exacto del pedido |
| §10 Caja | Sesiones, ingresos, egresos, arqueo, cierre, reaperturas, ajustes, vouchers Datafast, conciliación bancaria | `cash_sessions`, `cash`, `bank_reconciliation` | Conciliación orden ↔ caja ↔ factura en un solo informe |
| §11 ADI | ADI Financial Intelligence y validación de integridad de solo lectura | `adi_exec`, `financial_integrity` | Reglas: estado de pago vs facturación, pagos posiblemente duplicados, entregas con deuda |
| §12–13 Seguridad y auditoría | Roles en el servidor, CSRF, auditoría y eventos de orden, protección contra borrado (migración 145) | `app.py`, `financial_integrity` | Valor anterior/posterior e identificador de correlación en la auditoría financiera |

## Plan

2. Motor: subestados calculados y una sola respuesta financiera para todas las tarjetas. 3. Rediseño compacto (tarjeta de saldo con
indicador circular, formulario con atajos, historial con filtros). 4. Devoluciones con aprobación y panel AZUR en la orden.
5. ADI y auditoría ampliada. 6. Migración solo si hace falta (con respaldo). 7. Batería completa, capturas y autorización.

## Entregas

- **v1.26.0 (09/12/2026):** motor de subestados (`equipment.status_detail`), tarjeta de saldo con indicador circular, atajos 25 % / 50 % /
  saldo completo con vista previa, historial con filtros y tarjetas en móvil, devoluciones con solicitud y aprobación (migración 146).
- **v1.27.0:** panel AZUR en la orden (`invoicing.fiscal_panel`, solo lo registrado: estado SRI, autorización, último evento, las 5
  incidencias más recientes, notas de crédito y el último estado conocido de la conexión; no consulta a AZUR ni emite) y reglas de ADI
  de solo lectura: `pagos_orden_posible_duplicado` (mismo importe, forma de pago y ámbito en menos de 10 minutos, en operaciones
  distintas), `devoluciones_por_decidir` (más de 24 horas) y `devolucion_sin_nota_credito` (factura autorizada y devolución aprobada
  sin nota de crédito; se pide evaluarla, no siempre es obligatoria).
