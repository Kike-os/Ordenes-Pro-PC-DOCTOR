# ADI Financial Management 5.0 — Enterprise Premium Edition · Seguimiento

Rama `fin-50`, creada desde la v1.19.0 (`3d155ed`); se rebasa sobre la v1.20.0 cuando se publique Licencias Pro 5.0 (Entregas B a D).
**No se publica sin autorización administrativa.** Pruebas con base temporal y transportes simulados de AZUR, SRI, DATAFAST y WhatsApp.

**Imágenes de referencia:** el pedido menciona «imágenes adjuntas» (interfaz y cierre de caja), pero **no llegaron**. La Fase 2 y el
rediseño de Caja las necesitan; mientras tanto se trabaja en lo funcional y se sigue la identidad visual vigente (`docs/IDENTIDAD-VISUAL.md`).

## Fase 1 — Auditoría (02/12/2026)

Versión activa: **1.19.0** en producción (verificada). La 1.20.0 está en su suite final. Git: `main` limpio salvo guiones locales sin
seguimiento (`local/_*`, `local/run_*`), que no se tocan. Ambiente tributario del servidor: **pruebas** (la emisión real sigue desactivada).

### Ya existe: se conserva y se amplía (no se duplica)

| Área del pedido | Existente | Dónde |
|---|---|---|
| Menú de Facturación agrupado | Ventas, Cartera ADI, Administración y Configuración (20 secciones) | `static/app.js` `invoiceGroups` |
| Panel general | Panel de facturación con indicadores e informes | `invoice_reports.py`, `adi_exec.py` |
| Facturación electrónica con AZUR | Borrador, emisión, envío a AZUR, consulta, PDF/XML, anulación y reproceso con idempotencia; defensa contra ambiente distinto | `invoicing.py`, `azur_invoicing.py`, `azur_client.py` |
| Anticipos | Tabla `advances` (código, cliente, proforma, método, cuenta, referencia, importe, sesión de caja, clave de solicitud única, anulación con motivo; no se modifica ni se borra por disparadores). Se aplican a la factura de su proforma sin cobrarse dos veces. Recibo PDF | migración 077, `invoicing.py`, `app.py` |
| Anticipo exigido en órdenes | Condiciones de pago por presupuesto y anticipo requerido | `payment_delivery.py` |
| Notas de crédito | Total o parcial por partida, motivo obligatorio, límite acreditable (no se acredita dos veces), devolución al inventario, numeración tipo 04 y XML sin firmar. **Solo ambiente de pruebas; no se envía a AZUR** | `credit_notes.py`, migración 077 |
| Caja por sesiones | Apertura con conteo por denominaciones, ingresos y egresos, arqueo, cierre definitivo, fondo del siguiente turno, revisión de diferencias, ajustes posteriores, anulación, historial y reportes A4 y térmico 80 mm. Una sola sesión abierta por caja | `cash_sessions.py`, `cash_report.py` |
| Cierre diario y depósitos | Foto de cobros, depósitos pendiente → depositado → conciliado | `cash.py` |
| Cuentas bancarias y transferencias | Catálogo (se desactivan, no se borran) y transferencias con confirmación administrativa | `banking.py` |
| DATAFAST | Factores de diferido, recargo comercial, simulador de cuotas; comprobantes con lote, autorización, liquidación y comisión real; duplicados advertidos | `card_finance.py`, `card_vouchers.py` |
| Cartera | Smart Collections, expediente económico, equipos por retirar, compromisos de pago | `collections_center.py`, `payment_commitments.py` |
| Compras y proveedores | Ingreso por XML del SRI, Kardex, correcciones auditadas | `purchase_intake.py` |
| Cálculos exactos | Centavos enteros y micros en partidas; `Decimal` donde hay porcentajes | varios |

### Falta (lo que agrega la 5.0)

