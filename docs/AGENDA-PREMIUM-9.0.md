# Agenda Premium 9.0 · Enterprise Compact

Rediseño del módulo administrativo **Agenda de citas** (`renderAgenda` en `local/static/app.js`, estilos acotados a `.agenda-v9` en `local/static/app.css`). Sin cambios de backend, migraciones ni datos.

## Estructura
- **Franja superior única**: icono, «Agenda de citas», estado de actualización, vistas Lista/Día/Semana/Mes, búsqueda, Filtros, Opciones, Calendario y Nueva cita. Por debajo de 1280 px pasa a dos filas.
- **Dos columnas (CSS Grid 7fr/3fr)** que empiezan a la misma altura: tabla (70 %) y panel lateral (30 %). El panel nunca empuja la tabla en escritorio.
- **Menú Opciones**: «Movimiento automático» (mismo `cascadePanel`, misma preferencia `ordenes-pro:cascada:agenda`) y la tarjeta de Configuración de la agenda (solo administración).

## Tabla
- Encabezado fijo, filas de 56 px, texto de 13–14 px, iniciales del cliente, icono del equipo e insignias de estado en una línea.
- Selección de fila (clic, flechas, Enter abre), doble clic abre la ficha, clic derecho abre el menú de acciones.
- Acciones según estado y permisos: Ver, Confirmar (registra la autorización del cliente si falta), Editar, WhatsApp (vista previa del centro WhatsApp Business; nunca envía solo), Reprogramar, Cancelar, Reactivar y Eliminar.
- Paginación de 10/25/50/100 filas (recordada en el equipo, `ordenes-pro:agenda-page`).
- Alto ajustado a la ventana: 1366×768 muestra 6 filas y 1920×1080 muestra 12 (medido con capturas reales).

## Contadores (20 frente a 21)
El antiguo «Total de citas» contaba solo las citas; la pestaña «Todos» y la tabla incluyen además los mantenimientos preventivos programados. Eran conjuntos distintos, no un error de conteo. Se retiraron los indicadores superiores: los contadores viven solo en las pestañas (Todas, Confirmadas, Nuevas, Por confirmar, Preventivos, Canceladas) y coinciden con las filas de la tabla.

## Panel lateral
- **Próxima cita / Cita en curso**: cliente, hora, servicio y equipo, tiempo restante, estado real, [Abrir cita] y [WhatsApp].
- **Horarios libres**: Hoy/Mañana, servicio, cuadrícula de 3 columnas, 6 visibles y «Ver más horarios». Usa la misma disponibilidad del servidor que «Nueva cita».
- **Avisos de ADI**: el feriado de hoy y los próximos sin atención definida, una vez cada uno.
- **Feriados y horarios especiales**: tarjeta compacta con el próximo; «Ver feriados» abre un panel lateral superpuesto (no desplaza la tabla), con acceso a la configuración real de feriados.
- En tableta y móvil el panel va encima de la tabla: la próxima cita queda visible y el resto se pliega.

## Pruebas
- `local/tests/test_agenda_premium_90.py` (6 pruebas).
- `test_agenda_pro_30` se actualizó al diseño nuevo: 6 horarios visibles en lugar de 8, y feriados compactos con panel lateral.
