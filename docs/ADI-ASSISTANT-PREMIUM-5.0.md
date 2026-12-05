# ADI Assistant Premium 5.0

Órdenes Pro v1.25.3. El 5 de diciembre de 2026 se recibió autorización expresa para publicar esta versión, después de que pasaron las 35 pruebas de la candidata.

## Auditoría y alcance

La revisión previa identificó el asistente administrativo de solo lectura, el historial por usuario, el motor de alertas de ADI Executive, las verificaciones de Privacy Guard, la voz local y remota, y las conversaciones de WhatsApp aisladas por identificador HMAC del remitente. También identificó el webhook firmado de Meta, la idempotencia por ID de mensaje, el proceso de atención humana, la agenda y los presupuestos oficiales. La implementación amplía esas rutas y conserva el tema corporativo y el logotipo de la aplicación.

## Archivos modificados

| Archivo | Cambio |
| --- | --- |
| `local/static/app.js` y `local/static/app.css` | Encabezado compacto y diez estados accesibles. Respiración, ondas, pausa al ocultar la ventana y movimiento reducido. Voz local por defecto, opción remota y revocación de dictado. Alertas agrupadas, vínculos a registros y restauración de paneles abiertos. |
| `local/adi_exec.py` | Enlaces a órdenes, documentos fiscales, citas y clientes en los casos con identificadores registrados. Alertas de licencias entregadas con vencimiento cercano o reciente y sin renovación registrada. |
| `local/app.py` | Minimización del texto y ocultación de credenciales e identificaciones antes de la síntesis remota, incluida la vista previa del saludo. Auditoría de la solicitud administrativa sin copiar el texto. |
| `local/adi.py` | Respuesta de agenda de WhatsApp basada en disponibilidad registrada. La cita se confirma en el formulario oficial. La respuesta respeta el idioma elegido. El chat web conserva la consulta de disponibilidad y abre el formulario integrado ante una solicitud directa. |
| `local/whatsapp_identity.py` | Las solicitudes por «mi presupuesto» y «mi cotización» entran en la misma verificación de titular que una orden. |
| `local/whatsapp_adi.py` | Los fallos al generar o entregar una respuesta automática dejan el mensaje en la conversación y derivan el caso a atención humana, si está disponible. |
| `local/tests/test_adi_assistant_premium_ui.py`, `test_adi_executive.py`, `test_adi_voice_remote.py`, `test_appointments_adi.py` y `test_whatsapp_handoff.py` | Cobertura de interfaz, enlaces, privacidad de voz, agenda y atención humana. |
| `local/data/releases.json` y `CHANGELOG.md` | Registro local de la v1.25.3 con conservación de la v1.25.2. |

## Operación y migraciones

No hay migraciones nuevas. Se utilizan el historial y la auditoría de ADI, los expedientes, las licencias, la agenda, los documentos fiscales y la cola oficial de WhatsApp. Las operaciones financieras permanecen en sus módulos autorizados y con sus confirmaciones existentes. El asistente administrativo sigue siendo de solo lectura.

El monitor actualiza cada 30 segundos cuando la página está visible. Las alertas se reutilizan durante un minuto y conservan la última lectura exitosa si falla la consulta. Los estados de descanso y sueño afectan a la presentación. Las tareas programadas existentes y el webhook se ejecutan independientemente de la ventana. La candidata no incorpora un nuevo trabajador persistente para todas las alertas ni reenvía automáticamente mensajes de resultado incierto.

## Validación

- Regresión de 44 pruebas de ADI Executive, finanzas, voz, Privacy Guard, WhatsApp e identidad pública.
- Regresión adicional de 32 pruebas de libSQL simulado, Privacy Guard, agenda y proformas con WhatsApp.
- Chromium a 320, 390, 768 y 1366 px con datos ficticios. Se comprobó el encabezado sin desbordamiento, teclado, foco, Escape, movimiento reducido, voz remota desactivada al inicio y continuidad del monitor durante el sueño visual y restauración del botón de escucha cuando falla la síntesis remota y no hay voz local.
- Verificación adicional de 35 pruebas de los módulos modificados, incluidas las de Chromium para ADI, y 5 pruebas de identidad visual pública. La prueba específica de agenda volvió a pasar tras el ajuste de idioma y formulario.
- Comprobaciones de sintaxis de JavaScript, compilación de Python y `git diff --check`.

Queda pendiente validar el micrófono y la síntesis con hardware real, las entregas con una cuenta autorizada de Meta y el rendimiento sostenido bajo carga de producción. La verificación local usa bases temporales y servicios simulados.
