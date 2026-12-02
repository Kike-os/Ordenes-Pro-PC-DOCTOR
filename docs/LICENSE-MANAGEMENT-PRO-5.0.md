# License Management Pro 5.0 — Enterprise Premium

Documento de seguimiento. Rama `lic-50`, creada desde la v1.18.0 (`592c170`). La versión no se publica sin autorización administrativa.

**Referencia visual:** la imagen de ADI llegó el 02/12/2026 y es la referencia principal de la Fase 2. Se conservan el logotipo,
el menú lateral, el encabezado general y la identidad visual vigente (`docs/IDENTIDAD-VISUAL.md`); solo cambia el módulo de Licencias.

## Fase 1 — Auditoría técnica (02/12/2026)

### Ya existe: se conserva y no se duplica

| Punto | Existente | Dónde |
|---|---|---|
| 4–5 Acciones rápidas | Registrar, Asignar o entregar, Ventas, Mostrar costo, buscador global (código, producto, cliente, cédula, RUC, orden, venta, proveedor, factura y clave por huella) | `static/licenses.js` `renderLicenses` |
| 6 Ocho indicadores | Total, activas, próximas a vencer, vencidas, reservadas, renovaciones pendientes, disponibles, agotados o stock bajo. Se calculan en el servidor con estados exclusivos y cada uno filtra lo suyo | `license_control.indicators` |
| 7 Ocho pestañas | Panel de vigencias, Renovaciones, Inventario, Productos y catálogo, Entregas, Notificaciones de renovación, Reportes, Historial | `renderLicenses` |
| 8C Alertas | Stock bajo o agotado, reservas detenidas, ventas pagadas sin entregar, entregadas sin activar e incidencias, cada una con su enlace | `license_control.center_alerts` |
| 8D Avisos | Avisos de 30, 15, 7 y 1 días antes y el día del vencimiento, configurables | `license_control.alert_days` |
| 4 Renovaciones | Seguimiento comercial por ciclo (`pipeline`, `record_followup`) y renovación (`licenses.renew`) | `license_control.py` |
| 10 Correo | Avisos de renovación con control de duplicados, reintentos limitados y baja voluntaria del cliente | `license_mail.py` |
| 10 WhatsApp | Eventos `licencia_entregada` y `licencia_renovacion` (vinculados a una orden) mediante el Centro de WhatsApp | `whatsapp_business.py` |
| 11 Vault | Claves cifradas (HMAC-SHA256 en modo contador, nonce aleatorio y autenticación del cifrado con claves derivadas separadas), huella para buscar duplicados sin descifrar, visualización con motivo y auditoría, costos solo con permiso | `licenses.seal/unseal`, `admin_reveal`, `license_control.costs_allowed` |
| 12 Reportes | Disponibles, asignadas, activas, próximos vencimientos, vencidas, renovaciones, pendientes, más vendidos, ingresos, clientes con varias, ventas, costos y márgenes, y rotación. Con filtros y exportación CSV | `license_control.REPORTS` |
| Garantía | Política de 1 año, casos y reemplazos con trazabilidad (v1.11.0) | `license_warranty.py` |

### Defecto confirmado (corregido en la rama)

1. **Panel de vigencias descuadrado en escritorio.** La regla `.license-row` del registro masivo (columnas de 26 px, campos y 72 px)
   se aplicaba también a las filas de «Próximas renovaciones». El nombre del producto quedaba en una columna de 26 px, encimado con el
   cliente, y la etiqueta de estado salía cortada («Ve…»). La regla de 600 px del móvil tenía la misma fuga.
   **Corrección:** ambas reglas quedan acotadas a `.license-rows-list` en `static/app.css`. Captura «antes»:
   `respaldos-ordenes-pro/lic50/antes/resumen-1440.png`.

### Falta (lo que agrega la 5.0)

- Encabezado «Licencias Pro 5.0 — Enterprise» con la identificación de ADI License Intelligence 5.0.
- Rediseño visual Enterprise Premium: iconos y colores por indicador, pestañas, tarjetas y estados de carga.
- Resumen ejecutivo de cuatro secciones: distribución en gráfico circular sin doble conteo, control de vigencias con estado positivo,
  alertas con acción directa y línea de tiempo de renovación (30/15/7/1/0).
