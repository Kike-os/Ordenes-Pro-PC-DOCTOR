# ADI Assistant Premium 8.0 — Enterprise Intelligence (fases 1–6)

Rediseño del centro de conversación de ADI para administración, tarjetas inteligentes de órdenes, categorías con modo automático y memoria de la lista mostrada. Todo en **solo lectura**: ADI consulta datos reales y no modifica órdenes, pagos, facturas, caja, inventario ni clientes, ni envía mensajes externos.

## Fase 1 — Ventana, cabecera y redacción

- Tamaños: compacto 400×580, normal 460×680 (predeterminado), ampliado 620 de ancho y alto disponible, pantalla completa. Se mueve arrastrando la cabecera, se redimensiona con el asa y recuerda posición y tamaño en el equipo; nunca queda fuera de la pantalla (margen de 8 px). «Restablecer ventana» en el menú.
- Cabecera: avatar de 58 px, insignia 8.0, estado completo («Disponible», «Consultando información…», «Pensando…», «Hablando…»), sin recortes. En ventanas pequeñas la voz pasa al menú.
- Con el chat abierto se oculta el botón flotante y la robot 3D del botón se libera (un solo renderizador). Al minimizar vuelve el botón.
- Insignia «Administración · Solo lectura» con texto de ayuda.
- Campo de escritura: «Pregúntame lo que necesites…», hasta 5 líneas, Enter envía y Mayús+Enter salta de línea; botones Sugerencias, Borrar borrador, Detener (cancela la consulta y devuelve el texto al campo) y Enviar.
- Plurales correctos en ADI y en los resúmenes («1 orden», «13 citas por confirmar»).

## Fase 2 — Tarjetas inteligentes de órdenes

- `local/adi_cards.py` arma cada orden con datos reales: número, cliente, equipo, estado, ingreso y entrega prevista (DD/MM/AAAA), días de atraso, responsable, saldo pendiente (USD) y prioridad.
- Prioridad con color, texto e icono: Urgente (rojo), Pendiente (amarillo), En proceso (azul), Listo (verde), Cerrado (gris).
- Una tarjeta por orden: si una orden tiene varios avisos se reúnen sus motivos.
- Acciones con rutas existentes: Abrir orden (`#orders?id=N`), Seguimiento (`&section=history`), Cliente (`#clients?id=N`), Cartera (si hay saldo), WhatsApp y Copiar enlace (enlace interno de la orden).
- WhatsApp solo **prepara** el texto para copiarlo; ADI no envía mensajes.
- Resumen superior con chips (atrasadas, sin movimiento, citas por confirmar, sin fecha). 4 tarjetas visibles, «Ver N más», búsqueda, filtro por estado y orden por prioridad, mayor atraso o entrega más próxima.

## Fase 3 — Categorías, modo automático y memoria

- Categorías: Personal, Gerencia, Técnico, Clientes, Finanzas, Educación y Negocios, más «Más». Las que no caben en una fila pasan a «Más»; la elegida siempre queda visible.
- Modo automático (en «Más»): la categoría sigue al módulo abierto (Inicio y Reportes → Gerencia; Órdenes, Equipos y Mantenimientos → Técnico; Clientes, Citas, PQRS y Atención en vivo → Clientes; Facturación y Ventas → Finanzas; Inventario y Licencias → Negocios). Elegir una categoría a mano lo desactiva.
- Cada categoría tiene sus sugerencias; todas responden con datos reales también sin proveedor de IA (prueba automática). Finanzas incluye «Por cobrar» con la cartera real (misma fuente que Facturación › Cartera).
- Memoria de la lista: «abre la segunda», «¿y la tercera?», «seguimiento de la primera», «abre el cliente de la cuarta», «prepara el mensaje para la segunda», «la última». Se resuelve en el servidor con los ids de la última lista mostrada, en el orden visible (tras buscar u ordenar), enviados como texto. La consulta queda en el historial de la conversación.
- Correcciones: «listas para entregar», «se recibieron hoy» y «se entregaron hoy» ahora se reconocen (antes caían en la respuesta general).

## Fase 4 — Resumen gerencial por períodos

- `local/adi_executive.py`: resumen de **Hoy**, **Esta semana** (lunes a hoy) y **Este mes**, comparado con el período anterior de igual duración (ayer; la semana anterior hasta el mismo día; el mes anterior hasta el mismo día).
- Operación: órdenes recibidas y entregadas, presupuestos enviados, aprobados y rechazados, y citas agendadas.
- Finanzas: ventas, ingresos confirmados, facturación autorizada y egresos de caja. Usa las mismas fuentes que el tablero (`mission_control.ledgers`, extraído sin cambiar resultados).
- Ahora: órdenes activas, entregas vencidas, listas para entregar, citas por confirmar, por cobrar y cartera vencida.
- Cada cifra abre su módulo. La variación se muestra en unidades (conteos) o en % (importes). Sin porcentaje cuando el período anterior es 0. Una fuente no disponible se nombra; nunca se completa. No se calcula rentabilidad (no hay costos completos).
- Se pide en el chat («resumen gerencial», «resumen ejecutivo de la semana», «cómo vamos este mes») o con las sugerencias de Gerencia y Finanzas. Los botones Hoy / Semana / Mes recalculan con `GET /api/adi/admin/summary?period=` (solo administración).

