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
  portrait:   [0.95, 0, 0.3, 0, 0, 0.05],   // retrato fijo (imagen de respaldo): feliz y saludando
  alert:      [0, 0.70, 0.62, 0.40, 0, -0.04],
  offline:    [0.10, 0.10, 0, 0, 0.42, -0.10],
  // ADI 7.0: atenta (mira al cursor con interés), aviso (saluda con una mano) y advertencia (seria, sin alarma).
  attentive:  [0.72, 0, 0.34, 0.18, 0, 0.04],
  notification: [0.7, 0, 0.72, 0, 0, 0.12],
  warning:    [0, 0.58, 0.5, 0.45, 0, -0.06]
};
// Estados oficiales de ADI 7.0 → postura del modelo.
export const STATES = {IDLE: 'idle', GREETING: 'greeting', ATTENTIVE: 'attentive', THINKING: 'consulting', SPEAKING: 'speaking',
  HAPPY: 'happy', SUCCESS: 'success', NOTIFICATION: 'notification', WARNING: 'warning', ERROR: 'error', RESTING: 'rest',
  SLEEPING: 'sleep', WAKING_UP: 'waking', OFFLINE: 'offline', SURPRISED: 'surprise', LISTENING: 'listening', WORKING: 'working'};
// Calidad: [lado máximo del lienzo en px, densidad máxima de píxeles, cuadros por segundo en actividad].
const QUALITY = {high: [384, 2, 60], medium: [256, 1.5, 45], low: [160, 1, 30]};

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

// ── ADI Assistant Premium 6.0 · robot femenina según la imagen de referencia aprobada (22/12/2026): casco blanco perlado,
// pantalla oscura con ojos digitales rosados, lazo y audífonos rosados con micrófono, cuerpo compacto con corazón «ADI»,
// brazos pequeños con bandas rosadas y anillo luminoso. Geometría propia (sin fotografías ni personajes de terceros).
const PINK = 0xff3d9e, PINK_SOFT = 0xff8cc6, PEARL = 0xf6f0f7, INK = 0x15101c;

function canvasTexture(T, width, height) {
  const canvas = document.createElement('canvas');
  canvas.width = width; canvas.height = height;
  const texture = new T.CanvasTexture(canvas);
  texture.colorSpace = T.SRGBColorSpace;
  return {canvas, ctx: canvas.getContext('2d'), texture};
}

function heartShape(T, size) {
  const s = new T.Shape(), k = size;
  s.moveTo(0, -0.9 * k);
  s.bezierCurveTo(-0.15 * k, -0.62 * k, -1.0 * k, -0.25 * k, -1.0 * k, 0.28 * k);
  s.bezierCurveTo(-1.0 * k, 0.78 * k, -0.42 * k, 0.98 * k, 0, 0.55 * k);
  s.bezierCurveTo(0.42 * k, 0.98 * k, 1.0 * k, 0.78 * k, 1.0 * k, 0.28 * k);
  s.bezierCurveTo(1.0 * k, -0.25 * k, 0.15 * k, -0.62 * k, 0, -0.9 * k);
  return s;
}

function label(T, text, width, height, {color = '#ffffff', font = 'bold 74px Inter, Segoe UI, Arial, sans-serif', glow = '#ff3d9e'} = {}) {
  const art = canvasTexture(T, width, height), c = art.ctx;
  c.font = font; c.textAlign = 'center'; c.textBaseline = 'middle';
  c.shadowColor = glow; c.shadowBlur = 14; c.fillStyle = color;
  c.fillText(text, width / 2, height / 2 + 4);
  art.texture.needsUpdate = true;
  return art;
}

