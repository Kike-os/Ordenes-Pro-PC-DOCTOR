# ADI Settings Premium 10.0 · Enterprise Compact

Corrección y rediseño del panel de configuración de ADI (botón «⋯» de la cabecera del asistente). Se conservan el logo, los colores corporativos, la personalidad de ADI, sus animaciones, el personaje 3D y todas las integraciones de voz.

## Causa raíz de los errores

Los botones-icono de la cabecera de ADI tienen reglas de estilo de 34 × 34 px (`.adi-panel>header button`). El menú de configuración vive dentro de esa cabecera, así que las mismas reglas alcanzaban a todos sus botones:

- «Compacto», «Normal» y «Ampliado» quedaban encimados en la misma celda de la cuadrícula;
- «Restablecer ventana» y «Escuchar muestra de voz» quedaban metidos en cuadros de 34 px con el texto cortado.

Dos causas más:

- una regla de la cabecera con mayor prioridad imponía otra distribución al panel;
- la clase `.adi-settings` ya la usaba la pantalla Sistema con estilos propios.

**Corrección:**

- las reglas de la cabecera excluyen ahora todo lo que está dentro del menú (`:not(.adi-menu *)`);
- el panel usa una clase propia, `.adi-setpanel`;
- todos sus estilos están encapsulados en ese componente.

No se oculta ningún error con `overflow: hidden` y no se usa posicionamiento absoluto para colocar los controles.

## Diseño nuevo

- **Medidas:** ancho de 380 px, limitado al espacio disponible. La altura se ajusta y el contenido se desplaza por dentro, sin superar el borde de la ventana de ADI.
- **Cabecera:**
  - icono de ajustes, «Configuración de ADI» y «Personaliza tu asistente»;
  - botón cerrar alineado;
  - al guardar un cambio aparece «✓ Cambios guardados» durante 1,8 s.
- **Tamaño de la ventana:**
  - control segmentado Compacto / Normal / Ampliado: tres columnas iguales, 38 px de alto mínimo y la opción elegida en rosado;
  - debajo, «Restablecer tamaño y posición» a todo el ancho.
- **Sonido y animaciones:** interruptores en lugar de casillas. Cada uno cambia una preferencia que ya existía:
  - **Efectos de sonido**: los tonos de ADI;
  - **Animaciones de ADI**: la preferencia de movimiento;
  - **Movimiento del personaje**: los desplazamientos del personaje 3D. Solo aparece cuando ADI Living está activo;
  - **Respuestas habladas**: equivale al botón de voz de la cabecera y se mantiene sincronizado con él;
  - **Modo silencioso**: apaga los sonidos y la voz y detiene lo que se esté reproduciendo. Al quitarlo vuelven los sonidos.
- **Voz de ADI:**
  - selector a todo el ancho con el nombre simplificado, el idioma y la región (por ejemplo «Helena · Español (España)»). Se admiten las voces femeninas de español latino del dispositivo;
  - velocidad con su valor («1,00×»);
  - **volumen nuevo** («80 %»), que se aplica a la voz del navegador y a la voz premium;
  - «▶ Escuchar muestra de voz» (42 px de alto) y un botón para detener.
  - La frase de prueba es «Hola, Kike. Soy ADI, tu asistente inteligente de PC-DOCTOR. ¿En qué puedo ayudarte hoy?» solo cuando la sesión es de Enrique (Kike). Para cualquier otro usuario empieza con «Hola.».
- **Accesibilidad:**
  - el panel es un diálogo con nombre;
  - el tamaño es un grupo de opciones;
  - los interruptores son casillas reales con foco visible;
  - Escape cierra el panel;
  - con movimiento reducido no hay transiciones.

## Otros menús de ADI revisados

- **Menú de cada conversación del historial:** sin desbordes a 1366 px ni a 320 px.
- **Menú «Más» de categorías:** se ve bien a 320 px. Su prueba automática de «Modo automático» a 320 px ya fallaba antes de este cambio, con el código publicado (v1.30.24) y a esta hora. Queda anotada aparte.

## Pruebas

- `test_adi_settings_100`:
  - causa raíz y encapsulado de estilos;
  - controles reales;
  - tamaños 1366×768, 1920×1080, zoom 125 % y 150 %, 390 y 320 px: sin elementos fuera del panel, sin desplazamiento horizontal y con botones iguales de 38 px como mínimo;
  - interruptores, tamaño, volumen y restablecer, que se guardan de verdad.
- Se actualizó la prueba de `test_adi_center_60` por el nuevo texto «Restablecer tamaño y posición».
