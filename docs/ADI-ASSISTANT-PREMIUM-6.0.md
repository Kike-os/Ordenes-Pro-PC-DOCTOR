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
