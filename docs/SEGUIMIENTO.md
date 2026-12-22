# Seguimiento de Órdenes (inicio)

Módulo de solo lectura que muestra **una tarjeta por orden** con su último movimiento. Sustituye a la lista de los tres últimos movimientos, donde una misma orden aparecía repetida. No borra ni modifica historial: todos los eventos siguen en `order_history` y se ven al desplegar cada tarjeta.

- **Contadores** calculados con las órdenes reales: En espera, En proceso, Esperando respuesta (cliente o presupuesto), Listas para entregar y Entregadas. El sistema no tiene un estado «diagnóstico» propio, así que no se muestra un contador con ese nombre. Los de un solo estado sirven también de filtro.
- **Tarjeta**: número de orden, cliente, tipo/marca/modelo, estado con color e icono, etapas, último movimiento con fecha y hora exactas y tiempo transcurrido, técnico responsable, quién registró la última actividad y prioridad (solo si es baja, alta o urgente). Los datos que no existen no se muestran.
- **Etapas** (Recibido → En proceso → Listo → Entregado): la actual, las completadas **solo si constan en el historial**, las anteriores sin evidencia marcadas como «sin registro» (línea discontinua) y las pendientes. No existe un estado «cancelada» en el sistema.
- **Herramientas**: buscador por orden, cliente o equipo; filtros por estado, técnico y fecha del último movimiento; «Ver detalles»; historial cronológico desplegable; paginación de 8 órdenes.
- **Actualización**: consulta cada 30 s mientras el inicio está visible (se detiene con la pestaña oculta o al salir). «En vivo · sincronizado HH:MM» solo aparece si la última consulta funcionó; si falla, indica la hora del último dato. Un movimiento nuevo anima su tarjeta y un cambio de estado genera un aviso.
- **Servidor**: `GET /api/tracking` (una consulta agrupada más los contadores) y `GET /api/tracking/<id>` (historial completo de la orden); requieren sesión. Código en `local/tracking_board.py`.

## Tabla compacta (1.5.109)

- El seguimiento pasa de tarjetas a una **tabla** con una fila por orden: Orden (con equipo), Cliente, Estado (con la línea de etapas), Último movimiento (fecha, tiempo transcurrido y quién lo registró), Técnico (con la prioridad si no es normal) y Acciones («Ver» e «Historial»). En tabletas se oculta la columna Técnico y en teléfonos cada fila se muestra como ficha.
- Se eliminaron los cinco contadores internos, que repetían los indicadores superiores. Las **seis tarjetas de estado** del inicio filtran ahora la tabla al pulsarlas (y dejan de filtrar al pulsarlas otra vez); sus números se actualizan con cada sincronización.
- La búsqueda queda siempre visible; estado, técnico y fechas están en «Filtros», con los filtros activos como etiquetas retirables.
- El historial de cada orden se despliega bajo su fila y se mantiene abierto durante las sincronizaciones. No cambia nada del historial ni de los datos.

## Carrusel de altura fija (1.5.127)

El panel «Seguimiento de Órdenes» del inicio ya no crece con el número de órdenes: muestra **tres órdenes** en una ventana de altura fija (189 px en escritorio) y las secciones inferiores no se desplazan.

- **Avance automático:** una fila cada 6 segundos, con una transición vertical de unos 520 ms. Funciona como una cinta: entra la orden siguiente y sale la primera; el DOM nunca tiene más de las filas visibles y la que entra. Al mostrar las tres últimas vuelve a las tres primeras. No hay botón para activarlo o desactivarlo.
- **Pausas:** con el cursor sobre el panel, con el foco dentro (buscador, botones, filtros), al tocar la tabla (se reanuda 4 s después de soltar), con cualquier ventana abierta (historial, edición, menús), con búsqueda o filtros activos y con la pestaña oculta. Al terminar la interacción se espera el intervalo completo antes de volver a moverse. Con «movimiento reducido» no hay avance automático: quedan los controles manuales.
- **Controles:** flechas discretas para retroceder y avanzar, indicador «Mostrando órdenes 4–6 de 20» y «Ver todas las órdenes», que abre el módulo Órdenes (búsqueda, filtros y 10, 20 o 50 por página).
- **Búsqueda:** por número de orden, cliente, equipo, marca, modelo, serie y **estado**. Al buscar o filtrar el carrusel se detiene y muestra los resultados («Resultados 1–3 de 7») con los mismos controles.
- **Datos:** el navegador pide bloques de 12 órdenes (`/api/tracking?size=12&page=N`) solo cuando hacen falta; funciona igual con miles de órdenes. Cada 30 s se vuelven a pedir las filas visibles: si algo cambió y nadie está interactuando se actualizan en su sitio; si hay una interacción en curso, se aplica al terminar. Nunca se sustituyen filas durante la transición.
- **Historial:** se abre en una ventana («Historial · PCD-…») en lugar de desplegarse bajo la fila, para no alterar la altura del panel.
- Espaciado vertical reducido (filas de 52 px; antes ~58). En pantallas de hasta 860 px cada orden es una tarjeta de 178 px.