## Fase 5 — Historial y notificaciones

- Historial con buscador (títulos y mensajes), vistas Recientes / Fijadas / Archivadas y grupos por fecha en hora de Ecuador: Fijadas, Hoy, Ayer, Últimos 7 días, Este mes y Anteriores.
- Menú por conversación: Renombrar (Enter guarda, Escape cancela), Fijar o quitar de fijadas, Archivar o desarchivar, y Eliminar con confirmación («no se puede deshacer»; el foco empieza en Cancelar). Usa las rutas existentes de `/api/adi/conversations/<id>` (privadas por usuario). Sin la migración 125, fijar y archivar se ocultan.
- En pantalla completa (≥ 900 px) el historial queda fijo a la izquierda y la conversación a la derecha. Escape primero cierra el menú abierto, luego el historial y por último la pantalla completa.
- Con el chat cerrado, ADI revisa los avisos cada 10 minutos (solo con la pestaña visible). Los avisos no vistos en la sesión suman al contador del botón y la robot reacciona. Un aviso ya contado no vuelve a contar. Al abrir, se muestran las tarjetas actualizadas.
- Una respuesta que llega con el chat minimizado también suma al contador.
- Correcciones: al abrir una conversación guardada se perdían sus primeros mensajes (contador interno sin reiniciar). Escape dentro de un menú cerraba todo el historial.

## Fase 6 — Centro de configuración, voz y rendimiento

- Configuración → Personalidad y Voz de ADI → **ADI Assistant Premium — Centro de configuración**: categoría predeterminada, modo automático, tamaño de la ventana, tarjetas de órdenes visibles (3, 4, 5 u 8), período del resumen gerencial, mostrar avisos al abrir, contador de avisos nuevos, sonidos y leer respuestas en voz alta. «Restablecer valores» vuelve a los predeterminados.
- `local/adi_prefs.py`: preferencias **por usuario** en `system_state` (clave `adi_prefs:<id>`), sin migración. Lista cerrada de valores; lo desconocido se ignora. Solo administración (`GET/POST /api/adi/assistant/prefs`, con CSRF).
- Se aplican en cualquier equipo. Los cambios hechos en la ventana (categoría, modo automático, tamaño, sonido y voz) también se guardan para el usuario. Si el usuario nunca guardó nada, la ventana conserva lo del equipo.
- Voz: el micrófono solo se abre al pulsarlo. Leer en voz alta, abrir el asistente o enviar consultas no lo activan (prueba automática que cuenta cualquier intento de abrirlo).
- Rendimiento: con el chat abierto no hay renderizador 3D en el botón; las tarjetas muestran como máximo 40 órdenes; la revisión de avisos se detiene con la pestaña oculta o el chat abierto. Medición en la prueba con 50 órdenes y la máquina ocupada por la suite: buscar + ordenar + expandir 2,5 s (incluye la herramienta de prueba), tarea larga máxima 533 ms (incluye la carga de la página) y 2 681 elementos en el panel.

## Archivos

| Archivo | Cambio |
|---|---|
| `local/adi_prefs.py` (nuevo) | Preferencias del asistente por usuario. |
| `local/adi_executive.py` (nuevo) | Resumen gerencial por períodos y su tarjeta. |
| `local/mission_control.py` | `ledgers()` y `total_between()` compartidos (mismo resultado del tablero). |
| `local/adi_cards.py` (nuevo) | Tarjetas de órdenes, prioridades, texto de WhatsApp, resumen y referencias («abre la segunda»). |
| `local/adi_modes.py` | Categorías Gerencia y Finanzas; título y resumen de la tarjeta de avisos. |
| `local/adi.py` | Plurales, cartera por datos y reconocimiento de consultas. |
| `local/adi_exec.py` | Plurales. |
| `local/app.py` | Enriquecimiento de tarjetas y resolución de referencias en `/api/adi/admin` y `/api/adi/admin/alerts`. |
| `local/static/adi-widget.js` | Ventana, cabecera, redacción, tarjetas, categorías, modo automático y memoria. |
| `local/static/adi-crystal/living.js` | Un solo renderizador con el chat abierto. |
| `local/static/app.css` | Bloques acotados a `#adi-widget.adi-v2.adi-center`. |
| `local/tests/test_adi_premium_80.py`, `test_adi_cards_80.py`, `test_adi_context_80.py`, `test_adi_executive_80.py`, `test_adi_history_80.py`, `test_adi_config_80.py`, `test_adi_center_60.py`, `test_appointments_adi.py` | Pruebas de servidor y de navegador (1366, 390 y 320 px). |

## Pendiente

- Medir FPS y fluidez reales en Chrome, Edge y Firefox de la oficina.
- La memoria de la lista se reinicia al recargar la página o abrir otra conversación (las tarjetas no se guardan en el historial).
