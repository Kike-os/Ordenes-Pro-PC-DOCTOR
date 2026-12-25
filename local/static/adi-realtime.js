// ADI Voice Premium 9.0 · conversación de voz en tiempo real (OpenAI Realtime por WebRTC).
// - El micrófono solo se pide después de un clic, y la credencial temporal (60 s) se solicita al servidor después de obtener el permiso.
// - La clave de OpenAI nunca llega al navegador. El audio no se graba ni se guarda: viaja cifrado (WebRTC) y se descarta.
// - Interrupción natural: al hablar la persona, ADI deja de sonar al instante. «Espera / silencio / un momento / ya» la detiene y la deja
//   en espera hasta «escúchame / continúa». «Termina la conversación» cierra la sesión y apaga el micrófono.
// - Las consultas de datos pasan por el servidor (herramientas de solo lectura con los permisos del usuario).
const HOLD = /(^|\b)(adi[, ]+)?(espera|silencio|un momento|c[aá]llate|para ya|alto|^ya\b)/i;
const RESUME = /(^|\b)(adi[, ]+)?(esc[uú]chame|contin[uú]a|sigue|ya puedes hablar)/i;
const FINISH = /(termina|finaliza|cierra) (la )?(conversaci[oó]n|sesi[oó]n)|hasta luego,? adi|ad[ií]os,? adi/i;
const SLOWER = /(habla|ve) m[aá]s (despacio|lento)/i;
const FASTER = /(habla|ve) m[aá]s r[aá]pido/i;
const SHORTER = /(responde|contesta|s[eé]) m[aá]s (corto|breve)|resp(uestas|onde) (m[aá]s )?cortas?/i;

