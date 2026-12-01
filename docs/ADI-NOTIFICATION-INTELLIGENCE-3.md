# ADI Notification Intelligence 3.0 — Adaptive Side Panel

Sustituye la ventana flotante de la campana (`docs/CENTRO-NOTIFICACIONES.md`). Las fuentes de los avisos, sus permisos, la lectura y la ocultación por
persona no cambian.

## Panel lateral

- `#ani-shell` es un contenedor flex con dos columnas: `#ani-col` (encabezado y área de trabajo) y `#ani-panel` (340 px, o 52 px contraído). El panel
  está en el flujo: **el contenido se reorganiza y nunca queda debajo**. No hay fondo oscurecido, bloqueo ni captura del foco.
- Con el panel abierto las reglas responsive del sistema se evalúan con el ancho real del contenido (`aniMedia`), sin tocar los módulos.
- Si el contenido quedaría con menos de 900 px, la campana abre la vista independiente `#notices?vista=notificaciones`.
- Encabezado: sin leer, total, alertas activas, sonido, fijar, contraer, configuración y cerrar. Pie: marcar todas y ver historial.
- Categorías con avisos reales (las vacías no aparecen), plegables. Avisos equivalentes agrupados con su cantidad.
- Las novedades se anuncian en una franja dentro de la página (la empuja); ya no hay avisos emergentes de notificaciones sobre el contenido. Los mensajes
  breves que confirman una acción propia siguen siendo los de siempre.
- Las ventanas modales (órdenes, citas, presupuestos) se abren por encima del panel.

## Motor (`local/notification_engine.py`)

- Categoría y prioridad (crítica, alta, media, baja) por reglas fijas. Contadores sobre todos los avisos visibles, no solo los 40 que viajan al panel.
- Detecta además: presupuestos sin respuesta (más de 48 h), WhatsApp fallidos y correos de citas fallidos (7 días).
- **Leer no resuelve.** Una alerta operativa sigue activa hasta que su condición desaparece; entonces pasa a «resuelta» y queda en el historial. Se exige
  su ausencia en dos revisiones separadas (90 s) para que un fallo momentáneo no la cierre. Si vuelve, se abre una alerta nueva.
- El ciclo de vida lo actualiza la consulta de administración; sin acceso al correo no se juzgan sus alertas. Cada persona ve solo lo que le corresponde.

Migración **140** (`notification_alerts`), aditiva y aplicable desde Sistema. Sin ella el panel funciona y no hay historial de resueltas.

## Preferencias, sonido e historial

- Sonido, modo silencioso, panel fijo, contraído y categorías plegadas se guardan por usuario en el servidor y en el equipo.
- Tonos por prioridad generados en el navegador, tras una interacción, con un mínimo de 6 s entre ellos (también entre pestañas). Al recargar no suena nada antiguo.
- Historial: buscador, categoría, prioridad, desde y hasta, sin leer, leídas, alertas activas, alertas resueltas y páginas de 20.

## Pruebas

`test_notifications_3.py` y `test_notifications_3_ui.py`: 17 módulos a 1280, 1366, 1440 y 1920 px con el panel abierto; 1024, 768, 390 y 320 px en vista
independiente; ventanas, preferencias, agrupación, sonido, contadores, filtros, paginación, contenido HTML y movimiento reducido.