- Motor ADI License Intelligence 5.0: resumen ejecutivo, inconsistencias, oportunidades de renovación y reposición, solo con datos reales.
- Ctrl + K: **ya lo usa el buscador general** de Órdenes Pro (`app.js`). Solución sin conflicto: solo dentro de Licencias
  (`#licenses`) y sin diálogos abiertos, Ctrl + K enfoca el buscador de licencias; en el resto del sistema no cambia nada y la tecla
  «/» sigue abriendo el buscador general.
- WhatsApp: hoy solo existen entrega y renovación, y solo para licencias vinculadas a una orden. Compra, depósito, activación y
  vencimiento necesitan plantillas **aprobadas por Meta**. No se inventan nombres de plantilla: se asignan por evento en la
  configuración y el operador no elige al enviar.

## Plan por versiones

| Entrega | Contenido |
|---|---|
| A | Defecto 1, Fase 2 (interfaz) y Fase 3 (resumen ejecutivo y motor ADI) |
| B | Fase 4 (Smart Renewal Center: línea de tiempo, configuración y estado de avisos por canal) y Fase 6 (reportes ampliados) |
| C | Fase 5 (WhatsApp para ventas sin orden y nuevas notificaciones, según las plantillas aprobadas por Meta; auditoría del Vault) |
| D | Fase 7 (auditoría integral) |

Cada entrega pasa la suite completa, lleva capturas reales en escritorio, tableta y móvil, y espera autorización para publicarse.

## Entrega A — resultado (02/12/2026)

### Archivos

| Archivo | Cambio |
|---|---|
| `local/license_intelligence.py` (nuevo) | Motor ADI License Intelligence 5.0, solo lectura: distribución por etapa exclusiva (el total coincide con el indicador), línea de tiempo de avisos al cliente según la configuración de «Notificaciones de renovación», recomendaciones de reposición, renovación e inconsistencias, ventas de 30 días sin costos y resumen ejecutivo |
| `local/app.py` | `GET /api/licenses/intelligence` dentro del bloque de Licencias (solo administración) y ruta estática de `licencias-5.css` |
| `local/static/licenses.js` | Encabezado 5.0 (icono, «Enterprise», insignia de ADI), indicadores con icono y porcentaje, pestañas cortas con título completo, buscador con Ctrl + K, Resumen (distribución, control de vigencias, alertas y recomendaciones, Smart Renewal Center), resumen ejecutivo y pie del módulo |
| `local/static/licencias-5.css` (nuevo) | Estilos acotados a `.licenses` y `.lic5-*`: escritorio, tableta, móvil (320 px) y movimiento reducido |
| `local/static/app.css` | Defecto 1: reglas del registro masivo acotadas a `.license-rows-list` |
| `local/static/app.js` | Título y subtítulo del módulo; limpieza del encabezado al cambiar de módulo |
| `local/templates/dashboard.html` | Enlace a `licencias-5.css` |
| `local/tests/lic50_fixture.py`, `local/tests/test_license_management_50.py` (nuevos) | Inventario ficticio en todos los estados y 5 pruebas del motor |

### Pruebas

- 84 pruebas de los 11 módulos de licencias (incluidas las 5 nuevas): todas correctas, con base temporal y datos ficticios.
- `node --check` de `app.js` y `licenses.js` y `py_compile` de `app.py` y `license_intelligence.py`: correctos.
- Capturas reales (Chromium) en 1440, 1024, 820, 390 y 320 px, sin desbordamiento horizontal ni errores de JavaScript:
  `respaldos-ordenes-pro/lic50/despues3/`.
- No se envían correos ni mensajes de WhatsApp: el resumen solo lee datos.

## Entrega B — Smart Renewal Center (Fase 4) y License Analytics (Fase 6)

### Defecto confirmado (corregido)

2. **Ganancia inflada en «Costos y márgenes».** Una licencia sin costo registrado (ni del lote ni del producto) se sumaba como costo 0,
   así que el margen salía mayor que el real. **Corrección:** esas licencias se cuentan aparte; el margen del producto y la ganancia
   neta muestran «Incompleto: falta el costo de N licencias» y el margen comercial (%) solo aparece cuando existen todos los costos.

