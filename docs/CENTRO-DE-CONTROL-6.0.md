# Centro de Control Técnico Premium 6.0 · Enterprise Compact

**Dónde está:** Reportes → Centro de Control Técnico (`renderReports` en `local/static/app.js`).

**Alcance:** rediseño completo del tablero. Se conservan todas las funciones anteriores:

- filtros y detalle por segmento;
- las cinco gráficas operativas;
- indicadores con período anterior;
- Mission Control Display;
- resumen financiero;
- cancelaciones;
- saldos por cobrar;
- CSV.

La imagen de referencia de la orden **no llegó**: la distribución sigue la descripción escrita.

## Auditoría inicial (estado anterior)

**Problemas encontrados:**

- **Información repetida:** la actualización aparecía dos veces, en la barra de filtros y en la franja EN VIVO, con dos relojes.
- **Fuga de memoria:** el reloj de 1 s del indicador EN VIVO se creaba en cada visita al módulo y nunca se detenía.
- **Tarjetas sin separar:** las siete del mismo tamaño mezclaban «Ahora» y «Período».
- **Finanzas incompletas:**
  - sin gráficas;
  - sin capital invertido ni retiros;
  - los **gastos sumaban los retiros de efectivo y los depósitos al banco**, que mueven dinero pero no son gastos.
- **Capacidad del taller:** sin forma de configurarla, así que el indicador nunca se calculaba.
- **Gráficas:** no se podían ampliar, exportar en PNG ni ver como tabla.
- **Encabezado:** el del módulo (eyebrow, título de 30 px y descripción) ocupaba unos 140 px sobre el tablero.

**Altura medida** a 1366 px, con los mismos datos ficticios:

| Tablero | Alto | Contenido |
|---|---|---|
| Anterior | 2.894 px | 5 gráficas |
| Nuevo | 2.575 px | 8 gráficas y panel de rentabilidad |

Con el contenido equivalente al anterior, el nuevo ocupa cerca de un 25 % menos.

## Cabecera inteligente

Reúne en un solo bloque:

- el título;
- el indicador **EN VIVO**, con una animación discreta que se desactiva con movimiento reducido;
- la última actualización, una sola vez;
- el intervalo automático de 20 s.

**Colores del indicador:**

| Color | Estado |
|---|---|
| Verde | Al día |
| Amarillo | Con retraso: «Datos desactualizados» |
| Rojo | Sin conexión |
| Azul | Consultando |
| Gris | Sin datos |

Nunca aparece en verde con datos viejos.

**Botones:** Actualizar, Pantalla completa, Vista ejecutiva, Configuración y Exportar. Exportar ofrece el resumen en CSV y los datos de las gráficas en CSV.

## Filtros

Una sola barra adaptable con:

- períodos rápidos: Hoy, Ayer, 7 días, 30 días, Este mes y Este año;
- agrupación por día, semana, mes o año;
- Desde y Hasta;
- Estado, Tipo de equipo y Técnico;
- Restablecer filtros.

Los filtros viven en `reportState` y se mantienen durante las actualizaciones automáticas y al volver al módulo. Debajo, unas píldoras resumen el período y la agrupación.

## Secciones

