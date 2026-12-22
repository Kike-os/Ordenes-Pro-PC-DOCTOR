# Voucher de tarjeta Premium 5.0 (v1.30.3 – v1.30.6)

Ventana «Registrar voucher de tarjeta» rediseñada. No cambia importes ni reglas contables; la única novedad en la base es la tabla nueva `card_voucher_terminals` (migración 151, aditiva: no modifica `card_vouchers`).

## Qué muestra

- **Cabecera** con datos reales del servidor (`GET /api/vouchers/context`): importe, cliente, orden o proforma, anticipo, método, estado de conciliación y caja abierta. Incluye una vista previa de la tarjeta con la marca y los últimos 4 dígitos.
- **Formulario** en 3 columnas (2 en tableta, 1 en móvil), en filas:
  1. Procesador / Banco emisor / Terminal POS
  2. Marca / Categoría / Tipo de transacción
  3. Lote / Referencia / Aprobación
  4. Últimos 4 / Fecha / Hora
  5. Importe / Plazo / Financiamiento (plazo y financiamiento solo si es diferido)
- **Terminal POS** (v1.30.6) es opcional: letras, números y guiones, hasta 20. Llega con la migración `151_card_voucher_terminal.sql`, que solo crea la tabla `card_voucher_terminals` y se aplica desde Sistema sin aprobación especial; hasta aplicarla desde Sistema el campo no aparece y el resto funciona igual. Si no se aplica, el importe queda en la fila 1.
- **Compacto** (v1.30.6): en 1366×768 la ventana cabe sin desplazamiento (679 px). El aviso de privacidad queda fijo en el pie.
- **Pie fijo** con Cancelar y Guardar transacción, indicador de proceso y protección contra doble clic.

## Reglas

- La modalidad solo se propone si los datos lo confirman: un pago con método débito, o el plan de una proforma diferida. En cualquier otro caso queda vacía y el usuario debe elegirla.
- La validación se hace al salir de cada campo o al guardar, con un único mensaje bajo cada campo.
- Lote, referencia y aprobación conservan los ceros iniciales.
- Solo se aceptan los últimos 4 dígitos. Nunca se piden el número completo, el CVV ni el PIN.
- Aviso de duplicado (`GET /api/vouchers/duplicate`) por mismo procesador y lote con la misma aprobación o la misma referencia (v1.30.4, la regla que vigila AutoCare), y confirmación explícita antes de guardar un duplicado.
- El importe de un pago o anticipo no se edita en la ventana.
- Si hay un error, los datos escritos se conservan.

## Pruebas

`local/tests/test_voucher_premium_50.py`.