| Fase | Falta | Riesgo o condición |
|---|---|---|
| 2 | Panel financiero con filtros de período (hoy, ayer, semana, mes, mes anterior, año, personalizado) separado de lo acumulado; facturas autorizadas/pendientes/rechazadas; estado real de AZUR y última verificación; menú lateral contraíble con la nueva estructura | Sin las imágenes, se conserva la identidad actual |
| 3 | Centro de anticipos: anticipos sin proforma (orden, presupuesto, importación de repuestos, licencias), varios por operación, aplicación parcial y total con movimientos auditables, saldo disponible, devoluciones autorizadas, estados (pendiente, confirmado, disponible, aplicado parcial/total, devuelto parcial/total, revertido), pago mixto, ticket 80 mm, avisos | **Migración** (tablas de aplicaciones y devoluciones; ampliar métodos). **Tratamiento tributario del anticipo: debe confirmarlo el contador** (ya anotado como pendiente en `docs/FACTURACION.md`); no se inventa |
| 4 | Emisión de notas de crédito por AZUR, estados del proveedor, XML/RIDE, envío, reintentos sin duplicar, autorización interna, reembolso como operación aparte | **El cliente de AZUR solo tiene rutas de factura.** Falta confirmar en la documentación de AZUR la ruta de emisión de notas de crédito; no se inventa |
| 4 | Notas de débito | No existen. Mismo requisito de AZUR |
| 5 | Corte parcial X, reapertura autorizada y auditada, semáforo, autorización según política, Excel y envío al correo administrativo | Ampliar `cash_sessions`, sin rehacerlo |
| 6 | Importación de extractos bancarios (CSV), conciliación con facturas/anticipos/abonos, no identificados; conciliación de liquidaciones DATAFAST (bruto, comisión, neto, lote) | Sin conexión bancaria real: solo importación y conciliación manual controlada |
| 7 | ADI Fiscal / Cash / Advance / Credit Note / Executive Financial Intelligence y Audit Guard | Reutilizar ADI Executive, Smart Collections y Privacy Guard |
| Adm. | Cuentas por pagar, gastos operativos | No existen; Compras sí |

### Plan

Cada fase en commits separados, con pruebas, capturas y su informe aquí. Orden: 2 → 3 → 5 → 6 → 7 → 4 (la 4 depende de la ruta de
AZUR) → 8 → 9 → 10. Antes de cada migración: respaldo y prueba de la migración sobre una copia; las migraciones toleran tablas ausentes
porque Vercel no las aplica solas (se aplican desde Sistema).

### Decisiones que necesita administración

1. Enviar las imágenes de referencia (interfaz y cierre de caja).
2. ~~Tratamiento de los anticipos~~ — **decidido (02/12/2026):** el anticipo se cruza con la factura cuando el cliente completa el pago
   (ej.: venta de 50, abono de 20; al pagar los 30 restantes se emite la factura por 50 con el anticipo aplicado). Conviene confirmarlo con el
   contador conforme a la normativa vigente del SRI.
3. Documentación de AZUR para notas de crédito y de débito (o confirmación de que el plan contratado las incluye).

## Fase 2 — Panel financiero ejecutivo (02/12/2026, parcial)

**Hecho** (`local/financial_dashboard.py`, `GET /api/invoicing/financial`, solo administración, solo lectura):

- Filtros Hoy, Ayer, Esta semana (desde el lunes), Este mes, Mes anterior, Este año y Personalizado, en el selector de período existente
  (sin duplicarlo).
- **Finanzas del período:** ventas brutas (emitidas sin rechazo, ambiente vigente), ventas netas, notas de crédito autorizadas, anticipos
  recibidos (sin anulados), ingresos y egresos de caja (sin anulados ni retenciones). Facturas autorizadas, pendientes, rechazadas y
  borradores.
- **Acumulado a la fecha** (no depende del período): anticipos disponibles y aplicados (aplicado = su proforma ya tiene factura emitida,
  como hoy lo aplica la facturación), cuentas por cobrar (saldo de órdenes), efectivo disponible en cajas abiertas, transferencias y
  vouchers por conciliar.
- Estado fiscal: ambiente tributario, estado de AZUR y última verificación real registrada (sin consultar a AZUR).
- Comparativa mensual de 6 meses (ventas y anticipos) con leyenda.
- **Sin cifras inventadas:** notas de crédito autorizadas y cuentas por pagar se muestran «No disponible» con su motivo (la emisión por
  AZUR no está habilitada; el sistema no registra cuentas por pagar). Una tabla ausente deja su indicador como no disponible.