Pruebas: `local/tests/test_tracking_board.py` (bloques, búsqueda por estado, tamaños de página) y comprobación en navegador con 1, 2, 3, 5, 20, 45 y 100 órdenes.

## Columna «Acciones» sin cortes (publicado en la versión 1.5.132)

**Causa del botón cortado:** la tabla usa columnas de ancho fijo y la de acciones tenía el 15 % para tres botones con texto; al añadirse el de la tarjeta, el último sobresalía de la celda y el contenedor (que recorta para mantener la altura fija) lo cortaba.

**Solución:** la columna de acciones tiene un ancho propio en píxeles calculado para sus cuatro botones, y los botones no encogen ni saltan de línea.

- Cuatro acciones del mismo tamaño en una fila: **Ver** (detalle de la orden), **Historial** (movimientos, con su contador), **QR** (tarjeta de seguimiento con el QR y el código de barras) y **Ticket** (ticket de la orden).
- Desde 1600 px de ancho llevan icono y nombre (84 × 32 px); por debajo, solo el icono (32 × 32 px) con el nombre en la descripción emergente y en la etiqueta accesible.
- Entre 861 y 1180 px la tabla se desplaza horizontalmente dentro de su panel si hace falta. Hasta 860 px cada orden es una tarjeta con los cuatro botones en cuadrícula de dos columnas.
- Cliente y técnico muestran el nombre completo en la descripción emergente cuando se truncan.

Comprobado a 1920, 1440, 1280, 1024, 768, 390 y 320 px, y con los visores equivalentes al 125 % y 150 % de zoom en una pantalla de 1920 px: ningún botón cortado ni montado, fila de 52 px, sin desbordes.

## Listado profesional y indicador de progreso (octubre de 2026)

**Columnas.** Orden (código completo, icono y equipo), Cliente (nombre en hasta dos líneas y teléfono), Estado (etiqueta e indicador de progreso), Último movimiento, Técnico y Acciones. Cuando un texto no cabe se recorta con puntos suspensivos y el contenido completo queda en la descripción emergente.

**Acciones según el ancho.**

- 1360 px o más: Ver, Historial (con su contador dentro del botón), QR y Ticket con su nombre.
- 1181–1359 px: «Ver» con nombre y las otras tres como iconos.
- 861–1180 px (tableta): «Ver» y un menú «Más» con Historial, QR y Ticket; el técnico pasa bajo el cliente. Sin desplazamiento horizontal.
- 860 px o menos (teléfono): una tarjeta por orden con «Ver» y «Más».

El menú «Más» se abre anclado al botón, admite flechas, se cierra con Escape, al pulsar fuera o al desplazar, y devuelve el foco.

**Búsqueda y orden.** Se busca por orden, cliente, equipo, marca, estado o número de serie. El encabezado «Último movimiento» invierte el orden (más reciente o más antiguo primero); lo aplica el servidor (`sort=reciente|antiguo`).

**Indicador de progreso.** Cuatro barras (Recibido, En proceso, Listo, Entregado) que reflejan solo el estado real de la orden; no hay avances por tiempo.

- Etapa completada: iluminada. Etapa actual: una luz la recorre tres veces al pintarse y de nuevo al pasar el cursor; no es una animación continua. Pendientes: oscuras. Etapa sin registro en el historial: rayada.
- Listo para entregar o en espera de entrega: verde suave. Entregado: todas las barras en verde y una marca de verificación.
- Cuando el listado detecta que una orden pasó a «Entregado», las barras se llenan de izquierda a derecha y aparece un destello breve con dos estrellas, una sola vez. Si el estado se revierte, el indicador retrocede.
- Con «reducir movimiento» activado no hay animaciones y los estados siguen visibles.

