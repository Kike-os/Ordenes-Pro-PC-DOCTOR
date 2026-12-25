// ADI Assistant Premium 7.0 — Living Intelligence 3D.
// Controlador del botón flotante: reutiliza el motor de avatar.js (una sola escena y un solo bucle de dibujo por instancia)
// y le añade comportamiento autónomo, puente de eventos del sistema, arrastre, tamaño y calidad.
// No consulta al servidor: solo escucha los eventos que la aplicación ya emite (avisos y notificaciones).
import {mount, STATES} from './avatar.js?v=7.0';

export {STATES};
export const DEFAULTS = Object.freeze({enabled: true, size: 96, quality: 'auto', movements: true, follow: true, expressions: true,
  rest: true, sleep: true, idle: 2, light: 1, notify: true, x: 0, y: 0});
export const SIZES = [80, 96, 112, 128];
const SEEN_KEY = 'ordenes-pro:adi70:seen', GREET_KEY = 'ordenes-pro:adi70:greeted';
// Estados que se mantienen aunque las expresiones estén desactivadas (informan algo real, no son gestos).
const FUNCTIONAL = new Set(['SLEEPING', 'RESTING', 'WAKING_UP', 'OFFLINE']);

export function normalize(raw = {}) {
  const out = {...DEFAULTS, ...raw};
  out.size = SIZES.includes(+out.size) ? +out.size : DEFAULTS.size;
  out.quality = ['auto', 'high', 'medium', 'low'].includes(out.quality) ? out.quality : 'auto';
  out.idle = [1, 2, 5, 10].includes(+out.idle) ? +out.idle : DEFAULTS.idle;
  out.light = Math.max(0.6, Math.min(1.4, +out.light || 1));
  out.x = Number.isFinite(+out.x) ? Math.round(+out.x) : 0;
  out.y = Number.isFinite(+out.y) ? Math.round(+out.y) : 0;
  for (const key of ['enabled', 'movements', 'follow', 'expressions', 'rest', 'sleep', 'notify']) out[key] = out[key] !== false;
  return out;
}

// Traduce una notificación del sistema (clave, tipo e icono que ya envía /api/notifications) a una reacción.
export function reaction({key = '', kind = 'info', icon = ''} = {}) {
  if (/^mail:new:|^mail:\d/.test(key)) return {state: 'SURPRISED', then: 'NOTIFICATION', important: false};
  if (/^ready:order:/.test(key)) return {state: 'SUCCESS', important: true};
  if (/^version:/.test(key)) return {state: 'HAPPY', important: false};
  if (/^update:/.test(key)) return {state: 'NOTIFICATION', important: false};
  if (/^appointment:/.test(key) || icon === 'calendar') return {state: 'NOTIFICATION', important: kind === 'warning'};
  if (kind === 'error') return {state: 'ERROR', important: true};
  if (kind === 'warning') return {state: 'WARNING', important: true};
  if (kind === 'success') return {state: 'SUCCESS', important: true};
  return {state: 'NOTIFICATION', important: false};
}

const store = {
  get(name, fallback) { try { return JSON.parse(sessionStorage.getItem(name) || 'null') ?? fallback; } catch { return fallback; } },
  set(name, value) { try { sessionStorage.setItem(name, JSON.stringify(value)); } catch {} }
};

