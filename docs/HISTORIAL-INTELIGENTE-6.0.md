# Historial Inteligente Premium 6.0

Versión: v1.30.39.
- **Migración nueva:** `154_history_reads.sql`, aditiva y de riesgo bajo, que solo crea la tabla `order_history_reads`.
- **Datos:** el historial (`order_history`) sigue siendo inmutable. No se borra ni se modifica ningún registro, pago ni dato financiero.
- **Diseño:** la imagen de referencia no llegó. Sigue el texto del pedido y el estilo oscuro compacto del Seguimiento 8.0.

## Contador inteligente

- **Qué cuenta:** el botón **Historial** del Seguimiento de Órdenes muestra solo los movimientos **pendientes de leer** por el usuario, en un contador circular rosado. Ya no muestra el total histórico, que pasa a verse dentro del panel.
- **Cuándo se oculta:** el contador desaparece por completo cuando llega a cero.
- **Acciones propias:** lo que hace el propio usuario no le genera pendientes.
- **Movimientos antiguos:** lo anterior a la instalación cuenta como leído y nunca se notifica como novedad. La primera vez que se calcula, se guarda en `system_state` una línea base con el último movimiento existente.
- **Novedades:** cada sincronización del Seguimiento (cada 30 s, o al volver a la pestaña) trae el contador actualizado, sin recargar la página. Cuando sube, se anima una sola vez. Las filas se repintan solo si cambian, así que no hay avisos duplicados.

## Lectura automática

- **Cuándo se marca:** al abrir el panel y cargarse el historial, se marca como leído **hasta el último movimiento cargado**. Lo que llegue después sigue pendiente.
- **Dónde se guarda:** en la base de datos, por usuario y orden. Se conserva al cerrar sesión, al recargar la página o al entrar desde otro dispositivo. La marca nunca retrocede.
- **Qué se ve:** el panel muestra un doble check con **«Leído · Todo leído»**, y el contador del botón desaparece.

## Órdenes entregadas

- **Pendientes:** una orden entregada no tiene pendientes para nadie, tampoco las que ya estaban entregadas antes de esta versión. El botón queda en color neutro, sin contador ni animación.
- **Registros:** se conservan y se pueden consultar.
- **Mientras sigue entregada:** no se generan alertas de historial.
- **Al reabrirla:** solo cuentan los movimientos posteriores a su última entrega.
- **Entrega parcial:** cada equipo es su propia fila, así que los equipos pendientes siguen con su seguimiento activo.
- **Saldos:** las alertas financieras de saldo pendiente son independientes y no cambian.

## Panel lateral

- Línea de tiempo vertical con iconos, agrupada por fecha: Hoy, Ayer y luego cada fecha.
- Buscador interno.
- Filtros por categoría, con su contador: Estados, Seguimiento, Presupuestos, Pagos, Incidencias y Otros.
- Quién registró cada movimiento, con la etiqueta **Manual** (una persona) o **Automático** (el sistema).
- Los movimientos que estaban pendientes al abrir aparecen marcados como **Nuevo**.
- **Imprimir / PDF** del historial completo, en `/api/tracking/<id>/history.pdf`. Es solo para administración y técnicos, y queda registrado en la auditoría.
- Compacto a 1366×768, a pantalla completa en el móvil. Se cierra con Escape, con el botón ✕ o pulsando fuera.

## Instalación en producción

Vercel no aplica migraciones solo. Después de publicar:
1. Ve a **Sistema → Migraciones**.
2. Aplica la **154** (pide un respaldo verificado de las últimas 24 horas).

Hasta entonces, el historial funciona igual que antes, sin contador ni lectura automática. El panel lo indica.

## Archivos

- `local/migrations/154_history_reads.sql` y `MANIFEST.json`.
- `local/history_reads.py`: pendientes, línea base y lectura.
- `local/history_report.py`: el PDF.
- `local/app.py`:
  - `unread` en `/api/tracking`;
  - estado de lectura en `/api/tracking/<id>`;
  - `POST /api/tracking/<id>/read`, con CSRF;
  - el PDF.
- `local/static/app.js`: `hx6Paint` y `historyDrawer`. El botón y el menú «Más» muestran los pendientes.
- `local/static/app.css`: bloque «Historial Inteligente Premium 6.0».
- `local/tests/test_history_60.py`, más el ajuste de `test_stable_count` y `test_compact_views`: el contador del botón ahora es de pendientes, por requisito.

## Pruebas

Base temporal con datos ficticios:
- los movimientos antiguos no cuentan, ni tampoco las acciones propias;
- otro usuario sí genera pendientes;
- la lectura llega solo hasta lo cargado, nunca retrocede y persiste en otra sesión;
- CSRF y validaciones;
- orden entregada, reapertura y entrega parcial;
- PDF y auditoría;
- funcionamiento sin la migración;
- la migración es aditiva.

En el navegador:
- el contador rosado muestra 3 y la otra orden no muestra contador;
- el panel agrupa por fecha y marca los nuevos, Manual y Automático y el técnico;
- «Leído · Todo leído»;
- búsqueda y filtro;
- el contador sigue oculto al recargar;
- una novedad reaparece sin recargar;
- una orden entregada queda neutra;
- 390 y 320 px sin desbordamiento;
- sin errores de consola.

Capturas en `respaldos-ordenes-pro/capturas/historial-60/`.
