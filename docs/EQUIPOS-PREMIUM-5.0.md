# Equipos Premium 5.0 — Enterprise Compact

Rediseño del módulo Equipos (`renderDevicesList` en `local/static/app.js`, estilos acotados a `.dv` en `local/static/app.css`) y ampliación de solo lectura de `GET /api/devices` en `local/app.py`. No hay migraciones ni cambios de datos.

## Errores encontrados y causa

| Error | Causa | Corrección |
|---|---|---|
| Columnas desalineadas y desplazadas al aparecer «Reingresar equipo» | Cada registro era un `article` en cuadrícula con anchos automáticos; el botón de reingreso añadía una columna variable | Tabla semántica con `table-layout:fixed` y `colgroup` 26/14/22/8/16/14 %; el reingreso pasa al menú ⋮ |
| Alturas distintas entre filas | La etiqueta «Serie repetida» y los nombres largos añadían líneas | Fila fija de 56 px; nombres y clientes en una línea con recorte y texto completo en la ayuda emergente; aviso de serie repetida como icono en línea |
| Marca duplicada («HP HP 24-dp0009la») | El modelo guardado ya incluye la marca | `deviceDisplayName()` quita la marca repetida y corrige palabras comerciales conocidas en mayúsculas (GAMING → Gaming). **Solo en pantalla**: marca, modelo y serie guardados no cambian |
| Sin encabezados de columna | No existían | Encabezados fijos al desplazar |
| Logotipos de tamaño y contraste distintos | Cada logo usaba su tamaño natural sobre fondo oscuro | Recuadro de 34 × 34 px con fondo claro para los logotipos |
| Botones grandes y repetidos | Historial, Reingresar y Editar en cada fila | «Historial» compacto (32 px) + menú ⋮ |

## Funciones nuevas

- **Indicadores reales** (todo el registro, no dependen del filtro): Total, En servicio (alguna orden no entregada), Entregados (última orden entregada), Series repetidas (excluye series vacías) y Sin serie. Al pulsarlos filtran la tabla.
- **Filtros**: búsqueda automática a los 300 ms (serie, cliente, marca o modelo) que conserva el foco, tipo, fabricante, estado de la última orden, series repetidas, «Limpiar» y contador.
  - API: `brand`, `state` (`active`, `delivered`, `none` o un código de estado existente) y `no_serial=1`. Todos los valores se pasan como parámetros SQL. Un estado desconocido devuelve 400.
- **Menú ⋮**: reutiliza las funciones existentes y sus permisos.
  - Ver información y Copiar número de serie: siempre disponibles (copiar, solo si el equipo tiene serie).
  - Editar equipo: solo para administración.
  - Reingresar equipo: solo con la regla actual (tiene órdenes y la última está entregada).
  - Consultar órdenes relacionadas: abre Órdenes buscando por serie o cliente.
  - Teclado: flechas, Inicio/Fin y Escape, que devuelve el foco al botón ⋮. El menú se coloca dentro de la pantalla.
- **Estados**: etiqueta con fondo translúcido y punto de color según el código real. Colores:
  - azul: diagnóstico;
  - violeta: aprobación o respuesta del cliente;
  - celeste: reparación y pruebas;
  - naranja: repuestos y revisión recurrente;
  - turquesa: espera de entrega o listo;
  - verde: entregado;
  - rojo: cancelado;
  - gris: sin órdenes.
- **Pantallas pequeñas** (≤ 820 px): tarjetas compactas con etiqueta por campo.

## Verificación

- `tests/test_equipos_premium_50.py`:
  - indicadores, filtros, parámetros maliciosos y datos guardados sin cambios;
  - navegador a 1920, 1366, 1280, 820, 390 y 320 px: alineación de columnas idéntica en todas las filas, misma altura, menú ⋮ y reingreso según la regla, Escape, filtros, búsqueda con foco y ausencia de errores de consola.
- Capturas: `/workspaces/respaldos-ordenes-pro/eq5/despues` (1920, 1600, 1366, 1280, 1024, 820, 390 y 320 px), sin desbordamiento horizontal.

## Pendiente

- La rama anterior `equipos-premium` (v1.32.0 sin publicar, sobre Inventario v1.31.0) traía una ficha lateral y la migración 150 (índice `orders(device_id)`). No se incluyen aquí. Con muchos equipos, los indicadores pueden necesitar ese índice: medir en producción antes de añadirlo.

## Reversión

Volver a la versión anterior restaura la vista. No hay datos que deshacer.