## Altura del panel según las órdenes visibles

**Causa del espacio vacío.** La regla `.tracking-carousel{height:calc(var(--track-head) + 3*var(--track-row) + 2px)}` fijaba la altura del panel a tres filas, hubiera una, dos o ninguna orden; la celda vacía (`td.tracking-empty`) también reservaba tres filas. No intervenían `flex`, `min-height` ni contenedores padres.

**Corrección.** El panel mide exactamente lo que muestra: la altura usa `--track-shown`, que el componente fija con el número real de filas visibles (entre 1 y el máximo). Se muestran las cinco órdenes con movimientos más recientes, en cualquier pantalla. Con más órdenes de las visibles, la altura se mantiene y el recorrido es interno, con las flechas y el avance automático de siempre. Las flechas se ocultan cuando no hay más órdenes que las visibles; el contador y «Ver todas las órdenes» quedan inmediatamente bajo la última fila.

Comprobado en navegador con 0, 1, 2, 5, 10 y 50 órdenes a 1440, 820 y 390 px: separación de 1 px entre la última fila y el borde del panel, y 8 px hasta el pie, en todos los casos.

## Botón «Historial»

Icono de historial (reloj con flecha), texto y contador separados con un espacio uniforme. El contador es una insignia redondeada dentro del botón, con el número real de movimientos de esa orden (hasta tres dígitos sin deformar las acciones; `999+` si hubiera más) y `0` cuando no hay ninguno. Se actualiza solo cuando el listado detecta un movimiento nuevo y muestra entonces un destello rosado, una sola vez. Entre 1181 y 1359 px el texto se omite y quedan icono y contador; en tableta y teléfono la acción está en el menú «Más» con su contador. Al pulsarlo abre el historial de esa orden, nunca el de otra.

## Botón Historial y contador estable (13/10/2026)

El contador del botón «Historial» hacía crecer el botón con dos o más dígitos (de 116 a 134 px con «999+») y descuadraba las demás acciones. Ahora:

- **Contador estable global** (`stableCount` y `countText` en `app.js`, clase `.stable-count`): píldora de 35 × 23 px, cifras tabulares, sin salto de línea. Por encima de 999 muestra «999+»; el valor real queda en `data-count` y en el título. Cada módulo conserva su color con su propia clase.
- **Acciones de Seguimiento**, con tamaños fijos por ancho de pantalla: desde 1360 px, «Historial» mide 146 × 38 px y todos los botones 38 px de alto (QR y Ticket muestran su texto desde 1600 px); entre 1181 y 1359 px, variante compacta de 74 × 34 px con icono y contador; hasta 1180 px las acciones secundarias siguen en el menú «Más».
- Comprobado con 0, 1, 8, 9, 10, 12, 99, 100, 125, 999 y 1000 en 1920, 1440, 1366, 1280, 1024, 820, 390 y 320 px: no cambian el botón, las columnas, la altura de fila ni la posición de los demás botones.

Los otros contadores revisados (avisos, ADI, asistencia en vivo, grupos de presupuestos) ya limitan su texto o no desplazan a sus vecinos; no se modificaron.

## Seguimiento de Órdenes ultracompacto (1.5.150)

- **Encabezado en una línea**: título, indicador «En vivo» discreto y enlace «Historial completo»; buscador y «Filtros» en una fila de 36 px.
- **Filas de 54 px en escritorio** con ancho fijo por columna: el contenido de una columna nunca desplaza a las demás. Cliente, técnico y último movimiento se recortan en una línea; el texto completo queda en la descripción emergente y en el detalle de la orden.
- **Acciones**: Ver, Historial (con contador de ancho estable: 1, 42, 128, 999+), QR y Ticket, alineadas a la derecha. Entre 861 y 1180 px, y en celulares, quedan «Ver» y el menú «Más» con Historial, QR y Ticket (teclado, Escape y foco). No se elimina ninguna función.
- **Estados**: Procesando azul, Entregado verde, Listo para entregar turquesa, pendientes (En espera, respuesta del cliente, presupuesto) ámbar y cancelados rojo, con icono y texto.
- **Órdenes con varios equipos**: cada fila es un equipo. El enlace muestra el identificador de la orden y la etiqueta «Equipo 2/3» el equipo (su código individual está en la descripción emergente). El indicador de la fila es el estado de ese equipo; debajo figura el **estado general de la orden**, calculado por `equipment.overall` con todos sus equipos: nunca dice «Orden completada» mientras quede un equipo sin entregar («Entrega parcial», «Atención en curso»…). El servidor lo entrega en `group` dentro de cada fila de `/api/tracking`.
- **Celulares**: una tarjeta por equipo (orden y equipo, estado, cliente y técnico, último movimiento, acciones), sin desplazamiento horizontal.
- Solo cambia la presentación: no se modifican estados, historiales, clientes, equipos, órdenes, QR, tickets ni la búsqueda.

