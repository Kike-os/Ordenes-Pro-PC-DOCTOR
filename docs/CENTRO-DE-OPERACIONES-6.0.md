# Centro de Operaciones Premium 6.0 · Enterprise Compact

Rediseño del inicio del panel (`#view-home`, `.operations-home`). Se conservan el logo, el fondo, la paleta y los estados internos.

## Tarjetas de estado

| Estado interno | Nombre | Icono Lucide | Color existente |
|---|---|---|---|
| `pendiente` | En espera de diagnóstico | ClipboardSearch | gris azulado `#94a3b8` |
| `reparacion` | Reparación en proceso | Wrench | azul `#3b82f6` |
| `esperando_cliente` | Esperando respuesta del cliente | MessageCircleMore | ámbar `#f59e0b` |
| `presupuesto` | Pendiente de aprobación de presupuesto | FileCheck2 | violeta `#a78bfa` |
| `listo` | Listo para entregar | PackageCheck | verde esmeralda `#10b981` |
| `entregado` | Entregado | CheckCheck | turquesa `#2dd4bf` |

- **Diseño:** icono de 26 px sobre un fondo translúcido de su color, contador de 30 px y nombre en 13 px. Las tarjetas miden unos 105 px de alto a 1366 px; antes medían unos 150 px.
- **Clic en la tarjeta:**
  - filtra el «Seguimiento de Órdenes» del inicio, y un segundo clic quita el filtro;
  - la tarjeta seleccionada se resalta con su color;
  - «Entregado» cambia la lista a la vista de entregadas.
- **Flecha de la esquina superior derecha:** abre Órdenes con ese estado (`#orders?status=`).
- **Contador en cero:** la tarjeta queda atenuada.
- **Actualización de contadores:** se repintan con `/api/dashboard` cada 60 s y con cada sincronización del seguimiento.

## Barra de entregas vencidas

- **Fuente:** `/api/dashboard` devuelve `overdue_orders`, con un máximo de 50, la más antigua primero.
  - Usa la misma regla que `overdue_by_status`: tiene fecha estimada, esa fecha ya pasó y el estado no es `entregado` ni `espera_entrega`.
  - Es solo lectura.
- **Sin vencimientos:** la barra queda oculta.
- **Una entrega vencida:** muestra el código, el cliente y la fecha estimada, con el botón «Ver orden».
- **Varias entregas vencidas:** muestra la cantidad y el botón «Ver órdenes», que despliega la lista; cada fila tiene su propio «Ver orden».
- **Al entregar la orden:** el servidor deja de incluirla y la alerta se retira sola.
- **Sin parpadeos:** la barra solo se repinta cuando cambia la lista.

## Cabecera y diseño adaptable

- **Botones:** Registrar cliente, Nueva orden (la acción principal) y Agendar cita, con 36 px de alto.
- **Columnas de las tarjetas:**
  - 6 en una fila en escritorio (1366 y 1920 px);
  - 3 en tableta;
  - 2 en celular, incluido el ancho de 320 px.
- **Movimiento reducido:** se respeta y quita las transiciones.

## Pruebas

`local/tests/test_operations_60.py` trabaja con la base temporal y órdenes ficticias. Comprueba:
- que los contadores coincidan con la base;
- el filtro y su retiro con un segundo clic;
- la vista de entregadas;
- la barra de vencidas con una y con varias órdenes, y que desaparezca al entregar;
- la flecha de acceso;
- las columnas en cada ancho, sin desbordamiento ni textos cortados.
