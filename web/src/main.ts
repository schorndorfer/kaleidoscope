// Milestone 1.1 placeholder scene: proves the toolchain end to end
// (Vite + TypeScript + Three.js, reading the manifest written by
// `uv run persian-light build-assets`). The real renderer arrives in 1.3.
import * as THREE from 'three';
import './style.css';

interface Manifest {
  generator: string;
  version: string;
  built_at: string;
  assets: unknown[];
}

const canvas = document.querySelector<HTMLCanvasElement>('#scene')!;
const status = document.querySelector<HTMLParagraphElement>('#status')!;

const renderer = new THREE.WebGLRenderer({ canvas, antialias: true });
renderer.setPixelRatio(Math.min(window.devicePixelRatio, 2));

const scene = new THREE.Scene();
scene.background = new THREE.Color('#0b1736');
const camera = new THREE.PerspectiveCamera(50, 1, 0.1, 100);
camera.position.set(0, 1.6, 5);
camera.lookAt(0, 1.2, 0);

scene.add(new THREE.HemisphereLight('#9fc4ff', '#3b2414', 0.6));
const sun = new THREE.DirectionalLight('#ffe2b0', 2.2);
sun.position.set(3, 5, -2);
scene.add(sun);

const floor = new THREE.Mesh(
  new THREE.PlaneGeometry(20, 20),
  new THREE.MeshStandardMaterial({ color: '#b39a7c', roughness: 0.8 }),
);
floor.rotation.x = -Math.PI / 2;
scene.add(floor);

// An eight-pointed star (two overlapping squares): the simplest Persian motif.
const star = new THREE.Group();
const tile = new THREE.MeshStandardMaterial({ color: '#1d8fa3', metalness: 0.1, roughness: 0.4 });
for (const angle of [0, Math.PI / 4]) {
  const square = new THREE.Mesh(new THREE.BoxGeometry(1.2, 1.2, 0.08), tile);
  square.rotation.z = angle;
  star.add(square);
}
star.add(
  new THREE.Mesh(
    new THREE.CylinderGeometry(0.32, 0.32, 0.12, 32).rotateX(Math.PI / 2),
    new THREE.MeshStandardMaterial({ color: '#e9a23b' }),
  ),
);
star.position.y = 1.4;
scene.add(star);

function resize(): void {
  const { clientWidth: w, clientHeight: h } = canvas;
  renderer.setSize(w, h, false);
  camera.aspect = w / h;
  camera.updateProjectionMatrix();
}
new ResizeObserver(resize).observe(canvas);

renderer.setAnimationLoop((t) => {
  star.rotation.y = t * 0.0004;
  renderer.render(scene, camera);
});

async function loadManifest(): Promise<void> {
  try {
    const res = await fetch('/assets/manifest.json');
    if (!res.ok) throw new Error(String(res.status));
    const m = (await res.json()) as Manifest;
    status.textContent = `${m.generator} ${m.version} · ${m.assets.length} assets · built ${m.built_at}`;
  } catch {
    status.textContent = 'No assets yet. Run: uv run persian-light build-assets';
  }
}
loadManifest();
