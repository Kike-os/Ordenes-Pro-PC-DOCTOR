# ADI Live Support Premium 6.0 · Enterprise Compact

Versión: v1.30.36. Sin migraciones nuevas: usa las tablas de Live Support 4.0 (`adi_conversations`, `adi_messages`, `support_events`, `system_state`).

## Qué cambia

**Cabecera:** estado de conexión, campana del sistema, sonido de avisos (se guarda en el navegador), Actualizar y Configuración (solo administración). El título lo da la cabecera del módulo, así que no se repite.

**Cuatro indicadores que filtran:** Esperan asesor (ámbar), Con ADI (violeta), Con asesor (turquesa) y Sin leer (azul). Si pulsas uno, se filtra la bandeja; si lo pulsas otra vez, se quita el filtro. El resto de cifras está en **Estadísticas**.

**Bandeja:**
- Pestañas Activas/Cerradas, con su contador.
- Búsqueda por cliente, teléfono, orden o mensaje.
- Filtro por canal.
- Cada tarjeta muestra el avatar con iniciales, la hora, el último mensaje, el canal, el tiempo de espera, la orden, los mensajes sin leer y el estado.
- Orden de la bandeja: primero los urgentes y los que esperan.

**Chat:**
- La banda de control muestra el estado de la conversación:
  - con ADI: «Tomar control»;
  - esperando asesor: «Atender ahora»;
  - cuando la atiendes tú: «**ADI en pausa · Estás atendiendo este chat**» con «Reanudar ADI»;
  - con otro asesor: «Tomar control».
- Acciones: Transferir, Pausar cierre y Nota interna.
- Herramientas sobre la caja de texto:
  - Respuestas rápidas: solo insertan el texto, nunca lo envían.
  - Compartir seguimiento y Compartir presupuesto.
  - Copiar enlace: crea el enlace de seguimiento solo después de que confirmes.
- La caja de texto queda fija abajo.
- La pausa de ADI es por conversación y se mantiene al recargar. Si ADI estaba redactando cuando tomaste el control, su respuesta queda como sugerencia interna y no se envía.

**Ficha del cliente (plegable):**
- Orden de servicio con su código, el equipo y el estado real (por ejemplo, «Pendiente de aprobación» si el presupuesto está enviado).
- Total, pagado y saldo: **solo para administración**.
- Botón Abrir orden.
- Notas internas privadas, datos del cliente, conversaciones anteriores e historial de acciones.

**Configuración en dos columnas:**
- Izquierda, cierre automático:
  - tiempos: inactividad, aviso, procesamiento de ADI, pausa máxima, detección de conversaciones bloqueadas;
  - interruptores: pausar ADI al responder, proteger a quien espera, evitar duplicados (estas tres protecciones son obligatorias y no se pueden apagar);
  - reapertura automática;
  - canales del aviso y del cierre.
- Derecha, mensajes: variable `{minutos}`, Mejorar con ADI, Restaurar, Copiar y Vista previa.
- Debajo:
  - Simulación sin efectos: Simular y Ver conversaciones afectadas.
  - Conversaciones bloqueadas: se aplican solo después de escribir RECONCILIAR.
- **Valores existentes:** una instalación que ya tenía configuración conserva sus tiempos. Los valores sugeridos (30 min de inactividad, aviso 5 min antes, 90 s, 60 min, 24 h) solo se aplican a configuraciones nuevas. El texto del aviso toma los minutos de la configuración guardada.
- Activar el cierre automático exige escribir ACTIVAR. Guardar no lo activa.

**Estadísticas** (`GET /api/adi/live/stats?from=AAAA-MM-DD&to=AAAA-MM-DD`, administración y técnicos):
- Rangos: hoy, ayer, 7 días, 30 días y personalizado.
- Cifras: recibidas, atendidas por ADI y por asesores, primera respuesta y resolución promedio, cierres manuales y automáticos, reabiertas, pendientes y % de resolución automática.
- Actividad por día y rendimiento por asesor.
- Las duraciones se muestran legibles: 1969 min → «1 día, 8 horas y 49 minutos».
- Una fecha no válida devuelve 400.

**Avisos:** el sonido usa la campana y el centro de notificaciones existentes, sin repetir el mismo aviso.

## Seguridad
- Los permisos están en el servidor. El dinero solo se muestra a administración. Se mantienen CSRF y las consultas parametrizadas.
- Ninguna acción toca órdenes, presupuestos, pagos ni facturas.
- Hora de Ecuador.

## Pruebas
- `local/tests/test_live_support_60.py`:
  - servidor: duración, estadísticas y validación de fechas, dinero solo para administración;
  - navegador: indicadores que filtran, búsqueda, Atender ahora → «ADI en pausa», respuestas rápidas sin envío, persistencia al recargar, Reanudar ADI, ficha plegable, estadísticas, configuración en dos columnas que guarda sin activar;
  - anchos 1920/1366/1024/768/390/320 sin desbordamiento ni errores.
- Capturas en `respaldos-ordenes-pro/capturas/live-support-60/`.

## Pendiente (requiere autorización)
- **Programador externo cada minuto:** Vercel solo permite tareas diarias. El barrido corre al abrir el listado o el detalle y con `/api/cron/live-support` (CRON_SECRET). Para cerrar con el navegador cerrado hace falta un programador externo (posible costo).
- **Plantillas de Meta** para el aviso y el cierre por WhatsApp fuera de la ventana de 24 h.
