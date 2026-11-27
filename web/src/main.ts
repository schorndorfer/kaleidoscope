// Viewer: the generated glass on the south wall, with sunlight traced through it onto
// the floor, and the generated muqarnas niche on the north side.
// Renders with WebGPU, falling back to WebGL 2 where WebGPU is unavailable (add ?webgl
// to the URL to force the fallback). Custom shading is written in TSL, three's
// shader-node language, which compiles to WGSL for WebGPU and GLSL for WebGL.
import * as THREE from 'three/webgpu';
import { color, float, positionWorld, select, texture, uniform, vec2, vec3 } from 'three/tsl';
import { GLTFLoader } from 'three/addons/loaders/GLTFLoader.js';
import { OrbitControls } from 'three/addons/controls/OrbitControls.js';
import { SkyMesh } from 'three/addons/objects/SkyMesh.js';
import { formatDay, formatHour, SHIRAZ_LATITUDE, sunDirection } from './sun';
import './style.css';

interface Panel { x0: number; x1: number; y0: number; y1: number }
interface GlassAsset {
  id: string;
  kind: 'glass';
  path: string;
  params: { tiling: string; contact_angle: number; palette: string };
  panel: Panel;
}
interface MeshAsset {
  id: string;
  kind: 'mesh';
  path: string;
  faces: number;
  params: { tiers: number; segments: number };
}
interface Manifest {
  generator: string;
  version: string;
  built_at: string;
  assets: Array<GlassAsset | MeshAsset | { kind: string }>;
}

const WALL_Z = -6; // south wall; outside is -z (north = +z, as in the prototype)

const canvas = document.querySelector<HTMLCanvasElement>('#scene')!;
const status = document.querySelector<HTMLParagraphElement>('#status')!;
const picker = document.querySelector<HTMLSelectElement>('#glass')!;
const viewButtons = document.querySelectorAll<HTMLButtonElement>('#views button');
const timeInput = document.querySelector<HTMLInputElement>('#time')!;
const timeOut = document.querySelector<HTMLOutputElement>('#time-out')!;
const dayInput = document.querySelector<HTMLInputElement>('#day')!;
const dayOut = document.querySelector<HTMLOutputElement>('#day-out')!;
const playButton = document.querySelector<HTMLButtonElement>('#play')!;

const forceWebGL = new URLSearchParams(location.search).has('webgl');
const renderer = new THREE.WebGPURenderer({ canvas, antialias: true, forceWebGL });
renderer.setPixelRatio(Math.min(window.devicePixelRatio, 2));
renderer.outputColorSpace = THREE.SRGBColorSpace;
await renderer.init();
const backendName = 'isWebGPUBackend' in renderer.backend ? 'WebGPU' : 'WebGL 2';
canvas.dataset.backend = backendName;

// The sky is physically based and much brighter than 1.0, so tone-map the frame.
renderer.toneMapping = THREE.ACESFilmicToneMapping;
renderer.toneMappingExposure = 1.0;

const scene = new THREE.Scene();
const camera = new THREE.PerspectiveCamera(60, 1, 0.1, 100);
const controls = new OrbitControls(camera, canvas);
controls.enableDamping = true;

// Named viewpoints: where the camera stands and what it orbits around.
const VIEWS = {
  glass: { eye: new THREE.Vector3(1.5, 1.7, 4), target: new THREE.Vector3(0, 2.6, WALL_Z) },
  muqarnas: { eye: new THREE.Vector3(1.4, 1.6, 1.2), target: new THREE.Vector3(0, 3.6, 6.4) },
  'looking up': { eye: new THREE.Vector3(0.2, 1.5, 5.2), target: new THREE.Vector3(0, 5.6, 6.9) },
};
function setView(name: keyof typeof VIEWS): void {
  camera.position.copy(VIEWS[name].eye);
  controls.target.copy(VIEWS[name].target);
  controls.update();
  viewButtons.forEach((b) => b.setAttribute('aria-pressed', String(b.dataset.view === name)));
}

// Time of day and date drive the sun. URL overrides (?t=8.5&day=355) make views repeatable.
const query = new URLSearchParams(location.search);
const clock = {
  hour: Number(query.get('t') ?? 8.5),
  day: Number(query.get('day') ?? 355), // 21 Dec: low winter sun reaches deep into the hall
  playing: false,
};
const sunDir = new THREE.Vector3(); // unit vector pointing *toward* the sun