- Se quitaron «Facturado hoy» y «Facturado del mes» del bloque de período porque duplicaban «Ventas brutas».

**Pruebas:** `tests/test_financial_dashboard.py` (5): períodos, rango inválido, cifras con datos ficticios, solo lectura, 403 para técnico,
tabla ausente. Capturas Chromium 1440/1024/820/390/320 px sin desbordes ni errores de JavaScript.

**Pendiente de la Fase 2:** menú lateral contraíble con la nueva estructura del pedido (hoy existen 4 grupos con 20 secciones; se
reorganiza después de auditar rutas y permisos) y el diseño de las imágenes de referencia, que no llegaron.

## Fase 3 — Anticipos de clientes (02/12/2026, parcial)

**Hecho** (`local/advance_center.py`, migración `142_advance_refunds.sql`):

- Vista **Pagos y anticipos → Anticipos de clientes**: estado (pendiente, disponible, aplicado, devuelto parcial o total, revertido),
  importe recibido, devuelto y saldo disponible; búsqueda y filtro por estado; recibo PDF y ticket 80 mm existentes.
- **Devoluciones autorizadas** (solo administración): confirmación expresa, motivo de 10 caracteres o más, cuenta y referencia para
  transferencia o depósito, código `DA-` propio, protección contra doble clic (`request_key`). En efectivo se registra como egreso de la caja
  abierta del usuario. La base impide modificar o eliminar devoluciones y superar el saldo del anticipo.
- La facturación, el límite de nuevos anticipos y el panel financiero descuentan lo devuelto. No se anula un anticipo con devoluciones.
- Sin la migración 142 la vista funciona y muestra que las devoluciones se activan al aplicarla.

**Pruebas:** `tests/test_advance_payments.py` (3). Capturas Chromium y Firefox 1440/1024/820/390/320 px: sin desbordes ni errores, Escape
cierra el diálogo limpio y pide confirmación si hay cambios.

**Pendiente de la Fase 3:** aplicación parcial de un anticipo a varias facturas y conversión a crédito a favor (requiere definir con
administración el tratamiento contable); la aplicación sigue siendo total al facturar la proforma.

**Acción del usuario:** aplicar la migración 142 desde Sistema, con respaldo previo, después de publicar.

## Fase 5 — Caja (02/12/2026, en curso)

**Hecho:**

- **Corte parcial X:** el reporte de una caja abierta (A4 y ticket de 80 mm) se titula «Corte parcial X · Caja abierta», con la nota
  «Informativo: la caja sigue abierta» y archivo `CORTE-X-CJ-…`. Antes decía «Cierre de caja» aunque no estuviera cerrada. No cambia cifras ni
  estado: solo lee. En la ventana de la caja, los botones dicen «Corte X (PDF)».

- **Semáforo:** ya existía como estado del cierre (Cerrada = verde, Cerrada con diferencia dentro del límite = ámbar, Pendiente de revisión =
  rojo, según «Diferencia aceptada sin revisión» de la configuración de caja). No se duplica.
- **Historial en Excel (.xlsx):** botón «Excel» junto a «Exportar CSV», con los mismos filtros y permisos (cada cajero ve solo sus cajas);
  importes como números. Reutiliza el generador sin dependencias del Centro de Inventario.

**Pruebas:** `test_cash_rules` (7), incluida la nueva comprobación de que el corte no cierra la caja y de que el título cambia a «Cierre» al
cerrarla. Revisión visual del A4 y del ticket.

- **Reapertura autorizada** (decisión de administración del 02/12/2026; migración 143, aditiva): solo administración, motivo de 15+
  caracteres, confirmación expresa e idempotencia. El cierre original no se modifica (la base lo impide): la caja continúa en una sesión nueva
  vinculada con el mismo cajero y turno y el efectivo reservado como fondo. Solo el último cierre de la caja, de las últimas 48 horas y una
  vez. Se ve como «Reabierta → CJ-…» y «Reapertura de CJ-…». Pruebas: `test_cash_reopen` (2); capturas 1440/390/320 px.

