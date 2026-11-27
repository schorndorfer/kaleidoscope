// Milestone 1.2 viewer: the generated glass on the south wall, with sunlight traced
// through it onto the floor, and the generated muqarnas niche on the north side.
// The full renderer (WebGPU, sun cycle, first-person movement, reusable lit-by-glass
// material) arrives in milestone 1.3.
import * as THREE from 'three';
import { GLTFLoader } from 'three/addons/loaders/GLTFLoader.js';
import { OrbitControls } from 'three/addons/controls/OrbitControls.js';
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

const renderer = new THREE.WebGLRenderer({ canvas, antialias: true });
renderer.setPixelRatio(Math.min(window.devicePixelRatio, 2));
renderer.outputColorSpace = THREE.SRGBColorSpace;

const scene = new THREE.Scene();
scene.background = new THREE.Color('#0b1736');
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

// Sun from the south-east, mid-morning. Unit vector pointing *toward* the sun.
const sunDir = new THREE.Vector3(0.55, 0.6, -0.58).normalize();

const uniforms = {
  glass: { value: null as THREE.Texture | null },
  panel: { value: new THREE.Vector4(-7.5, 7.5, 1, 6.5) }, // x0, x1, y0, y1 in metres
  sun: { value: sunDir },
  base: { value: new THREE.Color('#9a8266') },
};

// Each floor fragment looks toward the sun; if that ray passes through the window
// panel, it picks up the glass colour there. This is the prototype's through() idea.
const floorMat = new THREE.ShaderMaterial({
  uniforms,
  vertexShader: /* glsl */ `
    varying vec3 vWorld;
    void main() {
      vec4 w = modelMatrix * vec4(position, 1.0);
      vWorld = w.xyz;
      gl_Position = projectionMatrix * viewMatrix * w;
    }`,
  fragmentShader: /* glsl */ `
    uniform sampler2D glass; uniform vec4 panel; uniform vec3 sun; uniform vec3 base;
    varying vec3 vWorld;
    void main() {
      vec3 lit = vec3(0.0);
      if (sun.z < -0.02) {
        float t = (${WALL_Z.toFixed(1)} - vWorld.z) / sun.z;
        vec3 q = vWorld + t * sun;
        vec2 uv = vec2((q.x - panel.x) / (panel.y - panel.x), (q.y - panel.z) / (panel.w - panel.z));
        if (all(greaterThanEqual(uv, vec2(0.0))) && all(lessThanEqual(uv, vec2(1.0)))) {
          vec4 g = texture2D(glass, uv);
          lit = g.rgb * g.a * sun.y * 2.4;
        }
      }
      vec3 c = base * (0.18 + lit);
      gl_FragColor = vec4(c, 1.0);
      #include <colorspace_fragment>
    }`,
});

// Lights for ordinary (non-glass) materials such as the muqarnas.
scene.add(new THREE.HemisphereLight('#bcd3ff', '#5a4632', 0.9));
const sunLight = new THREE.DirectionalLight('#fff1d6', 2.0);
sunLight.position.copy(sunDir).multiplyScalar(20);
scene.add(sunLight);
// Muqarnas hoods face downward and are lit mostly by sunlight bouncing off the floor.
const bounce = new THREE.DirectionalLight('#f3d9b0', 1.1);
bounce.position.set(0, -1, -0.6);
scene.add(bounce);
controls.maxPolarAngle = Math.PI * 0.95; // keep the camera above the floor

const floor = new THREE.Mesh(new THREE.PlaneGeometry(20, 14), floorMat);
floor.rotation.x = -Math.PI / 2;
scene.add(floor);

const wall = new THREE.Mesh(
  new THREE.PlaneGeometry(20, 7),
  new THREE.MeshBasicMaterial({ color: '#3a3128' }),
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
    tex.anisotropy = renderer.capabilities.getMaxAnisotropy();
    glassMat.map?.dispose();
    glassMat.map = tex;
    glassMat.needsUpdate = true;
    uniforms.glass.value = tex;
    const p = asset.panel;
    uniforms.panel.value.set(p.x0, p.x1, p.y0, p.y1);
    glassPlane.scale.set(p.x1 - p.x0, p.y1 - p.y0, 1);
    glassPlane.position.set((p.x0 + p.x1) / 2, (p.y0 + p.y1) / 2, WALL_Z + 0.02);
  });
  const { tiling, contact_angle, palette } = asset.params;
  status.textContent = `${tiling} tiling · contact angle ${contact_angle}° · ${palette}`;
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
new ResizeObserver(resize).observe(canvas);
setView('glass');
renderer.setAnimationLoop(() => {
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
