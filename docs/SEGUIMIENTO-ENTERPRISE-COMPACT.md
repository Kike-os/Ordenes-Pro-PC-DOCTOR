# Seguimiento de Órdenes Premium 6.0 · rediseño integral (v1.31.2)

Rediseño visual del seguimiento del inicio (`section.tracking-pro`, `#operations-activity.trk8`). Sin cambios de lógica, permisos ni base de datos.

- **Cabecera:** título de 18 px, estado «En vivo · sincronizado hh:mm» en una píldora y botón «Historial completo» con icono.
- **Indicadores:** cuatro tarjetas iguales (azul, verde, turquesa y ámbar) con cifra destacada y el importe por cobrar en la de saldo.
- **Herramientas:** pestañas con contador, buscador y filtros a la misma altura.
- **Cada orden es una tarjeta** con separación de 8 px y línea de color del estado (rojo si la entrega está vencida, ámbar o rosa por prioridad):
  - desde 1366 px, cinco columnas: orden y cliente · estado técnico · presupuesto y pagos · último seguimiento (con el técnico) · acciones;
  - de 861 a 1365 px, dos franjas: orden, estado, presupuesto y acciones arriba; cliente, último seguimiento y técnico abajo;
  - en móvil se mantiene la tarjeta vertical, con el nombre y el autor del movimiento en dos líneas.
- **Altura uniforme** (156 px en escritorio, 158 px en tableta): el desplazamiento automático avanza una orden completa y se pausa
  mientras el usuario interactúa (comportamiento existente).
- **Novedades:** insignia pequeña «NUEVO» junto al título del seguimiento, con una animación breve al aparecer (sin animación si se
  reduce el movimiento). El contador sigue en Historial. Al leer el historial desaparecen la insignia y el contador al instante.
  En órdenes entregadas no se muestra ni la insignia ni el contador.
- **Pruebas:** `local/tests/test_tracking_ecp.py` (1366 y 1920; Activas, Entregadas y Todas; lectura del historial) y las de seguimiento
  actualizadas a la nueva distribución.

## Columna Acciones Enterprise Compact Premium (v1.31.4)

- Corrige el botón **Imprimir** cortado: la columna Acciones tenía 304 px fijos y la celda recortaba el contenido; en 1920 px los botones con nombre no cabían.
- Desde 1280 px la tabla de cinco columnas reparte el ancho real del contenedor: orden y cliente 24 %, estado técnico 18 %, presupuesto y pagos 17 %, último seguimiento 23 % y acciones 18 %. Entre 861 y 1279 px (por ejemplo, 1366 px con zoom al 125 %) se mantiene la vista de dos franjas.
- Botones de 34 × 34 px, iconos Lucide de 17 px (Eye turquesa, History violeta, QrCode azul, Printer gris plateado), separación de 6 px, radio de 8 px, fondo translúcido y transiciones de 180 ms.
- La celda de acciones es un contenedor (`container: trkacts`). Con 390 px o más, los botones muestran también su nombre. Por debajo de 170 px, Historial, QR e Imprimir pasan al menú «Más». Los móviles usan el menú existente.
- Descripción emergente propia (`data-tip`), sin `title` duplicado. El nombre accesible completo queda en `aria-label`. El contador de Historial se muestra en la esquina superior derecha sin cambiar el ancho del botón.
- La celda ya no usa `overflow: hidden`: los botones caben por construcción.
- Prueba: `local/tests/test_tracking_acciones.py` (1280, 1366, 1440 y 1920 px, zoom 100 % y 125 %, nombres largos y 12 novedades).
