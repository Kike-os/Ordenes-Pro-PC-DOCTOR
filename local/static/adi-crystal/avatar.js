const poses = {
  idle:       [0.64, 0, 0.08, 0, 0, 0.10],
  success:    [1, 0, 0.37, 0, 0.12, -0.10],
  surprise:   [0.12, 0, 0.92, 0, 0, 0.14],
  listening:  [0.26, 0, 0.55, 0, 0, -0.11],
  consulting: [0, 0.15, 0.05, 0.73, 0.23, 0.13],
  working:    [0, 0.20, 0.13, 0.68, 0.17, 0],
  concern:    [0, 0.85, 0.35, 0.60, 0.05, -0.12],
  error:      [0, 1, 0.75, 0.58, 0, 0],
  rest:       [0.15, 0, 0, 0, 0.50, -0.12],
  tired:      [0.05, 0, 0.20, 0, 0.66, -0.16],
  sleep:      [0.07, 0, 0, 0, 1, -0.21],
  waking:     [0.35, 0, 0.86, 0, 0, 0.10],
  speaking:   [0.28, 0, 0.25, 0, 0, 0],
  happy:      [0.92, 0, 0.30, 0, 0.06, 0.06],
  greeting:   [0.86, 0, 0.62, 0, 0, 0.12],
  excited:    [1, 0, 0.85, 0, 0, 0.15],
  alert:      [0, 0.70, 0.62, 0.40, 0, -0.04],
  offline:    [0.10, 0.10, 0, 0, 0.42, -0.10]
};

const motion = matchMedia('(prefers-reduced-motion: reduce)');
const lightDevice = (navigator.hardwareConcurrency || 8) <= 4 ||
  (navigator.deviceMemory || 8) <= 4 || matchMedia('(max-width: 600px)').matches;
const clamp = value => Math.max(0, Math.min(1, value));

function particles(T, vertices, size, foreground = false) {
  const geometry = new T.BufferGeometry();
  geometry.setAttribute('position', new T.Float32BufferAttribute(vertices, 3));
  const phase = vertices.filter((_, index) => index % 3 === 0).map((_, index) => (index * 2.39996) % 6.28);
  geometry.setAttribute('phase', new T.Float32BufferAttribute(phase, 1));
  const material = new T.ShaderMaterial({
    transparent: true, depthWrite: false,
    uniforms: {density: {value: 1}, time: {value: 0}},
    vertexShader: `
      attribute float phase;
      uniform float time;
      varying float brightness;
      varying float tint;
      void main() {
        brightness = 0.45 + 0.55 * pow(0.5 + 0.5 * sin(phase + time), 3.0);
        tint = 0.5 + 0.5 * cos(phase);
        gl_PointSize = ${size.toFixed(2)} * (0.6 + 0.7 * brightness);
        gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.0);
      }`,
    fragmentShader: `
      uniform float density;
      varying float brightness;
      varying float tint;
      void main() {
        float radius = length(gl_PointCoord - 0.5) * 2.0;
        if (radius > 1.0) discard;
        float light = exp(-radius * radius * 6.0) * brightness * density;
        vec3 color = mix(vec3(0.24,0.62,1.0),vec3(1.0,0.36,0.75),tint);
        gl_FragColor = vec4(mix(color,vec3(1.0),light),light);
      }`
  });
  if (foreground) {
    material.depthTest = false;
    material.blending = T.AdditiveBlending;
  }
  const points = new T.Points(geometry, material);
  points.renderOrder = 3;
  return points;
}

function starlight(T) {
  const dots = [];
  for (let i = 0; i < 134; i++) {
    const angle = i * 2.39996, r = Math.sqrt((i + 0.5) / 134) * 1.02;
    const x = Math.cos(angle) * r, y = Math.sin(angle) * r * 0.96;
    if (Math.hypot(Math.abs(x) - 0.34, y - 0.13) < 0.29 || Math.hypot(x * 1.5, y + 0.23) < 0.18) continue;
    dots.push(x, y, Math.sqrt(Math.max(0, 1 - r * r)) * 0.83);
  }
  return particles(T, dots, 2.7, true);
}

