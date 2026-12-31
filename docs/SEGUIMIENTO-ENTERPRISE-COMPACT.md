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