### Smart Renewal Center (pestaña Notificaciones)

- `GET /api/licenses/renewal-center` (solo administración, solo lectura; no crea avisos ni envía nada).
- Cada etapa configurada (30/15/7/1/0 por defecto) muestra las licencias que están hoy en ella y los avisos registrados: enviados,
  pendientes, con error y no enviados.
- Próximos avisos a 30 días con la misma regla que la tarea diaria (`license_mail.plan`): si hoy toca un aviso sin registrar, sale
  «Hoy»; si ya se registró, la siguiente etapa con su fecha. Por canal: correo listo o el motivo (sin correo válido, cliente excluido,
  sin cliente) y si el cliente tiene teléfono. No expone correos de clientes ni claves.
- Estado de la automatización (activa, desactivada o sin correo configurado). La configuración existente sigue debajo, sin cambios.

### License Analytics (pestaña Reportes)

- Filtros por cliente (nombre, cédula o RUC, sin distinguir tildes ni mayúsculas), producto, proveedor (del lote o del producto) y
  estado. El servidor indica qué filtros aplican a cada reporte y las opciones de estado; las fechas siguen como estaban.
- Con filtro, los totales se recalculan con las mismas reglas sobre las filas filtradas («Registros: N de M»). El CSV respeta el filtro.
- Los campos internos usados para filtrar no salen del servidor.

### Archivos

| Archivo | Cambio |
|---|---|
| `local/license_control.py` | `report()` con filtros (`_report` conserva los cálculos), `_filtered_totals`, márgenes con costos incompletos |
| `local/license_intelligence.py` | `renewal_center()` |
| `local/app.py` | Ruta `/api/licenses/renewal-center`; parámetros `cliente`, `producto`, `proveedor`, `estado` en los reportes |
| `local/static/licenses.js` | `lic5RenewalCenter`, barra de filtros de reportes |
| `local/static/licencias-5.css` | Estilos `.lic5-src*` y `.lic5-filters` (escritorio, tableta, móvil 320 px) |
| `local/tests/test_license_management_50.py` | 5 pruebas nuevas (próximo aviso y etapa, cliente sin correo, solo administración, filtros, ganancia neta) |

### Pruebas

- `test_license_management_50`: 10 pruebas correctas (base temporal, datos ficticios; el envío de correo queda bloqueado en la prueba de ventas).
- Capturas Chromium 1440, 820, 390 y 320 px sin desbordamiento ni errores de JavaScript: `respaldos-ordenes-pro/lic50/entrega-b/`.

## Entrega C — WhatsApp Business y License Vault (Fase 5)

### WhatsApp Business para licencias

Seis avisos nuevos en el Centro de WhatsApp (grupo «Ventas y vigencia de licencias»), además de los dos que ya existían para
licencias vinculadas a una orden:

| Aviso | Dónde | Condición comprobada con los datos actuales |
|---|---|---|
| Confirmación de compra | Venta de licencias | Pago completo confirmado |
| Solicitud de depósito | Venta de licencias | Saldo pendiente (el importe sale de la venta) |
| Entrega de licencias de una venta | Venta de licencias | Venta entregada |
| Licencia activada | Expediente | Entregada y activada |
| Recordatorio de renovación | Expediente | Vence en 30 días o menos y no se renovó |
| Aviso de licencia vencida | Expediente | Venció y no se renovó |

- **Plantilla automática:** cada aviso usa la plantilla aprobada que administración le asigna en Configuración → Integraciones →
  WhatsApp Business. El operador no elige plantilla. Sin plantilla propia no se envía (no se usa la plantilla general). No se
  inventaron nombres de plantillas: hay que crearlas y aprobarlas en Meta y asignarlas.
