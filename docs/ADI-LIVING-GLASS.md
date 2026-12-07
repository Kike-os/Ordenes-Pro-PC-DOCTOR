# ADI Assistant Premium 5.0 · Living Intelligence — esfera de cristal

Candidata de mejora sobre la rama principal 1.25.5 (a399b4d). No se publicó en producción.

- Avatar administrativo: esfera rosa/lavanda con iris azul, reflejos, rubor, parpadeo, respiración, expresiones y símbolo Zzz. Conserva la máquina de estados y los tiempos de reposo (45 s) y sueño (180 s), pausa al ocultar la ventana y movimiento reducido. La animación de boca sigue el estado real de reproducción; no es un análisis fonético del audio.
- Voz: lectura automática opcional de hasta dos frases y 360 caracteres; al escribir se cancela la lectura y las solicitudes pendientes. No se lee automáticamente una respuesta si el usuario empezó otro mensaje. Apagar la lectura automática o la voz remota cancela la reproducción; se conserva la lectura manual. Ritmo inicial normal.
- Conocimiento: referencias locales de Intel, Texas Instruments y Microsoft, además de las existentes. Las preguntas didácticas con términos técnicos pueden usar el motor documental sin prefijo. Se preservan las rutas administrativas, roles y el prefijo explícito. Se solicita modelo, revisión y datos de medición cuando falta información. No se consulta Internet en tiempo real.
- Privacidad: se conserva el consentimiento del micrófono y la síntesis remota, así como el acceso de solo lectura y el motor de monitoreo existente. No se cambian integraciones externas, datos, migraciones, identidad corporativa ni logo.

Validación:
```sh
PYTHONPATH=local:local/tests python -m unittest test_adi_living_technical test_adi_executive test_adi_voice_remote test_adi_privacy_guard
PYTHONPATH=local:local/tests python -m unittest test_adi_assistant_premium_ui
node --check local/static/app.js
python -m py_compile local/adi_technical.py
git diff --check
```

La prueba de interfaz se amplió para comprobar el símbolo de sueño, el iris y la interrupción al escribir. No se pudo arrancar Chromium en el entorno de desarrollo (falta el binario ejecutable). Se necesita confirmar el diseño real a 320, 390, 768 y 1366 px, teclado, micrófono y voz en hardware real antes de publicar.

## Integración y validación (07/12/2026, v1.25.6)

- Parches `maintenance/adi-living-glass-{js,css}.patch` aplicados al código (se retiran los archivos de parche).
- Validado en **Chromium y Firefox** a 320, 390, 768 y 1366 px: sin desbordes ni errores de consola; secuencia de estados verificada con
  reloj simulado. Capturas en `/workspaces/respaldos-ordenes-pro/lic50/glass-shots/`.
- Correcciones sobre la candidata:
  - ADI despierta con cualquier interacción real en Órdenes Pro (clic, tecla, rueda, toque o movimiento), no solo dentro de su ventana;
    nunca activa el micrófono al despertar.
  - Nuevo estado **Cansada** con bostezo a los 120 s; tiempos de reposo, cansancio y sueño configurables en Preferencias (45/120/180 s).
  - Las tarjetas del monitor con valores de texto (p. ej., «Habilitado») ya no usan la letra de cifras grandes ni se cortan.
- Motor de voz auditado frente a los 7 fallos del pedido: cada lectura anula la anterior (sin colas duplicadas), el micrófono se detiene
  antes de hablar y la voz antes de escuchar, cambio de conversación/pestaña o salida detienen la voz, las respuestas de solicitudes
  canceladas se descartan y la lectura automática es breve y viene desactivada.
- Pendiente con hardware real: probar micrófono y voz en un equipo con altavoces (el entorno de pruebas usa voz y reconocimiento simulados).
- Diseño ajustado a la **imagen de referencia** enviada por administración el 07/12/2026: avatar Crystal Pink (cejas, iris con brillos y
  pestañas, mejillas, sonrisa en «D», burbujas de pensamiento, Zzz), bienvenida con avatar grande y saludo, tarjetas con datos reales, accesos
  rápidos, «Conversa conmigo…» y pie «ADI Living Intelligence · PC-DOCTOR S.A.». La barra lateral de la imagen es ilustrativa: se conserva
  la navegación actual de Órdenes Pro.

## v1.25.8 · Ojos azules según la imagen aprobada (07/12/2026)

- Modelo `adi.glb` regenerado con `local/tools/build_adi_crystal.mjs` (three.js 0.180.0; se comprobó antes que el script reproduce
  byte a byte el modelo de v1.25.6): pupila menor (se ve el iris), iris azul brillante, brillos blancos más grandes y cejas más marcadas.
- Sonrisa abierta en reposo (motor), resolución del lienzo según el tamaño real del avatar (tope 384 px; 160 px en equipos modestos).
- Imágenes de respaldo renderizadas con el mismo motor: `adi.webp` (despierta) y `adi-sleep.webp` (ojos cerrados, para dormir sin
  aceleración gráfica). Versión de recursos 5.2 para que los navegadores no usen los anteriores.
