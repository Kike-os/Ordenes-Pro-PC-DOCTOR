# Battery Health Premium 7.1 — Animation Stability Update

Motor único: `local/static/battery-widget.js` y `local/static/battery-widget.css`, compartido por Órdenes, gestión de batería y portal.

## Caso informado

Salud 62,1 %, desgaste 37,9 %, «Desgaste moderado», amarillo: segmentos sin animación apreciable.

## Causa raíz

La animación sí se ejecutaba, pero no se distinguía. El tono amarillo usaba un pulso blanco con opacidad máxima de 0,2 sobre un relleno
amarillo claro. Se capturaron 24 fotogramas repartidos en el ciclo y se comparó la luminancia de cada píxel del icono (cambio
perceptible: 12 o más de 255):

| Salud | Tono | 7.0: píxeles (máximo) | 7.1: píxeles (máximo) |
|---|---|---|---|
| 100 % | esmeralda | 505 (47) | 531 (50) |
| 90 % | esmeralda | 463 (47) | 485 (50) |
| 85 % | verde | 388 (39) | 433 (45) |
| 75 % | amarillo | 73 (23) | 502 (80) |
| **62,1 %** | amarillo | **57 (23)** | **396 (80)** |
| 50 % | naranja | 95 (22) | 328 (79) |
| 40 % | naranja | 75 (22) | 252 (72) |
| 25 % | rojo | 65 (33) | 98 (56) |
| 10 % | rojo | 30 (37) | 37 (66) |
| 0 % | rojo | 0 (0) | 0 (0) |

Medido en Chromium, tema oscuro; en tema claro los valores son equivalentes. Las pruebas anteriores comprobaban que la animación CSS
avanzara, no que se viera: por eso no detectaban el defecto.

Además, en los tonos con onda la luz cruzaba cada segmento en el 42 % del ciclo con retardo de 0,12 s entre segmentos: más de la mitad del ciclo no
mostraba movimiento.

## Descartado con medición

El ciclo de vida del motor 7.0 funcionó en Chromium y Firefox: abrir, repintar, cambiar porcentaje, pendiente → evaluada, 0 → 62,1 %,
retirar y volver a insertar, ocultar y mostrar, diálogo cerrado y reabierto, cambiar de orden. No hubo temporizadores, SVG compartidos, animaciones
duplicadas ni reglas `animation-play-state` en conflicto. Los estáticos se sirven con `Cache-Control: no-store`.

## Solución

- Amarillo pasa a la onda secuencial que ya usaban los demás tonos. Amarillo, naranja y rojo llevan una estela con el tono profundo de su
  propio relleno (`--battery-fill-bot`), que da contraste al brillo. No hay colores nuevos.
- Rojo conserva el pulso interior discreto, sin parpadeo.
- El retardo entre segmentos es de 0,3 s y la luz cruza cada uno en el 60 % del ciclo (3,6 s): movimiento continuo y secuencial.
- El motor vuelve a sincronizar la visibilidad al recuperar el foco y en `pageshow`, por si el navegador no emite `visibilitychange`.
- La advertencia de riesgo físico sigue independiente y ya no reduce la luz de los tonos cálidos.
- Identificador de caché: `battery-widget.*?v=7.1` en Órdenes y `bhp-7.1` en el portal.

Sin cambios en geometría, dimensiones, colores, tipografía, fondo ni logotipo. Se respetan `prefers-reduced-motion`, la preferencia
«sin animaciones», la pausa fuera de pantalla y la impresión estática. **Si Windows tiene desactivados los «Efectos de animación», el navegador
pide movimiento reducido y la batería se muestra quieta por accesibilidad.**

## Pruebas añadidas

`local/tests/test_order_battery_visual.py`: cambio real de píxeles en 100, 90, 85, 75, 62,1, 50, 40, 25, 10 y 0 % en ambos temas; pendiente sin
movimiento; diez cambios de ciclo de vida del caso amarillo sin animaciones duplicadas; diez baterías de todos los tonos a la vez.
