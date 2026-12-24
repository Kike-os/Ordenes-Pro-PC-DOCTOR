# ADI Assistant Premium 6.0 · Living Personality & Emotional Intelligence

Pedido del 07/12/2026. Rama `adi-60` desde **v1.25.9** (`55d1869`, publicada y verificada). Reversión: volver a publicar la etiqueta
`v1.25.9` (`git push origin v1.25.9:main` tras autorización); la rama no toca datos ni migraciones.

## Configuración indicada por administración (07/12/2026)

| Opción | Valor |
|---|---|
| Descanso | 2 minutos |
| Sueño | 15 minutos |
| Sueños animados | Sí |
| Guiños | Sí |
| Saludos espontáneos por voz | No |
| Despertar ante alertas | Sí |

Etapa intermedia del pedido (§5, «después de 5 minutos»: ojos cerrados y Zzz) se aplica a los 5 min como «adormecida»; el sueño con
sueños animados empieza a los 15 min. Los tres tiempos quedan configurables por usuario.

## Fase 1 — Auditoría

| Área | Existe hoy (v1.25.9) | Dónde | Falta |
|---|---|---|---|
| Cuerpo 3D de cristal | Esfera de cristal pulido con brillos, mejillas con rubor, ojos azul marino, pestañas, cejas, boca con morph | `tools/build_adi_crystal.mjs` → `static/adi-crystal/adi.glb`; motor three.js en `avatar.js` | Audífonos con luz dinámica, lazo con corazón luminoso, corazón inferior con pulso, identificación «ADI» en la superficie |
| Estados | 13 poses: idle, listening, consulting, speaking, working, success, concern, error, surprise, rest, tired, sleep, waking | `avatar.js` `poses` | happy, greeting, excited, dreaming; máquina de estados con prioridades (hoy el último estado gana) |
| Animaciones | Parpadeo, mirada que sigue el puntero, respiración, flotación, bostezo, partículas de sueño, sincronía de boca con la voz | `avatar.js` | Guiños, movimiento independiente de cejas por emoción, sonrisa progresiva, pulso luminoso según actividad, taza de café y almohada |
| Descanso | Reposo 45 s, cansancio 120 s, sueño 180 s (configurables); el monitoreo sigue | `app.js` (`restSec/tiredSec/sleepSec`) | Tiempos 2 / 5 / 15 min; no dormir mientras habla, escucha o trabaja (revisar); despertar al pulsar el avatar y ante novedades |
| Voz | Lectura breve opcional, detener al escribir, sin micrófono automático | `app.js` | Auditar: interrumpir con nueva consulta, cancelar, sin audios superpuestos; confirmar que no hay saludos por voz |
| Rendimiento | Pausa fuera de pantalla y con pestaña oculta, `prefers-reduced-motion`, menos cuadros dormida, imagen fija en equipos sin WebGL | `avatar.js` | Medir FPS; controles para desactivar animaciones y efectos |
| Tamaños | Encabezado 64 px (44 en móvil), bienvenida 84–130 px | `app.css` | Tres tamaños: compacto 48–64, flotante 96–128, expandido 180–240 |
| Estado del personaje vs servicios | Panel «Estado operativo» separado del estado de ADI (v1.25.9) | `adi_exec.integrations_status` | Conservar |

## Plan

1. Auditoría (esta página).
2. Modelo 3D según la imagen de referencia: accesorios y luces (requiere la imagen).
3. Emotion Engine 2.0: estados nuevos, prioridades y transiciones suaves.
4. Smart Sleep: 2 / 5 / 15 min, café, almohada, Zzz, sueños; despertar en 5 pasos sin voz.
5. Voz: interrupción, cancelación y sin superposición.
6. Tamaños, controles de animación y alternativa de bajo rendimiento.
7. Validación: capturas y video de cada estado, rendimiento, batería completa.
8. Publicación solo con autorización expresa.

## Pedido ampliado «Living Intelligence Enterprise» (22/12/2026)

Rama `adi-premium-60`, rebasada sobre **v1.30.13** (`a0f0b0d`). Decisiones de administración: empezar sin la imagen de referencia
(no llegó), mantener el motor 3D three.js y **dormir a los 10 min** (descanso a los 2 min). Publicación solo con autorización expresa.

### Fase 1 — 16 estados con eventos reales (hecha en rama)

| Estado oficial | Estado interno | Evento real que lo activa |
|---|---|---|
| AVAILABLE | idle (< 30 s desde la última actividad) | Interacción del usuario |
| IDLE | idle (≥ 30 s) | Sin interacción |
| GREETING | greeting | Saludo al abrir |
| LISTENING | listening | Solo con el micrófono realmente activo |
| THINKING | consulting | Consulta enviada y sin respuesta todavía |
| PROCESSING | working | Operación en curso (p. ej. previsión) |
| SPEAKING | speaking | Voz sonando (local o remota) |
| HAPPY | happy / excited | Tras despertar o celebrar |
| SUCCESS | success | Aviso de éxito real |
| CONCERNED | concern / surprise | Aviso de advertencia real |
| ALERT | alert | Alertas críticas del centro de alertas |
| RESTING | rest / tired | 2 min sin actividad |
| SLEEPING | sleep (+ sueños) | 10 min sin actividad |
| WAKING | waking | Cualquier interacción estando en reposo |
| OFFLINE | offline | 3 fallos de conexión seguidos; vuelve al recuperar |
| ERROR | error | Consulta fallida o aviso de error |

