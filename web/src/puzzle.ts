// The first playable (docs/game-concept.md): a broken window to restore, and an hour to find.
//
// The layout names the broken pane, the candidate designs (each a glass asset with the
// surviving shards set in it) and where the hidden panel is. Choosing the right symmetry
// and contact angle restores the window; the panel then shows wherever that window's light
// falls on it, and the puzzle is solved when its light reaches the panel's centre. That
// test is the same one the shaders run (and the core's, in core/sunlight.py).
import * as THREE from 'three/webgpu';
import { dot, mix, texture, uniform, vec3 } from 'three/tsl';
import type { Column, GlassLight, WallPlane } from './glassLight';

type XY = [number, number];
type Vec3 = [number, number, number];

export interface PuzzleJSON {
  pane: string; // the broken window's opening id
  target: string; // the candidate asset that restores it
  symmetries: Array<{ points: number; tiling: string; candidates: Array<{ angle: number; asset: string }> }>;
  arch: XY[]; // the broken arch, in its wall's coordinates
  inscription: { asset: string; center: Vec3; normal: Vec3; u: Vec3; size: [number, number] };
  hint: string;
  solved: string;
}

export interface PuzzleContext {
  puzzle: PuzzleJSON;
  light: GlassLight;
  paneIndex: number;
  plane: WallPlane; // the broken window's wall
  columns: Column[]; // those that can shade it
  inscriptionTexture: THREE.Texture;
  showGlass: (asset: string) => void;
  scene: THREE.Scene;
}

export class Puzzle {
  private readonly ctx: PuzzleContext;
  private readonly restored = uniform(0);
  private readonly panel: HTMLElement;
  private readonly message: HTMLElement;
  private readonly angles: HTMLElement;
  private chosen: string | null = null;
  private done = false;

  constructor(ctx: PuzzleContext) {
    this.ctx = ctx;
    this.panel = document.createElement('section');
    this.panel.id = 'puzzle';
    this.panel.setAttribute('aria-label', 'The broken window');
    const hint = document.createElement('p');
    hint.textContent = ctx.puzzle.hint;
    const symmetries = document.createElement('div');
    symmetries.className = 'choices';
    symmetries.setAttribute('role', 'group');
    symmetries.setAttribute('aria-label', 'Symmetry');
    for (const s of ctx.puzzle.symmetries) {
      const b = document.createElement('button');
      b.textContent = `${s.points}-fold`;
      b.setAttribute('aria-pressed', 'false');
      b.addEventListener('click', () => {
        symmetries.querySelectorAll('button').forEach((x) => x.setAttribute('aria-pressed', String(x === b)));
        this.chooseSymmetry(s);
      });
      symmetries.append(b);
    }
    this.angles = document.createElement('div');
    this.angles.className = 'choices';
    this.angles.setAttribute('role', 'group');
    this.angles.setAttribute('aria-label', 'Contact angle');
    this.message = document.createElement('p');
    this.message.className = 'message';
    this.panel.append(hint, symmetries, this.angles, this.message);
    document.body.append(this.panel);
    ctx.scene.add(this.inscriptionMesh());
  }

  private chooseSymmetry(s: PuzzleJSON['symmetries'][number]): void {
    this.angles.replaceChildren(
      ...s.candidates.map((c) => {
        const b = document.createElement('button');
        b.textContent = `${c.angle}°`;
        b.title = 'contact angle: low is blunt, high is sharp';
        b.setAttribute('aria-pressed', String(c.asset === this.chosen));
        b.addEventListener('click', () => {
          this.angles.querySelectorAll('button').forEach((x) => x.setAttribute('aria-pressed', String(x === b)));
          this.choose(c.asset);
        });
        return b;
      }),
    );
  }

  private choose(asset: string): void {
    this.chosen = asset;
    this.ctx.showGlass(asset);
    const right = asset === this.ctx.puzzle.target;
    this.restored.value = right ? 1 : 0;
    if (!this.done) this.message.textContent = right ? 'The window is whole again.' : '';
  }

