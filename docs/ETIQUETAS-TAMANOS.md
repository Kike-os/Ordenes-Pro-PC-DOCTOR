# Tamaños de etiqueta

Una sola lista de tamaños para la etiqueta del equipo (órdenes) y la etiqueta de inventario.

| Tamaño | Aplicación |
|---|---|
| 100 × 60 mm | Equipos de servicio técnico (predeterminado de la etiqueta del equipo) |
| 100 × 50 mm | Servicio compacto |
| 80 × 50 mm | Equipos y accesorios |
| 60 × 40 mm | Inventario (predeterminado de la etiqueta de inventario) |
| 50 × 30 mm | Repuestos |
| 40 × 30 mm | Componentes |
| Personalizado | Ancho de 40 a 120 mm y alto de 30 a 120 mm |

## Dónde está definida la lista

- Servidor: `local/label_sizes.py` (`PRESETS`, `CUSTOM` y `resolve()`).
  - La usan `label_pdf.py` (etiqueta del equipo) e `inventory_center.labels_pdf` (inventario).
- Navegador: `window.LABEL_SIZES` y `labelSizeOptions()` al inicio de `local/static/app.js`.
  - Los usan el selector de la etiqueta del equipo y Inventario → Configuración → Etiquetas.
  - `test_label_sizes` comprueba que la lista del navegador sea idéntica a la del servidor.

## Diseño de cada etiqueta

- **Etiqueta del equipo, desde 80 × 50 mm:** diseño de siempre, con logo, código, fecha de recepción, datos del equipo y QR.
- **Etiqueta del equipo, en tamaños menores:** diseño compacto.
  - Lleva el código de la orden en una sola línea, el QR original y los datos del equipo que quepan completos.
  - Si se pide el nombre del cliente y no cabe, se muestra el aviso de elegir un tamaño mayor, como antes.
- **100 × 80 mm:** sigue disponible en la etiqueta del equipo como «Tamaño anterior», para no romper las preferencias ya guardadas.
- **Inventario:** logo original, producto, código de barras Code 128, código interno y serie.
  - El tamaño elegido se guarda en el navegador de cada equipo.
  - Si es personalizado, también se guardan el ancho y el alto.
  - En 40 × 30 mm las barras quedan finas. Conviene probar el lector con una etiqueta real antes de imprimir en serie.