function dreamscape(T) {
  const group = new T.Group();
  const dots = [], stars = [], traces = [];
  for (let i = 0; i < 43; i++) {
    const angle = i * 2.39996;
    const radius = 1.06 + (i % 13) * 0.044;
    const x = Math.cos(angle) * radius, y = Math.sin(angle) * radius, z = Math.sin(i) * 0.19;
    dots.push(x, y, z);
    if (i % 7 === 0) {
      stars.push(x - 0.056, y, z, x + 0.056, y, z, x, y - 0.082, z, x, y + 0.082, z);
    }
    if (i % 5 === 0) {
      const step = Math.sign(x) * 0.13;
      traces.push(x, y, z, x + step, y, z, x + step, y, z, x + step, y + 0.11, z);
    }
  }
  for (let band = 0; band < 2; band++) {
    const orbit = step => {
      const t = step * 0.062 + band * 1.85;
      return [1.46 * Math.cos(t), (band ? -0.68 : 0.56) + 0.29 * Math.cos(t) + 0.22 * Math.sin(t), 0.95 * Math.sin(t)];
    };
    for (let i = 0; i < 89; i++) {
      if (i % 23 < 19) traces.push(...orbit(i), ...orbit(i + 1));
      if (i % 8 === 0) dots.push(...orbit(i));
    }
  }
  const make = (Type, material, vertices) => {
    const geometry = new T.BufferGeometry();
    geometry.setAttribute('position', new T.Float32BufferAttribute(vertices, 3));
    group.add(new Type(geometry, material));
  };
  group.add(particles(T, dots, 3.4));
  make(T.LineSegments, new T.LineBasicMaterial({color: 0xf5c8ef, transparent: true, depthWrite: false}), stars);
  make(T.LineSegments, new T.LineBasicMaterial({color: 0xa68bfc, transparent: true, depthWrite: false}), traces);
  return group;
}

function glow(T) {
  const material = new T.ShaderMaterial({
    transparent: true,
    blending: T.AdditiveBlending,
    depthWrite: false,
    uniforms: {intensity: {value: 0.6}},
    vertexShader: `
      varying vec2 plane;
      void main() {
        plane = uv * 2.0 - 1.0;
        gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.0);
      }`,
    fragmentShader: `
      varying vec2 plane;
      uniform float intensity;
      void main() {
        float r2 = dot(plane, plane);
        float density = 0.0;
        for (int i = 0; i < 6; i++) {
          float z = (float(i) + 0.5) / 3.0 - 1.0;
          density += exp(-7.0 * (r2 + z*z));
        }
        float edge = max(0.0, 1.0-r2);
        vec3 tint = mix(vec3(0.34,0.20,0.93), vec3(0.91,0.36,0.71), smoothstep(-0.65,0.75,plane.x+plane.y));
        gl_FragColor = vec4(tint, density * edge * intensity * 0.52);
      }`
  });
  const mesh = new T.Mesh(new T.PlaneGeometry(3.24, 3.24), material);
  mesh.position.z = -0.97;
  return mesh;
}

function tuneGlass(shell) {
  shell.material.onBeforeCompile = shader => {
    shader.fragmentShader = shader.fragmentShader.replace('#include <opaque_fragment>', `
      float fresnel = pow(1.0 - abs(dot(normal, normalize(vViewPosition))), 2.5);
      float angle = atan(normal.y, normal.x);
      float coolArc = pow(max(0.0, cos(angle - 2.82)), 18.0)
                    + pow(max(0.0, cos(angle + 0.77)), 22.0);
      float warmArc = pow(max(0.0, cos(angle - 1.97)), 31.0)
                    + pow(max(0.0, cos(angle + 1.49)), 22.0);
      float violetArc = pow(max(0.0, cos(angle - 0.69)), 35.0);
      vec3 rim = vec3(0.018, 0.034, 0.155)
               + coolArc * vec3(0.11, 0.88, 1.55)
               + warmArc * vec3(1.65, 0.32, 0.59)
               + violetArc * vec3(0.96, 0.20, 1.35);
      outgoingLight = mix(outgoingLight, rim, fresnel * 0.91);
      #include <opaque_fragment>
    `);
  };
}

function release(tree) {
  tree.traverse(node => {
    node.geometry?.dispose();
    node.material?.dispose();
  });
}

