# Kardex Inventory Premium 4.0 · Kardex e historial del producto

Pedido del 09/12/2026. Rama `kardex-premium-4.0` desde **v1.27.0** (`35466c6`). Reversión: volver a publicar la etiqueta anterior.
Ninguna fase modifica movimientos históricos: toda corrección es un movimiento compensatorio o una corrección de costo auditada.

## Fase 1 — Auditoría (solo lectura, 09/12/2026)

### Lo que ya funciona y se conserva

| Pedido | Estado actual | Dónde |
|---|---|---|
| §8 Costo promedio ponderado móvil | Centavos **enteros** y redondeo exacto a la mitad (`_half`), sin flotantes. Fórmula del pedido: (valor anterior + valor de la entrada) ÷ (existencias anteriores + cantidad). Las salidas salen al promedio vigente; una entrada sin costo entra al promedio vigente | `inventory.valuation` |
| §8 Cambio de precio sin afectar costo | El historial de precios (`catalog_price_history`) se muestra en el Kardex con entrada y salida vacías; no entra en `valuation` | `inventory_center.kardex` |
| §8 Correcciones sin tocar el histórico | Corrección de costo auditada en tabla propia; el movimiento original no cambia | `inventory.correct_cost`, `inventory_cost_corrections` |
| §8 Orden determinista | Por fecha, prioridad del tipo e identificador; la reserva consumida va antes de su salida | `kardex()` |
| §9 Idempotencia y transacciones | `request_key` en movimientos; escritura dentro de la transacción del manejador | `inventory.move` |
| §6 Clasificación | Entradas, salidas, inicial, ajustes y bajas, devoluciones, reservas y liberaciones, traslados, correcciones y cambios de precio | `KARDEX_TYPES`, `MOVE_KINDS` |
| §4 Indicadores del servidor | Totales calculados sobre **todos** los registros filtrados, no sobre la página | `kardex()['totals']` |
| §10 Exportaciones | Excel con números reales, CSV protegido contra fórmulas, PDF A4 con logo original, filtros, fecha de generación, totales y páginas | `report`, `xlsx`, `report_pdf` |

### Errores confirmados

1. **Las exportaciones pierden registros.** `kardex()` devuelve como máximo los 2000 movimientos más recientes y `report()` exporta
   esa lista recortada. Con más de 2000 movimientos filtrados, el Excel, el CSV y el PDF quedan incompletos (§10: «todos los registros
   filtrados»). Los totales del encabezado sí cuentan todo, así que **el archivo no cuadra con sus propios totales**.
2. **La pantalla tampoco muestra todo.** La paginación es del navegador sobre esos 2000; los más antiguos no se pueden consultar
   (solo se avisa «Se muestran los 2000 más recientes»).
3. **Valor del inventario distinto entre la ficha y el Kardex.** La ficha y el listado calculan existencias × costo promedio
   **redondeado**; el Kardex usa el valor exacto acumulado. Ejemplo: 3 unidades que costaron $10,00 en total → promedio $3,33 → la ficha
   dice $9,99 y el Kardex $10,00 (§12: consistencia entre Kardex general y ficha).
4. **La exportación no identifica a quién la generó** (§10: «Responsable de la exportación»).
5. **El Kardex de la ficha repite la columna Producto** y no muestra documento, entrada, salida ni costo (§7).
6. **Las series alargan la tabla:** se listan todas en la celda del producto (§5: «6 series registradas» desplegable).
7. **Etiquetas largas:** «Cambio de precio de venta · sin movimiento de existencias» y «Corrección de costo · sin movimiento de
   existencias» más un chip adicional; el pedido pide «Cambio de precio» compacto con el detalle desplegable (§6).
8. **Consultas repetidas por movimiento** (unidades, proveedor y cliente de uno en uno): el tiempo crece con el historial.

### Falta (no es error, es nuevo)

- Encabezado con Exportar, Actualizar, Filtros avanzados y Configuración de columnas; contador de filtros activos con limpieza individual.
- Búsqueda por código, SKU, descripción y serie en un solo campo; filtro «Productos archivados» visible.
- Paginación en el servidor; encabezado fijo; números a la derecha; fila expandible con identificador de auditoría.
- §9: existencias y costo **anteriores y posteriores** ya se calculan; falta mostrarlos con el identificador de auditoría (`m<id>`).
- §11 ADI Inventory Intelligence: existencias negativas, unidades físicas ≠ series disponibles, inventario sin movimiento prolongado y
  posibles movimientos duplicados (hoy solo existe la alerta de existencias bajas).

## Plan

2. Servidor: paginación y exportación completas, valor único (exacto) en ficha y Kardex, consultas agrupadas, responsable en la exportación.
3. Kardex general compacto: encabezado de acciones, filtros con contador, tabla con columnas del pedido y fila expandible, series plegadas.
4. Ficha del producto: Kardex sin columna Producto con las columnas del §7.
5. ADI Inventory Intelligence (solo lectura) en el centro de notificaciones existente.
6. Pruebas (§12) con base temporal, capturas a 320, 390, 1024, 1366 y 1920 px. Sin migraciones previstas.
7. Presentación para revisión; publicación solo con autorización.