function robot(T) {
  const model = new T.Group();
  model.name = 'ADI Robot';
  const pearl = new T.MeshPhysicalMaterial({color: PEARL, roughness: 0.3, metalness: 0, clearcoat: 1, clearcoatRoughness: 0.18,
    sheen: 0.55, sheenColor: new T.Color(0xffc4e4), sheenRoughness: 0.5});
  const pink = new T.MeshPhysicalMaterial({color: PINK, roughness: 0.32, clearcoat: 0.8, clearcoatRoughness: 0.2,
    emissive: new T.Color(0xff2d95), emissiveIntensity: 0.18});
  const ink = new T.MeshPhysicalMaterial({color: INK, roughness: 0.12, metalness: 0.1, clearcoat: 1, clearcoatRoughness: 0.04});
  const graphite = new T.MeshStandardMaterial({color: 0x2b2533, roughness: 0.45, metalness: 0.35});
  const neon = new T.MeshBasicMaterial({color: PINK_SOFT, toneMapped: false});
  const add = (parent, geometry, material, position = [0, 0, 0], rotation = [0, 0, 0], scale = [1, 1, 1]) => {
    const mesh = new T.Mesh(geometry, material);
    mesh.position.set(...position); mesh.rotation.set(...rotation); mesh.scale.set(...scale);
    parent.add(mesh);
    return mesh;
  };

  // Base flotante: anillo luminoso y halo.
  const base = new T.Group(); base.position.y = -1.42; model.add(base);
  add(base, new T.TorusGeometry(0.66, 0.035, 12, 72), neon, [0, 0, 0], [Math.PI / 2, 0, 0]);
  add(base, new T.TorusGeometry(0.46, 0.018, 10, 64), neon, [0, 0, 0], [Math.PI / 2, 0, 0]);
  const halo = add(base, new T.CircleGeometry(0.72, 48), new T.MeshBasicMaterial({color: PINK, transparent: true, opacity: 0.18, toneMapped: false, depthWrite: false}), [0, 0.002, 0], [-Math.PI / 2, 0, 0]);

  // Cuerpo compacto (perfil torneado) con cintura rosada.
  const body = new T.Group(); body.position.y = -0.62; model.add(body);
  const profile = [[0, -0.5], [0.3, -0.47], [0.43, -0.32], [0.47, -0.08], [0.43, 0.18], [0.33, 0.36], [0.2, 0.45], [0, 0.47]].map(([x, y]) => new T.Vector2(x, y));
  add(body, new T.LatheGeometry(profile, 48), pearl);
  add(body, new T.TorusGeometry(0.455, 0.03, 10, 56), pink, [0, -0.2, 0], [Math.PI / 2, 0, 0]);
  // Corazón «ADI» en el pecho.
  const heart = new T.Group(); heart.position.set(0, 0.03, 0.43); body.add(heart);
  add(heart, new T.ExtrudeGeometry(heartShape(T, 0.2), {depth: 0.06, bevelEnabled: true, bevelSize: 0.022, bevelThickness: 0.022, bevelSegments: 4, curveSegments: 24}), pink, [0, 0, -0.04]);
  const adiText = label(T, 'ADI', 256, 128, {font: '900 100px Inter, Segoe UI, Arial, sans-serif'});
  add(heart, new T.PlaneGeometry(0.34, 0.17), new T.MeshBasicMaterial({map: adiText.texture, transparent: true, toneMapped: false, depthWrite: false}), [0, 0.01, 0.05]);

  // Brazos pequeños con banda rosada; pivotan desde el hombro.
  const arm = side => {
    const pivot = new T.Group(); pivot.position.set(0.41 * side, -0.33, 0.04); model.add(pivot);
    const limb = add(pivot, new T.CapsuleGeometry(0.09, 0.24, 6, 16), pearl, [0.1 * side, -0.17, 0], [0, 0, 0.5 * side]);
    add(limb, new T.TorusGeometry(0.088, 0.026, 8, 28), pink, [0, -0.02, 0], [Math.PI / 2, 0, 0]);
    add(limb, new T.SphereGeometry(0.105, 20, 14), pearl, [0, -0.22, 0]);
    return pivot;
  };
  const armLeft = arm(-1), armRight = arm(1);

  // Cuello rosado y cabeza con casco.
  add(model, new T.CylinderGeometry(0.16, 0.2, 0.1, 28), pink, [0, -0.1, 0]);
  const head = new T.Group(); head.position.y = 0.42; model.add(head);
  add(head, new T.SphereGeometry(0.8, 48, 36), pearl, [0, 0, 0], [0, 0, 0], [1.08, 0.86, 0.92]);
  add(head, new T.CapsuleGeometry(0.06, 0.2, 6, 16), pink, [0, 0.66, 0.24], [0, 0, Math.PI / 2], [1, 1, 0.6]); // franja de la frente
  // Pantalla oscura brillante y cara digital.
  add(head, new T.SphereGeometry(0.62, 48, 32), ink, [0, -0.04, 0.3], [0, 0, 0], [1.08, 0.76, 0.86]);
  const face = canvasTexture(T, 320, 200);
  const faceMesh = add(head, new T.PlaneGeometry(0.98, 0.61), new T.MeshBasicMaterial({map: face.texture, transparent: true, toneMapped: false, depthWrite: false}), [0, -0.04, 0.85]);
  faceMesh.renderOrder = 2;
  // Audífonos: diadema gris y auriculares rosados con aro blanco; micrófono en el lado izquierdo.
  add(head, new T.TorusGeometry(0.9, 0.045, 12, 60, Math.PI), graphite, [0, 0, -0.02], [0, 0, 0], [1, 0.86, 1]);
  for (const side of [-1, 1]) {
    const cup = add(head, new T.CylinderGeometry(0.23, 0.23, 0.17, 36), pink, [0.88 * side, -0.02, 0], [0, 0, Math.PI / 2]);
    add(cup, new T.TorusGeometry(0.2, 0.035, 10, 40), pearl, [0, 0.09 * side, 0], [Math.PI / 2, 0, 0]);
  }
  const micCurve = new T.CatmullRomCurve3([[-0.95, -0.12, 0.1], [-0.9, -0.42, 0.38], [-0.62, -0.58, 0.62], [-0.36, -0.55, 0.72]].map(p => new T.Vector3(...p)));
  add(head, new T.TubeGeometry(micCurve, 24, 0.022, 8, false), graphite);
  add(head, new T.SphereGeometry(0.05, 16, 12), graphite, [-0.36, -0.55, 0.72]);
  // Lazo rosado sobre la cabeza.
  const bow = new T.Group(); bow.position.set(-0.18, 0.72, 0.12); bow.rotation.set(0.25, 0, 0.22); head.add(bow);
  for (const side of [-1, 1]) add(bow, new T.SphereGeometry(0.2, 24, 18), pink, [0.2 * side, 0.02, 0], [0, 0, 0.5 * side], [1.25, 0.72, 0.5]);
  add(bow, new T.SphereGeometry(0.085, 18, 14), pink, [0, 0, 0.03]);

  // Accesorios de estado (como en la referencia): ondas al escuchar, nube con engranaje al pensar, portátil al procesar, Zzz y almohada al dormir.
  const props = {};
  const waves = new T.Group(); waves.position.set(1.32, 0.42, 0.1); model.add(waves); props.waves = waves;
  for (let i = 0; i < 5; i++) add(waves, new T.BoxGeometry(0.035, 0.3, 0.035), neon, [(i - 2) * 0.07, 0, 0]);
  const thought = new T.Group(); thought.position.set(0.92, 1.18, 0.2); model.add(thought); props.thought = thought;
  const cloud = new T.MeshPhysicalMaterial({color: 0xffffff, roughness: 0.5, clearcoat: 0.4});
  add(thought, new T.SphereGeometry(0.05, 12, 10), cloud, [-0.38, -0.36, 0]);
  add(thought, new T.SphereGeometry(0.08, 14, 10), cloud, [-0.25, -0.22, 0]);
  for (const [x, y, r] of [[0, 0, 0.2], [0.16, 0.05, 0.16], [-0.15, 0.04, 0.15], [0.05, 0.14, 0.15]]) add(thought, new T.SphereGeometry(r, 20, 14), cloud, [x, y, -0.05]);
  // Engranaje 3D rosado dentro de la nube (gira mientras piensa).
  const gear = new T.Group(); gear.position.set(0, 0.04, 0.22); thought.add(gear); props.gear = gear;
  add(gear, new T.TorusGeometry(0.075, 0.03, 10, 28), pink);
  for (let i = 0; i < 8; i++) { const a = i * Math.PI / 4; add(gear, new T.BoxGeometry(0.045, 0.05, 0.04), pink, [Math.cos(a) * 0.11, Math.sin(a) * 0.11, 0], [0, 0, a]); }
  const laptop = new T.Group(); laptop.position.set(0, -0.98, 0.72); model.add(laptop); props.laptop = laptop;
  const shellPink = new T.MeshStandardMaterial({color: 0xff3d9e, roughness: 0.55, metalness: 0.05, emissive: new T.Color(0xc2186b), emissiveIntensity: 0.2});
  add(laptop, new T.BoxGeometry(0.7, 0.035, 0.42), shellPink);
  const screen = add(laptop, new T.BoxGeometry(0.66, 0.36, 0.03), shellPink, [0, 0.17, -0.16], [-0.22, 0, 0]);
  const laptopLogo = label(T, 'ADI', 256, 128);
  add(screen, new T.PlaneGeometry(0.26, 0.13), new T.MeshBasicMaterial({map: laptopLogo.texture, transparent: true, toneMapped: false, depthWrite: false}), [0, 0, 0.017]);
  const sleepy = label(T, 'z Z Z', 256, 128, {color: '#ff8cc6', font: '900 84px Inter, Segoe UI, Arial, sans-serif'});
  props.zzz = add(model, new T.PlaneGeometry(0.86, 0.43), new T.MeshBasicMaterial({map: sleepy.texture, transparent: true, toneMapped: false, depthWrite: false}), [0.95, 1.15, 0.3], [0, 0, 0.18]);
  props.pillow = add(model, new T.SphereGeometry(0.5, 32, 20), new T.MeshPhysicalMaterial({color: 0xff4fa8, roughness: 0.6, sheen: 1, sheenColor: new T.Color(0xffb3d9)}), [0.62, -1.02, -0.32], [0, 0, 0.2], [1.35, 0.42, 0.85]);
  for (const [name, prop] of Object.entries(props)) if (name !== "gear") prop.visible = false;   // el engranaje vive dentro de la nube

  model.scale.setScalar(0.88);
  return {model, head, body, heart, bow, armLeft, armRight, base, halo, face, props};
}

