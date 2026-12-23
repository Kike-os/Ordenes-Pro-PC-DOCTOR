# Customer Care Center Premium 6.0 — Intelligent Human Takeover & Auto-Close

Pedido del 23/12/2026. Rama `customer-care-60` desde v1.30.15 (98a6516). Sin publicar.

## Fase 0 · Auditoría (causas reales, revisadas en el código)

| # | Síntoma | Causa confirmada en el código | Archivo |
|---|---|---|---|
| 1 | ADI y el asesor responden a la vez | El modo `human` se comprueba **solo al recibir** el mensaje. ADI genera la respuesta (segundos, IA externa) y la envía **sin volver a comprobar** si un asesor tomó la conversación entretanto. | `whatsapp_adi.py` (`handle`, bloque `BEGIN IMMEDIATE` previo al envío) |
| 2 | ADI sigue respondiendo aunque el gerente contestó | Las respuestas escritas **desde la app de WhatsApp Business del teléfono** no llegan a Órdenes Pro (no se procesan los ecos de mensajes enviados): el sistema no sabe que hubo intervención humana. Desde el panel sí se activa el modo humano (`live_support.act('reply')`). | `whatsapp_adi.py`, webhook |
| 3 | Barra de cierre al 100 % sin cerrar | a) Si el último mensaje es del cliente, la sesión queda «Esperando respuesta del personal» y la barra se dibuja **congelada al 100 %** (`liveTimerPaint`). b) El barrido general solo corre con las tareas diarias de estabilidad (06:00 y 22:00 UTC); `/api/cron/live-support` existe pero **no está programado** en `vercel.json`. Una sesión vencida solo se cierra al abrirla o al recibir actividad; mientras tanto el listado muestra «Cierre pendiente hace…». c) Con el cierre automático desactivado (`enabled: false`, valor por defecto) nunca se cierra nada. | `support_sessions.py`, `static/app.js`, `vercel.json` |
| 4 | Conversaciones esperando más de 100 horas | Protección correcta pero sin salida: cuando el último mensaje es del cliente nunca se cierra (la inactividad es del personal). Si nadie responde, queda abierta indefinidamente; no hay reconciliación ni recordatorio al personal. Incluye mensajes recuperados del límite mensual. | `support_sessions._waiting_on_staff` |
| 5 | «Límite mensual de seguridad de respuestas ADI alcanzado» | Límite interno fijo `MAX_MONTHLY_ADI_REPLIES = 300` que cuenta **toda** respuesta automática del mes (también las que no usan IA: verificación de identidad, confirmaciones de transferencia, privacidad) **y las fallidas**. Además hay otro límite de 500 mensajes salientes que suma avisos de órdenes y respuestas. No es una cuota de OpenAI ni de Meta. No es configurable desde el panel. | `whatsapp_business.py` |
| 6 | Reaperturas repetidas | Tras un cierre, cualquier mensaje del cliente (incluido «Gracias» o un emoji) reabre la conversación **siempre en modo ADI** (`_conversation`), aunque la consulta anterior estuviera con un asesor; luego ADI responde y vuelve a empezar el ciclo. | `whatsapp_adi._conversation`, `support_sessions.activity` |
| 7 | Asesor desasignado | Cuando un caso ya cerrado recibe un mensaje nuevo, `whatsapp_handoff.request` crea otro caso y pone `assigned_to=NULL`: la conversación pasa de «Con asesor» a «Esperando asesor». | `whatsapp_handoff.request` |
| 8 | Respuestas duplicadas | El registro por `wa_message_id` es idempotente (Meta reintenta sin duplicar). El riesgo real de duplicado es el caso 1 (ADI + asesor). | — |

Pendiente de datos reales (solo visibles en producción, no se consultan desde aquí): estado `enabled` del cierre automático, contadores del mes y número de conversaciones abiertas con más de 100 h.

## Plan por fases (cada una se publica solo con autorización)

1. **Servidor:** silencio real de ADI con nueva comprobación antes de enviar; reapertura respetando la atención humana; no desasignar al asesor; barrido frecuente con tarea programada; límites diferenciados y visibles; reconciliación segura de conversaciones bloqueadas (sin borrar ni cerrar solicitudes humanas).
2. Máquina de estados (conversación / responsable / temporizador), temporizador real sin barra al 100 %, recordatorio a los 30 min y cierre a los 60 min configurables, filtros con contadores.
3. Rediseño en tres columnas y barra de acciones según el estado.
4. Conocimiento de ADI, sugerencias privadas para el asesor y Customer Care Control Center.

## Fase 1 · Servidor (rama, sin publicar)

- **Human Takeover:** ADI guarda quién atendía la conversación al empezar a generar y lo vuelve a leer dentro de la transacción exclusiva que marca «enviando» (WhatsApp) o antes de publicar (chat web). Si un asesor respondió, tomó o cerró la conversación, la respuesta no sale: queda como **sugerencia privada** (`visibility='internal'`) y se registra `adi_silenciada`. La respuesta manual registra `atencion_humana` (usuario, fecha y hora).
- **Reapertura:** con una solicitud humana abierta, la conversación cerrada vuelve al personal (a quien la aceptó), nunca a ADI. Sin solicitud, empieza con ADI.
- **Agradecimientos:** «Gracias», «Listo», «Entendido» o solo emojis tras el cierre se guardan sin reabrir ni responder.
- **Asesor asignado:** un caso nuevo ya no desasigna al asesor que lleva la conversación.
- **Barrido:** el listado del Centro de Atención aplica los cierres vencidos (máximo cada 15 s); la barra ya no queda al 100 % cuando el cierre está suspendido (muestra el motivo).
- **Reconciliación segura** (Configuración del centro → Conversaciones bloqueadas): simulación primero y palabra RECONCILIAR para aplicar. Clientes esperando más de 24 h con ADI y sin solicitud → pasan al personal; sesiones vencidas sin cliente esperando → se cierran con su hora exacta. No borra mensajes ni cierra solicitudes humanas.
- **Privacidad:** las notas internas ya no viajan a la IA como historial, ni pueden aparecer en la respuesta del chat web ni leerse por voz.
- Pruebas: `tests/test_customer_care_60.py` (10 escenarios).

### Programador externo (cierre con el navegador cerrado)

La ruta `/api/cron/live-support` ya existe y solo responde con la clave `CRON_SECRET` del servidor (no se cambia ni se muestra).

1. Crear una cuenta en un programador gratuito (por ejemplo cron-job.org).
2. Nueva tarea: URL `https://ordenes-pro.ecuadorpcdoctor.com/api/cron/live-support`, método GET, cada 1 minuto.
3. Encabezado `Authorization` con el valor `Bearer ` seguido de la clave `CRON_SECRET` configurada en Vercel.
4. Respuesta esperada: `{"ok": true, "closed": N, "warned": N}`. Sin la clave correcta responde 404.
5. Activar el cierre automático en el Centro de Atención (Configuración) si todavía no lo está.

### Reversión

Revertir el commit de la versión con `git revert` y publicar; no hay migraciones ni cambios de datos (la reconciliación solo se ejecuta si un administrador la confirma).
