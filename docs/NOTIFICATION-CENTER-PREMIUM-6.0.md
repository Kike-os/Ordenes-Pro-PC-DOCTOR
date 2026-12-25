# Notification Center Premium 6.0 · Enterprise Compact

Evolución del sistema de notificaciones existente (ADI Notification Intelligence 3.0 y Smart Notification Engine). Se conservan el panel lateral, el historial, las lecturas por persona, los avisos ocultos y el ciclo de vida de las alertas: leer una alerta no la resuelve; solo se resuelve cuando su causa desaparece.

## Campana
- Botón de 36 × 36 px con icono SVG y contador de hasta «99+».
- El color sigue la prioridad pendiente más alta:

| Estado | Color |
|---|---|
| Normal | Plateado |
| Información | Azul |
| Advertencia | Ámbar |
| Crítico | Rojo |
| Confirmación | Verde |
| ADI | Violeta |

- La animación de campana se reproduce una sola vez por evento nuevo y se desactiva con movimiento reducido.

## Barra en vivo
- Mide 34 px y usa texto de 13 px. Va debajo de la cabecera, dentro del flujo de la página: empuja el contenido y nunca lo tapa.
- Indicador de conexión: verde «En vivo» o ámbar «Reconectando…».
- Rota las novedades reales cada 5 s y se pausa con el cursor o el foco.
- Botones anterior y siguiente, contador, acceso directo al registro, «Historial» y minimizar o expandir.
- Se oculta sola cuando no hay novedades. El minimizado se guarda en la cuenta (`live_min`).
- Cuando la barra muestra una novedad, ya no se repite en la franja superior.

## Historial (Centro → Notificaciones)
- Vista independiente: los indicadores del centro de pendientes no aparecen delante.
- Pestañas:
  - **Todas** y **Sin leer**.
  - **Críticas** y **Advertencias**.
  - **Activas**: alertas sin resolver, aunque estén leídas.
  - **Resueltas**.
  - **Archivadas**: los avisos ocultos, con «Volver a mostrar». Sustituye al antiguo diálogo «Ver ocultas».
- Buscador y filtros por categoría, prioridad, fecha y orden en una sola fila.
- Marcar como leída una por una o todas a la vez.
- Filas compactas de 52 px.

## Avisos nuevos por módulo
Están en `local/notification_sources.py`. Son de solo lectura y solo para administración. Si una tabla aún no existe en una instalación, esa fuente se omite sin afectar a las demás.

| Clave | Situación | Categoría |
|---|---|---|
| `inventory-low` | Artículos agotados o bajo el mínimo (`inventory.alert_count`) | Inventario |
| `cash-open` | Caja abierta hace más de 14 h | Caja |
| `cash-difference` | Cierres con diferencia en los últimos 7 días | Caja |
| `invoice-rejected` | Facturas rechazadas por el SRI (30 días) · prioridad crítica | Facturación electrónica |
| `invoice-waiting` | Facturas sin autorización pasadas 2 h | Facturación electrónica |
| `invoice-provider` | Errores de AZUR sin un reintento correcto posterior (7 días) | Facturación electrónica |
| `sales-overdue` | Pedidos de venta con la fecha prevista vencida | Ventas |
| `login-failures` | 10 o más accesos fallidos en la última hora | Seguridad |
| `privacy-alerts` | Alertas de Privacy Guard abiertas | Seguridad |

Licencias, respaldos, citas, presupuestos, WhatsApp, correo, órdenes, seguimientos y actualizaciones ya estaban cubiertos.

## Tiempo real
- **Sin SSE ni WebSocket.** Las funciones de Vercel duran como máximo 30 s y cada conexión abierta consume tiempo facturable.
- **Consulta liviana cada 30 s** con la pestaña visible.
- **Reintentos escalonados** de 5 a 60 s y reconexión con los eventos `online` y `offline`.
- **Canal entre pestañas** (`BroadcastChannel`): la pestaña que consulta comparte el resultado. Las demás no repiten la consulta, el sonido ni el aviso. Las lecturas se propagan al instante.
- **Recuperación tras una desconexión:** la siguiente consulta trae todo lo pendiente desde el servidor y cada novedad se anuncia una sola vez.
- **Notificaciones de escritorio:** opcionales y con el permiso del navegador. Se usan solo con la pestaña inactiva y la etiqueta por aviso evita repeticiones.
- **Web Push:** no se activó. Requiere claves nuevas en Vercel y enviar contenido a servicios externos, por lo que necesita autorización.

## Sonidos
- Seis tipos: información, pago confirmado, mensaje recibido, advertencia, alerta crítica y actualización del sistema.
- Volumen de 0 a 100 %, tipos silenciables y botón de prueba por tipo. Todo se guarda en la cuenta (`volume`, `mute`, validados en el servidor).
- Un solo sonido por lote de avisos, el del tipo más importante, con al menos 6 s entre sonidos aunque haya varias pestañas.

## Pruebas
- `local/tests/test_notification_center_60.py`: fuentes, permisos, tablas ausentes, preferencias, barra, minimizado, historial, archivadas, sincronización entre pestañas, reconexión y ausencia de duplicados.
- Se actualizaron:
  - `test_notifications_3`: preferencias nuevas;
  - `test_notifications_3_ui`: las pestañas se llaman Activas y Resueltas.

## Campana Inteligente Premium 5.0 (sobre 6.0)

- **Color por evento:** crítico (rojo), advertencia o rechazo (ámbar), confirmación o pago (verde), mensaje o información (azul), ADI (violeta). La campana conserva el color del pendiente de mayor prioridad y vuelve a gris cuando no queda ninguno.
- **Mensajes de clientes:** aviso «Mensaje nuevo de cliente» por cada conversación ya vista que recibe mensajes nuevos (las nunca vistas siguen en «conversaciones nuevas»). Abre `#live?conversation=ID`. No incluye el texto del mensaje. Desaparece al abrir la conversación en Atención en vivo.
- **Un solo sonido por evento:** registro `ordenes-pro:avisos:sonados:<usuario>` en `localStorage` (claves de evento, 48 h, máximo 400). Aunque varias pestañas reciban el mismo evento por separado o se recargue la página, suena una vez.
- **Pendientes tras cerrar sesión:** la lectura se guarda por usuario en el servidor y los avisos se derivan de datos reales, por eso siguen pendientes al volver a entrar.
- Ya existentes desde 6.0: campana de 36 × 36 px, contador hasta 99+, balanceo suave (sin animación con movimiento reducido), volumen, silencio por tipo, prueba de sonido y panel lateral que reserva su espacio sin tapar las órdenes.
