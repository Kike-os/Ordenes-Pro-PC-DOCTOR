# ADI Assistant Premium 7.0 — Living Intelligence 3D

Robot ADI en 3D (Three.js) dentro del botón flotante del panel de trabajo. Reutiliza el motor de ADI 6.0 (`static/adi-crystal/avatar.js` + `engine.js`, three.js 0.180): no hay una segunda escena ni otro modelo.

## Archivos

| Archivo | Cambio |
|---|---|
| `local/static/adi-crystal/avatar.js` | 17 estados oficiales (`STATES`), posturas nuevas (atenta, notificación, advertencia), latido del corazón, lazo con resorte amortiguado, calidad (lienzo y densidad de píxeles), tope de cuadros/s, seguimiento del cursor en toda la ventana, recuperación tras perder el contexto WebGL (2 reintentos) y medición real (`stats()`). |
| `local/static/adi-crystal/living.js` (nuevo) | Controlador del botón: comportamiento autónomo, puente de eventos, arrastre, tamaños, preferencias y vista previa. |
| `local/static/adi-widget.js` | Monta la robot en el botón (solo `dashboard`), la pausa con el chat abierto y expone `window.adiLiving`. |
| `local/static/app.js` | Emite `ordenes:adi-event` con las notificaciones nuevas que ya recibe (sin otra consulta) y añade la tarjeta «ADI Assistant Premium — Personalización» en Configuración → Personalidad y Voz de ADI. |
| `local/static/app.css` | Bloques acotados `#adi-widget.adi-living` y `.adlv`. |
| `local/app.py` | Sirve `/static/adi-crystal/living.js`. |
| `local/tests/test_adi_living_70.py` | Pruebas estáticas y de navegador. |

## Estados

IDLE, GREETING, ATTENTIVE, THINKING, SPEAKING, HAPPY, SUCCESS, NOTIFICATION, WARNING, ERROR, RESTING, SLEEPING, WAKING_UP, OFFLINE, SURPRISED, LISTENING, WORKING. El estado vigente se publica en `#adi-widget[data-adi-living]`.

## Comportamiento

- Saludo una vez por sesión: despierta, saluda y sonríe. Empieza cuando se ve el primer cuadro 3D (o a los 5 s con la imagen fija).
- Inactividad (configurable, 2 min por defecto): calma a 30 cuadros/s. Descanso a ×2,5 (5 min) y sueño a ×5 (10 min), con menos cuadros. Despierta al volver la persona.
- Los transitorios tienen prioridad: un aviso menor no interrumpe un error.
- Avisos repetidos del mismo tipo en menos de 4 s no generan otra reacción.
- Cada notificación reacciona una sola vez por sesión. Un aviso informativo no la despierta; uno importante sí.
- Mapa de eventos:
  - equipo listo → éxito;
  - presupuesto aprobado o rechazado → según el tipo;
  - correo nuevo → sorpresa y aviso;
  - cita → aviso;
  - actualización → aviso;
  - versión instalada → feliz;
  - error → error;
  - advertencia → advertencia.
- Sin conexión (`navigator.onLine`): OFFLINE.
- Ratón encima → feliz. Arrastrar → sorpresa y luego feliz.

## Rendimiento

- Un solo bucle por instancia. Se pausa con la pestaña oculta, fuera de pantalla o con el chat abierto.
- Calidad automática, alta (60 cuadros/s), media (45) o baja (30). La densidad de píxeles tiene tope de 2, 1,5 o 1.
- Si los cuadros son lentos, baja la resolución y después pasa a la imagen fija.
- Con «reducir movimiento» se muestra la imagen fija. No se imprime.

## Limitaciones conocidas

- No se usó GSAP: la suavidad viene de interpolación exponencial y resortes amortiguados propios, así se evitan unos 70 KB más.
- El resplandor es un halo luminoso (shader propio), no un pase de *bloom* de posprocesado. No hay mapas de sombras: hay base holográfica y halo.
- Las mediciones del contenedor de desarrollo usan WebGL por software (sin tarjeta gráfica). Las cifras reales de Chrome, Edge y Firefox deben tomarse en los equipos de la oficina.
- En celular la robot queda fija en la franja inferior (no se arrastra).