**Pendiente:** envío al correo administrativo (este último
solo con autorización y sin envíos en pruebas).

## Fase 6 — Conciliación bancaria (03/12/2026, parcial)

**Hecho** (`local/bank_reconciliation.py`, migración `144_bank_reconciliation.sql`, aditiva y aplicable por el motor automático):

- Facturación → Administración → **Conciliación bancaria**. Importación del extracto **CSV** descargado de la banca en línea (sin conexión
  con bancos ni simulación de una). Detecta columnas (fecha, descripción, referencia, débito, crédito, monto, saldo) y formatos de Ecuador
  (1.234,56 / 1,234.56 / (12,50); dd/mm/aaaa / aaaa-mm-dd); omite encabezados y totales; vista previa con columnas editables.
- El servidor vuelve a leer el archivo; el mismo archivo no se importa dos veces en la misma cuenta; extractos y líneas no se modifican ni
  eliminan (la base lo impide) y una línea conciliada ya no cambia.
- Sugerencias por importe exacto, cuenta, ±5 días y referencia; «coincidencia segura» = única y con referencia. Las transferencias aún
  pendientes de verificar se avisan, no se sugieren. Conciliar reutiliza `banking.transfer_action('conciliar')` y `cash.reconcile`.
  Cada transferencia o depósito se concilia con una sola línea (índice único).
- «Conciliar coincidencias seguras» con confirmación; líneas «no identificadas» o «ignoradas» (cargos bancarios) con motivo; reabrir.

- **Liquidaciones DATAFAST:** un abono se sugiere con un lote cuando su importe es igual a la suma de los NETOS de los vouchers liquidados
  del lote (bruto − comisión − IVA de la comisión − retenciones) pagados hasta 10 días antes. Cada voucher se concilia una sola vez
  (`bank_line_vouchers`) y queda el evento en su historial.

**Pruebas:** `tests/test_bank_reconciliation.py` (4). Capturas Chromium 1440/1024/820/390/320 px sin desbordes ni errores.

**Pendiente de la Fase 6:** cruce con anticipos y abonos de cartera que no tengan transferencia registrada (hoy se marcan «no
identificados» con su motivo).

## Fase 7 — ADI Financial Intelligence (03/12/2026, parcial)

**Hecho** (integrado en ADI Executive, `local/adi_exec.py`, sin un motor nuevo; solo lectura; tablas ausentes se omiten):

| Alerta | Nivel · departamento | Dato usado |
|---|---|---|
| Facturas rechazadas por el SRI (30 días) | Alta · Facturación electrónica | Estado real de cada factura |
| Facturas sin autorización (> 24 h) | Media · Facturación electrónica | Estado de autorización |
| Caja abierta por más de 16 horas | Alta · Caja | Apertura de cada sesión |
| Cierres con diferencia por revisar | Media · Caja | Diferencia frente a la aceptada |
| Faltantes recurrentes (≥ 3 en 30 días por cajero) | Media · Auditoría financiera | Diferencias de cierre (sin atribuir responsabilidad) |
| Anticipos sin aplicar (> 30 días) | Media · Finanzas | Saldo de cada anticipo |
| Vouchers DATAFAST sin liquidar (> 7 días) | Media · Finanzas | Estado de cada voucher |
| Abonos del banco sin conciliar (> 7 días) | Media · Finanzas | Líneas de extractos importados |
| Operaciones sensibles en 7 días (anulaciones, reaperturas, devoluciones) | Informativa · Auditoría financiera | Registros con motivo y autorización |

Cada alerta trae sus registros, la acción sugerida y el enlace al módulo; se ven donde ya se ven las de ADI Executive.

**Pruebas:** `tests/test_adi_financial_intelligence.py` (2): sin datos no aparece ninguna alerta financiera; cada situación ficticia
produce su alerta con los registros correctos; la consulta no escribe nada. `test_adi_executive` y `test_executive_compact` siguen correctas.