  /** The hidden panel on the wall: visible only where the restored window's own light falls
   * on it, and there it catches the light like gilding, in its own colours, so it reads
   * against the window's coloured patterns around it. */
  private inscriptionMesh(): THREE.Mesh {
    const { puzzle, light, paneIndex, inscriptionTexture } = this.ctx;
    const { center, normal, u, size } = puzzle.inscription;
    const tex = texture(inscriptionTexture);
    const through = light.throughPane(paneIndex);
    const glow = dot(through, vec3(0.3, 0.59, 0.11)).mul(light.strength).mul(6).clamp(0, 1);
    const mat = new THREE.MeshBasicNodeMaterial({ transparent: true, depthWrite: false });
    mat.colorNode = mix(light.lit(tex.rgb), tex.rgb.mul(1.6), glow);
    mat.opacityNode = tex.a.mul(glow).mul(this.restored);
    const mesh = new THREE.Mesh(new THREE.PlaneGeometry(size[0], size[1]), mat);
    const n = new THREE.Vector3(...normal);
    const uu = new THREE.Vector3(...u);
    mesh.quaternion.setFromRotationMatrix(new THREE.Matrix4().makeBasis(uu, new THREE.Vector3(0, 1, 0), n));
    mesh.position.set(...center).addScaledVector(n, 0.02);
    return mesh;
  }

  /** Call when the sun moves (or each frame): solved once the restored window's light
   * reaches the panel's centre. */
  update(sun: THREE.Vector3, strength: number): void {
    if (this.done || this.chosen !== this.ctx.puzzle.target || strength < 0.5) return;
    const { center, normal } = this.ctx.puzzle.inscription;
    const p = new THREE.Vector3(...center).addScaledVector(new THREE.Vector3(...normal), 0.02);
    if (!litThrough(p, sun, this.ctx.plane, this.ctx.puzzle.arch, this.ctx.columns)) return;
    this.done = true;
    this.message.textContent = this.ctx.puzzle.solved;
    this.panel.classList.add('solved');
    console.info('first playable solved', { chosen: this.chosen, sun: sun.toArray() });
  }
}

/** Does sunlight reach `p` through the opening `outline` (wall coordinates on `plane`),
 * clear of `columns`? The shaders' test (glassLight.ts), on the CPU. */
export function litThrough(p: THREE.Vector3, sun: THREE.Vector3, plane: WallPlane, outline: XY[], columns: Column[]): boolean {
  const o = new THREE.Vector3(...plane.origin);
  const n = new THREE.Vector3(...plane.normal);
  const facing = sun.dot(n);
  if (facing >= -0.02 || p.clone().sub(o).dot(n) < -0.01) return false;
  const tWall = o.clone().sub(p).dot(n) / facing;
  const q = p.clone().addScaledVector(sun, tWall).sub(o);
  const x = q.dot(new THREE.Vector3(...plane.u));
  const y = q.dot(new THREE.Vector3(...plane.v));
  if (!inRing(outline, x, y)) return false;
  return !columns.some((c) => blocks(p, sun, tWall, c));
}

function inRing(ring: XY[], x: number, y: number): boolean {
  let hit = false;
  for (let i = 0, j = ring.length - 1; i < ring.length; j = i++) {
    const [xi, yi] = ring[i];
    const [xj, yj] = ring[j];
    if (yi > y !== yj > y && x < ((xj - xi) * (y - yi)) / (yj - yi) + xi) hit = !hit;
  }
  return hit;
}

function blocks(p: THREE.Vector3, s: THREE.Vector3, tMax: number, c: Column): boolean {
  const dx = p.x - c.center[0];
  const dz = p.z - c.center[1];
  const a = Math.max(s.x * s.x + s.z * s.z, 1e-6);
  const halfB = dx * s.x + dz * s.z;
  const disc = halfB * halfB - a * (dx * dx + dz * dz - c.radius * c.radius);
  if (disc <= 0) return false;
  const root = Math.sqrt(disc);
  const t1 = (-halfB - root) / a;
  const t2 = (-halfB + root) / a;
  const enter = Math.max(t1, 0);
  const leave = Math.min(t2, tMax);
  if (t2 <= 1e-3 || enter >= leave) return false;
  const y0 = p.y + s.y * enter;
  const y1 = p.y + s.y * leave;
  const base = c.base ?? 0;
  return Math.min(y0, y1) < base + c.height && Math.max(y0, y1) > base;
}
