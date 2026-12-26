# Premium Soft Button System 6.0 · Enterprise Compact

Sistema único de botones del panel (`body[data-page=dashboard]`). Solo cambia la apariencia: los textos visibles, los eventos, los permisos y las solicitudes al servidor siguen iguales. No afecta a las páginas públicas (login, portal, citas, PQRS).

## Referencia
Parte del componente `smartAction()` (`.sab`) del resumen del presupuesto: Presupuesto · Ver partidas, Historial · Aprobaciones y PDF · Ver documento. Ese componente no cambia.

## Dónde está
- `local/static/app.js`:
  - `PS_ICONS`: íconos Lucide;
  - `PS_RULES`: diccionario de función → color e ícono;
  - `psRule`, `smartTone`, `psDecorate` (variante B), `psHero` (variante A), `psFlash` (éxito o error);
  - un solo observador global que aplica el sistema también a ventanas, paneles y botones creados dinámicamente.
- `local/static/app.css`, bloque «Premium Soft Button System 6.0»:
  - variables `--ps-*`: paleta, alturas, radios, velocidad, foco y tamaño de íconos;
  - estados y variantes.

## Paleta (`--ps-*`)
| Tono | Uso |
|---|---|
| Azul | crear, nueva, agregar, registrar, guardar, aplicar, subir, agendar, presupuesto, facturación, proforma |
| Celeste | ver, consultar, abrir, actualizar, verificar, copiar, compartir, enviar, correo, llamar, buscar |
| Violeta | historial, auditoría, aprobaciones, licencias, seguridad |
| Verde | WhatsApp (verde oficial), registrar pago o abono, cobrar, confirmar, aprobar, aceptar |
| Ámbar | editar, modificar, recordar, reenviar, programar, definir, inventario |
| Coral | PDF (identidad documental), eliminar, quitar, anular, revocar, rechazar, cancelar una reparación |
| Plata | cancelar, cerrar, volver, imprimir, descargar, configuración |

ADI conserva su rosado de identidad.

Los fondos son suaves pero opacos: se mezclan con el azul de las tarjetas (`--ps-base`). Así se ven nítidos sobre el fondo tecnológico y no se difuminan.

## Variantes
- **A · completa:** ícono en recuadro, título y subtítulo, para las acciones principales. Por ejemplo, Nueva orden · Registrar equipo; Registrar cliente · Crear ficha nueva; Agendar cita · Reservar horario; y el botón principal de cada módulo.
- **B · compacta:** ícono en recuadro antes del título, en botones de texto cuya función se reconoce. El «+» escrito se sustituye por el ícono y se conserva el nombre accesible original. No cambia el tamaño ni la posición: el ícono se adapta a la forma en que ya se mostraba el botón.
- **C · solo ícono:** `.icon-button`, `.inv-icon-btn`, `.dv-icon-btn` y `.pc2-icon-btn` mantienen su tamaño y reciben el tratamiento suave.
- **D · peligro:** `.danger` y las acciones destructivas van en coral. Se mantienen todas las confirmaciones.

## Estados
- Hover con borde más intenso y halo suave; ligera presión al pulsar; foco visible.
- Carga integrada en el recuadro del ícono y protección contra doble envío (`button()`).
- Al terminar una acción asíncrona, el borde se pone verde (éxito) o coral (error) por un instante, sin mover nada.
- Deshabilitado diferenciado.
- Con movimiento reducido no hay transiciones ni desplazamientos.

## Componentes que no se tocan
Permanencia en taller (`.stay-pro`, `.order-stay`), la tabla de Órdenes 6.0, el indicador de batería, el encabezado, la navegación, las pestañas, los filtros y los indicadores con diseño propio. Las reglas propias de cada módulo con mayor especificidad conservan su tamaño.

## Para botones nuevos
- Usar `button(texto, acción, 'primary'|'secondary'|'danger')`: el color y el ícono se asignan solos según el texto.
- Para una acción con subtítulo, usar `smartAction({label, hint, icon, tone})`.
- Para excluir un componente especializado, marcarlo con `data-ps-skip`.

## Pruebas
- `test_smart_action_buttons`: tonos por función, bloqueo de doble clic y altura.
- Revisión a 390, 320 y 768 px en los 20 módulos y el inicio, comparada con la versión anterior: el desbordamiento horizontal de página es 0 en todos, sin avisos nuevos.
- Batería completa.