// Cara digital: ojos rosados luminosos dibujados en la pantalla según la expresión (abiertos, felices, cerrados, guiño, preocupados, error).
function paintFace(face, {open, happy, worried, error, gazeX, gazeY, winkLeft, winkRight, mouth, smile, focus}) {
  const {canvas, ctx: c, texture} = face, W = canvas.width, H = canvas.height;
  c.clearRect(0, 0, W, H);
  c.lineCap = 'round'; c.lineJoin = 'round';
  c.shadowColor = '#ff3d9e'; c.shadowBlur = 16;
  const color = error ? '#ff5c7a' : '#ff6fb8';
  c.strokeStyle = color; c.fillStyle = color;
  const ex = 80, ey = H * 0.44 + gazeY * -10 - focus * 8, dx = gazeX * 12;
  for (const side of [-1, 1]) {
    const x = W / 2 + side * ex + dx, wink = side < 0 ? winkLeft : winkRight;
    const openness = Math.max(0, open * (1 - wink));
    c.lineWidth = 15;
    if (error) {                                                  // ojos «> <»
      c.beginPath(); c.moveTo(x - 22 * side, ey - 22); c.lineTo(x + 16 * side, ey); c.lineTo(x - 22 * side, ey + 22); c.stroke();
    } else if (happy > 0.55 || wink > 0.55) {                    // ojos felices «^ ^»
      c.beginPath(); c.arc(x, ey + 16, 34, Math.PI * 1.12, Math.PI * 1.88); c.stroke();
    } else if (openness < 0.18) {                                // ojos cerrados (descanso y sueño) «‿ ‿»
      c.beginPath(); c.arc(x, ey - 18, 34, Math.PI * 0.15, Math.PI * 0.85); c.stroke();
    } else {                                                      // ojos abiertos con brillo
      c.beginPath(); c.ellipse(x, ey, 28, 38 * openness, 0, 0, Math.PI * 2); c.fill();
      c.shadowBlur = 0; c.fillStyle = '#fff4fa';
      c.beginPath(); c.arc(x - 9 + dx * 0.2, ey - 13 * openness, 8.5 * Math.min(1, openness + 0.2), 0, Math.PI * 2); c.fill();
      c.fillStyle = color; c.shadowBlur = 16;
      if (worried > 0.35) {                                       // cejas preocupadas
        c.lineWidth = 7; c.beginPath(); c.moveTo(x - 20, ey - 44 + side * 8); c.lineTo(x + 20, ey - 44 - side * 8); c.stroke();
      }
    }
  }
  // Mejillas
  c.shadowBlur = 0; c.fillStyle = 'rgba(255,111,184,.35)';
  for (const side of [-1, 1]) { c.beginPath(); c.ellipse(W / 2 + side * 112, ey + 34, 17, 8, 0, 0, Math.PI * 2); c.fill(); }
  // Boca pequeña: sonrisa en calma; se abre con la voz real al hablar.
  c.shadowBlur = 12; c.strokeStyle = color; c.fillStyle = color; c.lineWidth = 7;
  const my = ey + 52;
  if (mouth > 0.08) { c.beginPath(); c.ellipse(W / 2, my, 12 + mouth * 6, 4 + mouth * 13, 0, 0, Math.PI * 2); c.fill(); }
  else if (worried > 0.35 || error) { c.beginPath(); c.arc(W / 2, my + 12, 14, Math.PI * 1.2, Math.PI * 1.8); c.stroke(); }
  else if (smile > 0.3) { c.beginPath(); c.arc(W / 2, my - 8, 13, Math.PI * 0.2, Math.PI * 0.8); c.stroke(); }
  texture.needsUpdate = true;
}