| Sección | Contenido |
|---|---|
| Estado actual del taller (Ahora) | Activas (azul), Listas para entregar (turquesa), Entregas vencidas (rojo coral) y Permanencia vencida (violeta). Cada tarjeta lleva icono, valor, contexto y acceso a sus órdenes. Solo «Activas» tiene minigráfica, porque es la única con historial real. «Entregas vencidas» tiene el botón **Ver órdenes**. En cero, vencidas y permanencia se ven en gris neutro, sin alerta. El valor se anima al cambiar. |
| Período seleccionado | Recibidas, entregadas y tiempo promedio, comparados con el período anterior de igual duración. |
| Rendimiento operativo | Cuatro barras animadas con porcentaje, cantidad y total: cumplimiento de entregas programadas, entregados en 7 días o menos, avance de activas y capacidad. Sin denominador se muestra «—», nunca 0 %. |
| Gráficas operativas | Órdenes por período (columnas agrupadas), Distribución por estado (dona), Evolución de órdenes activas (área con degradado), Productividad por técnico (barras horizontales comparativas) y Tipos de equipo (barras ordenadas). |
| Resumen de ventas y finanzas (solo administración) | 2 × 4 tarjetas, panel de rentabilidad, facturación autorizada y cartera vencida. |
| Gráficas financieras (solo administración) | Evolución de ingresos (línea con área), Ingresos frente a gastos (columnas) y Rentabilidad (línea del margen con el objetivo marcado). |
| Cancelaciones de reparaciones (solo administración) | Indicadores de siempre, estados como filtros, motivos frecuentes y **Ver detalle** con tabla y enlace a cada orden (máximo 200). |
| Saldos por cobrar | Sin cambios de cálculo. |

**«Conciliaciones de reparaciones»:** la orden pedía esta sección. En el sistema corresponde a **Cancelaciones de reparaciones**, que es lo que existe. «Descuentos» y «diferencias económicas» no se registran en ese módulo, así que **no se inventan**.

## Gráficas (Apache ECharts 5.6 local)

Todas las gráficas tienen:

- animación suave;
- tooltip;
- leyenda interactiva;
- botón **Ampliar** (ventana grande, Escape cierra);
- **Exportar PNG**;
- **Ver datos en tabla**;
- clic que abre los registros relacionados: órdenes del segmento o Facturación → Pagos/Caja en las financieras.

Las etiquetas no se amontonan: `hideOverlap` y giro cuando hay muchos períodos. Con datos vacíos aparece «Sin datos para los filtros seleccionados». Se adaptan al tamaño disponible con `ResizeObserver`. La altura es de 190 px en la vista compacta y 260 px en la expandida.

## Finanzas (`GET /api/reports/summary`, solo administración)

| Tarjeta | Fuente |
|---|---|
| Ventas de hoy, del mes y del año | Centro de Ventas, sin anuladas (igual que antes) |
| Ingresos confirmados | Cobros confirmados del mes menos devoluciones (igual que antes) |
| Pendiente estimado | Capital por cobrar de ADI Smart Collections (igual que antes) |
| Capital invertido | **Nuevo:** compras de inventario del Kardex (cantidad × costo) menos compras anuladas |
| Gastos | **Nuevo cálculo para el tablero:** egresos de caja no anulados **sin** retiros de efectivo ni depósitos al banco |
| Retiros | **Nuevo:** retiros de efectivo de caja no anulados |

**Por qué cambian los gastos:**

- un retiro de efectivo o un depósito al banco no es un gasto;
- antes se sumaban a los gastos;
- si además se muestran los retiros por separado, se contarían dos veces.

**Qué no cambia:** `mission_control.ledgers()`, que usa ADI, sigue igual. La prueba lo comprueba: en el escenario ficticio, `expenses` = 4.300 y `operating_expenses` = 3.500.

**Panel de rentabilidad:**

- **Resultado de caja:** ingresos confirmados − gastos operativos.
- **Margen:** resultado ÷ ingresos, solo con ingresos > 0.
- Comparación con el mes anterior al mismo día y resultado del año.
- Se rotula siempre que **no es una utilidad contable**, porque no incluye el costo del inventario vendido. La rentabilidad contable sigue sin calcularse.

**Botón del ojo:** oculta y muestra todos los importes, incluidos gráficas, tablas, vista ejecutiva y CSV. La preferencia se recuerda.

**Series financieras:** `GET /api/reports/finance-series?period&from&to`, solo administración. Ingresos, gastos operativos, resultado y margen por período, con la misma agrupación del tablero.

## Vista ejecutiva

Ventana con colores según los **objetivos que configura cada persona** (no son metas del sistema). Por defecto:

| Objetivo | Valor |
|---|---|
| Entregas a tiempo | 90 % |
| Entregados en 7 días | 70 % |
| Promedio de reparación | 5 días |
| Margen de caja | 20 % |

