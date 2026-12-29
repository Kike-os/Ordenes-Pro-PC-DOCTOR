# Inventory Center Premium 6.0 — Catálogo de productos (Enterprise Compact)

Rediseño del Catálogo del Centro de Inventario según la imagen de referencia del 28/12/2026. Se construye sobre Inventory
Control Premium 5.0 (conteo físico, garantías, trazabilidad, ADI Inventory Intelligence), que se publica junto con esta versión.

## Qué no cambia

- No se eliminan productos ni registros. No se modifican costos, precios, existencias, reservas ni series.
- Ventas, presupuestos, facturación y órdenes de servicio funcionan igual que antes.
- El inventario sigue siendo solo de administración, y el servidor valida cada acción.
- Migraciones: 147 (conteo físico) y 148 (reclamaciones de garantía) vienen de Inventory Control 5.0 y son aditivas.
  Aplicarlas desde Sistema con un respaldo verificado. Esta versión no agrega migraciones propias.

## Pantalla

| Elemento | Detalle |
|---|---|
| Encabezado | Icono, «Catálogo de productos» y «Nueva ficha» |
| Indicadores | Activos (azul, Package), En el mínimo (ámbar, TriangleAlert), Sin existencias (rojo, PackageX), Dados de baja (gris, Trash2), Archivados (violeta, Archive) |
| Buscador | Un solo campo, con el lector de códigos (ver abajo); el buscador general del centro no se repite en el catálogo |
| Filtros | Categoría, Marca, Estado y Columnas (preferencia por usuario en este navegador) |
| Tabla | Producto (foto de 44×44 px, nombre, marca y código interno), Costo prom., Precio de venta, Físicas, Reservadas, Disponibles (en negrita), Estado y Acciones (Editar y ⋯) |
| Paginación | «Mostrando a–b de N productos», 10, 25, 50 o 100 por página (se guarda), y páginas numeradas |

- **Indicadores:** cada tarjeta filtra el catálogo; al pulsarla de nuevo se quita el filtro. Los totales vienen del servidor en cada consulta.
- **Buscador:** busca por nombre, SKU, código interno, número de serie, marca, modelo, categoría y código de barras.
  - Enter busca al instante, así que funciona con lectores de códigos.
  - El botón de escaneo deja el campo listo para leer.
- **Tabla:** las filas miden de 60 a 68 px y el encabezado queda fijo. El orden se calcula en el servidor y se marca con `aria-sort`.
  - Los nombres largos se ven en dos líneas como máximo, con descripción emergente y el panel desplegable.

## Estados

El color se toma de las reglas del servidor: `stock_state`, reservas y vista.

| Estado | Color | Regla |
|---|---|---|
| Normal | verde | Existencias sobre el mínimo |
| En el mínimo | ámbar | Existencias iguales al mínimo |
| Stock bajo | naranja | Existencias entre 0 y el mínimo |
| Sin existencias | rojo | 0 existencias |
| Reservado | azul | Hay existencias, pero todas reservadas |
| Dado de baja | gris | Ficha desactivada |
| Archivado | violeta | Ficha archivada |

## Panel desplegable

Se abre con la flecha de cada fila. Muestra solo datos reales y, donde falta un dato, lo indica sin inventarlo:

- fotografía ampliada y descripción;
- SKU, código interno, marca, modelo, categoría y código de barras;
- ubicación en bodega, proveedor y garantías;
- costo de adquisición, costo promedio, precio con y sin IVA, utilidad, margen y valor del saldo, con aviso rojo si el precio está bajo el costo;
- series por unidad;
- reservas con enlace a su orden;
- últimos movimientos.

## Menú de acciones (⋯)

Cada acción lleva su icono:
- Ver ficha completa, Editar producto.
- Registrar entrada, Registrar salida.
- Consultar números de serie, Imprimir etiquetas.
- Consultar movimientos, Consultar rentabilidad, Consultar garantía.
- Agregar a presupuesto: abre una proforma con la línea real del producto.
- Agregar a venta: abre una nueva venta.
- Reservar.
- Consultar historial.
- Desactivar producto, con confirmación; no borra nada.
- Archivar producto.

Comportamiento del menú:
- Se coloca solo hacia arriba o hacia la izquierda para no quedar cortado.
- Se maneja con teclado (flechas, Inicio, Fin, Escape).
- Ofrece a cada rol solo las acciones que le corresponden.

## ADI Assistant

Se agregan dos reglas de solo lectura a las de Inventory Control 5.0. Se muestran en el centro de alertas existente, que ya evita
los avisos repetidos:

- `inventario_por_agotarse` (media): productos en su mínimo o por debajo, que aún tienen existencias.
- `inventario_bajo_costo` (alta): precio de venta sin IVA menor que el costo promedio.

Ya existían agotados, series repetidas, baja rotación (sin movimiento), inconsistencias, variaciones de costo y reposición sugerida.

## Adaptación a cada pantalla

- **Escritorio:** se probó a 1366, 1440, 1920 y 2560 px.
- **Tabla estrecha:** si el contenedor es angosto, la tabla pasa a una tarjeta por producto con la misma información (768, 390 y 320 px).
- No hay desplazamiento horizontal ni etiquetas cortadas.

## Pruebas

- `local/tests/test_inventory_center_60.py`, con datos ficticios en una base temporal.
- Las capturas están en `/workspaces/respaldos-ordenes-pro/capturas/inventario-60/`.
