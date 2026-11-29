# Battery Health Premium 6.6.0

Actualización del indicador compartido sobre Battery Health Premium 6.5.1.
Conserva la geometría SVG aprobada (cinco segmentos, carcasa, borde y terminal),
los colores semánticos corporativos y el motor único en
`local/static/battery-widget.js` + `local/static/battery-widget.css`.

## Mejoras

- Tipografía y jerarquía visual del bloque compacto (título, porcentaje, desgaste y condición).
- Alineación y ritmo del icono con la columna de texto; tarjeta con padding y borde más estables.
- Altura fija de 84 px (`min-height` + `height`) para igualar batería evaluada y pendiente en todos los anchos.
- Salud, desgaste, porcentaje y tono se calculan y pintan en un solo paso (`toneMeta`).
- El desgaste hereda el mismo color semántico que el porcentaje y la condición.
- Animaciones con ciclo unificado de 3,6 s y retardo escalonado homogéneo por segmento.
- Al pasar a pendiente, no evaluada o no instalada se cancelan onda, pulso y transiciones residuales
  (CSS `data-tone=pendiente` + `stopResidualMotion` en el ciclo de vida del componente).
- La alerta de seguridad solo permanece activa mientras hay medición evaluada.
- Versión centralizada (`BatteryWidget.version = 6.6.0`) expuesta en el diálogo de gestión.
- `data-battery-engine` y `aria-label` descriptivo en cada instancia.

## Sin cambios de identidad

- No se modifica el logotipo de PC-DOCTOR S.A.
- No se alteran las coordenadas del SVG aprobado ni el avión de seguimiento.
- Portal, A4 y administración siguen montando el mismo componente.

## Verificación

Suite focalizada (desde `local/`):

```bash
python -m unittest tests.test_order_battery tests.test_battery_diagnostics tests.test_order_battery_visual tests.test_customer_device
```

Incluye geometría, perfiles de animación, sincronización salud/desgaste, reutilización de fase,
preferencias de movimiento, 1–50 indicadores, cancelación de animaciones residuales y el diálogo
Enterprise Compact. Resultado de cierre FASE 1/2: **31/31 OK**.
