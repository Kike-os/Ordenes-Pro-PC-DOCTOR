# ADI Voice Premium 9.0 — Voz natural en tiempo real

Conversación por voz con la asistente de administración mediante **OpenAI Realtime por WebRTC**. Esta función amplía la voz existente y no la reemplaza. Se mantienen sin cambios la síntesis por turnos (`adi_voice.py`) y la voz del navegador como respaldo.

## Cómo funciona

1. La persona pulsa el micrófono del asistente. El micrófono nunca se abre solo.
2. El navegador pide permiso del micrófono, con cancelación de eco, reducción de ruido y control de ganancia.
3. Con el permiso concedido, el servidor (`POST /api/adi/realtime/session`) comprueba lo siguiente:
   - rol de administración y CSRF;
   - que el servicio esté activado;
   - que exista la clave;
   - que no se haya alcanzado el límite mensual.

   Luego pide a OpenAI una **credencial temporal de 60 s** (`POST /v1/realtime/client_secrets`). La clave del servidor nunca sale del backend.
4. El navegador negocia el audio directamente con OpenAI (`POST /v1/realtime/calls`, SDP) y abre el canal `oai-events`.
5. Las consultas de datos llegan como llamadas de función. El servidor las ejecuta (`POST /api/adi/realtime/tool`) con las mismas herramientas de solo lectura de ADI y los permisos del usuario. Las respuestas pasan por ADI Privacy Guard.
6. Cada respuesta informa sus tokens. El servidor calcula el costo con la tabla de precios (`POST /api/adi/realtime/usage`) y corta la sesión al llegar al límite.

El audio **no se graba ni se guarda**. Solo se muestran en el chat las transcripciones de la sesión, que no se almacenan.

## Configuración (Configuración → ADI → «ADI Voice Premium»)

- **Por usuario:**
  - voz femenina: Marin (recomendada por OpenAI), Coral, Shimmer o Sage, con botón **Escuchar**;
  - modo de voz;
  - velocidad (0,8–1,2×) y volumen;
  - idioma (español latino neutro / Ecuador);
  - personalidad y expresividad;
  - sensibilidad del micrófono (`semantic_vad` con *eagerness* baja, media o alta);
  - cancelación de ruido (cercano, lejano o apagada);
  - interrupción automática y respuestas habladas.
- **Administración:**
  - activación, que exige marcar «Revisé el costo estimado»;
  - modelo: `gpt-realtime-2.1-mini` (predeterminado) o `gpt-realtime-2.1`;
  - límite mensual en US$, duración máxima por sesión y cierre por inactividad.
- Además muestra un indicador de conexión, el consumo del mes y un historial de 6 meses.

La muestra de voz usa la síntesis de OpenAI (`gpt-4o-mini-tts`), cuenta en el tope diario de voz existente y no abre una sesión en tiempo real. El timbre es el mismo, pero la entonación puede variar algo frente a la conversación en vivo.

## Modos

| Modo | Comportamiento |
|---|---|
| Silencioso | Solo texto. El micrófono dicta un turno, como antes. |
| Voz | Lee las respuestas con la voz existente si «Respuestas habladas» está activo. |
| Conversación natural | Tiempo real: micrófono abierto sin pulsar en cada turno, con interrupciones. |
| Ejecutivo | Tiempo real con respuestas de dos o tres frases centradas en lo administrativo. |

## Interrupciones y órdenes de voz

- Si la persona habla mientras ADI responde, se envían `response.cancel` y `output_audio_buffer.clear`, y ADI calla al instante.
- **«Adi, espera / silencio / un momento / ya»**:
  - deja a ADI en espera: el audio queda silenciado y se desactivan las respuestas automáticas;
  - si algo llega a sonar durante la espera, se vuelve a cortar;
  - ADI solo vuelve con **«escúchame / continúa»**.
- **«Habla más despacio / más rápido»** ajusta la velocidad en ±0,1.
- **«Responde más corto»** pide respuestas de una o dos frases.
- **«Repite»** lo atiende el modelo.
- **«Termina la conversación»** cierra la llamada y apaga el micrófono.
- También se cierra al cerrar el panel, por inactividad (120 s), al llegar a la duración máxima (15 min) o al perder la conexión.

## Avatar

- Mientras ADI habla, la boca del avatar sigue el **volumen real** de su voz, medido con un analizador de Web Audio sobre el audio recibido.
- Los estados existentes (escuchando, pensando, hablando: corazón encendido, gestos, parpadeo) se activan con los eventos de la llamada.
- Cuando el audio termina, la boca se cierra.
- El modelo 3D actual no tiene *morph targets* de visemas, así que la sincronización es por amplitud, no por fonemas.

## Costos (estimación)

Precios oficiales por millón de tokens de audio (entrada / salida), consultados el 25/12/2026:

- `gpt-realtime-2.1-mini`: US$ 10 / 20.
- `gpt-realtime-2.1`: US$ 32 / 64.

Estimación por minuto de conversación:

- mini: US$ 0,015–0,04 (aprox. US$ 0,90–2,40 por hora);
- 2.1: US$ 0,05–0,13 (aprox. US$ 2,90–7,60 por hora).

El consumo real se mide con los tokens de cada respuesta y se muestra en el panel.

## Archivos

- `local/adi_realtime.py` (nuevo): configuración, preferencias por usuario, credencial temporal, herramientas, consumo y límite.
- `local/app.py`:
  - rutas `GET /api/adi/realtime` y `POST /api/adi/realtime`, `/prefs`, `/sample`, `/session`, `/tool` y `/usage`;
  - CSP `connect-src` añade `https://api.openai.com`;
  - servir `adi-realtime.js`.
- `local/static/adi-realtime.js` (nuevo): cliente WebRTC, órdenes de voz, nivel de audio e inactividad.
- `local/static/adi-widget.js`: integración en el micrófono del asistente, la barra de conversación, las transcripciones y el avatar.
- `local/static/app.js` y `local/static/app.css`: tarjeta «ADI Voice Premium».
- `local/tests/test_adi_voice_90.py` (nuevo): unidad, servidor y navegador. OpenAI y WebRTC se simulan y no se hacen llamadas reales.

## Pendiente real

- Activar el servicio en producción requiere la autorización del gerente, por el costo.
- La calidad de voz, la naturalidad, la pronunciación, la latencia y la cancelación de eco solo se pueden validar con la clave real en la oficina. Las pruebas automáticas cubren el flujo, la seguridad y los costos con OpenAI simulado.
