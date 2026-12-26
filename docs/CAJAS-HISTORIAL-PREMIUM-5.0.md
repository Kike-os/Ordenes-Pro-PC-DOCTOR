# Historial y Auditoría de Cajas Premium 5.0 · Enterprise Compact

Pestaña **Facturación › Caja y cierres › Historial y auditoría**.

## Qué cambia

- **Encabezado** con tres acciones Premium Soft: *Filtros · Refinar búsqueda*, *Exportar · Descargar informe* (PDF, Excel, CSV) y *Actualizar · Sincronizar datos*.
- **Cinco indicadores compactos**: cierres registrados, sin diferencias, con diferencias, total de entradas y total de salidas. Se recalculan con los filtros.
- **Barra de medios de pago**: efectivo, transferencias y depósitos, tarjetas de crédito y débito, otros medios. Cada método pertenece a un solo grupo, así que la suma de la barra es exactamente el total de entradas.
- **Búsqueda** por número de cierre o responsable (sin distinguir tildes ni mayúsculas).
- **Rangos rápidos**: Hoy, Ayer, Últimos 7 días, Este mes, Mes anterior y Personalizado, calculados en hora de Ecuador.
- **Filtros**: fecha inicial y final, caja, turno, estado (incluye anulada y con ajustes), diferencia (con, sin, sobrante, faltante), responsable y medio de pago.
- **Tabla de ocho columnas** sin desplazamiento horizontal: número, fecha y hora, responsable, caja y turno, entradas, salidas, diferencia y acciones.
  - Encabezado fijo y orden por columna.
  - Importes alineados a la derecha en formato USD de Ecuador.
  - Paginación de 10, 20 o 50 cierres.
  - El responsable se muestra completo en dos líneas y en la descripción emergente.
- **Estados con icono, texto y color**: cuadrada (verde), faltante (rojo), sobrante (ámbar), con ajustes (azul) y anulada (gris). El signo es el del servidor (contado − esperado).
- **Acciones por cierre**: Ver detalle, Ver movimientos y Descargar PDF están siempre visibles. El menú ⋮ agrupa arqueo, auditoría, ticket de 80 mm, impresión y *Registrar ajuste* (solo administración).
- **Panel lateral «Ver detalle»**: información general, conciliación del efectivo, pagos electrónicos y auditoría (movimientos, observaciones, ajustes posteriores con diferencia original → ajustada, y eventos). Escape lo cierra y el foco vuelve al botón; la tabla no se mueve.
- **Informe PDF del historial** (`GET /api/caja/history.pdf`, A4 horizontal). Mismos permisos y filtros que la pantalla. Incluye:
  - logo original, razón social, RUC y dirección;
  - período, filtros aplicados, quién lo generó, fecha y hora;
  - resumen, entradas por medio de pago y tabla de cierres con totales;
  - diferencias de arqueo y ajustes posteriores.
- **Adaptación**: tarjetas por cierre cuando el módulo mide menos de 900 px (tableta y teléfono).

## Protección financiera

- Las cifras salen de la foto inmutable de cada cierre (`cash_session_closings.summary`). Nada se recalcula con reglas nuevas ni se escribe desde esta pantalla.
- Los ajustes se registran aparte (`cash_adjustments`) y no cambian los cierres originales: la prueba comprueba los totales antes y después de un ajuste.
- Las cajas anuladas no suman. El efectivo y los pagos electrónicos se muestran por separado.
- No hay cantidades fijas en el código: indicadores y barra vienen del servidor.

## Servidor

`cash_sessions.history` añade:

- los filtros `q`, `shift` y `difference=con`;
- `by_method_in` por fila y en los totales;
- los totales `voided` y `adjusted_total_cents`;
- la lista `shifts`.

`cash_report.history_pdf` genera el informe y `cash_report.method_groups` agrupa los medios de pago.

## Pruebas

`local/tests/test_cajas_50.py`:

- **Servidor:** totales, desglose sin duplicados, filtros, ajuste sin cambio de cifras, PDF y permisos.
- **Interfaz con Playwright:**
  - indicadores iguales al servidor;
  - ocho columnas sin desplazamiento horizontal y acciones que no tapan datos;
  - texto de 13–14 px;
  - paginación, orden, búsqueda, filtros y rangos rápidos;
  - panel lateral con Escape y foco;
  - ajuste posterior y menú de exportación;
  - sin errores de consola;
  - anchos 1366, 1440, 1920, 768, 390 y 320 sin desbordamiento.

Las capturas de antes y después están en `respaldos-ordenes-pro/capturas/cajas-50/`.
