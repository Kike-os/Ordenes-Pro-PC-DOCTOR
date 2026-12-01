# WhatsApp Business Center 4.1 — ADI Smart Template Automation 4.1

Ventana única de WhatsApp Business para citas, órdenes (avisos y enlace de seguimiento) y proformas. Sustituye las cuatro ventanas anteriores.
**La imagen de referencia del encargo no se recibió**: el diseño sigue las medidas y reglas escritas.

## Interfaz

`waCenter(módulo, id, opciones)` en `local/static/app.js`, estilos acotados a `.wac-dialog`: 840 px, hasta el 85 % del alto, selector de 38 px, botones de 36 px,
encabezado y pie fijos, historial plegado. Solo se elige el **tipo de mensaje**; no hay selector de plantilla. La vista previa cambia al elegir.

## Motor

`local/whatsapp_center.py`, ruta `POST /api/whatsapp/center` (`preview`, `status`, `send`). No es otra integración: los envíos los hacen los módulos existentes
(`appointment_whatsapp`, `smart_link_whatsapp`, `proforma_whatsapp`, cola de `whatsapp_business`). Meta se consulta en un solo punto: `template_catalog`.

- Plantilla según módulo y tipo: la propia o la asignada en Configuración → WhatsApp Business. Debe estar APROBADA, en el idioma configurado, de utilidad y con las
  variables exactas. La plantilla general solo se usa en los avisos que la tienen asignada; nunca en pagos, licencias ni tipos sin aviso equivalente.
- Sin plantilla: «No existe una plantilla aprobada disponible para este tipo de mensaje» y envío deshabilitado. No se inventan plantillas.
- Solo se ofrecen los tipos ciertos para la situación real (estado de la orden, presupuesto, repuesto, saldo, pago confirmado, licencia).
- `mark` es la huella de lo que se ve. Al enviar se vuelve a resolver todo; si cambió la plantilla, las variables o el número, no se envía.
- Una variable sin dato impide la vista previa y el envío.

## Tipos nuevos (solo manuales)

Anticipo o depósito, recordatorio de pago, confirmación de pago, entrega y renovación de licencias. Usan importes y licencias reales de la orden y **exigen su propia
plantilla**, que administración asigna cuando Meta la apruebe. Se añaden al catálogo de avisos; no se envían solos.

## Autorización e historial

Autorizado, Sin autorización, Autorización revocada y Pendiente de verificación (número no válido o autorización de otra ficha). Se puede ver la vista previa, no enviar.
El motor nunca concede ni cambia la autorización. El historial muestra estados reales; la plantilla, el idioma, los datos y el identificador de Meta solo viajan a administración.

## Fuera de alcance

Los accesos de contacto manual que abren la aplicación del personal (ficha del cliente, licencias, seguimiento escrito a mano) no son envíos por WhatsApp Business y no cambian.

## Pruebas

`test_whatsapp_center.py`, `test_proforma_whatsapp.py`, `test_smart_link_center.py`, `test_appointment_premium_ui.py` (1280, 768, 390 y 320 px). Meta simulada.