const glassTex = texture(new THREE.Texture());
const panel = uniform(new THREE.Vector4(-7.5, 7.5, 1, 6.5)); // x0, x1, y0, y1 in metres
const sun = uniform(sunDir);
const sunStrength = uniform(1); // 0 at night, fading in over the first few degrees of elevation
// Stand-in for light bounced around the room, until the lit-by-glass material handles it.
const ambient = uniform(0.4);
const base = uniform(new THREE.Color('#9a8266'));

// Each floor fragment looks toward the sun; if that ray passes through the window
// panel, it picks up the glass colour there. This is the prototype's through() idea.
// The texture is sampled unconditionally and masked afterwards: WGSL only allows
// filtered sampling in uniform control flow, so it can't sit inside an `if`.
const toWall = float(WALL_Z).sub(positionWorld.z).div(sun.z);
const q = positionWorld.add(sun.mul(toWall));
const uv = vec2(
  q.x.sub(panel.x).div(panel.y.sub(panel.x)),
  q.y.sub(panel.z).div(panel.w.sub(panel.z)),
);
const g = glassTex.sample(uv.clamp(0, 1));
const onPanel = sun.z
  .lessThan(-0.02)
  .and(uv.x.greaterThanEqual(0))
  .and(uv.x.lessThanEqual(1))
  .and(uv.y.greaterThanEqual(0))
  .and(uv.y.lessThanEqual(1));
const lit = select(onPanel, g.rgb.mul(g.a).mul(sun.y).mul(sunStrength).mul(4), vec3(0));
const floorMat = new THREE.MeshBasicNodeMaterial();
floorMat.colorNode = lit.add(ambient).mul(base);

const sky = new SkyMesh();
sky.scale.setScalar(1000);
sky.cloudCoverage.value = 0; // clear desert sky
sky.turbidity.value = 3;
scene.add(sky);

// Lights for ordinary (non-glass) materials such as the muqarnas.
const skyLight = new THREE.HemisphereLight('#bcd3ff', '#5a4632', 0.9);
scene.add(skyLight);
const sunLight = new THREE.DirectionalLight('#fff1d6', 2.0);
scene.add(sunLight);
// Muqarnas hoods face downward and are lit mostly by sunlight bouncing off the floor.
const bounce = new THREE.DirectionalLight('#f3d9b0', 1.1);
bounce.position.set(0, -1, -0.6);
scene.add(bounce);

const WARM = new THREE.Color('#ffb46b');
const WHITE = new THREE.Color('#fff4e0');
const NIGHT = new THREE.Color('#2a3c6e');
const DAY = new THREE.Color('#bcd3ff');

function updateSun(): void {
  sunDirection(clock.hour, clock.day, SHIRAZ_LATITUDE, sunDir);
  // Sun strength ramps from 0 at the horizon to 1 at 8° elevation; daylight (sky
  // brightness) also starts a little before sunrise, for twilight.
  const elev = Math.asin(sunDir.y) / (Math.PI / 180);
  const strength = THREE.MathUtils.smoothstep(elev, 0, 8);
  const daylight = THREE.MathUtils.smoothstep(elev, -6, 20);
  sunStrength.value = strength;
  ambient.value = 0.04 + 0.36 * daylight;
  sky.sunPosition.value.copy(sunDir);

  sunLight.position.copy(sunDir).multiplyScalar(20);
  sunLight.intensity = 2.4 * strength;
  sunLight.color.lerpColors(WARM, WHITE, THREE.MathUtils.smoothstep(elev, 5, 35));
  skyLight.intensity = 0.15 + 0.75 * daylight;
  skyLight.color.lerpColors(NIGHT, DAY, daylight);
  bounce.intensity = 1.1 * strength;
  // Glass glows when the sun is in front of the south wall, and stays faintly visible at night.
  glassMat.color.setScalar(0.25 + 1.6 * strength * THREE.MathUtils.clamp(-sunDir.z * 2.5, 0, 1));

  timeInput.value = String(clock.hour);
  timeOut.textContent = formatHour(clock.hour);
  dayOut.textContent = formatDay(clock.day);
}
controls.maxPolarAngle = Math.PI * 0.95; // keep the camera above the floor

const floor = new THREE.Mesh(new THREE.PlaneGeometry(20, 14), floorMat);
floor.rotation.x = -Math.PI / 2;
scene.add(floor);