## Estado «En revisión por falla recurrente» (1.5.162)

- Código `revision_recurrente` (migración `057_recurring_review.sql`), color ámbar oscuro e icono de revisión circular, en el selector de estados, el Seguimiento de Órdenes, el Centro de Seguimiento Técnico (atención), el detalle, la tarjeta y la página pública de seguimiento (etapa «Diagnóstico y reparación» / «En proceso»).
- Misma orden y mismo número: no se crea otra orden. Al elegirlo se pide el **motivo** (obligatorio, mínimo 10 caracteres) y el **técnico responsable** (por omisión, el asignado). También desde la edición completa de la orden (el comentario es el motivo).
- Cada revisión queda en `order_recurrences` (inmutable): número de vez, fecha y hora, técnico, quién la registró, estado anterior y, si el equipo ya estaba entregado, **reingreso** con la fecha de la entrega original. El historial anterior (diagnósticos, reparaciones, estados) no se toca; la entrada del historial dice «Revisión por falla recurrente n.º N · Técnico responsable · Motivo».
- Conteo: «Revisión n.º N» en el Seguimiento de Órdenes y el bloque «Revisiones por falla recurrente» en el detalle. Las observaciones y resultados de pruebas se registran como siempre (seguimiento, hallazgos, recomendaciones).
- Órdenes con varios equipos: cada equipo (E01, E02…) tiene su propio estado, así que solo cambia el equipo afectado y el estado general de la orden se recalcula.
- Después se continúa con los estados normales (Procesando, Listo para entregar, Entregado). Al volver a entregar se registra la nueva entrega y su mantenimiento preventivo.

## Tabla «Seguimiento de Órdenes» · Enterprise Pro (1.5.204)

**Fallos corregidos.** Las celdas tenían una altura fija y se cortaban con puntos suspensivos los nombres de clientes y técnicos, el equipo, el saldo y la fecha del último movimiento. Entre 1024 y 1280 px, además, el estado largo («Esperando respuesta del cliente») se salía de su celda.

**Ahora ningún texto se recorta:**

- Cliente, técnico, equipo, estado, saldo y último movimiento pasan a otra línea si no caben.
- El carrusel (5 filas, giro cada 6 s y botones ▲▼) sigue funcionando. La altura uniforme que necesita para desplazarse una fila exacta la mide `fitRows()` con la fila más alta realmente dibujada. Solo crece mientras gira, para no saltar, y se recalcula al cambiar el ancho de la ventana.

**Columna Estado:**

- Estado de la orden y saldo en la misma línea; debajo, el progreso con etapas reales.
- Debajo del progreso, el **presupuesto vigente** con su estado real: esperando aprobación, aprobado, aprobado parcialmente, rechazado o revisión solicitada.
- Si el presupuesto ya está aprobado y la orden sigue en «Aprobación de presupuesto» o «Esperando respuesta del cliente», se marca «· actualizar estado» con borde discontinuo. La tabla **nunca** cambia el estado por su cuenta: eso lo hace el personal desde la orden.

**Búsqueda:** por orden, cliente, **teléfono** (con o sin espacios ni guiones, a partir de 6 dígitos), marca, modelo, serie, estado y tipo de equipo.

**Sincronización:**

- La tabla se actualiza cada 30 s, y en el acto al volver a la pestaña.
- La firma de cada fila incluye el estado del presupuesto, así que una aprobación redibuja la fila.
- Si la orden esperaba esa decisión, al aprobarse pasa a «Procesando» (lo hace el servidor al registrar la decisión).

**Comprobado:**

