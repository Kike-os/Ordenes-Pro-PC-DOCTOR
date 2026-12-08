# Inventory Control Premium 5.0 · Centro de Inventario

Pedido del 09/12/2026. Integra **Kardex Inventory Premium 4.0** (auditoría en [KARDEX-INVENTORY-PREMIUM-4.0.md](KARDEX-INVENTORY-PREMIUM-4.0.md)).
Rama `kardex-premium-4.0` desde **v1.27.0**. Ninguna fase borra ni reescribe movimientos: toda corrección es compensatoria y auditada.

## Fase 1 — Auditoría (09/12/2026)

### Componentes

- **Servidor:** `inventory.py` (movimientos, costo promedio, compras, proveedores), `inventory_center.py` (catálogo, fichas, unidades,
  Kardex, reservas, traslados, reportes, garantías), `purchase_intake.py` (ingreso desde XML), `licenses*.py` (licencias digitales).
- **Interfaz:** `static/inventory.js` (Centro de Inventario completo) y sus estilos en `app.css`.
- **API:** 39 rutas `/api/inventory/*` (panel, catálogo, ficha, registro, salida, reservas, traslados, Kardex, reportes, series,
  garantías, licencias, compras, proveedores, etiquetas, reinicio y archivo).
- **Tablas:** `inventory_items/units/movements/movement_units/reservations/transfers/cost_corrections/events/categories/brands/
  families/prefixes`, `catalog_items/price_history`, `purchases/purchase_items/purchase_reversals/purchase_files`, `suppliers`,
  `supplier_item_codes` y las tablas de licencias.
- **Pruebas existentes:** `test_inventory*`, `test_purchase_intake`, `test_smart_catalog*`, `test_catalog_*`, `test_license_*`.

### Ya existe y se conserva

| Pedido | Estado |
|---|---|
| §4 Navegación lateral | Grupos Resumen, Productos, Compras, Operaciones y Control; plegable con preferencia guardada; sección activa marcada |
| §6 Buscador | Productos, unidades por serie o código y licencias; acepta lectores USB (actúan como teclado) |
| §8 Ficha | Resumen, Unidades y series, Ventas y precios, Garantías, Kardex e historial |
| §9 Ingreso | Proveedor, varias partidas, series, confirmación, `request_key`, transacción; ingreso desde XML de factura |
| §10 Salidas | Motivos venta, uso en orden, devolución a proveedor, ajuste, baja; series; vínculo con la orden; sin superar lo disponible |
| §14 Costos | Costo promedio ponderado móvil en centavos enteros; margen sobre el precio neto; historial de precios aparte del costo |
| §16 Licencias | Claves cifradas, enmascaradas y con permisos (License Management 5.0) |
| §18 Integración | Reserva no descuenta; consumo en orden vinculado; venta y factura sin doble salida; reversión de compra compensatoria |

### Errores confirmados (además de los 8 del Kardex 4.0)

9. **Búsqueda de licencias con la hora del servidor** (`datetime.now()` sin zona) en lugar de la hora de Ecuador.
10. **El buscador no encuentra documentos de compra** (§6).
11. **No existe el recargo sobre costo**: solo el margen sobre el precio, sin separar ambos conceptos (§14).

### Falta (nuevo)

- §13 **Conteo físico y conciliación**: no existe. Necesita tablas nuevas (sesión de conteo, líneas, aprobación) → **migración aditiva**.
- §4 Accesos de menú para Reservas, Ajustes, Conteo físico, Auditoría y Rentabilidad (hoy dentro de Movimientos, Kardex y Reportes).
- §7 Paginación del catálogo en el servidor y selección de columnas; §5 gráficos de entradas y salidas, y de valoración.
- §11 Estados de unidad «Entregado», «Instalado» y «En garantía» (hoy: disponible, reservada, vendida, consumida, devuelta, baja).
- §19 ADI Inventory Intelligence: existencias negativas, series ≠ unidades, baja rotación, variaciones de costo, reposición.

## Plan por fases (cada una se prueba antes de seguir)

1. Auditoría (esta página). 2. Kardex y valor único: errores 1–8 (exportación y paginación completas, valor exacto en ficha, columnas,
series plegadas, responsable en la exportación). 3. Catálogo y fichas. 4. Compras, salidas y series. 5. Conteo físico y conciliación
(migración aditiva con respaldo). 6. Licencias, proveedores y garantías. 7. ADI Inventory Intelligence. 8. Seguridad, rendimiento y
pruebas finales. Cada fase terminada y probada se publica como versión propia.

## Avance

- **Fase 2 (Kardex, `6d0094c`):** errores 1–8 corregidos. Paginación del servidor (`kardex_page`), exportación con todos los
  movimientos filtrados, valor exacto único en ficha, catálogo, reportes y Kardex, «Generado … por <usuario>» en el PDF, tabla compacta con
  series plegadas, etiquetas cortas y fila con identificador de auditoría; ficha sin columna Producto; filtros principales, «Filtros
  avanzados (n)» y chips; tarjetas cuando el ancho disponible no alcanza (sin columnas financieras ocultas). Pruebas `test_kardex_premium_40`.