function release(tree) {
  tree.traverse(node => {
    node.geometry?.dispose();
    node.material?.dispose();
  });
}

async function createScene(canvas, gl, signal, width = 0, quality = 'auto') {
  const T = await import('./engine.js?v=6.0');
  if (signal.aborted) return null;
  const renderer = new T.WebGLRenderer({canvas, context: gl, alpha: true, antialias: true});
  const scene = new T.Scene();
  let environment, studio, pmrem;
  try {
    // v1.25.8: resolución según el tamaño real del avatar (nítido en la bienvenida); tope 384 px, y 160 px en equipos modestos.
    // ADI 7.0: la calidad elegida fija el tope del lienzo y de la densidad de píxeles («auto» conserva el criterio anterior).
    const [cap, dpr] = QUALITY[quality] || [lightDevice ? 160 : 384, 2];
    const side = Math.min(cap, Math.max(Math.min(cap, lightDevice ? 136 : 216), Math.round(width * Math.min(devicePixelRatio || 1, dpr))));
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
    if (signal.aborted) throw new Error('ADI detached');
    const camera = new T.PerspectiveCamera(36, 1, 0.1, 30);
    camera.position.set(0, 0.02, 5.02);
    const haze = glow(T), dream = dreamscape(T);
    const parts = robot(T), model = parts.model;
    scene.add(model, haze, dream);
    return {renderer, scene, camera, model, haze, dream, parts, key,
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

export function mount(host, read, {allowSoftware = false, interactionTarget = host.closest('.ax'), follow = 'local'} = {}) {
  const lifetime = new AbortController(), {signal} = lifetime;
  // Lienzo nuevo en cada arranque: tras perder el contexto WebGL el anterior ya no sirve.
  const makeCanvas = () => {
    const node = document.createElement('canvas');
    node.className = 'adi-crystal-canvas';
    node.setAttribute('aria-hidden', 'true');
    node.addEventListener('webglcontextlost', event => {
      event.preventDefault();
      if (!structure || node !== canvas) return;
      destroyGraphics();
      // Recuperación: hasta dos reintentos espaciados; después queda la imagen fija.
      if (++losses <= 2) retry = setTimeout(() => { retry = 0; void start(); }, 1500 * losses);
      else failed = true;
    }, {signal});
    return node;
  };
  let canvas = makeCanvas(), losses = 0, retry = 0;
  let structure, frame = 0, delay = 0, visible = true, loading = false, failed = false;
  // Medición real: cuadros dibujados en el último segundo y coste medio del dibujo.
  const meter = {fps: 0, frames: 0, since: 0, cost: 0, total: 0};
  let bowAngle = 0.22, bowSpeed = 0, lastHeadZ = 0, lastY = 0;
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
    const {renderer, scene, camera, model, haze, dream, parts} = structure;
    const {state, voice, dreaming = false, winks = true, fps = 60, light = 1, movements = true} = read(now);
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
    model.scale.setScalar(0.88 * breath);

    model.rotation.set(gazeY * -0.04, gazeX * 0.22, tilt * 0.5);
    // Flotación suave sobre el anillo (más baja y lenta en descanso).
    const float = subdued ? -0.05 : movements ? Math.sin(now / 900) * 0.035 : 0;
    model.position.y += (float - model.position.y) * easing;
    parts.base.position.y = -1.42 - model.position.y / 0.88;
    parts.halo.material.opacity = 0.12 + (subdued ? 0 : 0.06 + Math.sin(now / 700) * 0.04);
    parts.head.rotation.set(gazeY * -0.06 + (state === 'consulting' ? -0.1 : 0), gazeX * 0.1, tilt * 0.6 + (state === 'consulting' ? 0.12 : 0));
    // Cara digital: se redibuja solo cuando cambia la expresión (evita subir la textura en cada cuadro).
    const winkL = winkSide === 0 ? wink : 0, winkR = winkSide === 1 ? wink : 0;
    const look = {open: 1 - closeBoth, happy: Math.max(0, smile - 0.55) * 2.2 * (1 - mouthOpen), worried: concern, error: state === 'error',
      gazeX: subdued ? 0 : gazeX, gazeY: subdued ? 0 : gazeY, winkLeft: winkL, winkRight: winkR, mouth: state === 'speaking' ? mouthOpen : state === 'surprise' || state === 'excited' ? mouthOpen : 0,
      smile, focus: state === 'consulting' ? 1 : 0};
    const key = Object.values(look).map(v => typeof v === 'number' ? Math.round(v * 20) : v).join('|');
    if (key !== structure.faceKey) { structure.faceKey = key; paintFace(parts.face, look); }
    // Brazos [elevación izq., elevación der., adelante izq., adelante der.] (positivo = hacia fuera / hacia delante):
    // saludo, mano en la barbilla al pensar, manos juntas al escuchar y «teclear» al procesar.
    const wave = state === 'greeting' || state === 'excited' || state === 'notification' ? Math.sin(now / 150) * 0.35 : 0;
    const typing = state === 'working' ? Math.sin(now / 90) * 0.12 : 0;
    const arms = {
      greeting: [0.3, 1.75 + wave, 0, 0.35], portrait: [0.3, 1.85, 0, 0.35], excited: [1.7 + wave, 1.7 - wave, 0, 0], happy: [0.38, 0.38, 0, 0], success: [0.2, 1.8, 0, 0.3],
      listening: [-0.45, -0.45, 1.1, 1.1], consulting: [-0.55, 0.22, 1.9, 0], working: [-0.25, -0.25, 0.85 + typing, 0.85 - typing],
      speaking: [0.3, 0.5, 0, 0.25], concern: [0.55, 0.55, 0.3, 0.3], error: [0.6, 0.6, 0.35, 0.35], alert: [0.55, 0.55, 0.3, 0.3],
      attentive: [0.28, 0.28, 0.18, 0.18], notification: [0.3, 1.6 + wave, 0, 0.3], warning: [0.5, 0.5, 0.28, 0.28], surprise: [0.9, 0.9, 0.2, 0.2],
      offline: [0.05, 0.05, 0, 0]
    }[state] || (subdued ? [0.06, 0.06, 0, 0] : movements ? [0.2 + Math.sin(now / 1700) * 0.05, 0.2 - Math.sin(now / 1900) * 0.05, 0, 0] : [0.2, 0.2, 0, 0]);
    const {armLeft, armRight} = parts;
    armLeft.rotation.z += (-arms[0] - armLeft.rotation.z) * easing;
    armRight.rotation.z += (arms[1] - armRight.rotation.z) * easing;
    armLeft.rotation.x += (-arms[2] - armLeft.rotation.x) * easing;
    armRight.rotation.x += (-arms[3] - armRight.rotation.x) * easing;
    // Accesorios de estado.
    const {waves, thought, gear, laptop, zzz, pillow} = parts.props;
    waves.visible = state === 'listening';
    if (waves.visible) waves.children.forEach((bar, i) => { bar.scale.y = 0.35 + Math.abs(Math.sin(now / 160 + i * 0.9)) * 0.9; });
    thought.visible = state === 'consulting';
    if (thought.visible) { gear.rotation.z = -now / 600; thought.position.y = 1.18 + Math.sin(now / 500) * 0.03; }
    laptop.visible = state === 'working';
    zzz.visible = sleeping;
    if (zzz.visible) { zzz.position.y = 1.12 + Math.sin(now / 900) * 0.05; zzz.material.opacity = 0.65 + Math.sin(now / 700) * 0.3; }
    pillow.visible = sleeping;
    // Lazo con movimiento secundario: un resorte amortiguado sigue los giros de la cabeza y la flotación.
    const headZ = parts.head.rotation.z, rise = model.position.y, step = elapsed / 16.7;
    const bowTarget = 0.22 + (subdued || !movements ? 0 : Math.sin(now / 1300) * 0.04) - (headZ - lastHeadZ) * 9 - (rise - lastY) * 6;
    lastHeadZ = headZ; lastY = rise;
    bowSpeed += ((bowTarget - bowAngle) * 0.12 - bowSpeed * 0.22) * step;
    bowAngle += bowSpeed * step;
    parts.bow.rotation.z = Math.max(-0.2, Math.min(0.65, bowAngle));
    // Latido del corazón: doble pulso suave (más lento en descanso, apenas visible al dormir).
    const period = sleeping ? 1900 : subdued ? 1400 : 1050, phase = (now % period) / period;
    const beat = phase < 0.14 ? Math.sin(Math.PI * phase / 0.14) : phase > 0.2 && phase < 0.32 ? Math.sin(Math.PI * (phase - 0.2) / 0.12) * 0.55 : 0;
    parts.heart.scale.setScalar(1 + beat * (sleeping ? 0.025 : 0.07));
    // Pulso luminoso según la actividad (piensa, trabaja, habla) y luz reducida en descanso.
    const busy = state === 'consulting' || state === 'working' || state === 'speaking';
    haze.material.uniforms.intensity.value = (0.58 - eyelids * 0.25 + (busy ? Math.sin(now / 380) * 0.07 : 0) + (state === 'excited' ? 0.08 : 0)) * light;
    structure.key.intensity = 1.95 * light;
    dream.visible = eyelids > 0.55 && sleeping && dreaming;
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
    const after = performance.now();
    meter.frames++; meter.total++; meter.cost += (after - before - meter.cost) * 0.1;
    if (after - meter.since >= 1000) { meter.fps = Math.round(meter.frames * 1000 / (after - meter.since || 1)); meter.frames = 0; meter.since = after; }
    const costly = after - before > 25 || (active && interval > 75 && interval < 150);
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
    // Tope de cuadros según la calidad (60, 45 o 30 por segundo); en reposo bastan menos.
    const floor = fps >= 58 ? 0 : Math.round(1000 / fps) - 2;
    const lively = ['excited', 'greeting', 'consulting', 'notification', 'success', 'waking', 'surprise', 'attentive', 'working'].includes(state);
    if (active || blink > 0 || winking || busy || lively) schedule(Math.max(floor, lightDevice ? 28 : 0));
    else if (sleeping) schedule(dreaming ? 66 : 100);    // menos cuadros dormida (10–15 por segundo)
    else if (subdued) schedule(80);
    else schedule(Math.max(20, floor, Math.min(50, blinkAt - now, (winkAt || Infinity) - now)));   // ~20 cuadros/s para la respiración
  }

  async function start() {
    if (!ready() || loading || failed) return;
    if (structure) { schedule(); return; }
    if (canvas.dataset.used) canvas = makeCanvas();
    canvas.dataset.used = '1';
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
      const candidate = await createScene(canvas, gl, signal, host.clientWidth || 0, read(performance.now()).quality);
      if (!candidate) { gl.getExtension('WEBGL_lose_context')?.loseContext(); return; }
      structure = candidate;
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
    clearTimeout(retry);
    observer?.disconnect();
    destroyGraphics();
  }

  interactionTarget?.addEventListener('pointermove', event => {
    if (!structure || ['sleep', 'rest', 'tired'].includes(read().state)) return;
    const rect = host.getBoundingClientRect();
    pointerX = clamp((event.clientX - rect.left) / rect.width * 0.25 + 0.375) * 2 - 1;
    pointerY = 1 - clamp((event.clientY - rect.top) / rect.height * 0.25 + 0.375) * 2;
    wake();
  }, {signal, passive: true});
  // ADI 7.0: en el botón flotante los ojos y la cabeza siguen el cursor en toda la ventana (con amortiguación).
  if (follow === 'global') window.addEventListener('pointermove', event => {
    if (!structure || event.pointerType === 'touch') return;
    const look = read();
    if (look.follow === false || ['sleep', 'rest', 'tired', 'offline'].includes(look.state)) { pointerX = pointerY = 0; return; }
    const rect = host.getBoundingClientRect(), reach = Math.max(320, Math.min(innerWidth, innerHeight) * 0.6);
    pointerX = Math.max(-1, Math.min(1, (event.clientX - rect.left - rect.width / 2) / reach));
    pointerY = Math.max(-1, Math.min(1, (rect.top + rect.height / 2 - event.clientY) / reach));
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
  function stats() {
    return {fps: structure ? meter.fps : 0, frames: meter.total, cost: Math.round(meter.cost * 100) / 100,
      side: structure ? canvas.width : 0, mode: structure ? '3d' : failed ? 'fallback' : 'loading', losses};
  }
  return {wake, destroy, stats};
}