- Sin textos cortados ni elementos montados a 1920, 1536, 1440, 1366, 1280, 1100, 1024, 910, 853, 768, 600, 390 y 320 px, con nombres de cliente de hasta 74 caracteres y técnicos con nombres compuestos. Los anchos de 1536, 910 y 853 px equivalen a un zoom del 125 % o del 150 %.
- Botones Ver, Historial (con el número real de movimientos), QR e Imprimir.
- Búsqueda, filtro, ordenación y Escape.
- Aprobación de un presupuesto reflejada sin recargar.

## Activas, Entregadas y Todas; altura fija (1.5.224)

Esta versión reemplaza el carrusel de la 1.5.127. El panel del Inicio tiene ahora una **altura fija**:
- **Lista:** 380 px en escritorio y tableta, y 440 px en móvil (como máximo el 62 % de la pantalla). Tiene desplazamiento interno y **páginas de 25 órdenes**.
- **Tamaño constante:** el panel mide lo mismo con 1 o con 500 órdenes y no desplaza «Centro de Seguimiento Técnico» ni «Citas de Hoy».
- **Sin desplazamiento automático.** La sincronización (cada 30 s y al volver a la pestaña) cambia solo las filas que cambiaron. Conserva la posición, la página, la fase, la búsqueda y los filtros. Si alguien está interactuando, espera a que termine.

**Fases** (solo cambian lo que se ve; nunca el estado de una orden):

| Fase | Muestra |
| --- | --- |
| **Activas** (por omisión) | Toda orden que no está «Entregado», incluidas las reabiertas por garantía o falla recurrente. |
| **Entregadas** | Las entregadas, para consultarlas. |
| **Todas** | Activas y entregadas. |

- Se combinan con la búsqueda (orden, cliente, teléfono, serie, modelo) y con los filtros de estado, técnico y fechas.
- Elegir el estado «Entregado» lleva a Entregadas; cualquier otro estado, a Activas.
- La fase elegida se recuerda en la pestaña del navegador.

**Contadores compactos** (con la fecha del taller, America/Guayaquil):
- Activas
- Listas para entregar (listo y en espera de entrega)
- Entregadas hoy

Las estadísticas históricas no cambian.

**«Entregado» no es «pagado».** Una orden entregada con saldo:
- sale de Activas;
- queda en la alerta «N entregadas con saldo · $…», que filtra exactamente esas órdenes;
- sigue en el reporte de saldos por cobrar;
- sigue en el indicador «por cobrar» del resumen de Caja.

El indicador «por cobrar» que calcula el resumen de Caja en el servidor (`cash_sessions.indicators`) **excluía las órdenes entregadas** y sumaba de menos lo pendiente de cobro. Se corrigió. La pantalla de Caja no lo muestra hoy; el reporte de saldos ya era correcto. Al pagar el saldo, la orden sale de la alerta y sigue entregada.

**Reapertura.** Revertir una entrega (solo administración) o pasar a «revisión por falla recurrente» la devuelve a Activas. El cambio queda en el historial y en la auditoría, y no se borra ningún evento.

**Servidor:** `GET /api/tracking` admite:
- `phase=activas|entregadas|todas|listas`; sin el parámetro, todas, como antes;
- `balance=1`, solo con saldo pendiente.

Devuelve además `phases`, con los contadores, las entregadas con saldo y su importe.

**Pruebas:**
- `local/tests/test_tracking_phases.py`;
- navegador con 55 órdenes ficticias a 1366, 820, 390 y 320 px, con la altura constante de 1 a 55 resultados, las páginas, la alerta de cobro, la sincronización y el teclado.

## Cascada automática (1.5.225)

A pedido de administración vuelve el movimiento automático, ahora lento y con pausas:

- **Altura fija** para unas 4 órdenes en escritorio (2 tarjetas en teléfonos y tabletas de hasta 860 px), **sin barra visible**.
- Cada orden queda **unos 5 s** y la lista avanza una fila con una **transición de 850 ms**. Al terminar sigue con la primera **sin salto**:
  las filas rotan en su sitio, sin copias. Con más de 50 órdenes continúa con la página siguiente y luego vuelve a la primera.
- **Quieta** cuando todas caben (4 o menos en escritorio).
- **Se detiene** con el cursor encima, con el foco dentro (buscador, botones), con texto seleccionado, con ventanas abiertas, con la pestaña
  oculta y con «reducir movimiento»; se reanuda unos 5 s después. Un indicador muestra «En movimiento», «En pausa» o «Movimiento reducido».