const wall = new THREE.Mesh(
  new THREE.PlaneGeometry(20, 7),
  new THREE.MeshBasicNodeMaterial({ colorNode: color('#8a7560').mul(ambient) }),
);
wall.position.set(0, 3.5, WALL_Z);
scene.add(wall);

const glassMat = new THREE.MeshBasicMaterial({ transparent: true, alphaTest: 0.5 });
const glassPlane = new THREE.Mesh(new THREE.PlaneGeometry(1, 1), glassMat);
scene.add(glassPlane);

const loader = new THREE.TextureLoader();
let glassAssets: GlassAsset[] = [];

function showGlass(asset: GlassAsset): void {
  loader.load(`/assets/${asset.path}`, (tex) => {
    tex.colorSpace = THREE.SRGBColorSpace;
    tex.anisotropy = renderer.getMaxAnisotropy();
    glassMat.map?.dispose();
    glassMat.map = tex;
    glassMat.needsUpdate = true;
    glassTex.value = tex;
    const p = asset.panel;
    panel.value.set(p.x0, p.x1, p.y0, p.y1);
    glassPlane.scale.set(p.x1 - p.x0, p.y1 - p.y0, 1);
    glassPlane.position.set((p.x0 + p.x1) / 2, (p.y0 + p.y1) / 2, WALL_Z + 0.02);
  });
  const { tiling, contact_angle, palette } = asset.params;
  status.textContent = `${tiling} tiling · contact angle ${contact_angle}° · ${palette} · ${backendName}`;
}

// The niche is authored with its opening toward -z, so on the north side (z > 0)
// it faces the windows. Origin is the centre of the opening, on the floor.
function showMesh(asset: MeshAsset): void {
  new GLTFLoader().load(`/assets/${asset.path}`, (gltf) => {
    gltf.scene.traverse((o) => {
      if (o instanceof THREE.Mesh) {
        (o.material as THREE.MeshStandardMaterial).side = THREE.DoubleSide;
        (o.material as THREE.MeshStandardMaterial).roughness = 0.85;
      }
    });
    gltf.scene.position.set(0, 0, 5.8);
    scene.add(gltf.scene);
  });
}

viewButtons.forEach((b) =>
  b.addEventListener('click', () => setView(b.dataset.view as keyof typeof VIEWS)),
);

picker.addEventListener('change', () => {
  const a = glassAssets.find((g) => g.id === picker.value);
  if (a) showGlass(a);
});

function resize(): void {
  const { clientWidth: w, clientHeight: h } = canvas;
  renderer.setSize(w, h, false);
  camera.aspect = w / h;
  camera.updateProjectionMatrix();
}
timeInput.addEventListener('input', () => {
  clock.hour = Number(timeInput.value);
  updateSun();
});
dayInput.addEventListener('input', () => {
  clock.day = Number(dayInput.value);
  updateSun();
});
playButton.addEventListener('click', () => {
  clock.playing = !clock.playing;
  playButton.setAttribute('aria-pressed', String(clock.playing));
  playButton.textContent = clock.playing ? 'Pause' : 'Play the day';
});

new ResizeObserver(resize).observe(canvas);
setView('glass');
dayInput.value = String(clock.day);
updateSun();

const HOURS_PER_SECOND = 1 / 3; // daytime; nights pass eight times faster
const timer = new THREE.Timer();
renderer.setAnimationLoop((now) => {
  timer.update(now);
  if (clock.playing) {
    const rate = sunDir.y > -0.1 ? HOURS_PER_SECOND : HOURS_PER_SECOND * 8;
    clock.hour = (clock.hour + Math.min(timer.getDelta(), 0.1) * rate) % 24;
    updateSun();
  }
  controls.update();
  renderer.render(scene, camera);
});

async function loadManifest(): Promise<void> {
  try {
    const res = await fetch('/assets/manifest.json');
    if (!res.ok) throw new Error(String(res.status));
    const m = (await res.json()) as Manifest;
    glassAssets = m.assets.filter((a): a is GlassAsset => a.kind === 'glass');
    if (!glassAssets.length) throw new Error('no glass');
    picker.innerHTML = glassAssets.map((a) => `<option value="${a.id}">${a.id}</option>`).join('');
    picker.hidden = false;
    showGlass(glassAssets[0]);
    const niche = m.assets.find((a): a is MeshAsset => a.kind === 'mesh');
    if (niche) showMesh(niche);
  } catch {
    status.textContent = 'No glass assets yet. Run: uv run persian-light build-assets';
  }
}
loadManifest();
