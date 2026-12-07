// Regenerate the GLB with Three.js 0.180.0 available on the Node module path.
import { writeFile } from 'node:fs/promises';
import * as THREE from 'three';
import { GLTFExporter } from 'three/addons/exporters/GLTFExporter.js';

globalThis.FileReader ??= class {
  readAsArrayBuffer(blob) {
    blob.arrayBuffer().then(result => {
      this.result = result;
      this.onloadend();
    });
  }
};

const model = new THREE.Group();
model.name = 'ADI Crystal';
const physical = options => new THREE.MeshPhysicalMaterial(options);

function sphere(parent, name, material, position, scale, resolution = 28, targets = {}) {
  const geometry = new THREE.SphereGeometry(1, resolution, Math.ceil(resolution * 0.65));
  geometry.scale(...scale);
  const base = geometry.attributes.position;
  geometry.morphAttributes.position = Object.values(targets).map(transform => {
    const delta = new Float32Array(base.count * 3);
    for (let i = 0; i < base.count; i++) {
      const x = base.getX(i), y = base.getY(i), z = base.getZ(i);
      const next = transform(x, y, z);
      delta.set([next[0] - x, next[1] - y, next[2] - z], i * 3);
    }
    return new THREE.BufferAttribute(delta, 3);
  });
  geometry.morphTargetsRelative = true;
  const mesh = new THREE.Mesh(geometry, material);
  mesh.name = name;
  mesh.position.set(...position);
  if (Object.keys(targets).length) {
    mesh.morphTargetDictionary = Object.fromEntries(Object.keys(targets).map((key, index) => [key, index]));
  }
  parent.add(mesh);
  return mesh;
}

const glass = physical({
  color: 0xe8dcff, roughness: 0.075, transmission: 0.98, thickness: 0.25, ior: 1.46,
  attenuationColor: new THREE.Color(0xc292ec), attenuationDistance: 1.4, clearcoat: 0.28, specularIntensity: 0.68
});
sphere(model, 'Shell', glass, [0, 0, 0], [1.05, 1.02, 0.91], 56);
const core = sphere(model, 'Core', physical({
  color: 0xffffff, vertexColors: true, roughness: 0.34, metalness: 0.10, clearcoat: 0.36,
  emissive: 0x443060, emissiveIntensity: 0.25
}), [0, 0.005, -0.04], [0.865, 0.815, 0.73], 48);
const corePosition = core.geometry.attributes.position;
const colors = new Float32Array(corePosition.count * 3);
const violet = new THREE.Color(0x734ebe);
const rose = new THREE.Color(0xef9adc);
const blush = new THREE.Color(0xf443b1);
for (let i = 0; i < corePosition.count; i++) {
  const x = corePosition.getX(i), y = corePosition.getY(i), z = corePosition.getZ(i);
  const shade = rose.clone().lerp(violet, THREE.MathUtils.smoothstep(y, -0.50, 0.66));
  if (z > 0) {
    const cheek = ((Math.abs(x) - 0.51) / 0.17) ** 2 + ((y + 0.31) / 0.09) ** 2;
    shade.lerp(blush, Math.exp(-cheek) * 0.86);
  }
  shade.toArray(colors, i * 3);
}
core.geometry.setAttribute('color', new THREE.BufferAttribute(colors, 3));

const sclera = physical({color: 0xf5ecff, roughness: 0.17, clearcoat: 1});
const iris = physical({color: 0xffffff, vertexColors: true, roughness: 0.21, metalness: 0.20, clearcoat: 0.85});
const pupil = physical({color: 0x050a30, roughness: 0.15, clearcoat: 0.86});
const glint = new THREE.MeshBasicMaterial({color: 0xffffff});
const liner = physical({color: 0x29224e, roughness: 0.30, clearcoat: 0.6});
const lashMaterial = physical({color: 0x140d33, roughness: 0.37, clearcoat: 0.36});

function lash(eye, name, points, thickness) {
  const curve = new THREE.QuadraticBezierCurve3(...points.map(point => new THREE.Vector3(...point)));
  const steps = 8, sides = 6;
  const geometry = new THREE.TubeGeometry(curve, steps, thickness, sides, false);
  const positions = geometry.attributes.position;
  for (let i = 0; i <= steps; i++) {
    const center = curve.getPointAt(i / steps);
    const taper = 0.08 + 0.92 * Math.pow(1 - i / steps, 0.65);
    for (let j = 0; j <= sides; j++) {
      const k = i * (sides + 1) + j;
      positions.setXYZ(k,
        center.x + (positions.getX(k) - center.x) * taper,
        center.y + (positions.getY(k) - center.y) * taper,
        center.z + (positions.getZ(k) - center.z) * taper);
    }
  }
  geometry.computeVertexNormals();
  const closed = new Float32Array(positions.count * 3);
  for (let i = 0; i < positions.count; i++) {
    const x = positions.getX(i), y = positions.getY(i);
    closed[i * 3 + 1] = x * x * 2.1 - 0.11 - y * 0.93;
  }
  geometry.morphAttributes.position = [new THREE.BufferAttribute(closed, 3)];
  geometry.morphTargetsRelative = true;
  const mesh = new THREE.Mesh(geometry, lashMaterial);
  mesh.name = name;
  mesh.morphTargetDictionary = {Blink: 0};
  eye.add(mesh);
}