- Recorrido manual sin barra: flechas del pie, rueda del ratón y teclas ↑ ↓ con el foco en la lista.
- Cambiar fase, filtros o búsqueda, o recibir datos nuevos, reinicia el recorrido desde la primera.
- **Un solo temporizador** para todo el panel (medido: nunca menos de 5 s entre órdenes, aunque se vuelva al Inicio varias veces).
- **Orden por prioridad** por omisión (`sort=prioridad`): urgentes y de prioridad alta; después, como el Centro de Seguimiento Técnico,
  lo que espera aprobación o respuesta, lo que está en proceso y lo listo para entregar; luego lo recibido y al final lo entregado. El
  encabezado «Último movimiento» alterna prioridad → más reciente → más antiguo. Ordenar no cambia ninguna orden.
- La fila de filtros tiene altura reservada (muestra la vista actual cuando no hay filtros): filtrar no mueve los paneles de abajo.

Pruebas: `test_tracking_phases.py` (orden por prioridad) y la suite de navegador `cascada` (19 comprobaciones con tiempos medidos).

## Seguimiento Técnico Premium 5.0 · fase 1 (v1.30.9)

Ventana «Agregar seguimiento» compacta (Enterprise Compact):

- **Encabezado único**: número de orden con botón copiar, cliente, equipo, estado, técnico y fecha/hora. A la derecha: indicador de borrador, Historial, Maximizar/Restaurar y Cerrar. Se quitó la ficha duplicada de la sección 1.
- **Información general en una fila**: tipo, prioridad, presupuesto relacionado y fecha/hora (dos columnas en tableta, una en móvil).
- **Tipos nuevos**: diagnóstico electrónico, mantenimiento preventivo/correctivo, placa madre, microelectrónica, BIOS, software, componentes, solicitud de autorización, repuesto recibido, control de calidad, garantía, seguimiento de pago y notificación de retiro. **Ninguno cambia el estado de la orden**: el estado se sigue cambiando solo desde su editor y con sus reglas.
- **Información técnica interna** (candado, «Confidencial» y aviso): descripción técnica, diagnóstico, procedimientos y observaciones en dos columnas; desplegable con componentes afectados, mediciones, pruebas, resultados, repuestos utilizados, recomendaciones técnicas y próximo procedimiento. Los complementarios se guardan en `order_followup_details` (migración 152, inmutable: no admite cambios ni borrados). Sin la migración, la ventana muestra un aviso y el seguimiento se guarda igual. Nada de esto llega al enlace público, al portal ni a los mensajes.
- **Editor de cada campo**: ADI, deshacer, rehacer, copiar y ampliar en la misma fila de la etiqueta; contador, punto de «modificado» y crecimiento automático.
- **Borrador automático** cada 20 s si hubo cambios (y al recuperar la conexión). No notifica, no publica y no cambia estados. Las evidencias no forman parte del borrador.
- **Pegar imágenes** (Ctrl+V) dentro de la ventana: pasan por la misma cola, validación de tipo real y límites que los archivos elegidos.
- **Historial lateral**: seguimientos anteriores con búsqueda y filtro por tipo, sin cerrar la ventana ni perder lo escrito. Escape cierra solo el panel.

Pendiente en fases siguientes: tarjeta de presupuesto, comparación e informe de ADI, PDF A4 del seguimiento, pestañas de comunicación, Smart Link, plantilla `pcdoctor_seguimiento_tecnico_v2` (la aprueba Meta), clasificación y orden de evidencias e integración de batería. La prioridad «crítica» exigiría cambiar una restricción de la tabla existente (no aditivo), por lo que se mantienen baja/normal/alta/urgente.

## Seguimiento Técnico Premium 5.0 · fase 2 (v1.30.10)

- **Tarjeta de presupuesto** (sección 1, solo lectura): cotizado, autorizado, pagado, saldo, % pagado y estado de pago del presupuesto elegido en «Presupuesto relacionado» (o el más reciente), más el saldo total de la orden. Las cifras salen tal cual de `quotes.summary` (que toma el saldo de `equipment.money`, la única fuente). Nada se calcula ni se modifica en la ventana. Acciones: PDF del presupuesto y «Ver presupuestos de la orden» (pide confirmación si hay cambios sin guardar).
- **Generar informe profesional con ADI** (encabezado de la información interna): reúne las secciones internas escritas y usa el modo «informe» existente de ADI, con sus tipos (electrónica, BIOS, almacenamiento, etc.).
  - Muestra el texto registrado y la propuesta editable, lado a lado.
  - Acciones: Generar, Regenerar, Copiar, Aplicar y Cancelar.
  - Nada cambia hasta pulsar «Aplicar». Si el campo ya tiene texto, pide confirmación, y el cambio se puede deshacer con el botón Deshacer del campo.
  - Se aplica solo a campos internos: la comunicación al cliente queda para la fase 3.
