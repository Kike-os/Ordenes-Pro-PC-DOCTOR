# Seguimiento de Órdenes · Enterprise Compact Premium (v1.31.2)

Corrección visual del seguimiento del inicio (`#operations-activity.trk8`), sin cambios de lógica ni de base de datos.

- Filas de altura uniforme (132 px en escritorio): el desplazamiento automático avanza una orden completa cada vez.
- Cliente en hasta dos líneas; último movimiento con título (hasta dos líneas) y fecha, hora, tiempo relativo y autor sin cortes.
- Movimientos sin leer: insignia pequeña «NUEVO» junto al título (antes una barra rosada del ancho de la columna). El número de pendientes
  sigue en el contador de Historial y ambos desaparecen al leer los movimientos.
- Separación entre órdenes y alineación vertical de estados, fechas, clientes y botones.
- Prueba: `local/tests/test_tracking_ecp.py` (1366 × 768 y 1920 × 1080; Activas, Entregadas y Todas).
- Pendiente conocido anterior a esta versión: en 1024 px asoma 1–2 px del estado de la orden siguiente en el borde inferior.
