# ADI Assistant Premium 5.0 · Living Intelligence Enterprise

Candidata de Órdenes Pro 1.25.4. La versión 1.25.3, compilación `8990bfc`, seguía activa en producción y en la rama principal remota al verificarlas el 5 de diciembre de 2026.

## Auditoría y cambios

| Área | Hallazgo y solución |
| --- | --- |
| Presencia | El indicador de 1.25.3 ya tenía transición y reposo. El encabezado administrativo usa esa máquina de estados con esfera tridimensional por CSS, ojos, parpadeo y boca. El avatar responde a escucha, habla, pensamiento, éxito, preocupación, sorpresa, alerta, descanso, sueño y despertar. El navegador pausa los efectos al ocultar la página y respeta movimiento reducido. |
| Voz | Una segunda pulsación podía reiniciar una solicitud remota pendiente. El dictado podía iniciarse durante la reproducción. La cancelación invalida eventos tardíos, libera el audio y detiene la solicitud pendiente. Escape y el control Detener interrumpen la lectura. El dictado deja de escuchar después de seis segundos sin actividad reconocida y tiene un límite de 45 segundos. |
| Documentación técnica | El acceso «Consultar fuentes técnicas» utiliza el prefijo «Consulta técnica:» para recuperar extractos públicos y sus enlaces verificables. El corpus inicial cubre BIOS, UEFI, EC/KBC, memoria flash, baterías, impresoras y consolas. La respuesta es local y extractiva. La biblioteca y el análisis visual autorizado de Laboratorio se mantienen como flujos independientes. |
| Historial y atención | Se conserva la memoria de la conversación por usuario y el flujo administrativo de solo lectura. Se mantienen los flujos existentes de WhatsApp, citas, ventas, caja, licencias, AZUR y Laboratorio. El chat conserva el análisis de imágenes en Laboratorio según la decisión del usuario. |
| Monitoreo | Las tareas autenticadas de estabilidad revisan las alertas aunque el navegador esté cerrado. El resultado y su fecha se guardan en `system_state`. Si el resultado tiene menos de un minuto, el centro lo reutiliza. El centro calcula datos actuales para consultas posteriores y conserva el límite de una consulta por minuto y el manejo de fallos del cliente. |

## Reproducción de la validación

```bash
PYTHONPATH=local:local/tests python -m unittest test_adi_assistant_premium_ui test_adi_executive test_adi_voice_remote test_adi_privacy_guard test_appointments_adi test_whatsapp_handoff
PYTHONPATH=local:local/tests python -m unittest test_public_identity test_public_identity_visual test_performance
node --check local/static/app.js
python -m py_compile local/app.py local/adi.py local/adi_exec.py local/adi_technical.py
git diff --check
```

Las pruebas de navegador usan Chromium a 320, 390, 768 y 1366 px con datos ficticios. Se ejercitan foco, Escape, movimiento reducido, sueño, activación del dictado, cancelación de audio y descarte de eventos tardíos. La regresión de seguridad usa bases temporales y servicios simulados.

El entorno de pruebas carece de un micrófono físico. Queda pendiente esa validación y la escucha de una voz sintetizada con hardware real. El registro de la candidata está en «Sin publicar».

## Smart Notifications Premium 2.0

La auditoría encontró varias reglas de tamaño y posición superpuestas para los avisos, recortes de dos líneas en el panel y temporizadores que podían reanudarse al salir con el cursor aunque el teclado siguiera enfocado en el aviso. Se reutiliza la cola de avisos del panel administrativo. El estilo usa los tokens corporativos, permite envolver el texto largo y reserva el espacio del panel lateral cuando está abierto. En pantallas estrechas, la campana mantiene el acceso al historial en una vista independiente.

Los formularios pueden reutilizar `notice-validation.js` para enlazar los campos señalados por el navegador, por la respuesta del servidor o por un validador específico. El primer campo queda disponible en el resumen y los demás se pueden desplegar. Recepción y Agenda abren el paso correspondiente al activar el enlace. Se conservan las advertencias específicas y las confirmaciones de acciones destructivas.

Los avisos transmiten a ADI solo su nivel. La reacción visual se aplica cuando está disponible, sin leer el aviso ni interrumpir escucha, conversación o consultas.

```bash
PYTHONPATH=local:local/tests python -m unittest test_notifications_3 test_smart_notifications test_notifications_3_ui
node --check local/static/notice-validation.js
node --check local/static/appointments.js
```

### Resultados locales

- ADI, privacidad, agenda, voz y atención humana. Pasaron 46 pruebas de la candidata de ADI.
- Identidad visual y rendimiento. Pasaron 12 pruebas con datos ficticios.
- Agenda, idioma, controles y notificaciones. Pasaron 20 pruebas.
- En el último cambio de foco pasaron las dos pruebas dirigidas de notificaciones y ADI. Incluyen 320, 390, 768 y 1366 px, texto largo, teclado, movimiento reducido, espacio libre junto al panel y reacción visual sin voz.
- La suite amplia de 21 pruebas tuvo un tiempo de espera en la carga del historial a 1024 px. La repetición aislada pasó a 1024, 768, 390 y 320 px.

### Validación adicional de audio

- Chromium reprodujo un WAV silencioso con su motor de audio. La prueba verificó pausa, reanudación, cancelación con Escape y liberación de la fuente. El dictado se verificó con un reconocedor simulado, sin enviar audio a servicios externos.
- La vista previa del registro identificó la siguiente versión como 1.25.4 y pasó el control de migraciones. La rama principal remota y producción respondieron con la compilación `8990bfc` de la 1.25.3.
- La repetición secuencial completó 22 pruebas de notificaciones, ADI e identidad visual. Pasó también el historial a 1024 px.

### Medición del avatar

Cada navegador mostró un avatar de prueba durante 60 segundos. Se verificaron 30 transiciones de estado, pausa y movimiento reducido. Los intervalos de fotogramas provienen de una prueba sin interfaz gráfica con un avatar aislado.

- Chromium registró una mediana de 16.7 ms y un percentil 95 de 16.7 ms.
- Edge registró una mediana de 16.7 ms y un percentil 95 de 16.8 ms.
- Firefox registró una mediana de 16.8 ms y un percentil 95 de 17.3 ms.

### Verificación del paquete y de la agenda

- El paquete aislado pasó tres pruebas de WSGI. La reescritura del adaptador de Vercel entregó `notice-validation.js` con estado 200 y tipo JavaScript.
- La ejecución general encontró dos expectativas de agenda reproducibles en la 1.25.3. Las pruebas actualizadas distinguen una consulta conversacional de horarios de una solicitud directa que abre el formulario oficial en español o inglés. Pasaron las ocho pruebas de atención al cliente y las siete de idioma. No se modificó el flujo de producción.
- La nueva ejecución conjunta completó 23 pruebas de atención al cliente, idioma, identidad visual en Chromium y WSGI. También pasaron la compilación de Python, la sintaxis de los tres archivos JavaScript modificados y `git diff --check`.
- Una ejecución adicional completó 18 pruebas de ADI, notificaciones, monitoreo ejecutivo y voz remota.