**Muestra:**

- cumplimiento de entregas;
- órdenes vencidas;
- tiempo promedio;
- productividad;
- solo para administración: ingresos, gastos, resultado y margen, y cuentas por cobrar.

## Mission Control Display

Conserva lo anterior:

- pantalla completa sin menú;
- reloj de Ecuador;
- actualización cada 20 s;
- ocultar datos financieros y personales;
- **Escape** para salir.

**Se añade:**

- **rotación configurable** (desactivada, 15, 30 o 60 s) entre indicadores, actividad e incidencias, y finanzas;
- puntos de posición;
- pulso discreto en las incidencias;
- ocultar las finanzas según la preferencia del ojo.

## Personalización (por persona, en este navegador)

La clave es `ordenes-pro:cc6:<usuario>`. Desde **Configuración** se puede:

- mostrar u ocultar secciones;
- reordenarlas con Subir y Bajar, desde el teclado;
- elegir la vista compacta o la expandida;
- fijar la rotación de pantalla completa;
- cambiar los objetivos;
- restaurar el diseño predeterminado.

Las secciones financieras nunca se muestran a quien no es administrador. No se guarda nada sensible.

**Capacidad del taller:**

- `POST /api/reports/capacity`, solo administración, con CSRF y auditoría `workshop_capacity`;
- entre 1 y 10.000 equipos; 0 o vacío la elimina;
- se guarda en `system_state` (`workshop_capacity`), **sin migración**.

## Rendimiento y estabilidad

- Una consulta por fuente, en paralelo: tablero, saldos y, para administración, resumen, series y cancelaciones.
- Solo se repinta lo que cambió (firma por bloque), sin reconstruir el DOM: no hay parpadeo y se conserva el desplazamiento.
- Los dos temporizadores (20 s y 1 s) se limpian al salir del módulo y al volver a entrar.
- Ante un error se conservan los últimos datos con el aviso «Datos desactualizados».
- Los indicadores de carga son un brillo en los valores, mientras no hay datos.

## Archivos

| Archivo | Cambio |
|---|---|
| `local/static/app.js` | `renderReports` nuevo, `cancellationReportPanel` y `cc6Executive`; `reportFinancePanel.paint`; rotación en `missionDisplay`. Se retira `missionFinancePanel`, sustituido. |
| `local/static/app.css` | Bloque «Centro de Control Técnico Premium 6.0», acotado a `.cc6`, `#view-module.cc6-view` y los diálogos `cc6-*`. |
| `local/reports.py` | Capacidad configurable y `buckets()`. |
| `local/mission_control.py` | `extra_ledgers`, `_cash_result` y `finance_series`. |
| `local/order_cancellations.py` | Detalle por orden en `stats()`. |
| `local/app.py` | Rutas `finance-series` y `capacity`. |
| `local/tests/test_control_60.py` | Pruebas nuevas. |

## Pruebas

`local/tests/test_control_60.py`, con base temporal y datos ficticios.

**Servidor:**

- capacidad solo de administración, validada y auditada, sin porcentaje inventado;
- gastos sin retiros ni depósitos, con el cálculo anterior intacto;
- capital invertido, resultado y margen;
- series coherentes con el resumen y solo para administración;
- detalle de cancelaciones.

**Interfaz (Playwright):**

- cabecera y botones;
- valores de las tarjetas iguales a los del servidor;
- alerta solo con pendientes;
- 8 gráficas;
- gastos $12,00 sin el retiro de $5,00;
- filtro «Hoy» conservado tras actualizar;
- Ver órdenes;
- tabla, PNG y ampliación con Escape;
- ojo persistente;
- vista ejecutiva;
- configuración persistente y restaurar;
- capacidad desde el tablero;
- Mission Control con rotación y Escape;
- CSV;
- sin desbordamiento en 1920, 1366, 1024, 390 y 320 px;
- sin errores de consola;
- sin cambios en pagos ni en movimientos de caja.

**Capturas:** `respaldos-ordenes-pro/capturas/control-60/`.