export function createRealtime({request, onState = () => {}, onLevel = () => {}, onTranscript = () => {}, onNote = () => {}, onEnd = () => {}}) {
  let pc = null, dc = null, mic = null, out = null, ctx = null, analyser = null, frame = 0, session = null, startedAt = 0;
  let held = false, speaking = false, idleTimer = 0, maxTimer = 0, speed = 1, said = '', active = false, pendingCalls = 0;
  const send = event => { if (dc && dc.readyState === 'open') dc.send(JSON.stringify(event)); };
  const state = value => onState(value);

  function touch() {
    clearTimeout(idleTimer);
    if (!session) return;
    idleTimer = setTimeout(() => { onNote('Cerré la conversación de voz por inactividad. El micrófono quedó apagado.'); stop(); }, session.idle_seconds * 1000);
  }

  function level() {
    if (!analyser) return;
    const data = new Uint8Array(analyser.fftSize);
    analyser.getByteTimeDomainData(data);
    let sum = 0;
    for (const v of data) { const d = (v - 128) / 128; sum += d * d; }
    // Volumen de la voz de ADI → apertura de la boca del avatar (0–1). Sin voz, la boca se cierra.
    onLevel(speaking && out && !out.muted ? Math.min(1, Math.sqrt(sum / data.length) * 5.5) : 0);
    frame = requestAnimationFrame(level);
  }

  function silence(keep) {
    // Corta la voz al instante: cancela la respuesta en curso y vacía el audio pendiente del lado de OpenAI.
    send({type: 'response.cancel'});
    send({type: 'output_audio_buffer.clear'});
    speaking = false;
    onLevel(0);
    if (!keep) state('listening');
  }

  function hold() {
    held = true;
    if (out) out.muted = true;
    silence(true);
    send({type: 'session.update', session: {type: 'realtime', audio: {input: {turn_detection: {type: 'semantic_vad', create_response: false, interrupt_response: true}}}}});
    state('held');
  }

  function resume(reply) {
    held = false;
    if (out) out.muted = false;
    send({type: 'session.update', session: {type: 'realtime', audio: {input: {turn_detection: {type: 'semantic_vad', create_response: true, interrupt_response: session?.interrupt !== false}}}}});
    state('listening');
    if (reply) send({type: 'response.create'});
  }

  function system(text) {
    send({type: 'conversation.item.create', item: {type: 'message', role: 'system', content: [{type: 'input_text', text}]}});
  }

  function command(text) {
    if (FINISH.test(text)) { onNote('Conversación de voz finalizada.'); stop(); return true; }
    if (held) { if (RESUME.test(text)) { resume(true); return true; } silence(true); return true; }
    if (HOLD.test(text) && text.split(/\s+/).length <= 5) { hold(); return true; }
    if (SLOWER.test(text) || FASTER.test(text)) {
      speed = Math.max(0.8, Math.min(1.2, Math.round((speed + (SLOWER.test(text) ? -0.1 : 0.1)) * 100) / 100));
      send({type: 'session.update', session: {type: 'realtime', audio: {output: {speed}}}});
    }
    if (SHORTER.test(text)) system('Desde ahora responde con una o dos frases, salvo que te pidan más detalle.');
    return false;
  }

  async function runTools(calls) {
    pendingCalls += calls.length;
    state('processing');
    for (const call of calls) {
      let output = '{"error":"no_disponible"}';
      try { output = (await request('/api/adi/realtime/tool', {session_id: session.session_id, name: String(call.name || ''), arguments: String(call.arguments || '{}')})).output; }
      catch (error) { output = JSON.stringify({error: 'consulta_fallida'}); }
      if (!session) return;
      send({type: 'conversation.item.create', item: {type: 'function_call_output', call_id: call.call_id, output}});
    }
    pendingCalls -= calls.length;
    if (!held && session) send({type: 'response.create'});
  }

  async function usage(data, closed = false) {
    if (!session) return;
    try {
      const body = {session_id: session.session_id, usage: JSON.stringify(data || {})};
      if (closed) { body.closed = true; body.seconds = String(Math.round((performance.now() - startedAt) / 1000)); }
      const result = await request('/api/adi/realtime/usage', body);
      if (result.limit_reached && !closed) { onNote('Se alcanzó el límite mensual de gasto de voz. Seguimos por texto.'); stop(); }
    } catch {}
  }

  function handle(message) {
    let event;
    try { event = JSON.parse(message.data); } catch { return; }
    switch (event.type) {
      case 'input_audio_buffer.speech_started':
        touch();
        if (speaking && session?.interrupt !== false) silence(true);
        state(held ? 'held' : 'hearing');
        break;
      case 'input_audio_buffer.speech_stopped':
        if (!held) state('processing');
        break;
      case 'conversation.item.input_audio_transcription.completed': {
        const text = String(event.transcript || '').trim();
        if (!text) break;
        onTranscript('user', text);
        command(text);
        break;
      }
      case 'output_audio_buffer.started':
        touch();
        if (held) { silence(true); break; }
        speaking = true;
        state('speaking');
        break;
      case 'output_audio_buffer.stopped':
      case 'output_audio_buffer.cleared':
        speaking = false;
        onLevel(0);
        if (!pendingCalls) state(held ? 'held' : 'listening');
        break;
      case 'response.output_audio_transcript.delta':
        said += event.delta || '';
        break;
      case 'response.output_audio_transcript.done':
        if (said.trim() || event.transcript) onTranscript('adi', (event.transcript || said).trim());
        said = '';
        break;
      case 'response.done': {
        const response = event.response || {};
        if (response.usage) usage(response.usage);
        const calls = (response.output || []).filter(item => item.type === 'function_call');
        if (calls.length && response.status !== 'cancelled') runTools(calls);
        break;
      }
      case 'error':
        if (!/cancel|no active response/i.test(event.error?.message || '')) onNote('La voz en tiempo real tuvo un problema. Puedes seguir hablando o escribir.');
        break;
      default:
    }
  }

  async function start({mode = 'conversacion', voice = '', volume = 90} = {}) {
    if (active) return;
    if (!navigator.mediaDevices?.getUserMedia || !window.RTCPeerConnection) throw new Error('Este navegador no permite la conversación de voz en tiempo real.');
    active = true;
    state('connecting');
    try {
      // 1) Permiso del micrófono (con cancelación de eco y reducción de ruido del navegador).
      try { mic = await navigator.mediaDevices.getUserMedia({audio: {echoCancellation: true, noiseSuppression: true, autoGainControl: true, channelCount: 1}}); }
      catch (error) { throw new Error(error?.name === 'NotAllowedError' ? 'El micrófono está bloqueado. Permite su uso en el candado de la barra de direcciones.' : 'No se pudo usar el micrófono.'); }
      if (!active) throw new Error('cancelado');
      // 2) Credencial temporal emitida por el servidor (comprueba activación, permisos y límite mensual).
      session = await request('/api/adi/realtime/session', {mode, voice});
      if (!active) throw new Error('cancelado');
      speed = session.speed || 1;
      pc = new RTCPeerConnection();
      out = new Audio();
      out.autoplay = true;
      out.volume = Math.max(0, Math.min(1, (session.volume ?? volume) / 100));
      pc.ontrack = event => {
        out.srcObject = event.streams[0];
        try {
          ctx = new (window.AudioContext || window.webkitAudioContext)();
          analyser = ctx.createAnalyser();
          analyser.fftSize = 512;
          ctx.createMediaStreamSource(event.streams[0]).connect(analyser);
          level();
        } catch {}
      };
      pc.onconnectionstatechange = () => {
        if (!pc) return;
        if (pc.connectionState === 'failed' || pc.connectionState === 'disconnected') { onNote('Se perdió la conexión de voz. Vuelve a pulsar el micrófono para reconectar.'); stop(); }
      };
      mic.getTracks().forEach(track => pc.addTrack(track, mic));
      dc = pc.createDataChannel('oai-events');
      dc.onmessage = handle;
      dc.onopen = () => { state('listening'); touch(); };
      const offer = await pc.createOffer();
      await pc.setLocalDescription(offer);
      const answer = await fetch(session.calls_url, {method: 'POST', body: offer.sdp, headers: {Authorization: 'Bearer ' + session.client_secret, 'Content-Type': 'application/sdp'}});
      session.client_secret = '';
      if (!answer.ok) throw new Error('OpenAI no aceptó la conexión de voz (HTTP ' + answer.status + ').');
      await pc.setRemoteDescription({type: 'answer', sdp: await answer.text()});
      startedAt = performance.now();
      clearTimeout(maxTimer);
      maxTimer = setTimeout(() => { onNote('La sesión de voz llegó a su duración máxima. Pulsa el micrófono para iniciar otra.'); stop(); }, session.session_minutes * 60000);
    } catch (error) {
      const message = error?.message === 'cancelado' ? '' : error?.message;
      stop();
      if (message) throw new Error(message);
    }
  }

  function stop() {
    const had = active;
    active = false;
    clearTimeout(idleTimer);
    clearTimeout(maxTimer);
    cancelAnimationFrame(frame);
    if (session && startedAt) usage({}, true);
    try { dc?.close(); } catch {}
    try { pc?.close(); } catch {}
    mic?.getTracks().forEach(track => track.stop());   // el micrófono queda apagado al terminar
    if (out) { out.pause(); out.srcObject = null; }
    ctx?.close().catch(() => {});
    pc = dc = mic = out = ctx = analyser = session = null;
    held = speaking = false;
    startedAt = 0;
    pendingCalls = 0;
    onLevel(0);
    if (had) { state(''); onEnd(); }
  }

  function mute(on) { mic?.getAudioTracks().forEach(track => { track.enabled = !on; }); if (on && speaking) silence(true); }
  return {start, stop, mute, hold, resume, get active() { return active; }, get held() { return held; }, command};
}
