# Estabilidad del motor de batería

## Reproducción y corrección

El fallo reproducido se origina al cambiar la preferencia de animación en otra pestaña. El motor anterior consultaba la preferencia solo al montar su primera instancia. La pestaña que seguía abierta conservaba el atributo que desactivaba la animación, aunque el almacenamiento ya permitía movimiento. En la reproducción anterior `getComputedStyle` devolvió `animation-name: none` y no existió una animación que pudiera avanzar.

El motor compartido escucha los cambios de preferencia y vuelve a comprobarla al recuperar la visibilidad. Renueva la observación de los widgets al volver a la página, incluida una restauración desde la caché de navegación. Mantiene la misma instancia y sus identificadores cuando se actualizan los datos de la orden. Conserva movimiento reducido, desactivación manual, pausa fuera de pantalla e impresión estática. Una ausencia de batería conserva un estado explícito sin porcentaje.

La prueba de integración abrió Órdenes de Reparación en un servidor local con una base temporal y dos órdenes ficticias agrupadas con 85 % y 45 %. La prueba midió la reactivación tras cambiar la preferencia en otra pestaña, la reutilización del SVG, la apertura y el cierre del diálogo y la recarga. No se consultaron órdenes de clientes en producción. Los límites de las pruebas se aplican a los casos reproducidos.

La regresión del componente prueba 1, 5, 10, 25 y 50 instancias, avance de tiempos de animación, desplazamiento, pausa, colores, geometría y referencias entre 350 definiciones SVG. No se introducen nuevos efectos, cambios de geometría, temporizadores, recursos duplicados ni cambios en el avión o el logotipo.

## Evidencia

La grabación de Órdenes y los registros de regresión se conservan en `output/battery-animation-stability/`. Los registros de Chrome, Edge y Firefox muestran 15 pruebas aprobadas en cada navegador. La ejecución continua en Chromium 159.0.8154.6 registró 121 muestras durante 1 800,07 segundos con 14 indicadores ficticios. El tiempo de animación avanzó en cada intervalo y se mantuvieron las instancias al actualizar la ficha, sin reinicios, errores ni temporizadores del widget. El registro local se guarda en `output/battery-animation-stability/verificacion-30m/estabilidad-chromium.jsonl`. El código del motor reside en `local/static/battery-widget.js` y la proyección compacta de batería en `local/order_battery.py`. Los estilos y perfiles aprobados se mantienen en `local/static/battery-widget.css`.
