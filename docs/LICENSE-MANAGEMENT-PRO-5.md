# License Management Pro 5.0 — auditoría y progreso

Rama `license-management-5`, desde v1.10.0. Sin publicar: exige auditoría final y autorización expresa. La planificación detallada de las fases 0–10 no se ha recibido; el plan de abajo es una propuesta.

## Fase 0 — Auditoría (30/11/2026)

Alcance: `licenses.py`, `license_control.py`, `license_sales.py`, `license_mail.py`, `license_pages.py`, `license_card_pdf.py`, rutas de `app.py`, `licenses.js`, migraciones 062–108 y nueve suites (65 pruebas, 0 fallos). Las comprobaciones usaron una base temporal y datos ficticios.

### Ya existe (conservar, no duplicar)

- Credenciales cifradas con autenticación y clave del servidor; huella para duplicados y búsqueda.
- Solo administración; costos ocultos; consultas de credenciales en el historial y cierre a los 60 s.
- Incidencias inmutables y reemplazo atómico que hereda cliente, orden, venta y entrega sin crear otra venta; la anterior queda anulada.
- Ventas con reserva atómica, pagos que se anulan sin borrarse, entrega única por licencia.
- Enlace privado (solo huella, 72 h) con identificación completa, código de seis dígitos por correo y bloqueo a los cinco fallos.
- Renovaciones, avisos, exclusiones, expediente, equipos, reportes y alertas.

### Defectos confirmados

| N.º | Gravedad | Hallazgo | Evidencia |
| --- | --- | --- | --- |
| 1 | Alta | Repetir la misma solicitud de venta registra dos ventas y reserva dos claves | Dos respuestas 201, total duplicado |
| 2 | Alta | Repetir «Asignar o entregar» entrega dos licencias | Dos respuestas 200, dos unidades entregadas |
| 3 | Alta | Revelar credenciales no exige motivo, no tiene límite y no avisa a Privacy Guard | 12 consultas seguidas aceptadas, 0 alertas |
| 4 | Media | El portal privado calcula los días con la fecha del servidor (UTC): de 19:00 a 24:00 de Ecuador adelanta un día | `verify_code` llama a `card` sin fecha |

La interfaz desactiva los botones al enviar; los defectos 1 y 2 aparecen con reintentos de red o dos pestañas.

### Por comprobar

- Pagos repetidos: el intento de comprobación usó un formato no válido y no demuestra nada.
- Adaptador remoto (Turso) bajo concurrencia.

### No existe

- Garantía por licencia (vigencia, cobertura y casos), distinta de la incidencia.
- Motivo y alertas en la bóveda; aviso al cliente tras una sustitución.
- Consulta de «Mis licencias» en el portal del cliente.
- Validación en segundo plano que reúna incoherencias de venta, entrega y garantía.

## Plan propuesto

1. Corregir los defectos 1–4 y comprobar los pagos (sin migración).
2. Secure License Vault 2.0: motivo, límite y alertas.
3. License Recovery Center 2.0: garantías y casos con migración aditiva, sin ventas ni cobros.
4. Secure License Delivery 3.0 y correos con enlaces seguros.
5. Customer License Portal 3.0, sin credenciales en listados.
6. ADI License Intelligence 5.0 en segundo plano.
7. Rediseño compacto, pruebas completas y documentación.

## Paso 1 — Defectos 1–4: corregido en la rama

- Ventas, entregas y pagos aceptan `request_key`; repetir la solicitud no duplica. Una entrega repetida responde 409 porque su enlace privado solo existe en la primera respuesta. Las solicitudes sin clave se comportan como antes.
- Revelar credenciales exige motivo (10–300), se limita a 20 por hora y persona, y abre una alerta de Privacy Guard desde la tercera consulta de la misma licencia en 24 horas (requiere la migración 137). Los secretos escritos en el motivo se enmascaran.
- El portal privado usa la fecha de Ecuador.
- Sin migración. Pruebas: `test_license_management_5.py`.

La descarga de archivos de licencia y el PDF privado conservan su control anterior (registro y confirmación); el motivo se añadirá en Secure License Vault 2.0.

## Paso 2 — Secure License Vault 2.0: en la rama

Motivo obligatorio y límite también en la descarga de archivos y en el PDF privado.

## Paso 3 — License Recovery Center 2.0: en la rama

- Decisión de administración (30/11/2026): garantía de **12 meses** para el cliente. La cobertura es una propuesta (`license_warranty.DRAFT`) que solo rige cuando administración la publica.
- Migración 139 aditiva. Políticas y garantías no se modifican ni se eliminan; un caso se decide una sola vez.
- Dura lo mismo que la licencia, hasta 12 meses: desde la primera activación (o la entrega mientras no se active) y nunca más allá del vencimiento. El reemplazo no la reinicia.
- Al publicar, administración puede cubrir también las licencias ya entregadas, desde su fecha real; sin fecha registrada no se crea garantía.
- Aprobar un caso reemplaza en la misma operación, sin venta, pago, entrega nueva ni movimiento de caja. Sin existencias no cambia nada.
- Pendiente: avisar al cliente del reemplazo y renovar su enlace privado.
- Corregido: desborde del expediente a 320 y 390 px, y la prueba intermitente del ticket térmico.

## Siguiente tarea exacta

Secure License Delivery 3.0: aviso al cliente tras una sustitución y correo corporativo con enlace seguro (sin credenciales).
