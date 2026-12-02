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