- **Fase 3 (catálogo y ficha):** orden y página del catálogo en el servidor (`catalog_page`); columnas Físicas, Reservadas y
  Disponibles; acciones contextuales (ver, editar, series, entrada, salida, vender, reservar, Kardex, garantía, etiqueta, archivar) con
  las de administración solo para administración y validadas en el servidor; archivar desde el catálogo con el archivo auditado
  existente (motivo y palabra de confirmación). Ficha con la pestaña **Compras y costos** (costo promedio, último costo y proveedor,
  proveedores, entradas con corrección de costo): el Kardex ya no repite las entradas. **Margen** (utilidad ÷ precio sin IVA) y
  **recargo** (utilidad ÷ costo) separados; sin costo registrado no se calcula el recargo. Pruebas `test_inventory_control_50`.
- **Fase 4 (compras, salidas y series):** estado de trazabilidad de cada unidad **derivado** de lo registrado, sin cambiar el estado
  guardado: disponible, reservado, vendido, entregado, instalado en equipo (consumida en una orden), en garantía (entregada con la
  garantía de PC-DOCTOR vigente), devuelto y dado de baja. Historial cronológico único de la unidad (movimientos, eventos y reservas).
  Series repetidas en el historial señaladas para revisión (la base ya impide dos en existencia). Ingreso de compra: costo anterior y
  promedio de cada producto y aviso de diferencia de ±20 % (solo informa). **Corregido:** el margen del ingreso restaba el costo sin IVA
  al precio CON IVA y salía inflado; ahora usa el precio sin IVA y muestra también el recargo. **Corregido:** la garantía de la ficha de
  la unidad usaba la fecha del servidor; ahora la de Ecuador. Salida «Transferencia a otra ubicación» lleva al traslado (no descuenta).

- **Fase 5 (conteo físico, migración 147 aditiva):** sesiones de conteo con foto de las existencias al crearse (todo o una
  categoría), cantidad física a granel y escaneo de series o códigos internos (lector USB), conciliación con sobrantes, faltantes, valor al
  costo promedio, unidades no encontradas y escaneadas sin existencia, exportación CSV. Contar no cambia existencias; solo administración
  aprueba con motivo y cada diferencia genera un ajuste compensatorio (`inventory.move`, `request_key` por línea, sin doble ajuste). Si las
  existencias cambiaron después del conteo, se pide recontar. Conteos y líneas no se borran. Sin la migración 147 la sección lo indica.
  Pruebas `test_ic6`–`test_ic8` (320, 390 y 1366 px).
- **Fase 6 (garantías, proveedores y licencias, migración 148 aditiva):** vista de garantías con dos pestañas, **otorgadas al
  cliente** (PC-DOCTOR y fabricante, con el responsable que registró la salida) y **de compra** (la del proveedor, solo si se registra con
  sus fechas; nunca se estima). Reclamaciones del cliente o al proveedor con historial inmutable (abierta → en proceso → resuelta o
  rechazada, con resolución obligatoria). Aviso de vencimientos en 30 días. Ficha del proveedor con pestaña **Garantías**. Errores 9 y 10:
  el buscador usa la hora de Ecuador para las licencias y encuentra documentos de compra (número, proveedor o RUC). Licencias: ya
  cumplían (claves cifradas, enmascaradas, fuera de exportaciones). Pruebas `test_ic9` y `test_ic10` (320, 390 y 1366 px).
- **Fase 7 (ADI Inventory Intelligence, solo lectura):** `inventory_intelligence.analyze` detecta agotados, bajo el mínimo, series
  repetidas, existencias negativas o distintas de las unidades con serie, movimientos posiblemente duplicados (mismo producto, motivo,
  cantidad y usuario en 2 minutos), baja rotación (90 días sin ventas ni uso), variaciones de costo ≥ 20 % y garantías por vencer, y
  sugiere reposición con su base de cálculo (mínimo − existencias + consumo de 30 días). Alertas en el centro de notificaciones de ADI
  (reglas `inventario_*`, sin bloquear la pantalla), consulta de ADI ampliada y tarjeta en **Alertas**. ADI no escribe: no mueve
  existencias, no cambia costos ni aprueba ajustes; sin claves ni datos de clientes. Pruebas `test_ic11` y `test_ic12`.
- **Fase 8 (navegación, panel, seguridad y rendimiento):** menú por grupos del pedido (Resumen, Productos con Garantías, Compras,
  Operaciones con Reservas y traslados, Ajustes y Conteo físico, Control y análisis con Kardex, Auditoría, Reportes, Rentabilidad y
  Configuración), sin opciones duplicadas; el acceso anterior «Movimientos» abre «Reservas y traslados». **Ajustes** reutiliza el
  Kardex y los diálogos existentes. **Auditoría**: bitácora paginada en el servidor (usuario, fecha, operación, detalle, identificador).
  **Rentabilidad**: ingreso sin IVA del precio registrado en cada venta menos el costo aplicado del Kardex; ventas sin precio no se
  estiman. Panel con existencias físicas y reservadas, y gráficos (entradas y salidas por mes, valor por categoría, rotación) solo con
  datos suficientes, con leyenda, valor al pasar el cursor y tabla equivalente; paleta corporativa validada para daltonismo.
  Rendimiento: ADI Inventory Intelligence analiza 500 productos y 10 000 movimientos en 0,25 s (instantánea de 60 s). Todas las rutas
  nuevas son de administración y validadas en el servidor. Pruebas `test_ic13`–`test_ic15`.