Además: **posibles transferencias duplicadas** (misma referencia y cuenta; alta), **posibles anticipos duplicados** (mismo cliente, importe
y día; media) y **notas de crédito sin enviar al SRI** (informativa). Vista propia: **Gestión ejecutiva → Inteligencia financiera ADI**
(alertas financieras agrupadas por área, con datos usados, registros y acción sugerida; ADI no ejecuta operaciones).

## Menú financiero (sección 10, 03/12/2026)

Grupos: **Gestión ejecutiva** (Panel financiero, Inteligencia financiera ADI) · **Ventas y facturación** (Facturación electrónica, Notas de
crédito, Cotizaciones y proformas, Simulador de cuotas) · **Cobros y cartera** (Pagos y anticipos, Smart Collections, Equipos por retirar,
Propuestas de seguimiento, Auditoría de comunicaciones) · **Tesorería y caja** (Caja y cierres —apertura, movimientos, arqueo, corte X,
cierre Z e historial dentro de Caja—, Cuentas bancarias, Conciliación y DATAFAST) · **Administración** (Compras, Proveedores, Centro de
Inventario) · **Configuración**. Las claves de cada sección no cambian (rutas, permisos y enlaces guardados intactos). No se agregan
entradas sin función real: notas de débito (requieren AZUR), cuentas por pagar, gastos operativos como módulo y reportes financieros
dedicados quedan pendientes.

**Pendiente de la Fase 7:** pronósticos (flujo de caja proyectado) solo cuando exista historial suficiente; hoy no se muestran.

## Fase 8 — Reportes, impresión y notificaciones (03/12/2026, parcial)

**Hecho:**

- **Cierre o corte X en Excel** (`GET /api/caja/sessions/<id>/report.xlsx`): datos de la caja, resumen del efectivo calculado en el servidor,
  contado y diferencia (si está cerrada), totales por forma de pago y cada operación; importes como números. Mismos permisos que la vista.
  Se suma al PDF A4 y al ticket de 80 mm que ya existían.
- **Envío al correo administrativo** (`POST /api/caja/sessions/<id>/email`): PDF y Excel al buzón configurado en Mail Pro; solo
  administración, con confirmación y a pedido (nunca automático). Sin Mail Pro configurado no se envía nada y se avisa. Queda en la auditoría.
- **Extracto conciliado en Excel** (`GET /api/bank/statements/<id>.xlsx`): cada línea con su conciliación o motivo, quién y cuándo.

**Pruebas:** `tests/test_cash_reports_phase8.py` (3) con transporte de correo SIMULADO (no sale ningún correo). Capturas 1440/320 px.

**Pendiente de la Fase 8:** confirmaciones de anticipos por WhatsApp Business y correo (requieren plantillas aprobadas por Meta y la
autorización de administración para enviar), XML/RIDE y envío de notas de crédito (dependen de AZUR).

## Fase 9 — Seguridad, auditoría e integridad financiera (03/12/2026, parcial)

**Auditoría de lo existente (sección 11):** permisos en el servidor por rol y por operación (administración para devoluciones, reaperturas,
reversiones y conciliaciones), CSRF, consultas parametrizadas, idempotencia con `request_key`, transacciones por operación, importes en
centavos enteros, hora de Ecuador, auditoría de acciones sensibles y protecciones de la base contra cambios y borrados en 16 de 21 tablas
financieras.

**Hecho:**

- **Migración 145** (riesgo MEDIO: se aplica con la aprobación de administración en Sistema → Migraciones): protege contra el borrado las 5
  tablas financieras que faltaban, respetando los usos legítimos verificados en el código: los pagos de una factura se recalculan mientras
  está en borrador, y el secuencial inicial de producción se corrige mientras no exista una factura numerada con él. Los secuenciales usados
  no retroceden.
- **Validación de integridad financiera** (`local/financial_integrity.py`, `GET /api/invoicing/integrity`, solo lectura): protección contra
  borrado, devoluciones dentro del anticipo, sin devoluciones sobre anulados, formas de pago = total de cada factura, secuenciales sin
  duplicados y contador al día, diferencia y reserva de cada cierre, movimientos con su sesión, neto de vouchers, conciliaciones coherentes y
  referencias bancarias únicas. En **Inteligencia financiera ADI → Validar ahora**. Nunca corrige: informa con ejemplos.

