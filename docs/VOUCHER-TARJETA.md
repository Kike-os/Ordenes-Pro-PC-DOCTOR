# Voucher de tarjeta Premium 5.0 (v1.30.3)

Ventana «Registrar voucher de tarjeta» rediseñada. No cambia tablas, importes ni reglas contables.

## Qué muestra

- **Cabecera** con datos reales del servidor (`GET /api/vouchers/context`): importe, cliente, orden o proforma, anticipo, método, estado de conciliación y caja abierta. Incluye una vista previa de la tarjeta con la marca y los últimos 4 dígitos.
- **Formulario** en 3 columnas (2 en tableta, 1 en móvil):
  - Procesador / Banco emisor / Importe;
  - Marca / Categoría / Tipo de transacción;
  - Lote / Referencia / Aprobación;
  - Últimos 4 / Fecha / Hora;
  - Plazo / Financiamiento, solo si la transacción es diferida.
- **Terminal POS** no se muestra porque no existe esa columna en la base. Añadirla requiere una migración aparte.
- **Pie fijo** con Cancelar y Guardar transacción, indicador de proceso y protección contra doble clic.

## Reglas

- La modalidad solo se propone si los datos lo confirman: un pago con método débito, o el plan de una proforma diferida. En cualquier otro caso queda vacía y el usuario debe elegirla.
- La validación se hace al salir de cada campo o al guardar, con un único mensaje bajo cada campo.
- Lote, referencia y aprobación conservan los ceros iniciales.
- Solo se aceptan los últimos 4 dígitos. Nunca se piden el número completo, el CVV ni el PIN.
- Aviso de duplicado (`GET /api/vouchers/duplicate`) y confirmación explícita antes de guardar un duplicado.
- El importe de un pago o anticipo no se edita en la ventana.
- Si hay un error, los datos escritos se conservan.

## Pruebas

`local/tests/test_voucher_premium_50.py`.