for (const [side, sign] of [['Left', -1], ['Right', 1]]) {
  const eye = new THREE.Group();
  eye.name = 'Eye' + side;
  eye.position.set(sign * 0.34, 0.13, 0.76);
  model.add(eye);
  sphere(eye, 'Socket' + side, liner, [0, 0, -0.025], [0.303, 0.323, 0.16], 28, {
    Blink: (x, y, z) => [x, y * 0.12 + x * x * 2.1 - 0.11, z]
  });
  sphere(eye, 'Sclera' + side, sclera, [0, 0, 0], [0.274, 0.294, 0.167], 28, {
    Blink: (x, y, z) => [x, y * 0.09 + x * x * 0.76 - 0.03, z * 0.84]
  });
  const gaze = new THREE.Group();
  gaze.name = 'Gaze' + side;
  eye.add(gaze);
  const irisMesh = sphere(gaze, 'Iris' + side, iris, [0, 0, 0.149], [0.214, 0.232, 0.080], 40);
  const irisPosition = irisMesh.geometry.attributes.position;
  const irisColors = new Float32Array(irisPosition.count * 3);
  // v1.25.8: tono del iris configurable para comparar (IRIS_DARK, IRIS_LIGHT, IRIS_RIM); por defecto, el elegido.
  const navy = new THREE.Color(Number(process.env.IRIS_DARK || 0x0a1a5c)), azure = new THREE.Color(Number(process.env.IRIS_LIGHT || 0x2f74ec));
  for (let i = 0; i < irisPosition.count; i++) {
    const x = irisPosition.getX(i) / 0.214, y = irisPosition.getY(i) / 0.232;
    const angle = Math.atan2(y, x), streak = Math.sin(angle * 29 + Math.sin(angle * 17));
    // Más oscuro arriba y en el borde, más luminoso abajo (estilo de la imagen aprobada).
    const color = navy.clone().lerp(azure, THREE.MathUtils.clamp(0.36 + 0.16 * streak - y * 0.62, 0, 1));
    color.multiplyScalar(1 - Number(process.env.IRIS_RIM || 0.62) * THREE.MathUtils.smoothstep(Math.hypot(x, y), 0.80, 1));
    color.toArray(irisColors, i * 3);
  }
  irisMesh.geometry.setAttribute('color', new THREE.BufferAttribute(irisColors, 3));
  for (let i = 0; i < 5; i++) {
    const angle = 0.17 + i * 0.19;
    const x = sign * 0.29 * Math.cos(angle), y = 0.304 * Math.sin(angle);
    const flare = 0.10 - i * 0.009;
    lash(eye, 'Lash' + side + i, [
      [x, y, 0.090],
      [x + sign * flare * 0.62, y + 0.014, 0.111],
      [x + sign * flare, y + 0.061 + i * 0.009, 0.118]
    ], 0.012 - i * 0.0006);
  }
  const pupilScale = Number(process.env.PUPIL || 0.142);
  sphere(gaze, 'Pupil' + side, pupil, [0, 0, 0.198], [pupilScale, pupilScale * 1.1, 0.064]);  // pupila marcada, se ve el iris
  sphere(gaze, 'Catchlight' + side, glint, [0.066, 0.090, 0.248], [0.066, 0.052, 0.011], 14);
  sphere(gaze, 'Glint' + side, glint, [-0.085, -0.070, 0.245], [0.030, 0.024, 0.008], 10);
  sphere(model, 'Brow' + side, liner, [sign * 0.34, 0.51, 0.69], [0.14, 0.021, 0.030], 20, {
    Raise: (x, y, z) => [x, y + 0.055 + 0.10 * (1 - Math.abs(x / 0.13)), z],
    Furrow: (x, y, z) => [x, y + sign * x * 0.39 - 0.04, z]
  });
}

const mouth = sphere(model, 'Mouth', physical({color: 0xffffff, vertexColors: true, roughness: 0.42}), [0, -0.23, 0.86], [0.16, 0.018, 0.029], 32, {
  Smile: (x, y, z) => [x * 1.20, y * 2.8 + 3.5 * x * x - 0.029, z],
  Frown: (x, y, z) => [x, y - 1.65 * x * x + 0.019, z],
  Open: (x, y, z) => [x * 0.78, y * 4.45 - 0.046, z]
});

const mouthPosition = mouth.geometry.attributes.position;
const mouthColors = new Float32Array(mouthPosition.count * 3);
const mouthDark = new THREE.Color(0x130c2e), mouthRose = new THREE.Color(0xb74080);
for (let i = 0; i < mouthPosition.count; i++) {
  const x = mouthPosition.getX(i), y = mouthPosition.getY(i);
  const tint = (1 - THREE.MathUtils.smoothstep(y, -0.014, -0.003)) * (1 - Math.abs(x) / 0.16);
  mouthDark.clone().lerp(mouthRose, tint).toArray(mouthColors, i * 3);
}
mouth.geometry.setAttribute('color', new THREE.BufferAttribute(mouthColors, 3));

const asset = await new GLTFExporter().parseAsync(model, {binary: true});
await writeFile(process.argv[2] || 'local/static/adi-crystal/adi.glb', Buffer.from(asset));
