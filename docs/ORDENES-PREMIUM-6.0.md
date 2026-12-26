# Órdenes de Reparación Premium 6.0 · Enterprise Compact

Rediseño del listado de órdenes (`#orders`). Solo cambia la pantalla del listado. No cambian la base de datos, la numeración, el historial, las proformas, la facturación, los pagos, WhatsApp, el portal, las notificaciones, ADI ni los permisos.

## Encabezado
- El título pasa a ser «Órdenes de reparación» y el botón «+ Nueva orden» queda arriba a la derecha.
- Se conservan el logo, el nombre PC-DOCTOR S.A. y la campana; no se duplica nada.
- Al salir del listado (detalle de la orden u otro módulo) se retiran las clases `ord6-view`, `ord6` y `ord6-new`. Así estos estilos no alcanzan a otros módulos.

## Indicadores
`/api/orders` devuelve `summary`, calculado sobre **todas** las órdenes y no solo sobre la página visible.

| Indicador | Estados |
|---|---|
| Total | todos |
| En diagnóstico | pendiente, diagnóstico, revisión recurrente |
| Por aprobar | presupuesto, esperando cliente |
| En reparación | reparación, esperando repuesto, pruebas |
| Para retirar | listo, espera de entrega |
| Entregadas | entregado |
| Vencidas | órdenes no entregadas que superan el plazo de permanencia |

«Vencidas» es una condición adicional: no cambia el estado técnico de la orden y usa el filtro existente `stay=overdue`.

- Un clic en un indicador filtra el listado (`group=<clave>`). Un segundo clic quita el filtro.
- Si el grupo no existe, el servidor responde 400.

## Barra de herramientas
Todo va en una sola fila:
- búsqueda con espera de 300 ms: orden, cliente, cédula/RUC, teléfono, marca, modelo o serie. Enter con un código de orden abre esa orden;
- selector de estado;
- «Solo activas»;
- «Filtros»: abre un panel lateral con fechas, cliente y equipo;
- botón de actualizar;
- «Limpiar».

## Tabla
Columnas: Orden/Equipo, Cliente, Estado, Pago, Ingreso, Permanencia en taller, Técnico y Acciones.

- La marca repetida («HP HP Pavilion») se muestra una sola vez («HP Pavilion»). El dato guardado no cambia.
- Acciones: Ver orden, Imprimir ticket (abre la vista previa), WhatsApp (abre el centro oficial con confirmación) y Más opciones (el mismo menú de antes).
- Los botones tienen protección contra doble clic.

## Permanencia en taller (sin cambios)
- Se usa la misma llamada `stayMeter(row.stay,'compact',{id,code})`. Ninguna regla nueva alcanza `.order-stay` ni `.stay-pro-*`.
- La columna conserva el ancho proporcional original: `(ancho de tabla − 252 px) × 19,541 %`, calculado con unidades de contenedor.
- `test_ordenes_60.StayIntactTests` compara la estructura, las clases, los tamaños y los estilos calculados de cada nodo con la huella tomada del código publicado (v1.30.32), a 1366, 1920, 390 y 320 px. Admite una diferencia máxima de 0,15 px por redondeo de subpíxel.

## Movimiento automático
Los controles pasan al pie de la tabla:
- interruptor, Pausar/Reanudar y estado;
- velocidad Lenta/Normal/Rápida, guardada en este navegador.

Se pausa con el cursor encima, el foco, los menús, los filtros y los diálogos. Al volver de una orden, el listado regresa a la misma posición.

## Actualización en vivo
- El listado repite su misma consulta cada 30 s mientras la pestaña está visible, y también cuando llega un evento de notificación.
- Las filas se actualizan en su lugar sin mover la posición, y las que cambiaron se resaltan 2 s. Los indicadores también se actualizan.
- Si hay un diálogo o un menú abierto, la actualización espera.

## Pruebas
`local/tests/test_ordenes_60.py`: contadores frente a la base, grupos, filtros, búsqueda, panel de filtros, acciones, doble clic, movimiento automático, actualización en vivo, posición al volver, paginación y adaptación a 1366, 1440, 1536, 1920, 1024, 768, 390 y 320 px.

Se usan una base temporal y datos ficticios; no se envían mensajes ni se imprime.
