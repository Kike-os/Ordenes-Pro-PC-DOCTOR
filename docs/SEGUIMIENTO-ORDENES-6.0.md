# Seguimiento de Órdenes Premium 6.0 — Enterprise Compact

Rediseño de las filas del módulo «Seguimiento de Órdenes» del inicio (`renderTracking` en `local/static/app.js`).
No cambia la base de datos, los cálculos financieros ni las reglas de negocio: solo se agregan a la respuesta de
`/api/tracking` dos campos de lectura que ya existían en la orden (`estimated_delivery` y `delivered_at`).

## Dos filas por orden (escritorio y tableta, desde 861 px)

| Fila | Contenido |
|---|---|
| Superior | Orden y equipo · estado con icono · progreso de cinco etapas · indicador de entrega · Ver, Historial, QR, Imprimir |
| Inferior | Cliente · Presupuesto y pago · Último movimiento (fecha y hora completas) · Técnico (iniciales y nombre completo) |

- La fila es una cuadrícula CSS (`grid-template-areas`) sobre la misma tabla. Las siete celdas, sus `data-label`,
  el carrusel, el orden y la sincronización no cambian. El encabezado de columnas queda solo para lectores de pantalla.
- La fila inferior tiene tres columnas del mismo ancho. Los nombres largos del técnico pasan a una segunda línea.
- De 861 a 1279 px, QR e Imprimir muestran solo el icono, con descripción emergente y nombre accesible.
- En móvil (860 px o menos) se mantiene la tarjeta por orden con el menú «Más».

## Colores por estado real

| Estado del sistema | Tono |
|---|---|
| Pendiente (Recibido) | Azul |
| Diagnóstico, Revisión recurrente | Celeste |
| Reparación, Pruebas y calidad | Violeta |
| Presupuesto, Esperando cliente (Esperando aprobación) | Amarillo |
| Esperando repuesto | Naranja |
| Listo, Espera de entrega | Verde |
| Entregado | Verde esmeralda |
| Cancelado (si existe el estado) | Gris |
| Entrega vencida | Rojo (línea lateral, fondo suave e indicador) |

## Indicador de entrega

- **Entrega vencida** aplica la misma regla que el inicio: hay una fecha estimada, ya pasó y la orden no está
  entregada ni en espera de entrega.
- **Entrega hoy**, **Entrega <fecha>** o **Sin fecha de entrega**. No se supone ningún retraso si no hay fecha.
- Una orden entregada muestra **Entregado el <fecha>**.

## Al entregar

Se cierran los indicadores operativos de la fila: sin aviso de vencida, sin la marca «Nuevo» y sin la línea de
prioridad. Se conservan el historial completo, el contador del panel y el saldo pendiente (en «Presupuesto y pago»).

## Movimientos leídos y sin leer

Si quedan movimientos pendientes de leer, la marca rosada «Nuevo» (o «N nuevos») aparece junto al último movimiento,
y el contador del botón Historial sigue igual que antes. Un movimiento ya leído se muestra con un tono más suave.

## Botones

| Botón | Icono Lucide | Color |
|---|---|---|
| Ver | Eye | Cian |
| Historial | History | Violeta |
| QR | QrCode | Gris azulado |
| Imprimir | Printer | Gris azulado |
| Crear presupuesto | Plus, en «Presupuesto y pago» | Azul |

- Los botones miden 32 px de alto, con radio de 9 px y transiciones de 180 ms.
- Tienen foco visible con teclado, descripción emergente y nombre accesible.
- Mientras se abre un panel se marcan con `aria-busy` y no admiten un segundo clic.
- Con movimiento reducido no hay animaciones.

## Pruebas

- `local/tests/test_tracking_60.py` (datos ficticios en una base temporal). Comprueba:
  - las dos filas y los colores;
  - la entrega vencida, hoy, futura y sin fecha;
  - el técnico con iniciales y nombre completo, y la fecha y hora sin cortes;
  - los botones: alto, radio, colores y que funcionen;
  - el cierre al entregar;
  - los anchos de 1920, 1440, 1366, 1024, 768, 390 y 320 px sin desbordamiento.
- En `test_tracking_premium_80.py`, la comprobación de las cuatro filas visibles usa ahora la altura real del
  encabezado (0 px).
- Capturas: `/workspaces/respaldos-ordenes-pro/capturas/seguimiento-60/`.