async function createScene(canvas, gl, signal, width = 0) {
  const T = await import('./engine.js?v=5.0');
  if (signal.aborted) return null;
  const renderer = new T.WebGLRenderer({canvas, context: gl, alpha: true, antialias: true});
  const scene = new T.Scene();
  let environment, studio, pmrem;
  try {
    // v1.25.8: resolución según el tamaño real del avatar (nítido en la bienvenida); tope 384 px, y 160 px en equipos modestos.
    const side = Math.min(lightDevice ? 160 : 384, Math.max(lightDevice ? 136 : 216, Math.round(width * Math.min(devicePixelRatio || 1, 2))));
    renderer.setSize(side, side, false);
    renderer.transmissionResolutionScale = lightDevice ? 0.5 : 0.75;
    renderer.toneMapping = T.ACESFilmicToneMapping;
    renderer.toneMappingExposure = 0.98;
    studio = new T.RoomEnvironment();
    pmrem = new T.PMREMGenerator(renderer);
    environment = pmrem.fromScene(studio, 0.045, 0.1, 40, {size: 128});
    scene.environment = environment.texture;
    scene.environmentIntensity = 0.71;
    scene.add(new T.AmbientLight(0xe0ccff, 0.51));
    const key = new T.DirectionalLight(0xffe8fb, 1.95);
    const rim = new T.DirectionalLight(0x64b2ff, 2.8);
    key.position.set(-5, 7, 3);
    rim.position.set(4, 2, -3);
    const fill = new T.DirectionalLight(0xff61c3, 2.1);
    fill.position.set(2, -3, -1);
    scene.add(key, rim, fill);
    const response = await fetch(new URL('./adi.glb?v=5.2', import.meta.url), {signal});
    if (!response.ok) throw new Error('ADI GLB');
    const asset = await new T.GLTFLoader().parseAsync(await response.arrayBuffer(), '');
    scene.add(asset.scene);
    if (signal.aborted) throw new Error('ADI detached');
    const camera = new T.PerspectiveCamera(36, 1, 0.1, 30);
    camera.position.set(0, 0, 5.02);
    const haze = glow(T), dream = dreamscape(T);
    const model = asset.scene.children[0];
    tuneGlass(model.getObjectByName('Shell'));
    const glitter = starlight(T);
    model.add(glitter);
    scene.add(haze, dream);
    return {renderer, scene, camera, model, haze, dream, glitter,
      dispose() { release(scene); environment.dispose(); renderer.dispose(); }};
  } catch (error) {
    release(scene);
    environment?.dispose();
    renderer.dispose();
    throw error;
  } finally {
    studio?.dispose();
    pmrem?.dispose();
  }
}

function morph(mesh, name, weight) {
  mesh.morphTargetInfluences[mesh.morphTargetDictionary[name]] = weight;
}