- **Vista previa e informe A4** (botón «Vista previa» del pie): documento interno marcado como «Documento interno · Confidencial».
  - Cabecera: logotipo original, PC-DOCTOR S.A., dirección, WhatsApp, correo y sitio web.
  - Contenido: ficha de la orden, información técnica, comunicación al cliente, número de evidencias y próxima acción. Las secciones vacías se omiten.
  - «Imprimir o guardar PDF» usa la ventana de impresión del navegador.
  - Estilos en `static/seguimiento-informe-a4.css`, sin estilos en línea, de acuerdo con la CSP.

## Seguimiento Técnico Premium 5.0 · fase 3 (v1.30.11)

- **Pestañas de comunicación** (sección 3): Informe técnico, WhatsApp, Correo y Portal. Se usan con el mouse o con el teclado (flechas, Inicio, Fin).
  - **Informe técnico**: contiene el mensaje para el cliente, las recomendaciones y el interruptor de publicación.
  - **WhatsApp**: vista previa del contenido con el saludo, el enlace enmascarado y la plantilla aprobada que corresponde al tipo de seguimiento, más el estado de WhatsApp Business y el número de destino.
  - **Correo**: asunto, cuerpo y estado de Mail Pro.
  - **Portal**: muestra si el mensaje se publicará y cómo lo verá el cliente.
  - Las vistas previas no envían nada. El envío real sigue siendo el compositor existente, con plantillas aprobadas, la ventana de 24 h y la revisión antes de enviar.
- **Smart Link** (pestaña Portal): muestra el enlace vigente enmascarado, con botones para copiar el enlace de seguimiento, el estado de cuenta y el texto para compartir, más «Ver como cliente» y el QR del seguimiento. No crea ni revoca enlaces.
- **ADI Privacy Guard en lo que ve el cliente**: el servidor rechaza un mensaje o una recomendación que contenga una contraseña o clave con su valor, o un dato de tarjeta. La ventana lo avisa mientras se escribe y no guarda ni hace el borrador automático. Teléfonos, series, IMEI y precios no se bloquean.
- **Guardar y notificar**: primero se elige el canal (los que no tienen dato o configuración quedan desactivados, con el motivo) y se confirma. Luego se guarda y se abre el compositor con ese canal y la plantilla del tipo. Nada se envía hasta confirmar el envío allí.
- **Plantilla propuesta** `pcdoctor_seguimiento_tecnico_v2`: ver `WHATSAPP-PLANTILLAS-PROPUESTAS.md`. La aprueba Meta.

## Seguimiento Técnico Premium 5.0 · fase 4 (v1.30.12)

- **Evidencias clasificadas**: al adjuntar, cada archivo admite:
  - una clasificación: Antes, Durante, Después, Componente dañado, Componente nuevo, Prueba realizada o Control de calidad;
  - una descripción interna de hasta 300 caracteres;
  - un orden, con los botones Subir y Bajar.
- **Cómo se guarda**: todo eso va en la tabla `order_followup_file_meta` (migración 153), que se escribe una sola vez al guardar el seguimiento y, como las evidencias, no admite cambios ni borrados. Las evidencias y su contenido no cambian.
- **Dónde se ve**: el historial de la orden muestra las evidencias en el orden elegido, con su clasificación y descripción. Ambas son internas: el enlace público no las muestra, y la visibilidad de cada archivo sigue siendo la de siempre, privada por defecto.
- **Sin la migración 153**, la ventana no muestra estos controles y el seguimiento se guarda igual.
- Siguen disponibles arrastrar y soltar, pegar desde el portapapeles, las miniaturas, el visor ampliado y el selector de visibilidad.
- **Informe A4**: la vista previa lista las evidencias en orden, con su clasificación, visibilidad y descripción.
- **Salud de batería** (sección 1): usa el componente compartido `BatteryWidget` con la lectura vigente de la orden: salud en %, con el desgaste como complemento, nunca invertido. Pulsarlo abre la gestión de batería existente; en la ventana es solo de lectura.