- **Vista previa y confirmación:** «Enviar…» muestra «Confirmar envío» y «Cancelar»; el servidor exige `confirm: true`.
- **Consentimiento:** el mismo del Centro de WhatsApp (por cliente y número). No se concede desde Licencias.
- **Sin duplicados:** un aviso por evento y venta o licencia (el recordatorio y el vencido, por vencimiento; el depósito, por importe).
- **Comprobación doble:** al preparar el aviso y otra vez justo antes de enviarlo; si ya no es cierto, queda «Omitido».
- **Historial:** en la venta o el expediente, y en el historial general del Centro de WhatsApp.
- Se envía por la API oficial desde el servidor; no abre WhatsApp Web ni ventanas externas. Nunca incluye claves, seriales ni cuentas.
- Sin migración: la referencia va en `whatsapp_outbox.source` (`lic-venta:<id>` o `lic-unidad:<id>`).

### License Vault — auditoría

| Control | Estado |
|---|---|
| Cifrado de claves y huellas para buscar | Existente (v1.11.0), sin cambios |
| Claves parcialmente ocultas (`•••• 1234`) y visualización con permiso, motivo y auditoría | Existente, sin cambios |
| Costos y márgenes ocultos salvo petición autorizada | Existente; aplicado también a la nueva búsqueda |
| Claves en notificaciones (correo y WhatsApp) | No se incluyen; cubierto por pruebas |
| **Claves en URL** | **Defecto 3 (corregido):** buscar en Inventario por una clave la enviaba en la URL (`/api/licenses/units?q=…`), y las URL quedan en los registros de acceso. Ahora la interfaz usa `POST /api/licenses/units/search` con el texto en el cuerpo, y la exportación con búsqueda envía los identificadores de los resultados en lugar del texto. La ruta GET sigue por compatibilidad. |

### Archivos

| Archivo | Cambio |
|---|---|
| `local/license_whatsapp.py` (nuevo) | Condiciones, vista previa, envío confirmado e historial de los avisos de licencias |
| `local/whatsapp_business.py` | Seis avisos y grupo nuevos; variables de la plantilla; nueva comprobación antes de enviar |
| `local/license_control.py` | `search_units()` compartido por GET y POST |
| `local/app.py` | `GET/POST /api/licenses/whatsapp`, `POST /api/licenses/units/search` (con el control de costos) |
| `local/static/licenses.js` | `lic5WhatsApp` en la venta y el expediente; búsqueda del inventario por POST; exportación sin el texto buscado |
| `local/static/licencias-5.css` | Estilos `.lic5-wa*` |
| `local/tests/test_license_whatsapp_50.py`, `local/tests/test_license_vault_50.py` (nuevos) | 6 + 2 pruebas, con la API de Meta simulada |

### Pruebas

- `test_license_whatsapp_50` (6) y `test_license_vault_50` (2): correctas. Ningún envío real: la API de Meta está simulada.
- Capturas del expediente en 1440, 390 y 320 px sin errores de JavaScript: `respaldos-ordenes-pro/lic50/entrega-c/`.

## Entrega D — Auditoría integral (Fase 7)

| Área | Resultado |
|---|---|
| Funcional | Pruebas de licencias (98), WhatsApp (89, incluidas las 6 nuevas de licencias) y Vault y permisos (3): correctas |
| Seguridad | Rutas nuevas solo para administración (401 sin sesión, 403 para técnicos); CSRF y sesión de las rutas existentes; costos ocultos también en la nueva búsqueda; sin claves en respuestas, notificaciones ni URL; números de teléfono enmascarados |
| Visual | Chromium y Firefox en 1440, 1024, 820, 390 y 320 px: sin desbordamiento horizontal ni errores de JavaScript (`respaldos-ordenes-pro/lic50/despues3`, `entrega-b`, `entrega-c`, `firefox/`) |
| Compatibilidad | Sin migraciones. Las rutas y los datos existentes se conservan (la consulta GET del inventario sigue disponible) |
| Movimiento reducido | Las animaciones del módulo se desactivan con `prefers-reduced-motion` |
| Regresión | Suite completa de la versión antes de publicar |

### Pendientes de administración (no se pueden hacer desde el código)

- Crear y aprobar en Meta una plantilla para cada aviso nuevo de licencias y asignarla en Configuración → Integraciones → WhatsApp
  Business. Sin plantilla asignada, el aviso no se envía.
- Activar «Enviar avisos automáticos de renovación» en Notificaciones si se desea el envío por correo (viene desactivado).
