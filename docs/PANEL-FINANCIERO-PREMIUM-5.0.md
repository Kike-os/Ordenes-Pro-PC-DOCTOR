# Panel Financiero Premium 5.0 · Enterprise Compact

Versión: v1.30.37. No incluye migraciones ni cambia cálculos. Usa las mismas fuentes que antes: `/api/invoicing/dashboard`, `/api/invoicing/financial`, `/api/invoicing/stats` y `/api/invoicing/azur`. Todas son solo para administración.

## Auditoría del panel anterior

- Medía 1.735 px de alto dentro de una página de 2.333 px a 1366×768, así que había que desplazarse mucho para ver todo.
- Los contadores de estado aparecían dos veces: una para el período y otra para el total. No quedaba claro cuál era cuál.
- Había dos gráficos de ventas casi iguales.
- El ambiente (Pruebas o Producción) se repetía cuatro veces.
- «No disponible» se mostraba con el mismo tamaño que un importe.

## Qué cambia

**Cabecera:**
- título, ambiente y hora de la última actualización con el período;
- selector de período (hoy, 7 días, mes, mes anterior, año o fechas propias);
- **Auto**, que actualiza cada 60 s mientras la pestaña está visible y se recuerda en el navegador;
- Actualizar;
- exportar a **PDF** y **Excel**.

**Accesos rápidos:**
- Nueva factura (solo administración);
- Ver comprobantes;
- Gestionar cobros.

**Alertas:** aparecen solo cuando hay datos reales que las justifican:
- documentos rechazados;
- comprobantes pendientes de autorización;
- problemas de configuración de AZUR o del estado fiscal;
- datos fiscales incompletos.

**Pestañas** (navegables con las flechas del teclado; se recuerda la última abierta):
- **Resumen:**
  - indicadores de ventas netas y anticipos recibidos (del período);
  - indicadores de cuentas por cobrar y efectivo disponible (acumulados);
  - gráfico de ventas y anticipos de 6 meses;
  - «Requieren atención».
- **Facturación:**
  - estados de los comprobantes del período;
  - ventas brutas, notas de crédito, total facturado y pagos pendientes;
  - totales acumulados por estado y por ambiente;
  - gráfico de 12 meses;
  - actividad reciente;
  - estado fiscal.
- **Anticipos:**
  - anticipos recibidos, disponibles y aplicados;
  - gráfico mensual;
  - nota «Cómo se cuentan».
- **Caja:**
  - ingresos, egresos, efectivo, transferencias por conciliar y cuentas por pagar;
  - gráfico de ingresos y egresos;
  - accesos de tesorería.

Cada indicador lleva la etiqueta **Período** o **Acumulado** y es pulsable: abre la lista de movimientos que lo componen. Los gráficos muestran un detalle con el mes y los importes al pasar el ratón.

## Integridad

- Los cálculos siguen saliendo de `financial_dashboard.dashboard` y `invoicing.dashboard`, sin cambios. La exportación usa esos mismos datos (`financial_dashboard.export_table`).
- Los saldos del período y los acumulados se muestran por separado y con su propia etiqueta.
- Los anticipos no se suman a las ventas, ni en pantalla ni en los archivos exportados.
- Cuando el sistema no tiene un dato, se muestra «No disponible» con el motivo y nunca una cifra inventada. Pasa, por ejemplo, con las notas de crédito y las cuentas por pagar.
- No se modifican facturas, secuenciales ni registros. La integración con AZUR y el SRI no cambia; solo se lee la configuración local, sin secretos.
- Cada exportación deja un registro en la tabla `audit` (`financial_panel_pdf` o `financial_panel_xlsx`). Un técnico recibe 403.
- El logotipo, los colores y los botones globales se conservan. Los estilos quedan acotados a `.fx5`.

## Pruebas

`local/tests/test_financial_premium_50.py` comprueba:
- la exportación a PDF y Excel, que deja dos registros de auditoría y no cambia ningún dato, y que un técnico recibe 403;
- las pestañas y los indicadores con sus etiquetas, las alertas y la altura (al menos un 40 % menos);
- el detalle del gráfico, el período «hoy», Auto, Actualizar y las descargas;
- la navegación con teclado, que se recuerde la pestaña y que un indicador abra sus movimientos;
- Nueva factura y su cierre con Escape;
- que no haya desbordamiento a 1920, 1366, 1024, 768, 390 y 320 px.

Las capturas están en `respaldos-ordenes-pro/capturas/finanzas-50/`: la de antes, cada pestaña a 1366 px y el Resumen a cada ancho.

## Resultado

El Resumen ocupa unos 715 px frente a los 1.735 px de antes, un 59 % menos.
