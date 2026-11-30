# Battery Health Premium 6.6.1

Actualización del indicador compartido sobre Battery Health Premium 6.6.0.
Conserva la geometría SVG aprobada (cinco segmentos, carcasa, borde y terminal),
los colores semánticos corporativos y el motor único en
`local/static/battery-widget.js` + `local/static/battery-widget.css`.

## Mejoras

- Visibilidad de los cinco segmentos: pistas internas con borde propio
  (`equip-battery-slot` + `stroke`) para leer la capacidad aunque el relleno sea parcial.
- Contraste de carcasa, borde y ranuras con tokens dedicados
  (`--battery-case`, `--battery-rim`, `--battery-slot`, `--battery-slot-edge`)
  en modo oscuro y claro.
- Relleno base con presencia reforzada (`saturate`/`brightness` solo en segmentos llenos)
  sin alterar la geometría ni la proporción de salud.
- Diferenciación clara entre:
  - **Salud crítica (tono rojo):** degradación de capacidad; pulso interior suave;
    el contorno no imita alerta de peligro.
  - **Riesgo físico de seguridad (`data-battery-safety`):** iluminación interior reforzada
    y contorno con `equip-battery-outline-pulse` suave (sin parpadeos fuertes).
- Altura uniforme de 84 px (`min-height` + `height`) para evaluada y pendiente.
- Versión centralizada (`BatteryWidget.version = 6.6.1`) expuesta en el diálogo de gestión.
- `data-battery-engine="6.6.1"` en cada instancia.

## Sin cambios de identidad

- No se modifica el logotipo de PC-DOCTOR S.A.
- No se alteran las coordenadas del SVG aprobado ni el avión de seguimiento.
- Portal, A4 y administración siguen montando el mismo componente.
- Se conservan ciclo de 3,6 s, retardo escalonado y cancelación de animaciones residuales
  al pasar a pendiente / no evaluada / no instalada.

## Verificación

Suite focalizada (desde `local/`):

```bash
python -m unittest tests.test_order_battery tests.test_battery_diagnostics tests.test_order_battery_visual tests.test_customer_device
```

Incluye geometría, perfiles de animación (rojo sin contorno; seguridad con contorno),
sincronización salud/desgaste, reutilización de fase, preferencias de movimiento,
1–50 indicadores y el diálogo Enterprise Compact.
