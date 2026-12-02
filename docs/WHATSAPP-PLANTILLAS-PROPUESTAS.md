# Plantillas de WhatsApp propuestas (pagos y licencias)

**Propuestas, no presentadas.** Administración las presenta en Meta (WhatsApp Manager → Plantillas), categoría **Utilidad**, idioma **Español (es)**, y al quedar **Aprobadas** las asigna en Configuración → WhatsApp Business al aviso indicado. Hasta entonces la ventana de WhatsApp Business muestra «No existe una plantilla aprobada disponible para este tipo de mensaje» y no envía.

Cada plantilla usa exactamente tres variables, en este orden (el sistema las completa con datos reales de la orden):
`{{1}}` nombre del cliente · `{{2}}` número de orden · `{{3}}` importe o nombre de la licencia.

| Aviso en Órdenes Pro | Nombre sugerido | Cuerpo |
|---|---|---|
| Solicitud de anticipo o depósito | `pcdoctor_anticipo_solicitado_v1` | Hola {{1}}, para continuar con el servicio de su orden {{2}} es necesario registrar el anticipo de {{3}}. Puede consultar las cuentas autorizadas y adjuntar el comprobante desde su enlace de seguimiento. PC-DOCTOR S.A. nunca solicita contraseñas ni códigos bancarios. |
| Recordatorio de pago | `pcdoctor_pago_recordatorio_v1` | Hola {{1}}, le recordamos que su orden {{2}} tiene un saldo pendiente de {{3}}. Si ya realizó el pago, por favor ignore este mensaje o envíenos el comprobante. |
| Confirmación de pago | `pcdoctor_pago_confirmado_v1` | Hola {{1}}, registramos su pago de {{3}} en la orden {{2}}. Gracias por su confianza en PC-DOCTOR S.A. |
| Entrega de licencias | `pcdoctor_licencia_entregada_v1` | Hola {{1}}, su licencia {{3}} de la orden {{2}} fue entregada. Si necesita ayuda con la activación, responda a este mensaje. |
| Renovación de licencias | `pcdoctor_licencia_renovacion_v1` | Hola {{1}}, su licencia {{3}} de la orden {{2}} está próxima a vencer. Responda a este mensaje si desea renovarla. |

Ejemplos para Meta (datos ficticios): {{1}} = «María», {{2}} = «PCD-20261201-0001», {{3}} = «$45,00» o «Antivirus 1 año».

## Dónde se usa cada acceso (v1.17.0)
- **WhatsApp Business** (plantilla aprobada, confirmación, historial y sin duplicados): citas, recibos de pago de la orden (confirmación de pago), licencias vinculadas a una orden (renovación), comunicación de la orden y presupuestos/proformas.
- **Abrir chat manual** (`wa.me`, solo abre la conversación; Órdenes Pro no puede confirmar el envío): ficha y listado de clientes, facturas, recordatorio de mantenimiento preventivo y texto libre de la orden. Meta no permite texto libre fuera de las 24 h posteriores al último mensaje del cliente, por eso no se reemplazan.
