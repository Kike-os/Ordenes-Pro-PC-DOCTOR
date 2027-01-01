# Registro de cambios — Órdenes Pro | PC-DOCTOR S.A.

Generado desde `local/data/releases.json` con `python local/versioning.py changelog`. No editar a mano.

Numeración semántica: MAYOR (cambios que rompen compatibilidad), MENOR (nuevas funcionalidades compatibles), PARCHE (corrección de errores).

## v1.31.4 — 2027-01-01 13:10 (UTC-05:00)

Seguimiento de Órdenes: columna Acciones Enterprise Compact Premium sin botones cortados

### Mejoras realizadas

- Seguimiento de Órdenes: la columna Acciones ya no corta el botón Imprimir. Desde 1280 px la tabla reparte el ancho real en 24/18/17/23/18 %, sin anchos fijos ni desplazamiento horizontal, y la celda de acciones se adapta a su propio ancho.
- Botones de acciones de 34 × 34 px con iconos Lucide (Ver turquesa, Historial violeta, QR azul, Imprimir gris plateado), descripción emergente propia, contador de Historial en la esquina sin cambiar el ancho y menú «Más» cuando no caben.

## v1.31.3 — 2027-01-01 10:34 (UTC-05:00)

Seguimiento de Órdenes: tabla como la imagen de referencia

### Mejoras realizadas

- Seguimiento de Órdenes como la imagen de referencia: desde 1366 px una sola tabla con encabezado de columnas fijo (orden y cliente, estado técnico, presupuesto y pagos, último seguimiento y acciones), filas compactas con número, equipo y cliente, y último seguimiento con título y fecha.
- Seguimiento: insignia «NUEVO» rosa sólida, cabecera «En vivo · hora» con enlace «Historial completo» y pie «Mostrando 1–N de T órdenes». El teléfono, el técnico y el autor del movimiento se muestran en la descripción emergente; tableta y móvil conservan su diseño.

## v1.31.2 — 2026-12-31 15:45 (UTC-05:00)

Seguimiento de Órdenes Premium 6.0: rediseño integral

### Mejoras realizadas

- Seguimiento de Órdenes Premium 6.0: cabecera con estado en vivo, hora de sincronización y botón de historial; indicadores en azul, verde, turquesa y ámbar; pestañas, buscador y filtros a la misma altura; cada orden como tarjeta de cinco columnas (orden y cliente, estado técnico, presupuesto y pagos, último seguimiento y acciones).
- Seguimiento: sin textos cortados (nombres y fechas completos en dos líneas), altura uniforme para que el desplazamiento automático muestre órdenes completas, insignia pequeña «NUEVO» junto al título en lugar de la barra rosada, que desaparece al leer el historial, y sin contadores pendientes en órdenes entregadas.

## v1.31.1 — 2026-12-29 13:38 (UTC-05:00)

Mail Pro: corrección de la barra de selección

### Mejoras realizadas

- Mail Pro: la barra de selección ya no superpone los botones al contador; «1 seleccionado» y «3 seleccionados» se ven completos con 8 px de separación, usando Flexbox y Container Queries, en todas las carpetas (Bandeja de entrada, Enviados, Borradores, Archivados, Spam, Papelera y personalizadas).
- Mail Pro: en paneles estrechos (320–400 px) las acciones pasan a iconos de 32×32 con su nombre como descripción: Restaurar, Eliminar definitivamente en rojo con su confirmación y Más opciones, cuyo menú se abre dentro de la pantalla. La barra se oculta sin selección.

## v1.31.0 — 2026-12-28 21:56 (UTC-05:00)

Inventory Center Premium 6.0 e Inventory Control Premium 5.0

### Mejoras realizadas

- Inventory Center Premium 6.0: catálogo Enterprise Compact con cinco indicadores que filtran, buscador único compatible con lectores (incluye código de barras), tabla de ocho columnas con encabezado fijo, orden y páginas de 10/25/50/100, columnas por usuario, panel desplegable con costos, margen, series y reservas, y menú de acciones con iconos.
- Inventory Control Premium 5.0: conteo físico y conciliación (migración 147), garantías de compra y al cliente con reclamaciones (migración 148), trazabilidad de series, ADI Inventory Intelligence de solo lectura con alertas de productos por agotarse y precios bajo el costo, y menú por grupos con Ajustes, Auditoría y Rentabilidad.

## v1.30.44 — 2026-12-28 13:54 (UTC-05:00)

Seguimiento de Órdenes Premium 6.0: filas compactas en dos niveles

### Mejoras realizadas

- Seguimiento de Órdenes Premium 6.0: cada orden en dos filas compactas. Arriba: estado con icono y color real, progreso de cinco etapas, indicador de entrega (vencida en rojo, hoy, fecha o sin fecha) y botones Ver, Historial, QR e Imprimir de 32 px con foco, descripción y estado de carga.
- Abajo: cliente, presupuesto y pago, último movimiento con fecha y hora completas (marca «Nuevo» si hay movimientos sin leer) y técnico con iniciales y nombre completo. Al entregar se cierran los indicadores operativos y se conservan historial y saldo. Sin cambios en la base ni en cálculos.

## v1.30.43 — 2026-12-28 08:21 (UTC-05:00)

Centro de Operaciones Premium 6.0

### Mejoras realizadas

- Centro de Operaciones Premium 6.0: seis tarjetas de estado compactas en una fila (iconos Lucide, colores originales, contador en cero atenuado). La tarjeta filtra el Seguimiento de Órdenes del inicio y la flecha abre Órdenes con ese estado; las entregadas siguen separadas.
- Barra de entregas vencidas bajo las tarjetas: oculta sin vencimientos, «Ver orden» con una, cantidad y «Ver órdenes» con varias; se retira sola al entregar. Cabecera con botones compactos y distribución de 6, 3 y 2 columnas según el ancho.

## v1.30.42 — 2026-12-27 21:01 (UTC-05:00)

Centro de Control Técnico Premium 6.0

### Mejoras realizadas

- Centro de Control Técnico Premium 6.0: encabezado compacto EN VIVO, filtros con períodos rápidos, estado actual del taller separado del período, capacidad del taller configurable por administración, gráficas con ampliación, PNG, tabla de datos y detalle, vista ejecutiva y preferencias por usuario.
- Finanzas del tablero con gastos operativos (sin retiros ni depósitos), capital invertido del Kardex y resultado de caja rotulado como no contable; conciliaciones con las cancelaciones reales de reparaciones; Mission Control con rotación y opción de ocultar datos financieros y personales.

## v1.30.41 — 2026-12-27 18:58 (UTC-05:00)

Tamaños de etiqueta para órdenes e inventario

### Mejoras realizadas

- Tamaños de etiqueta: la etiqueta del equipo y la de inventario comparten la misma lista: 100×60 (servicio técnico), 100×50 (servicio compacto), 80×50 (equipos y accesorios), 60×40 (inventario), 50×30 (repuestos), 40×30 mm (componentes) y personalizado de 40–120 × 30–120 mm.
- La etiqueta del equipo usa un diseño compacto en tamaños menores de 80×50 mm, con el código de la orden en una línea, el QR original y los datos que quepan completos. 100×80 mm se conserva como tamaño anterior. Inventario guarda en cada equipo el tamaño y la medida personalizada.

## v1.30.40 — 2026-12-27 17:32 (UTC-05:00)

Corporate Footer Premium 4.0

### Mejoras realizadas

- Corporate Footer Premium 4.0: pie corporativo único en el acceso y en todas las ventanas internas, con el logo y la identidad de PC-DOCTOR S.A. Año automático por la zona de Ecuador (cambia solo el 1 de enero), versión instalada y estado real de conexión.
- Privacidad, Aviso legal, Términos y condiciones, Garantías, Protección de datos y Contáctanos abren los documentos oficiales existentes en ventanas compactas. Integración con ADI Privacy Guard y preferencias de privacidad del navegador con confirmación.

## v1.30.39 — 2026-12-27 13:18 (UTC-05:00)

Historial Inteligente Premium 6.0

### Mejoras realizadas

- Historial Inteligente Premium 6.0: el botón Historial muestra un contador rosado solo con los movimientos sin leer de cada usuario; al abrir el historial se marcan como leídos y la lectura se guarda en el servidor, en todos los dispositivos. Las acciones propias no generan aviso y las órdenes entregadas no muestran pendientes; al reabrirlas solo cuentan los movimientos nuevos.
- Panel lateral del historial: línea de tiempo agrupada por fecha, búsqueda interna, filtros por categoría, técnico responsable, movimientos manuales o automáticos, indicador Todo leído e impresión o PDF según permisos. Requiere aplicar la migración 154 desde Sistema → Migraciones.

## v1.30.38 — 2026-12-27 11:20 (UTC-05:00)

Seguimiento de Órdenes 8.0 · Enterprise Compact

### Mejoras realizadas

- Seguimiento de Órdenes 8.0: cuatro indicadores que filtran (activas, listas, entregadas hoy y entregadas con saldo), barra en una línea con búsqueda por código de equipo y tabla de siete columnas con el estado técnico en cinco etapas reales, separado del presupuesto y el pago.
- Panel lateral Presupuestos Premium 7.0 desde el seguimiento: detalle de servicios y repuestos, total, abonos y saldo con su avance, registrar abono, historiales de pagos y aprobaciones, WhatsApp con plantilla, enlace y PDF. Reutiliza los flujos y permisos existentes.

## v1.30.37 — 2026-12-27 09:19 (UTC-05:00)

Panel Financiero Premium 5.0 · Enterprise Compact

### Mejoras realizadas

- Panel Financiero Premium 5.0: diseño compacto con pestañas Resumen, Facturación, Anticipos y Caja; filtros de período, actualización automática, indicadores pulsables marcados como Período o Acumulado y gráficos con detalle al pasar el cursor.
- Panel financiero: alertas de rechazados, pendientes de autorización y AZUR, accesos a Nueva factura, comprobantes y cobros, y exportación a PDF y Excel con registro de auditoría. Los anticipos no se suman a las ventas y los cálculos no cambian.

## v1.30.36 — 2026-12-26 20:23 (UTC-05:00)

ADI Live Support Premium 6.0 y campana más rápida

### Mejoras realizadas

- ADI Live Support Premium 6.0: Centro de Atención en tres columnas (bandeja, chat y ficha del cliente) con 4 indicadores que filtran, búsqueda por cliente, teléfono, orden o mensaje, tarjetas con espera, canal y estado, y ficha plegable con la orden, el presupuesto y el saldo (solo administración).
- Control humano: «ADI en pausa · Estás atendiendo este chat» con Reanudar ADI, Atender ahora, Transferir, Nota interna y respuestas rápidas que solo insertan el texto. La pausa es por conversación y se mantiene al recargar.
- Configuración en dos columnas: tiempos de cierre, protecciones obligatorias, mensajes con {minutos}, Mejorar con ADI, vista previa y simulación sin efectos. Una instalación existente conserva sus tiempos. Nuevas estadísticas de atención con duraciones legibles.

### Errores corregidos

- Campana y notificaciones más rápidas (de 1-3 s a 0,3 s por consulta): el análisis de migraciones se guarda en memoria. Al abrir la campana se piden los avisos actuales, el contador de ocultas queda al día y una acción durante una recarga ya no se pierde.

## v1.30.35 — 2026-12-26 14:55 (UTC-05:00)

Historial y Auditoría de Cajas Premium 5.0 · Enterprise Compact

### Mejoras realizadas

- Historial y Auditoría de Cajas Premium 5.0: cinco indicadores compactos, barra de entradas por medio de pago sin duplicar cobros, búsqueda por cierre o responsable, rangos rápidos (hoy, ayer, 7 días, este mes, mes anterior) y filtros por caja, turno, estado y diferencia.
- Tabla de cierres de ocho columnas sin desplazamiento horizontal, encabezado fijo, orden por columna, paginación de 10/20/50, estados con icono (cuadrada, faltante, sobrante, con ajustes, anulada) y acciones que no tapan datos; tarjetas en tableta y teléfono.
- Panel lateral «Ver detalle» con información general, conciliación del efectivo, pagos electrónicos y auditoría (ajustes posteriores con diferencia original y ajustada). Nuevo informe PDF del historial filtrado con logo, RUC, período, totales, diferencias y ajustes.

### Errores corregidos

- Prueba de horarios de atención: usa la próxima Navidad en lugar de una fecha fija que caducó el 26/12/2026.

## v1.30.34 — 2026-12-25 23:14 (UTC-05:00)

Botones Premium Soft 6.0 · Enterprise Compact

### Mejoras realizadas

- Botones Premium Soft 6.0: todos los botones del sistema con el mismo diseño suave y nítido, color según su función (azul crear y guardar, celeste consultar, violeta historial, verde WhatsApp y pagos, ámbar editar, coral PDF y eliminar, plata cerrar e imprimir) e ícono propio. Las acciones principales muestran título y subtítulo.
- Los botones conservan su tamaño y posición en cada ventana; muestran estado de carga, confirmación breve de éxito o error y foco visible. No cambia ninguna función, texto ni permiso.

### Errores corregidos

- ADI recuerda la categoría y el modo automático elegidos aunque se cierre la ventana enseguida.

## v1.30.33 — 2026-12-25 20:54 (UTC-05:00)

Órdenes de Reparación Premium 6.0 · Enterprise Compact

### Mejoras realizadas

- Órdenes de reparación Premium 6.0: 7 indicadores con cantidades reales que filtran con un clic, buscador y filtros en una sola fila con panel lateral, tabla más compacta con pago, ingreso, técnico e íconos modernos, botones Ver, Ticket, WhatsApp y Más opciones, movimiento automático al pie y actualización en vivo.
- Permanencia en taller se conserva exactamente igual (diseño, barras segmentadas, plazo de 90 días y alertas). La marca repetida (HP HP) se muestra una sola vez sin cambiar los datos guardados.

## v1.30.32 — 2026-12-25 19:00 (UTC-05:00)

Facturación Premium 6.0: botones de colores, menú ampliado, estado sin cortes y tabla compacta

### Mejoras realizadas

- Facturación Premium 6.0: acciones de cada comprobante con botones de colores de 34 px (Ver azul, Imprimir violeta, Descargar RIDE y XML verde, Más opciones gris), descripción emergente también con el teclado y botón Nueva factura en azul intenso. Filas más compactas y encabezados fijos en 1366 × 768.
- Menú «Más opciones» de facturas con descarga conjunta del RIDE y el XML, acceso a la proforma vinculada y nota de crédito (con su confirmación) además de WhatsApp, correo, clave de acceso y consulta al SRI. Sin cambios en la lógica contable ni en AZUR/SRI.

### Errores corregidos

- El estado «Autorizado» (y los demás estados del SRI) ya no se parte ni se corta en la lista de facturas, en la tabla ni en las tarjetas.

## v1.30.31 — 2026-12-25 18:38 (UTC-05:00)

ADI Release Monitor Premium 5.0: ventana compacta, indicadores, diagnóstico de ADI y avisos en la campana

### Mejoras realizadas

- ADI Release Monitor Premium 5.0: ventana compacta con cronómetro digital, barra de 24 h, indicadores de seguimiento, verificaciones, pruebas y bloqueos, sincronización automática en la cabecera y secciones desplegables. En observación pasa a amarillo. Reglas de 24 h y 3 verificaciones sin cambios.
- Diagnóstico de ADI en el monitor: explica cada problema con su gravedad, qué pasa y una posible solución en lenguaje sencillo, sin repetir las incidencias de AutoCare. La campana avisa cuando una verificación falla o hay una incidencia crítica, con sonidos diferenciados.

### Errores corregidos

- El cronómetro y la barra del monitor ya no se reinician a «--:--:--» y 0 % mientras se ejecuta una verificación: el seguimiento de 24 h sigue contando.

## v1.30.30 — 2026-12-25 17:24 (UTC-05:00)

Campana Inteligente Premium 5.0: color por evento, aviso de mensajes de clientes y un solo sonido por evento entre pestañas

### Mejoras realizadas

- Campana Inteligente Premium 5.0: la campana toma el color del evento pendiente de mayor prioridad (crítico rojo, advertencia o rechazo ámbar, confirmación o pago verde, mensaje o información azul, ADI violeta) y vuelve a gris cuando no hay pendientes.
- Aviso «Mensaje nuevo de cliente» por cada conversación ya vista que recibe mensajes nuevos, con acceso directo a la conversación en Atención en vivo y sin mostrar el texto del mensaje. Se retira al abrir la conversación.

### Errores corregidos

- Cada evento suena una sola vez en todo el navegador, aunque haya varias pestañas abiertas o se recargue la página. Los avisos pendientes siguen pendientes al cerrar sesión y volver a entrar.

## v1.30.29 — 2026-12-25 16:47 (UTC-05:00)

Notification Center Premium 6.0: campana inteligente, barra En vivo integrada, avisos de más módulos, historial compacto, sonidos por tipo y tiempo real sin duplicados

### Mejoras realizadas

- Notification Center Premium 6.0: campana inteligente de 36 px con contador hasta 99+, brillo según prioridad y timbre suave solo ante eventos nuevos; barra En vivo de 34 px bajo el encabezado, integrada al diseño sin superponerse, con rotación cada 5 s, pausa al pasar el cursor, acceso directo, historial y minimizar recordado por usuario.
- Avisos de más módulos para administración: inventario bajo, caja abierta demasiado tiempo o con diferencia, facturas rechazadas, pendientes o con error del proveedor, ventas vencidas, intentos de acceso fallidos y alertas de privacidad. Cada fuente se omite sola si falta su tabla.
- Historial compacto con pestañas Todas, Sin leer, Críticas, Advertencias, Activas, Resueltas y Archivadas; archivadas se pueden volver a mostrar. Sonidos por tipo (información, pago, mensaje, advertencia, crítico, actualización) con volumen y silencio por categoría; avisos de escritorio con permiso del navegador.
- Tiempo real sin dependencias nuevas: sincronización entre pestañas, consulta cada 30 s, reconexión con espera progresiva y recuperación al volver la conexión, sin avisos ni sonidos duplicados. Las críticas siguen pendientes hasta resolverse; leer no las resuelve.

## v1.30.28 — 2026-12-25 12:52 (UTC-05:00)

Agenda: botón Ver mantenimiento completo

### Errores corregidos

- Agenda de citas: el botón «Ver mantenimiento» de las filas de mantenimiento preventivo se recortaba en la columna de acciones; ahora es un botón de icono completo, igual que «Ver cita», con su nombre accesible.

## v1.30.27 — 2026-12-25 12:42 (UTC-05:00)

Agenda Premium 9.0 · Enterprise Compact

### Mejoras realizadas

- Agenda Premium 9.0: franja superior compacta y dos columnas (tabla 70 % y panel lateral 30 %) que empiezan a la misma altura; Movimiento automático y configuración pasan al menú Opciones.
- Tabla protagonista: encabezado fijo, filas de 56 px, iniciales, iconos de equipo, selección, menú contextual, paginación configurable y acciones Confirmar y WhatsApp (vista previa) según permisos; 6 filas a 1366x768 y 12 a 1920x1080.
- Contadores solo en pestañas, iguales a las filas de la tabla (se retiró el Total de citas que excluía preventivos). Panel lateral: próxima cita o cita en curso, 6 horarios libres en 3 columnas, avisos de ADI sin duplicar y feriados compactos con panel lateral.

## v1.30.26 — 2026-12-25 10:58 (UTC-05:00)

Agenda de Citas Premium 8.0: portal público y Nueva cita renovados

### Mejoras realizadas

- Agenda de Citas Premium 8.0 · portal público de citas: calendario interactivo, horarios en botones (los ocupados se ven deshabilitados), tarjetas para elegir el tipo de equipo, horarios de atención en una sección desplegable, botón «Ayuda de ADI», confirmación con «Corregir» y pantalla final con dirección, «Agregar al calendario» y WhatsApp.
- Agenda de Citas Premium 8.0 · ventana «Nueva cita» del personal en dos columnas: datos del cliente, equipo y servicio a la izquierda; calendario, horarios y un resumen con inicio, fin y duración que se actualiza solo a la derecha.

## v1.30.25 — 2026-12-25 08:47 (UTC-05:00)

ADI Settings Premium 10.0: panel de configuración de ADI rediseñado y corregido

### Mejoras realizadas

- ADI Settings Premium 10.0: panel de configuración de ADI compacto y ordenado. Se corrigió la causa de los botones encimados y los textos cortados; tamaño de ventana en un control de tres opciones iguales, interruptores para sonido, animaciones, movimiento, respuestas habladas y modo silencioso, selector de voz con idioma y región, velocidad, volumen y botones para escuchar y detener la muestra.

## v1.30.24 — 2026-12-24 22:57 (UTC-05:00)

Agenda Pro 3.0 — próxima cita, horarios libres, calendario lateral e historial del cliente

### Mejoras realizadas

- Agenda Pro 3.0: próxima cita con cuenta regresiva, acceso a WhatsApp Business y resaltado en las vistas; panel de horarios libres de hoy y mañana que abre «Nueva cita» con la hora elegida; feriados en panel compacto plegable.
- Agenda Pro 3.0: vistas con iconos, calendario lateral desplegable, historial de reparaciones del cliente en la ficha de la cita y aviso de ADI 15 minutos antes de cada cita.

## v1.30.23 — 2026-12-24 21:15 (UTC-05:00)

ADI Voice Premium 9.0 — voz natural en tiempo real

### Mejoras realizadas

- ADI Voice Premium 9.0: conversación de voz natural en tiempo real con OpenAI Realtime (WebRTC) para administración, con interrupciones, órdenes de voz («espera», «continúa», «más despacio», «termina la conversación»), boca del avatar sincronizada con la voz y consultas en solo lectura.
- Panel «ADI Voice Premium» en Configuración: 4 voces femeninas con muestra, modos Silencioso, Voz, Conversación natural y Ejecutivo, velocidad, volumen, sensibilidad, cancelación de ruido, costo estimado, límite mensual de gasto e historial de consumo. Desactivada por defecto.

## v1.30.22 — 2026-12-24 19:40 (UTC-05:00)

ADI Assistant Premium 8.0 — Enterprise Intelligence

### Mejoras realizadas

- ADI Assistant Premium 8.0 · Enterprise Intelligence: ventana compacta/normal/ampliada/pantalla completa que se mueve, recuerda y nunca sale de la pantalla; cabecera con estado completo, insignia 8.0 y «Administración · Solo lectura»; campo de escritura de hasta 5 líneas con detener, borrar y sugerencias.
- Tarjetas inteligentes de órdenes con datos reales (cliente, equipo, entrega prevista, atraso, responsable, saldo y prioridad con color, texto e icono), acciones con rutas existentes, búsqueda, filtro, orden y «Ver más». WhatsApp solo prepara el texto: ADI no envía mensajes.
- Categorías Personal, Gerencia, Técnico, Clientes, Finanzas, Educación y Negocios con modo automático por módulo, sugerencias con datos reales y memoria de la lista mostrada («abre la segunda»).
- Resumen gerencial de hoy, la semana y el mes comparado con el período anterior; historial con búsqueda, fijadas, archivadas, renombrar y eliminar con confirmación (lateral en pantalla completa); contador de avisos nuevos; centro de configuración del asistente por usuario.

### Errores corregidos

- ADI: plurales correctos, consultas «listas para entregar», «se recibieron hoy» y «se entregaron hoy», mensajes perdidos al abrir una conversación guardada y una sola robot 3D con el chat abierto.

## v1.30.21 — 2026-12-24 11:47 (UTC-05:00)

ADI Assistant Premium 7.0 — Living Intelligence 3D

### Mejoras realizadas

- ADI Assistant Premium 7.0 — Living Intelligence 3D: la robot ADI en 3D vive en el botón flotante (96 px; 80/96/112/128), con 17 estados, respiración, parpadeo, latido, lazo con movimiento secundario y mirada que sigue el cursor
- ADI reacciona una sola vez a las notificaciones reales (equipo listo, correo, citas, errores y avisos), se calma, descansa y duerme según la inactividad, saluda una vez por sesión y se puede arrastrar recordando su posición
- Configuración → Personalidad y Voz de ADI: nueva tarjeta «ADI Assistant Premium — Personalización» con tamaño, calidad, movimientos, seguimiento del cursor, expresiones, descanso, sueño, luz, notificaciones y vista previa de las 17 emociones

### Errores corregidos

- Motor 3D de ADI: recuperación automática si el navegador pierde el contexto gráfico, tope de cuadros por segundo según la calidad y pausa con el chat abierto

## v1.30.20 — 2026-12-24 07:42 (UTC-05:00)

ADI Assistant Premium 6.0 (fase 3): Conversation Center con modos, historial y tarjetas inteligentes

### Mejoras realizadas

- ADI Conversation Center 6.0 (administración): ventana 420×640, ampliada 720 px, pantalla completa y tamaño manual; 5 modos especializados que solo ajustan el enfoque de la IA; historial de conversaciones propias; tarjetas inteligentes con datos reales

### Errores corregidos

- ADI: el chat ya no se minimiza solo al abrirse en pantallas de 800 px de alto (el botón «Asistencia» cerrado se tomaba como menú abierto)

## v1.30.19 — 2026-12-23 22:20 (UTC-05:00)

Equipos Premium 5.0: tabla alineada de 6 columnas, indicadores reales, filtros y menú de acciones

### Mejoras realizadas

- Equipos Premium 5.0 (Enterprise Compact): tabla de 6 columnas fijas con encabezados, indicadores reales que filtran (total, en servicio, entregados, series repetidas, sin serie), filtros por tipo, fabricante y estado, búsqueda automática y menú ⋮ con las acciones existentes

### Errores corregidos

- Equipos: columnas desalineadas, filas de distinta altura y desplazamiento al aparecer «Reingresar equipo»; marca duplicada en el nombre (solo en pantalla, sin cambiar los datos); logotipos de tamaño y contraste uniformes

## v1.30.18 — 2026-12-23 09:30 (UTC-05:00)

Backup Center Premium 5.0: estado de protección por destino, alerta de copia local atrasada y diseño Enterprise Compact

### Mejoras realizadas

- Centro de Respaldos 5.0 (Enterprise Compact): encabezado con Actualizar, Respaldar ahora, Historial, Configuración y Más opciones; panel de protección con 5 etapas reales; 5 tarjetas uniformes con «Ver detalles»; historial con búsqueda y páginas

### Errores corregidos

- Centro de Respaldos: el estado «Protegido» ya no ignora la copia local de la oficina (se evalúa cada destino con datos reales) y hay alerta cuando la copia local se atrasa
- Centro de Respaldos: icono de Actualizar de 70 px corregido a 16 px; botones de 30–38 px
- Copia local de la oficina: el servicio ya no depende de una versión fija de Node y los fallos se informan al panel

## v1.30.17 — 2026-12-23 08:33 (UTC-05:00)

WhatsApp: los avisos de orden aceptan plantillas aprobadas con las variables en otro orden

### Errores corregidos

- WhatsApp Business Center: los avisos de orden aceptan plantillas aprobadas cuyo texto muestra las variables en otro orden (confirmación de pago, licencias, recepción, equipo listo y recordatorio de retiro)

## v1.30.16 — 2026-12-23 01:18 (UTC-05:00)

Customer Care Center Premium 6.0 (fase 1): Human Takeover y cierre automático en el servidor

### Errores corregidos

- Customer Care 6.0 (fase 1): ADI deja de responder en cuanto un asesor interviene, con nueva comprobación inmediatamente antes de cada envío (WhatsApp y chat web); la respuesta pendiente queda como sugerencia privada
- Reapertura que respeta la atención humana, «Gracias» o emojis tras el cierre ya no reabren la conversación, y un caso nuevo no desasigna al asesor
- Barra de cierre sin el 100 % fijo cuando el cierre está suspendido, cierres vencidos aplicados al abrir el centro, reconciliación segura de conversaciones bloqueadas y notas internas fuera del historial de la IA

## v1.30.15 — 2026-12-23 00:06 (UTC-05:00)

ADI Assistant Premium 6.0 (fase 2): robot según la imagen de referencia

### Mejoras realizadas

- ADI Assistant Premium 6.0 (fase 2): nueva robot según la imagen de referencia, con visor digital, ojos y expresiones, lazo, audífonos, corazón ADI y accesorios por estado (ondas al escuchar, nube con engranaje al pensar, portátil al procesar, almohada y Zzz al descansar)

## v1.30.14 — 2026-12-22 22:52 (UTC-05:00)

ADI Assistant Premium 6.0: 16 estados reales y descanso inteligente

### Mejoras realizadas

- ADI Assistant Premium 6.0 (fase 1): 16 estados oficiales ligados a eventos reales (disponible, escuchando solo con micrófono activo, pensando, procesando, hablando, alerta, sin conexión, error, descanso, sueño y despertar)
- ADI descansa a los 2 minutos y duerme a los 10 minutos sin actividad; el monitoreo sigue activo

### Errores corregidos

- El avatar grande de ADI ya no pierde el modo «soñando» al volver a dibujarse

## v1.30.13 — 2026-12-22 20:01 (UTC-05:00)

Resumen del presupuesto Enterprise Compact y Smart Action Buttons 4.0

### Mejoras realizadas

- Resumen del presupuesto Enterprise Compact: barra por importes con porcentajes reales, partidas aprobadas, por decidir y rechazadas, fecha de envío, tiempo de espera o respuesta, aviso de ADI por vencimiento, historial de aprobación y recordatorio por WhatsApp
- Smart Action Buttons 4.0: sistema de botones uniforme en todo el panel (tonos semánticos, 38 px estándar, 34 px en barras y 30 px en tablas, foco, carga y deshabilitado) y bloqueo de clics repetidos durante operaciones en curso

## v1.30.12 — 2026-12-22 18:50 (UTC-05:00)

Seguimiento Técnico Premium 5.0, fase 4: evidencias clasificadas y ordenadas, y salud de batería.

### Mejoras realizadas

- Seguimiento Técnico Premium 5.0 (fase 4): cada evidencia admite clasificación (antes, durante, después, componente dañado o nuevo, prueba, control de calidad), descripción interna y orden con Subir/Bajar; se guardan una sola vez y sin borrados (migración 153) y se ven en el historial y en el informe A4. Son internas: el enlace público no las muestra.
- Salud de la batería en «Agregar seguimiento» con el componente compartido Battery Health (lectura vigente de la orden, sin invertir salud y desgaste); al pulsarlo abre la gestión de batería existente.

## v1.30.11 — 2026-12-22 18:33 (UTC-05:00)

Seguimiento Técnico Premium 5.0, fase 3: comunicación por canal, Smart Link, Privacy Guard y elección de canal.

### Mejoras realizadas

- Seguimiento Técnico Premium 5.0 (fase 3): pestañas de comunicación Informe técnico, WhatsApp, Correo y Portal con vista previa de cada canal (sin envíos desde ahí) y Smart Link con copiar enlace, estado de cuenta, texto para compartir, ver como cliente y QR.
- ADI Privacy Guard en lo que ve el cliente: el servidor y la ventana bloquean contraseñas, claves con su valor y datos de tarjeta en el mensaje y las recomendaciones. «Guardar y notificar» pide elegir canal y confirmar antes de abrir el compositor; plantilla pcdoctor_seguimiento_tecnico_v2 documentada como propuesta para Meta.

## v1.30.10 — 2026-12-22 17:32 (UTC-05:00)

Seguimiento Técnico Premium 5.0, fase 2: tarjeta de presupuesto, informe profesional con ADI y vista previa A4.

### Mejoras realizadas

- Seguimiento Técnico Premium 5.0 (fase 2): tarjeta de presupuesto de solo lectura en «Agregar seguimiento» (cotizado, autorizado, pagado, saldo, % pagado y estado de pago, tal cual los calcula el servidor) con PDF y acceso a los presupuestos de la orden.
- Botón «Generar informe profesional con ADI»: reúne la información técnica interna, usa los tipos de informe existentes y muestra texto registrado y propuesta editable lado a lado (Generar, Regenerar, Copiar, Aplicar, Cancelar). No reemplaza nada sin confirmación y se puede deshacer.
- Vista previa e informe técnico A4 interno del seguimiento con logotipo original y datos de PC-DOCTOR S.A. (dirección, WhatsApp, correo); omite secciones vacías e imprime o guarda en PDF desde el navegador.

## v1.30.9 — 2026-12-22 16:59 (UTC-05:00)

Seguimiento Técnico Premium 5.0, fase 1: ventana compacta, información técnica interna y borrador automático.

### Mejoras realizadas

- Seguimiento Técnico Premium 5.0 (fase 1): ventana «Agregar seguimiento» compacta con encabezado único (orden copiable, cliente, equipo, estado, técnico, fecha), información general en una fila, historial lateral con búsqueda y filtros, maximizar y pegar imágenes con Ctrl+V.
- Información técnica interna confidencial: 4 campos principales en dos columnas y 7 complementarios (procedimientos, mediciones, pruebas, resultados, repuestos, recomendaciones, próximo procedimiento) en tabla aparte inmutable (migración 152). Nunca se publican ni se envían al cliente.
- 14 tipos de seguimiento nuevos que no cambian el estado de la orden; herramientas compactas por campo (ADI, deshacer, rehacer, copiar, ampliar, contador, modificado) y borrador automático cada 20 s que no notifica ni publica.

## v1.30.8 — 2026-12-22 16:15 (UTC-05:00)

Aviso Lento de AutoCare tras reintentar

### Errores corregidos

- AutoCare: tras «Reintentar» un servicio, el aviso «Lento» se calcula con el tiempo del reintento que se muestra (antes quedaba el de la verificación anterior, p. ej. 835 ms marcado como lento con mediana de 876 ms). La comprobación de autenticación hace un cifrado menos.

## v1.30.7 — 2026-12-22 16:06 (UTC-05:00)

Corrección del HTTP 504 al subir evidencias

### Mejoras realizadas

- Subida de evidencias: cola de 2 archivos a la vez, reintentos automáticos limitados ante fallos del servidor o de conexión (sin duplicar), progreso real con porcentaje, estado Verificando, confirmación por archivo, mensajes claros y botón Reintentar todos los fallidos.

### Errores corregidos

- Evidencias (HTTP 504 al subir fotos): al abrir cada carga, la limpieza de cargas abandonadas recorría toda la tabla y leía las miniaturas de todas las evidencias dentro de la transacción de escritura; ahora usa solo el índice. La verificación de AutoCare tampoco las lee.

## v1.30.6 — 2026-12-22 08:52 (UTC-05:00)

Voucher de tarjeta: Terminal POS y diseño compacto

### Mejoras realizadas

- Voucher de tarjeta: campo Terminal POS opcional en la fila 1 (migración 151, aditiva: tabla nueva card_voucher_terminals, aplicable desde Sistema); el importe pasa a la fila 5 con plazo y financiamiento; corrección auditada de la terminal sin poder borrarla.
- Voucher de tarjeta compacto: en 1366×768 la ventana cabe sin desplazamiento (campos de 38 px, cabecera y comprobante más bajos) y el aviso de privacidad de los últimos 4 dígitos queda fijo en el pie.

## v1.30.5 — 2026-12-22 08:10 (UTC-05:00)

Ventas directas anuladas

### Errores corregidos

- Ventas directas: anular una venta (descartar su borrador de factura) vuelve a dejarla «Anulada» en el historial de ventas; desde v1.30.1 se liberaba como proforma aprobada. Las ventas afectadas sin actividad posterior se restauran solas al abrir el Centro de Ventas, sin tocar importes, partidas ni anticipos.

## v1.30.4 — 2026-12-22 07:58 (UTC-05:00)

Vouchers repetidos por lote y referencia

### Errores corregidos

- Vouchers DATAFAST: el registro y el aviso previo detectan también el mismo lote con la misma referencia (antes solo lote y aprobación), igual que la vigilancia de AutoCare; la tarjeta Comprobantes DATAFAST indica los códigos de los vouchers repetidos para revisarlos.

## v1.30.3 — 2026-12-22 07:27 (UTC-05:00)

Voucher de tarjeta Premium 5.0

### Mejoras realizadas

- Voucher de tarjeta Premium 5.0: ventana rediseñada en 3 columnas con cabecera de datos reales (importe, cliente, documento, anticipo, método, conciliación y caja), marca de tarjeta, pie fijo, adjunto con arrastre y vista previa, y diseño adaptable a tableta y móvil.
- Voucher: modalidad corriente, diferida o débito solo propuesta cuando los datos la confirman; plazo y financiamiento solo en diferidos; aviso de duplicados por lote y aprobación; ceros iniciales conservados; solo últimos 4 dígitos.

### Errores corregidos

- Voucher: se eliminan el espacio vacío, los campos estrechos, la superposición del encabezado, los campos ocultos tras el pie y los mensajes de validación duplicados; los datos escritos se conservan ante un error.

## v1.30.2 — 2026-12-22 06:59 (UTC-05:00)

Movimientos de Caja Premium 4.0 y lectura segura de extractos bancarios

### Mejoras realizadas

- Movimientos de Caja Premium 4.0: ventana más amplia con indicadores de ingresos, egresos, efectivo, tarjetas, pendientes de voucher y saldo de caja; filtros por tipo, método, estado y fechas; búsqueda sin tildes; estados completos; panel lateral con detalle, voucher e historial; exportación a PDF y Excel; tarjetas en móvil. Mismas cifras del resumen de caja.

### Errores corregidos

- Conciliación bancaria: un extracto que no es CSV (Excel, PDF o con caracteres no válidos) ya no produce un error interno; se indica cómo exportarlo y los extractos en UTF-16 se leen correctamente.

## v1.30.1 — 2026-12-21 08:06 (UTC-05:00)

Corrección: descartar un borrador de factura libera la proforma y sus anticipos

### Mejoras realizadas

- Aviso «Borrador descartado correctamente» cuando la proforma y sus anticipos quedan liberados; una venta directa ya cobrada no vuelve a registrar sus cobros.

### Errores corregidos

- Al descartar el borrador de factura de una proforma (o retirar su documento de prueba), la proforma vuelve a «Aprobada» y queda disponible para facturar de nuevo; sus anticipos se pueden registrar, anular y aplicar otra vez. Las proformas que ya habían quedado bloqueadas se liberan solas al abrirlas, con registro en el historial y la auditoría.

## v1.30.0 — 2026-12-18 19:58 (UTC-05:00)

Permanencia en taller Premium 4.0

### Nuevas funcionalidades

- Permanencia en taller 4.0: indicador compacto con tiempo en taller, barra segmentada por los tramos configurados y panel informativo con fecha límite, prórroga, última y próxima notificación

### Mejoras realizadas

- Avisos de permanencia y de prórroga por correo con datos de la orden, saldo pendiente y botones Consultar mi orden y Coordinar el retiro; línea de tiempo de avisos en la ficha

### Errores corregidos

- La etiqueta de permanencia del listado ya no contradice los tramos configurados («Atención» con 48 días); avisos fallidos se pueden reintentar y los envíos interrumpidos se cierran como fallidos; textos de las tarjetas sin desbordes

## v1.29.1 — 2026-12-14 20:15 (UTC-05:00)

Alerta de enlace público de Privacy Guard más clara: indica el tipo de dato y dónde aparece

### Errores corregidos

- Privacy Guard: la alerta «Posible exposición de datos en un enlace público» ahora indica qué tipo de dato del cliente aparece y dónde (por ejemplo, el nombre en un seguimiento visible y su fecha), sin mostrar el dato

## v1.29.0 — 2026-12-10 09:04 (UTC-05:00)

PC-DOCTOR Privacy Center 2.0: Centro de Privacidad público, aviso de privacidad por WhatsApp y panel de privacidad

### Nuevas funcionalidades

- Centro de Privacidad 2.0: página pública /privacidad con declaración, protección de datos, confidencialidad técnica, WhatsApp, uso responsable de IA, derechos, preferencias, solicitudes, historial de versiones y preguntas frecuentes
- Aviso de privacidad de ADI por WhatsApp al primer contacto y tras cambios materiales, con botones Consultar privacidad, Continuar atención y Hablar con un asesor (apagado hasta que administración lo active)
- Panel del Centro de Privacidad en Seguridad: indicadores reales, versiones con publicación administrativa, avisos, preferencias, solicitudes, automatización y auditoría

### Mejoras realizadas

- WhatsApp: PRIVACIDAD responde con la política vigente, MIS DATOS deriva a un asesor para verificar la identidad y BAJA/STOP revoca avisos y publicidad

## v1.28.1 — 2026-12-08 20:31 (UTC-05:00)

Corrección del envío por WhatsApp del Diagnóstico técnico (error #131008 de Meta)

### Errores corregidos

- WhatsApp: el Diagnóstico técnico de Comunicación con el cliente usa la plantilla aprobada pcdoctor_resultado_tecnico_v1 con nombre, número de orden, trabajo realizado y recomendación (corrige el error #131008). Ninguna plantilla se envía con datos vacíos.

## v1.28.0 — 2026-12-08 08:24 (UTC-05:00)

Inventory Control Premium 5.0 (primera entrega): Kardex corregido y compacto, catálogo y ficha del producto.

### Nuevas funcionalidades

- Kardex compacto: paginación del servidor, series plegadas, fila de detalle con auditoría y filtros avanzados con contador. Catálogo paginado en el servidor con acciones contextuales y archivo auditado.

### Mejoras realizadas

- Ficha del producto con la pestaña Compras y costos; margen sobre el precio y recargo sobre el costo se muestran por separado.

### Errores corregidos

- Kardex: la exportación incluye todos los movimientos filtrados, el valor del inventario coincide entre la ficha y el Kardex, y el PDF indica quién lo generó.

## v1.27.0 — 2026-12-08 07:12 (UTC-05:00)

Payment & Balance Premium 4.0 (segunda entrega): panel AZUR en la orden y revisiones financieras de ADI.

### Nuevas funcionalidades

- Panel AZUR en la orden: estado SRI, autorización, último evento, incidencias, notas de crédito y estado de la conexión con AZUR, solo con lo registrado (no consulta ni emite).

### Mejoras realizadas

- ADI revisa pagos posiblemente duplicados en órdenes, devoluciones sin decisión por más de 24 horas y devoluciones aprobadas en órdenes facturadas sin nota de crédito.

## v1.26.0 — 2026-12-07 20:39 (UTC-05:00)

Payment & Balance Premium 4.0 (primera entrega): saldo, pagos rápidos, historial con filtros y devoluciones con aprobación.

### Nuevas funcionalidades

- Pagos y saldo: devoluciones con solicitud del personal y aprobación o rechazo de administración, con tope por pago original; al aprobar se registra una devolución nueva y el pago original no cambia (requiere aplicar la migración 146 desde Sistema).
- Registrar pago: botones Saldo completo, 25 %, 50 % y Otro valor, con vista previa del nuevo saldo antes de confirmar.

### Mejoras realizadas

- Tarjeta de saldo compacta con indicador circular del porcentaje pagado, último pago y avisos calculados por el servidor (pago en revisión, saldo vencido, devolución parcial o total, saldo a favor); historial de pagos con filtros y tarjetas sin desplazamiento horizontal.

### Errores corregidos

- La fecha del pago se propone en hora de Ecuador: antes, un equipo con otra zona horaria podía recibir «Fecha futura» al registrar el pago.

## v1.25.10 — 2026-12-07 18:58 (UTC-05:00)

Corrección del ambiente mostrado al generar la factura desde la orden.

### Errores corregidos

- Facturación en la orden: el aviso «Orden totalmente pagada» muestra el ambiente real del servidor (producción o pruebas); antes decía «ambiente de pruebas» si no se había abierto antes el módulo de Facturación.
- Facturación en la orden: ya no dice «Orden totalmente pagada» si hay saldo; muestra el saldo pendiente calculado por el servidor (el mismo de «Pagos y saldo») y que se factura como venta a crédito.

## v1.25.9 — 2026-12-07 14:10 (UTC-05:00)

ADI Living Intelligence 5.0: diseño de la imagen aprobada con estado operativo real y actividad de ADI.

### Nuevas funcionalidades

- ADI: panel «Estado operativo» con WhatsApp Business, AZUR y base de datos según su última comprobación guardada («Por verificar» si no hay una reciente) y tarjeta «Actividad de ADI» con el modo descanso.

### Mejoras realizadas

- Bienvenida de ADI con «Resumen de hoy», sugerencias en burbujas (Ver citas, Revisar órdenes, Consulta técnica), compositor «Escribe o habla con ADI…» y edición Living Intelligence 5.0 en el encabezado.

## v1.25.8 — 2026-12-07 10:35 (UTC-05:00)

Avatar ADI Crystal con ojos azul marino profundo, cejas y sonrisa, fiel a la imagen aprobada, y tamaño más contenido.

### Nuevas funcionalidades

- Avatar ADI Crystal según la imagen aprobada: ojos azul marino profundo con aro luminoso, pupila grande, brillos, pestañas, cejas y sonrisa; al dormir cierra los ojos también en equipos sin aceleración gráfica.

### Mejoras realizadas

- El avatar 3D se dibuja con la resolución de su tamaño real: nítido en la bienvenida y liviano en equipos modestos.
- Avatar de ADI más contenido (encabezado 64 px, bienvenida hasta 130 px): los accesos rápidos se ven sin desplazarse.

## v1.25.7 — 2026-12-07 10:14 (UTC-05:00)

ADI Executive Living Intelligence 5.0: diseño aprobado de la bienvenida, motor de sueño con cansancio y voz más segura sobre el avatar 3D Crystal.

### Nuevas funcionalidades

- Bienvenida de ADI según el diseño aprobado: avatar grande de cristal, saludo, tarjetas con datos reales (citas de hoy, entregas vencidas), accesos rápidos (Ver citas, Revisar órdenes, Laboratorio BIOS) y campo «Conversa conmigo…» con envío rosado.
- ADI Smart Sleep: reposo (45 s), cansancio con bostezo (120 s) y sueño con ojos cerrados y Zzz (180 s), configurables en Preferencias; despierta con cualquier interacción o alerta, sin activar el micrófono.

### Mejoras realizadas

- Voz de ADI: lectura automática opcional y breve, que se cancela al escribir, al cambiar de conversación o de pestaña; micrófono y voz nunca se superponen.
- Conocimiento técnico de ADI ampliado (Intel, Texas Instruments, Microsoft); pide modelo, revisión de placa y mediciones cuando faltan datos. Un solo motor 3D activo para no duplicar consumo gráfico.

### Errores corregidos

- Las tarjetas del monitor de ADI con valores de texto (por ejemplo, «Habilitado») ya no se muestran con letra gigante ni se cortan.

## v1.25.6 — 2026-12-06 14:27 (UTC-05:00)

ADI Crystal en el asistente público y administrativo

### Mejoras realizadas

- ADI incorpora el avatar Crystal en el asistente público y en el panel administrativo, con retrato estático para movimiento reducido o equipos sin aceleración compatible.

## v1.25.5 — 2026-12-06 10:28 (UTC-05:00)

Smart Notifications: validación de formularios y borrador de alcance

### Mejoras realizadas

- Smart Notifications: muestra un resumen enlazado a los campos con errores en formularios públicos y administrativos.
- El diálogo administrativo permite consultar un borrador de alcance basado en la decisión firmada por el cliente.

### Errores corregidos

- Actualiza los avisos al corregir los campos y conserva el acceso al campo en formularios con pasos o paneles.

## v1.25.4 — 2026-12-05 15:52 (UTC-05:00)

ADI Living Intelligence Enterprise y Smart Notifications Premium 2.0

### Nuevas funcionalidades

- ADI Living Intelligence Enterprise incorpora avatar expresivo, referencias técnicas públicas verificadas y revisión programada de alertas.
- Smart Notifications Premium 2.0 adapta las tarjetas, reúne errores de formulario con acceso al campo y coordina señales visuales con ADI.

### Errores corregidos

- ADI interrumpe la síntesis anterior, cancela solicitudes pendientes y evita superponer dictado y reproducción.

## v1.25.3 — 2026-12-05 10:09 (UTC-05:00)

ADI Assistant Premium 5.0

### Nuevas funcionalidades

- ADI Assistant Premium 5.0 añade presencia visual, privacidad de voz y enlaces a registros en el centro de alertas.

### Mejoras realizadas

- Supervisión de licencias por vigencia y derivación de fallos de WhatsApp al equipo de atención.

## v1.25.2 — 2026-12-05 07:43 (UTC-05:00)

Caja Premium, conciliación bancaria y alertas financieras de ADI

### Mejoras realizadas

- Caja Premium mejora los diálogos de apertura y arqueo y añade accesos administrativos a conciliación, anticipos e inteligencia financiera.
- La importación bancaria exige una vista previa vigente y la liquidación DATAFAST muestra el neto con la comisión registrada.
- ADI avisa sobre abonos confirmados por conciliar, cobros con facturas en borrador y comprobaciones fallidas de AZUR. Las notas de crédito muestran su estado.

### Errores corregidos

- El resumen de Caja descuenta las devoluciones de los anticipos aplicados.

## v1.25.1 — 2026-12-04 20:39 (UTC-05:00)

Sincronización de permisos de recepción con Privacy Guard y mejoras en el panel de autorizaciones.

### Mejoras realizadas

- Autorizaciones de la orden: resumen por estado, procedencia de la decisión e historial desplegable en el panel compacto.

### Errores corregidos

- Privacy Guard refleja los permisos explícitos de acceso al sistema operativo y respaldo registrados en recepción y respeta las decisiones posteriores.

## v1.25.0 — 2026-12-04 14:27 (UTC-05:00)

Comprobantes de apertura, mejoras en Caja y alertas financieras de ADI.

### Nuevas funcionalidades

- Caja: comprobante de apertura de 80 mm para consultar, descargar e imprimir, e ingreso adicional en la apertura con autorización de administración.

### Mejoras realizadas

- Caja: confirmación de la reserva anterior, registro del medio y comprobante de entrega y asistentes adaptables de apertura y cierre.
- ADI: alertas de revisión para diferencias de caja, reservas inconsistentes, egresos sin concepto, referencias repetidas, notas de crédito inconsistentes y anticipos netos superiores al total de la factura.

### Errores corregidos

- Apertura de caja: el aviso sigue visible si la reserva cambia mientras el formulario está abierto.

## v1.24.2 — 2026-12-03 21:14 (UTC-05:00)

Corrección del botón del panel de migraciones y registro de la consulta de pago desde el portal.

### Nuevas funcionalidades

- Consulta de pago desde el portal del presupuesto: registra la atención y envía el acuse por WhatsApp Business (cambio integrado el 03/12/2026, ya presente en producción desde las 20:02 sin versión registrada).

### Errores corregidos

- Sistema → Migraciones: el botón principal ya no queda apagado. Sin migraciones pendientes se llama «Comprobar ahora» y, al pulsarlo, confirma «Todo al día» o explica por qué la siguiente no se aplica.

## v1.24.1 — 2026-12-03 11:26 (UTC-05:00)

Corrección: aprobación de migraciones más sencilla y mensaje correcto en AutoCare.

### Mejoras realizadas

- El presupuesto se abre con una dirección limpia que muestra la orden (/presupuesto/PCD-…/pago): el enlace enviado se verifica y lleva a esa dirección; sin el enlace original no se muestra nada. Los enlaces ya enviados siguen funcionando.

### Errores corregidos

- La aprobación de migraciones acepta «APLICAR» seguido del número (por ejemplo, APLICAR 145) y el texto pegado con comillas o espacios de más; antes exigía el nombre completo exacto.
- AutoCare: cuando una migración espera la aprobación de administración, ya no indica que la base de datos no responde; explica cómo aprobarla.
- Sistema → Migraciones: el botón principal dice «Aprobar y aplicar 145…» cuando la siguiente migración necesita aprobación, y si está desactivado muestra el motivo por escrito.
- Centro de acciones de la orden: en órdenes con más acciones (p. ej., entregadas) los grupos pasan completos a otra fila; ningún botón se corta ni se encima.

## v1.24.0 — 2026-12-03 09:06 (UTC-05:00)

ADI Financial Management 5.0: conciliación bancaria y DATAFAST, inteligencia financiera, reportes de caja e integridad financiera.

### Nuevas funcionalidades

- Conciliación bancaria: importa el extracto CSV de la banca en línea; el sistema sugiere la transferencia, el depósito o el lote DATAFAST que coincide y lo concilia con la verificación existente. Movimientos no identificados o ignorados con motivo (migración 144, se aplica sola).
- Inteligencia financiera ADI: alertas explicables de facturación, caja, anticipos, DATAFAST, conciliación, posibles duplicados y operaciones sensibles, más una validación de integridad financiera de solo lectura.
- Caja: reporte del cierre o corte X en Excel y envío del PDF y el Excel al correo administrativo, solo a pedido y con confirmación.

### Mejoras realizadas

- Menú de Facturación reorganizado: Gestión ejecutiva, Ventas y facturación, Cobros y cartera, Tesorería y caja, Administración y Configuración (rutas y permisos sin cambios).

### Actualizaciones de seguridad

- Protección contra el borrado de pagos de facturas emitidas, secuenciales tributarios, detalles de notas de crédito y compromisos de pago (migración 145, de riesgo medio: la aprueba administración en Sistema → Migraciones).

## v1.23.0 — 2026-12-03 08:05 (UTC-05:00)

ADI Database Guardian 5.0 (migraciones automáticas y seguras) y mejoras de caja: corte X, Excel y reapertura autorizada.

### Nuevas funcionalidades

- ADI Database Guardian 5.0: las migraciones de riesgo bajo se aplican solas en las tareas programadas (después del respaldo diario y en las verificaciones de estabilidad), con respaldo verificado, simulación aislada, verificación de integridad y protección de los datos financieros. Modos automático, supervisado y mantenimiento.
- Nuevo panel de migraciones en Sistema: estado del motor, cola con nivel de riesgo, historial de ejecuciones con sus pasos, centro de recuperación, informe técnico descargable y aprobación supervisada de migraciones de riesgo medio o alto.
- Caja: reapertura autorizada por administración, con motivo y registro; el cierre original no se modifica y la caja continúa en una sesión vinculada (migración 143, se aplica sola).
- Caja: corte parcial X con la caja abierta y exportación del historial de cajas a Excel.

### Mejoras realizadas

- El análisis de migraciones ya no rechaza una migración solo por contener un trigger: evalúa qué hace cada sentencia (lo que bloqueó la 142 en v1.22.0).

### Errores corregidos

- El reporte de una caja abierta se titulaba «Cierre de caja»; ahora dice «Corte parcial X · Caja abierta».

## v1.22.1 — 2026-12-02 20:29 (UTC-05:00)

Corrección: la migración 142 de devoluciones de anticipos se aplica desde Sistema.

### Errores corregidos

- La migración 142 (devoluciones de anticipos) ya se puede aplicar desde Sistema: se quitó la protección que la marcaba como no aditiva y dejaba AutoCare en Error; el límite de devolución se mantiene al guardar.

## v1.22.0 — 2026-12-02 19:19 (UTC-05:00)

ADI Financial Management 5.0: panel financiero ejecutivo y anticipos de clientes con devoluciones autorizadas.

### Nuevas funcionalidades

- Panel financiero ejecutivo en Facturación: períodos Hoy, Ayer, Esta semana, Este mes, Mes anterior, Este año y personalizado, con ventas, anticipos, caja, cuentas por cobrar, estado fiscal y comparativa de 6 meses calculados con datos reales.
- Anticipos de clientes: estado, saldo disponible y devoluciones autorizadas por administración (con confirmación, motivo y egreso de caja en efectivo). Requiere aplicar la migración 142 desde Sistema.

### Mejoras realizadas

- La facturación, el límite de nuevos anticipos y el panel financiero descuentan lo devuelto; no se anula un anticipo con devoluciones.
- AutoCare: la comprobación de Privacy Guard indica el tipo, la gravedad y el estado de cada alerta abierta y cómo resolverla.

### Errores corregidos

- Las pestañas de Pagos y anticipos ya no se superponen en pantallas de celular.

## v1.21.0 — 2026-12-02 14:18 (UTC-05:00)

ADI AutoCare Pro 6.0: índice de salud, comprobaciones nuevas, tipos de diagnóstico, mantenimiento predictivo y guardianes

### Nuevas funcionalidades

- ADI AutoCare Pro 6.0: índice de salud ponderado por gravedad y antigüedad, con umbrales configurables; una incidencia crítica siempre deja el sistema en Crítico y nunca marca 100 % con comprobaciones críticas pendientes o antiguas.
- AutoCare: nueve comprobaciones nuevas de solo lectura (anticipos, notas de crédito, caja, DATAFAST, portal del cliente, Smart Link Center, batería, Privacy Guard e integridad de archivos).
- AutoCare: tipos de diagnóstico (completo, rápido, seguridad, financiero, base de datos, integraciones, rendimiento y personalizado) con progreso real y uno a la vez.
- AutoCare: mantenimiento predictivo con el historial real («Datos insuficientes para análisis predictivo» si falta historial) y guardianes de respaldos, versiones y seguridad, sin afirmaciones sin evidencia.

### Mejoras realizadas

- AutoCare: nuevo diseño según la imagen de referencia (columna principal y panel lateral ADI Update Intelligence con anillo de salud, estado predictivo, seguridad, versiones, notas y tiempo de respuesta), con textos basados en evidencia real.

## v1.20.0 — 2026-12-02 12:08 (UTC-05:00)

Licencias Pro 5.0 (Entregas B, C y D): Smart Renewal Center, License Analytics, WhatsApp de licencias y License Vault

### Nuevas funcionalidades

- Smart Renewal Center: estado real de los recordatorios por etapa y canal y próximos avisos de 30 días
- Reportes de licencias con filtros por cliente, producto, proveedor y estado, con totales recalculados
- WhatsApp Business para licencias: compra, depósito, entrega, activación, recordatorio y vencimiento con plantilla asignada, vista previa, confirmación y consentimiento

### Errores corregidos

- Costos y márgenes: la ganancia neta ya no cuenta como cero los costos que faltan

### Actualizaciones de seguridad

- La búsqueda del inventario de licencias ya no envía el texto buscado (posible clave) en la dirección web

## v1.19.0 — 2026-12-02 11:19 (UTC-05:00)

Licencias Pro 5.0 (Entrega A): resumen Enterprise con ADI License Intelligence 5.0 y Smart Renewal Center

### Nuevas funcionalidades

- Licencias Pro 5.0: nuevo encabezado Enterprise, indicadores con icono y porcentaje, y pestañas renovadas
- Resumen de licencias: distribución sin doble conteo, control de vigencias, alertas y recomendaciones con acción directa y Smart Renewal Center (30/15/7/1/0 según la configuración)
- ADI License Intelligence 5.0: resumen ejecutivo y recomendaciones de reposición, renovación e inconsistencias con datos reales

### Mejoras realizadas

- Ctrl + K dentro de Licencias enfoca el buscador de licencias sin afectar al buscador general

### Errores corregidos

- Panel de vigencias: las filas de próximas renovaciones ya no se enciman ni cortan el estado

## v1.18.0 — 2026-12-02 08:53 (UTC-05:00)

Smart Link Center 4.1: seguimiento en la dirección limpia /seguimiento

### Nuevas funcionalidades

- Smart Link Center 4.1: el seguimiento se abre en la dirección limpia /seguimiento, sin códigos en la barra del navegador; los enlaces de WhatsApp, correo, QR y PDF se canjean por una sesión protegida.
- Consulta del seguimiento sin enlace: número de orden y últimos 4 dígitos, con mensaje genérico y límite de intentos.

### Mejoras realizadas

- La verificación de identidad desde el seguimiento ya no cambia la dirección: la ficha verificada con salud de batería se muestra en /seguimiento.

### Actualizaciones de seguridad

- Sesión de seguimiento en cookie HttpOnly, Secure y de ruta limitada; formularios de otros sitios rechazados; los enlaces históricos y QR impresos siguen funcionando.

## v1.17.3 — 2026-12-01 23:11 (UTC-05:00)

Salud de batería en el seguimiento público

### Mejoras realizadas

- El seguimiento público muestra la salud y el desgaste de la batería sin verificar la identidad; el resto sigue protegido

## v1.17.2 — 2026-12-01 22:07 (UTC-05:00)

Salud de batería visible en todos los portátiles

### Mejoras realizadas

- El personal puede ocultar la salud y el desgaste en una evaluación concreta

### Errores corregidos

- La salud y el desgaste de batería se muestran al cliente verificado en todos los portátiles evaluados, también en órdenes anteriores, sin modificar registros

## v1.17.1 — 2026-12-01 20:51 (UTC-05:00)

Seguimiento verificado directo y salud de batería en la cuenta

### Mejoras realizadas

- Al verificar la identidad desde el seguimiento, el cliente llega directo al seguimiento verificado con la salud de batería
- La página de cuenta muestra la salud de batería y explica qué contiene el seguimiento verificado

### Errores corregidos

- Los enlaces cortos conservan sus parámetros al redirigir

## v1.17.0 — 2026-12-01 19:08 (UTC-05:00)

WhatsApp Business en citas, pagos y licencias

### Nuevas funcionalidades

- Textos propuestos de plantillas de anticipo, pago y licencias para presentarlos a Meta

### Mejoras realizadas

- Citas, recibos de pago y licencias vinculadas a una orden abren la ventana de WhatsApp Business con la plantilla aprobada
- Los accesos que abren wa.me se identifican como «Abrir chat manual»: solo abren la conversación y no cuentan como envío
- Las evaluaciones nuevas de batería comparten «Salud y desgaste» con el cliente por defecto (se puede desmarcar)
- El seguimiento público avisa que la salud de batería se consulta al verificar la identidad, sin mostrar datos

## v1.16.1 — 2026-12-01 14:39 (UTC-05:00)

Informe técnico exacto y comprobante desde el seguimiento

### Mejoras realizadas

- El seguimiento verificado abre las cuentas autorizadas y permite adjuntar el comprobante de pago

### Errores corregidos

- Informe técnico: solo se muestran como reemplazados los repuestos con instalación registrada; las novedades ya no figuran como fallas

## v1.16.0 — 2026-12-01 14:30 (UTC-05:00)

Customer Repair Experience 7.0

### Nuevas funcionalidades

- Seguimiento de Servicio Técnico rediseñado: dos columnas, progreso por estados reales, informe técnico, historial único y avisos que no cubren contenido
- Portal verificado con ficha técnica por tipo de equipo, resumen financiero y documentos

### Mejoras realizadas

- ADI resume el estado real, las acciones pendientes y las recomendaciones registradas

### Errores corregidos

- Los equipos Notebook ya muestran la salud de batería y su animación
- Un portátil sin evaluar muestra Diagnóstico pendiente y el seguimiento de repuestos se lee completo

## v1.15.0 — 2026-12-01 10:43 (UTC-05:00)

Smart Payment Delivery 4.0

### Nuevas funcionalidades

- Presupuestos con anticipo, porcentaje, importe fijo o pago total, cuentas autorizadas y vista previa del mensaje
- Portal del cliente con cuentas, copia de datos, comprobante de pago y estado
- Verificación de comprobantes con pago único, excepción auditada y aviso al cliente
- Cuentas elegidas en proformas y panel ADI Payment Intelligence

### Actualizaciones de seguridad

- El comprobante recibido no acredita dinero; identidad obligatoria y archivos revisados por su contenido

## v1.14.1 — 2026-12-01 08:55 (UTC-05:00)

Centro de Respaldos: correcciones de fiabilidad

### Mejoras realizadas

- Respaldos: la subida continúa desde lo que Google recibió, una descarga cortada se reintenta y un respaldo atrasado o interrumpido se muestra y avisa como tal

### Errores corregidos

- Respaldos: un fallo al limpiar versiones antiguas ya no convierte en error un respaldo subido y verificado
- Respaldos: la copia conserva los contadores de numeración y al restaurar no se repiten números ya usados
- Respaldos: verificar la conexión y crear la carpeta ya no retienen la base mientras responde Google
- Respaldos: la restauración semanal espera a tener tiempo suficiente y el resultado del respaldo se anota antes

## v1.14.0 — 2026-12-01 02:40 (UTC-05:00)

WhatsApp Business Center 4.1

### Nuevas funcionalidades

- WhatsApp Business Center 4.1: una sola ventana para citas, órdenes y proformas; el sistema elige la plantilla aprobada según el tipo de mensaje
- WhatsApp: avisos manuales de anticipo, pagos y licencias con su propia plantilla asignada

### Mejoras realizadas

- WhatsApp: estado de autorización visible, vista previa inmediata e historial plegable con detalles técnicos solo para administración

### Actualizaciones de seguridad

- WhatsApp: el servidor vuelve a resolver plantilla, variables y autorización antes de cada envío

## v1.13.0 — 2026-12-01 01:29 (UTC-05:00)

ADI Notification Intelligence 3.0

### Nuevas funcionalidades

- Notificaciones 3.0: panel lateral en su propia columna; el contenido se reorganiza y nunca queda tapado
- Notificaciones: alertas activas y resueltas, prioridades, categorías plegables, historial con filtros y páginas

### Mejoras realizadas

- Notificaciones: contadores sobre todos los avisos, sonidos por prioridad, modo silencioso y preferencias por usuario

### Errores corregidos

- Inicio: se elimina un hueco vertical en anchos medios

## v1.12.0 — 2026-12-01 00:21 (UTC-05:00)

Appointment Management Premium 2.0

### Nuevas funcionalidades

- Citas: ficha compacta con datos, acciones, comunicaciones e historial en una sola ventana (Appointment Management Premium 2.0)
- Citas: envío directo por WhatsApp Business con plantillas aprobadas por Meta, vista previa, autorización y estado real
- ADI Smart Appointment Intelligence 2.0: citas vencidas, inasistencias, enlaces y comunicaciones fallidas

### Errores corregidos

- Citas: el correo ya no oculta el motivo con «No se pudo preparar el mensaje»; valida la dirección y sale aunque falle la firma

### Actualizaciones de seguridad

- Citas: el enlace de reagendamiento enviado por WhatsApp es de un solo uso y su token no queda registrado

## v1.11.3 — 2026-11-30 23:17 (UTC-05:00)

Estado real de los respaldos

### Errores corregidos

- Respaldos: el panel se actualiza solo al terminar y ya no se queda mostrando un paso concluido
- Respaldos: una ejecución interrumpida por el servidor se muestra como error y deja de bloquear el siguiente respaldo

## v1.11.2 — 2026-11-30 22:27 (UTC-05:00)

Migraciones con protecciones aplicables desde Sistema

### Errores corregidos

- Sistema: la migración de garantía de licencias (139) ya se puede aplicar; se admiten protecciones que solo bloquean cambios en tablas creadas por la misma migración

## v1.11.1 — 2026-11-30 21:28 (UTC-05:00)

Battery Health Premium 7.1: estabilidad de la animación

### Mejoras realizadas

- La luz recorre los segmentos de la batería de forma continua y se recupera al volver a la ventana

### Errores corregidos

- Battery Health Premium 7.1: la animación de las baterías amarillas, naranjas y rojas se distingue en todos los segmentos activos, en Órdenes y en el portal

## v1.11.0 — 2026-11-30 20:06 (UTC-05:00)

Garantía de licencias y bóveda 2.0

### Nuevas funcionalidades

- Licencias: garantía de 1 año igual a la duración de la licencia, con casos y reemplazo sin venta ni cobro (migración 139).

### Errores corregidos

- Licencias: el expediente ya no desborda en celulares.

### Actualizaciones de seguridad

- Licencias: descargar archivos y generar el documento privado exige motivo.

## v1.10.1 — 2026-11-30 18:12 (UTC-05:00)

Licencias sin duplicados y bóveda con motivo obligatorio

### Errores corregidos

- Licencias: repetir una solicitud de venta, entrega o pago ya no la duplica.
- Licencias: el portal privado calcula los días con la fecha de Ecuador.

### Actualizaciones de seguridad

- Licencias: consultar credenciales exige motivo, tiene límite por hora y alerta de consultas repetidas.

## v1.10.0 — 2026-11-30 15:15 (UTC-05:00)

Laboratorio ADI 8.0: pestañas y diagnóstico profesional

### Nuevas funcionalidades

- Laboratorio ADI en pestañas con encabezado de orden e indicadores de estado (ADI Technical Intelligence 8.0, fase 1).
- Ficha profesional del diagnóstico: síntomas, hipótesis, pruebas, fuentes, confianza justificada y limitaciones (migración 138).

### Actualizaciones de seguridad

- Un diagnóstico no se aprueba si una fuente citada dejó de estar aprobada, y la confianza exige evidencia registrada.

## v1.9.0 — 2026-11-30 14:24 (UTC-05:00)

Smart Link Center 4.0 con ADI Smart Link Intelligence 4.0

### Nuevas funcionalidades

- Smart Link Center 4.0: panel compacto con cuatro acciones, QR real ampliable e historial plegado.
- ADI Smart Link Intelligence 4.0: validación en segundo plano del enlace, sus rutas, el QR y la privacidad de la página pública.

### Mejoras realizadas

- WhatsApp Business pide confirmación antes de enviar el enlace de seguimiento.

## v1.8.1 — 2026-11-30 11:48 (UTC-05:00)

Margen del título de batería y geometría 7.0 verificada con medidas exactas

### Errores corregidos

- Battery Health Premium 7.0: el título «SALUD DE BATERÍA» conserva su margen derecho dentro de la tarjeta.
- La regresión de batería vuelve a exigir medidas exactas y ningún desborde.

## v1.8.0 — 2026-11-30 11:11 (UTC-05:00)

Customer Repair Experience 6.0, Battery Health Premium 7.0, Smart Link Center 3.0 y ADI Privacy Guard 2.0

### Nuevas funcionalidades

- Customer Repair Experience 6.0: seguimiento con distribución 74/26, ficha del equipo, línea de tiempo y enlaces cortos compatibles con los anteriores.
- Battery Health Premium 7.0: motor HTML/CSS con cinco segmentos y salud, desgaste, estado crítico y riesgo físico diferenciados.
- ADI Smart Link Center 3.0 en la ficha de orden y envío del enlace de seguimiento por WhatsApp Business.
- ADI Privacy Guard 2.0: historial de autorizaciones, enlaces seguros de consentimiento y alertas de seguridad (migración 137).

### Mejoras realizadas

- Nueva cita: la cédula o el RUC de un cliente registrado carga sus datos; si no existe, se escriben a mano.

### Actualizaciones de seguridad

- El enlace de consentimiento es de un solo uso, caduca, se bloquea tras cinco intentos y no permite autorizar operaciones irreversibles.

## v1.7.2 — 2026-11-29 18:29 (UTC-05:00)

Battery Health Premium 6.6.1 con segmentos legibles y distinción salud crítica / riesgo físico

### Mejoras realizadas

- Battery Health Premium 6.6.1: segmentos legibles, contraste de carcasa y ranuras, y distinción entre salud crítica y riesgo físico.

### Errores corregidos

- Regresión Playwright con validación contextual de animaciones: 0 % vacío sin relleno, segmentos activos, seguridad y preferencias de movimiento.

## v1.7.1 — 2026-11-29 15:28 (UTC-05:00)

Battery Health Premium 6.6.0 con tipografía compacta y altura uniforme

### Mejoras realizadas

- Battery Health Premium 6.6.0: tipografía compacta, altura fija 84 px, salud/desgaste sincronizados y motor 6.6.0 compartido.

### Errores corregidos

- El indicador de batería iguala la altura evaluada/pendiente a 84 px y elimina animaciones residuales al pasar a no instalada, pendiente o no evaluada.

## v1.7.0 — 2026-11-29 13:27 (UTC-05:00)

ADI Privacy Guard 1.0 con protecciones de datos y confidencialidad

### Nuevas funcionalidades

- ADI Privacy Guard 1.0: autorizaciones granulares por orden, política PCD-POL-ST-001 v1.1, centro de privacidad y panel en la ficha de orden.

### Mejoras realizadas

- Sincronización de la autorización digital del cliente hacia alcances granulares sin reescribir el historial ni las aceptaciones previas.

### Actualizaciones de seguridad

- Bóveda AES-256-GCM de credenciales temporales con revelación auditada, caducidad y borrado con evidencia; las contraseñas no salen en tickets, PDF ni notificaciones.
- Minimización de textos y payloads hacia proveedores de IA y exclusión de secretos en documentos públicos.

## v1.6.14 — 2026-11-29 11:50 (UTC-05:00)

Relleno permanente de batería separado del reflejo luminoso

### Errores corregidos

- El indicador de batería separa el relleno permanente de la capa de reflejo luminoso para que los segmentos no desaparezcan durante la animación y elimina el doble contorno luminoso defectuoso.

## v1.6.13 — 2026-11-29 11:24 (UTC-05:00)

Alerta crítica de batería con relleno e iluminación de salud

### Errores corregidos

- Con alerta crítica de batería el relleno conserva el tono de salud, recupera la iluminación interior y deja la advertencia en el título, el contorno y el terminal.

## v1.6.12 — 2026-11-29 09:06 (UTC-05:00)

Pulso de batería con alerta crítica

### Errores corregidos

- El indicador de batería recupera el pulso del contorno cuando hay una alerta de riesgo crítico y mantiene el relleno fijo y la advertencia visible.

## v1.6.11 — 2026-11-28 17:39 (UTC-05:00)

Smart Link Intelligence y estabilidad del indicador de batería

### Mejoras realizadas

- Smart Link Intelligence incorpora enlaces descriptivos, vistas previas institucionales y acciones de seguimiento en la ficha de órdenes.

### Errores corregidos

- El indicador compartido de batería recupera la animación al sincronizar preferencias entre pestañas y conserva la fase y las referencias SVG al actualizar la orden.
- Conserva los destinos históricos de los códigos QR de seguimiento y condiciones en recibos, comprobantes y tickets térmicos.

## v1.6.10 — 2026-11-28 08:23 (UTC-05:00)

Battery Health Premium 6.5.1: corrección visual y de clasificación

### Errores corregidos

- Battery Health Premium 6.5.1 elimina el segundo contorno de la tarjeta seleccionada y distingue la clasificación de capacidad de la alerta de seguridad.

## v1.6.9 — 2026-11-28 07:40 (UTC-05:00)

Customer Device Intelligence 4.0 y correcciones del indicador de batería

### Errores corregidos

- Corrige el desplazamiento del relleno parcial y comparte el indicador animado en diagnóstico, reemplazo, historial y seguimiento.
- El portal recupera la última ficha válida tras una consulta interrumpida y conserva la identidad de las baterías adicionales al reordenarlas.

### Actualizaciones de seguridad

- La tarjeta de la orden conserva el aviso crítico y el portal reserva los detalles del hallazgo para los clientes con autorización de seguridad.

## v1.6.8 — 2026-11-28 07:28 (UTC-05:00)

Battery Health Premium 6.5 y actualización del seguimiento verificado

### Mejoras realizadas

- El portal verificado presenta el diagnóstico en curso, las alertas y su resolución con los campos autorizados y retira la ficha de pantalla e impresión cuando termina la sesión.

### Errores corregidos

- Battery Health Premium 6.5 conserva la fase de animación y los identificadores SVG al actualizar el diagnóstico y el seguimiento verificado.

## v1.6.7 — 2026-11-28 06:52 (UTC-05:00)

Battery Health Premium 6.4 y seguimiento verificado compacto

### Errores corregidos

- Battery Health Premium 6.4: diálogo compacto, cuatro herramientas en cuadrícula, estado de evaluación único y alerta de seguridad fija.
- El seguimiento verificado evita duplicar el equipo y la fecha de ingreso. El resumen público reaparece al cerrar el acceso a la ficha.

## v1.6.6 — 2026-11-28 06:34 (UTC-05:00)

Customer Device Intelligence 4.0 — Enterprise Premium Smart Repair & Technical Experience

### Nuevas funcionalidades

- Customer Device Intelligence 4.0: consulta verificada, informe técnico autorizado, historial y comparación de batería, con seguimiento del reemplazo vinculado.

### Mejoras realizadas

- Portal de Seguimiento de Reparación: cabecera compacta, centro de acciones, accesos al pie y aviso cuando se muestra información de una consulta anterior.

## v1.6.5 — 2026-11-27 23:10 (UTC-05:00)

Corrige la animación de batería en el portal verificado

### Errores corregidos

- El pulso del indicador de salud de batería se activa al entrar en pantalla en el portal verificado.

## v1.6.4 — 2026-11-27 22:57 (UTC-05:00)

Customer Device Intelligence 3.0 y Battery Health Premium 6.2 Enterprise Compact

### Nuevas funcionalidades

- Customer Device Intelligence 3.0: ficha técnica verificada, advertencias de batería, reemplazos e impresión A4 autorizada.

### Errores corregidos

- Battery Health Premium 6.2: diálogo Enterprise Compact con encabezado y resumen de batería, pestañas SVG, evidencia con vista previa y una sola región de desplazamiento.

## v1.6.3 — 2026-11-27 22:26 (UTC-05:00)

Battery Health Premium 6.2 — Advanced Electrical Diagnostics & Smart Measurement Center

### Nuevas funcionalidades

- Battery Health Premium 6.2 — Advanced Electrical Diagnostics & Smart Measurement Center: mediciones, importación de informes de Windows, seguridad, reemplazos e historial.

### Actualizaciones de seguridad

- La batería y sus evidencias siguen siendo privadas. El portal verificado muestra solo los datos autorizados y las alertas registradas suspenden nuevas mediciones físicas de riesgo.

## v1.6.2 — 2026-11-27 19:37 (UTC-05:00)

Battery Health Premium 5.0 — Dynamic Health Animation System

### Nuevas funcionalidades

- Battery Health Premium 5.0 — Dynamic Health Animation System: iluminación por salud registrada, controles de movimiento y explicaciones de batería en ADI.

## v1.6.1 — 2026-11-27 18:36 (UTC-05:00)

Corrección de acceso en Codespaces y verificación de ADI

### Errores corregidos

- Permite el origen HTTPS del puerto reenviado de GitHub Codespaces en el servidor de desarrollo.
- Actualiza la prueba de administración de ADI para cubrir el resumen coordinado y el pronóstico de órdenes.

## v1.6.0 — 2026-11-27 17:43 (UTC-05:00)

ADI Executive Intelligence 7.0

### Nuevas funcionalidades

- ADI incorpora análisis visual asistido, búsqueda semántica, resumen coordinado y previsión de nuevas órdenes para siete días.
- El Laboratorio ADI permite adjuntar y consultar PDF originales privados en las fuentes revisadas con la migración 134.
- AutoCare permite pausar las funciones asistidas de ADI y restaurar el ajuste anterior con verificación y auditoría.

## v1.5.371 — 2026-11-27 16:32 (UTC-05:00)

Battery Health Premium 4.0 — Typography & Visual Refinement

### Mejoras realizadas

- Indicador de salud de batería compacto para portátiles convencionales y gaming, con jerarquía tipográfica, desgaste visible y estado pendiente sin porcentajes. Conserva el icono oficial y sus animaciones.

## v1.5.370 — 2026-11-27 14:08 (UTC-05:00)

Icono oficial de batería animado en tiempo real

### Mejoras realizadas

- El icono oficial de batería reproduce la carcasa iluminada de la referencia, muestra el desgaste y anima sus cinco segmentos en 600 ms al cambiar el diagnóstico.

## v1.5.369 — 2026-11-27 14:02 (UTC-05:00)

BATTERY HEALTH PREMIUM 3.0 — Smart Battery Calculator

### Nuevas funcionalidades

- BATTERY HEALTH PREMIUM 3.0 — Smart Battery Calculator calcula salud y desgaste en ambos sentidos, con vista previa inmediata y validación de dos decimales.

### Mejoras realizadas

- El indicador SVG de cinco segmentos muestra la condición y la fecha de revisión de portátiles y portátiles Gaming. Conserva el historial y la paleta del sistema.

## v1.5.368 — 2026-11-27 13:45 (UTC-05:00)

Indicador animado de salud de batería

### Mejoras realizadas

- El indicador de salud de batería incorpora un icono SVG con una animación breve de llenado, sin cambiar el diagnóstico ni el porcentaje registrado.

## v1.5.367 — 2026-11-27 13:36 (UTC-05:00)

Diagnóstico de salud de batería por equipo

### Nuevas funcionalidades

- La salud de batería se registra por equipo para portátiles y portátiles gaming, con estados pendientes, historial y foto privada opcional. Requiere la migración 133.

## v1.5.366 — 2026-11-27 12:07 (UTC-05:00)

Verificación del laboratorio ADI y simulación de AutoCare

### Mejoras realizadas

- El monitor de administración verifica las migraciones del laboratorio de ADI, permite medir la búsqueda y muestra la diferencia entre verificaciones.

### Errores corregidos

- AutoCare muestra el impacto previsto de sus correcciones antes de pedir confirmación y se corrige la apertura de la comparación en Release Monitor.

## v1.5.365 — 2026-11-27 08:14 (UTC-05:00)

Búsqueda técnica más rápida en el laboratorio de ADI

### Optimización del rendimiento

- La búsqueda de fuentes del laboratorio de ADI reutiliza el análisis de extractos repetidos y conserva los resultados, citas y permisos.

## v1.5.364 — 2026-11-27 08:00 (UTC-05:00)

Portal compacto de presupuestos y envío de proformas por WhatsApp

### Mejoras realizadas

- El portal de presupuestos usa un diseño compacto y un verificador adaptable con cuatro casillas y estados de vigencia.

### Errores corregidos

- El envío directo de proformas por WhatsApp permite registrar la autorización, evita duplicados y muestra los estados de entrega en el historial del cliente.

## v1.5.363 — 2026-11-27 07:10 (UTC-05:00)

Laboratorio técnico de ADI y revisión de diagnósticos

### Mejoras realizadas

- Laboratorio técnico desde la orden con historial del equipo, mediciones, revisión de diagnósticos por otro técnico y búsqueda en extractos aprobados. Requiere las migraciones 131 y 132.
- El monitor ejecutivo detecta revisiones recurrentes por equipo y Release Monitor compara verificaciones de la misma versión.

### Actualizaciones de seguridad

- WhatsApp entrega el enlace de seguimiento únicamente con una sesión de titular vigente y excluye el enlace del historial consultado por ADI.

## v1.5.362 — 2026-11-27 06:51 (UTC-05:00)

Centro de acciones compacto y control de paneles secundarios

### Mejoras realizadas

- Centro de acciones compacto en órdenes, proformas, Ventas, Inventario y Facturación, con categorías, permisos existentes y menús adaptados a pantallas estrechas.

### Errores corregidos

- Comunicaciones y ADI en las órdenes mantienen los indicadores visibles y se abren por decisión del usuario. Las actualizaciones conservan el estado elegido durante la consulta.
- Los paneles secundarios de pagos, actividad, autorizaciones, repuestos, Mail Pro, monitor de versiones y configuración inician cerrados. El ticket digital abre su propia vista previa.
- ADI dirige las reservas a la agenda oficial y muestra una etiqueta para reservar cada horario enviado por WhatsApp.

## v1.5.361 — 2026-11-26 23:50 (UTC-05:00)

Secure Customer Portal Enterprise Premium 2.0

### Mejoras realizadas

- Secure Customer Portal Enterprise Premium 2.0 unifica el verificador, incorpora un encabezado compacto para la cuenta y muestra el tiempo restante de sesión.

### Actualizaciones de seguridad

- El portal vincula el contador al vencimiento real de la sesión. Al vencer, retira el contenido protegido y vuelve a solicitar la verificación.

## v1.5.360 — 2026-11-26 23:38 (UTC-05:00)

Envío de proformas mediante Mail Pro

### Mejoras realizadas

- Los intentos de correo de proformas quedan en Mail Pro y en el historial de la proforma. ADI muestra incidencias de entrega registradas y una respuesta SMTP ambigua bloquea envíos duplicados.

### Errores corregidos

- El envío por correo de proformas utiliza Mail Pro, permite confirmar el destinatario y adjunta automáticamente el PDF con un enlace seguro. Se corrigió el PDF público cuando se oculta la identificación.

## v1.5.359 — 2026-11-26 23:30 (UTC-05:00)

Identidad visual corporativa en los portales públicos

### Mejoras realizadas

- La política visual de Órdenes Pro y las pruebas en Chromium cubren contraste, navegación por teclado y el diseño de los portales en móvil, tableta y escritorio.

### Errores corregidos

- La verificación de identidad y el portal de cuenta recuperan el fondo oscuro y los azules corporativos mediante tokens compartidos. Se conserva el modo claro explícito.

## v1.5.358 — 2026-11-26 23:09 (UTC-05:00)

ADI Smart Identity Verification 2.0

### Nuevas funcionalidades

- ADI Smart Identity Verification 2.0 muestra una instrucción por tipo de documento en proformas, presupuestos, el portal del cliente, autorizaciones y citas. Los formularios de cuatro dígitos admiten pegado y avance automático.

### Mejoras realizadas

- Los correos de presupuestos y autorizaciones indican el tipo de identificación. WhatsApp Business admite una nueva plantilla de proforma y conserva como respaldo una plantilla compatible y aprobada.

### Actualizaciones de seguridad

- Las proformas emiten claves aleatorias de 30 minutos después de verificar la identidad. El servidor conserva el límite de intentos, registra el resultado sin los dígitos y mantiene los códigos de un solo uso de los módulos que los requieren.

## v1.5.357 — 2026-11-26 21:07 (UTC-05:00)

Indicador de WhatsApp real en ADI — Asistencia de redacción

### Errores corregidos

- ADI — Asistencia de redacción: el indicador de WhatsApp muestra el estado real de la integración («WhatsApp conectado») en lugar de «WhatsApp pendiente» fijo

## v1.5.356 — 2026-11-26 00:43 (UTC-05:00)

ADI Smart Notifications Premium 3.0: avisos al cliente compactos con estados reales, diagnóstico de ADI e historial de intentos

### Nuevas funcionalidades

- Diagnóstico de ADI en avisos fallidos u omitidos (categoría, causa real del proveedor y qué hacer) e historial de intentos y respuestas de Meta por aviso (migración 129); los avisos históricos conservan su estado y no se reenvían solos

### Mejoras realizadas

- ADI Smart Notifications Premium 3.0: avisos al cliente en tarjetas compactas con estados reales, contadores que filtran, detalle desplegable y el mismo componente en órdenes, repuestos, historial de WhatsApp, historial de correos de la orden y citas

## v1.5.355 — 2026-11-25 23:54 (UTC-05:00)

Premium Smart Status 2.0 y estado de cuenta 80 mm sin textos encimados

### Mejoras realizadas

- Premium Smart Status 2.0: indicadores de estado de presupuesto con iconos modernos, colores semánticos, pulso discreto si requieren atención, reloj animado mientras esperan aprobación, confirmación visual al aprobarse y descripción al pasar el cursor, en todo el sistema

### Errores corregidos

- Estado de cuenta en ticket de 80 mm: un nombre de cliente largo ya no se monta sobre la etiqueta «Cliente»

## v1.5.354 — 2026-11-25 23:21 (UTC-05:00)

Correcciones: reporte de cierre de caja sin textos encimados y signo $ alineado en los presupuestos

### Errores corregidos

- Reporte de cierre de caja: el nombre de la empresa ya no se monta sobre el título, las líneas de total ya no tachan las filas, la tabla de transferencias muestra el medio en su propia columna y la dirección, el contacto y los nombres largos se ven completos
- Presupuestos: el signo $ del precio queda centrado y del mismo tamaño que el valor

## v1.5.353 — 2026-11-25 22:48 (UTC-05:00)

Smart Catalog: centro de control operativo en producción y fotografías al registrar productos en Inventario

### Nuevas funcionalidades

- Inventario: fotografía del producto (con galería) en la ficha y al crear un producto desde el ingreso de mercadería; lo creado desde Inventario queda como permanente

### Errores corregidos

- Smart Catalog: el centro de control y el reporte de candidatos respondían con error en producción (revisión demasiado lenta con la base en la nube); ahora usan pocas consultas agrupadas

## v1.5.352 — 2026-11-25 22:34 (UTC-05:00)

Smart Catalog & Inventory Pro 3.0: clasificación profesional, fotografías integradas y depuración segura de artículos temporales (simulación)

### Nuevas funcionalidades

- Smart Catalog & Inventory Pro 3.0: ocho tipos de artículo con iconos y subcategorías administrables desde Configuración, compatibles con las categorías fiscales y de inventario existentes
- Ventana «Nuevo artículo o servicio»: campos según el tipo, coincidencias antes de crear (sin duplicados) y registro temporal o permanente
- Smart Catalog Cleanup: depuración de artículos temporales tras 30 días sin presupuestos vigentes, en modo simulación; archiva (nunca borra), protege lo vendido, facturado, comprado o con inventario y permite restaurar
- Fotografías del catálogo: principal optimizada (originales de hasta 10 MB), galería con arrastrar y soltar y cámara, visibles en Inventario y opcionales en el PDF del presupuesto

## v1.5.351 — 2026-11-25 22:33 (UTC-05:00)

PC-DOCTOR Mail Pro Fluent 2.0: barra de comandos estilo Outlook, paneles ajustables, avatares y agrupación por fecha

### Mejoras realizadas

- PC-DOCTOR Mail Pro Fluent 2.0: barra de comandos estilo Outlook que nunca recorta botones, paneles ajustables por arrastre o teclado, avatares, agrupación por fecha, acciones rápidas al pasar el cursor, carga con esqueleto y encabezado compacto
- Correo: Archivar y Etiquetas disponibles desde el mensaje abierto, pantalla completa de lectura y respeto de la preferencia de movimiento reducido

## v1.5.350 — 2026-11-25 16:30 (UTC-05:00)

ADI Release Monitor 2.0: ventana de estabilidad premium, 19 comprobaciones de solo lectura, detalle técnico para administración y avisos inteligentes

### Nuevas funcionalidades

- ADI Release Monitor 2.0: nueva ventana de estabilidad con temporizador HH:MM:SS, barra de progreso real, LED y seis estados de color, requisitos visibles, actualización automática y última sincronización
- Release Monitor: para administración, «Verificar estado ahora» paso a paso, detalle técnico de cada comprobación, incidencias con su resolución, historial de ejecuciones e informe técnico copiable
- Cuatro comprobaciones nuevas de solo lectura: migraciones, interfaz, facturación electrónica y WhatsApp Business (19 en total)

### Mejoras realizadas

- Las verificaciones manuales ya no suman al período de seguimiento: la estabilidad solo se alcanza con las programadas y las automáticas; avisos de versión en observación, versión estable y verificación programada no recibida

## v1.5.349 — 2026-11-25 14:58 (UTC-05:00)

Correcciones: barra de cierre por inactividad en el chat, enlaces de citas de ADI y avisos de entrega vencida

### Errores corregidos

- Avisos de «entrega vencida»: una orden en espera de entrega (cliente ya avisado) ya no cuenta como atrasada; su plazo lo rige la permanencia y su prórroga
- ADI: los enlaces para agendar cita usan siempre la dirección real del sistema, en el chat web se muestran como botones «Reservar» y en WhatsApp con día y hora legibles; un enlace de Facebook ya no activa horarios de cita
- Atención en tiempo real: la barra «Cierre por inactividad» queda fija entre los botones y la conversación; los mensajes ya no se montan sobre ella

## v1.5.348 — 2026-11-25 14:16 (UTC-05:00)

Cancelación y cierre profesional de órdenes (Smart Cancellation & Closure Management) y corrección de la lista de unidades del inventario

### Nuevas funcionalidades

- Cancelación profesional de órdenes: solicitud con motivo, observaciones, verificación de identidad y evidencia; confirmación solo por administración; estados solicitada, cancelada, pendiente de liquidación, pendiente de retiro y cerrada; acta A4 con QR
- El cliente puede solicitar la cancelación desde el portal seguro; el seguimiento, ADI, los reportes y WhatsApp (plantilla pcdoctor_cancelacion_reparacion) reflejan la cancelación

### Mejoras realizadas

- Una orden cancelada bloquea los cambios de estado manuales y automáticos; solo se cobra lo autorizado; el cierre exige el equipo devuelto y saldos en cero; no se borra ningún documento ni pago

### Errores corregidos

- Inventario: en el detalle del catálogo, la serie, la ubicación y el estado de cada unidad ya no se superponen

## v1.5.347 — 2026-11-25 09:17 (UTC-05:00)

Mission Control Compact y mensajes de WhatsApp con plantillas aprobadas

### Nuevas funcionalidades

- Mission Control Compact: barra global de plazos de 10 segmentos con color progresivo (esmeralda → rojo), contador en vivo, % disponible y estado, basada solo en plazos reales del servidor. Se aplica a retiro de equipos, entrega estimada, presupuestos, cierre por inactividad, ventana de 24 h de WhatsApp, PQRS, compromisos de pago y licencias; ADI informa los plazos próximos.

### Errores corregidos

- Mensajes de WhatsApp desde la orden: «Enviar plantilla aprobada» ya no exige escribir un texto, y si el servidor tiene una plantilla general configurada que no está en la lista de plantillas de Órdenes Pro, se usa en lugar de fallar.

## v1.5.346 — 2026-11-24 20:44 (UTC-05:00)

WhatsApp: recordatorio de retiro en espera de entrega

### Errores corregidos

- WhatsApp: el recordatorio de retiro se omitía en órdenes «En espera de entrega» (solo aceptaba «Listo»). Ahora vale para ambos estados, también en los recordatorios automáticos, y un aviso omitido porque el estado había cambiado se puede reintentar si vuelve a ser cierto.

## v1.5.345 — 2026-11-24 20:40 (UTC-05:00)

WhatsApp: ventana de 24 horas y errores en español

### Errores corregidos

- WhatsApp desde la orden: si pasaron más de 24 horas desde el último mensaje del cliente, ya no se envía texto libre (Meta lo rechazaba con «Re-engagement message»); se avisa antes y se ofrece la plantilla aprobada. Los fallos que informa Meta se muestran en español.

## v1.5.344 — 2026-11-24 20:31 (UTC-05:00)

ADI: alineación y diseño profesional

### Mejoras realizadas

- ADI: diseño más profesional y alineado. Monitor en filas con icono en mosaico y número a la derecha, barras de desplazamiento finas y oscuras, encabezado compacto que da más altura a la conversación, modo compacto para pantallas bajas, desvanecido al final de la conversación y sin la burbuja flotante dentro del propio Centro de ADI.

## v1.5.343 — 2026-11-24 20:25 (UTC-05:00)

Clave de acceso en QR en el ticket

### Mejoras realizadas

- Ticket de factura: la clave de acceso se muestra en un solo código QR (con la clave completa) y en texto legible, en lugar de dos códigos de barras. El ticket es más corto y se lee con cualquier celular. El RIDE A4 no cambia.

## v1.5.342 — 2026-11-24 20:08 (UTC-05:00)

Portal seguro del cliente y ADI Executive Intelligence 6.0

### Nuevas funcionalidades

- Portal seguro del cliente: desde el QR de seguimiento, con los últimos 4 dígitos de su identificación, el cliente consulta por 15 minutos el saldo de su orden y descarga recibos, comprobante de entrega, RIDE de facturas autorizadas y su estado de cuenta. Solo lectura, auditado y configurable por acción.

### Mejoras realizadas

- ADI Executive Intelligence 6.0: tres paneles con Executive Live Monitor siempre visible en escritorio, estados reales de conexión con último dato válido marcado como desactualizado, skeletons, alertas en 4 niveles con departamento, 11 departamentos de acceso, compositor sin superponer y borrador conservado.

## v1.5.341 — 2026-11-24 17:20 (UTC-05:00)

Plantilla de códigos de WhatsApp

### Nuevas funcionalidades

- WhatsApp: crear desde Integraciones la plantilla de autenticación «pcdoctor_codigo» en Meta (código con botón «Copiar código», caducidad de 5 minutos) y comprobar su aprobación; se conecta sola a los códigos de verificación cuando Meta la aprueba.

## v1.5.340 — 2026-11-24 16:40 (UTC-05:00)

Comprobantes de pago, anticipo y entrega

### Nuevas funcionalidades

- Comprobantes no tributarios: recibo de pago en ticket de 80 mm y con QR de consulta segura y factura vinculada; nuevo comprobante de anticipo (A5 y térmico) y nuevo comprobante de entrega de equipo (A4 y térmico) con servicio realizado, estado de pago, garantía registrada y constancia de recepción.

## v1.5.339 — 2026-11-24 14:33 (UTC-05:00)

ADI Executive Intelligence 5.0 y Premium Smart Dropdown 2.0

### Nuevas funcionalidades

- ADI Executive Intelligence 5.0: nuevo espacio de trabajo con historial (favoritas, archivadas, por fecha), estado verificado del servicio, tarjetas en vivo, Insights verificables, sugerencias según los datos reales, accesos por departamento, tablas con gráfico, exportar, imprimir, calificar, regenerar y pantalla completa.

### Mejoras realizadas

- ADI administrativa consulta finanzas, facturación, cartera, atención a clientes, repuestos, inventario e infraestructura con permisos validados en el servidor, solo lectura, con pasos y fuentes reales y sin guardar contraseñas ni tokens.
- Premium Smart Dropdown 2.0: todas las listas se alinean al campo, se abren hacia arriba si no hay espacio, respetan los márgenes, se recolocan al desplazar, funcionan en ventanas modales y las largas tienen buscador; navegación completa con teclado.

### Errores corregidos

- Listas desplegables: la Marca de Nueva orden (y Provincia, Cantón, Parroquia y Localidad) abría la lista nativa del navegador a toda la altura y con otros colores. Ahora usan la lista del sistema, alineada al campo, con altura limitada y búsqueda sin acentos.

## v1.5.338 — 2026-11-24 13:35 (UTC-05:00)

Recuperación de mensajes de WhatsApp omitidos por el límite mensual

### Mejoras realizadas

- Centro de Atención: administración puede pasar al personal los mensajes de WhatsApp que llegaron con el límite mensual alcanzado (antes de 1.5.337). Se crea una conversación por cliente en «Esperan asesor», con la hora; no se envía nada al cliente.

## v1.5.337 — 2026-11-24 13:27 (UTC-05:00)

WhatsApp sin mensajes perdidos por el límite mensual, límites ampliados y reportes de facturación

### Nuevas funcionalidades

- Facturación: reporte con los filtros de la lista y nuevo filtro por forma de pago; facturado frente a cobrado, por cobrar, año en curso frente al anterior y notas de crédito, por ambiente. Exportación a Excel, CSV y PDF con auditoría.

### Mejoras realizadas

- WhatsApp: límites mensuales de seguridad ampliados por administración a 300 respuestas de ADI y 500 envíos en total.

### Errores corregidos

- WhatsApp: al alcanzar el límite mensual, ADI dejaba de responder y el mensaje del cliente se perdía sin aparecer en el Centro de Atención. Ahora se guarda y pasa a «Esperan asesor» con prioridad alta, sin enviar nada.

## v1.5.336 — 2026-11-24 12:24 (UTC-05:00)

Reportes: hora de actualización en hora de Ecuador

### Errores corregidos

- Reportes: la hora «Actualizado a las…» de la barra de filtros se muestra siempre en hora de Ecuador, igual que el reloj y el indicador EN VIVO.

## v1.5.335 — 2026-11-24 12:13 (UTC-05:00)

Live Support 4.0, confirmaciones de lectura y Mission Control 5.1

### Nuevas funcionalidades

- ADI Live Support Center 4.0: cierre por inactividad de 8 minutos controlado por el servidor (desactivado hasta su activación administrativa con simulación previa), filtros de bandeja, contador visible, pausa del cierre, notas internas y métricas de atención.
- Live Read Receipts 1.0: estados enviado, entregado y leído en chat web y WhatsApp, basados solo en confirmaciones reales (Meta firmadas o lectura visible en el widget). Nunca retroceden y no reinician el cierre por inactividad.

### Mejoras realizadas

- Technical Mission Control 5.1: tarjetas con comparación frente al periodo anterior, indicadores circulares con denominador válido y metodología, EN VIVO, resumen de ventas y finanzas (solo administración) y modo pantalla completa.
- ADI pide el modelo exacto o el número de parte antes de ofrecer repuestos compatibles.

## v1.5.334 — 2026-11-24 08:29 (UTC-05:00)

Encabezado sin desplazamiento horizontal hasta 1580 px

### Errores corregidos

- Encabezado: el menú de administración también desbordaba entre 1521 y 1580 px (por ejemplo, una pantalla de 1920 px con zoom del 125 %). La corrección de la 1.5.329 se amplía a ese rango; verificado cada 4 px entre 1200 y 1700 px.

## v1.5.333 — 2026-11-24 08:27 (UTC-05:00)

ADI Smart Collections 3.2: interfaz financiera responsive corregida

### Errores corregidos

- ADI Smart Collections 3.2: corregidos los encabezados encimados, las palabras e importes partidos y los botones apilados de la 1.5.332. Tabla de seis grupos que pasa a tarjetas según el ancho real del contenedor, botones que nunca se cortan y prueba visual automatizada en 7 anchos y 4 niveles de zoom.

## v1.5.332 — 2026-11-24 08:15 (UTC-05:00)

ADI Smart Collections 3.1: Premium Financial Management

### Nuevas funcionalidades

- ADI Smart Collections 3.1: estados financieros verificables por colores, contadores separados de retiro y atraso, reclamos que bloquean la cobranza, indicadores sin duplicidades, tabla compacta con menú de acciones, expediente con seis pestañas y tres motivos nuevos de ADI.

### Errores corregidos

- ADI Smart Collections 3.1: «Pago al retirar» ya no se clasifica como deuda por vencer o vencida ni muestra cero días de mora; una orden cubierta solo con una transferencia por validar ya no desaparece de la cartera (queda «Pendiente de conciliación»); conciliación precisa en lugar de «Al día»; marcas de equipo sin repetir (HP HP).

## v1.5.331 — 2026-11-24 08:09 (UTC-05:00)

Database Guardian Pro 1.0: migraciones verificadas con evidencia y monitor de base de datos

### Nuevas funcionalidades

- Database Guardian Pro 1.0: estado individual verificado de cada migración (registro, tablas, columnas, índices y checksum), libro de migraciones (migración 122), bloqueo contra ejecuciones simultáneas, recuperación segura con reintentos y cortacircuitos, monitor de cinco estados con latencias, historial de incidencias, exportación y control obligatorio previo a publicar.

### Errores corregidos

- Database Guardian Pro 1.0 — causa raíz de la incidencia del 24/11 02:04: Vercel publicó el código antes de aplicar las migraciones 119 y 120 y el monitor, que comparaba cantidades, lo marcó como fallo crítico aunque la conexión era correcta. Ahora verifica la estructura real y una migración aditiva pendiente es advertencia.

## v1.5.330 — 2026-11-24 07:08 (UTC-05:00)

ADI 3.0 fases 4 y 5: Smart Collections, estados de cuenta, retiros, auditoría y propuestas de seguimiento

### Nuevas funcionalidades

- ADI 3.0 · fase 4: ADI Smart Collections en Facturación → Cartera ADI: indicadores de cartera (capital, vencida, por vencer, intereses simulados aparte, intereses autorizados /bin/bash), filtros, expediente económico del cliente, marcas de gestión (suspender recordatorios, derivar, conciliación, observación; migración 121) y estados de cuenta en PDF A4 y ticket de 80 mm.
- ADI 3.0 · fase 5: equipos pendientes de retiro con alertas a los 30, 60, 85 y 90 días (sin disponer nunca del equipo), auditoría de comunicaciones (motivo, fuente, entrega, respuesta y resultado) y propuestas de seguimiento por eventos que una persona revisa; sin envío automático.

## v1.5.329 — 2026-11-24 06:39 (UTC-05:00)

Encabezado sin desplazamiento horizontal a 1300-1520 px

### Errores corregidos

- Encabezado: el menú de administración ya no desborda la pantalla entre 1300 y 1520 px de ancho (antes aparecía un desplazamiento horizontal, p. ej. en pantallas de 1366 px).

## v1.5.328 — 2026-11-24 06:36 (UTC-05:00)

Premium Invoice View 5.0 y Smart Fiscal Status 5.0

### Nuevas funcionalidades

- Premium Invoice View 5.0: ventana de factura rediseñada con logotipo original, datos tributarios del emisor, barra de acciones (Imprimir, Ticket 80 mm, Descargar PDF, Descargar XML), indicador de ambiente, tarjeta con acento rosa corporativo, estado SRI propio de la factura y clave de acceso con botón Copiar.
- Smart Fiscal Status 5.0: el aviso amarillo fijo de producción se sustituye por un indicador dinámico (verde, amarillo, rojo, gris) y un monitor de integración tributaria con comprobación de solo lectura a AZUR (como máximo una por minuto), estado inferido del SRI, autenticación, tiempo de respuesta, historial de incidencias e intervalo configurable.

### Mejoras realizadas

- Listado persistente de pendientes del proyecto en docs/PENDIENTES.md, con lo hecho y lo que depende de administración o de pruebas físicas.

## v1.5.327 — 2026-11-24 02:04 (UTC-05:00)

ADI 3.0 fases 2 y 3: compromisos de pago y simulador de intereses (solo simulación)

### Nuevas funcionalidades

- ADI 3.0 · fase 2: compromisos de pago (migración 119) con evidencia de aceptación, estados calculados con pagos confirmados (pendiente, próximo, cumplido, parcial, incumplido, en revisión, reprogramado, cancelado), reprogramación y cancelación controladas; con un compromiso vigente no se envían recordatorios de saldo.
- ADI 3.0 · fase 3: Configuración financiera — Tasas legales Ecuador (migración 120, con fuente oficial, evidencia y doble validación) y simulador de intereses solo en modo simulación: gracia de 90 días, interés simple base 365 en Decimal, sin capitalizar ni cobrar retroactivamente; no afecta saldos ni se comunica al cliente.

## v1.5.326 — 2026-11-24 01:59 (UTC-05:00)

ADI 3.0 fase 1 (comunicación inteligente) y Epson Precision Print 4.2

### Nuevas funcionalidades

- ADI Enterprise AI 3.0 · fase 1: análisis integral de la orden (filtrado, sin notas internas, costos ni credenciales), 21 motivos de mensaje según los datos registrados, control previo al envío de 12 puntos (horario de cobranza L-V 08:00-19:00 sin feriados, una gestión diaria, privacidad, consentimiento) y gestión de retrasos atribuibles a PC-DOCTOR.

### Mejoras realizadas

- Epson Precision Print 4.2: ticket de factura con página de 80 mm y contenido centrado en 68 mm (58 mm: 44 mm), tamaños de letra definidos, logotipo de 24 mm, columnas alineadas, altura según el contenido sin espacio final, Code 128 legible en partes junto al QR y muestra de calibración con datos ficticios.

## v1.5.325 — 2026-11-24 01:10 (UTC-05:00)

Centro de impresión: obtener el RIDE de AZUR de facturas ya autorizadas

### Errores corregidos

- Centro de impresión: botón «Obtener RIDE de AZUR» en facturas autorizadas sin RIDE guardado. Si falta el id interno de AZUR, se busca por clave de acceso solo para leer el PDF y los XML (consulta de lectura): no emite, no envía, no consume secuenciales ni modifica la factura.

## v1.5.324 — 2026-11-24 01:04 (UTC-05:00)

Centro de impresión: RIDE de AZUR disponible cuando está guardado; ticket con QR legible

### Errores corregidos

- Centro de impresión: el RIDE original de AZUR aparece disponible cuando su PDF quedó guardado al autorizarse (antes se exigía provider_id y salía no disponible en facturas reales autorizadas).
- Ticket térmico: se retira el Code 128 de la clave de acceso, que a un punto por módulo solo se leía en 6 de cada 10 claves; la clave queda en texto y en un QR más grande, leído en el 100 % de 60 claves a 203 dpi. El RIDE A4 conserva su Code 128.

## v1.5.323 — 2026-11-24 00:50 (UTC-05:00)

Centro de impresión y Smart Table 4.1

### Nuevas funcionalidades

- Centro de impresión — PC-DOCTOR: ticket de factura «Tech Retail Invoice 4.0» en 80 mm (Epson TM-m30II) y 58 mm, factura A4 y RIDE original de AZUR; vista previa, copias, formato predeterminado por usuario, botón Imprimir siempre visible e historial de impresión que nunca afirma «impreso en papel».

### Mejoras realizadas

- Smart Table 4.1: menú de acciones que ya no se recorta (fuera de la tabla, se abre hacia arriba si hace falta, panel inferior en el móvil), acciones principales siempre visibles, tarjetas compactas en pantallas medianas y paginación compacta.

### Errores corregidos

- La vista previa de PDF ya no sale en blanco por la política de seguridad, la página de inicio de sesión ya no hace una petición sin sesión (error 401) y el menú de acciones de facturas ya no queda recortado ni crea barras de desplazamiento internas.

## v1.5.322 — 2026-11-24 00:03 (UTC-05:00)

Premium Billing Center

### Mejoras realizadas

- Premium Billing Center: indicadores por período (hoy, mes en curso, mes anterior o rango) con lo registrado; comprobantes con filtros por fecha, cliente y estado, orden por columna y paginación; acciones rápidas: ver, RIDE, XML autorizado, consultar autorización, copiar clave, historial, correo y WhatsApp con confirmación manual.

### Errores corregidos

- En producción, Facturación ya no dice «pruebas»: el botón «Emitir factura» y su confirmación avisan que es una factura REAL con validez tributaria; las notas de crédito indican que su envío al SRI por AZUR aún no está disponible en lugar de afirmar validez.

## v1.5.321 — 2026-11-23 14:05 (UTC-05:00)

Atención humana real por WhatsApp

### Nuevas funcionalidades

- Atención humana real por WhatsApp: «ASESOR» crea una solicitud con código ATN-…, prioridad por urgencia (viaje, queja, espera), ADI deja de responder y el asesor contesta desde el Centro de Atención con la respuesta enviada por WhatsApp; aceptar, transferir y cerrar avisan al cliente.

### Mejoras realizadas

- Consulta verificada de órdenes por WhatsApp: diagnóstico publicado, presupuesto con su estado, repuestos y opción SOLICITAR una actualización; el panel de WhatsApp indica si las respuestas automáticas de ADI están activas.

### Errores corregidos

- ADI ya no puede afirmar que transfirió a un asesor sin registrarlo; los mensajes del cliente con un asesor activo ya no se descartan; la respuesta del asesor ahora llega por WhatsApp; una solicitud nueva figura como esperando en el Centro de Atención.

## v1.5.320 — 2026-11-23 09:45 (UTC-05:00)

Facturación: retirar documentos de prueba

### Mejoras realizadas

- Facturación: un documento emitido en pruebas (sin validez tributaria) puede retirarse desde su detalle, solo por administración y con motivo; deja de contar en el panel, lo vendido vuelve al inventario y no se borra ni se envía nada. No afecta a la numeración real.

## v1.5.319 — 2026-11-23 09:41 (UTC-05:00)

WhatsApp: avisos interrumpidos

### Mejoras realizadas

- WhatsApp: un aviso interrumpido en «Enviando» (sin respuesta de Meta) puede marcarse como no enviado desde el historial, solo por administración, con motivo y auditoría; no envía nada.

## v1.5.318 — 2026-11-23 09:22 (UTC-05:00)

Corrección: migraciones desde Sistema

### Errores corregidos

- Aplicar migraciones desde Sistema fallaba en la base central con un error temporal genérico: el recuento de filas ya no consulta tablas internas del proveedor, no retiene la base y, si la base rechaza una migración, se muestra el motivo real sin dejar nada a medias.

## v1.5.317 — 2026-11-23 09:11 (UTC-05:00)

Migraciones desde Sistema

### Nuevas funcionalidades

- Sistema → Migraciones de la base de datos (solo administración): muestra las migraciones pendientes y aplica desde el servidor las que solo crean tablas o índices nuevos, con respaldo verificado de las últimas 24 h, confirmación escrita, comprobación de que ninguna tabla pierde filas y auditoría.

### Errores corregidos

- La incidencia «Conectividad con la base de datos» de la 1.5.315 se debía a la migración 115 sin aplicar en producción; ahora se aplica desde Sistema.

## v1.5.316 — 2026-11-23 09:03 (UTC-05:00)

Corrección: WhatsApp sin la migración 115

### Errores corregidos

- La 1.5.315 dependía de la migración 115, que Vercel no aplica: sin ella el conteo mensual de WhatsApp fallaba y con él los envíos. Ahora, mientras falte la migración, WhatsApp funciona igual, ADI no revela nada de las órdenes y el panel indica que falta aplicarla.

## v1.5.315 — 2026-11-23 08:37 (UTC-05:00)

Verificación de identidad por WhatsApp para ADI

### Nuevas funcionalidades

- Verificación de identidad en la orden (solo administración): contactos autorizados con su comprobación, última verificación, sesiones, intentos fallidos, alertas, auditoría y botones para revocar; plantilla de autenticación del código en Integraciones → WhatsApp.

### Errores corregidos

- La prueba de enlaces de reserva de ADI espera ahora la URL completa de la agenda, como se cambió a propósito para que los enlaces funcionen en WhatsApp.

### Actualizaciones de seguridad

- ADI solo informa sobre una orden por WhatsApp después de verificar la identidad con un código de 6 dígitos enviado al teléfono autorizado (titular o contacto registrado por administración): 5 minutos, 3 intentos, un solo uso, guardado solo como HMAC y sesión de 15 minutos sin actividad.
- Sin verificación ADI no revela titular, equipo, fechas, importes ni enlaces; otra orden exige otra verificación; cambiar contactos o el teléfono del titular anula sesiones y códigos; el código y los datos de la orden no entran en el historial que viaja a la IA; ADI nunca cambia un teléfono.

## v1.5.314 — 2026-11-22 11:25 (UTC-05:00)

Centro de Respaldos Premium 2.0

### Mejoras realizadas

- Centro de Respaldos Premium 2.0: Configuración → Respaldos se organiza en cuatro secciones (Estado general, Supervisión, Acciones y Auditoría) con datos reales del servidor y estados correcto, ejecutándose, advertencia, error y pendiente; confirmación antes de crear un respaldo.
- Auditoría de respaldos: contadores de los últimos 30 días, historial con fecha, duración y tamaño de cada operación, filtros, descarga en CSV, verificación SHA-256 y restauración de prueba visibles. Sin cambios en el respaldo, Google Drive, cifrado ni tareas programadas.

## v1.5.313 — 2026-11-22 00:15 (UTC-05:00)

Respaldo completo en Google Drive

### Nuevas funcionalidades

- Respaldo completo en Google Drive: además de la base (con fotos, documentos y firmas) guarda el código con su versión, la configuración y credenciales cifradas, las tareas programadas, las dependencias y las instrucciones para reconstruir Órdenes Pro; botón «Crear respaldo completo ahora» con progreso, fecha, tamaño y resultado.

### Mejoras realizadas

- Restauración de prueba completa: arranca el sistema restaurado en un entorno aislado, sin red de salida ni credenciales, y comprueba sesión, órdenes, clientes, catálogo y el PDF de una orden; el panel muestra qué contiene cada respaldo y nunca lo llama completo si falta algo.

## v1.5.312 — 2026-11-21 22:55 (UTC-05:00)

Respaldos en Google Drive

### Nuevas funcionalidades

- Respaldos en Google Drive: el propio servidor guarda cada día a las 02:00 (con reintentos a las 04:00 y 07:00) una copia cifrada en PC-DOCTOR S.A./Órdenes Pro/Respaldos Base de Datos, sin depender de la oficina ni de Podman, y la verifica con el SHA-256 de Google, descargándola y restaurándola aislada.

### Mejoras realizadas

- Configuración → Respaldos · Google Drive: conectar con Google (sin pedir la contraseña en Órdenes Pro), verificar conexión, crear carpeta, respaldo ahora, verificar integridad, restauración de prueba, espacio, historial y alertas; solo indica «Protegido» tras un respaldo verificado. Se retira MEGA.

## v1.5.311 — 2026-11-21 22:01 (UTC-05:00)

Respaldos en MEGA Cloud

### Nuevas funcionalidades

- Respaldos en MEGA Cloud: un agente en el equipo de la oficina, con la herramienta oficial de MEGA, guarda cada día a las 02:00 una copia cifrada en PC-DOCTOR S.A./Ordenes Pro/Respaldos Base de Datos y la verifica descargándola y restaurándola aislada; si MEGA o internet fallan, queda pendiente y se reintenta sola.

### Mejoras realizadas

- Configuración → Respaldos: estado del agente, conexión y espacio de MEGA, último respaldo local y en MEGA, pendientes, órdenes (respaldo ahora, verificar, descargar, restaurar aislado, reintentar) e historial. Se retira la integración con Microsoft OneDrive; la copia local se mantiene.

## v1.5.310 — 2026-11-21 20:39 (UTC-05:00)

Asistente de OneDrive y respaldo en el servidor

### Mejoras realizadas

- Respaldos en OneDrive: asistente en Configuración → Respaldos para conectar la cuenta (personal, familiar o de empresa) sin tocar archivos del servidor; el respaldo diario de las 02:00 y «Realizar respaldo ahora» los ejecuta el propio servidor, verificados descargándolos y restaurándolos aislados.

### Errores corregidos

- Respaldos: el panel separa la base central, la copia local de la oficina, la sincronización y OneDrive; la copia de 37,8 MB del equipo aparece en el historial con sus datos reales; sin OneDrive conectado nunca se muestra un respaldo en la nube y los botones explican qué falta.

## v1.5.309 — 2026-11-21 19:19 (UTC-05:00)

Respaldos automáticos en Microsoft OneDrive

### Nuevas funcionalidades

- Respaldos automáticos en Microsoft OneDrive: copia diaria cifrada a las 02:00 generada en la nube aunque la oficina esté apagada, verificada descargándola y restaurándola en un entorno aislado, con conservación de 30 diarios, 12 semanales y 12 mensuales y panel en Configuración → Respaldos.

### Errores corregidos

- Alerta «Respaldo atrasado»: la causa era que el respaldo dependía del equipo de la oficina encendido (apagado del 19 al 21 de noviembre). Ahora solo cuenta un respaldo verificado, y hay alertas separadas para respaldo fallido y conexión con OneDrive vencida.

## v1.5.308 — 2026-11-21 18:21 (UTC-05:00)

Premium Animated Icons 3.0 (fases 2 a 4)

### Mejoras realizadas

- Premium Animated Icons 3.0 (fases 2 a 4): los iconos de documentos de la orden, Repuestos y el portal público (citas, PQRS, acceso y prefijo telefónico) usan el sistema común de iconos animados; todos los módulos se auditaron en escritorio y móvil sin iconos sin nombre, cortados ni desalineados.
- Animaciones en bucle revisadas: el latido de «En vivo» y la luz de estabilidad avisan con tres pulsos y luego el color indica el estado; el fondo tecnológico y el orbe de ADI se conservan.

## v1.5.307 — 2026-11-21 17:44 (UTC-05:00)

Premium Animated Icons 3.0 (fase 1)

### Nuevas funcionalidades

- Premium Animated Icons 3.0 (fase 1): componente único de iconos animados sobre Lucide, con microinteracciones breves al pasar el cursor, pulsar, seleccionar y en los avisos de éxito o error; sin animaciones en bucle y sin movimiento con «reducir movimiento» activado.

### Mejoras realizadas

- Estados de orden con la misma identidad de color en toda la plataforma (cliente en ámbar, aprobación en violeta, reparación en azul, listo en verde, entregado en turquesa) y el indicador de saldo pendiente con icono propio, no solo color.

## v1.5.306 — 2026-11-19 14:30 (UTC-05:00)

Barra superior estable al recargar

### Errores corregidos

- Barra superior: al recargar (F5 o Ctrl + R) la versión, el buscador, el reloj y el clima ya no se montan sobre el logotipo ni el usuario en tableta y móvil; la barra mantiene su altura durante la carga y nada cambia de sitio al llegar los datos.
- Barra superior: esqueletos de carga en lugar de valores provisionales falsos («Clima no disponible», «PC», «Cargando…»); el nombre largo se recorta con «…» y se ve completo en un tooltip; la tarjeta del clima ya no pega el texto al borde y los avisos no tapan el menú de cuenta.

## v1.5.305 — 2026-11-19 09:31 (UTC-05:00)

Gastos internos de la orden (Premium Compact)

### Nuevas funcionalidades

- Gastos internos de la orden en tres secciones: resumen financiero (costo interno registrado, otros gastos, total y valor cubierto por PC-DOCTOR), registro de gastos con categoría, fecha, responsable y comprobante opcional, con editar y anular, y coberturas empresariales con revisar y revocar.

### Errores corregidos

- Gastos internos: la tarjeta se actualiza al gestionar una cobertura desde el botón PC-DOCTOR de una partida (antes quedaba con datos viejos hasta reabrir el presupuesto); los textos largos se ajustan dentro de la tarjeta y los campos del gasto tienen etiqueta y validación.

## v1.5.304 — 2026-11-19 08:29 (UTC-05:00)

Panel derecho Premium de Presupuestos

### Mejoras realizadas

- Presupuestos: panel derecho Premium de 400 a 500 px cuando hay espacio, total al cliente en tarjeta magenta, Beneficio y cobertura con el estado de autorización de las coberturas (con carga y error) e Información del presupuesto completa con botón para copiar el número.

### Errores corregidos

- Presupuestos: los importes del Resumen económico ya no se cortan ni salen por el borde derecho del panel (cada fila separa concepto e importe; el importe nunca se parte), y el editor ya no se desplaza horizontalmente en pantallas de 320 px.

## v1.5.303 — 2026-11-19 00:54 (UTC-05:00)

Presupuesto Premium Enterprise (diseño aprobado)

### Mejoras realizadas

- Presupuestos: diseño Premium Enterprise aprobado. Tabla de partidas con icono, precio, descuento, botón PC-DOCTOR en la columna Cobertura y Total cliente, con etiquetas de cobertura, beneficio, descuento y «Cliente paga» bajo cada partida, sin superposiciones ni textos cortados.
- Presupuestos: panel lateral con Resumen económico (Total cotizado al cliente destacado), Beneficio y cobertura (beneficio, % y lo que paga el cliente), Información del presupuesto y Gastos internos de la orden (costo interno, otros gastos y total); cabecera con número copiable, cliente y etiquetas.

## v1.5.302 — 2026-11-18 23:59 (UTC-05:00)

Cobertura Empresarial Enterprise 3.0 y tabla de partidas corregida

### Nuevas funcionalidades

- Cobertura Empresarial Enterprise 3.0: panel unificado con resumen financiero (precio comercial, cobertura, saldo del cliente, costo interno, gasto reconocido y saldo interno), pestañas Gestión, Seguimiento, Pagos y gastos e Historial, estados independientes (autorización, pago interno, ejecución y recepción) y pie fijo.
- Cobertura por importe fijo (además de total y parcial) y gastos internos de la orden (transporte, terceros…) que PC-DOCTOR asume sin cobrarlos al cliente.

### Mejoras realizadas

- Presupuestos: columna Cobertura propia y Total con el importe final a cargo del cliente; tipos con nombre corto; descripciones largas en hasta tres líneas que se amplían al editar.

### Errores corregidos

- Presupuestos: los importes de la tabla de partidas ya no se enciman ni quedan ocultos; la tabla aparece solo cuando sus columnas caben y los botones de duplicar y eliminar no invaden los importes.
- Cobertura PC-DOCTOR: corregir el texto de una partida cubierta conserva su cobertura (antes quedaba sin vínculo y había que crear otra); las coberturas que perdieron su partida se listan en el presupuesto para revisarlas y revocarlas.

## v1.5.301 — 2026-11-18 22:06 (UTC-05:00)

Cobertura Empresarial PC-DOCTOR universal con dos modalidades

### Nuevas funcionalidades

- Cobertura Empresarial PC-DOCTOR para cualquier partida con importe (servicios, diagnósticos, BIOS/UEFI, mano de obra, productos, repuestos, licencias y líneas libres), con dos modalidades separadas: costo interno (PC-DOCTOR asume el costo; el cliente paga su precio) y comercial al cliente (Beneficio PC-DOCTOR que reduce el importe de la partida).
- Beneficio PC-DOCTOR transparente para el cliente: precio, beneficio con su motivo e importe final en el presupuesto, el PDF y el resumen; en la factura viaja como descuento de la línea, con el IVA sobre el importe final. Solo se aplica en presupuestos en borrador o en revisión.

### Mejoras realizadas

- Catálogo configurable de motivos de cobertura (obligatorio al solicitar), selector de modalidad en el panel, seguimiento según el tipo de partida (bienes: compra, recepción y pago; servicios: ejecución y costos asociados opcionales) y panel de Caja con modalidad, motivo y total de beneficios comerciales.

## v1.5.300 — 2026-11-18 20:47 (UTC-05:00)

Presupuesto internacional: tabla de partidas y panel lateral de cobertura

### Mejoras realizadas

- Presupuestos: las partidas se muestran como tabla (Nº, Descripción, Tipo, Cantidad, Precio unitario, Descuento, Total y Acciones) cuando hay espacio y como tarjetas compactas en tableta y móvil; la columna Descuento muestra lo que el descuento autorizado resta a cada partida.
- Presupuestos: el resumen económico muestra siempre «Descuentos» y suma la tarjeta «Información del presupuesto» (número, estado, versión, creación y validez) con las acciones rápidas; la cabecera indica «Válido hasta» cuando hay fecha.
- Cobertura PC-DOCTOR: se abre en un panel lateral sin salir del presupuesto, con pestañas Gestión, Seguimiento (solicitud y autorización, compra, recepción y pago, cada una con su propio estado) e Historial de solo lectura con el estado anterior y el nuevo. Desde 1400 px quedan a la vista presupuesto, resumen y cobertura; al cerrar, el foco vuelve al botón de la partida.

## v1.5.299 — 2026-11-18 19:18 (UTC-05:00)

Cobertura PC-DOCTOR integrada en el Presupuesto premium

### Mejoras realizadas

- Presupuestos: el botón «Cobertura PC-DOCTOR» va en la franja de acciones de cada partida de repuesto, bajo «Duplicar» y «Eliminar», en todos los anchos; aparece en cuanto se agrega el repuesto, muestra «Consultando…» mientras carga y sigue visible si la consulta falla.
- Presupuestos: en un presupuesto sin guardar, la cobertura pide «Guardar presupuesto para gestionar cobertura» (Cancelar / Guardar borrador y continuar); guarda el borrador sin avisar al cliente y abre el panel de esa partida. Un doble clic no guarda dos veces; si el guardado falla, avisa y conserva los datos.
- Cobertura PC-DOCTOR: el panel muestra cantidad, quién solicitó y autorizó (con fecha), fecha de compra, recepción, movimiento de inventario MOV-n, motivo interno, forma de pago y movimiento de caja de cada pago. El técnico ve el mismo seguimiento sin costos, proveedor, pagos ni margen.

## v1.5.298 — 2026-11-18 14:58 (UTC-05:00)

Presupuesto premium

### Mejoras realizadas

- Presupuestos: ventana rediseñada. En escritorio, área de trabajo y panel «Resumen económico» que se mantiene visible al desplazarse (estado, partidas y unidades, descuento, subtotales, IVA y Total cotizado destacado). En tableta y móvil, una columna: partidas → resumen → configuración → historial.
- Presupuestos: cabecera con estado, IVA incluido, fecha de creación y aviso «Cambios sin guardar»; partidas compactas con su tipo, duplicar y eliminar con confirmación, y «Con descuento» por partida; estado vacío con acceso al catálogo y a la línea libre; tarjeta «Configuración del presupuesto».
- Presupuestos: «Vista previa (PDF)» del borrador guardado desde el panel lateral; las observaciones se rotulan como visibles para el cliente. Cálculos, estados, permisos y presupuestos guardados sin cambios.

## v1.5.297 — 2026-11-18 14:28 (UTC-05:00)

Acceso a la Cobertura PC-DOCTOR desde Presupuestos

### Errores corregidos

- Presupuestos: el botón «Cobertura PC-DOCTOR» aparece en cada partida de repuesto también mientras el presupuesto o la partida no están guardados (antes solo aparecía al guardar y volver a abrir). Si falta guardar, ofrece «Guardar borrador y continuar» (no se envía al cliente) y abre el panel de esa partida.
- Cobertura PC-DOCTOR: si el estado no se puede consultar, el botón sigue visible y lo indica; al cerrar el panel el foco vuelve al botón de la partida.
- Presupuestos: el selector de versiones de la cabecera ya no desborda la ventana en pantallas de 320 px.

## v1.5.296 — 2026-11-18 09:30 (UTC-05:00)

Cobertura Empresarial de Repuestos PC-DOCTOR

### Nuevas funcionalidades

- Cobertura Empresarial de Repuestos PC-DOCTOR: en cada partida de repuesto del presupuesto, la empresa puede cubrir total o parcialmente el costo de compra. El cliente sigue viendo y pagando el precio de su presupuesto; costos, proveedor, pagos y margen no aparecen en sus documentos.
- Estados separados de cobertura (solicitada, autorizada, rechazada, cancelada), compra (pendiente, comprado, recibido) y pago al proveedor (pendiente, parcial, pagado). Autorizar no mueve dinero; cada pago crea un egreso de caja «Compra de repuestos — Cobertura PC-DOCTOR» sin duplicados y sin superar lo cubierto.
- Recepción del repuesto con una sola entrada de inventario a su costo real; reversos de pago solo por administración y con motivo (anulación o ingreso compensatorio); historial financiero y auditoría.
- Caja › Coberturas: panel financiero con total cubierto, obligaciones pendientes, pagado a proveedores, recibidos, margen estimado y compras del mes, con filtros y exportación CSV. Liquidación interna en A4 y ticket de 80 mm.

### Actualizaciones de seguridad

- Costos, proveedor, pagos y margen de la cobertura solo para administración, comprobado en el servidor; el técnico solo solicita y consulta estados.

## v1.5.295 — 2026-11-18 08:53 (UTC-05:00)

Licencias: menús flotantes y resumen de la licencia

### Mejoras realizadas

- Licencias: panel lateral con resumen de código, cliente e identificación, activación, vencimiento, días restantes, porcentaje de vigencia y dispositivos autorizados; nuevas acciones «Gestionar entrega» (venta, tarjeta de entrega o Entregas) y «Consultar movimientos»; grupos por cliente que se abren con animación suave.

### Errores corregidos

- Licencias: el menú de opciones «⋯» ya no queda cortado por la tabla ni oculto tras otras tarjetas; ahora flota sobre la página, abre hacia arriba o hacia abajo según el espacio, sigue al botón al desplazar y se cierra con Escape, Tab o un clic fuera, también en las últimas filas y en móvil.

## v1.5.294 — 2026-11-18 08:24 (UTC-05:00)

Prórrogas del plazo de retiro

### Nuevas funcionalidades

- Prórrogas del plazo de retiro: desde la permanencia de la orden, administración otorga 3, 7, 15, 30 días o una fecha personalizada con resumen previo (fecha original, vigente, días adicionales y nueva fecha), motivo, observaciones y responsable; ampliar o revocar con motivo; historial que nunca se sobrescribe y auditoría.
- Avisos de prórroga: interno al equipo, al cliente por correo (con resultado y reintento seguro sin duplicar) y por WhatsApp Business con su consentimiento y plantilla; recordatorios configurables antes del nuevo plazo (desactivados por defecto) y prórrogas por vencer o vencidas en el Centro de Control.

### Mejoras realizadas

- Con una prórroga vigente, la permanencia muestra «Prórroga vigente hasta …» y los vencidos, informes y avisos automáticos de permanencia usan la nueva fecha (día límite completo, hora de Ecuador); no cambia el estado de reparación ni ningún cobro.

### Actualizaciones de seguridad

- Prórrogas solo para administración y órdenes no entregadas, con control de concurrencia (el plazo vigente visto debe seguir siendo el mismo), sin duplicados por doble clic y con datos protegidos en la base (no se editan ni se borran).

## v1.5.293 — 2026-11-18 07:28 (UTC-05:00)

Licencias Digitales Enterprise 3.0: inventario por cliente y vigencia por colores

### Mejoras realizadas

- Licencias por cliente: tarjeta compacta con nombre o razón social, cédula o RUC identificado, total, activas, próximas a vencer, vencidas y próximo vencimiento; expandir o contraer cada cliente o todos (se recuerda), orden por vencimiento, cliente o creación, filtro por fabricante y logotipo del fabricante en la tabla.
- Vigencia por colores en una barra proporcional al período contratado: verde, amarillo (30 días o menos), naranja (15 o menos), rojo (vencida), azul (reservada) y gris (perpetua o sin activar, sin porcentajes ni fechas inventadas). Encabezado con total, activas, próximas a vencer, vencidas, reservadas y renovaciones pendientes, que se actualizan tras cada operación sin recargar la página.

### Actualizaciones de seguridad

- Renovaciones de licencias sin duplicados: el servidor rechaza registrar dos veces la misma vigencia y solo prolonga una licencia si su vencimiento sigue siendo el que se leyó, de modo que dos renovaciones simultáneas no se pisan; el historial nunca se sobrescribe.

## v1.5.292 — 2026-11-17 23:36 (UTC-05:00)

Catálogo de licencias Premium Compact 3.0

### Nuevas funcionalidades

- Acciones rápidas en el catálogo de licencias: Vender (abre la venta con el producto agregado), Reservar (venta pendiente de entrega: las claves quedan reservadas para el cliente), Detalles (ficha lateral del producto con todas sus acciones) y Editar; se desactivan con su motivo cuando no hay stock.

### Mejoras realizadas

- Catálogo de licencias Premium Compact 3.0: tres vistas (tarjetas compactas uniformes a 4 columnas, lista empresarial ordenable y galería) con la imagen original de cada producto, nombre completo, fabricante, duración, precio de venta, estado y existencias en barra segmentada con las cifras de disponibles, reservadas, vendidas y vencidas; costo oculto salvo con el control global.

### Errores corregidos

- La lista del catálogo de licencias se desplaza dentro de su caja en pantallas medianas y móviles en lugar de ensanchar la página.

## v1.5.291 — 2026-11-17 22:14 (UTC-05:00)

Licencias Digitales Premium Enterprise 3.0 y costo de compra protegido

### Nuevas funcionalidades

- Licencias Digitales Enterprise 3.0: indicadores de productos, disponibles, reservadas, vendidas, activadas, próximas a vencer, vencidas y agotados o stock bajo, que filtran; ciclo de vida Disponible, Reservada, Vendida, Entregada, Activada y Vencida; vencimiento real o estimado claramente diferenciados.
- Incidencias de activación con resolución registrada y reemplazo atómico por otra licencia disponible del mismo producto (la anterior queda anulada y enlazada). Alertas en el Centro de Control por stock bajo o agotado, reservas detenidas, ventas pagadas sin entregar, activaciones por confirmar e incidencias.

### Mejoras realizadas

- Catálogo de licencias a 4 columnas en monitores amplios con nombres completos; filtros de inventario por ciclo de vida, proveedor, tipo y modalidad (también en la exportación); reportes de ventas (completadas, en curso, anuladas), costos y márgenes y rotación de inventario.

### Errores corregidos

- La ficha del cliente enviaba a técnicos el costo del lote y el costo de las renovaciones de sus licencias; ya no los recibe. La protección del costo se aplica en las rutas, de modo que vale igual en el servidor local y en Vercel.

### Actualizaciones de seguridad

- Costo de compra protegido: oculto por defecto (••••••) con botón de ojo; el servidor solo lo envía a administración cuando lo pide expresamente (auditado), y nunca a técnicos, tampoco en la ficha del cliente; con el costo oculto se ocultan el margen y el reporte de márgenes, y editar no lo borra.

## v1.5.290 — 2026-11-17 21:03 (UTC-05:00)

Licencias Pro Premium 4.0: renovaciones, expediente, dispositivos y reportes

### Nuevas funcionalidades

- Licencias Pro Premium 4.0: pestaña Renovaciones con seguimiento comercial por ciclo (sin contactar, contactado, esperando respuesta, aceptado, rechazado y completado), canal, nota y próximo contacto; aceptar no cambia la vigencia, que solo se actualiza al registrar la renovación con su fecha efectiva.
- Expediente de cada licencia en panel lateral: inventario, activación y vigencia separados con semáforo, tiempo restante, contacto (llamar, WhatsApp, correo, sin envíos automáticos), dispositivos registrados con límite y retiro con motivo, renovaciones anteriores e historial. Se abre desde el Centro de Control con «Gestionar renovación».
- Reportes de licencias: disponibles, asignadas, activas, próximos vencimientos, vencidas, renovaciones realizadas y pendientes, más vendidos, ingresos por renovaciones (solo pagos confirmados) y clientes con varias licencias, con CSV e impresión A4.

### Mejoras realizadas

- Búsqueda global en Licencias Pro; avisos internos de vencimiento configurables (30, 15, 7, 1 días y el día, sin duplicados); en el Centro de Control las licencias muestran su estado comercial y un rechazo registrado cierra el pendiente y queda en Solucionadas.

### Actualizaciones de seguridad

- El seguimiento de renovaciones y los dispositivos son de solo anexado (no se editan ni borran; los equipos se retiran con motivo); el expediente y los reportes nunca incluyen credenciales; todo queda en el historial y la auditoría, solo para administración.

## v1.5.289 — 2026-11-17 20:07 (UTC-05:00)

Centro de Notificaciones y Pendientes Premium 3.0 y flujo de resolución de órdenes

### Nuevas funcionalidades

- Centro Premium 3.0: secciones Requieren mi atención, Críticas y urgentes, Pendientes de decisión, Asignadas a otros y En seguimiento; pestaña Solucionadas (quién resolvió cada pendiente, cuándo y cómo, según el historial de su módulo) e indicadores Pendientes activos y Solucionados hoy.
- Panel de resolución con barra Resolver, Asignar, Posponer, Abrir módulo y Registrar seguimiento. Órdenes: diagnóstico y recomendaciones con control de revisión, presupuestos asociados, seguimiento técnico, cambio de estado y entrega. Responsable del seguimiento con fecha y autor; posponer hasta una fecha con motivo y reanudar.
- Estados operativos del pendiente (Pendiente, En proceso, En espera de cliente, En espera de tercero, Pospuesto), separados del estado de la orden. Prioridades Crítica, Alta, Media y Baja con reglas de vencimiento y urgencia por tipo de tarea configurables por administración (valores iniciales: los criterios de siempre).

### Mejoras realizadas

- Notificaciones equivalentes (por ejemplo, las copias repetidas de Autorización registrada de una misma orden) se agrupan con su cantidad y se despliegan; alertas iguales forman un solo pendiente. Búsqueda por correo del cliente, carga progresiva de pendientes, actividad y solucionadas, y la sincronización no mueve la lectura.
- Alertas: Comprobar recuperación vuelve a evaluar la condición en el servidor; las incidencias de entrega de correo se reenvían a una dirección corregida o se marcan revisadas desde el panel.

### Errores corregidos

- Historial del centro: cada observación, recordatorio o gestión de alerta aparecía dos veces (registro y auditoría); ahora una sola. El foco ya no se pierde al sincronizar o desplegar notificaciones.

### Actualizaciones de seguridad

- Asignar un responsable solo es posible a quien ya tiene acceso a ese pendiente (no amplía permisos); el cambio de estado desde el panel rechaza pisar un cambio simultáneo; el registro de seguimiento es de solo anexado (no se edita ni se borra) y todo queda auditado. Nada de esto aprueba presupuestos ni resuelve un pendiente por sí solo.

## v1.5.288 — 2026-11-17 14:23 (UTC-05:00)

Centro de Control Operativo: gestionar y resolver pendientes con las acciones reales de cada módulo

### Nuevas funcionalidades

- Centro de Control Operativo: panel «Gestionar pendiente» que resuelve desde el centro con las acciones reales de cada módulo: estado, responsable, observación y entrega de órdenes; confirmar (con autorización del cliente), reprogramar, cancelar con motivo y contactar citas; decisión, recordatorio y cancelación de presupuestos; etapa, fecha e incidencias de repuestos; PQRS.
- Alertas del sistema: reconocer, silenciar temporalmente (nunca un fallo activo) y registrar la resolución; incidencias de ADI AutoCare en revisión o resueltas desde el panel. Pestaña «Actividad» con acciones, cambios de estado, gestión, lecturas y errores o reintentos de correo, con persona, fecha y hora, filtros y CSV.

### Mejoras realizadas

- Diseño Premium Compact 3.0: indicadores que filtran (críticos, urgentes, vencidos, requieren decisión, sin ver, silenciadas), prioridad «Crítico», orden por antigüedad y última actividad, acciones rápidas al pasar el cursor, observaciones internas y recordatorios por registro, filtros conservados en la sesión y textos en español e inglés.

### Actualizaciones de seguridad

- Cada acción se valida en el servidor con los permisos de su módulo, con confirmación en las sensibles, bloqueo contra el doble clic y auditoría. Nada de lo que añade el centro da por resuelto un pendiente: sale de la bandeja solo cuando su módulo lo cierra. La cancelación de una cita puede registrar su motivo.

## v1.5.287 — 2026-11-17 08:27 (UTC-05:00)

Centro de notificaciones y pendientes 2.0

### Nuevas funcionalidades

- Centro de notificaciones y pendientes 2.0: tarjetas con contadores reales (órdenes, citas por confirmar, presupuestos por aprobar, repuestos, mensajes, licencias por vencer y alertas del sistema), vista «Pendientes» con filtros por prioridad, estado, módulo, responsable, fecha y cliente, orden por urgencia, vencimiento o fecha, y acciones directas a cada registro.

### Mejoras realizadas

- Los pendientes se calculan desde su módulo de origen y desaparecen solo al resolverse allí; visto, oculto, estado y prioridad son independientes. Actualización en vivo cada 45 s con respuesta «sin cambios», reintento progresivo sin conexión y estados de carga, vacío y error.

### Errores corregidos

- Avisos de citas: se listan todas las solicitudes por confirmar (antes un límite de 8 mezclaba citas confirmadas y dejaba solicitudes fuera) y las confirmadas solo como novedad durante 48 h; «marcar como leído» y «ocultar» funcionan también más allá de los 40 primeros avisos.

## v1.5.286 — 2026-11-16 14:41 (UTC-05:00)

Citas y órdenes con cédula o RUC

### Mejoras realizadas

- Enlace de mantenimiento: si el cliente ya confirmó la fecha, lo indica y no repite la confirmación.

### Errores corregidos

- Citas y órdenes con cédula o RUC: la misma persona se reconoce con cualquiera de los dos documentos (RUC de persona natural = cédula + establecimiento). La cita se enlaza a su ficha sin crear clientes duplicados y el retiro con número de orden acepta el otro documento.
- Los 4 dígitos al confirmar una cita con RUC aceptan los de la cédula o los del RUC; un documento ya registrado no se vuelve a rechazar al agendar ni al recibir el equipo; no se puede registrar dos veces a la misma persona con su cédula y su RUC.

## v1.5.285 — 2026-11-13 21:38 (UTC-05:00)

Versiones reemplazadas en el enlace del presupuesto

### Mejoras realizadas

- Presupuestos: una versión decidida a la que siguió otra más reciente avisa cuál es la vigente. Pruebas de regresión: una aprobación nunca pasa a cancelada, el enlace antiguo no admite decisiones y el total de la orden no suma versiones.

### Errores corregidos

- Presupuestos: el enlace de una versión que el taller reemplazó por otra ya no dice «cancelado por el taller» ni muestra servicios pendientes; indica la versión vigente con su estado real (por ejemplo, aprobada con su total autorizado) y deja sus servicios «Sin efecto».

## v1.5.284 — 2026-11-13 20:47 (UTC-05:00)

Clima con Meteocons animados

### Mejoras realizadas

- Clima del encabezado con iconos Meteocons animados (variante fill, licencia MIT): sol, luna, nubes, llovizna, lluvia, tormenta, niebla, nieve y viento cambian solos según el código real de MET Norway para Otavalo, de día y de noche, en el mismo espacio de antes.
- Clima: actualización cada 10 minutos sin solicitudes repetidas, la animación continúa entre lecturas, versión quieta con movimiento reducido y, en tableta y móvil, el clima aparece al abrir el menú sin esperar.

## v1.5.283 — 2026-11-13 19:54 (UTC-05:00)

Reloj y clima estilo Apple Weather

### Mejoras realizadas

- Encabezado: reloj y clima con estilo Apple Weather en el mismo espacio de antes (305 × 56 px, sin cambiar la altura ni mover el logotipo, los menús o las notificaciones). Tarjetas de cristal azul oscuro, esfera analógica con la hora real de Ecuador y números que no se mueven.
- Clima: doce iconos con volumen suave (sol, luna, nubes, lluvia, llovizna, tormenta, niebla, nieve, viento y no disponible), animaciones sutiles que respetan el movimiento reducido y la descripción completa; mismos datos de MET Norway para Otavalo y mismo detalle al pulsar.

## v1.5.282 — 2026-11-12 21:37 (UTC-05:00)

Aprobación de presupuestos Premium compacta

### Mejoras realizadas

- Aprobación de presupuestos rediseñada (Premium compacto): tarjeta con número copiable, orden, equipo, fechas, estado y vigencia; servicios con descripción, datos técnicos, prioridad y foto del catálogo; tres opciones por servicio, aprobar o rechazar todo y resumen antes de confirmar. Adaptada a PC, tableta y móvil.
- Resumen económico del presupuesto: el total cotizado no cambia y el total seleccionado suma importes, bases e IVA calculados por el servidor para cada partida, sin recalcular impuestos. Vista e impresión A4, PDF y consulta por WhatsApp.

### Actualizaciones de seguridad

- Presupuestos: vencida la fecha de vigencia, el cliente ya no puede aprobar ni rechazar (lo bloquea el servidor) y puede pedir una versión actualizada. La foto de cada partida solo se entrega si pertenece a ese presupuesto y tras comprobar la identidad.

## v1.5.281 — 2026-11-11 18:20 (UTC-05:00)

Barra superior uniforme: «Asistencia» con la misma tipografía que el resto del menú

### Errores corregidos

- Barra superior: «Asistencia» aparecía más grande que los demás elementos del menú. Ahora usa la misma letra, tamaño, peso y altura (12 px en escritorio, 13 px en el menú de tableta y móvil), con la flecha alineada que gira al abrir y resaltado activo cuando la página abierta es una de sus opciones.

## v1.5.280 — 2026-11-11 14:31 (UTC-05:00)

Rediseño Premium Compacto del inicio de sesión

### Mejoras realizadas

- Inicio de sesión PREMIUM COMPACTO: tarjeta más baja que cabe entera en 1366×768, subtítulo en una línea, idioma en una fila, aviso legal desplegable (texto completo y © visibles), versión compacta con «Detalles» y los botones «Agendar cita» y «PQRS» dentro de la tarjeta, del mismo tamaño.

### Errores corregidos

- Inicio de sesión: «Agendar cita» y «PQRS» ya no quedan fuera de la pantalla; el fondo decorativo no ensancha la página en teléfonos; el logotipo original solo cambia de tamaño (sin halo). En inglés: «Book Appointment».

## v1.5.279 — 2026-11-11 14:02 (UTC-05:00)

Selector de sede de PQRS: nombre oficial PC-DOCTOR MATRIZ OTAVALO y tipografía uniforme

### Errores corregidos

- PQRS: la sede se muestra con su nombre oficial «PC-DOCTOR MATRIZ OTAVALO» (igual en español e inglés) y conserva su identificador interno; renombrar una sede no la duplica ni altera las PQRS registradas, y una sede con PQRS no se puede quitar.
- PQRS: el selector de sede usaba la lista nativa del navegador, con otra tipografía; ahora usa el menú desplegable de Órdenes Pro, con icono de establecimiento, estados de carga, foco y apertura, y la misma letra, tamaño y color que el resto de los campos. En inglés: «Branch or location».

## v1.5.278 — 2026-11-11 13:23 (UTC-05:00)

Módulo PQRS Premium Bilingüe: peticiones, quejas, reclamos y sugerencias con seguimiento

### Nuevas funcionalidades

- PQRS para clientes: página pública /pqrs (sin iniciar sesión, en español e inglés) para presentar peticiones, quejas, reclamos y sugerencias, con número único PQRS-AAAA-NNNN, adjuntos (fotografías o PDF de hasta 10 MB, comprobados por su contenido), relación con una orden solo si coincide la identificación del cliente y seguimiento privado donde el cliente ve el estado y puede responder.
- Apartado PQRS en Órdenes Pro: bandeja con indicadores de tiempos de respuesta, filtros por estado, tipo, sede, prioridad y fechas, asignación de responsable, prioridad, respuestas al cliente, notas internas, cierre con resolución y reapertura, adjuntos, historial, avisos por correo con reintento, exportación CSV e impresión A4. Administración ve todas; un técnico, solo las asignadas.

### Mejoras realizadas

- Inicio de sesión: botón «PQRS» junto a «Agendar cita», en la misma fila en escritorio y apilados en celulares. Avisos al cliente por correo en su idioma y por WhatsApp Business cuando el cliente lo autoriza y la integración está configurada; las PQRS nuevas o asignadas aparecen en el centro de notificaciones.

### Actualizaciones de seguridad

- PQRS: validación en el servidor, límites por conexión contra el abuso, enlace de seguimiento firmado, adjuntos guardados de forma privada y nunca ejecutados, permisos por rol en el servidor y conservación sin borrado del caso, su historial y sus adjuntos.

## v1.5.277 — 2026-11-11 08:20 (UTC-05:00)

Agenda de Citas bilingüe: todo el agendamiento en el idioma elegido (Español o English)

### Mejoras realizadas

- Agenda de Citas bilingüe: las cuatro etapas, ayudas, validaciones (las mismas reglas de cédula, RUC, pasaporte, teléfono y correo), servicios y equipos, disponibilidad, feriados, fecha y hora, resumen, confirmación y el pie con los horarios oficiales cambian al instante entre Español y English sin perder lo escrito. ?lang=en o ?lang=es abre la página en ese idioma.
- La cita guarda el idioma en que se reservó (las existentes quedan en español) y la ficha interna lo indica. Las condiciones del servicio siguen publicadas en español y la página lo avisa en inglés; la evidencia de aceptación no cambia.

### Errores corregidos

- Agenda de Citas: con English elegido, «Book an Appointment» abría el formulario completamente en español. La página no cargaba el sistema de idiomas; ahora usa el mismo idioma que el inicio y ADI, sin un segundo selector.
- Agenda de Citas a 320 px: el formulario y la esfera de ADI ya no se salen de la pantalla ni crean desplazamiento horizontal; «Tax ID (RUC)» cabe completo.

## v1.5.276 — 2026-11-11 07:23 (UTC-05:00)

ADI bilingüe: responde en el idioma elegido (Español o English) y cambia al instante

### Mejoras realizadas

- ADI bilingüe: encabezado, saludo, estados, accesos rápidos, consulta de reparación, reserva en el chat, avisos, errores, horas y accesibilidad cambian al instante entre Español y English, sin recargar; la elección se conserva y se sincroniza entre pestañas de acceso.
- Respuestas en inglés también sin IA disponible (horarios, agenda, licencias del catálogo, contacto) y voz en el idioma elegido (voz natural, transcripción y voz del navegador). Cambiar de idioma no borra ni reescribe la conversación: las respuestas nuevas llegan en el idioma recién elegido.

### Errores corregidos

- ADI respondía en español aunque se eligiera English: el chat no seguía el idioma de la interfaz, no enviaba el idioma con los mensajes y la IA tenía la instrucción fija de hablar español. Ahora el idioma viaja con cada mensaje, el servidor lo valida (solo es-EC o en-US) y redacta él mismo la instrucción de idioma.
- Chat de ADI: Escape devuelve el foco a la esfera también junto a la tarjeta de acceso, y a 320 px el estado y los botones del pie ya no quedan cortados.

## v1.5.275 — 2026-11-10 18:53 (UTC-05:00)

WhatsApp Business oficial para los avisos al cliente, con autorización, estados reales y reintentos controlados

### Mejoras realizadas

- Avisos al cliente por WhatsApp con la API oficial de Meta: cola propia con siete estados (pendiente, enviando, enviado, entregado, leído, fallido y omitido), autorización del cliente registrada, plantilla por evento o general, sin duplicados, reintentos automáticos solo ante errores temporales y botón «Reintentar envío» solo cuando procede.
- Eventos por WhatsApp: orden registrada, diagnóstico, presupuesto (pendiente, aprobado o rechazado), reparación iniciada y finalizada, equipo listo y entregado, recordatorios de entrega, repuestos (solicitado, enviado, recibido, cancelado y demás) y citas (registrada, confirmada, reprogramada y cancelada). El correo y Mail Pro no cambian.
- Configuración → Integraciones → WhatsApp Business (solo administración): estado de conexión, comprobación de credenciales, permisos, plantillas y webhook desde el servidor, eventos activables, envío de prueba a un número autorizado, historial de envíos y errores con su solución.

### Errores corregidos

- WhatsApp Business: causa real del aviso «no está configurado» identificada (el servidor no tiene las credenciales de Meta). Ya no se registran avisos «omitidos» por falta de configuración: el panel explica qué falta y cómo completarlo. Graph API pasa a la versión vigente v26.0 (la v21.0 se retira el 21/01/2027).

## v1.5.274 — 2026-11-10 09:10 (UTC-05:00)

Firma empresarial a color también en el ticket, con el blanco y negro optimizado como opción

### Mejoras realizadas

- Configuración → Firma electrónica: «Ticket a color» en la vista previa con la explicación de la impresora térmica, y opción «Color en el ticket» que conserva el blanco y negro optimizado para quien lo prefiera.

### Errores corregidos

- Ticket: la firma empresarial sale a color por defecto en el PDF del ticket, la vista previa, la descarga y el correo, y se envía a color a la impresora. La Epson térmica solo tiene tinta negra y la imprime en tonos de negro; el QR sigue nítido. El PNG original no se modifica.

## v1.5.273 — 2026-11-10 08:45 (UTC-05:00)

Inicio de sesión bilingüe en español e inglés con preferencia guardada en el navegador y en la cuenta

### Nuevas funcionalidades

- Inicio de sesión bilingüe: selector «Seleccione su idioma / Select your language» con Español (Ecuador) e English (EE. UU.), banderas, resaltado azul y verificación. Traduce al instante la pantalla de acceso, la recuperación y el restablecimiento de contraseña, la verificación en dos pasos, las validaciones y los mensajes del servidor.
- El idioma se guarda en el navegador y en la cuenta, y se sincroniza entre equipos. Se cambia desde el menú de cuenta o Configuración → Mi perfil. En inglés: navegación principal, menú de cuenta, versión y estabilidad del sistema. Los demás módulos siguen en español mientras se completa su traducción.

### Mejoras realizadas

- Base de traducción ampliable (catálogos es-EC y en-US). Los datos de clientes, códigos, números de serie y documentos emitidos nunca se traducen. Sin cambios en la autenticación, la recuperación de contraseña, «Recordar mi sesión», ADI ni la reserva de citas.

## v1.5.272 — 2026-11-10 07:29 (UTC-05:00)

Firma empresarial a color en documentos digitales y monocroma solo para el ticket térmico, con bloque de recepción compacto y aviso de legibilidad del QR

### Nuevas funcionalidades

- Ticket digital: la orden ofrece el ticket de recepción en PDF con la firma empresarial a color, para enviar o archivar. El ticket que se imprime en la Epson sigue en blanco y negro con una representación monocroma generada solo para la impresora.
- Configuración → Firma electrónica: aviso compacto «Firma visual empresarial» con detalle desplegable, vista previa con el original a color y «Formato de salida» (A4 a color, ticket digital a color, ticket térmico en blanco y negro). Avisa solo si el QR de la firma quedaría demasiado pequeño para leerse.

### Errores corregidos

- Firma empresarial a todo color en los PDF A4 (comprobante, hoja de servicio, presupuesto, proforma, garantía, recibo de pago): original con su transparencia y resolución, sin suavizado, para que el QR, el nombre y el sello verde se vean como en la imagen cargada. El PNG original no se convierte ni se modifica.
- Ticket: «Firma y constancia de recepción» más compacto, con líneas finas en dos columnas. La firma del cliente queda libre a la izquierda y la firma empresarial va sobre «Recibido por / PC-DOCTOR S.A.» (hasta 33 mm), sin partir el nombre ni superponerse. Opción «Debajo de las firmas, más grande».

## v1.5.271 — 2026-11-10 00:26 (UTC-05:00)

Condiciones con una numeración por cláusula y cortes de página profesionales, original firmado electrónicamente por versión y firma empresarial visual configurable por documento

### Nuevas funcionalidades

- Condiciones: original firmado electrónicamente por versión. Se guarda intacto, se verifica (integridad, firma RSA, firmante, certificado y sello de tiempo) y se comprueba que sea de esa versión exacta. Estado documental, «Verificar integridad» y descarga pública del original.
- Firma empresarial visual (Configuración → Firma electrónica): imagen original intacta con versiones y vista previa, activación por documento (ticket, comprobante, hoja de servicio, presupuesto, proforma, garantías, recibo), tamaño y posición, y ticket de 80 mm en blanco y negro.

### Errores corregidos

- Condiciones: cada cláusula lleva un solo número; los párrafos de continuación ya no se numeran como cláusulas nuevas («2. La orden documentará…»). En el PDF el título no queda solo al pie, no hay líneas sueltas y una cláusula extensa continúa en la página siguiente.
- Avisos al cliente: estado y «Detalles» alineados con el título en cada aviso; la fecha y el motivo usan todo el ancho.

### Actualizaciones de seguridad

- La firma visual lleva siempre la leyenda «No constituye firma electrónica de este documento» y ningún PDF con la imagen se presenta como firmado. Solo administración la carga o cambia, con auditoría; los originales firmados no se modifican nunca.

## v1.5.270 — 2026-11-09 21:59 (UTC-05:00)

Detalle de la orden Executive Compact 5.0: comunicaciones con estado de entrega real, seguimiento del cliente, autorizaciones y permanencia en un panel compacto de dos columnas

### Nuevas funcionalidades

- Comunicaciones: un solo historial (correo del sistema, buzón y WhatsApp) con filtros por canal, «Ver correo», historial completo y «Revisado por ADI». Estado real de cada correo: Registrado, Enviado al servidor, Entregado (con confirmación), Fallido o Rebotado con su motivo.

### Mejoras realizadas

- Detalle de la orden Executive Compact: comunicaciones, seguimiento del cliente, autorizaciones y permanencia pasan a un panel de dos columnas con módulos plegables y resumen visible. Se abren solos solo ante un problema verificable (correo fallido o permanencia vencida).
- Seguimiento del cliente con QR compacto ampliable y las acciones de siempre; autorizaciones técnica y digital en un módulo con resumen de su estado; permanencia con días, barra, PDF y plazo. Mismos permisos, enlaces y registros; móvil sin desbordes.

## v1.5.269 — 2026-11-09 21:14 (UTC-05:00)

Seguimiento logístico Premium 4.0: pasos compactos, tarjetas sin huecos, códigos copiables y avisos al cliente con estado real (animación del recorrido intacta)

### Mejoras realizadas

- Seguimiento de repuestos: «Pasos logísticos detallados» Premium Compact, con número, indicador de completado, actual o pendiente y fecha alineada. El resumen muestra los completados reales y el paso actual. La animación del recorrido no cambia.
- Seguimiento de repuestos: Envío, Proveedor y pedido, Transporte, Fechas y Taller se reparten las filas sin huecos ni tarjetas aisladas. Los códigos largos se ven completos y se copian con un botón. Las observaciones internas tienen borde ámbar y «Ver más».
- Avisos al cliente: tarjeta de ancho completo con resumen, canal, fecha y hora, estado real (un omitido nunca figura como enviado), motivo y detalles. Reintento de fallidos con confirmación y explicación cuando WhatsApp Business no está configurado.

## v1.5.268 — 2026-11-09 20:41 (UTC-05:00)

Limpieza segura del catálogo: eliminar productos inactivos sin historial, archivar los protegidos, selección múltiple y filtros por estado y tipo

### Nuevas funcionalidades

- Catálogo: «Eliminar» (Trash2) en productos inactivos. Antes de ejecutar, revisa presupuestos de órdenes, proformas y ventas, facturas, licencias, inventario (movimientos, compras, garantías) e historial de precios. Solo elimina lo que no tiene historial; lo demás se puede conservar archivado.
- Catálogo: selección múltiple con «Seleccionar todos los visibles» y «Eliminar seleccionados». Resumen previo de cuántos se eliminan, cuántos se conservan archivados y cuántos activos no se tocan; cada producto se revisa por separado.
- Catálogo: filtros por estado (Todos, Activos, Inactivos, Archivados) y tipo (Productos, Repuestos y componentes, Servicios, Licencias, Seguridad), combinables con la búsqueda. Por defecto, el catálogo operativo sin archivados; «Restaurar» y «Registro de limpieza».

### Mejoras realizadas

- Catálogo Premium Compact: acciones en línea, logo junto al nombre, estados diferenciados (Activo, Inactivo, Archivado, «Con historial») y tarjetas compactas en tabletas y celulares, sin desbordes.

### Actualizaciones de seguridad

- Catálogo: eliminar o archivar solo lo hace administración (comprobado en el servidor) y con confirmación. Cada operación queda en un registro inmutable (producto, código, resultado, usuario y fecha) y en la auditoría. Facturas, ventas y movimientos de inventario no se modifican.

## v1.5.267 — 2026-11-09 19:52 (UTC-05:00)

Reingreso de equipos sin reabrir la orden anterior, ADI Smart Follow-Up 4.0 con saldo confirmado y ADI Premium Smart Bar 5.0 compacta

### Nuevas funcionalidades

- Reingreso de equipos: botón «Reingresar equipo» en la orden entregada, la ficha y la lista de equipos y el historial del cliente. Abre una orden nueva con el mismo equipo; la anterior no se reabre y conserva sus pagos, presupuesto, diagnóstico, documentos y fechas de ingreso y entrega.
- Orden de reingreso: aviso con la atención anterior del equipo, acceso a esa orden y al historial técnico, donde figuran ambas atenciones.
- ADI Smart Follow-Up 4.0: el mensaje de seguimiento incluye el saldo pendiente confirmado con el importe exacto (y los abonos), sin mencionar cobros si la orden está pagada, sin cargos o no verificable. Con transferencias por confirmar no se incluye por defecto.
- Mensaje de seguimiento: antes de enviar se comprueba el saldo; si cambió desde que se generó el texto, se pide actualizarlo. Envío con confirmación por la comunicación de la orden, que registra el resultado real. Opciones: pago, avances, fecha registrada y tono.

### Mejoras realizadas

- Ventana «Mensaje de seguimiento» Premium Compact: orden, estado técnico y de pago en el encabezado; información, comunicación y opciones a la izquierda y editor amplio a la derecha; revisión de contradicciones y datos faltantes; pie fijo; móvil sin desbordes.
- ADI Premium Smart Bar 5.0: «Adi — Asistencia inteligente» pasa a una barra de unos 56 px con contador y la recomendación principal; se despliega con las cinco herramientas y filas compactas con referencia, valor y detalle. Recuerda si la dejas abierta.
- Smart Bar: el rojo queda solo para lo crítico verificable (repuesto vencido o con incidencia, saldo que impide entregar un equipo listo). Novedades con un efecto breve sin abrir el panel; teclado (Enter y Escape) y movimiento reducido.

### Errores corregidos

- Reingreso: el mismo equipo (misma serie y datos) podía recibir un segundo ingreso con el primero aún abierto; ahora se bloquea, igual que al elegir «Equipo existente». Equipos y órdenes se buscan por teléfono en cualquier formato y por código EQ, y la ficha del equipo muestra su código.
- ADI: el aviso «omitió datos de tus anotaciones» tomaba cifras de las instrucciones internas (p. ej., «70»). Las notas internas ya no se usan en mensajes al cliente; se avisa cuántas quedaron fuera. «Cuando esté listo» ya no se toma como «está listo».

## v1.5.266 — 2026-11-09 15:06 (UTC-05:00)

Centro de notificaciones Premium Compact: categorías, tarjetas legibles, scroll interno, encabezado y pie fijos, teclado y móvil

### Mejoras realizadas

- Centro de notificaciones Premium Compact: ventana más amplia (radio de 14 px), encabezado y pie fijos, insignias «sin leer» y «en total», scroll interno delgado y avisos agrupados por categoría: Órdenes, Presupuestos, Pagos, Seguimientos, Citas, Licencias y Sistema.
- Notificaciones: cada aviso es una tarjeta legible con título y detalle en dos líneas (texto completo al pasar el cursor), hora, acento por prioridad y «Sin leer» visible sin depender del color. Muestra 3 por categoría con «Ver más»; teclado (Enter y Escape).

### Errores corregidos

- Notificaciones: textos cortados y tarjetas que se salían de la ventana. Antes solo se veían 3 categorías; ahora aparecen todas las que tienen novedades. En móvil la ventana queda dentro de la pantalla con botones apilados.

## v1.5.265 — 2026-11-09 14:39 (UTC-05:00)

ADI Premium 4.0: asistencia inteligente por orden con datos registrados, revisión de mensajes, recordatorio de pago real y nombres descriptivos de fotos y evidencias (migración 099)

### Nuevas funcionalidades

- ADI Premium 4.0: panel «Adi — Asistencia inteligente» en cada orden. Muestra recomendaciones con datos registrados, agrupadas por prioridad, cada una con su motivo verificable, la acción y un acceso a su sección. Botones: Generar mensaje, Revisar pendientes, Consultar pagos, Ver seguimiento y Preparar informe.
- ADI revisa los mensajes al cliente con los datos de la orden: avisa si el texto dice listo sin estarlo, si un importe no coincide, si dice que no hay saldo, si cita vencimientos inexistentes o repuestos o aduana sin registrar, y sugiere lo que falta.
- Recordatorio de pago con valores reales (total, abonado y saldo), sin vencimientos inventados y con aviso si ya hubo uno en 72 h. Se envía por Comunicación con la plantilla «pago»; ADI no registra pagos.

### Mejoras realizadas

- Nombres de fotos y evidencias: PCD-…_HP-240-G7_Recepcion_Frontal_01.jpg, con etapa del repuesto si aplica. ADI sugiere el nombre y se puede editar; nunca se repite ni admite el nombre del cliente, lleva la extensión real y el nombre original queda como dato.
- Recomendaciones informativas de ADI: se pueden descartar sin cambiar datos y vuelven solo si cambian sus datos (migración 099: dos columnas y una tabla nuevas, sin tocar datos existentes).

## v1.5.264 — 2026-11-09 10:13 (UTC-05:00)

Mail Pro Premium 3.1 (distribución a pantalla completa y etiquetas editables) y corrección del formulario de inspección (sin hueco vacío, categorías con contador y resumen en vivo)

### Nuevas funcionalidades

- Inspección física: resumen en vivo «Condiciones identificadas: N» con los nombres originales de cada condición marcada (informativo, no es un diagnóstico).
- Mail Pro: sección «Etiquetas» con icono, contador, «+», edición de nombre y color (conserva los mensajes asociados), eliminación con confirmación, contraer/expandir y lista con desplazamiento propio.

### Mejoras realizadas

- Inspección física: cada categoría muestra icono, nombre completo, contador y botón de expandir o contraer, con marca ámbar si hay daños. Lo marcado y lo abierto se conservan al navegar; 3, 2 o 1 columnas según el ancho; respeta el movimiento reducido.
- Mail Pro Premium 3.1: los tres paneles usan todo el ancho y alto sin desplazamiento horizontal; la cuenta no se recorta; la lista se desplaza sola y conserva su posición al volver de un mensaje; tableta con panel contraído y móvil por vistas.

### Errores corregidos

- Recepción: el formulario de inspección ya no deja opciones comprimidas arriba ni un hueco vacío bajo el pie. Las casillas ocultas agrandaban el diálogo y lo desplazaban; ahora solo se desplaza el contenido y «Anterior / Siguiente» queda siempre visible.
- Mail Pro: al poner una etiqueta, el foco vuelve al menú y Escape lo cierra aunque el foco haya salido; el diálogo de etiquetas usa su ancho completo y no recorta los nombres.

## v1.5.263 — 2026-11-09 09:05 (UTC-05:00)

Fotos por accesorio: la zona ofrece el cargador y cada accesorio recibido (sin migración)

### Mejoras realizadas

- Evidencia fotográfica: la zona de cada foto ofrece el cargador y cada accesorio recibido por su nombre (p. ej., «Mouse y receptor USB»), para fotografiar un accesorio concreto cuando hace falta.

## v1.5.262 — 2026-11-09 08:44 (UTC-05:00)

Command Center Premium 3.0, recepción técnica estructurada y evidencia fotográfica con historial (con migración 098)

### Nuevas funcionalidades

- Centro de Operaciones: Command Center Premium con seis tarjetas de estado (icono iluminado, contador real animado, indicador y flecha) que abren Órdenes con su filtro; el retraso solo se muestra con una fecha estimada registrada.
- Recepción técnica: inspección física por zonas según el tipo de equipo, con ubicación de cada daño y «Sin daños visibles» excluyente; control del cargador (estado, daños, marca, potencia, voltaje y serie) con nota automática si no se entrega.
- Evidencia fotográfica: categorías (recepción, diagnóstico, reparación, entrega), zona y observación por foto, nombres descriptivos (PCD-…_HP_240-G7_Pantalla_01.jpg), autor y fecha, y marcas de daños sobre una copia sin alterar el original.

### Mejoras realizadas

- Accesorios recibidos con cantidad, estado aparente y observación (incluidos los personalizados). Todo se compone en el texto del comprobante, que el técnico revisa y puede corregir antes de guardar.

### Errores corregidos

- Eliminar una foto de evidencia ya no la borra: queda en el historial con quién, cuándo y por qué (solo administración y con motivo).

## v1.5.261 — 2026-11-09 08:00 (UTC-05:00)

Repuestos: etapa opcional «En camino al punto de embarque» (sin migración)

### Mejoras realizadas

- Pedidos de repuestos internacionales: nueva etapa opcional «En camino al punto de embarque» para el tramo dentro del país de origen (p. ej., USPS hacia el casillero). Se puede usar o saltar; si se salta no figura ni cuenta en el avance.

## v1.5.260 — 2026-11-07 23:06 (UTC-05:00)

Mail Pro: sin responder, conversaciones, etiquetas, asunto propuesto y resumen con ADI (con migración 097)

### Nuevas funcionalidades

- Mail Pro: «Sin responder» con contador y días de espera, que reúne los correos de clientes de los últimos 30 días todavía sin respuesta (sin automáticos ni propios). Responder o «Marcar como respondido» los quita de la lista.
- Mail Pro: vista por conversaciones, que agrupa respuestas y reenvíos de un mismo asunto, con la lista de mensajes en el lector y acceso a cada uno.
- Mail Pro: etiquetas internas (Urgente, Cliente, Proveedor, Facturación y las que cree administración), que se ponen desde el lector y filtran la bandeja.
- ADI en Mail Pro: propone el asunto a partir del mensaje y resume una conversación (Resumen, Puntos clave, Pendiente) ocultando antes los datos personales. Todo editable; nada se envía ni se guarda.

## v1.5.259 — 2026-11-07 22:36 (UTC-05:00)

Avisos al cliente verdaderos y sin repetir, y correcciones de seguridad y diseño en Mail Pro (sin migración)

### Mejoras realizadas

- Al cambiar a mano a un estado que avisa al cliente, el panel pregunta «Cambiar y avisar», «Cambiar sin avisar» o «Cancelar» (también en Gestión técnica). Cada omisión queda en la auditoría con su motivo.
- Mail Pro: no se adjuntan ni envían archivos ejecutables o de guion; los recibidos se marcan «Riesgo» y piden confirmación antes de descargarse. Los nombres largos de adjuntos conservan su extensión.

### Errores corregidos

- Avisos automáticos de estado: no se envía «presupuesto pendiente» si no hay un presupuesto realmente pendiente o el cliente lo recibió hace menos de 72 h, ni «esperando repuesto» sin pedido activo; como máximo un aviso cada 10 minutos por orden.
- Mail Pro: en el teléfono los campos CC y CCO ocupan todo el ancho y desaparece el botón vacío junto a «Orden» del redactor.

## v1.5.258 — 2026-11-07 21:41 (UTC-05:00)

Fechas sin doble punto al final de las frases (sin migración)

### Errores corregidos

- Las fechas al final de una frase ya no muestran doble punto («09:21 p. m..»): Centro de Entrega (consulta IMAP), importación de clientes, borrador de seguimiento, verificación del enlace del presupuesto y vencimiento de autorizaciones.

## v1.5.257 — 2026-11-07 20:32 (UTC-05:00)

Estados de reparación detallados: once estados, cambios automáticos por eventos reales, auditoría, avisos y vista pública clara (con migración 096)

### Nuevas funcionalidades

- Seguimiento de reparaciones con 11 estados: se suman Diagnóstico en proceso, Esperando repuesto y Pruebas técnicas y control de calidad; cada estado tiene icono, color y tipo (etapa, espera, incidencia o cierre). Las órdenes y el historial anteriores se conservan.
- Cambios de estado automáticos solo por eventos reales: diagnóstico, envío y aprobación del presupuesto (sin marcar la reparación como iniciada), pedido, recepción e instalación de repuestos, y fin de trabajos con paso a pruebas. Al recibir un repuesto se avisa al técnico.

### Mejoras realizadas

- Selector de estados con buscador, grupos, teclado y Escape, que no tapa ni estira la ventana. Tarjeta de estado con responsable, prioridad, fecha confirmada, última actualización, línea de tiempo y auditoría de cada cambio con sus avisos.
- El seguimiento público muestra el estado actual con una explicación clara, la última actualización, la fecha estimada solo si está confirmada y el historial, sin datos internos. ADI redacta mensajes para WhatsApp o correo, editables y sin envío automático.
- Avisos al cliente solo en cambios relevantes (presupuesto, respuesta, repuesto, revisión recurrente y listo), uno por canal y sin repetir en 72 h, con su resultado real en la auditoría. Administración puede desactivarlos.

## v1.5.256 — 2026-11-07 18:26 (UTC-05:00)

ADI como asistente técnica: informes por tipo con contexto depurado, revisión de calidad y alertas de atención (sin migración)

### Nuevas funcionalidades

- ADI: informe técnico completo con 11 tipos (diagnóstico, mantenimiento, electrónica, BIOS/UEFI, almacenamiento, memoria, refrigeración, impresora, presupuesto, entrega y garantía), secciones propias y cabecera real de la orden agregada por el servidor.
- Alertas de ADI para administración: presupuesto desfasado, aprobación sin presupuesto, presupuesto sin diagnóstico, equipo listo sin retiro, falla recurrente y repuesto atrasado, cada una con su acción sugerida (solo lectura).

### Mejoras realizadas

- ADI: herramientas agrupadas en 4 modos con la recomendada preseleccionada; contexto técnico de la orden sin datos del cliente, serie ni precios; quita repeticiones y avisa trabajos o especificaciones no registrados y datos faltantes.

## v1.5.255 — 2026-11-07 17:46 (UTC-05:00)

Barra única de avisos compacta e interactiva en el seguimiento

### Nuevas funcionalidades

- Avisos interactivos: el presupuesto abre el presupuesto real de la orden y cada repuesto su seguimiento; varios repuestos se agrupan con acceso individual; el pedido cancelado se muestra aparte, en rojo.

### Mejoras realizadas

- Seguimiento: las tarjetas de aviso se reemplazan por una barra única de 34–36 px («Avisos (N) | Presupuesto… | Repuesto…») con colores por estado real; en el teléfono, «Avisos (N)» abre un panel compacto. Sin avisos, no ocupa espacio.

## v1.5.254 — 2026-11-07 16:37 (UTC-05:00)

Seguimiento con resumen y avisos de acabado profesional

### Mejoras realizadas

- Seguimiento de reparación con acabado profesional: bajo la barra, la etapa actual (icono, nombre y estado), la siguiente etapa y el avance «X de 6»; los avisos (falla recurrente, presupuesto, respuesta o repuesto) en tarjeta con icono, título, explicación y etiqueta. En el panel y en el cliente.

## v1.5.253 — 2026-11-07 16:02 (UTC-05:00)

Comprobación de actualizaciones funcionando de nuevo (registro de versiones de más de 256 KB)

### Errores corregidos

- Estado de actualizaciones: dejaba de comprobar («Error de comprobación») porque el registro publicado de versiones superó los 256 KB que se leían; ahora se leen hasta 2 MB y una prueba avisa con tiempo si el registro se acerca al límite.

## v1.5.252 — 2026-11-07 15:33 (UTC-05:00)

Seguimiento de reparación en 6 etapas con iconos, misma fuente en panel, cliente y A4, y actualización automática

### Nuevas funcionalidades

- Seguimiento de reparación en 6 etapas con iconos (Recepción, Diagnóstico, Reparación, Pruebas técnicas, Listo para retirar, Entregado), fecha y hora reales, colores por estado y animaciones suaves; la misma fuente en el panel, el seguimiento del cliente y la hoja A4.
- Actualización automática: el seguimiento del cliente y el detalle de la orden se actualizan solos cuando el técnico registra un cambio (consulta liviana cada 30 s de una huella sin datos), sin recargar a mano.

### Mejoras realizadas

- Estados especiales en ámbar: presupuesto pendiente (sin marcar la reparación completa), esperando respuesta, esperando repuesto y revisión por falla recurrente (vuelve a Diagnóstico y conserva el historial). Nunca avanza por tiempo.

## v1.5.251 — 2026-11-07 15:17 (UTC-05:00)

Teléfono / WhatsApp internacional con selector de país, validación por país y formato E.164

### Nuevas funcionalidades

- Teléfono / WhatsApp internacional: selector de país con bandera, prefijo y búsqueda (Ecuador +593 por defecto) en recepción, clientes, citas, facturación y proformas; validación con las reglas de cada país (libphonenumber) y guardado en formato E.164.

### Mejoras realizadas

- WhatsApp y búsqueda: enlaces con el número internacional normalizado, sin prefijo duplicado (los fijos no se usan); un teléfono escrito en formato antiguo o internacional encuentra al mismo cliente u orden.
- Números antiguos intactos: se interpretan al leerlos y se guardan en E.164 solo al editar la ficha; un texto no interpretable se conserva y se pide revisarlo.

## v1.5.250 — 2026-11-07 00:59 (UTC-05:00)

Vehículos 3D corporativos en el seguimiento logístico y título «Seguimiento de Reparación»

### Mejoras realizadas

- Seguimiento logístico: furgoneta y avión de carga rediseñados en 3D corporativo (blanco y plata con azul marino y rojo), con el logo original de PC-DOCTOR sin modificar en la carrocería y el fuselaje; mismos vehículos en el panel, el cliente y la hoja A4.
- Animaciones solo del tramo real: arranque y frenado suaves, ruedas que giran según la distancia, suspensión, confirmación al llegar; el avión recoge y despliega el tren de aterrizaje y vuela con nubes. Pausa fuera de pantalla y respeto a «reducir movimiento».
- Título del seguimiento del cliente: «Seguimiento de Reparación».

### Errores corregidos

- Mapa de ruta: posición exacta del vehículo sobre el trazo (antes se redondeaba a la muestra más cercana) y mayor distancia a los puntos de control para que los vehículos más grandes nunca tapen puntos ni textos.

## v1.5.249 — 2026-11-06 22:44 (UTC-05:00)

Repuestos con una sola fuente de etapas y avance, próxima etapa, fechas diferenciadas e hitos en la orden

### Nuevas funcionalidades

- Recepción, instalación y pruebas, fin del proceso y cancelación aprobada de cada repuesto quedan en el historial de la orden, con usuario y fecha, sin cambiar el estado de la orden.

### Mejoras realizadas

- Seguimiento de repuestos: próxima etapa destacada para el cliente y fechas diferenciadas (Real · Confirmada · Estimada); el panel indica el siguiente paso y la próxima etapa del cliente.

### Errores corregidos

- Repuestos: el panel, el seguimiento público y la hoja A4 muestran las mismas etapas y el mismo avance («2 de 8 · 25 %»); antes el cliente veía 8 etapas y el panel 14 con un porcentaje común que no cuadraba. El detalle de 14 pasos queda aparte en el panel.
- Repuestos: ninguna etapa superada sin su evento real se muestra como completada; queda «No registrada» y no suma al avance (antes solo el traslado).

## v1.5.248 — 2026-11-06 22:00 (UTC-05:00)

Seguimiento de reparación adaptable, logo más visible e impresión A4 profesional por secciones

### Nuevas funcionalidades

- Impresión A4 del seguimiento por secciones (cabecera, equipo, progreso, repuestos con trayectoria estática, avisos, historial, transporte e información técnica), con pie corporativo y «Página n de N» en cada hoja; botón «Imprimir seguimiento A4».

### Mejoras realizadas

- Seguimiento de reparación adaptable: la tarjeta aprovecha el ancho disponible (hasta 1360 px), sin desplazamiento horizontal de 320 a 1920 px, con textos de al menos 12 px, bordes unificados y mapa de ruta proporcionado.
- Logo original de PC-DOCTOR más visible (84 px en escritorio, 64 px en el teléfono) sin modificar el archivo: solo se omite su margen transparente y se conserva la proporción. Cabecera con marca, título, orden, estado y presupuesto.

### Actualizaciones de seguridad

- Versión interna del seguimiento A4 (cliente, serie, transporte, notas internas, historial y evidencias) solo para administración y técnicos; la versión pública se construye con el mismo modelo seguro del enlace y no incluye datos privados.

## v1.5.247 — 2026-11-06 20:48 (UTC-05:00)

Seguimiento de repuestos sin superposiciones, más compacto y coherente, y cancelación con plazo de 24 horas

### Nuevas funcionalidades

- Cancelación con plazo de 24 horas desde el registro del repuesto, comprobado en el servidor: botón «Solicitar cancelación» con tiempo restante que se bloquea solo con candado; ventana de confirmación; la cancelación excepcional de administración queda aparte, con justificación.

### Mejoras realizadas

- Seguimiento de repuestos más compacto: mapa hasta un 35 % más bajo, etapas en cuadrícula uniforme, etiquetas de estado iguales, datos internos marcados, acciones ordenadas y 8 etapas públicas en dos filas en anchos intermedios.
- Un solo cálculo de avance para el panel y el seguimiento público: mismas etapas completadas (solo con evento real), mismo porcentaje y misma última actualización.

### Errores corregidos

- Seguimiento de repuestos: el camión ya no se superpone al punto de despacho; cada vehículo va en su carril, se detiene antes de cada punto de control y nunca sale del recuadro, en cualquier resolución.

## v1.5.246 — 2026-11-06 20:07 (UTC-05:00)

Seguimiento de repuestos: ruta animada nacional e internacional, cancelaciones con revisión, reembolsos conciliados y avisos al cliente

### Nuevas funcionalidades

- Seguimiento de repuestos con ruta animada: nacional con camión e internacional con avión, aduana iluminada y camión para el tramo final; el vehículo sale solo del paso real registrado, recorre una vez el trecho al cargar y se detiene con una novedad. En teléfonos, lista vertical.
- Seguimiento público con etapas propias por tipo de envío (vuelo, aduana y traslado a Otavalo), sin país, transportista, guía ni proveedor, y estado de la cancelación sin importes.
- Cancelación de repuestos: el cliente la solicita desde su enlace (últimos 4 dígitos) o el personal en su nombre; la decide administración con reglas según la etapa (sin compra, comprado, en traslado; recibido va a devolución o garantía). Nunca se anula sola.
- Reembolsos de cancelaciones conciliados con devoluciones reales de la orden (pendiente, parcial, completado), sin tocar compras, inventario, facturas ni caja; bitácora que no se borra.
- Avisos automáticos al cliente por correo (y WhatsApp Business cuando esté configurado) solo en eventos relevantes, uno por evento, con estado real, reintento controlado e interruptor de administración.

### Mejoras realizadas

- Datos del envío internacional (transportista y guía nacionales, fechas de aduana registradas con el evento real) y evidencias asociadas a la etapa en que se registraron.

## v1.5.245 — 2026-11-04 22:37 (UTC-05:00)

Logistics Pro: envío nacional e internacional en pedidos de repuestos

### Nuevas funcionalidades

- Logistics Pro en pedidos de repuestos: tipo de envío nacional (10 etapas) o internacional (14), país de origen y fecha de despacho; ruta por fases con colores (pedido, transporte aéreo, aduana, distribución nacional, recepción e instalación).
- Avión SVG durante el tramo aéreo, estado aduanero y vehículo terrestre, siempre según los eventos registrados; incidencias logísticas: retraso, vuelo reprogramado, retención aduanera, documentación pendiente, cambio de transportista, problema de entrega, extraviado y devuelto.

### Mejoras realizadas

- El seguimiento público conserva sus 6 etapas, muestra el traslado una sola vez y no expone datos logísticos internos; los pedidos anteriores siguen con sus 8 etapas.

## v1.5.244 — 2026-11-04 22:18 (UTC-05:00)

Órdenes y Agenda: paneles compactos con cascada automática

### Mejoras realizadas

- Órdenes de Reparación y Agenda (vista Lista): paneles compactos de altura controlada con desplazamiento automático lento tipo cascada, interruptor «Movimiento automático» y Pausar/Reanudar; se detiene al pasar el cursor, enfocar, seleccionar o abrir un menú o ventana; apagado por defecto en pantallas táctiles y con movimiento reducido. Feriados: resumen compacto de los próximos 3.

## v1.5.243 — 2026-11-04 21:27 (UTC-05:00)

Panel interno de pedidos de repuestos Premium

### Nuevas funcionalidades

- Pedidos de repuestos (panel interno): línea de 8 etapas con colores progresivos solo en lo completado y vehículo SVG ligado al traslado real, igual que el seguimiento del cliente

### Mejoras realizadas

- Pedidos de repuestos (panel interno): diseño Premium con resumen de activos, en camino, con novedad, vencidos y recibidos, y estado actual destacado con etapas completadas y siguiente paso
- Pedidos de repuestos (panel interno): información en bloques con iconos (proveedor y pedido, transporte, fechas, taller, observaciones) y cronología con nombres de campo legibles

## v1.5.242 — 2026-11-04 20:48 (UTC-05:00)

Ajuste final responsivo del seguimiento público

### Mejoras realizadas

- Seguimiento público: diseño entre 10 y 15 % más compacto (márgenes, separaciones, tarjetas y códigos) sin cambiar su estilo ni sus funciones
- Seguimiento público: dos columnas solo cuando caben (según el ancho real de la tarjeta) y una columna en tabletas verticales y teléfonos
- Seguimiento público: miniaturas de fotos más pequeñas con columnas automáticas y vista ampliada que muestra la foto completa
- Seguimiento público: QR y código de barras reorganizados en fila, en dos niveles o apilados según el espacio, siempre legibles

## v1.5.241 — 2026-11-04 20:21 (UTC-05:00)

Seguimiento de repuestos animado «PC-DOCTOR Pro»

### Nuevas funcionalidades

- Seguimiento de repuestos: vehículo SVG animado que solo se mueve con un traslado real registrado, se detiene si hay novedad y llega con marca de confirmación al recibirse

### Mejoras realizadas

- Seguimiento de repuestos «PC-DOCTOR Pro»: seis etapas siempre visibles con colores progresivos de azul a verde solo en las etapas completadas y la etapa actual destacada
- Seguimiento de repuestos: bloque de estado actual (etapas completadas, última actualización y mensaje claro) y cronología con fecha, hora y descripción de cada cambio
- Seguimiento de repuestos: horizontal en computadora y vertical en el teléfono, sin superposiciones entre 320 y 1920 px, y sin animaciones con movimiento reducido

### Errores corregidos

- Seguimiento de repuestos: un traslado que no se registró ya no puede verse como completado (se muestra «No registrada»)

## v1.5.240 — 2026-11-04 19:45 (UTC-05:00)

Seguimiento público profesional de reparaciones y repuestos

### Mejoras realizadas

- Seguimiento público: tarjeta más amplia en escritorio con dos columnas (novedades y evidencias | repuestos), una columna en el teléfono, sin recortes ni desplazamiento horizontal entre 320 y 1920 px
- Seguimiento público: barra de avance por segmentos que solo colorea las etapas completadas (azul, turquesa, verde claro, verde intenso) y avisos de espera que no adelantan el avance
- Seguimiento público de repuestos: etapas públicas reales (el traslado solo si se registró), colores de azul a verde solo al completarse, historial y estado comprensible

### Errores corregidos

- Seguimiento público: las evidencias antiguas aparecían como «IMG»; ahora muestran la foto real, sin nombres de archivo, con visor que permite pasar de una foto a otra
- Seguimiento público: ver varias evidencias podía agotar el límite de consultas de la página; ahora tienen su propio contador

### Actualizaciones de seguridad

- Seguimiento público: el cliente nunca ve proveedores, mercados en línea, transportistas, guías ni pedidos; los mensajes que los mencionen se rechazan al guardar y se omiten al mostrar

## v1.5.239 — 2026-11-04 14:41 (UTC-05:00)

Límite de evidencias configurable desde la ventana de seguimiento

### Mejoras realizadas

- Seguimiento: administración cambia el límite de evidencias por seguimiento (1 a 10) desde «Agregar seguimiento», con validación en el navegador y en el servidor

## v1.5.238 — 2026-11-04 14:18 (UTC-05:00)

Seguimiento de pedidos de repuestos con línea de tiempo para el cliente

### Nuevas funcionalidades

- Pedidos de repuestos en cada orden: 8 etapas (solicitado, confirmado, preparación, en tránsito, recibido, instalación, finalizado, listo para entrega) con fecha, hora y responsable; solo se avanza a la siguiente y las correcciones son de administración con motivo
- Repuestos: situaciones de espera, retraso, incidencia de transporte y cancelación con colores, iconos y etiquetas; advertencia interna de pedido vencido; datos del proveedor, pedido, transporte y recepción con historial
- Enlace público: seguimiento de repuestos tipo mensajería (horizontal en computadora, vertical en teléfono) solo con la información y los mensajes autorizados
- Repuestos: mensajes por etapa editables con ADI, «Guardar y notificar» con revisión previa y evidencias por repuesto

### Mejoras realizadas

- Repuestos: una línea de compra se asocia a un solo pedido y cambiar de etapa no genera compras, facturas, cobros ni movimientos de inventario

## v1.5.237 — 2026-11-04 13:22 (UTC-05:00)

«Agregar seguimiento» profesional y evidencias de 10 MB

### Nuevas funcionalidades

- Seguimiento: evidencias de hasta 10 MB (JPG, PNG, WEBP y PDF) guardadas por partes sin reducir el original, con barra de progreso, reintentos, miniatura aparte y visor con zoom
- Seguimiento: mostrar u ocultar al cliente y retirar evidencias con motivo y registro; borrador del seguimiento; diagnóstico, observaciones, responsable y recordatorio de la próxima acción
- Enlace público: evidencias autorizadas con visor del original

### Mejoras realizadas

- Seguimiento: ventana «Agregar seguimiento» rediseñada con cabecera de orden, estado y técnico, secciones diferenciadas (general, interna, cliente, evidencias y próximas acciones), desplazamiento interno y acciones siempre visibles, adaptable a computadora, tableta y teléfono

### Errores corregidos

- Seguimiento: la vista detallada del historial se conserva al actualizar la ficha

### Actualizaciones de seguridad

- Seguimiento: tipo real del archivo y SHA-256 verificados en el servidor; el enlace público solo entrega evidencias visibles y no retiradas de su orden; ADI en modo interno para los campos del taller

## v1.5.236 — 2026-11-04 09:01 (UTC-05:00)

Inventario operativo limpio: series por casos y vistas separadas

### Nuevas funcionalidades

- Inventario: control de series por casos (en existencia, de baja o devuelta, vendida y nueva), reingreso de la misma unidad con su identidad y liberación de serie por administración
- Inventario: vistas separadas del catálogo (activo, sin existencias, dados de baja, archivado) y de las series, con recuentos

### Errores corregidos

- Inventario: el control de series mostraba por defecto las unidades antiguas dadas de baja y archivadas (AR-000002) como «Protegidas»; ahora la vista por defecto muestra solo lo que está en inventario
- Inventario: una serie ocupada por una unidad dada de baja bloqueaba un reingreso legítimo con un mensaje genérico, y una serie liberada se volvía a ingresar sin dejar vínculo con su historial

### Actualizaciones de seguridad

- Inventario: la base impide que una unidad en existencia no ocupe su serie (migración 091, solo disparadores)

## v1.5.235 — 2026-11-04 09:00 (UTC-05:00)

Factores DATAFAST con estado real y confirmación administrativa

### Nuevas funcionalidades

- Factores DATAFAST: estados confirmado, verificado sin confirmar, pendiente, sin configurar e inactivo, con recuentos, filtro por estado e historial por factor
- Factores DATAFAST: confirmación administrativa individual y por lotes con usuario, fecha y hora, y ventana de validación para completar o corregir un porcentaje sin borrar la versión anterior (migración 090, solo añade)

### Errores corregidos

- Factores DATAFAST: la pantalla mostraba siempre una leyenda fija de «Pendiente de confirmar» y «Sin configurar» aunque los 110 factores estaban vigentes; ahora cada factor muestra su estado real guardado

## v1.5.234 — 2026-11-03 21:48 (UTC-05:00)

Recargo por pago con tarjeta de crédito trasladado al cliente en todos los cobros, como partida con IVA (migración 089, solo añade; aplicada en producción con respaldo previo)

### Nuevas funcionalidades

- Recargo por pago con tarjeta de crédito (corriente o diferida) a cargo del cliente en todos los cobros: cotizaciones, venta directa, cobros de órdenes y ventas de licencias, como partida propia con IVA y tomado de la configuración del recargo comercial
- El recargo se muestra antes de confirmar el cobro y en la factura y el comprobante; se anula junto con su pago y nunca se duplica
- Ventas de licencias: tipo de tarjeta (crédito o débito) al registrar el pago con tarjeta; la de débito no lleva recargo

## v1.5.233 — 2026-11-03 18:33 (UTC-05:00)

DATAFAST según la tabla original: factor J a 36 meses (26,67 %) y combinaciones de Banco Diners

### Mejoras realizadas

- Tabla DATAFAST verificada celda por celda con el documento original: los 110 porcentajes coinciden.

### Errores corregidos

- DATAFAST: el factor del grupo J (Banco Guayaquil: American Express, Visa y Mastercard) a 36 meses queda en 26,67 % según la tabla original 6.2; antes figuraba como pendiente y ese plazo no se podía cobrar.
- DATAFAST: se añaden las 15 combinaciones de Banco Diners que la tabla incluye (Visa Titanium y Mastercard Titanium en Corporativa, Empresarial y PYMES; Discover, Visa Titanium y Mastercard en Minorista, Simple y Ampliado).

## v1.5.232 — 2026-11-03 17:49 (UTC-05:00)

Tarjetas y DATAFAST con diseño financiero profesional

### Mejoras realizadas

- Tarjetas y DATAFAST rediseñado: resumen con datos reales (grupos, bancos, combinaciones, plazos y factores pendientes), tabla de factores con encabezados y meses fijos, fila resaltada, filtros por grupo, plazo y banco y búsqueda de porcentaje.
- Grupos bancarios en tarjetas con logos de bancos, etiquetas por marca, búsqueda, despliegue de combinaciones y acceso directo a sus factores; simulador integrado con desglose completo.
- Recargo comercial con vista de lectura y botones Editar, Guardar cambios (con estado de carga) y Cancelar; sin cambiar factores, combinaciones ni cálculos.

## v1.5.231 — 2026-11-03 17:36 (UTC-05:00)

Repuestos del inventario registrados desde la orden técnica

### Nuevas funcionalidades

- Orden técnica: sección «Repuestos del inventario» para registrar desde la propia orden los repuestos usados, con lo ya usado y lo reservado; con serie, la unidad reservada viene marcada.

### Mejoras realizadas

- La salida «uso en orden» se registra sin escribir el código: una por producto y orden, consume la reserva de la orden, nunca deja existencias negativas y la factura de la orden no la descuenta otra vez. Solo administración.

## v1.5.230 — 2026-11-03 08:09 (UTC-05:00)

Reportes de cierre de caja A4 y ticket monocromo de 80 mm para la Epson, turno según la hora y factura de licencias con descuento

### Mejoras realizadas

- Reporte de cierre de caja A4 rediseñado: encabezado con logo original y datos fiscales, franja del turno, resumen ejecutivo (recaudación, movimiento de efectivo y saldo de caja), tablas de ingresos, egresos, transferencias y tarjetas, arqueo por denominaciones, controles de integridad y firmas; varias páginas cuando hace falta.
- Historial de caja: menú de acciones con Consultar (resumen, movimientos, arqueo y auditoría) y Documentos (PDF A4, ticket de 80 mm e impresión de cada uno).

### Errores corregidos

- Ticket de cierre de caja de 80 mm: ahora mide los 72 mm útiles de la Epson TM-m30II (antes 77,6 mm) y se imprime sin escalar, en monocromo, con montos alineados, arqueo, estado final, firmas y el QR completo (antes salía cortado).
- Reportes de caja: el RUC se toma de los Datos fiscales (salía vacío), la hora de generación es la de Ecuador (en el servidor salía 5 h adelantada) y las cuentas bancarias van enmascaradas.
- Abrir Caja propone el turno según la hora de Ecuador (antes quedaba siempre «Mañana», también de noche).
- Facturación: una venta de licencias con descuento por partida ya se puede facturar (se confundía con un descuento general).

## v1.5.229 — 2026-11-03 07:53 (UTC-05:00)

Ventas: imprimir comprobante de venta (80 mm y A4) y RIDE de la factura autorizada

### Nuevas funcionalidades

- Ventas: botón «Imprimir comprobante» en el historial, el detalle de la venta (directa, cotización y licencias) y el aviso de venta registrada, con vista previa, ticket de 80 mm o A4, copia del cliente, del establecimiento o ambas, e Imprimir, Descargar PDF y Cerrar.
- Comprobante de venta no tributario identificado como tal: logo original, datos fiscales, cliente, partidas con precio, descuento e IVA calculados como la factura, pagos con cuenta enmascarada y referencia, estado del pago, QR de consulta interna y agradecimiento; sin claves de licencias.

### Mejoras realizadas

- Con la factura electrónica autorizada, la ventana ofrece su RIDE; mientras tanto, el comprobante aclara que no sustituye a la factura.
- Ticket de 72 mm útiles para la Epson TM-m30II, logo monocromo y altura según el contenido; reimprimir no crea ventas, cobros ni movimientos.

## v1.5.228 — 2026-11-03 07:00 (UTC-05:00)

Citas: los botones Cerrar y Cancelar de «Autorización del cliente» vuelven a cerrar la ventana

### Errores corregidos

- Citas → Autorización del cliente: la X, Cancelar y Escape vuelven a cerrar la ventana. Cerrar o cancelar no registra ninguna aceptación ni cambia la cita, y al reabrir el formulario está limpio; solo mientras se envía la autorización no se puede cerrar.

## v1.5.227 — 2026-11-02 22:46 (UTC-05:00)

Caja → Historial y auditoría rediseñado y PDF de transferencias y depósitos corregido

### Nuevas funcionalidades

- Historial de caja: indicadores que siguen los filtros (registrados, correctos, con diferencias, entradas y salidas), filtros con Buscar y Limpiar, exportación CSV de los resultados y menú de tres puntos (detalle, PDF, comprobante térmico, movimientos y auditoría).

### Mejoras realizadas

- Caja → Historial y auditoría rediseñado: tabla legible con anchos reales y desplazamiento dentro de su marco (número de cierre y acciones fijos), importes a la derecha, estados con indicador (incluida la marca «Ajustada») y tarjetas por cierre en el teléfono.
- Detalle del cierre con el efectivo del cajón separado de los pagos electrónicos, entradas por concepto, arqueo, ajustes posteriores y auditoría de cada operación.

### Errores corregidos

- Las entradas del historial de caja ya no mezclan sin aviso efectivo y pagos electrónicos: un depósito (como en CJ-000002) se muestra como electrónico y no altera el efectivo esperado, que era correcto.
- El historial de caja usa las cifras guardadas en cada cierre: un cobro anulado después ya no cambia lo que se ve del cierre original.
- PDF de transferencias y depósitos y reportes del inventario: la línea final ya no tacha la segunda línea de una fila; encabezado en franja, filas alternas, importes a la derecha, método «Depósito» con tilde, fecha local y pie con el módulo correcto.

## v1.5.226 — 2026-11-02 21:57 (UTC-05:00)

Documentación al día: secciones publicadas con su versión y pendientes de Facturación revisados (sin cambios en la aplicación)

### Mejoras realizadas

- Documentación al día: 18 secciones que figuraban como «rama de pruebas» o «pendiente de aprobación» indican ahora la versión en que se publicaron.
- Pendientes de Facturación revisados contra el código: quedan la emisión real ante el SRI (requiere autorización administrativa), el ticket térmico de la factura y el consumo automático de repuestos en la orden.

## v1.5.225 — 2026-11-02 21:40 (UTC-05:00)

Seguimiento en cascada automática con orden por prioridad y Registrar pago con bancos, cuentas y comprobante

### Nuevas funcionalidades

- Seguimiento de Órdenes en cascada automática: avanza una orden cada ~5 s con transición suave y sin saltos; se detiene con el cursor, el foco, texto seleccionado, ventanas abiertas, la pestaña oculta o «reducir movimiento», y muestra si está en movimiento o en pausa.
- Seguimiento ordenado por prioridad por omisión: urgentes y prioridad alta, luego lo que espera aprobación o respuesta, en proceso, listo para entregar, recibido y entregado.

### Mejoras realizadas

- Registrar pago rediseñado: formas de pago con icono, banco con su logotipo, cuentas de ese banco con tipo, número y titular, comprobante bancario opcional (JPG, PNG o PDF hasta 5 MB) y ventana de una columna en el teléfono.
- Si no hay cuentas bancarias activas, Registrar pago lo explica y no permite una transferencia o depósito sin cuenta receptora; administración ve el acceso a Cuentas bancarias. Registradas las cinco cuentas de la empresa (sin verificar).
- La fila de filtros del Seguimiento tiene altura reservada: filtrar no mueve los paneles de abajo.

### Errores corregidos

- Un pago por transferencia reenviado (doble clic o reintento) ya no responde «Esa referencia ya está registrada»: se reconoce como el mismo pago («Este pago ya estaba registrado»).

## v1.5.224 — 2026-11-02 20:26 (UTC-05:00)

Autorizaciones según el tipo de equipo, comprobante corregido de PCD-20261102-0012 y Seguimiento de Órdenes compacto con Activas, Entregadas y Todas

### Nuevas funcionalidades

- Autorizaciones según el tipo de equipo: recepción, enlace del cliente, comprobante A4 y ticket muestran solo lo que aplica (computadoras, impresoras, mouse, teclado, monitor, consolas, HDD/SSD…); «No aplica» se distingue de autorizado, no autorizado y pendiente, y nunca cuenta como consentimiento.
- Excepción de datos para impresoras multifunción, consolas y routers con memoria; Configuración → Autorizaciones por equipo (solo administración) con categorías, apartados, tipos asignados e historial de cambios con motivo. Nuevos tipos: monitor, mouse, teclado, HDD y SSD.
- Comprobante corregido en la misma orden (revisión 2, con motivo, responsable y huellas): el original se conserva idéntico al enviado al cliente. Aplicado a PCD-20261102-0012 (impresora Epson L555).
- Seguimiento de Órdenes del Inicio: fases Activas (por omisión), Entregadas y Todas; contadores de activas, listas para entregar y entregadas hoy; alerta de entregadas con saldo pendiente.

### Mejoras realizadas

- Seguimiento con altura fija, desplazamiento interno y páginas de 25: ya no crece con las órdenes ni desplaza Centro de Seguimiento Técnico y Citas de Hoy; la sincronización conserva posición, fase y filtros, sin desplazamiento automático.
- Comprobante A4: autorizaciones en un bloque sin cortes, resumen de condiciones más compacto con la misma letra y sin títulos huérfanos al pie.

### Errores corregidos

- El indicador «por cobrar» de Caja ya no excluye las órdenes entregadas con saldo pendiente: entregado no es pagado.

## v1.5.223 — 2026-11-02 16:56 (UTC-05:00)

Varios presupuestos independientes por orden y Resumen de presupuestos con proformas vinculadas

### Nuevas funcionalidades

- Varios presupuestos independientes por orden: «Nuevo presupuesto independiente» convive con los demás (por ejemplo, P1 aprobado y pagado, P2 pendiente, P3 aprobado sin pagar) y el cliente aprueba cada uno por separado con el mismo enlace seguro; «Nueva versión» sigue corrigiendo solo su propio presupuesto.
- Resumen de presupuestos en la orden: presupuestos técnicos y proformas vinculadas (también las ya vinculadas) con número de orden, cliente, importe, fecha, aprobación y estado de pago, y botones Ver, Imprimir, Reenviar e Historial; se actualiza solo cuando el cliente decide.

### Mejoras realizadas

- El saldo y la factura de la orden suman lo aprobado de todos sus presupuestos una sola vez; el estado de pago de cada presupuesto se calcula con los pagos reales (aprobar no es pagar) y las proformas se cobran aparte.

### Errores corregidos

- Las proformas vinculadas ahora aparecen en el resumen del presupuesto de la orden y del equipo, con su aprobación, anticipos y saldo.

## v1.5.222 — 2026-11-02 16:09 (UTC-05:00)

Proformas vinculadas a órdenes de servicio (al crearlas o después), decisión del cliente en la orden y control de cobros duplicados

### Nuevas funcionalidades

- Proformas vinculadas a órdenes de servicio: al crearla se busca la orden por número, cliente, cédula o RUC y se muestran sus datos; también se crea directamente desde la orden. La relación se ve en la orden y en la proforma.
- Vincular proformas ya enviadas, aprobadas o facturadas a una orden sin crear otra proforma ni perder la aprobación, la firma, los importes, los anticipos ni el historial; con otro cliente se pide confirmación y motivo, y desvincular queda registrado.
- La aprobación, el rechazo o la aprobación parcial de una proforma vinculada queda en el historial de la orden con lo autorizado, fecha, hora y quién decidió, sin cambiar el estado técnico; aviso al personal y acceso al documento original.

### Mejoras realizadas

- Conceptos repetidos entre una proforma y el presupuesto técnico de su orden: aviso en ambos módulos y confirmación expresa al facturar para no cobrar dos veces; los saldos de la orden y de la proforma siguen separados.
- Listado de proformas con la orden vinculada y filtro por vinculación; el historial de la orden se actualiza al instante al vincular o crear una proforma desde ella.

## v1.5.221 — 2026-11-02 14:28 (UTC-05:00)

Centro de Ventas, pedidos comerciales, asignación de licencias sin cobro y salida de inventario en la venta directa

### Nuevas funcionalidades

- Nuevo Centro de Ventas en el menú principal (administración): panel con ventas del día y del mes, total facturado, ventas y cobros pendientes, productos más vendidos y últimas transacciones.
- Nueva venta de productos, servicios y licencias, desde cotización o desde una orden técnica sin duplicar conceptos; historial con filtros; cotizaciones, cobros y ventas de licencias; reportes por fechas, productos, clientes, usuarios y tipo con exportación CSV.
- Pedidos comerciales (PED-000001): solicitudes de clientes, pedido al proveedor, recepción y entrega, con historial; se cancelan con motivo y nunca se borran.

### Mejoras realizadas

- Licencias Pro: «Asignar o entregar licencia» reemplaza a «Vender o entregar» y entrega sin precio ni cobro; las ventas de licencias pasan al Centro de Ventas conservando todo el historial.

### Errores corregidos

- La venta directa ahora descuenta el inventario y registra el Kardex (cliente, precio, garantía y número de serie elegido) en la misma operación; sin existencias no factura, no descuenta dos veces y dos ventas simultáneas no toman la misma unidad. Descartar el borrador de la factura o emitir una nota de crédito devuelve lo vendido una sola vez.
- El menú principal ya no desborda la página entre 1200 y 1439 px.

## v1.5.220 — 2026-11-02 08:33 (UTC-05:00)

Ingreso de mercadería por proveedor con factura XML, corrección controlada de ingresos y series, y Centro de Proveedores

### Nuevas funcionalidades

- Nuevo ingreso de mercadería por proveedor con tres opciones: importar la factura electrónica XML del SRI (vista previa, relación de productos, creación de productos, duplicados detectados), adjuntar factura física, foto o PDF, o ingresar sin factura y adjuntarla después.
- Corrección de ingresos sin borrar nada: editar o descartar borradores, revertir una partida confirmada con un movimiento del Kardex, corregir su costo con auditoría, agregar lo que faltó, anular y volver a ingresar.
- Control de números de serie: editar, eliminar y volver a ingresar una unidad equivocada; duplicados rechazados y unidades vendidas, facturadas o en una orden protegidas, con quién, cuándo y el dato anterior.

### Mejoras realizadas

- Centro de Proveedores rediseñado: indicadores reales, búsqueda instantánea, filtros, orden, paginación, tabla compacta y tarjetas en celular; ficha con datos completos, compras, productos suministrados con historial de costos y documentos.
- Productos con último proveedor, fecha y costo de ingreso, margen y varios proveedores por producto; accesos directos en el Centro de Inventario.

### Errores corregidos

- Al recibir una compra ahora se guardan las series, el proveedor, el documento y el IVA en el Kardex; el mismo producto puede ir dos veces en una compra; una serie revertida queda libre para volver a ingresarla.

## v1.5.219 — 2026-10-30 22:35 (UTC-05:00)

Asistente técnico de redacción en el panel ADI, con los datos de la orden y controles contra datos inventados

### Nuevas funcionalidades

- Panel ADI: nueva herramienta «Generar mensaje profesional», que convierte las anotaciones del técnico en un mensaje para el cliente con los datos técnicos de la orden; saludo, orden, valores, cierre, enlace y firma los agrega el sistema. También «Ampliar explicación» y «Preparar para WhatsApp».

### Mejoras realizadas

- «Redacción técnica profesional», «Lenguaje profesional para clientes» y «Resumir mensaje» interpretan abreviaturas y errores con la terminología del taller, y distinguen falla confirmada, posible causa y recomendación.

### Errores corregidos

- El formulario «Agregar seguimiento» volvió a una sola columna (salía en cuatro con casillas gigantes) y en el panel ADI los botones ya no tapan el texto.

### Actualizaciones de seguridad

- A la IA no viajan el nombre ni el contacto del cliente, el número de orden, las notas internas, credenciales ni precios. Un importe inventado invalida el resultado; datos o afirmaciones sin respaldo se muestran como avisos. Nada se envía sin revisión del técnico.

## v1.5.218 — 2026-10-30 21:51 (UTC-05:00)

Rediseño global de los controles de selección, sin cambios de funcionamiento

### Nuevas funcionalidades

- Componentes reutilizables AppCheckbox, AppSwitch, AppRadioGroup, AppSelectionCard y AppTableSelection; la selección de licencias muestra un estado parcial cuando solo hay algunas elegidas.

### Mejoras realizadas

- Nuevo diseño único para casillas, radios e interruptores en todo el sistema y en las páginas públicas: bordes redondeados, azul al seleccionar, visto claro, estados deshabilitado, parcial y con enfoque, y zona táctil de 44 px en celulares. Los valores y el funcionamiento de los formularios no cambian.
- Las opciones de configuración usan interruptores (avisos, firma de correo, horarios, reglas de presupuesto, recargo activo); seleccionar registros sigue siendo con casillas y las opciones excluyentes con radios. Tarjetas seleccionables para opciones con descripción.

## v1.5.217 — 2026-10-30 16:49 (UTC-05:00)

Comunicación con el cliente sin el diálogo antiguo, con borradores guardados y correcciones al enlace público

### Nuevas funcionalidades

- Borrador de mensaje guardado en el servidor, por orden y usuario: se recupera al reabrir la ventana, se puede descartar y desaparece al registrar o enviar; no cuenta como comunicación (migración 082, tabla nueva).
- Plantillas de recepción del equipo, estado de la orden y recordatorio de pago en la ventana nueva; el recordatorio usa el saldo real de la orden, no el total del presupuesto.

### Errores corregidos

- Un mensaje corregido deja de mostrarse en el enlace público y de usarse en mensajes nuevos; una corrección solo de la nota interna ya no invalida lo comunicado al cliente.

### Actualizaciones de seguridad

- El antiguo diálogo «Mensaje por WhatsApp» copiaba los hallazgos internos al mensaje y no dejaba registro: se retira y sus accesos (orden y Entregas) abren «Comunicación con el cliente».

## v1.5.216 — 2026-10-30 09:07 (UTC-05:00)

Ventana profesional de comunicación con el cliente que recupera el seguimiento técnico registrado

### Nuevas funcionalidades

- Nueva ventana «Comunicación con el cliente»: dos columnas (información del seguimiento y preparación del mensaje), editor amplio que crece con el texto, vista previa de WhatsApp y de correo, canal, destinatario, asunto automático y pie fijo; una columna en celular.
- Recupera sola el último seguimiento comunicable de la orden (o uno o varios elegidos, o un mensaje manual) y lo incorpora al mensaje con recomendaciones y costo según reglas; nunca la nota interna. Los registros técnicos anteriores solo se usan si se eligen y confirman.
- Diez plantillas profesionales con número de orden, marca y modelo; varias novedades se resumen sin repetir frases; recomendación para el cliente en cada seguimiento; historial de comunicaciones con fuentes usadas, destinatario, resultado e identificador del proveedor.

### Errores corregidos

- Cambiar de plantilla ya no reemplaza un texto editado sin confirmar; «Copiar» solo se registra si la copia funcionó; la apertura de WhatsApp no la bloquea el navegador y registra el número usado; un reintento de correo exitoso ya no queda como fallido; el correo adjunta el presupuesto enviado.
- Las comunicaciones sin seguimiento ahora aparecen en el historial de la orden; un aviso de fallo de WhatsApp ya no deshace un «entregado» o «leído»; validación de celulares igual a la de la pantalla; plantilla aprobada de WhatsApp opcional para fuera de las 24 h (migración 081, solo agrega columnas).

## v1.5.215 — 2026-10-30 07:21 (UTC-05:00)

Centro profesional de seguimiento técnico y comunicación con el cliente en cada orden

### Nuevas funcionalidades

- Centro de seguimiento de la orden: nuevo formulario con 16 tipos de seguimiento, fecha y técnico automáticos, estado actual, prioridad, próxima acción y fecha, presupuesto relacionado y evidencias (fotos y PDF), separando lo interno del taller de lo visible para el cliente.
- Historial de la orden como línea de tiempo con filtros por categoría (estados, técnicos, autorizaciones, comunicación, incidencias y pagos), búsqueda, vista detallada, colores e iconos por tipo, y acciones de preparar mensaje y corregir.
- Preparar mensaje al cliente con plantillas y datos reales (cliente, orden, equipo, novedad autorizada, presupuesto y enlace de seguimiento); envío por correo (Mail Pro), por WhatsApp Business cuando esté configurado o apertura manual de WhatsApp.
- El enlace público de seguimiento muestra «Novedades del servicio» solo con los mensajes marcados como visibles; la nota interna nunca se publica ni se envía.

### Actualizaciones de seguridad

- Un mensaje copiado o abierto en WhatsApp queda como «preparado», nunca como enviado; entregado y leído solo con el aviso firmado de WhatsApp. Seguimientos, evidencias y mensajes son inmutables (las correcciones se registran aparte) y sin envíos duplicados.

## v1.5.214 — 2026-10-28 08:32 (UTC-05:00)

Proforma PDF con distribución dinámica, estados y anticipos correctos

### Mejoras realizadas

- Proforma PDF: totales con suma de partidas (IVA incluido), descuentos, base imponible e IVA separados; panel de anticipos confirmados, por verificar y saldo pendiente; condiciones más legibles con numeración alineada que continúan en otra página si hace falta.

### Errores corregidos

- Proforma PDF: la tarjeta del cliente crece con su contenido (nombres largos, direcciones de varias líneas, correos largos) y ningún dato sobresale; el encabezado no muestra etiquetas vacías y separa dirección, teléfono, correo y sitio web reales.
- Proforma PDF: estado dinámico con la factura vinculada cuando está convertida y una nota que evita la contradicción con las condiciones; teléfonos separados cuando vienen con separador (las cifras pegadas solo se dividen si es inequívoco, sin modificar el dato).

## v1.5.213 — 2026-10-28 08:01 (UTC-05:00)

Proformas y facturas en PDF con diseño premium de PC-DOCTOR

### Nuevas funcionalidades

- Proforma PDF premium: encabezado en tres zonas (logo original, datos comerciales en líneas cortas y bloque PROFORMA con número, emisión, vencimiento y estado), cliente en tarjeta a dos columnas, tabla con filas alternas, cantidades centradas e importes alineados, y márgenes de 16 mm.
- Proforma: información comercial junto al panel de totales con TOTAL GENERAL en franja azul, bloque de identificación con Code 128 y QR «Consultar proforma», condiciones numeradas legibles y pie «PROFORMA COMERCIAL — DOCUMENTO SIN VALIDEZ TRIBUTARIA».
- Factura (RIDE) premium con márgenes de 15 mm: emisor y bloque tributario alineados, dirección sin repetir cuando matriz y establecimiento coinciden, leyenda RIMPE destacada, clave de acceso con Code 128 legible, comprador en tarjeta, tabla moderna y VALOR TOTAL en franja azul.

### Mejoras realizadas

- RIDE: el precio unitario se muestra con la precisión exacta del XML (hasta 6 decimales); verificado que precios, IVA, total y clave de acceso del PDF coinciden con el XML en facturas de 1, 10, 20 y 40 partidas.

### Actualizaciones de seguridad

- La advertencia DOCUMENTO DE PRUEBA — SIN VALIDEZ TRIBUTARIA solo desaparece con la autorización real del SRI en producción; no se modifican XML, cálculos, secuenciales ni datos.

## v1.5.212 — 2026-10-28 00:35 (UTC-05:00)

Caja profesional (apertura con conteo, bloqueo de cobros con la caja cerrada, cierre con desglose y configuración) e integración con AZUR en pruebas

### Nuevas funcionalidades

- Abrir Caja rediseñada en tres columnas: información (caja, turno, cajero, fecha y hora, número de apertura), conteo por denominaciones en tarjetas con cantidad, botones − y + y subtotal, y resumen en tiempo real con el fondo inicial destacado; fondo de /tmp/claude-1000/-home-admin-red-Work-Ordenes-Pro-PC-DOCTOR/ef7cd55d-efcd-491b-bc6d-c552dbe4288c/scratchpad/version212.sh,00 por defecto.
- Apertura obligatoria: con la caja cerrada no se registran cobros, anticipos, vouchers ni pagos de licencias, ni se confirman ventas del inventario o facturas directas (validado en el servidor); las ventanas muestran el aviso con el botón Abrir Caja. Borradores y proformas siguen permitidos.
- Cerrar Caja: cuadre del efectivo (fondo + ventas en efectivo + entradas − egresos − devoluciones = esperado) y cobros del turno por medio (efectivo, transferencias, depósitos, tarjetas, DATAFAST) y por cuenta receptora.
- Configuración de caja: tarjetas por caja (estado, turno, cajero, última apertura y cierre), denominaciones en dos grupos con interruptores (activar todas, restablecer, guardar), fondo predeterminado, apertura obligatoria y diferencia aceptada sin revisión.
- Integración con AZUR (API REST v2) en ambiente de PRUEBAS: enviar la factura al SRI a través de AZUR (firma con el certificado verificado en AZUR), consultar el estado sin duplicar, guardar PDF y XML al autorizarse, correo solo a la dirección de prueba y anulación con confirmación tras solicitarla en SRI en línea.

### Mejoras realizadas

- Factura (RIDE) y proforma en PDF: se quita el nombre que se repetía junto al logo; el logo se ve más grande y los datos se reacomodan.

### Actualizaciones de seguridad

- AZUR: credenciales solo por variables de entorno (nunca en registros ni respuestas); se rechaza una credencial de producción y una clave de acceso de producción; cada operación queda registrada; un comprobante autorizado no se modifica (la anulación se registra aparte).
- La apertura obligatoria viene activada (administración puede desactivarla). No se desactiva una caja con turno abierto; los cambios de configuración y de denominaciones quedan auditados y no alteran los cierres anteriores.

## v1.5.211 — 2026-10-27 22:06 (UTC-05:00)

Proformas y facturas (RIDE) en PDF con la identidad de PC-DOCTOR y códigos de barras reales, e inventario limpio como nuevo

### Nuevas funcionalidades

- Proforma en PDF rediseñada (A4): logo original y nombre comercial PC-DOCTOR, contacto, número, emisión, vencimiento y estado; cliente; partidas con descripciones ajustadas; resumen con base imponible, IVA y TOTAL GENERAL destacado; forma de pago, vigencia, garantía, observaciones y condiciones.
- Proforma: código de barras Code 128 con su código único (verificado con escáner) y, en la copia interna, un QR que abre la proforma en Órdenes Pro con sesión iniciada. Pie: PROFORMA COMERCIAL — NO ES COMPROBANTE TRIBUTARIO.
- Factura (RIDE) rediseñada con la misma identidad: emisor con razón social, RUC, direcciones, contabilidad y leyenda RIMPE; bloque tributario con número, autorización, ambiente, emisión y clave de acceso con Code 128 legible; comprador, detalle, información adicional, formas de pago y resumen de impuestos.

### Mejoras realizadas

- PDF con encabezado de tabla repetido en cada página, filas que no se parten entre páginas, paginación y nombres automáticos (PC-DOCTOR_PROFORMA_PF-000001.pdf y PC-DOCTOR_FACTURA_001-001-000000001.pdf).
- Centro de Inventario como nuevo: el panel, el Kardex general y la revisión ya no muestran los productos archivados; su historial sigue disponible desde su ficha o con el filtro «Productos archivados: Incluir».

### Errores corregidos

- Factura directa: «Crear e imprimir» abría un RIDE inexistente (una factura en borrador no tiene RIDE); ahora es «Emitir e imprimir (pruebas)» y solo abre el RIDE si la emisión de prueba se realizó.

### Actualizaciones de seguridad

- La advertencia DOCUMENTO DE PRUEBA — SIN VALIDEZ TRIBUTARIA se mantiene en cada página mientras la factura no esté autorizada por el SRI; nunca se generan autorizaciones ficticias. La proforma no usa claves de acceso del SRI.

## v1.5.210 — 2026-10-27 20:49 (UTC-05:00)

Nueva factura directa y Cotización y proforma rediseñadas, y archivo controlado de productos físicos del inventario

### Nuevas funcionalidades

- Nueva factura directa rediseñada: ventana amplia con comprobante (tipo, número, establecimiento, punto de emisión, fecha, vendedor y estado tomados de la configuración) y cliente con búsqueda por nombre, cédula o RUC y registro sin salir de la factura.
- Factura directa: tabla de productos y servicios (código, cantidad, unidad, precio, descuento, IVA y subtotal) con búsqueda en inventario y catálogo y aviso de inventario insuficiente; formas de pago con pago mixto y cambio; observaciones y TOTAL A PAGAR destacado.
- Botones Guardar borrador, Crear factura, Crear e imprimir y Guardar y emitir (pruebas), con validaciones, confirmación antes de crear o descartar, atajos de teclado (F2, Ctrl+Enter, Ctrl+S) y protección contra facturas duplicadas por clics repetidos.
- Cotización y proforma con la misma ventana profesional: vigencia, forma de pago y financiamiento con tarjeta, cuenta para depósito y autorización de descuentos.
- Centro de Inventario › Configuración: Archivar productos físicos para volver a registrar la mercadería; deja las fichas inactivas y fuera del catálogo, libera nombre, SKU y código de barras, conserva Kardex, ventas, facturas y garantías, y nunca incluye licencias digitales.

### Mejoras realizadas

- Menú de Facturación: el grupo principal se llama Ventas, con Facturación y Cotización y proforma. La tarifa de IVA se toma siempre de la configuración tributaria; las partidas manuales conservan su código.

### Actualizaciones de seguridad

- La emisión sigue siendo solo de pruebas y nunca se simula una autorización del SRI. Archivar productos exige administración, motivo y la palabra ARCHIVAR, y queda registrado en un lote con los datos originales.

## v1.5.209 — 2026-10-27 18:47 (UTC-05:00)

Caja por sesiones con arqueo y cierre guiado, pagos y saldo profesionales, cuentas bancarias con verificación, vouchers, proformas con aprobación, notas de crédito (pruebas) e inventario con reinicialización controlada y Kardex corregido

### Nuevas funcionalidades

- Caja por sesiones: Abrir Caja con conteo por denominaciones USD, ingresos y egresos con trazabilidad, arqueo, cierre guiado en 6 pasos con diferencias (cuadrado, sobrante, faltante) y revisión administrativa, fondo para el siguiente turno, historial y auditoría, y reporte oficial en PDF A4 y térmico de 80 mm.
- Pagos y saldo de las órdenes: pago completo, abono o pago mixto con confirmación previa, débito, crédito, cheque, cuenta receptora elegida por banco, referencia y fecha; estados de pago, facturación y entrega por separado; la entrega con saldo solo con autorización administrativa y motivo.
- Cuentas bancarias con verificación, indicadores, registro de depósitos y transferencias con comprobante, confirmación, rechazo y conciliación, historial con filtros y exportación a Excel y PDF; vouchers de tarjeta con lote, referencia, aprobación y últimos 4 dígitos, y liquidación con comisión.
- Cotizaciones y proformas con financiamiento DATAFAST, enlace privado de aprobación con firma, versiones, anticipos y conversión a factura; factura directa, factura desde una venta del inventario y notas de crédito (en el ambiente de pruebas).

### Mejoras realizadas

- Inventario: reinicialización controlada y auditada, Kardex con saldo anterior y posterior, correcciones de costo y cambios de precio sin efecto en existencias, y ficha con código de barras único, existencia máxima, descripción y margen estimado.

### Errores corregidos

- Facturación: una orden se factura aunque tenga saldo (queda como venta a crédito); cobro y facturación son procesos separados.

## v1.5.208 — 2026-10-27 08:31 (UTC-05:00)

Facturación con Panel general y menú agrupado, y simulador de cuotas con tarjeta (DATAFAST 6.2) en modo de pruebas

### Nuevas funcionalidades

- Facturación con menú lateral agrupado (Facturación, Administración y Configuración), plegable en escritorio y desplegable en móvil, y Panel general con 7 indicadores, documentos de prueba separados de los reales, facturación mensual, documentos que requieren atención y actividad reciente.
- Simulador de cuotas con tarjeta: banco, marca, categoría y plazo con la tabla DATAFAST 6.2 guardada en la base; muestra precio + recargo comercial + intereses = total y el valor de cada letra, y compara los plazos. El diferido sin intereses usa 0 %.
- Tarjetas y DATAFAST: tabla de factores por grupo y plazo, bancos y categorías habilitados, y recargo comercial configurable (porcentaje, valor fijo, quién lo asume, métodos y vigencia) con historial de cambios.

### Mejoras realizadas

- Facturación: el acceso al Centro de Inventario reemplaza la pestaña de inventario duplicada; las funciones aún en desarrollo (proformas, notas de crédito, anticipos, firma electrónica e integración con el SRI) se identifican como tales y la Integración SRI muestra el estado real de cada etapa.

### Actualizaciones de seguridad

- Los factores bancarios y el recargo se aplican siempre en el servidor; solo administración cambia el recargo y cada cambio queda registrado. El factor de 36 meses de Banco Guayaquil queda pendiente de confirmar y no se puede usar.

## v1.5.207 — 2026-10-27 06:25 (UTC-05:00)

Centro de Inventario profesional (estados y alertas, ficha de producto con ventas autorizadas, Kardex con períodos y reportes) y políticas comerciales de la factura (modo de pruebas)

### Nuevas funcionalidades

- Facturación › Configuración › Políticas Comerciales: documento de políticas de venta, cambios, devoluciones y garantías con versiones, validación legal registrada, vista previa en PDF e historial; cada factura queda asociada a la versión vigente al emitirse.
- Documentos de la factura: RIDE en PDF con código de barras de la clave de acceso, políticas asociadas y certificado de garantías con las coberturas de PC-DOCTOR y del fabricante por separado, tomadas del Centro de Inventario.
- Envío de los documentos al cliente solo para facturas autorizadas por el SRI, una vez por factura, con reintentos controlados y registro de cada resultado; envío de prueba únicamente a la dirección autorizada y marcado como sin validez tributaria.
- Centro de Inventario con menú lateral agrupado (Resumen, Productos, Operaciones y Control), plegable en escritorio y desplegable en móvil, y panel ejecutivo con 8 indicadores, alertas por estado, actividad reciente y garantías por vencer.
- Estados de existencias agotado, crítico, en el mínimo y normal; alertas desactivables por producto y revisión de datos (costos pendientes, marcas posiblemente duplicadas, licencias sin marca y duraciones por revisar) sin cambiar nada.
- Ficha de producto con pestañas de resumen, unidades y series, ventas y precios, garantías y Kardex: precio mínimo y descuento autorizado, venta con autorización administrativa obligatoria para precios en 0, bajo el mínimo o con descuento mayor, y reservas con cliente y vencimiento.
- Kardex de Inventario con períodos (hoy, 7 y 30 días, este mes o personalizado), variación frente al período anterior, saldo por producto, filas expandibles, costo pendiente y 8 reportes en Excel, PDF (logo, filtros, totales y páginas) y CSV.
- Corrección de costo auditada: guarda el costo original, el nuevo, el motivo, el documento, el usuario y la fecha sin modificar el movimiento; el costo promedio se recalcula con la corrección.

### Mejoras realizadas

- Catálogo con orden por columnas, filtros, columnas configurables, paginación y filas expandibles; categorías en árbol compacto con menú contextual y buscador de marcas; licencias digitales en tabla con filtros y sin mostrar claves; registro en un asistente de 5 pasos que conserva el lector USB.

### Errores corregidos

- Inventario: el costo de entrada es obligatorio (antes un campo vacío se guardaba como version207.sh,00) y el inventario inicial figura como «Inventario inicial» en el Kardex.

## v1.5.206 — 2026-10-26 21:33 (UTC-05:00)

Centro de Inventario con Kardex, códigos por categoría, series y garantías, y Facturación rediseñada (modo de pruebas)

### Nuevas funcionalidades

- Centro de Inventario (solo administración): categorías, subcategorías y marcas administrables; ficha por modelo (SKU) y unidades con su serie original y un código interno por categoría (PCD-SSD-000001). Los prefijos y los códigos no se reutilizan.
- Inventario inicial y registro de mercadería con lector de códigos de barras USB: detecta series duplicadas, genera los códigos internos, admite unidades sin serie y productos a granel, e importa desde Excel o CSV con vista previa y validación.
- Kardex valorizado con costo promedio ponderado, reservas y traslados, filtros por fecha, categoría, marca, producto, serie, movimiento y responsable, y exportación a Excel, PDF y CSV.
- Salidas por venta, consumo en una orden técnica, devolución, ajuste o baja con una sola salida por documento: lo consumido en una orden no se vuelve a descontar al facturarla.
- Garantías de PC-DOCTOR y del fabricante por separado (en días, meses o años, desde la venta o la entrega), con panel de días restantes, vencimientos y su historial.
- Licencias digitales clasificadas por categoría, marca, familia y edición con las existencias reales del módulo Licencias; las licencias nuevas de productos clasificados reciben el código de su categoría (PCD-AV, PCD-M365).
- Etiquetas en PDF con el logo original, el nombre del producto, el código interno en código de barras y la serie original.

### Mejoras realizadas

- Facturación rediseñada: nombre «Facturación» con nuevo icono, aviso compacto de MODO DE PRUEBAS, pestañas con iconos y navegación por teclado, indicadores con datos reales, búsqueda, filtros y tabla de facturas, estados vacíos y ventanas compactas con campos obligatorios y errores junto a cada campo.

### Errores corregidos

- Facturación › Caja: abrir un cierre desde el historial ya no reemplaza el módulo por la caja suelta.

### Actualizaciones de seguridad

- El Centro de Inventario es solo de administración (comprobado en el servidor); las claves de las licencias siguen cifradas en su módulo y nunca se muestran ni se exportan desde el inventario.

## v1.5.205 — 2026-10-26 14:43 (UTC-05:00)

Agenda y Notificaciones estables ante cortes de la base en la nube, y Facturación Electrónica integrada en modo de pruebas

### Nuevas funcionalidades

- Facturación Electrónica en el menú principal (solo administración), en MODO DE PRUEBAS. Incluye facturas de prueba desde la orden pagada, con IVA exacto, consumidor final hasta USD 50,00, secuenciales, clave de acceso y XML del SRI. La emisión real está desactivada y no hay conexión con el SRI.
- Dentro de Facturación Electrónica, en modo de pruebas: caja diaria por usuario con depósitos y comprobantes; cuentas bancarias; inventario con entradas, salidas, alertas y costo promedio; compras y proveedores. Nada de esto modifica clientes, órdenes, presupuestos ni pagos existentes.

### Mejoras realizadas

- ADI AutoCare indica la causa concreta de los cortes de conexión con la base remota (por ejemplo, sin respuesta o conexión cerrada) y detecta las conexiones caducadas aunque el servidor haya estado en pausa.

### Errores corregidos

- Agenda y Notificaciones (INC-20261026-001 y 002): un corte o una espera de la conexión con la base en la nube ya no da error. Las lecturas se reintentan hasta tres veces, con una pausa breve, conexión nueva y un plazo por intento que no agota el límite del servidor.
- Si la base en la nube no responde tras los reintentos, la consulta responde «problema temporal» (503 con Retry-After) en lugar de un error interno. Los calendarios y la campana de avisos lo vuelven a intentar solos, sin perder datos.

### Actualizaciones de seguridad

- Modo de pruebas fijado en el servidor: los clientes no ven datos bancarios en la página ni en el PDF del presupuesto, los presupuestos reales no se modifican y la caja solo la usa administración hasta la activación real.

## v1.5.204 — 2026-10-21 22:11 (UTC-05:00)

Seguimiento de Órdenes Enterprise Pro: textos completos en todas las resoluciones, presupuesto vigente en el estado y búsqueda por teléfono.

### Mejoras realizadas

- Seguimiento de Órdenes: estado del presupuesto vigente en cada fila (y aviso «actualizar estado» si está aprobado y la orden sigue esperando, sin cambiarla sola), búsqueda también por teléfono, actualización inmediata al volver a la pestaña, hover y transiciones discretas.

### Errores corregidos

- Seguimiento de Órdenes: ya no se cortan nombres de clientes y técnicos, el equipo, el saldo, el estado ni el último movimiento en ninguna resolución o zoom (de 320 a 1920 px). El estado largo ya no se sale de su celda entre 1024 y 1280 px. El carrusel sigue desplazándose fila a fila.

## v1.5.203 — 2026-10-21 21:40 (UTC-05:00)

ADI para administración con datos reales de órdenes, estados, presupuestos, citas y licencias, y aviso de trabajos atrasados; clientes y personal diferenciados.

### Nuevas funcionalidades

- ADI para administración: aviso al abrir de trabajos atrasados (entregas vencidas, órdenes sin movimiento en 7 días, presupuestos vencidos sin respuesta), accesos rápidos, enlaces a cada orden y contexto de la conversación. El técnico ve la aclaración y el cliente no recibe datos internos.

### Errores corregidos

- ADI en el panel: con sesión de administración ya no responde como chat de clientes («no tengo acceso a las órdenes» y asesor humano). Consulta órdenes, estados, presupuestos, citas y licencias reales (solo lectura). Los «presupuestos pendientes» salen de los presupuestos reales, no del estado de la orden.

## v1.5.202 — 2026-10-21 20:47 (UTC-05:00)

Rediseño empresarial de «Autorizaciones del cliente» con línea de tiempo real, subtotal/IVA/total autorizados, evidencia y acciones operativas.

### Nuevas funcionalidades

- Autorizaciones del cliente: botones Ver historial, Reenviar notificación (confirmación al cliente con el comprobante, solo administración y con confirmación), Imprimir detalle, Consultar presupuesto e Ir a la orden; ejecución Pendiente, En proceso o Finalizado aparte de la aprobación.

### Mejoras realizadas

- Autorizaciones del cliente rediseñadas: cabecera con presupuesto, estado, fecha, partidas, total y quién registró; línea Enviado → En revisión → Aprobado → Procesando solo con hechos registrados; servicios y productos plegables; subtotal, IVA y total autorizados por línea; evidencia real (firma o personal).

## v1.5.201 — 2026-10-21 20:18 (UTC-05:00)

Aprobaciones de presupuestos sincronizadas con la orden: estados automáticos, paso a Procesando, actualización sin recargar y autorización confirmada.

### Mejoras realizadas

- Presupuestos: estados «Esperando aprobación» y «Revisión solicitada»; bloque «AUTORIZACIÓN CONFIRMADA» (verde, o naranja si es parcial) con presupuesto, partidas, total autorizado, fecha real y estado del proceso; botón «Pedir al cliente que apruebe» cuando solo consta la autorización de servicio.

### Errores corregidos

- Presupuestos y órdenes: al aprobar el cliente (total o parcial), la orden que esperaba su respuesta pasa a «Procesando» con registro en el historial, y la orden abierta se actualiza sola sin recargar (partidas autorizadas, estado y saldo). Un rechazo no mueve la orden; nunca se marca reparada ni entregada.

## v1.5.200 — 2026-10-21 19:50 (UTC-05:00)

Presupuestos y órdenes: aviso de que la autorización de servicio no aprueba un presupuesto pendiente y pruebas de sincronización de partidas aprobadas.

### Mejoras realizadas

- Pruebas de sincronización Presupuesto → Orden: aprobación total, parcial y rechazo; apertura doble del enlace, recarga del administrador y reenvío sin duplicados; importes, fecha de Ecuador y firma guardados en la base de datos.

### Errores corregidos

- Presupuestos y órdenes: la autorización de servicio firmada ya no se confunde con la aprobación de un presupuesto. El cliente ve, tras firmarla, que tiene un presupuesto pendiente que se aprueba desde su propio enlace; la orden explica por qué no hay partidas aprobadas e indica si el cliente abrió el enlace del presupuesto.

## v1.5.199 — 2026-10-21 18:43 (UTC-05:00)

Centro de Actualizaciones (ADI AutoCare): reintento por servicio, recuperación segura, historial exportable, versiones con migraciones y avisos clasificados.

### Mejoras realizadas

- Centro de Actualizaciones (ADI AutoCare): seis indicadores con datos reales (última verificación con usuario y duración, servicios operativos y afectados, incidencias por gravedad, recuperaciones y su resultado, versión instalada frente a la publicada y próxima comprobación); 15 servicios, con la IA de ADI y las copias de seguridad; estado «No disponible» y tiempo máximo por comprobación.
- AutoCare: botón «Reintentar» por servicio, que cierra la incidencia solo si la comprobación sale correcta y registra quién la hizo; causa probable y pasos sugeridos en cada tarjeta; recuperación segura (liberar un diagnóstico bloqueado y actualizar licencias vencidas sin vender) con confirmación, registro y verificación posterior.
- AutoCare: historial con identificador por evento y filtros por fecha, servicio, gravedad, versión y usuario; exportación CSV sin contraseñas, claves ni datos personales; versiones con compilación desplegada, migraciones aplicadas y pendientes, comparación y quién registró y autorizó cada versión (desde esta); avisos clasificados en críticos, advertencias, informativos y recuperados.

## v1.5.198 — 2026-10-21 13:58 (UTC-05:00)

ADI: indicador de presencia inteligente y todas las versiones de cada producto

### Mejoras realizadas

- ADI Smart Presence Indicator Pro: el punto de la esfera muestra el estado real de ADI (disponible, escuchando, preparando respuesta, hablando, asesor y sin conexión), late con el audio real, se anuncia de forma accesible y muestra una etiqueta al pasar el cursor.

### Errores corregidos

- ADI: al preguntar por un producto con varias versiones (por ejemplo, Microsoft 365) muestra todas con su precio y disponibilidad, incluidas las registradas en el catálogo general.

## v1.5.197 — 2026-10-21 09:34 (UTC-05:00)

ADI Customer Intelligence Pro: catálogo real, memoria de la conversación y reserva de citas en el chat

### Mejoras realizadas

- ADI Customer Intelligence Pro: ADI consulta el catálogo real (licencias y servicios con precio, disponibilidad, duración y dispositivos) sin acceder a costos ni credenciales, recuerda la conversación sin repetir el saludo y orienta ante fallas técnicas.
- ADI agenda citas dentro del chat: servicio, fecha y horas libres reales, datos del cliente, resumen y aceptación de condiciones; la cita se guarda con la agenda del sistema y muestra su código. Accesos rápidos y sugerencias según el tema.

### Errores corregidos

- ADI ya no responde que no se venden licencias: usa el catálogo vigente y, si no puede consultarlo, lo indica sin negar productos ni inventar precios.

## v1.5.196 — 2026-10-21 09:03 (UTC-05:00)

Enterprise License Catalog Pro: catálogo de licencias empresarial con tarjetas, tabla, filtros e indicadores

### Mejoras realizadas

- Enterprise License Catalog Pro: cabecera compacta con buscador y filtros por fabricante, categoría y disponibilidad; orden por nombre, precio o stock; tarjetas horizontales con logotipo, precio, duración, dispositivos, activación, inventario y estado (disponible, stock bajo, agotado, desactivado).
- Catálogo de licencias: nueva vista administrativa de tabla con columnas ordenables, que conserva búsqueda y filtros y recuerda la vista elegida; acciones reunidas en «Editar» y un menú con iconos (consultar, agregar y ajustar stock, historial, duplicar, desactivar).

### Errores corregidos

- Catálogo de licencias: las imágenes de los productos ya no se descargan de nuevo en cada visita, el inventario se actualiza sin parpadeos y los productos sin método de activación lo indican claramente.

## v1.5.195 — 2026-10-21 08:36 (UTC-05:00)

ADI con su diseño definitivo: esfera de filamentos de energía viva y reactiva

### Mejoras realizadas

- ADI con su diseño definitivo: esfera de filamentos de energía en rosado neón, magenta, violeta y azul eléctrico, con movimiento orgánico, respiración y reacción real a la escucha, al procesamiento y a la voz; alternativa ligera con la misma identidad cuando el equipo no admite gráficos 3D.

## v1.5.194 — 2026-10-21 08:05 (UTC-05:00)

Licencias profesionales: método de activación, archivo de licencia, protección de duplicados y catálogo renovado

### Mejoras realizadas

- Licencias: método de activación por producto (clave o serial, usuario y contraseña, mixta o archivo de licencia) con solo los campos necesarios, registro de varias licencias por filas y archivo de licencia cifrado que el cliente descarga desde su enlace privado.
- ADI Duplicate Protection Pro: detecta en el servidor seriales, cuentas, credenciales, códigos y archivos repetidos mientras se escribe, con avisos verde, ámbar o rojo, justificación registrada para coincidencias legítimas e informe «Revisar duplicados» del inventario.
- Catálogo de licencias renovado: tarjetas uniformes con logotipo grande, indicadores de disponibles, reservadas, vendidas y vencidas, precio destacado, detalles desplegables, menú de acciones, buscador, filtros y orden.

### Errores corregidos

- Licencias: un serial ya entregado no puede entregarse otra vez, y las vistas previas de imágenes antes de guardar (logotipos y catálogo) vuelven a mostrarse.

## v1.5.193 — 2026-10-21 02:24 (UTC-05:00)

Horarios y Disponibilidad renovado: estado en vivo, tabla compacta de 24 h, validación y cambios pendientes

### Mejoras realizadas

- Horarios y Disponibilidad: indicador en vivo Abierto/Cerrado con la próxima apertura, la hora de Ecuador y los cierres; tabla compacta Día | Estado | Apertura | Cierre con interruptores y horas de 24 h; tarjetas para agenda, atención virtual ADI 24 h y cierres; cambios pendientes con Descartar y Guardar.

### Errores corregidos

- Horarios: la apertura posterior al cierre se marca en la fila y no deja guardar, y un cambio sin guardar ya no se pierde por una recarga automática de versión.

## v1.5.192 — 2026-10-21 01:59 (UTC-05:00)

ADI Living Intelligence Pro: esfera que pulsa con la voz real, estados de voz visibles y reintento sin perder la conversación

### Mejoras realizadas

- ADI Living Intelligence Pro: la esfera 3D pulsa con la amplitud real de la voz natural, muestra partículas de profundidad en reposo y reacciona mientras el cliente escribe; el encabezado indica si ADI escucha, procesa o habla, y la voz hace pausas y pregunta con entonación natural.

### Errores corregidos

- Chat de ADI: un mensaje que no se pudo enviar ofrece «Reintentar» sin perder el texto, la esfera deja de dibujar cuando no está a la vista y los botones de horario que propone ADI aparecen seguidos, sin huecos.

## v1.5.191 — 2026-10-21 01:35 (UTC-05:00)

Estabilidad: ninguna llamada externa lenta deja transacciones abiertas en la base remota

### Errores corregidos

- Estabilidad: la identificación por número de serie con el fabricante, el correo de prueba de notificaciones y la verificación de seguridad del inicio de sesión ya no pueden fallar con «stream was idle for too long» cuando el servicio externo tarda.

## v1.5.190 — 2026-10-21 01:01 (UTC-05:00)

Voz de ADI estable en producción: audio natural permitido por la política de seguridad y sin errores de transacción inactiva

### Errores corregidos

- Voz de ADI en producción: la política de seguridad del servidor permite reproducir el audio de la voz natural (antes solo la versión local lo permitía y en producción se usaba la voz del navegador)
- Voz de ADI estable: la voz, la transcripción y la ADI administrativa ya no fallan con «stream was idle for too long» mientras OpenAI responde (INC-20261021-001); la conexión con la base se recupera sola si una transacción caduca.

## v1.5.189 — 2026-10-21 00:28 (UTC-05:00)

ADI con voz natural y conversación continua, y tareas programadas corregidas

### Mejoras realizadas

- ADI: voz femenina natural de OpenAI con pronunciación cuidada y conversación continua (escucha sola, detecta pausas, permite interrumpirla, cancela el eco, botones para silenciar y finalizar), con la voz del navegador como respaldo y un tope diario de consumo
- ADI: saludo visual configurable en las páginas públicas, respuestas más breves y naturales, precios solo del catálogo registrado y voz natural también en la asistente administrativa
- Centro de Configuración: nuevo apartado «Personalidad y Voz de ADI» con voz y muestra, estilo, velocidad, saludo, conversación continua, sensibilidad, pausa y tope diario con el consumo del día

### Errores corregidos

- Tareas programadas: ya no se saltan en silencio cuando coincide una verificación automática. Cada llamada deja constancia y el aviso «no se reciben» solo aparece tras 18 h sin llamadas

## v1.5.188 — 2026-10-20 22:00 (UTC-05:00)

Estado del sistema corregido y Tarjeta de Licencias Digitales Enterprise Pro

### Mejoras realizadas

- Estado del sistema: tarjetas con datos reales (acceso, seguridad según el último diagnóstico, usuarios, solicitudes) y Centro de Actualizaciones compacto con la versión y su estado
- Tarjeta de Licencias Digitales: una tarjeta por licencia con su identificador, método de activación y credenciales ocultas, barra de vigencia según las fechas reales, búsqueda y filtro, PDF público sin credenciales y documento privado solo con autorización registrada

### Errores corregidos

- Estado del sistema: corregido el icono gigante del Centro de Actualizaciones. Los iconos sin tamaño propio tienen ahora un tamaño por defecto (verificado en todos los módulos)

## v1.5.187 — 2026-10-20 21:10 (UTC-05:00)

Configuración de la agenda con pestañas y Centro de Configuración Enterprise Pro

### Mejoras realizadas

- Configuración de la agenda: ventana compacta con pestañas (Horarios, Servicios, Reglas y márgenes, Confirmación), pie fijo, copia del horario del lunes con confirmación, servicios con nombre completo y eliminación segura, y margen con ejemplo de duración + margen
- Centro de Configuración: menú lateral amplio con el apartado activo resaltado (plegable en tableta y desplegable en celular), Mi perfil con tarjeta, estado real y botón Restablecer, y ADI como barra compacta integrada en Correo y servicios

### Errores corregidos

- Configuración de la agenda: el guardado ya es todo o nada (un dato inválido no deja la configuración a medias) y los errores indican el día y el técnico

## v1.5.186 — 2026-10-20 20:27 (UTC-05:00)

Identificación de equipos por número de serie con botón y estado real por fabricante

### Mejoras realizadas

- Recepción: botón «Identificar equipo» junto al número de serie (sin aumentar la altura del formulario), guía del identificador por marca (Service Tag de Dell, SNID de Acer…) y aviso si el formato no coincide
- Identificación por fabricante: un servicio por marca con estado real. Dell queda listo para activarse con credenciales de TechDirect; HP y Lenovo pendientes de autorización; ASUS, Acer y MSI con consulta manual asistida, sin enviar la serie a nadie

## v1.5.185 — 2026-10-20 19:40 (UTC-05:00)

Inicio de sesión compacto y tarjeta de equipo renovada

### Mejoras realizadas

- Inicio de sesión más compacto en celular, tableta y PC: ancho adaptable (máx. 400 px), campos de 46 px, tipografía adaptativa, aviso de propiedad intelectual compacto y versión del sistema en una tarjeta pequeña; en 390 px entra completo con «Agendar cita» visible
- Tarjeta de equipo en Órdenes: el estado ya no se corta (pasa a otra línea si no cabe), nombre del equipo como título, línea de código y serie y «Actualizado» con iconos discretos, y «En esta página» como etiqueta

## v1.5.184 — 2026-10-20 14:52 (UTC-05:00)

Presupuestos estables, monitor de errores y Centro de Entrega con estados reales

### Mejoras realizadas

- Presupuestos: «Guardar y enviar» guarda y luego envía (Guardando…/Enviando…), valida partidas, vigencia y observaciones, bloquea envíos simultáneos, conserva lo guardado si falla el correo y ofrece «Reintentar envío»; aviso claro ante un fallo temporal de la base
- ADI AutoCare: cada error muestra módulo, endpoint, método, código HTTP, usuario, hora, archivo y línea, operación SQL y repeticiones, sin datos sensibles; niveles Información/Advertencia/Error/Crítico, reapertura automática de la misma incidencia y causa concreta en lugar de una recomendación genérica

### Errores corregidos

- Presupuestos: corregida la incidencia INC-20261020-003 (OperationalError al enviar). La conexión con la base remota se renueva tras quedar inactiva y el primer paso de cada transacción se reintenta con seguridad; el correo ya aceptado nunca se informa como error
- Centro de Entrega: ningún correo se queda en «Enviando»; «Estado desconocido» pasa a «Incidencia» con su causa exacta. «Enviado» significa aceptado por SMTP (entrega final no confirmada), con trazabilidad por etapas, reintento seguro solo en la conexión, contadores exactos y estado de IMAP

## v1.5.183 — 2026-10-20 13:58 (UTC-05:00)

Ventas y Entregas de licencias rediseñadas con tarjetas compactas

### Mejoras realizadas

- Licencias · Ventas: tarjetas compactas con número, cliente, fecha, total, pagado y etiquetas de pago y entrega (incluida «Entrega parcial»), detalle desplegable por producto con logotipo, acciones con iconos y búsqueda por número, cliente, cédula o producto combinable con los filtros
- Licencias · Entregas: reservas solo de presupuestos aprobados agrupadas por producto, historial con licencias agrupadas, códigos desplegables, tarjeta digital, enlace nuevo y registro completo de cada entrega, sin mostrar claves ni credenciales

## v1.5.182 — 2026-10-20 13:27 (UTC-05:00)

Aviso de propiedad intelectual en el inicio de sesión y corrección del panel de ADI

### Mejoras realizadas

- Inicio de sesión: aviso de software privado y propiedad intelectual de PC-DOCTOR S.A. bajo el botón, compacto y con los colores del sistema

### Errores corregidos

- El panel de ADI (asistente administrativa) no cargaba: el servidor cerraba la conexión por un módulo usado antes de importarse

## v1.5.181 — 2026-10-20 09:28 (UTC-05:00)

Servicios de formateo con Windows y de respaldo de información

### Nuevas funcionalidades

- Presupuestos: Formateo e Instalación Profesional de Windows ($15,00) y Servicio de Respaldo y Protección de Información Digital ($20,00), IVA incluido, con iconos propios en pantalla y PDF

## v1.5.180 — 2026-10-20 09:10 (UTC-05:00)

Rendimiento del ticket PDF y del cálculo de horarios de la agenda

### Optimización del rendimiento

- Ticket PDF: el logotipo ya no se decodifica en cada instancia del servidor (píxeles precalculados con huella del PNG); de ~3 s a milisegundos
- Agenda y reserva de citas: el cálculo de horarios hace ~100 consultas en lugar de ~460 por día, con los mismos resultados

## v1.5.179 — 2026-10-20 07:43 (UTC-05:00)

Corrección de ADI AutoCare y servicios de pasta térmica para portátiles

### Nuevas funcionalidades

- Presupuestos: Renovación de pasta térmica para portátiles sin GPU dedicada (0,00) y para portátiles Gamer con GPU dedicada (5,00), IVA incluido, con iconos propios en pantalla y PDF

### Mejoras realizadas

- ADI AutoCare: «Ver detalles» por servicio (tiempos con umbral real, últimos resultados, causa y acción; licencias afectadas, stock, duplicados y recomendaciones; estado del correo) y tiempos por paso en Órdenes y Agenda

### Errores corregidos

- ADI AutoCare: textos superpuestos en los servicios, indicador que contaba como correctos los no comprobados, correo «No comprobado» sin distinguir fallo real, prueba omitida o pendiente, y diagnóstico que fallaba si había una verificación automática en curso
- Selector del catálogo: el botón de limpiar la búsqueda se montaba sobre «Nuevo servicio o repuesto»

## v1.5.178 — 2026-10-20 07:08 (UTC-05:00)

ADI AutoCare Pro 2.0, ajuste de stock e inventario de licencias revisado

### Nuevas funcionalidades

- ADI AutoCare Pro 2.0: 13 servicios verificados individualmente (correcto, advertencia, error o no comprobado), diagnóstico con progreso real, incidencias con código, causa, acción recomendada y resolución registrada, historial técnico con filtros y avisos configurables
- Licencias: «Ajustar stock» eligiendo qué licencias se retiran del inventario (anuladas con motivo, sin borrar claves ni historial)

### Mejoras realizadas

- Licencias: revisar inconsistencias con corrección manual autorizada, búsqueda inmediata, vista por cliente sin columna repetida, barra de vigencia premium e iconos de acción por función

### Errores corregidos

- AutoCare mostraba siempre 0 cambios pendientes de publicar; el indicador de servicios decía «Todos correctos» con errores

## v1.5.177 — 2026-10-19 21:39 (UTC-05:00)

Consecutivo global de órdenes, rediseño de Clientes e inventario profesional de Licencias

### Mejoras realizadas

- Gestión de Clientes rediseñada: buscador instantáneo fijo, tabla con encabezados fijos, paginación arriba y abajo, filtros combinables y ficha lateral con licencias, pagos y documentos
- Licencias Pro: inventario por cliente, tabla y tarjetas compactas, barras de vigencia con porcentaje y días, menú de acciones por estado, exportación sin claves y detalle por secciones; selector de entrega compacto

### Errores corregidos

- Consecutivo de órdenes global PCD-AAAAMMDD-NNNN que no se reinicia por día; unificación de las órdenes existentes con su fecha original, tabla de equivalencias y códigos anteriores que siguen funcionando (QR, búsquedas y correos)
- Licencias: una licencia en inventario ya no puede registrarse con fecha de activación; los datos inconsistentes se señalan «En revisión» sin modificarlos

## v1.5.176 — 2026-10-19 20:31 (UTC-05:00)

Ventas de licencias independientes con carrito, pagos y entrega

### Nuevas funcionalidades

- Ventas de licencias independientes de las órdenes técnicas: número VLIC-AAAAMMDD-0001, carrito con varios productos, descuentos, reserva de claves, pagos completos o parciales con comprobante, entrega inmediata o posterior y comprobante sin claves

### Mejoras realizadas

- Pestaña «Ventas» en Licencias Pro con búsqueda, estados de pago y de entrega separados, historial de pagos, confirmación de pagos, cancelación y correo de entrega con instrucciones de activación

## v1.5.175 — 2026-10-19 19:58 (UTC-05:00)

Corrección de los botones de Vender o entregar licencia

### Errores corregidos

- Vender o entregar licencia: la X, Cancelar y Escape vuelven a cerrar la ventana; aviso de cambios sin guardar, confirmación antes de registrar la entrega, un solo envío y mensaje de éxito solo si el servidor confirma

## v1.5.174 — 2026-10-19 19:19 (UTC-05:00)

Inasistencias automáticas y reagendamiento por enlace privado

### Nuevas funcionalidades

- Inasistencias automáticas: las citas confirmadas sin llegada registrada pasan a «No asistió» tras la tolerancia configurada (desactivado por defecto)
- Reagendamiento por enlace privado: correo «Reagenda tu cita técnica» y página pública con días y horarios libres; la cita conserva código e historial y queda marcada como «Reagendada»

### Mejoras realizadas

- Agenda: estado del enlace, envío manual del enlace o de una rectificación y configuración de tolerancia, vigencia y límite de reagendamientos

## v1.5.173 — 2026-10-19 14:44 (UTC-05:00)

Rediseño de Licencias Pro y del Centro de notificaciones

### Mejoras realizadas

- Registrar nueva licencia y Vender o entregar licencia rediseñados por secciones, con resumen comercial, activación y pie fijo; Centro de notificaciones con contadores «sin leer · en total», filtros, ocultar avisos e historial

### Errores corregidos

- Licencias Pro: los formularios ya no tienen desplazamiento horizontal ni botones cortados (la ventana imponía un ancho mínimo mayor que su tamaño)

## v1.5.172 — 2026-10-19 14:04 (UTC-05:00)

Licencias Pro: vigencias, renovaciones, notificaciones y Mis licencias

### Nuevas funcionalidades

- Licencias Pro — Control de Vigencia y Renovaciones: registro de licencias nuevas con logo y comprobante, vigencia por activación, compra o fecha fija, activación, renovaciones con historial, entrega manual, devoluciones y Mis licencias en la ficha del cliente
- Notificaciones de renovación por correo con plantilla corporativa, configurables, con historial, reintentos y exclusión por cliente (desactivadas hasta activarlas)

## v1.5.171 — 2026-10-19 13:20 (UTC-05:00)

Consecutivo diario de órdenes PCD-AAAAMMDD-0001

### Errores corregidos

- Número de orden: vuelve el consecutivo diario PCD-AAAAMMDD-0001 (reinicia cada día en hora de Ecuador), sin duplicados ni saltos por intentos fallidos y con aviso controlado al llegar a 9999

## v1.5.170 — 2026-10-19 13:01 (UTC-05:00)

Corrección de equipos de confianza en producción

### Errores corregidos

- Equipos de confianza en producción: la cookie de confianza y el cierre de sesión en todos los dispositivos llegan correctamente al navegador

## v1.5.169 — 2026-10-19 12:37 (UTC-05:00)

Recordar mi sesión, equipos de confianza y cierre de sesión en todos los dispositivos

### Mejoras realizadas

- Recordar mi sesión: hasta 30 días aunque se cierre el navegador; dispositivos de confianza en Configuración y cierre de sesión en todos los dispositivos

### Actualizaciones de seguridad

- Confiar en este equipo durante 30 días tras la verificación en dos pasos, con tokens guardados solo como huella y revocación automática

## v1.5.168 — 2026-10-19 09:56 (UTC-05:00)

Corrección de estilos de la entrega de licencias

### Errores corregidos

- Página pública de entrega de licencias: su hoja de estilos se publica correctamente (el servidor omitía el archivo license.css)

## v1.5.167 — 2026-10-19 09:52 (UTC-05:00)

Inventario de Licencias Digitales y presupuestos con existencias

### Nuevas funcionalidades

- Inventario de Licencias Digitales: productos con logo, licencias individuales cifradas, registro por lote, reservas al aprobar, confirmación de pago y autorización de entrega separadas, entrega por enlace privado con identificación y código, historial

### Mejoras realizadas

- Presupuestos: botón «Agregar producto, servicio o repuesto» con existencias de licencias y alta rápida de servicios o repuestos

## v1.5.166 — 2026-10-19 09:02 (UTC-05:00)

Consecutivo OP-0001, autorización digital de citas y catálogo de servicios ampliado

### Nuevas funcionalidades

- Autorización digital de citas: aceptación expresa de las condiciones vigentes y últimos 4 dígitos de la cédula, con evidencia inmutable e identificador único
- Catálogo de servicios de la Agenda ampliado: categorías, buscador, 13 servicios nuevos, varios servicios por cita y tipo de licencia

### Mejoras realizadas

- Consecutivo permanente de órdenes OP-0001: no se reinicia por fecha, no reutiliza números y es seguro con registros simultáneos; las órdenes existentes conservan su número

### Errores corregidos

- La consulta pública de estado y la verificación de los 4 dígitos en citas antiguas reconocen correctamente los números y documentos

## v1.5.165 — 2026-10-19 08:08 (UTC-05:00)

Corrección del QR de la autenticación en dos pasos

### Mejoras realizadas

- Autenticación en dos pasos: botón «Generar nuevo código QR» que invalida la clave anterior, cuenta y emisor visibles y botones Cancelar y Continuar alineados

### Errores corregidos

- Autenticación en dos pasos: el código QR se mostraba recortado y no se podía escanear (SVG sin viewBox); ahora se ve completo y se comprueba su lectura

## v1.5.164 — 2026-10-14 14:05 (UTC-05:00)

Verificación en dos pasos reforzada y tarjetas de equipos rediseñadas

### Mejoras realizadas

- Seguridad de mi cuenta: asistente de activación en dos pasos (QR centrado, clave manual oculta con Copiar, campo de 6 dígitos que admite pegar), estados No configurado, Configuración pendiente y Protección activa, y descarga de los códigos de recuperación
- Tarjetas de equipos E01, E02…: cabecera sin superposición, estado compacto «Revisión recurrente» con el nombre completo accesible y selección discreta

### Errores corregidos

- Seguimiento de Órdenes: la etiqueta de revisiones recurrentes ya no corta «Atención en curso»

### Actualizaciones de seguridad

- Verificación en dos pasos: el secreto TOTP se guarda cifrado y autenticado con una clave maestra fuera de la base; se auditan los intentos fallidos

## v1.5.163 — 2026-10-14 13:40 (UTC-05:00)

Estados automáticos de presupuestos sincronizados con la orden

### Mejoras realizadas

- Presupuestos: estados automáticos «Esperando respuesta», «Aprobado», «Aprobado parcialmente» y «Rechazado» con colores e iconos, motivo del cliente y avisos inmediatos
- Al aprobar el cliente un presupuesto, la orden en «Aprobación de presupuesto» pasa sola a «Procesando»; nunca se cambian los estados de entrega

### Errores corregidos

- Un presupuesto cuyo correo no se pudo enviar ya no figura como enviado: se muestra «Enlace creado · correo no enviado»

## v1.5.162 — 2026-10-14 09:45 (UTC-05:00)

Estado «En revisión por falla recurrente» con trazabilidad completa

### Nuevas funcionalidades

- Nuevo estado «En revisión por falla recurrente» (ámbar oscuro): misma orden, motivo y técnico responsable obligatorios, número de revisiones, reingreso trazable de equipos ya entregados y aplicación solo al equipo afectado

## v1.5.161 — 2026-10-14 09:08 (UTC-05:00)

Libreta de direcciones y comunicados a clientes en Mail Pro; Servicio de Administración Remota en la agenda

### Nuevas funcionalidades

- Mail Pro: libreta de direcciones con los clientes del registro (búsqueda, selección individual o de todos, contador y destinatarios en Para, CC o CCO)
- Comunicados a clientes: plantillas con firma y logotipo, personalización con el nombre, vista previa, confirmación expresa, envío individual por lotes, control de duplicados, estados de entrega, historial y baja de comunicados
- Agenda: nuevo servicio «Servicio de Administración Remota»

### Errores corregidos

- Agenda: el selector muestra «Selecciona el Servicio»

## v1.5.160 — 2026-10-14 08:50 (UTC-05:00)

Ticket térmico definitivo: compacto, completo y con QR de condiciones

### Mejoras realizadas

- Ticket térmico: distribución definitiva y más compacta (número, recepción, cliente, equipo, falla, servicio, condiciones, QR y firma), condiciones de recepción en siete puntos breves y QR de las condiciones completas junto al de seguimiento

## v1.5.159 — 2026-10-14 08:35 (UTC-05:00)

ADI AutoCare Pro: monitoreo, diagnóstico y recuperación segura

### Nuevas funcionalidades

- ADI AutoCare Pro: panel en Sistema con estado general, servicios, incidencias activas, recuperaciones, versiones, historial técnico, «Ejecutar diagnóstico» y configuración de avisos

### Mejoras realizadas

- Estabilidad: 13 verificaciones de solo lectura (autenticación, clientes, tickets y presupuestos PDF, correo, agenda, ADI, errores de ejecución) con severidad y un reintento seguro ante fallos transitorios
- Registro de errores de ejecución clasificados por severidad, sin datos personales, con avisos administrativos

## v1.5.158 — 2026-10-14 08:24 (UTC-05:00)

Corrección urgente de la vista previa e impresión de tickets

### Errores corregidos

- Imprimir ticket: la vista previa volvía a quedar bloqueada en producción («ha rechazado la conexión»); ahora se muestra siempre, «Ticket listo» solo cuando el documento está visible y, si algo falla, aviso con «Reintentar»

## v1.5.157 — 2026-10-14 08:13 (UTC-05:00)

Ticket de recepción compacto y nombrado con el número de orden

### Mejoras realizadas

- Ticket de recepción: condiciones del servicio más breves, claras y compactas, en lista legible a 8 pt

### Errores corregidos

- El ticket se guarda y descarga como TICKET-<número de orden>.pdf, también desde el visor de la vista previa

## v1.5.156 — 2026-10-14 07:28 (UTC-05:00)

Monitor de estabilidad profesional y barra superior unificada

### Mejoras realizadas

- Monitor de estabilidad rediseñado: luz de estado, cuenta atrás real, barra del período y verificaciones completadas y pendientes
- Barra superior: versión y estabilidad en un único componente; atajo «/» o Ctrl+K para buscar órdenes, clientes y números de serie

### Errores corregidos

- Estabilidad: una versión con alguna prueba fallida en su última verificación ya no se declara estable

## v1.5.155 — 2026-10-14 07:04 (UTC-05:00)

Historial de estabilidad completo al cambiar de versión

### Errores corregidos

- Estabilidad: «Versiones anteriores» conserva también las versiones verificadas antes del resumen por versión

## v1.5.154 — 2026-10-14 07:00 (UTC-05:00)

Estabilidad de la versión automatizada con tareas programadas del servidor

### Mejoras realizadas

- Estabilidad de la versión automatizada desde el servidor: tres verificaciones programadas al día, historial por versión, tiempo restante, próxima verificación y paso automático a «Versión estable»

### Errores corregidos

- La estabilidad ya no depende de las visitas, no pierde el historial de versiones anteriores y un fallo crítico reinicia el seguimiento en lugar de bloquearlo

## v1.5.153 — 2026-10-14 06:43 (UTC-05:00)

Indicador de estabilidad de versiones con verificaciones automáticas de solo lectura

### Nuevas funcionalidades

- Indicador de estabilidad de versiones en el acceso y en la barra superior: No verificada, Verificando, En observación, Estable o Requiere atención, según verificaciones reales registradas

## v1.5.152 — 2026-10-14 06:27 (UTC-05:00)

Corrección de entregas revertidas por error: sin indicador «Entrega reabierta» y sin fecha de entrega residual

### Errores corregidos

- Entrega revertida por error: la previsión de mantenimiento anulada ya no aparece como «Entrega reabierta» y la orden deja de conservar la fecha de la entrega revertida

## v1.5.151 — 2026-10-13 22:24 (UTC-05:00)

PC-DOCTOR Mail Pro — Seguimiento inteligente de entregas. Se incorporó un centro de seguimiento de correos con estados de envío, entrega, demora y rebote, historial de eventos, alertas administrativas y herramientas para corregir destinatarios y reenviar mensajes.

### Nuevas funcionalidades

- PC-DOCTOR Mail Pro — Seguimiento inteligente de entregas: Centro de Entrega y Seguimiento con estados de envío, entrega, demora y rebote por destinatario, historial de eventos, alertas administrativas y corrección de destinatario con reenvío

### Mejoras realizadas

- Los rebotes y demoras que llegan al buzón se asocian al envío real; los envíos automáticos no se repiten a direcciones declaradas inválidas

## v1.5.150 — 2026-10-13 21:58 (UTC-05:00)

Firma corregida en los correos automáticos, Seguimiento de Órdenes ultracompacto, indicadores de citas modernizados y calendario de feriados en la Agenda

### Mejoras realizadas

- Seguimiento de Órdenes ultracompacto: encabezado en una línea, filas de 54 px, columnas de ancho fijo, acciones alineadas, menú de acciones en tableta y celular y tarjetas resumidas en celulares
- Órdenes con varios equipos en el seguimiento: identificador de la orden, etiqueta del equipo y estado general real (nunca completada con equipos en proceso)
- Modernización de indicadores de citas: píldoras uniformes con icono para todos los estados (Por confirmar, Reagendada, En atención, No asistió…)
- Calendario de Feriados y Atención en la Agenda con tarjetas compactas, estados de disponibilidad y lista ampliable

### Errores corregidos

- Firma corporativa en los correos automáticos: llega con las medidas de la vista previa, cabe completa en el mensaje y no se corta en celulares

## v1.5.149 — 2026-10-13 21:32 (UTC-05:00)

Restauración de firma corporativa original

### Mejoras realizadas

- Citas: una cita marcada «En atención» por error puede volver a agendada desde la agenda («Volver a cita agendada»), sin avisos al cliente y conservando su historial.

### Errores corregidos

- Restauración de firma corporativa original: se corrigió la visualización de la firma corporativa en la configuración y los correos electrónicos, restaurando el logotipo original de PC-DOCTOR y conservando su distribución y diseño institucional.

## v1.5.148 — 2026-10-13 21:17 (UTC-05:00)

Corrección de configuración de feriados y horarios especiales

### Errores corregidos

- Corrección de configuración de feriados y horarios especiales: se corrigió el funcionamiento de los controles Guardar y Quitar en la administración de feriados. Se mejoraron la persistencia de configuraciones, las validaciones de horarios, las confirmaciones y el diseño responsive.

## v1.5.147 — 2026-10-13 21:02 (UTC-05:00)

Firma original en los correos, lector de correo, feriados y atención, catálogo Premium Técnico y reactivación de citas

### Nuevas funcionalidades

- Citas: nueva acción «Reactivar cita» para devolver a la agenda una cita cerrada por error, con confirmación, comprobación del horario y sin avisos al cliente.

### Mejoras realizadas

- Lector de correo rediseñado: el mensaje se muestra con su formato original (tablas, imágenes y firmas) en un área aislada y segura, sin desbordes; encabezado y acciones fijos, opción Ampliar, Imprimir y menú de acciones en pantallas pequeñas.
- Mejora de calendario — Feriados y atención: se rediseñó la administración de feriados y días no laborables, corrigiendo problemas de visualización, alineación y distribución. Se optimizaron los controles de horarios especiales y la gestión de disponibilidad para citas.
- Catálogo Premium Técnico — Mejoras de productos y servicios: se renovó la interfaz de selección de productos y servicios mediante tarjetas profesionales, logotipos de marca, iconos técnicos y una distribución optimizada. Se mejoraron la búsqueda, los filtros, la visualización de precios, la adaptación móvil y la estabilidad general del catálogo.

### Errores corregidos

- Firma corporativa: el sistema ya no reconstruye la firma ni le añade una franja roja. Se puede cargar la firma original como imagen y se envía tal cual en todos los correos, desde un único punto para todos los módulos.

## v1.5.146 — 2026-10-13 20:08 (UTC-05:00)

Recibo de pago en PDF, reporte de saldos por cobrar, saldo en los listados y pasaporte en la reserva de citas

### Nuevas funcionalidades

- Recibo de pago en PDF para cada pago, abono o devolución, con el saldo al emitirlo; se puede abrir para imprimir o enviar al correo registrado del cliente.
- Reportes: nuevo panel «Saldos por cobrar», con el total pendiente, los equipos con saldo y lo cobrado y devuelto en el rango de fechas por forma de pago.

### Mejoras realizadas

- El listado de órdenes y Seguimiento muestran el saldo de cada equipo (debe, abonó, pagado o a favor) sin abrir la orden.
- Agendamiento de citas: se puede reservar con pasaporte, además de cédula o RUC.

## v1.5.145 — 2026-10-13 19:28 (UTC-05:00)

Seguimiento de Órdenes: botón Historial y contadores de tamaño estable

### Mejoras realizadas

- Mejora de interfaz — Seguimiento de Órdenes: se optimizó el diseño de los botones Historial y sus contadores numéricos, garantizando dimensiones uniformes, correcta alineación y estabilidad visual. También se mejoró la distribución de las acciones y la compatibilidad con diferentes tamaños de pantalla.

## v1.5.144 — 2026-10-13 18:58 (UTC-05:00)

Prueba de entrega real de correo al administrador

### Mejoras realizadas

- Configuración: nuevo botón «Enviar prueba a mi correo», que envía un correo de prueba al correo de la cuenta del administrador para comprobar la entrega real.

## v1.5.143 — 2026-10-13 18:48 (UTC-05:00)

Verificación en dos pasos opcional con aplicación de autenticación y códigos de recuperación

### Actualizaciones de seguridad

- Verificación en dos pasos opcional para el personal: código de una aplicación de autenticación al iniciar sesión, diez códigos de recuperación de un solo uso y retiro por administración si alguien pierde el teléfono.

## v1.5.142 — 2026-10-13 18:32 (UTC-05:00)

Tarjeta financiera con saldo real, pagos generales, devoluciones y protección contra pagos duplicados

### Nuevas funcionalidades

- Tarjeta financiera en el detalle de la orden: saldo real con estados automáticos (pendiente, pago parcial, sin saldo, sin cargos y saldo a favor), saldo por equipo y general de la orden, pagos generales con asignación a un equipo y devoluciones.

### Actualizaciones de seguridad

- Pagos: un doble clic o un reintento ya no registran el movimiento dos veces; los movimientos registrados no se editan ni se borran, y el saldo nunca se muestra en cero por un error de conexión.

## v1.5.141 — 2026-10-13 14:36 (UTC-05:00)

Ventana de ADI ordenada: accesos en cuadrícula, márgenes uniformes y controles alineados

### Errores corregidos

- Ventana de ADI: accesos rápidos en cuadrícula de dos columnas, botones uniformes, márgenes interiores iguales, campo de mensaje alineado con el micrófono y Enviar, y accesos inferiores en dos columnas; nada se sale de la ventana en móviles.
- Página de citas: la ventana de ADI recupera su estilo (la versión 1.5.140 le asignó por error una clase de otro componente).

## v1.5.140 — 2026-10-13 14:29 (UTC-05:00)

ADI revisa el nombre en la reserva de citas y nuevo encabezado ejecutivo del comprobante de recepción

### Nuevas funcionalidades

- ADI en el agendamiento público de citas: botón «ADI» junto a «Nombre y apellidos» que revisa mayúsculas, espacios, tildes y letras dudosas, y muestra una sugerencia que el cliente aplica o conserva; el nombre nunca cambia sin su confirmación.

### Mejoras realizadas

- Comprobante de recepción (ticket): encabezado ejecutivo sobre fondo blanco, sin franja negra, con título azul oscuro, copia en rosado («COPIA DEL CLIENTE» y «COPIA DEL ESTABLECIMIENTO») y filete fino.

## v1.5.139 — 2026-10-13 14:13 (UTC-05:00)

Selector de Cédula o RUC rediseñado y validación real por tipo de documento

### Mejoras realizadas

- Validación de cédula y RUC con las reglas de cada tipo y mensajes específicos (provincia, tercer dígito, dígito verificador, establecimiento); un RUC de sociedad o entidad pública cuyo dígito verificador no se puede comprobar se acepta con un aviso.

### Errores corregidos

- Selector de Cédula o RUC rediseñado y unificado en la reserva de citas, la ficha de cliente, la recepción y la cita del personal: botones alineados con el campo, contador junto a la etiqueta y pegado que conserva solo los dígitos.

## v1.5.138 — 2026-10-13 13:56 (UTC-05:00)

Equipos sin presupuestos: contador en cero y mensaje claro para crear el primero

### Mejoras realizadas

- Presupuestos: un equipo sin presupuestos muestra «0 presupuestos» y el mensaje «Sin presupuestos registrados. Este equipo está listo para generar su primer presupuesto».

## v1.5.137 — 2026-10-13 13:43 (UTC-05:00)

Selector de cédula o RUC en las citas, progreso y estado por equipo y tarjetas de equipo rediseñadas

### Nuevas funcionalidades

- Estado general de la orden con varios equipos (entrega parcial, atención en curso, orden completada) y resumen por etapas.

### Mejoras realizadas

- Reserva de citas: selector de tipo de identificación (cédula o RUC) con contador, solo dígitos y validación del dígito verificador; también disponible en la cita registrada por el personal.
- Tarjetas de «Equipos de esta orden» rediseñadas, con icono por tipo, estado en píldora y selección evidente.

### Errores corregidos

- En órdenes con varios equipos, la barra de progreso y el estado muestran el equipo seleccionado; ya no aparece «Entregado» por otro equipo.

## v1.5.136 — 2026-10-13 13:16 (UTC-05:00)

Retiro de equipos en la agenda, datos obligatorios y clientes desde citas, PDF del presupuesto con código QR y recordatorio de feriados

### Nuevas funcionalidades

- Agenda de citas: nuevo servicio «Retiro de Equipos», con comprobación opcional de la orden y sin marcar el equipo como entregado.
- Los clientes nuevos que agendan una cita se registran en Clientes con su origen; los existentes solo quedan vinculados y las coincidencias dudosas no se fusionan.
- ADI recuerda a administración los feriados próximos sin atención definida; la vigencia del enlace de aprobación es configurable.

### Mejoras realizadas

- Reserva de citas: nombre, cédula o RUC y teléfono obligatorios, validación al salir de cada campo y avisos compactos y específicos.
- PDF del presupuesto con diseño empresarial, importes alineados, condiciones por cláusulas y código QR del enlace de aprobación; el correo lo lleva adjunto.
- El panel de Seguimiento muestra cinco órdenes en todas las pantallas.

### Errores corregidos

- El descuento del PDF del presupuesto mostraba un signo «?» en lugar del signo menos.

## v1.5.135 — 2026-10-13 08:58 (UTC-05:00)

Presupuestos por estado y eliminación de borradores, ventana Presupuesto reorganizada, feriados con modos de atención, panel de Seguimiento ajustado y botones uniformes

### Nuevas funcionalidades

- Presupuestos del equipo agrupados por estado, con eliminación segura de borradores que nunca se enviaron.
- Feriados de Ecuador calculados con traslados, modos de atención por feriado, feriados locales y aviso de ADI.

### Mejoras realizadas

- Detalle de la orden: «Autorizaciones del cliente» y «Resumen del presupuesto» con importes autorizados, pagados y por cobrar claramente separados.
- Ventana Presupuesto: encabezado y pie fijos, partidas con etiquetas, errores junto al campo, acciones reorganizadas y anulación aparte.
- Historial de actividad del presupuesto y actividad reciente del equipo en línea de tiempo.
- Botón Historial con contador en insignia; botones Cancelar, Anterior, Siguiente y Cerrar con un mismo estilo.

### Errores corregidos

- Al quitar el IVA de una partida, el precio baja a su valor sin impuesto.
- El panel de Seguimiento de Órdenes ya no reserva altura vacía: mide las órdenes que muestra, hasta cinco.

## v1.5.134 — 2026-10-13 07:50 (UTC-05:00)

Clasificación e iconos en presupuestos, catálogo ampliado, importes con símbolo de dólar, cancelar y empezar desde cero, listado de órdenes adaptable e indicador de progreso

### Nuevas funcionalidades

- Presupuestos: cada partida puede clasificarse como Necesario, Obligatorio u Opcional, con texto y color en el editor, en la página del cliente y en el PDF.
- Catálogo: iconos automáticos por producto o servicio, diez elementos nuevos y marca «IVA por confirmar» que impide enviar un presupuesto hasta confirmarlo.
- Indicador de progreso animado según el estado real de cada orden, con destello único al registrarse la entrega.

### Mejoras realizadas

- Documentos: los importes llevan símbolo de dólar, separador de miles y dos decimales; el PDF del presupuesto muestra icono, clasificación y estado real de cada partida.
- Editor de presupuestos: «Cancelar» cierra sin guardar, «Empezar desde cero» vacía el formulario y un presupuesto nuevo no se crea hasta el primer guardado.
- Seguimiento de Órdenes: listado adaptable con teléfono del cliente, acciones con nombre, menú «Más» en pantallas pequeñas y orden por último movimiento.

### Errores corregidos

- El botón «Seleccionar productos y servicios» mostraba su icono a tamaño gigante.

## v1.5.133 — 2026-10-13 07:17 (UTC-05:00)

Detalle de la Orden renovado, presupuestos con partidas por decidir y ejecución, gestión técnica del equipo y reserva desde el chat de ADI

### Nuevas funcionalidades

- Presupuestos: el cliente puede dejar partidas por decidir, que pasan a una versión de continuación sin perder lo ya autorizado; cada partida aprobada tiene su estado de ejecución.
- ADI ofrece en el chat los próximos horarios libres como botones que abren la Agenda de Citas con fecha y hora ya elegidas.

### Mejoras realizadas

- Detalle de la Orden: paneles «Presupuestos pendientes de aprobación» y «Servicios y productos aprobados», equipos con información técnica, presupuesto propio y resumen general, y encabezado con cliente, equipo, técnico y prioridad.
- «Gestión técnica del equipo» (antes «Editar orden»): ventana por secciones, cambios pendientes, validación junto al campo y ADI con vista previa, edición de la propuesta y destello al aplicar.

### Errores corregidos

- Los importes de un presupuesto aprobado por el cliente ya no se pueden alterar desde la edición de la orden.
- El detalle de la orden muestra el teléfono y el correo vigentes del cliente, no los copiados al recibir el equipo.

## v1.5.132 — 2026-10-13 06:23 (UTC-05:00)

Acciones de Seguimiento, correos institucionales, catálogo profesional de presupuestos, documento de identidad y avisos uniformes

### Nuevas funcionalidades

- Correos institucionales: plantilla común con firma, revisión de redacción de ADI, copia exacta de cada envío e historial de correos por orden.
- Presupuestos: catálogo profesional con códigos, marcas, imágenes, tres modos de IVA, historial de precios, ventana de selección y descuentos autorizados de 0, 3 o 5 %.
- Presupuestos: administración puede solicitar el documento de identidad al aprobar; queda custodiado y solo lo consulta administración.

### Mejoras realizadas

- Seguimiento de Órdenes: cuatro acciones uniformes (Ver, Historial, QR y Ticket) que ya no se cortan en ninguna pantalla.
- Las confirmaciones del sistema usan un diálogo propio y uniforme en lugar de las ventanas del navegador.

## v1.5.131 — 2026-10-13 01:02 (UTC-05:00)

Presupuestos profesionales, selector de equipos y tarjeta de seguimiento compacta

### Nuevas funcionalidades

- Presupuestos profesionales: catálogo de servicios y productos, presupuestos por ítems con IVA incluido y versiones (P1, P2…), estado por servicio, envío al cliente por enlace privado, aprobación con firma manuscrita y evidencia, PDF corporativo y aviso interno al aprobar.

### Mejoras realizadas

- Equipos de esta orden: selector con panel de detalle en la misma página (E01, E02…), acciones por equipo y resumen económico de la orden aparte.
- Tarjeta de seguimiento más compacta, con el logotipo más grande e iconos por dato.

## v1.5.130 — 2026-10-13 00:37 (UTC-05:00)

Tarjeta de seguimiento, identificación por serie, citas en el acceso, bandeja de correo y Corrección Inteligente

### Nuevas funcionalidades

- Tarjeta Digital de Seguimiento Técnico: ticket de dos secciones con QR real al enlace público y código de barras Code 128 del número de orden; se abre desde la orden y el Seguimiento, se imprime o guarda como PDF y es la nueva vista pública del cliente.

### Mejoras realizadas

- Identificación por serie: al reconocer un equipo del historial se completan sus datos (con «Deshacer»), se muestra su tarjeta con logotipo e historial y el ingreso se asocia al equipo existente; logotipo de marca en Equipos, fichas y órdenes.
- Acceso: botón «Agendar cita» bajo el inicio de sesión y aviso de bienvenida de ADI junto a la esfera.
- Correo: las acciones de cada mensaje tienen columna propia y menú «⋯»; ya no tapan el asunto ni la vista previa.
- ADI: configuración «Corrección Inteligente» (revisión automática, sugerencias, formato, mejoras por botón, indicadores) con espera de 700 ms y estrella en turquesa.

## v1.5.129 — 2026-10-12 23:56 (UTC-05:00)

Seguridad del acceso, cierre por inactividad y actualizaciones del sistema

### Mejoras realizadas

- Acceso: usuario oculto con su propio ojo, límites de longitud (usuario 50, contraseñas nuevas 128) y estados en turquesa, rojo y verde.
- Versión del sistema: ventana única «Actualizaciones del sistema» con pestañas Novedades e Historial, aviso de novedades sin leer, icono de actualización e indicador verde, turquesa o ámbar.

### Actualizaciones de seguridad

- Acceso: cierre de sesión por inactividad a los 15 minutos con aviso y cuenta atrás; esperas progresivas tras intentos fallidos; verificación silenciosa solo cuando hay fallos recientes (se retira la casilla «No soy un robot»); campo trampa contra envíos automatizados.

## v1.5.128 — 2026-10-12 23:30 (UTC-05:00)

ADI: esfera con estados reales y sonidos rediseñados

### Mejoras realizadas

- ADI: esfera rosa y turquesa de 60 px con ondas internas de energía y estados diferenciados dibujados en 3D (escucha con el volumen real, proceso con anillo giratorio, respuesta, error discreto en coral); sonidos rediseñados, más suaves y con cola de eco tenue.

## v1.5.127 — 2026-10-12 23:26 (UTC-05:00)

Seguimiento de Órdenes en carrusel de altura fija

### Mejoras realizadas

- Seguimiento de Órdenes: carrusel de altura fija con tres órdenes a la vista, avance automático cada 6 s, pausa al interactuar o buscar, controles manuales, indicador «Mostrando órdenes…» y «Ver todas las órdenes»; búsqueda también por estado.
- Órdenes: el listado completo permite 10, 20 o 50 órdenes por página.

## v1.5.126 — 2026-10-12 23:08 (UTC-05:00)

Validación visual del inicio de sesión

### Mejoras realizadas

- Acceso: los campos muestran su estado con color, icono y texto (sin interacción, escribiendo, formato válido, error), «Verificando acceso…» al enviar y transición verde al confirmar; el rechazo sigue siendo genérico y no se consulta al servidor mientras se escribe.

## v1.5.125 — 2026-10-12 22:59 (UTC-05:00)

Clientes: tabla con columnas independientes y acciones alineadas

### Mejoras realizadas

- Clientes: tabla con columnas separadas de teléfono y correo, acciones alineadas del mismo tamaño (ver, editar, crear orden, llamar, correo) con estados deshabilitados explicados, total de clientes registrados y tarjetas compactas en móviles.

## v1.5.124 — 2026-10-12 22:54 (UTC-05:00)

Barras de desplazamiento, menús desplegables y selectores con el tema azul

### Mejoras realizadas

- Barras de desplazamiento con el tema azul en toda la aplicación (8 px, redondeadas, sin flechas).
- Menús desplegables con lista propia en azul tecnológico, accesible por teclado, para todos los selectores; tipografía y altura uniformes en selectores y filtros.

## v1.5.123 — 2026-10-12 22:45 (UTC-05:00)

ADI: esfera rosa y turquesa sin letras

### Mejoras realizadas

- ADI: esfera de cristal en rosa y turquesa, más realista (sombra interna, reflejos fríos y color más vivo) y sin letras en su interior.

## v1.5.122 — 2026-10-12 22:42 (UTC-05:00)

Varios equipos por orden, identidad del equipo y pagos

### Nuevas funcionalidades

- Recepción: «+ Agregar equipo» (equipo nuevo, similar o existente) sustituye a «Duplicar orden»; una orden admite varios equipos con identificadores propios (E01, E02…), cada uno con su recepción, diagnóstico, fotos, presupuesto, estado y entrega.
- Identidad permanente de cada equipo (EQ-0001), historial de equipos del cliente, pagos por equipo con resumen consolidado y bloqueo de entrega con saldo pendiente.

## v1.5.121 — 2026-10-12 22:24 (UTC-05:00)

ADI: esfera de cristal líquido

### Mejoras realizadas

- ADI: esfera de cristal líquido translúcido (rosa perla, lila, magenta suave e iridiscencia con reflejos cian), centro limpio y luminoso, cáustica interior, letras más finas e indicador de conexión engastado en el borde; la alternativa sin WebGL y el encabezado del chat usan el mismo material.

## v1.5.120 — 2026-10-12 20:08 (UTC-05:00)

Título «Agenda de Citas»

### Mejoras realizadas

- El módulo pasa a titularse «Agenda de Citas».

## v1.5.119 — 2026-10-12 20:06 (UTC-05:00)

ADI Living Orb y etiqueta «Nombres y Apellidos»

### Mejoras realizadas

- ADI Living Orb: movimiento orgánico sin giro constante, respiración irregular de unos 4 segundos, reacción a la cercanía del cursor, onda de superficie al tocarla e iridiscencia leve en el borde.
- La etiqueta pasa a «Nombres y Apellidos» en formularios, ficha del cliente, citas y comprobante.

### Optimización del rendimiento

- La esfera del encabezado del chat reutiliza el cuadro de la esfera flotante: un solo renderizador gráfico.

## v1.5.118 — 2026-10-12 20:01 (UTC-05:00)

Directorio de clientes compacto, ficha rápida y ADI en nombres

### Nuevas funcionalidades

- Ficha rápida del cliente en un panel lateral: contactos, ubicación, equipos, órdenes, citas y última atención, sin salir del listado.
- ADI en «Nombres y apellidos» y «Nombre comercial»: normaliza mayúsculas, minúsculas y espacios con vista previa, sin IA y sin cambiar ninguna palabra.

### Mejoras realizadas

- Directorio de clientes: vista compacta o cómoda (se recuerda), 10, 25 o 50 clientes por página, filtro por ciudad o cantón y por clientes sin órdenes, y orden por fecha de registro y última atención.
- Las acciones Llamar y Correo aparecen desactivadas, con su motivo, cuando el cliente no tiene un dato válido.

## v1.5.117 — 2026-10-12 19:53 (UTC-05:00)

Corrección urgente: consola del Centro de Atención

### Errores corregidos

- La consola del Centro de Atención en vivo vuelve a cargar: un cambio de la versión anterior provocaba un error interno al listar las conversaciones.

## v1.5.116 — 2026-10-12 19:50 (UTC-05:00)

Centro de Atenciones y ficha del equipo

### Mejoras realizadas

- Centro de Atenciones: nuevo título y subtítulo, indicador de conexión real, tres contadores sin solapes, lista de atenciones con hora de ingreso, tiempo de espera y origen, y un solo botón de acceso.
- La ficha del equipo en recepción explica con claridad su estado (identificado, registro manual, datos incompletos o no identificado).

### Errores corregidos

- Los contadores de atención ya no cuentan una misma conversación en varias categorías.

## v1.5.115 — 2026-10-12 19:44 (UTC-05:00)

Gestión de Clientes: directorio rediseñado y búsqueda sin tildes

### Nuevas funcionalidades

- «Por completar» indica exactamente qué datos obligatorios faltan; la ficha del cliente muestra sus citas y la última atención; aviso cuando otra ficha comparte teléfono o correo.

### Mejoras realizadas

- Gestión de Clientes rediseñada: indicadores reales (clientes, fichas completas y por completar), barra de herramientas adaptable, tabla compacta con iconos y orden por columnas, y acciones de contacto (WhatsApp, llamada, correo).
- Búsqueda de clientes sin tildes ni mayúsculas, por varias palabras en cualquier orden y por números con o sin guiones; también busca por cantón.

## v1.5.114 — 2026-10-12 19:09 (UTC-05:00)

ADI comprueba en la agenda la hora pedida

### Errores corregidos

- ADI responde con la comprobación real de la agenda cuando el cliente pide una fecha y hora concretas, sin dejar esa respuesta al modelo de IA.

## v1.5.113 — 2026-10-12 19:05 (UTC-05:00)

Horarios correctos en ADI y agenda sin solapamientos, sincronizada

### Nuevas funcionalidades

- Margen configurable entre citas (15 minutos por defecto): cada cita bloquea a su técnico durante la atención más el margen; horas de inicio cada 15 minutos desde la apertura.
- Hora límite diaria para solicitar citas en línea, separada del horario presencial y configurable.
- Agenda en línea sincronizada: la página de reservas y la agenda del panel se actualizan solas cuando alguien reserva, reprograma o cancela, con indicador de conexión.

### Mejoras realizadas

- Cuando la hora elegida ya no está libre se ofrecen las alternativas reales más próximas.

### Errores corregidos

- ADI ya no responde con horarios antiguos: informa la atención presencial oficial, la hora límite para solicitar citas y la atención virtual, y comprueba en la agenda real la hora que pide el cliente.
- Reprogramar una cita a una hora ocupada muestra el aviso correspondiente en lugar de un error interno.

## v1.5.112 — 2026-10-12 18:49 (UTC-05:00)

Horarios centralizados y ADI con horarios vigentes

### Nuevas funcionalidades

- Horarios centralizados: Configuración → Horarios y Disponibilidad con la atención presencial oficial (lunes a viernes 7:45 a. m.–8:30 p. m., sábado 9:00 a. m.–9:00 p. m., domingo 10:00 a. m.–5:00 p. m.), atención virtual 24/7, mensaje fuera de horario y cierres extraordinarios.

### Mejoras realizadas

- ADI responde los horarios con los datos vigentes del sistema: distingue atención presencial, citas y atención virtual, y dice si el taller está abierto ahora (hora de Ecuador).
- La página de citas muestra el horario presencial, el estado actual y la atención virtual.

## v1.5.111 — 2026-10-12 18:43 (UTC-05:00)

Auditoría del asistente de redacción de ADI

### Mejoras realizadas

- Asistente de redacción de ADI más compacto: usa el ancho del campo, muestra las herramientas en hasta cuatro columnas y la vista previa ofrece «Aplicar cambios», «Regenerar» y «Cancelar».
- El editor de «Nuevo mensaje» empieza más bajo y crece con el texto.

### Errores corregidos

- En «Nuevo mensaje», el panel de ADI ya no queda tapado por la barra de acciones: la casilla y los botones se ven completos en escritorio y móvil.

### Actualizaciones de seguridad

- ADI ya no corrige automáticamente el texto legal de las condiciones: allí solo actúa a petición y con vista previa.

## v1.5.110 — 2026-10-12 18:25 (UTC-05:00)

Actualizaciones automáticas en la pantalla de acceso

### Nuevas funcionalidades

- La pantalla de acceso detecta sola las versiones nuevas: comprueba al abrir, cada cinco minutos y al volver a la pestaña; carga la versión nueva automáticamente si el formulario está vacío (una sola vez, sin bucles) o muestra «Nueva versión» con el botón para recargar.

### Mejoras realizadas

- El manifiesto de versión incluye el identificador de compilación del despliegue y la hora real de la última comprobación.

## v1.5.109 — 2026-10-12 18:21 (UTC-05:00)

Seguimiento de Órdenes en tabla compacta con filtro desde las tarjetas de estado

### Mejoras realizadas

- Seguimiento de Órdenes como tabla compacta: una fila por orden, búsqueda siempre visible, filtros avanzados desplegables con etiquetas retirables e historial bajo cada fila; en teléfonos cada fila se muestra como ficha.
- Las seis tarjetas de estado del inicio filtran la tabla de seguimiento y actualizan sus totales con cada sincronización; se eliminaron los contadores duplicados.

## v1.5.108 — 2026-10-12 18:14 (UTC-05:00)

Gestión documental de las Condiciones y rótulo del inicio

### Nuevas funcionalidades

- Condiciones del servicio con gestión documental: numeración automática de versiones, borrador pendiente de aprobación con aviso a administración, comparación resaltada con la versión vigente e historial con responsable, motivo y cambios de cada versión.

### Mejoras realizadas

- Rótulo del inicio renovado: «PC-DOCTOR S.A. — Plataforma de Gestión Técnica».
- El Seguimiento de Órdenes del inicio ya no repite los contadores que muestran las tarjetas de estado.

## v1.5.107 — 2026-10-12 18:03 (UTC-05:00)

Seguimiento de Órdenes agrupado por orden

### Nuevas funcionalidades

- Seguimiento de Órdenes con contadores reales por estado, línea de etapas basada en el historial, buscador, filtros por estado, técnico y fecha, historial desplegable, paginación y sincronización periódica con aviso de cambios de estado.

### Mejoras realizadas

- Seguimiento de Órdenes rediseñado: una tarjeta por orden con su último movimiento (sin órdenes repetidas), cliente, equipo, estado, técnico responsable, fecha y hora exactas, tiempo transcurrido y prioridad.

## v1.5.106 — 2026-10-12 17:56 (UTC-05:00)

Acceso rediseñado y «Versión del sistema» con comprobación real

### Nuevas funcionalidades

- «Versión del sistema» sustituye a «Release»: versión instalada, fecha de publicación y estado comprobado en el servidor (actualizado, actualización disponible o importante, error con reintento, o recarga necesaria).
- Ventana «Ver novedades» con las notas de la versión por categorías, compatibilidad y acceso al historial de versiones.

### Mejoras realizadas

- Pantalla de acceso con nuevas proporciones: tarjeta de 440 px, logo de 105 px, título de 26 px, campos y botón de 48 px y menos espacios vacíos.
- Se retiró la casilla «Auto» de la ventana de nueva orden.

## v1.5.105 — 2026-10-12 17:49 (UTC-05:00)

Esfera viva y ventana premium de ADI

### Mejoras realizadas

- Esfera de ADI con más vida: filamentos de energía, núcleo que cambia de forma, ondas en la superficie, respiración asimétrica, levitación leve, onda al toque y reacción suave al cursor.
- Ventana de ADI rediseñada: 410 px, esfera 3D en el encabezado, mensajes a 14 px con burbujas diferenciadas, botón para copiar respuestas, indicador «ADI está procesando tu consulta…», aviso de desconexión con «Reintentar» y controles reorganizados.
- «Solicitar un asesor» pasa a llamarse «Contactar soporte técnico»; la conversación ya no salta mientras se relee.

## v1.5.104 — 2026-10-12 17:42 (UTC-05:00)

Registro público cerrado, cuentas por administración y ADI en espera

### Nuevas funcionalidades

- Gestión de Usuarios y Accesos: crear cuentas con invitación por correo y enlace temporal de un solo uso para que cada persona establezca su contraseña, restablecer accesos y registro de creación y activación en la auditoría.

### Mejoras realizadas

- ADI: nueva preferencia «Animaciones de la esfera»; se retira «Abrir el chat al entrar».

### Errores corregidos

- ADI permanece en espera al abrir, recargar o cambiar de sección: no se abre, no habla ni activa el micrófono por sí sola.

### Actualizaciones de seguridad

- Se retiró el registro público de cuentas: desaparecen el enlace «Solicitar acceso», la página pública /registro y el alta por la API. Solo administración crea cuentas, con permisos comprobados en el servidor.

## v1.5.103 — 2026-10-12 17:36 (UTC-05:00)

Esfera 3D de ADI en WebGL y título «Órdenes de Reparación»

### Nuevas funcionalidades

- Esfera de ADI en 3D real (WebGL): cristal rosado con reflejos de entorno, refracción, núcleo de energía y partículas interiores, con giro propio y reacción a cada estado (toque, escucha, procesamiento, habla y desconexión).

### Mejoras realizadas

- ADI sin anillos decorativos, con un indicador de conexión pequeño y discreto; alternativa ligera automática cuando el equipo no tiene aceleración gráfica; en teléfonos la esfera del acceso ya no tapa el botón «Iniciar sesión».
- El módulo pasa a titularse «Órdenes de Reparación».

## v1.5.102 — 2026-10-12 17:27 (UTC-05:00)

Condiciones oficiales vigentes en el detalle de la orden

### Mejoras realizadas

- Condiciones del servicio: publicada la versión oficial 2026.10.1 (vigente desde el 12/10/2026). Las órdenes sin aceptación registrada enlazan a la versión vigente en lugar del borrador, sin atribuirles aceptación.

### Actualizaciones de seguridad

- El proceso programado de avisos solo responde a la llamada autenticada de la plataforma.

## v1.5.101 — 2026-10-12 14:31 (UTC-05:00)

Correo de verificación corporativo, recuperación fiable en Vercel y permanencia vencida

### Nuevas funcionalidades

- Órdenes: filtro «Plazo de permanencia vencido», enlazado desde la alerta; Centro de Control Técnico: indicador «Permanencia vencida».
- Proceso programado diario para los avisos de mantenimiento y de permanencia (no envía nada mientras estén apagados).

### Mejoras realizadas

- Correos con código de verificación con plantilla corporativa: logo, título «Verifica tu correo electrónico», código destacado, validez real, aviso de seguridad y versión en texto plano; asunto «Tu código de verificación | PC-DOCTOR S.A.» y remitente «PC-DOCTOR S.A. · Seguridad».

### Errores corregidos

- El correo de recuperación de contraseña y el aviso de cambio se envían de verdad en Vercel: la función espera al envío antes de responder.

### Actualizaciones de seguridad

- Cada envío de código queda auditado (enviado o fallido) sin guardar el código.

## v1.5.100 — 2026-10-12 14:22 (UTC-05:00)

Esfera de cristal realista y efectos de sonido de ADI

### Nuevas funcionalidades

- Efectos de sonido de ADI: tono de cristal ascendente con destello al abrir, descendente al cerrar, señal al activar el micrófono y aviso de respuesta; se activan o desactivan en «Efectos de sonido» y nunca suenan solos ni sobre la voz.

### Mejoras realizadas

- Esfera de ADI con material de cristal realista: volumen, bordes sombreados, neblina luminosa interior, reflejos de superficie, filo fino y sombra de apoyo; el texto «ADI» queda integrado dentro del cristal.

## v1.5.99 — 2026-10-12 14:16 (UTC-05:00)

Esfera de ADI con más brillo, halo, cristal y anillos

### Mejoras realizadas

- Esfera de ADI más luminosa: halo rosado difuminado, cristal con reflejos y más profundidad, dos anillos finos, puntos de energía en órbita, texto «ADI» más nítido e indicador verde con borde oscuro y resplandor.

## v1.5.98 — 2026-10-12 14:09 (UTC-05:00)

Esfera premium de ADI con anillo, letras y estados reales

### Nuevas funcionalidades

- Ventana «ADI · Asistente Inteligente» con botón para detener la voz mientras ADI habla.

### Mejoras realizadas

- Esfera premium de ADI: cristal rosa con reflejos, letras «ADI» centradas, anillo exterior luminoso de giro lento y tamaño adaptado (62 px en escritorio, 54 px en móvil).
- Animaciones ligadas al estado real: anillos que siguen el volumen del micrófono en computadoras, partículas al procesar, latido por palabra al hablar y esfera apagada sin indicador verde cuando no hay conexión.

## v1.5.97 — 2026-10-12 14:04 (UTC-05:00)

Voz de ADI: velocidad, pronunciación del nombre y fluidez

### Nuevas funcionalidades

- Mientras ADI habla, el botón de voz la interrumpe; nueva frase de muestra de voz y preferencia por voz femenina también en el asistente interno.

### Mejoras realizadas

- Voz de ADI más fluida: velocidad inicial de 1,12× ajustable desde su menú, lectura por frases que empieza en cuanto llega la respuesta y sin pausas por símbolos.

### Errores corregidos

- ADI pronuncia «PC-DOCTOR S.A.» como «Pe ce dóctor, ese a» sin leer guiones; el nombre oficial no cambia en pantalla, documentos ni registros.

## v1.5.96 — 2026-10-12 13:59 (UTC-05:00)

Esfera rosa de ADI con estados reales y muestra de voz

### Nuevas funcionalidades

- Voz de ADI: botón «Escuchar muestra de voz» y nuevo saludo «Bienvenido a Órdenes Pro. Soy Adi, tu asistente virtual. ¿En qué puedo ayudarte?».

### Mejoras realizadas

- ADI estrena esfera rosa pastel: circular, con degradado, brillo, ondas de energía interiores y respiración suave; la ventana de conversación incorpora detalles rosados y el botón «Comenzar conversación».
- Estados de la esfera ligados a señales reales: escuchando (reacciona cuando el micrófono detecta voz), procesando, hablando y error.

## v1.5.95 — 2026-10-12 13:54 (UTC-05:00)

Título «Agendamiento de Citas Técnicas» en la agenda pública

### Mejoras realizadas

- La agenda pública de citas pasa a titularse «Agendamiento de Citas Técnicas» (título de la página y de la pestaña).

## v1.5.94 — 2026-10-12 13:48 (UTC-05:00)

ADI en la pantalla de inicio de sesión y consulta de reparación con código temporal

### Nuevas funcionalidades

- ADI en la pantalla de inicio de sesión: acoplada a la derecha del acceso en escritorio y como orbe flotante en móvil, con acciones rápidas para agendar cita, consultar una reparación, conocer los servicios y hablar con un asesor.

### Actualizaciones de seguridad

- Consultar una reparación desde ADI exige un código temporal de 6 dígitos enviado al correo registrado en la orden: conocer el número de orden ya no basta, y la respuesta no revela si la orden existe.

### Optimización del rendimiento

- ADI se carga después del formulario de acceso y no consulta al servidor mientras no haya conversación.

## v1.5.93 — 2026-10-12 13:37 (UTC-05:00)

Avisos de permanencia por correo, apagados por defecto

### Nuevas funcionalidades

- Avisos de permanencia por correo al cliente (a los 60, 75, 85 y 90 días del ingreso), apagados hasta que administración los activa; antes de activarlos se ve a qué órdenes llegarían.
- Registro de cada aviso de permanencia (etapa, destinatario, resultado e identificador del mensaje) en la orden y en su historial; sin repeticiones y suspendidos al entregar el equipo.

## v1.5.92 — 2026-10-12 13:32 (UTC-05:00)

Permanencia en taller y control de retiro: columna, detalle, alerta e informe

### Nuevas funcionalidades

- Permanencia en taller: nueva columna en Órdenes con días transcurridos y restantes, barra de avance y nivel (dentro del plazo, recordatorio preventivo, próximo al vencimiento, plazo vencido) frente a un plazo administrativo de 90 días configurable.
- Detalle de la orden con tarjeta de permanencia (ingreso, plazo, tiempo total, días sobre el plazo y quién registró la entrega) e informe de permanencia en PDF.
- Centro de Actividad avisa cuando hay equipos sin retirar que superaron el plazo. El estado de la orden nunca cambia por sí solo.

### Actualizaciones de seguridad

- Revertir una entrega registrada queda reservado a administración y se audita.

## v1.5.91 — 2026-10-12 13:19 (UTC-05:00)

Centro de Seguimiento Técnico y efecto rojo al cerrar

### Mejoras realizadas

- El panel del inicio pasa a llamarse «Centro de Seguimiento Técnico», con subtítulo e icono de seguimiento
- Todos los botones de cierre (X) de ventanas, avisos y paneles muestran el mismo efecto rojo al pasar el cursor y al pulsarlos

## v1.5.90 — 2026-10-12 13:14 (UTC-05:00)

Corrección del bloqueo de Aplicar mejora en ADI

### Mejoras realizadas

- ADI: un vigilante impide que el indicador gire sin fin y los pasos del asistente quedan registrados para diagnóstico, sin guardar el texto escrito

### Errores corregidos

- ADI: «Aplicar mejora» ya no queda esperando detrás de la revisión automática; la base de datos se libera antes de llamar a la IA (también en el chat público y en el correo), con lo que tampoco se frenan otros guardados

## v1.5.89 — 2026-10-12 09:18 (UTC-05:00)

Avatar con logo más legible

### Mejoras realizadas

- El avatar con foto o logo luce un aro luminoso y fondo claro circular, para que un logo se lea bien sin cambiar de tamaño

## v1.5.88 — 2026-10-12 09:14 (UTC-05:00)

Correo de recuperación y nuevos tipos de equipo

### Nuevas funcionalidades

- Nuevos tipos de equipo con icono propio: Tablet, Celular, Router / equipo de red y Servidor

### Errores corregidos

- El correo de recuperación de contraseña usa el correo del sistema cuando no hay un SMTP propio; en Configuración deja de aparecer como pendiente

## v1.5.87 — 2026-10-12 09:05 (UTC-05:00)

ADI en el chat de atención

### Mejoras realizadas

- ADI corrige también la ortografía de las respuestas en el chat de atención en vivo, sin enviar nada por sí sola

## v1.5.86 — 2026-10-12 09:00 (UTC-05:00)

Foto de perfil

### Nuevas funcionalidades

- Foto de perfil: cada persona puede poner, cambiar o quitar la suya desde el menú de su cuenta; se muestra en el encabezado

## v1.5.85 — 2026-10-12 08:52 (UTC-05:00)

Recordatorios de mantenimiento para todos los clientes con correo

### Mejoras realizadas

- Los recordatorios de mantenimiento se envían a todos los clientes con correo, salvo a quienes se dieron de baja; cada correo incluye el enlace para dejar de recibirlos

## v1.5.84 — 2026-10-12 08:41 (UTC-05:00)

Recordatorios de mantenimiento con enlace seguro

### Nuevas funcionalidades

- Recordatorios de mantenimiento por correo a 30, 15, 7, 3 y 0 días, con enlace seguro para que el cliente confirme la fecha, pida otro horario o deje de recibirlos

### Mejoras realizadas

- Las respuestas de los clientes sobre su mantenimiento aparecen en Próximos Mantenimientos y en el Centro de Actividad; los recordatorios vienen apagados y solo se envían con consentimiento

## v1.5.83 — 2026-10-12 08:29 (UTC-05:00)

Adjuntos del correo mejorados

### Mejoras realizadas

- Mail Pro: adjuntos con barra de capacidad, lista con quitar, arrastrar y soltar y compresión ZIP opcional en el navegador

### Errores corregidos

- Mail Pro: los borradores ya conservan sus adjuntos, y el límite pasa a 3,1 MB, que es lo que admite realmente la infraestructura (3,5 MB podía fallar)

## v1.5.82 — 2026-10-12 08:23 (UTC-05:00)

Autorización digital del cliente por enlace seguro

### Nuevas funcionalidades

- Autorización digital del cliente por enlace seguro: identificación enmascarada, últimos cuatro dígitos, código temporal por correo, aceptar o rechazar cada autorización, comprobante PDF con huella y aviso al correo administrativo

### Mejoras realizadas

- El envío automático del enlace al registrar una orden viene apagado y solo administración puede activarlo

## v1.5.81 — 2026-10-12 08:12 (UTC-05:00)

Estados visibles en la esfera de ADI

### Mejoras realizadas

- Esfera de ADI: respiración luminosa en reposo, destello al procesar y al responder, y estado de error propio, además de escuchando y hablando

## v1.5.80 — 2026-10-12 08:08 (UTC-05:00)

Botón Próximo mantenimiento

### Errores corregidos

- El botón «Próximo mantenimiento» del detalle de la orden ya no queda con aspecto de carga antes de la entrega: siempre responde y explica cuándo se programa

## v1.5.79 — 2026-10-12 07:59 (UTC-05:00)

Módulo Órdenes: búsqueda, filtros y acciones

### Mejoras realizadas

- Órdenes: buscador mientras se escribe (con lupa y limpiar) que actualiza solo los resultados; filtros en una fila con avanzados desplegables y filtros activos retirables
- Órdenes: acciones compactas (Ver orden, Ticket y menú de tres puntos agrupado que se abre hacia donde hay espacio), columnas ajustadas y paginación compacta

### Errores corregidos

- Órdenes: «Solo activas» filtra al instante al marcar o desmarcar, combinado con los demás filtros

## v1.5.78 — 2026-10-12 07:47 (UTC-05:00)

Documento de condiciones rediseñado

### Nuevas funcionalidades

- PDF oficial de cada versión publicada de las condiciones y nombres de archivo correctos (definitivo y borrador)

### Mejoras realizadas

- Documento «CONDICIONES DE RECEPCIÓN Y SERVICIOS» rediseñado en una página A4, con apartados numerados, aviso de borrador y cierre con versión y huella
- El botón del detalle de la orden pasa a ser «Compartir condiciones del servicio» y comparte el archivo que corresponde

## v1.5.77 — 2026-10-12 07:40 (UTC-05:00)

Botón Volver unificado

### Mejoras realizadas

- El enlace «Volver» de todos los módulos es ahora un botón compacto con flecha, coherente con el tema

## v1.5.76 — 2026-10-12 07:32 (UTC-05:00)

Centro de Actividad pulido

### Mejoras realizadas

- Centro de Actividad con más jerarquía y aire: tarjetas de resumen más claras, secciones separadas, elementos sin leer destacados, ancho completo y microanimaciones suaves (mismo tema)

## v1.5.75 — 2026-10-12 07:28 (UTC-05:00)

Ventana Nuevo mensaje reorganizada

### Mejoras realizadas

- Mail Pro · Nuevo mensaje: CC y CCO en una fila, asunto destacado, barra de formato unida al editor con ADI integrada, firma y adjuntos compactos y botones Enviar siempre visibles

### Errores corregidos

- Mail Pro: la copia oculta (CCO) ya se conserva al guardar un borrador y reabrirlo

## v1.5.74 — 2026-10-12 07:19 (UTC-05:00)

Destello al corregir con ADI

### Mejoras realizadas

- Destello azul celeste breve sobre el campo cuando ADI aplica una corrección ortográfica (respeta movimiento reducido)

## v1.5.73 — 2026-10-12 07:17 (UTC-05:00)

Corrección ortográfica automática de ADI sin ventanas

### Mejoras realizadas

- ADI corrige la ortografía sola 1,5 s después de dejar de escribir, sin ventana de confirmación, conservando el cursor y con «Deshacer»
- ADI no aplica correcciones que alterarían cifras, códigos o series, y no actúa sobre texto citado en los correos

## v1.5.72 — 2026-10-12 07:11 (UTC-05:00)

Equipos con historial técnico

### Nuevas funcionalidades

- Equipos: registro con icono por tipo, órdenes acumuladas y último estado, buscador por serie, cliente, marca o modelo, filtros y botón «Historial técnico» con todas las reparaciones del equipo

### Mejoras realizadas

- Equipos: aviso de números de serie repetidos entre equipos, sin fusionar ni borrar nada
- Nuevo asunto del correo de recepción: «PC-DOCTOR S.A. | Confirmación de recepción — Orden N.º …»

## v1.5.71 — 2026-10-12 07:04 (UTC-05:00)

Distribución compacta del módulo Correo

### Mejoras realizadas

- Mail Pro más compacto y legible con el mismo tema: todas las carpetas visibles sin desplazamiento, capacidad del buzón en una línea y más mensajes a la vista en escritorio y móvil

## v1.5.70 — 2026-10-12 06:59 (UTC-05:00)

Aviso de autorizaciones al correo administrativo

### Nuevas funcionalidades

- Aviso automático al correo administrativo cada vez que se registra una autorización, con el estado real de cada apartado y enlace a la orden; sin duplicados y con constancia del resultado

## v1.5.69 — 2026-10-12 06:52 (UTC-05:00)

Corrección del movimiento y la eliminación de correos

### Mejoras realizadas

- Mail Pro: modal propio «Confirmar eliminación de mensaje» que espera la respuesta del servidor, y avisos claros cuando un mensaje no se puede mover

### Errores corregidos

- Mail Pro: mover, archivar, enviar a Spam o a la Papelera y eliminar vuelven a funcionar en producción (el sistema no leía las capacidades del servidor tras iniciar sesión)

## v1.5.68 — 2026-10-12 06:46 (UTC-05:00)

Eliminar correos desde el mensaje abierto

### Mejoras realizadas

- Mail Pro: la eliminación definitiva se confirma con el diálogo del sistema y la barra del mensaje se acomoda en móvil

### Errores corregidos

- Mail Pro: el mensaje abierto ya tiene botón Eliminar (envía a la Papelera, con Deshacer); en la Papelera permite restaurar o eliminar definitivamente

## v1.5.67 — 2026-10-12 06:37 (UTC-05:00)

Decisión propia para archivos y respaldos

### Nuevas funcionalidades

- Archivos y respaldos tienen su propia decisión en recepción: autorizado, no autorizado (rechazo expreso) o pendiente; se refleja en la confirmación, el detalle, el comprobante A4 y el ticket

## v1.5.66 — 2026-10-12 00:42 (UTC-05:00)

Diagnóstico de ADI en el registro del servidor

### Mejoras realizadas

- Diagnóstico de ADI: el registro del servidor anota cada revisión completada, la propuesta mostrada y su aceptación (sin el texto del usuario)

## v1.5.65 — 2026-10-12 00:38 (UTC-05:00)

Listado de órdenes compacto con iconos de estado

### Mejoras realizadas

- Listado de órdenes más compacto en escritorio, tableta y móvil, con icono propio para cada estado (mismos nombres y colores)

## v1.5.64 — 2026-10-12 00:33 (UTC-05:00)

Autorizaciones con estado visible en recepción y en el comprobante A4

### Mejoras realizadas

- Autorizaciones de recepción en tres apartados con estado visible: AUTORIZADO (verde), NO AUTORIZADO (rojo) y PENDIENTE (gris), sin cambiar lo que se guarda
- El comprobante A4 incluye «Autorizaciones del cliente» con indicadores estáticos legibles en blanco y negro, fecha, hora y responsable

## v1.5.63 — 2026-10-12 00:26 (UTC-05:00)

Iluminación suave al cambiar el estado de una orden

### Mejoras realizadas

- Al cambiar el estado de una orden, su etiqueta se ilumina suavemente una vez (respeta movimiento reducido)

## v1.5.62 — 2026-10-12 00:23 (UTC-05:00)

Bandeja de conversaciones del Centro de Atención

### Mejoras realizadas

- Centro de Atención como bandeja: búsqueda, filtros con contador, orden vinculada con su estado y mensajes sin leer destacados
- Sin conversación abierta se muestra un resumen de atención en lugar de paneles vacíos; aviso cuando escribe un cliente que espera a un asesor

## v1.5.61 — 2026-10-12 00:16 (UTC-05:00)

Buscador global tolerante a errores, con sugerencias y resaltado

### Mejoras realizadas

- Buscador global: resultados al instante por cliente, marca, modelo, serie y número de orden, sin distinguir tildes y con varias palabras en cualquier orden
- El buscador tolera errores de escritura, sugiere «¿Quisiste decir…?» y resalta el texto encontrado

## v1.5.60 — 2026-10-12 00:11 (UTC-05:00)

ADI propone las correcciones de ortografía de forma visible

### Mejoras realizadas

- ADI cancela la revisión en curso si sigues escribiendo, no repite consultas del mismo texto y explica el motivo cuando una revisión falla

### Errores corregidos

- La corrección automática de ADI ahora se ve: avisa «Analizando texto…» y propone la corrección bajo el campo con Aceptar y Descartar, 1,5 s después de dejar de escribir

## v1.5.59 — 2026-10-12 00:03 (UTC-05:00)

Centro de Control Técnico con gráficos y filtros

### Nuevas funcionalidades

- Centro de Control Técnico con gráficos reales: dona por estado, órdenes por periodo, evolución de órdenes abiertas, productividad por técnico y tipos de equipo
- Filtros por periodo, fechas, estado, tipo de equipo y técnico; al pulsar un indicador o segmento se listan sus órdenes

### Mejoras realizadas

- El tablero se actualiza solo cada 20 segundos e indica la última consulta o la falta de conexión

## v1.5.58 — 2026-10-11 23:53 (UTC-05:00)

Comprobante A4 en dos páginas, nombres de PDF y voz de ADI

### Mejoras realizadas

- Comprobante A4 rediseñado en dos páginas, con constancia de recepción y Políticas de Reparaciones en dos columnas (texto literal)
- Los PDF se descargan con nombre automático: CÓDIGO-TICKET.pdf y CÓDIGO-COMPROBANTE-DE-RECEPCION.pdf
- ADI elige una voz femenina en español (preferencia por acento colombiano) y permite escoger la voz desde su menú
- El módulo de reportes se titula CENTRO DE CONTROL TÉCNICO

## v1.5.57 — 2026-10-11 23:37 (UTC-05:00)

Iconos por tipo de equipo y por módulo

### Nuevas funcionalidades

- Iconos por tipo de equipo: portátil, portátil gaming, escritorio, todo en uno, mini PC, impresora, consola y equipo genérico, asignados según el tipo guardado y visibles en el listado, el detalle y la recepción

### Mejoras realizadas

- Cada módulo tiene su propio icono junto al título; el menú resalta el módulo activo e ilumina el icono al pasar el cursor

## v1.5.56 — 2026-10-11 23:34 (UTC-05:00)

Voz de ADI: escucha y responde hablando

### Nuevas funcionalidades

- ADI habla: micrófono para dictar la pregunta y respuesta leída con voz femenina en español, con interruptor de voz y la esfera animada mientras escucha, procesa y habla

### Mejoras realizadas

- El nombre del asistente se muestra siempre como «ADI»; mensajes claros si el micrófono está bloqueado, no hay micrófono o el navegador no admite dictado

## v1.5.55 — 2026-10-11 23:27 (UTC-05:00)

Indicador de estado en la vista previa del ticket

### Mejoras realizadas

- Vista previa de documentos: la franja roja se sustituye por un indicador azul con brillo mientras se genera y verde con visto y «Ticket listo» al terminar; ámbar si falla

## v1.5.54 — 2026-10-11 23:23 (UTC-05:00)

Ticket térmico compacto

### Mejoras realizadas

- Ticket térmico más compacto y moderno: franja de título, QR junto a la fecha y el estado, cliente y equipo en columnas alineadas, párrafos justificados y firmas en un mismo renglón; un 20 % más corto con el mismo contenido

## v1.5.53 — 2026-10-11 23:17 (UTC-05:00)

Avisos emergentes menos intrusivos

### Mejoras realizadas

- Notificaciones: como mucho dos avisos emergentes a la vez y varias novedades juntas se resumen en un solo aviso que abre el panel, para no tapar el encabezado ni los botones

## v1.5.52 — 2026-10-11 23:12 (UTC-05:00)

Adi: «Aplicar mejora» con tiempo límite y panel compacto dentro del formulario

### Mejoras realizadas

- Adi: la corrección automática y la mejora manual ya no se pisan, el estado se consulta una vez por página y los fallos del navegador quedan en el registro del servidor para diagnosticarlos

### Errores corregidos

- Adi: «Aplicar mejora» ya no puede quedarse cargando sin fin: tiempo límite de 20 segundos, un solo envío por pulsación, mensaje de error con reintento y el texto original siempre intacto
- Adi: el panel de redacción heredaba la posición y el alto fijo del chat flotante, se montaba sobre la ventana y recortaba su contenido; ahora va dentro del formulario, mide 380 px y tiene desplazamiento interno

## v1.5.51 — 2026-10-11 22:54 (UTC-05:00)

Rediseño completo de Detalle de la Orden

### Mejoras realizadas

- Detalle de la Orden: secciones compactas y uniformes con icono, datos vacíos atenuados, Seguimiento y Presupuesto en filas etiqueta–valor y acciones de documentos más ordenadas

### Errores corregidos

- Detalle de la Orden: el estado del comprobante por correo aparecía duplicado; el historial de envíos queda plegado. En móvil las secciones y los filtros del historial ya no se salen del ancho

## v1.5.50 — 2026-10-11 22:49 (UTC-05:00)

Corrección ortográfica automática de Adi y estrellita animada

### Nuevas funcionalidades

- Adi: corrección ortográfica automática dos segundos después de dejar de escribir; aplica solo las correcciones simples sin mover el cursor y deja como sugerencia por aprobar lo que cambie el sentido

### Mejoras realizadas

- Adi: la estrellita se ilumina mientras analiza, destella al terminar y muestra «Texto mejorado» con opción de deshacer; más contextos de redacción (citas, mensajes, correo, garantía, servicios)

### Actualizaciones de seguridad

- Adi: una respuesta antigua nunca sobrescribe texto nuevo; la corrección automática tiene su propio límite de uso y no actúa sobre las autorizaciones del cliente

## v1.5.49 — 2026-10-11 22:39 (UTC-05:00)

Detalle de la Orden: recuadro del título corregido y cabecera compacta

### Mejoras realizadas

- Detalle de la Orden: cabecera más compacta, con «Volver a órdenes» como botón y título y subtítulo en un bloque corto

### Errores corregidos

- Detalle de la Orden: al recargar la página con el teclado aparecía un recuadro blanco alrededor del título; era el contorno de foco del encabezado y ya no se dibuja

## v1.5.48 — 2026-10-11 22:36 (UTC-05:00)

Asistente ADI rediseñado y disponible en todos los campos de texto

### Nuevas funcionalidades

- Adi en todo el sistema: cada área de texto (órdenes, citas, WhatsApp, autorizaciones, correo de Mail Pro y demás) tiene su botón para corregir o mejorar el texto

### Mejoras realizadas

- Adi: nuevo panel «Asistente ADI» con herramientas en cuadrícula, «Aplicar mejora» con indicador de proceso, vista previa con cambios resaltados y opciones para aceptar, regenerar o descartar

## v1.5.47 — 2026-10-11 22:30 (UTC-05:00)

Módulo Próximas Entregas

### Nuevas funcionalidades

- Próximas Entregas: módulo propio solo con equipos terminados, resumen por estado de entrega, filtros (estado, técnico, fechas, búsqueda), tarjetas con acciones rápidas y paginación
- Entregas: «Entregar equipo» con confirmación, contacto por WhatsApp, ticket y comprobante desde la tarjeta; aviso interno cuando un equipo queda listo para entregar

## v1.5.46 — 2026-10-11 22:24 (UTC-05:00)

Adi lee la clave de OpenAI y el comprobante se envía desde el servidor

### Nuevas funcionalidades

- Configuración: «Notificaciones automáticas por correo» con correo de prueba al buzón del sistema e historial de envíos con sus errores

### Mejoras realizadas

- Comprobante por correo: el servidor lo envía al guardar la orden, con el nuevo asunto y texto, y el PDF incluye las autorizaciones registradas

### Errores corregidos

- Adi: la clave de OpenAI se había guardado en el servidor con el nombre OPEN_API_KEY y no se leía; ahora se acepta también ese nombre

## v1.5.45 — 2026-10-11 20:05 (UTC-05:00)

Centro de Atención en Tiempo Real

### Nuevas funcionalidades

- Centro de Atención en Tiempo Real: consola de tres paneles con lista de conversaciones y estados reales, conversación con burbujas por autor y panel con el cliente y la orden vinculados
- Atención: vincular una conversación a una orden y su cliente (se sugiere la orden que el cliente menciona), reabrir conversaciones cerradas, pestaña de cerradas e indicador de conexión

### Mejoras realizadas

- Atención: mensajes sin leer, avisos de conversación nueva, acciones con confirmación y textos «Cliente», «Adi» y «Asesor» en lugar de identificadores internos

## v1.5.44 — 2026-10-11 19:58 (UTC-05:00)

Esfera de Adi y mensajes de WhatsApp con número validado

### Nuevas funcionalidades

- Orden: «Mensaje por WhatsApp» con siete mensajes preparados (recepción, diagnóstico, presupuesto, autorización, listo para retirar, recordatorio de pago y seguimiento) que se abren en WhatsApp para revisarlos y enviarlos

### Mejoras realizadas

- Adi: el botón flotante es ahora una esfera holográfica circular, con brillo suave, halo al señalarla y pulsos de luz solo mientras procesa una consulta real

### Errores corregidos

- WhatsApp: el número se normaliza siempre al formato internacional sin duplicar el 593 (09…, +593…, 00593…, con espacios o guiones) y se avisa si falta, está incompleto o es un fijo, en lugar de abrir un enlace inválido

## v1.5.43 — 2026-10-11 19:48 (UTC-05:00)

Autorizaciones de operaciones de riesgo rediseñadas y visibles en el detalle de la orden

### Nuevas funcionalidades

- Orden: el detalle muestra las autorizaciones registradas en la recepción, las operaciones autorizadas una a una y el historial de decisiones

### Mejoras realizadas

- Recepción: la autorización para operaciones que modifican o eliminan datos se elige en tres tarjetas, con operaciones individuales con icono, unidad afectada (tipo, capacidad, partición y descripción) y aceptación expresa propia

### Actualizaciones de seguridad

- Recepción: cada operación de riesgo se guarda por separado y el servidor rechaza operaciones marcadas sin autorización específica o sin aceptación del cliente

## v1.5.42 — 2026-10-11 19:40 (UTC-05:00)

Borradores de Nueva orden en el servidor

### Nuevas funcionalidades

- Nueva orden: los borradores se guardan en el servidor, con las autorizaciones de acceso y el paso donde quedaste; el botón muestra cambios pendientes, guardando, guardado o error, y hay guardado automático opcional

### Mejoras realizadas

- Nueva orden: tarjeta «Borrador disponible» con fecha y resumen, confirmación propia para descartar y aviso antes de reemplazar lo ya escrito o un borrador más reciente de otra sesión

### Errores corregidos

- Nueva orden: el formulario vacío se consideraba con cambios sin guardar por una opción marcada por defecto

## v1.5.41 — 2026-10-11 19:30 (UTC-05:00)

Recepción: autorización de acceso técnico rediseñada y avisos claros

### Mejoras realizadas

- Recepción: autorización de acceso en grupos compactos, alcance sin casillas premarcadas, campo de archivos solo cuando aplica y operaciones de riesgo (reinstalar, formatear, eliminar, restaurar) en un bloque aparte con confirmación propia

### Errores corregidos

- Recepción: el aviso «destructive_action: Registra alcance y confirmación independiente» mostraba un nombre interno; ahora cada requisito se indica junto a su campo con un texto claro

### Actualizaciones de seguridad

- Recepción: el servidor rechaza descripciones vacías o de una palabra («Sí») para archivos autorizados y operaciones de riesgo

## v1.5.40 — 2026-10-11 19:24 (UTC-05:00)

Agenda de citas con el nuevo diseño

### Mejoras realizadas

- Agenda de citas: nuevo encabezado con resumen y «Nueva cita», filtros rápidos en píldoras con contador, buscador y filas con avatar, iconos de equipo y servicio, día de la semana y acciones destacadas

## v1.5.39 — 2026-10-11 19:09 (UTC-05:00)

Alineación del Centro de Operaciones y nuevo panel Atenciones pendientes

### Mejoras realizadas

- Centro de Operaciones: en monitores anchos el contenido se alinea con el borde izquierdo de la barra superior en lugar de quedar centrado; las tarjetas conservan su tamaño
- Inicio: «Atenciones pendientes» con subtítulo, contadores por color que abren el panel, indicador cuando hay clientes esperando y estado vacío

### Errores corregidos

- Inicio: el resumen de mantenimientos decía «Cita confirmada» para citas aún por confirmar

## v1.5.38 — 2026-10-11 19:04 (UTC-05:00)

Citas de Hoy con carrusel, distintivo Nuevo y cancelaciones en rojo

### Nuevas funcionalidades

- Citas de Hoy: con más de tres citas rota grupos de tres cada 8 segundos en orden cronológico, con controles para avanzar y retroceder e indicador de página; se pausa con el cursor, el foco, un diálogo abierto o la pestaña inactiva

### Mejoras realizadas

- Citas de Hoy: distintivo «Nuevo» durante un minuto para las citas recién registradas, y las canceladas se muestran en rojo unos segundos antes de retirarse de la lista

## v1.5.37 — 2026-10-11 18:47 (UTC-05:00)

Citas de Hoy compacto y sincronizado, clima con actualización manual y avisos de cambio

### Mejoras realizadas

- Citas de Hoy: estado vacío compacto en una fila con la próxima cita, máximo tres citas con «Ver todas» y actualización cada 15 segundos, al volver a la ventana y al recuperar conexión
- Clima: hora de la última consulta, botón «Actualizar ahora», actualización al recuperar conexión y aviso discreto cuando cambia la condición o la temperatura varía 4 °C o más
- Nueva Cita: texto de la casilla de avisos con nota secundaria y botón de cierre con respuesta roja

### Errores corregidos

- Inicio: «Agendar cita» abre el formulario interno (que permite agendar para hoy) en lugar de la página pública, que solo acepta fechas desde mañana

## v1.5.36 — 2026-10-11 18:34 (UTC-05:00)

Acciones por cita en la Agenda: editar, cancelar y eliminar con auditoría

### Nuevas funcionalidades

- Agenda: cada cita tiene acciones para ver, editar, reprogramar, cancelar y eliminar. Eliminar (solo administración) retira la cita de la agenda activa y conserva su registro de auditoría

### Mejoras realizadas

- Agenda: confirmación propia al cancelar o eliminar una cita en lugar de la ventana del navegador; las citas canceladas se muestran en rojo

### Errores corregidos

- Agenda: la lista ya incluye las citas de mantenimiento programadas a seis meses

## v1.5.35 — 2026-10-11 18:22 (UTC-05:00)

Órdenes sin condiciones publicadas y vinculación automática de la orden en Mail Pro

### Nuevas funcionalidades

- Mail Pro: al elegir al cliente como destinatario se vincula sola su orden en curso; con varias se elige en un selector y las entregadas nunca se proponen. El servidor valida la orden antes de enviar

### Errores corregidos

- Nueva orden: la falta de condiciones del servicio publicadas ya no impide finalizar; el paso Confirmación lo informa como «Sin condiciones activas» y la orden se registra sin aceptación

## v1.5.34 — 2026-10-11 18:12 (UTC-05:00)

Citas para hoy desde el taller y cita automática del mantenimiento al entregar

### Nuevas funcionalidades

- Al entregar una orden se crea automáticamente la cita del mantenimiento preventivo, pendiente de confirmación, vinculada a la orden, el cliente y el equipo; en día no laborable se propone el siguiente día con horario

### Mejoras realizadas

- Citas de Hoy: estado vacío con la próxima cita y accesos a Nueva cita y Ver agenda; el panel se pone al día con la agenda completa al cargar
- Próximos Mantenimientos: colores según la cercanía de la fecha, barra de avance, estado operativo separado y botón Ver cita cuando ya existe la cita

### Errores corregidos

- Citas de Hoy: el personal ya puede registrar y reprogramar citas para el mismo día; antes el formulario interno solo aceptaba fechas desde mañana y ninguna cita nueva podía aparecer en el panel

## v1.5.33 — 2026-10-11 17:56 (UTC-05:00)

QR del seguimiento para el cliente y firma de correo con fondo claro

### Mejoras realizadas

- Firma corporativa de Mail Pro con fondo claro, tanto en la vista previa como en el correo enviado

### Errores corregidos

- Seguimiento para el cliente: ahora muestra el código QR real del enlace, con descarga, reintento y avisos compactos

## v1.5.32 — 2026-10-11 17:51 (UTC-05:00)

Correos de citas al momento, Citas de Hoy en vivo y campana con aviso

### Nuevas funcionalidades

- Correos de citas al momento por Mail Pro: solicitud recibida, confirmación, reprogramación y cancelación, con plantilla HTML, registro y reintento

### Mejoras realizadas

- Citas de Hoy: filas compactas con estado, contador, sincronización cada 30 segundos y apertura del detalle real
- Campana de notificaciones: oscila una vez con halo azul al llegar un aviso nuevo; el contador no se mueve

### Errores corregidos

- Las pruebas automáticas ya no cargan el archivo de credenciales real

## v1.5.31 — 2026-10-11 17:37 (UTC-05:00)

Comprobante con Políticas de Reparaciones y envío por correo

### Nuevas funcionalidades

- Comprobante de recepción A4 con las Políticas de Reparaciones completas y envío automático por correo al registrar la orden, con registro de cada intento y reenvío desde el detalle

## v1.5.30 — 2026-10-11 17:29 (UTC-05:00)

Correcciones de Nueva Cita y de la validación de órdenes; reserva pública por pasos

### Mejoras realizadas

- Reserva pública de citas en cuatro pasos con acciones siempre visibles, marcas con logotipo y confirmación al salir con datos escritos
- Tipos de equipo «All-in-One» y «Mini PC»; títulos «Detalle de la Orden» y «Agregar seguimiento técnico» con contador; botón de cerrar con realce rojo; prueba de conexión de Adi en Configuración

### Errores corregidos

- Nueva Cita: casilla de autorización de tamaño normal, errores bajo cada campo con foco en el primero, encabezado y pie fijos, y tipo de equipo separado de la marca con su logotipo
- Nueva orden: al finalizar o avanzar se indica el paso, el campo y el motivo exactos en lugar de «Revisa los campos señalados»

## v1.5.29 — 2026-10-11 15:40 (UTC-05:00)

Próximos Mantenimientos automáticos al entregar

### Nuevas funcionalidades

- Próximos Mantenimientos: al entregar una orden se crea al instante la previsión a seis meses, con aviso, filtros, datos completos y «Agendar cita» vinculada a la agenda

### Mejoras realizadas

- Avisos internos de mantenimiento preventivo a 30, 15, 7 y 0 días, una sola vez por plazo

## v1.5.28 — 2026-10-11 15:30 (UTC-05:00)

Adi para redacción y citas con clientes de la base de datos

### Nuevas funcionalidades

- Adi — asistencia de redacción: botón «Mejorar con Adi» en los campos de las órdenes con vista previa, cambios resaltados, aplicar, regenerar y cancelar (requiere configurar la clave del proveedor de IA)
- Agenda: «Nueva cita» registra la reserva eligiendo al cliente desde la base de datos, con horarios realmente disponibles

## v1.5.27 — 2026-10-11 15:20 (UTC-05:00)

Agenda de Mantenimientos de Clientes y confirmación de cierre renovada

### Nuevas funcionalidades

- Agenda de Mantenimientos de Clientes: una sola vista para citas en línea y mantenimientos preventivos, con resumen, lista, día, semana y mes, filtros, detalle de la cita e historial de cambios
- Citas en línea: confirmación automática o manual configurable, servicios administrables, «Mantenimiento correctivo», notificación «Ver cita» y aviso por correo al taller

### Mejoras realizadas

- Confirmación propia al cerrar una orden o ficha con cambios sin guardar, con «Seguir editando», «Guardar borrador y cerrar» y «Descartar y cerrar», y aviso del navegador al recargar
- Identificación por serie: mensaje neutro «Equipo nuevo en tu taller» cuando la serie aún no está registrada

## v1.5.26 — 2026-10-11 14:59 (UTC-05:00)

Campana de notificaciones al extremo derecho

### Mejoras realizadas

- Barra superior: la campana de notificaciones pasa al extremo derecho, con una insignia más discreta y microanimaciones al pasar el cursor

## v1.5.25 — 2026-10-11 14:54 (UTC-05:00)

Fecha del día más legible en el inicio

### Mejoras realizadas

- Inicio: la fecha del día se muestra como etiqueta legible con icono de calendario y el día de la semana destacado

## v1.5.24 — 2026-10-11 14:50 (UTC-05:00)

Separadores finos en la barra superior

### Mejoras realizadas

- Barra superior: separadores finos entre Release, el buscador y el reloj, sin mover ningún componente

## v1.5.23 — 2026-10-11 14:46 (UTC-05:00)

Nuevos tipos de equipo Notebook y Consolas, y Portátil (Laptop)

### Mejoras realizadas

- Tipos de equipo: «Portátil (Laptop)» sustituye a «Computadora portátil» y se añaden «Notebook» y «Consolas»
- Seguimiento de Órdenes: más separación entre el título y el subtítulo

## v1.5.22 — 2026-10-11 14:36 (UTC-05:00)

Buscador de órdenes renovado, identificación automática sin pasos manuales y seguimiento con más contraste

### Mejoras realizadas

- Buscador de órdenes del encabezado: muestra completo el número de orden, lupa y limpiar como botones reales, resultados con cliente, equipo y estado, y navegación con teclado
- Seguimiento de Órdenes: icono principal iluminado, acento de color por proceso en cada tarjeta e iconos de «Procesando» y «En espera de entrega» actualizados

### Errores corregidos

- Se retira «Leer del equipo» de la recepción: la identificación queda automática por número de serie, con acceso a la orden anterior del equipo y a quién confirmó sus datos

## v1.5.21 — 2026-10-11 14:24 (UTC-05:00)

Lectura de datos desde el propio equipo y ficha de identificación con origen

### Nuevas funcionalidades

- Leer del equipo: importa fabricante, modelo, serie, procesador, memoria y disco desde el propio equipo, para cualquier marca y sin servicios externos

### Mejoras realizadas

- Identificación de equipos: mensajes breves, ficha con origen e identificación, quién confirmó cada equipo, aviso de series con marcas distintas y logotipos en su color corporativo

## v1.5.20 — 2026-10-11 14:10 (UTC-05:00)

Enterprise Status Pro, corrección de botones de la nueva orden y ajustes del ticket

### Mejoras realizadas

- Seguimiento de Órdenes con Enterprise Status Pro: un color e icono por estado real, pulso del icono principal al llegar un movimiento nuevo e indicador de sincronización con retraso y error
- Ticket térmico: logo original más pequeño en escala de grises y QR con el número de orden integrado justo debajo del número

### Errores corregidos

- Ficha de cliente abierta desde la orden: «Anterior» vuelve a la orden conservando lo escrito, y «Cambios sin guardar» solo aparece con cambios reales
- Nueva orden: tras guardar ya no queda cargado el cliente anterior ni se reactivan botones que debían seguir bloqueados después de un error

## v1.5.19 — 2026-10-11 13:58 (UTC-05:00)

Identificación de equipos con consulta asistida por fabricante y procedencia de los datos

### Nuevas funcionalidades

- Capa de adaptadores oficiales por fabricante; adaptador de Dell TechDirect listo para activarse con credenciales propias

### Mejoras realizadas

- Identificación de equipos: catálogo de 10 fabricantes con consulta manual asistida en su portal oficial, procedencia de marca y modelo guardada y equipos sin duplicar

## v1.5.18 — 2026-10-11 13:47 (UTC-05:00)

Smart Progress Stepper en la nueva orden de recepción

### Mejoras realizadas

- Barra de pasos de la nueva orden: cada paso cambia de color según la validación real (completado, actual, incompleto, error o pendiente), con iconos y línea de avance por etapas validadas

## v1.5.17 — 2026-10-11 13:39 (UTC-05:00)

Verificación de la serie en la página oficial del fabricante

### Mejoras realizadas

- Identificación por serie: cuando el equipo no está en el historial, explica el motivo y ofrece la página oficial de Dell, Lenovo, HP, Apple y ASUS para verificar la serie

## v1.5.16 — 2026-10-11 13:29 (UTC-05:00)

Ticket térmico con QR de seguimiento, logo y copias; página pública de consulta de la reparación

### Nuevas funcionalidades

- Seguimiento público de la reparación por código QR: enlace aleatorio por orden, sin datos personales y revocable

### Mejoras realizadas

- Ticket térmico con logo original, QR de seguimiento centrado, firma y constancia de recepción, y copias cliente, taller o ambas

## v1.5.15 — 2026-10-11 13:21 (UTC-05:00)

Logotipos de marcas en la ficha del equipo

### Mejoras realizadas

- Logotipos de 21 marcas en la ficha del equipo de la recepción (Dell, HP, Lenovo, ASUS, Acer, Apple, Epson y otras)

## v1.5.14 — 2026-10-11 13:09 (UTC-05:00)

Ficha del equipo con logotipo de la marca en la recepción

### Nuevas funcionalidades

- Ficha del equipo en la recepción con el logotipo de la marca (70 × 70 px) e icono genérico cuando no hay archivo

## v1.5.13 — 2026-10-11 13:04 (UTC-05:00)

Historial de la Orden compacto, seguimiento con textos claros e identificación de equipos por número de serie

### Nuevas funcionalidades

- Identificación inteligente por número de serie en la recepción: reconoce equipos que ya ingresaron al taller y completa marca, modelo y tipo tras confirmar

### Mejoras realizadas

- Historial de la Orden: panel compacto con últimos eventos, ver todos, filtros, detalle expandible y actualización automática
- Seguimiento de Órdenes: cada tarjeta muestra el estado nuevo como título y el estado anterior como detalle

### Errores corregidos

- El historial registra de forma explícita cada cambio de estado, también los hechos al editar la orden, y ya no guarda eventos vacíos «Estado actualizado»

## v1.5.12 — 2026-10-11 12:49 (UTC-05:00)

Avisos de actualización Glass Glow.

### Mejoras realizadas

- Avisos de actualización estilo Glass Glow: toast fino con icono y brillo según el estado (comprobando, actualizado, nueva versión, actualizando y error), con Reintentar, Actualizar ahora y Posponer.

## v1.5.11 — 2026-10-11 12:43 (UTC-05:00)

Seguimiento de órdenes con colores por estado y microanimaciones.

### Mejoras realizadas

- Seguimiento de órdenes con paleta por estado (línea lateral de color), iconos por actividad y efectos discretos al pasar el cursor y al registrarse un movimiento; misma posición y medidas.

## v1.5.10 — 2026-10-11 12:39 (UTC-05:00)

Corrección del título «Centro de Operaciones».

### Errores corregidos

- El título del inicio ahora se escribe «Centro de Operaciones».

## v1.5.9 — 2026-10-11 12:27 (UTC-05:00)

Centro de Actividad, seguimiento de órdenes bajo los indicadores y aviso de versión rediseñado.

### Nuevas funcionalidades

- Centro de Actividad: página nueva con resumen por categoría, pestañas, búsqueda, fecha, filas compactas y panel de detalles; los riesgos de infraestructura permanecen visibles hasta resolverse.

### Mejoras realizadas

- Seguimiento de órdenes reubicado bajo los indicadores: tres últimos movimientos en horizontal, con el cambio real de estado («de X a Y»), responsable y actualización automática.
- Aviso de versión nueva rediseñado (Smart Release): «Nueva versión disponible · Release X · Lista para cargar», con Actualizar ahora, Posponer y contador.
- Indicador Release con icono dinámico por estado: capas, sincronización, flecha de versión nueva, visto de completada y alerta de error.

## v1.5.8 — 2026-10-11 10:36 (UTC-05:00)

Correos devueltos, Centro de Notificaciones compacto por categorías, Estado de actualizaciones y selector múltiple de correo.

### Nuevas funcionalidades

- Mail Pro: detección de correos devueltos y entregas retrasadas analizando los informes de entrega (DSN), con aviso del destinatario afectado y registro único.

### Mejoras realizadas

- Mail Pro: los rechazos del servidor de envío se distinguen (destinatario rechazado, error temporal, rechazo del mensaje) y el envío correcto se informa como «Envío aceptado por el servidor».
- Centro de Notificaciones compacto (Smart Notification Center): mini panel translúcido agrupado por categorías y nueva página «Actividad y notificaciones» con búsqueda, filtros y marcado como leído.
- Tarjeta «Estado de actualizaciones» rediseñada y sincronizada con el indicador Release, con la cuenta regresiva de recarga segura; «Novedades» solo aparece mientras no se haya consultado el historial.
- Mail Pro: selector múltiple compacto con contador y acciones en una fila de altura fija; la lista ya no se desplaza al seleccionar.

## v1.5.7 — 2026-10-11 10:26 (UTC-05:00)

Protección de datos con respaldo diario de la base central y actualización automática segura de las sesiones abiertas.

### Nuevas funcionalidades

- Actualización automática segura: la sesión abierta detecta la versión nueva, muestra una cuenta regresiva de cinco minutos en el indicador Release y se recarga sola solo si no hay trabajo sin guardar; se puede actualizar ahora o posponer.

### Mejoras realizadas

- Ficha de cliente con estado de guardado real (Guardando, Guardado en la nube, Error, Cambios sin guardar) y aviso cuando la instalación usa una base local.
- Centro de Actualizaciones: «Tu sistema está actualizado · Versión: X» con insignia NEW.

### Actualizaciones de seguridad

- Respaldo diario y verificado de la base de datos central, con restauración de prueba y aviso a administración si los respaldos se atrasan.

## v1.5.6 — 2026-10-11 10:12 (UTC-05:00)

Barra de selección de correo con Eliminar siempre visible y aviso para recargar tras una actualización.

### Mejoras realizadas

- Mail Pro: barra de selección con «Eliminar» siempre visible al inicio y el resto de acciones en iconos compactos cuando falta espacio; lista de correos más ancha.
- Si la página quedó abierta con una versión anterior, aparece un aviso para recargar y usar la versión nueva.

## v1.5.5 — 2026-10-11 10:04 (UTC-05:00)

Bandeja de correo estilo Outlook, destinatarios desde Clientes, Centro de Notificaciones flotante y Seguimiento de órdenes.

### Nuevas funcionalidades

- Mail Pro: bandeja estilo Outlook con casillas, selección múltiple, acciones rápidas por mensaje y barra contextual (Leídos, No leídos, Archivar, Mover, Eliminar y menú «Más»), con operaciones reales en el servidor de correo.
- Mail Pro: «Eliminar» mueve a la Papelera con opción «Deshacer»; desde la Papelera se puede restaurar o eliminar definitivamente con confirmación.
- Mail Pro: destinatarios con sugerencias de la base de Clientes, etiquetas, contactos frecuentes y libreta de contactos en Para, CC y CCO.
- Seguimiento de órdenes: línea de tiempo compacta con iconos por proceso, filtros y un historial completo con búsqueda y fechas.

### Mejoras realizadas

- Centro de Notificaciones flotante bajo la campana y avisos más compactos (Micro Notification Premium); ya no cambia el ancho de la página.
- Mail Pro: indicador de conexión real (Conectado, Sincronizando, Reconectando, Sin conexión, Error de autenticación) con reintentos progresivos.

### Errores corregidos

- Mail Pro: la firma corporativa y su logo se ven al leer los correos recibidos; los mensajes HTML se muestran con sus colores sobre fondo claro.
- Mail Pro: el error «Recurso no disponible» al eliminar se debía a un servidor sin reiniciar tras actualizar; ahora el mensaje explica la causa.

## v1.5.4 — 2026-10-11 09:31 (UTC-05:00)

Firma corporativa visible en el redactor de correo, editor con formato y vista previa del mensaje.

### Mejoras realizadas

- Mail Pro: redactor con formato real (negrita, cursiva y listas), vista previa del correo completo y firma en tres columnas: logo original, nombre y cargo, y datos de contacto; preferencias separadas para mensajes nuevos, respuestas y reenvíos.

### Errores corregidos

- Mail Pro: la firma corporativa aparece siempre al abrir «Nuevo mensaje», Responder y Reenviar (se carga desde el servidor al abrir el redactor) y los borradores recuerdan si llevan firma sin duplicarla.

## v1.5.3 — 2026-10-11 09:21 (UTC-05:00)

Nueva orden de recepción técnica con fotos de evidencia, firma corporativa de correo, avisos flotantes bajo la campana y tarjeta «Capacidad del Buzón».

### Nuevas funcionalidades

- Nueva orden de recepción técnica: asistente de cinco pasos con inspección inicial y accesorios por casillas, fotos del equipo como evidencia (arrastrar, cámara, ordenar, foto principal), borrador y resumen con edición por sección.
- Las órdenes muestran sus fotos de recepción en el detalle, con ampliación y opción de añadir más.
- Mail Pro: firma corporativa con el logo original, insertada automáticamente en correos nuevos, respuestas y reenvíos, configurable en «Firmas de correo».

### Mejoras realizadas

- Avisos flotantes bajo la campana con efecto translúcido, animación suave y pausa al pasar el cursor; no desplazan el contenido.
- Mail Pro: tarjeta «Capacidad del Buzón» con barra de color según la ocupación real, estado, detalle y efecto al recibir una medición nueva.

## v1.5.2 — 2026-10-11 08:43 (UTC-05:00)

Mail Pro con almacenamiento en tiempo real, diagnóstico de sonido y borradores sin duplicados.

### Nuevas funcionalidades

- Mail Pro: almacenamiento del buzón siempre al día (cada minuto y al sincronizar), con botón «Actualizar almacenamiento», fuente del dato y conexión opcional a cPanel UAPI de solo lectura.
- Mail Pro: prueba de sonido y notificaciones con diagnóstico del reproductor, aviso en pantalla y aviso de escritorio.

### Errores corregidos

- Mail Pro: al cambiar la cuota del buzón el indicador podía seguir mostrando el valor anterior; ahora explica el motivo técnico cuando no hay datos.
- Mail Pro: reabrir un borrador y guardarlo o enviarlo ya no deja copias duplicadas en Borradores.

## v1.5.1 — 2026-10-11 08:22 (UTC-05:00)

Adi AI rediseñada, chat flotante compacto con atención real de asesores, Mail Pro con avisos de correo nuevo y almacenamiento real, y reloj y clima renovados.

### Nuevas funcionalidades

- Adi AI — Centro de Inteligencia Administrativa: nuevo diseño con estado operativo del taller, conversaciones guardadas por usuario (abrir, buscar, renombrar y eliminar) e indicador de actividad según el estado real de cada consulta.
- Adi AI: sonidos configurables, lectura de respuestas por voz del navegador y dictado opcional con revisión antes de enviar.
- PC-DOCTOR Mail Pro: aviso automático de correo nuevo (emergente, campana y Centro de Notificaciones) sin duplicados, con sonidos configurables y notificación de escritorio opcional.
- Mail Pro: almacenamiento real del buzón informado por el servidor, con alertas al 75 % y 90 %; filtros No leídos, Destacados y Con adjuntos; vista previa de cada mensaje; copia oculta (CCO) y redactor ampliable.

### Mejoras realizadas

- Adi AI: el chat se ajusta a la altura real del navegador y el editor de mensajes es de varias líneas, crece hasta 220 px, envía con Enter y conserva el texto si falla la conexión.
- Chat flotante de Adi rediseñado: ventana compacta, encabezado «Adi · Atención PC-DOCTOR», minimizar y cerrar, editor que crece, contador de mensajes sin leer, sonidos opcionales y repliegue automático ante diálogos, menús y notificaciones.
- Mail Pro rediseñado: tres paneles ajustados a la pantalla, carpetas plegables con iconos unificados, barra de acciones en el lector, sincronización manual y automática con estado visible.
- Reloj y clima del encabezado rediseñados: segundos en vivo con dígitos estables, panel con la fecha completa, iconos del clima animados según la condición real y panel de detalle con sensación térmica, humedad, viento y lluvia prevista.
- Mail Pro: formato básico en el redactor (negrita, cursiva y listas) y preferencias de avisos guardadas en la cuenta.
- El chat de Adi conserva la conversación del cliente durante 30 días en su navegador.

### Errores corregidos

- El chat de Adi muestra el estado real de la atención (Adi, esperando asesor, asesor conectado, finalizada), no duplica solicitudes de asesor y avisa a administración cuando un cliente espera.
- El clima ya no recorta el texto de la condición y, si el proveedor no responde, conserva la última lectura válida marcada como desactualizada.

## v1.5.0 — 2026-10-11 02:50 (UTC-05:00)

Adi administrativa en vivo, indicador Release conectado al registro oficial, botón de Adi compacto y corrección del indicador de carga del acceso.

### Nuevas funcionalidades

- Adi administrativa con indicadores del taller en vivo, conversación con historial, consultas sugeridas y enlaces a cada módulo.

### Mejoras realizadas

- El botón de Adi se recoge a un tamaño compacto y se despliega al acercar el cursor, para no tapar el contenido.
- Indicador «Release» conectado al registro oficial de versiones, con etiqueta de actualización disponible, brillo y barrido de luz al detectarla.

### Errores corregidos

- El botón de iniciar sesión mostraba dos indicadores de carga a la vez; ahora muestra uno solo.

## v1.4.1 — 2026-10-11 02:15 (UTC-05:00)

Etiqueta Smart Release en el encabezado y en el acceso.

### Mejoras realizadas

- Etiqueta «Release» en el encabezado con estado de actualización, aviso de versión nueva y panel con la versión instalada y la publicada.

## v1.4.0 — 2026-10-11 01:55 (UTC-05:00)

PC-DOCTOR Mail Pro, Centro de Configuración y Administración, gestión de cuentas y sesiones, e indicador de versión «Release».

### Nuevas funcionalidades

- Centro de Configuración y Administración con navegación por categorías: perfil, seguridad y sesiones, usuarios y permisos, servicios, políticas, condiciones y estado.
- Cambio de contraseña desde Configuración, cierre de las demás sesiones y activación, desactivación y cambio de rol de las cuentas del equipo.
- Herramienta de pruebas de conexión IMAP y SMTP para PC-DOCTOR Mail Pro (fase 1).
- PC-DOCTOR Mail Pro: correo empresarial integrado con carpetas, lectura segura, redacción, respuestas, reenvío, adjuntos, borradores, búsqueda y vínculo con clientes y órdenes.
- Aviso de correos sin leer en el Centro de Notificaciones y sección de correo en Configuración con pruebas de conexión y firma.

### Mejoras realizadas

- Indicador de versión del acceso con etiqueta «Release» y aviso cuando hay una actualización pendiente.

## v1.3.1 — 2026-10-11 01:14 (UTC-05:00)

Corrige la gestión de solicitudes de cuenta rechazadas.

### Errores corregidos

- Las solicitudes de cuenta rechazadas siguen visibles en Configuración, pueden aprobarse y la persona puede volver a enviarlas.

## v1.3.0 — 2026-10-11 01:00 (UTC-05:00)

Gestión de clientes con importación, solicitud de cuentas, notificaciones por usuario, inicio de sesión rediseñado y Centro de Actualizaciones con comprobación automática.

### Nuevas funcionalidades

- Gestión de clientes: importación desde Excel o CSV con vista previa, detección de duplicados, copia de seguridad e informe; exportación; filtros; ficha con historial técnico y observaciones.
- Solicitud de cuenta desde la pantalla de acceso, con aprobación obligatoria de administración.
- Notificaciones con historial por usuario guardado en el servidor, menú bajo la campana y avisos emergentes con cola, barra de tiempo y pausa al pasar el cursor.
- Historial público de novedades en /novedades y versión del sistema visible en el inicio de sesión.
- Comprobación automática de nuevas versiones al iniciar sesión, una vez por sesión y sin bloquear la carga.

### Mejoras realizadas

- Inicio de sesión rediseñado: tarjeta compacta, encabezado jerárquico, campos y botón uniformes e indicador de carga.
- Verificación «No soy un robot» con nueva presentación y barra de progreso.
- Búsqueda de clientes en la orden por correo y teléfono secundario, con navegación por teclado y aviso de fichas por completar.
- Centro de actualizaciones rediseñado: versión actual destacada, comprobación con estados reales e historial más legible.
- Iconografía unificada con trazos Lucide en la navegación y el centro de actualizaciones.
- Historial de versiones como acordeón compacto con despliegue animado y marca de «Versión actual».
- Centro de notificaciones como panel lateral con recientes y anteriores; la actualización detectada queda registrada hasta instalarse.

### Errores corregidos

- El aviso de campo obligatorio del inicio de sesión ya no aparece antes de intentar enviar el formulario.

## v1.2.0 — 2026-10-10 23:54 (UTC-05:00)

Notificaciones del sistema, Adi renovada, reserva de citas rediseñada, Centro de operaciones reorganizado y aviso de privacidad.

### Nuevas funcionalidades

- Notificaciones del sistema: campana en el encabezado con lo que requiere atención y la actividad reciente, y avisos emergentes al completar acciones o cuando otra persona registra cambios.
- Notificaciones del sistema en un panel lateral: lo que requiere atención, la actividad reciente y las novedades de versión, con sonido opcional, contador en la pestaña y avisos emergentes.
- Aviso al personal cuando entra una cita nueva desde la agenda en línea.
- Aviso de privacidad publicado en /privacidad y enlazado desde la reserva de citas.

### Mejoras realizadas

- Sistema y actualizaciones rediseñado, con barra de comprobación por etapas y textos más legibles.
- Adi con chat rediseñado, respuestas rápidas, indicador de escritura, aviso de mensajes y respuestas basadas en los horarios, servicios y contacto configurados.
- Reserva pública de citas con nuevo título, pasos, secciones numeradas y confirmación con el código de la cita.
- Agenda de citas interna con barra de navegación y configuración ordenada por secciones.
- Historial de versiones con resumen de cambios por versión y botón para expandir todo.
- Centro de operaciones reorganizado: citas de hoy arriba, entregas junto a mantenimientos, indicadores compactos e iconos más acordes a cada estado.
- Indicadores del Centro de operaciones con un color propio por estado.

### Errores corregidos

- La configuración de la agenda de citas ya se guarda; antes el servidor la rechazaba.
- Los servicios de la agenda muestran su estado activo real en la configuración.

## v1.1.0 — 2026-10-10 22:05 (UTC-05:00)

Mejoras de presentación en el Centro de operaciones, el detalle de la orden, los formularios de clientes y órdenes, el encabezado y el icono de la pestaña.

### Mejoras realizadas

- Centro de operaciones con iconos renovados, indicadores con insignia, títulos de panel con icono y acciones de fila más claras.
- Actividad reciente con tipo de evento, tiempo relativo e iconos por tipo.
- Detalle de la orden con estado destacado, avance por fases, selector de estado etiquetado y acciones en cuadrícula en móvil.
- Etiquetas de estado de las órdenes con indicador de color.
- Registro de clientes con resumen completo, pasos completados marcados y acceso directo a la ficha existente cuando la identificación ya está registrada.
- Nueva orden con opciones de autorización más claras.
- Encabezado con el logotipo original más grande y mejor alineado con el título y el subtítulo.
- Icono oficial de PC-DOCTOR S.A. en la pestaña del navegador para todas las páginas.

### Errores corregidos

- El detalle de la orden muestra el nombre del tipo de equipo y la fecha de entrega con formato.
- El asistente de nueva orden ya no conserva el aviso de error al cambiar de paso.
- El registro de clientes ya no marca como erróneos los campos de ubicación que aún están deshabilitados.
- Los nombres de provincias, cantones y parroquias que empezaban en minúscula (El Oro, Los Ríos, La Troncal…) se muestran con mayúscula inicial.

## v1.0.0 — 2026-10-10 21:27 (UTC-05:00)

Primera versión registrada de Órdenes Pro. Reúne las funciones disponibles en esta fecha; el control de versiones comienza aquí.

### Nuevas funcionalidades

- Recepción de equipos y órdenes de servicio con comprobante, ticket térmico, etiqueta y código QR.
- Registro de clientes y equipos con búsqueda y filtros.
- Centro de operaciones con órdenes que requieren atención, actividad reciente y reportes por estado.
- Agenda de citas pública y agenda de mantenimientos.
- Asistente Adi y centro de atención en vivo.
- Módulo «Sistema y actualizaciones» con versión instalada, historial de versiones y registro de cambios.

### Mejoras realizadas

- Inicio de sesión con foco inicial, aviso de Bloq Mayús y mensajes de error destacados.
- Clima del encabezado en una sola línea y separación corregida en Configuración.
- Longitud mínima de contraseña configurable desde 6 caracteres.

### Errores corregidos

- El formulario de nueva orden ya no avisa de datos sin guardar cuando está vacío.
- La página pública de condiciones cubre toda la pantalla con el fondo corporativo y tiene icono.
- El botón «Acceso al sistema» de la agenda pública usa los colores del panel.

### Actualizaciones de seguridad

- Verificación «No soy un robot» en el inicio de sesión, comprobada en el servidor.
- Bloqueo temporal tras intentos fallidos, protección CSRF y sesiones privadas por rol.