export function mount(host, read, {allowSoftware = false, interactionTarget = host.closest('.ax')} = {}) {
  const lifetime = new AbortController(), {signal} = lifetime;
  const canvas = document.createElement('canvas');
  canvas.className = 'adi-crystal-canvas';
  canvas.setAttribute('aria-hidden', 'true');
  let structure, frame = 0, delay = 0, visible = true, loading = false, failed = false;
  let last = 0, movedUntil = 0, blinkAt = Infinity, slowFrames = 0;
  let pointerX = 0, pointerY = 0, gazeX = 0, gazeY = 0, mouthOpen = 0, winkAt = 0, winkSide = 0, greeted = false;
  const pose = [...poses.idle];

  function stop() {
    clearTimeout(delay);
    cancelAnimationFrame(frame);
    delay = frame = 0;
  }

  function destroyGraphics() {
    stop();
    if (!structure) return;
    structure.dispose();
    structure.renderer.forceContextLoss();
    structure = null;
    canvas.remove();
    delete host.dataset.crystal;
  }

  function ready() {
    return !signal.aborted && host.isConnected && !document.hidden && visible &&
      !motion.matches && host.closest('[data-motion="paused"]') === null;
  }

  function schedule(wait = 0) {
    if (!structure || !ready() || frame || delay) return;
    if (wait > 17) {
      delay = setTimeout(() => { delay = 0; schedule(); }, wait);
    } else {
      frame = requestAnimationFrame(draw);
    }
  }

  function draw(now) {
    frame = 0;
    if (!ready() || !structure) return;
    const {renderer, scene, camera, model, haze, dream, glitter, eyes, brows, mouth} = structure;
    const {state, voice, dreaming = false, winks = true} = read(now);
    const interval = now - last;
    const elapsed = Math.min(100, last ? interval : 16.7);
    last = now;
    const target = poses[state] || poses.idle;
    const easing = 1 - Math.exp(-elapsed / (state === 'waking' || state === 'error' ? 46 : 113));
    for (let i = 0; i < pose.length; i++) pose[i] += (target[i] - pose[i]) * easing;
    const [smile, concern, raised, focus, eyelids, tilt] = pose;
    const sleeping = state === 'sleep';
    const subdued = sleeping || state === 'rest' || state === 'tired';
    // Cansada: bostezo suave cada 6 s (solo visual).
    const yawnPhase = (now % 6000) / 6000, yawn = state === 'tired' && yawnPhase > 0.7 && yawnPhase < 0.92 ? Math.sin(Math.PI * (yawnPhase - 0.7) / 0.22) * 0.8 : 0;
    const active = state === 'speaking' || state === 'listening' || now < movedUntil;
    if (now > blinkAt + 180) blinkAt = now + 3300 + Math.random() * 3700;
    const blink = now >= blinkAt ? Math.max(0, Math.sin(Math.PI * (now - blinkAt) / 180)) : 0;
    // Guiños ocasionales (solo despierta y tranquila) y uno al saludar; nunca mientras habla, escucha o duerme.
    const calm = state === 'idle' || state === 'happy' || state === 'greeting' || state === 'excited';
    if (state === 'greeting' && !greeted) { greeted = true; winkAt = now + 600; winkSide = 1; }
    if (state !== 'greeting') greeted = false;
    if (!winkAt && winks && calm) { winkAt = now + 25000 + Math.random() * 35000; winkSide = Math.random() < 0.5 ? 0 : 1; }
    if (winkAt && (!winks || !calm) && state !== 'greeting') winkAt = 0;
    const wink = winkAt && now >= winkAt ? Math.max(0, Math.sin(Math.PI * Math.min(1, (now - winkAt) / 420))) : 0;
    if (winkAt && now > winkAt + 420) winkAt = 0;
    const winking = wink > 0;
    const closeBoth = clamp(Math.max(eyelids, blink));
    const drift = subdued ? 0 : Math.sin(now / 1800) * 0.19;
    gazeX += (pointerX + drift - gazeX) * easing;
    gazeY += (pointerY - gazeY) * easing;
    mouthOpen += ((state === 'speaking' ? clamp(voice || 0) : state === 'surprise' ? 0.55 : state === 'excited' ? 0.5 : state === 'greeting' ? 0.32 : ['idle', 'success', 'waking', 'happy'].includes(state) ? 0.2 : yawn) - mouthOpen) * (1 - Math.exp(-elapsed / 39));
    // Respiración simulada: más lenta y profunda al dormir.
    const breath = 1 + Math.sin(now / (sleeping ? 2600 : subdued ? 2000 : 1600)) * (sleeping ? 0.012 : 0.007);
    model.scale.setScalar(breath);

    model.rotation.set(gazeY * -0.05, gazeX * 0.13, tilt);
    model.position.y += ((subdued ? -0.06 : 0) - model.position.y) * easing;
    for (const [side, {eye, sclera, gaze, socket, lashes}] of eyes.entries()) {
      const close = clamp(Math.max(closeBoth, side === winkSide ? wink : 0));
      eye.scale.y = 1 - close * 0.54;
      morph(sclera, 'Blink', close);
      morph(socket, 'Blink', close);
      for (const lash of lashes) morph(lash, 'Blink', close);
      sclera.visible = close < 0.89;
      gaze.visible = close < 0.78;
      gaze.position.set(gazeX * 0.051, gazeY * 0.041, 0);
    }
    for (const brow of brows) {
      morph(brow, 'Raise', raised);
      morph(brow, 'Furrow', focus);
    }
    morph(mouth, 'Smile', smile * (1 - mouthOpen * 0.55));
    morph(mouth, 'Frown', concern);
    morph(mouth, 'Open', mouthOpen);
    // Pulso luminoso según la actividad (piensa, trabaja, habla) y luz reducida en descanso.
    const busy = state === 'consulting' || state === 'working' || state === 'speaking';
    haze.material.uniforms.intensity.value = 0.58 - eyelids * 0.25 + (busy ? Math.sin(now / 380) * 0.07 : 0) + (state === 'excited' ? 0.08 : 0);
    dream.visible = eyelids > 0.55 && sleeping && dreaming;
    glitter.material.uniforms.time.value = now / 970;
    glitter.material.uniforms.density.value = 0.76 + eyelids * 0.15;
    dream.rotation.z = Math.sin(now / 3200) * 0.19;
    for (const [index, item] of dream.children.entries()) {
      const opacity = clamp((eyelids - 0.55) * 1.9) * (0.65 + Math.sin(now / 840 + index) * 0.25);
      if (item.material.uniforms) {
        item.material.uniforms.time.value = now / 840;
        item.material.uniforms.density.value = opacity;
      } else item.material.opacity = opacity;
    }

    const before = performance.now();
    try {
      renderer.render(scene, camera);
    } catch {
      failed = true;
      destroyGraphics();
      return;
    }
    const costly = performance.now() - before > 25 || (active && interval > 75 && interval < 150);
    slowFrames = costly ? slowFrames + 1 : Math.max(0, slowFrames - 1);
    if (slowFrames > 24) {
      if (canvas.width > 112) {
        renderer.setSize(112, 112, false);
        renderer.transmissionResolutionScale = 0.45;
        slowFrames = 0;
      } else {
        failed = true;
        destroyGraphics();
        return;
      }
    }
    host.dataset.crystal = '3d';
    if (active || blink > 0 || winking || busy || state === 'excited' || state === 'greeting') schedule(lightDevice ? 28 : 0);
    else if (sleeping) schedule(dreaming ? 66 : 100);    // menos cuadros dormida (10–15 por segundo)
    else if (subdued) schedule(80);
    else schedule(Math.max(20, Math.min(50, blinkAt - now, (winkAt || Infinity) - now)));   // ~20 cuadros/s para la respiración
  }

  async function start() {
    if (!ready() || loading || failed) return;
    if (structure) { schedule(); return; }
    let gl;
    try {
      gl = canvas.getContext('webgl2', {
        alpha: true, antialias: true, powerPreference: 'low-power',
        failIfMajorPerformanceCaveat: !allowSoftware
      });
    } catch {
      failed = true;
      return;
    }
    if (!gl) { failed = true; return; }
    const debug = gl.getExtension('WEBGL_debug_renderer_info');
    const name = debug ? gl.getParameter(debug.UNMASKED_RENDERER_WEBGL) : '';
    if (!allowSoftware && /swiftshader|llvmpipe|softpipe|software|basic render/i.test(name)) {
      failed = true;
      gl.getExtension('WEBGL_lose_context')?.loseContext();
      return;
    }
    loading = true;
    try {
      const candidate = await createScene(canvas, gl, signal, host.clientWidth || 0);
      if (!candidate) { gl.getExtension('WEBGL_lose_context')?.loseContext(); return; }
      structure = candidate;
      const nodes = name => candidate.model.getObjectByName(name);
      candidate.eyes = ['Left', 'Right'].map(side => ({
        eye: nodes('Eye' + side), sclera: nodes('Sclera' + side), gaze: nodes('Gaze' + side), socket: nodes('Socket' + side),
        lashes: Array.from({length: 5}, (_, index) => nodes('Lash' + side + index))
      }));
      candidate.brows = ['Left', 'Right'].map(side => nodes('Brow' + side));
      candidate.mouth = nodes('Mouth');
      host.append(canvas);
      wake();
    } catch {
      failed = true;
      if (structure) destroyGraphics();
      else gl.getExtension('WEBGL_lose_context')?.loseContext();
    } finally {
      loading = false;
    }
  }

  function wake() {
    if (!ready()) { stop(); return; }
    movedUntil = performance.now() + 550;
    if (!Number.isFinite(blinkAt)) blinkAt = movedUntil + 3300 + Math.random() * 3700;
    clearTimeout(delay);
    delay = 0;
    if (structure) schedule();
    else void start();
  }

  function visibility() {
    if (!ready()) {
      stop();
      delete host.dataset.crystal;
    } else {
      wake();
    }
  }
  function destroy() {
    if (signal.aborted) return;
    lifetime.abort();
    observer?.disconnect();
    destroyGraphics();
  }

  canvas.addEventListener('webglcontextlost', event => {
    event.preventDefault();
    if (!structure) return;
    failed = true;
    destroyGraphics();
  }, {signal});
  interactionTarget?.addEventListener('pointermove', event => {
    if (!structure || ['sleep', 'rest', 'tired'].includes(read().state)) return;
    const rect = host.getBoundingClientRect();
    pointerX = clamp((event.clientX - rect.left) / rect.width * 0.25 + 0.375) * 2 - 1;
    pointerY = 1 - clamp((event.clientY - rect.top) / rect.height * 0.25 + 0.375) * 2;
    wake();
  }, {signal, passive: true});
  interactionTarget?.addEventListener('pointerleave', () => {
    pointerX = pointerY = 0;
    wake();
  }, {signal});
  document.addEventListener('visibilitychange', visibility, {signal});
  motion.addEventListener('change', visibility, {signal});
  window.addEventListener('pagehide', event => {
    if (event.persisted) stop();
    else destroy();
  }, {signal});
  window.addEventListener('pageshow', visibility, {signal});
  const observer = window.IntersectionObserver ? new IntersectionObserver(([entry]) => {
    visible = entry.isIntersecting;
    visibility();
  }) : null;
  if (observer) observer.observe(host);
  else visibility();
  return {wake, destroy};
}