El estado oficial se expone en `data-adi-state`. Las preferencias guardadas con los tiempos anteriores (5 / 15 min) pasan una sola vez
a 10 / 12 min; si el usuario los había cambiado, se respetan. Nota: sin «Recordar mi sesión», el aviso de cierre aparece a los 13 min y
la sesión termina a los 15 min, así que el sueño es visible unos 3 min.

Corrección incluida: el avatar grande perdía el modo «soñando» al volver a dibujarse.

Fase 1 publicada en **v1.30.14** (`40bc8cb`).

### Fase 2 — Personaje robot según la imagen de referencia (23/12/2026, en rama)

La imagen de referencia llegó el 23/12. La robot se construye con geometría propia en `static/adi-crystal/avatar.js` (función `robot`):
casco blanco perlado, pantalla oscura con ojos digitales rosados dibujados en una textura (abiertos con brillo, felices «^ ^», cerrados
«‿ ‿», guiño, «> <» de error y cejas de preocupación), boca pequeña que se abre con la voz real, lazo rosado, audífonos rosados con
diadema y micrófono, cuerpo compacto con cintura rosada y corazón «ADI», brazos con bandas rosadas y anillo luminoso flotante.

| Estado | Expresión y accesorio (como en la referencia) |
|---|---|
| Disponible | Ojos abiertos, sonrisa |
| Saludo | Mano levantada saludando |
| Escuchando | Manos juntas y ondas de sonido |
| Pensando | Mano en la barbilla y nube con engranaje que gira |
| Procesando | Portátil rosado «ADI» y manos tecleando |
| Hablando | Boca sincronizada con la voz |
| Feliz / Éxito | Ojos «^ ^» |
| Preocupada / Alerta | Cejas inclinadas, boca hacia abajo |
| Error | Ojos «> <» |
| Descansando / Durmiendo | Ojos entrecerrados / cerrados, «z Z Z» y almohada |

- Motor: `tools/adi_crystal_engine.mjs` regenerado con three.js 0.180.0 (542 KB, antes 571 KB; ya no incluye el cargador GLB).
  `adi.glb` y `tools/build_adi_crystal.mjs` quedan solo por compatibilidad con páginas abiertas de la versión anterior.
- Imágenes de respaldo `adi.webp` (feliz, saludando) y `adi-sleep.webp` (dormida) regeneradas desde el modelo, 384×384 transparentes.
- Se conservan: pausa fuera de pantalla, movimiento reducido, menos cuadros en reposo, degradación en equipos lentos y respaldo sin WebGL.
- Hoja de estados: `docs/adi-6-estados.png`.

Pendiente: fase 3 (Conversation Center y modos), 4 (voz con comandos, Knowledge Engine, Control Center), 5 (validación y publicación).

## Fase 3 · ADI Conversation Center 6.0 (solo administración)

**Ventana**
- Tamaño compacto de 420 × 640 px, ampliado a 720 px de ancho y pantalla completa.
- Tamaño manual con el asa de la esquina superior izquierda: ratón, táctil o flechas del teclado. Doble clic restablece el tamaño.
- En pantallas de 640 px o menos se ocultan «Ampliar» y «Pantalla completa», porque la ventana ya ocupa la pantalla.
- El encabezado muestra «ADI 6.0» y los botones de historial, ampliar y pantalla completa.
- Escape cierra primero el historial, después la pantalla completa y por último el chat.

**Modos** (Personal, Técnico, Clientes, Educación, Negocios)
- Selector accesible con flechas, Inicio y Fin. La preferencia se guarda en el navegador.
- El servidor valida el modo (`adi_modes.normalize`) y solo añade instrucciones de enfoque y tono a la IA.
- No da permisos nuevos ni cambia las herramientas de solo lectura. Sin IA configurada, la respuesta por datos no cambia.

**Historial**
- Muestra solo las conversaciones del propio usuario (`/api/adi/conversations`, que ya existía).
- Abrir una conversación la continúa; «Nueva conversación» empieza otra.

**Tarjetas inteligentes**
- Se construyen solo con filas reales de la respuesta por datos: avisos, órdenes y clientes.
- Muestran 3 filas visibles y el resto con «Ver N más».
- Acciones: abrir el módulo y copiar el código.
- No modifican registros.

**Corrección incluida.** La regla que minimiza el chat cuando otra capa se abre encima trataba el botón «Asistencia» de la barra (un `<details>` siempre visible) como un menú abierto. Con la ventana de 640 px de alto, a 1366 × 800 el chat se cerraba solo al abrirlo. Ahora ese botón solo cuenta cuando el menú está abierto (`#assistance-menu[open]`).

**Pruebas.** `tests/test_adi_center_60.py` cubre:
- validación del modo e instrucciones;
- tarjetas solo con filas recibidas;
- en el navegador a 1366, 390 y 320 px: modos, envío del modo, tarjetas 3 + 2, tamaños compacto, ampliado y pantalla completa, historial, Escape, ausencia de desbordamiento y de errores.

Capturas en `/workspaces/respaldos-ordenes-pro/adi6-f3`.

**Pendiente de fases siguientes.** Comandos de voz, Knowledge Engine y Control Center.