export function createLiving({root, toggle, host, read: chat = () => ({}), save = () => {}, settings = {}}) {
  let prefs = normalize(settings), avatar = null, destroyed = false, paused = false, hover = false;
  let lastActivity = performance.now(), sequence = [], current = null, lastNotice = {}, timer = 0;
  const seen = new Set(store.get(SEEN_KEY, []));
  const lifetime = new AbortController(), {signal} = lifetime;

  // ---- Comportamiento: transitorios con prioridad y duración; al vencer vuelve al estado de base. ----
  function play(name, ms, priority = 1, then = null) {
    const now = performance.now();
    state(now);                                               // avanza la secuencia en curso antes de comparar prioridades
    if (current && now < current.until && current.priority > priority) return false;
    current = {state: name, until: now + ms, priority};
    sequence = then ? [then] : [];
    poke();
    return true;
  }
  function base(now) {
    const elapsed = now - lastActivity, calmAt = prefs.idle * 60000;
    if (prefs.sleep && elapsed >= calmAt * 5) return 'SLEEPING';
    if (prefs.rest && elapsed >= calmAt * 2.5) return 'RESTING';
    if (hover) return 'HAPPY';
    return 'IDLE';
  }
  function state(now = performance.now()) {
    if (!navigator.onLine || root.dataset.state === 'offline') return 'OFFLINE';
    if (current && now >= current.until) {
      const next = sequence.shift();
      current = next ? {...next, until: now + next.ms} : null;
    }
    if (current) return current.state;
    const voice = root.dataset.voice || chat().voice;
    if (voice === 'speaking') return 'SPEAKING';
    if (voice === 'listening') return 'LISTENING';
    if (voice === 'processing') return 'THINKING';
    return base(now);
  }
  function calm(now) { return now - lastActivity >= prefs.idle * 60000; }
  function read(now = performance.now()) {
    let name = state(now);
    if (!prefs.expressions && !FUNCTIONAL.has(name)) name = 'IDLE';
    const top = {high: 60, medium: 45, low: 30}[prefs.quality] || 60;
    return {state: STATES[name] || 'idle', name, voice: chat().jaw || 0, quality: prefs.quality, light: prefs.light,
      follow: prefs.follow, movements: prefs.movements, winks: prefs.expressions,
      fps: calm(now) || paused ? Math.min(30, top) : top};
  }
  // Repinta el atributo público y programa el siguiente cambio de estado (fin del transitorio o umbral de inactividad).
  function poke() {
    if (destroyed) return;
    const now = performance.now(), name = read(now).name;
    if (root.dataset.adiLiving !== name) root.dataset.adiLiving = name;
    avatar?.wake();
    clearTimeout(timer);
    const calmAt = prefs.idle * 60000, elapsed = now - lastActivity;
    const marks = [current ? current.until - now : Infinity];
    for (const at of [calmAt, calmAt * 2.5, calmAt * 5]) if (elapsed < at) marks.push(at - elapsed);
    const wait = Math.min(...marks);
    if (Number.isFinite(wait)) timer = setTimeout(poke, Math.max(16, wait + 8));
  }
  function activity() {
    const now = performance.now(), was = base(now);
    lastActivity = now;
    if (was === 'SLEEPING' || was === 'RESTING') play('WAKING_UP', 1200, 2, {state: 'HAPPY', ms: 900, priority: 1});
    else if (now - (activity.at || 0) > 900) poke();
    activity.at = now;
  }

  // ---- Puente de eventos: solo eventos existentes de la aplicación. ----
  function notice(kind) {
    if (!prefs.notify) return;
    const now = performance.now();
    if (now - (lastNotice[kind] || 0) < 4000) return;       // sin reacciones repetidas por avisos en ráfaga
    lastNotice[kind] = now;
    const map = {success: ['SUCCESS', 1800, 2], error: ['ERROR', 2200, 4], warning: ['WARNING', 2000, 3], info: ['NOTIFICATION', 1600, 1]};
    const [name, ms, priority] = map[kind] || map.info;
    if (base(now) === 'SLEEPING' && kind !== 'error') return;   // un aviso común no la despierta
    play(name, ms, priority);
  }
  function notification(item) {
    if (!prefs.notify || !item?.key || seen.has(item.key)) return;
    seen.add(item.key);
    store.set(SEEN_KEY, [...seen].slice(-200));
    const now = performance.now(), sleeping = ['SLEEPING', 'RESTING'].includes(base(now)), out = reaction(item);
    if (sleeping && !out.important) return;
    const priority = out.state === 'ERROR' ? 4 : out.state === 'WARNING' ? 3 : 2, after = out.then ? {state: out.then, ms: 2000, priority} : null;
    if (sleeping) { lastActivity = now; play('WAKING_UP', 1000, priority, {state: out.state, ms: 2400, priority}); }
    else play(out.state, out.then ? 1100 : 2400, priority, after);
  }
  document.addEventListener('ordenes:notice', event => notice(event.detail?.kind), {signal});
  document.addEventListener('ordenes:adi-event', event => { for (const item of [].concat(event.detail?.items || event.detail || [])) notification(item); }, {signal});
  addEventListener('online', poke, {signal});
  addEventListener('offline', poke, {signal});
  let moveAt = 0;
  for (const kind of ['pointerdown', 'keydown', 'wheel', 'touchstart']) addEventListener(kind, activity, {signal, passive: true, capture: true});
  addEventListener('pointermove', () => { const now = performance.now(); if (now - moveAt > 1000) { moveAt = now; activity(); } }, {signal, passive: true});
  document.addEventListener('visibilitychange', () => { if (!document.hidden) activity(); }, {signal});
  toggle.addEventListener('pointerenter', () => { hover = true; poke(); }, {signal});
  toggle.addEventListener('pointerleave', () => { hover = false; poke(); }, {signal});

  // ---- Arrastre con posición recordada, siempre dentro de la ventana. ----
  const margin = 22, mobile = matchMedia('(max-width: 860px)');
  let drag = null, suppress = false;
  function offsets(x, y) {
    toggle.style.translate = '';
    const rect = toggle.getBoundingClientRect();
    const dx = Math.max(margin - rect.left, Math.min(innerWidth - margin - rect.right, x));
    const dy = Math.max(margin - rect.top, Math.min(innerHeight - margin - rect.bottom, y));
    const fx = mobile.matches ? 0 : Math.round(dx), fy = mobile.matches ? 0 : Math.round(dy);
    toggle.style.translate = fx || fy ? fx + 'px ' + fy + 'px' : '';
    return [fx, fy];
  }
  toggle.addEventListener('pointerdown', event => {
    if (event.button !== 0 || mobile.matches || !prefs.enabled) return;
    drag = {id: event.pointerId, sx: event.clientX, sy: event.clientY, x: prefs.x, y: prefs.y, moved: false};
    toggle.setPointerCapture?.(event.pointerId);
  }, {signal});
  toggle.addEventListener('pointermove', event => {
    if (!drag || event.pointerId !== drag.id) return;
    const mx = event.clientX - drag.sx, my = event.clientY - drag.sy;
    if (!drag.moved && Math.hypot(mx, my) < 6) return;
    if (!drag.moved) { drag.moved = true; root.classList.add('adi-dragging'); play('SURPRISED', 500, 1); }
    offsets(drag.x + mx, drag.y + my);
  }, {signal});
  const drop = event => {
    if (!drag || event.pointerId !== drag.id) return;
    if (drag.moved) {
      const [x, y] = offsets(drag.x + event.clientX - drag.sx, drag.y + event.clientY - drag.sy);
      prefs = {...prefs, x, y}; save({x, y}); suppress = true; root.classList.remove('adi-dragging'); play('HAPPY', 900, 1);
    }
    drag = null;
  };
  toggle.addEventListener('pointerup', drop, {signal});
  toggle.addEventListener('pointercancel', event => { if (drag?.moved) root.classList.remove('adi-dragging'); drag = null; offsets(prefs.x, prefs.y); }, {signal});
  // Tras arrastrar no se abre el chat: el clic se detiene antes de llegar al botón.
  root.addEventListener('click', event => { if (suppress && toggle.contains(event.target)) { event.stopImmediatePropagation(); event.preventDefault(); } suppress = false; }, {signal, capture: true});
  let resizeTimer = 0;
  addEventListener('resize', () => { clearTimeout(resizeTimer); resizeTimer = setTimeout(() => offsets(prefs.x, prefs.y), 120); }, {signal, passive: true});
  mobile.addEventListener('change', () => offsets(prefs.x, prefs.y), {signal});

  function apply() {
    root.classList.toggle('adi-living', prefs.enabled);
    root.style.setProperty('--adi-size', prefs.size + 'px');
    root.dataset.adiQuality = prefs.quality;
    if (!prefs.enabled) { avatar?.destroy(); avatar = null; delete root.dataset.adiLiving; toggle.style.translate = ''; return; }
    requestAnimationFrame(() => offsets(prefs.x, prefs.y));
    if (!avatar && !paused) avatar = mount(host, read, {interactionTarget: null, follow: 'global', allowSoftware: window.ADI_ALLOW_SOFTWARE === true});
    poke();
  }

  // Saludo una sola vez por sesión: despierta, sonríe y saluda. Empieza cuando la robot ya se ve (primer cuadro 3D),
  // o a los 5 s con la imagen fija, para no «gastarlo» mientras el equipo prepara los gráficos.
  let greetWatch = null, greetTimer = 0;
  function greet() {
    greetWatch?.disconnect(); clearTimeout(greetTimer); greetWatch = null;
    if (destroyed || store.get(GREET_KEY, false)) return;
    store.set(GREET_KEY, true);
    current = {state: 'WAKING_UP', until: performance.now() + 900, priority: 3};
    sequence = [{state: 'GREETING', ms: 2600, priority: 3}, {state: 'HAPPY', ms: 900, priority: 1}];
    poke();
  }
  if (!store.get(GREET_KEY, false)) {
    greetWatch = new MutationObserver(() => { if (host.dataset.crystal === '3d') greet(); });
    greetWatch.observe(host, {attributes: true, attributeFilter: ['data-crystal']});
    greetTimer = setTimeout(greet, 5000);
  }
  apply();

  return {
    read, play, notice, notification,
    stats: () => avatar?.stats() || {fps: 0, frames: 0, mode: prefs.enabled ? 'loading' : 'off'},
    prefs: () => ({...prefs}),
    update(patch) {
      const before = prefs;
      prefs = normalize({...prefs, ...patch});
      if (before.quality !== prefs.quality && avatar) { avatar.destroy(); avatar = null; }
      apply();
      return {...prefs};
    },
    reset() { prefs = {...prefs, x: 0, y: 0}; save({x: 0, y: 0}); offsets(0, 0); },
    // ADI 8.0: con el chat abierto el botón se oculta y su escena se libera (una sola robot y un solo renderizador a la vez:
    // la de la cabecera). Al cerrar o minimizar se vuelve a montar; el estado y la personalidad siguen en este controlador.
    pause(value) {
      paused = !!value;
      if (paused) { host.dataset.motion = 'paused'; avatar?.destroy(); avatar = null; }
      else { delete host.dataset.motion; if (prefs.enabled && !avatar) avatar = mount(host, read, {interactionTarget: null, follow: 'global', allowSoftware: window.ADI_ALLOW_SOFTWARE === true}); }
      avatar?.wake(); poke();
    },
    destroy() { destroyed = true; lifetime.abort(); clearTimeout(timer); clearTimeout(greetTimer); greetWatch?.disconnect(); avatar?.destroy(); avatar = null; }
  };
}

// ADI_ALLOW_SOFTWARE solo lo fijan las pruebas automáticas (Chromium sin tarjeta gráfica); en uso normal se exige WebGL por hardware.
// Vista previa interactiva (Configuración): misma robot, estado elegido por la persona.
export function preview(host, getState, getPrefs = () => DEFAULTS) {
  return mount(host, (now = performance.now()) => {
    const p = normalize(getPrefs()), name = getState();
    return {state: STATES[name] || 'idle', name, quality: p.quality, light: p.light, follow: p.follow, movements: p.movements,
      winks: p.expressions, fps: {high: 60, medium: 45, low: 30}[p.quality] || 60, voice: name === 'SPEAKING' ? 0.35 + Math.abs(Math.sin(now / 140)) * 0.5 : 0};
  }, {interactionTarget: host, follow: 'local', allowSoftware: window.ADI_ALLOW_SOFTWARE === true});
}
