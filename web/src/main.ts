// Viewer: the generated glass on the south wall, with sunlight traced through it onto
// every surface (see glassLight.ts), and the generated muqarnas niche on the north side.
// Renders with WebGPU, falling back to WebGL 2 where WebGPU is unavailable (add ?webgl
// to the URL to force the fallback). Custom shading is written in TSL, three's
// shader-node language, which compiles to WGSL for WebGPU and GLSL for WebGL.
import * as THREE from 'three/webgpu';
import { vertexColor } from 'three/tsl';
import { GLTFLoader } from 'three/addons/loaders/GLTFLoader.js';
import { SkyMesh } from 'three/addons/objects/SkyMesh.js';
import { GlassLight, type PanelRect, type WallPlane } from './glassLight';
import { LightShafts } from './shafts';
import { FrameStats } from './stats';
import { Walker, type Walkable } from './walker';
import { formatDay, formatHour, SHIRAZ_LATITUDE, sunDirection } from './sun';
import './style.css';

interface GlassAsset {
  id: string;
  kind: 'glass';
  path: string;
  params: { tiling: string; contact_angle: number; palette: string };
  panel: PanelRect;
  wall: WallPlane;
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
const shaftsInput = document.querySelector<HTMLInputElement>('#shafts')!;

const forceWebGL = new URLSearchParams(location.search).has('webgl');
// The frame-time overlay is on in the dev server, or with ?stats; ` toggles it.
const showStats = import.meta.env.DEV || new URLSearchParams(location.search).has('stats');
const renderer = new THREE.WebGPURenderer({
  canvas,
  antialias: true,
  forceWebGL,
  trackTimestamp: showStats, // GPU timing for the overlay
});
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
// Where you can stand: the hall floor inside the walls, plus the muqarnas niche (a half-disc
// of radius 2 m opening at z = 5.8), keeping about 0.4 m from every surface.
const WALKABLE: Walkable[] = [
  { kind: 'rect', x0: -9.6, x1: 9.6, z0: WALL_Z + 0.4, z1: 5.6 },
  { kind: 'disc', x: 0, z: 5.8, r: 1.6 },
];
const walker = new Walker(camera, canvas, WALKABLE);
const hint = document.querySelector<HTMLElement>('#hint')!;
walker.onFirstInput = () => hint.classList.add('gone');

// Named viewpoints: where you stand and what you look at.
const VIEWS = {
  glass: { eye: new THREE.Vector3(1.5, 1.7, 4), target: new THREE.Vector3(0, 2.6, WALL_Z) },
  muqarnas: { eye: new THREE.Vector3(1.4, 1.6, 1.2), target: new THREE.Vector3(0, 3.6, 6.4) },
  'looking up': { eye: new THREE.Vector3(0.2, 1.5, 5.2), target: new THREE.Vector3(0, 5.6, 6.9) },
};
function setView(name: keyof typeof VIEWS): void {
  walker.lookFrom(VIEWS[name].eye, VIEWS[name].target);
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

const glassLight = new GlassLight(1); // one glass panel on the south wall, for now

const sky = new SkyMesh();
sky.scale.setScalar(1000);
sky.cloudCoverage.value = 0; // clear desert sky
sky.turbidity.value = 3;
scene.add(sky);

function updateSun(): void {
  sunDirection(clock.hour, clock.day, SHIRAZ_LATITUDE, sunDir);
  // Sun strength ramps from 0 at the horizon to 1 at 8° elevation; daylight (sky
  // brightness) also starts a little before sunrise, for twilight.
  const elev = Math.asin(sunDir.y) / (Math.PI / 180);
  const strength = THREE.MathUtils.smoothstep(elev, 0, 8);
  const daylight = THREE.MathUtils.smoothstep(elev, -6, 20);
  glassLight.update(sunDir, strength, daylight);
  sky.sunPosition.value.copy(sunDir);

  timeInput.value = String(clock.hour);
  timeOut.textContent = formatHour(clock.hour);
  dayOut.textContent = formatDay(clock.day);
}

const floor = new THREE.Mesh(
  new THREE.PlaneGeometry(20, 14),
  glassLight.material(new THREE.Color('#9a8266')),
);
floor.rotation.x = -Math.PI / 2;
scene.add(floor);

const wall = new THREE.Mesh(new THREE.PlaneGeometry(20, 7), glassLight.material(new THREE.Color('#8a7560')));
wall.position.set(0, 3.5, WALL_Z);
scene.add(wall);

for (const pane of glassLight.panes) scene.add(pane.mesh);

const loader = new THREE.TextureLoader();
let glassAssets: GlassAsset[] = [];

function showGlass(asset: GlassAsset): void {
  loader.load(`/assets/${asset.path}`, (tex) => {
    tex.colorSpace = THREE.SRGBColorSpace;
    tex.anisotropy = renderer.getMaxAnisotropy();
    const pane = glassLight.panes[0];
    pane.glass.value.dispose();
    pane.set(tex, asset.panel, asset.wall);
    updateSun(); // the bounce light depends on the glass colour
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
        o.material = glassLight.material(vertexColor().rgb, THREE.DoubleSide);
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
const stats = new FrameStats(renderer, document.querySelector<HTMLElement>('#stats')!);
stats.visible = showStats;
addEventListener('keydown', (e) => {
  if (e.key === '`') stats.visible = !stats.visible;
});

// Shafts are on unless ?noshafts; switching them off skips the pass entirely.
const shafts = new LightShafts(renderer, scene, camera, glassLight);
shaftsInput.checked = !query.has('noshafts');

renderer.setAnimationLoop((now) => {
  stats.begin(now);
  timer.update(now);
  const dt = Math.min(timer.getDelta(), 0.1); // seconds; capped so a stalled tab doesn't jump
  if (clock.playing) {
    const rate = sunDir.y > -0.1 ? HOURS_PER_SECOND : HOURS_PER_SECOND * 8;
    clock.hour = (clock.hour + dt * rate) % 24;
    updateSun();
  }
  walker.update(dt);
  // No sun, no shafts: skip the pass at night.
  if (shaftsInput.checked && glassLight.strength.value > 0) shafts.render();
  else renderer.render(scene, camera);
  stats.end();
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