**Pruebas:** `tests/test_financial_integrity.py` (3): base limpia correcta y protegida; las protecciones permiten los usos legítimos y
bloquean los demás; las inconsistencias se detectan sin escribir nada.

## CASH CONTROL PREMIUM 3.0 — Enterprise Financial Management

La candidata **v1.25.2** parte de v1.25.1 (`ae1990d`). Se generaron el registro y el CHANGELOG tras superar las pruebas críticas y recibir la instrucción expresa de actualizar esta versión.

| Fase | Base auditada y plan de trabajo |
| --- | --- |
| 1. Apertura, arqueo y cierre | El asistente de seis pasos, la reserva anterior y los comprobantes ya existen. La apertura de tableta coloca ahora el resumen debajo de la información administrativa, junto al conteo. El arqueo independiente reutiliza la estructura de encabezado, área de conteo desplazable y pie de acciones de Caja. |
| 2. Centro financiero y conciliación | Caja ofrece accesos de administración a Conciliación y DATAFAST, Pagos y anticipos e Inteligencia financiera ADI. El importador mantiene las acciones visibles y requiere la vista previa correspondiente al archivo, cuenta y columnas seleccionados. Liquidación DATAFAST muestra el neto y exige ingresar la comisión real. |
| 3. Anticipos, devoluciones y notas de crédito | Caja calcula anticipos aplicados con su importe neto de devoluciones. El diálogo de devolución anticipa el saldo y las notas de crédito muestran su estado registrado. El envío de notas de crédito por AZUR sigue pendiente en la integración existente. |
| 4. Reservas y custodia | El cierre guarda reserva, efectivo entregado, responsable, medio y referencia. La apertura consulta la reserva anterior y confirma su recepción. Verificar reapertura, concurrencia y conciliación de importes en la misma batería de pruebas. |
| 5. ADI, AZUR y DATAFAST | ADI señala abonos confirmados por conciliar, borradores fiscales con cobros en efectivo vigentes y comprobaciones fallidas de AZUR. El monitor fiscal conserva el estado registrado. La validación local usa comprobaciones y liquidaciones ficticias. |
| 6. Integridad, impresión y publicación | Validar roles, idempotencia, centavos enteros, cierres inmutables y reportes A4 y 80 mm. Aplicar en una base temporal cualquier nueva migración mediante el gestor, con respaldo previo cuando corresponda. La impresión física y las integraciones reales requieren sus entornos autorizados. |

Los cambios usan el esquema actual. No hubo migraciones nuevas. El gestor se valida sobre bases temporales. Las capturas con una orden y una caja ficticias están en `output/cash-control-premium-3/`. Chromium verificó apertura, arqueo y cierre a 320, 390, 768, 1366 y 1920 px y conciliación y DATAFAST a 320, 768 y 1366 px. Se comprobó foco, teclado, Escape, movimiento reducido y ausencia de desbordamiento horizontal en las regiones de los diálogos. Los comprobantes se validan en PDF. Queda pendiente la salida física en Epson.

La regresión crítica pasó las 61 pruebas de Caja, reapertura y concurrencia, reportes, anticipos, conciliación bancaria, DATAFAST, ADI, estado fiscal, integridad y gestor de migraciones. Pasaron las comprobaciones de sintaxis de JavaScript y Python. Los PDF de apertura y cierre térmico tienen 72 mm de ancho útil para el rollo de 80 mm. El reporte de cierre usa el formato A4.

El registro de v1.25.2 incorpora cuatro novedades y conserva la entrada de v1.25.1. Antes de preparar el despliegue, el manifiesto de producción y `main` remoto coincidían en v1.25.1, compilación `ae1990d`. En la nueva ejecución pasaron las 21 pruebas focalizadas y las cinco pruebas de identidad visual en Chromium. La suite completa sigue en ejecución. Desde el entorno Cloud, la Epson no respondió y la impresión física queda pendiente en la red del taller.
