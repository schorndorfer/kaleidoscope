// The first playable (docs/game-concept.md): a broken window to restore, and an hour to find.
//
// The layout names the broken pane, the candidate designs (each a glass asset with the
// surviving shards set in it) and where the hidden panel is. Choosing the right symmetry
// and contact angle restores the window; the panel then shows wherever that window's light
// falls on it, and the puzzle is solved when its light reaches the panel's centre. That
// test is the same one the shaders run (and the core's, in core/sunlight.py).
//
// The broken arch stands empty (the court seen through it, plain sunlight coming in) with its
// shards on the floor at its foot (pl-kss.5).
//
// Two ways to restore it. The kaleidoscope (pl-kss.3, the default): it lies on the rim of
// the hammam's pool; take it (E), carry it up to the hall, and look through it (K) at a shard
// while the sun through the empty arch falls on it. Scrolling turns its mirrors (the
// symmetry), dragging turns its angle; the window comes back when both are right. Or, with
// ?buttons, the first version's panel of choices (pl-kss.1), kept for comparison.
import * as THREE from 'three/webgpu';
import { dot, max, mix, sin, texture, time, uniform, vec3 } from 'three/tsl';
import type { Column, GlassLight, PanelRect, Solid, WallPlane } from './glassLight';
import { Eyepiece, SYMMETRIES } from './kaleidoscope';

type XY = [number, number];
type Vec3 = [number, number, number];

export interface PuzzleJSON {
  pane: string; // the broken window's opening id
  start?: { day: number; hour: number }; // where the clock starts
  target: string; // the candidate asset that restores it
  symmetries: Array<{ points: number; tiling: string; candidates: Array<{ angle: number; asset: string }> }>;
  arch: XY[]; // the broken arch, in its wall's coordinates
  inscription: { asset: string; center: Vec3; normal: Vec3; u: Vec3; size: [number, number] };
  kaleidoscope?: { position: Vec3; reach: number; seeing_elevation: number };
  open?: string; // the empty arch's glass asset: clear, for the light; not drawn
  floor?: { asset: string; rect: [number, number, number, number]; y: number }; // x0, x1, z0, z1
  // The shards on the floor: outline (plan), and how each lies, to map a point on it back to
  // where it was in the arch: window = window_centre + turn(−angle)·(point − floor_centre).
  shards?: Array<{ ring: XY[]; floor: XY; angle: number; window: XY }>;
  hint: string;
  window_hint?: string; // said after looking at the broken window a while, empty-handed
  restored_hint?: string; // said once the window is whole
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
  panel: PanelRect; // the broken window's glass rectangle, in its wall's coordinates
  glassUrl: (asset: string) => string | undefined; // a glass asset's image
  kaleidoscope: boolean; // restore it with the kaleidoscope (else the panel of choices)
  pause: (paused: boolean) => void; // stop walking and looking while the eyepiece is up
  inZone: (x: number, z: number) => boolean; // a point in the broken window's room
  paneMesh: THREE.Object3D; // the broken window's glass, drawn only once it's restored
  onSolved: () => void; // the way opens (the doors in `opens`)
  solids: Solid[]; // the buildings round the court, which can shade the window
  floorTexture: THREE.Texture | null; // the shards on the floor
}

// The kaleidoscope's angle runs over this range as you drag (degrees per pixel below); the
// glass it shows is the candidate nearest that angle, so being within 5° of the right one
// is right (the candidates are 10° apart).
const ANGLE_RANGE: [number, number] = [36, 86];
const DEGREES_PER_PIXEL = 0.08;
const VIEW_RADIUS_M = 0.55; // how much glass the eyepiece takes in
const LOOK_BEFORE_HINT_S = 3; // seconds facing the broken window before the space hints
const LINGER_S = 2.5; // the found panel's glow comes up over this long, then stays

export class Puzzle {
  private readonly ctx: PuzzleContext;
  private readonly restored = uniform(0);
  private readonly panel: HTMLElement;
  private readonly message: HTMLElement;
  private readonly angles: HTMLElement;
  private chosen: string | null = null;
  private done = false;
  // The kaleidoscope.
  private readonly status: HTMLElement;
  private readonly action: HTMLButtonElement;
  private readonly tube: THREE.Object3D | null = null;
  private eyepiece: Eyepiece | null = null;
  private carried = false;
  private mirrors = 1; // index into SYMMETRIES
  private angle = 50;
  private readonly images = new Map<string, HTMLImageElement>();
  private near = false;
  // Teaching in the space (pl-kss.4).
  private readonly prompt: HTMLElement;
  private looked = 0; // seconds spent facing the broken window without the kaleidoscope
  private hinted = false;
  private last = performance.now();
  private readonly lingering = uniform(0); // the found panel's glow, 0 → 1 after it's found
  private foundAt = 0;
  private floorShards: THREE.Object3D | null = null;

  constructor(ctx: PuzzleContext) {
    this.ctx = ctx;
    this.panel = document.createElement('section');
    this.panel.id = 'puzzle';
    this.panel.setAttribute('aria-label', 'The broken window');
    const hint = document.createElement('p');
    hint.textContent = ctx.puzzle.hint;
    this.status = document.createElement('p');
    this.status.className = 'status';
    this.action = document.createElement('button');
    this.action.hidden = true;
    this.action.addEventListener('click', () => this.act());
    const useKaleidoscope = ctx.kaleidoscope && !!ctx.puzzle.kaleidoscope;
    // A prompt by the centre of the view, for the key that applies right now.
    this.prompt = document.createElement('p');
    this.prompt.id = 'prompt';
    this.prompt.hidden = true;
    document.body.append(this.prompt);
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
    if (useKaleidoscope) {
      this.panel.append(hint, this.status, this.action, this.message);
      this.tube = this.kaleidoscopeMesh();
      ctx.scene.add(this.tube);
      this.eyepiece = new Eyepiece(
        (step) => this.turnMirrors(step),
        (dx) => (this.angle = THREE.MathUtils.clamp(this.angle + dx * DEGREES_PER_PIXEL, ...ANGLE_RANGE)),
        () => this.look(false),
      );
      addEventListener('keydown', (e) => {
        if (e.code === 'KeyE' && this.near && !this.carried) this.take();
        else if (e.code === 'KeyK' && this.carried) this.look(!this.eyepiece!.open);
        else if (e.code === 'Escape' && this.eyepiece!.open) this.look(false);
      });
    } else {
      this.panel.append(hint, symmetries, this.angles, this.message);
    }
    document.body.append(this.panel);
    ctx.scene.add(this.inscriptionMesh());
    // The arch is empty until restored: its glass isn't drawn, its shards lie on the floor.
    ctx.paneMesh.visible = false;
    if (ctx.puzzle.floor && ctx.floorTexture) {
      this.floorShards = this.floorMesh(ctx.puzzle.floor, ctx.floorTexture);
      ctx.scene.add(this.floorShards);
    }
  }

  /** The shards lying on the floor: a quad with the shards cut out of the target design. */
  private floorMesh(floor: NonNullable<PuzzleJSON['floor']>, tex: THREE.Texture): THREE.Mesh {
    const [x0, x1, z0, z1] = floor.rect;
    const map = texture(tex);
    const mat = new THREE.MeshBasicNodeMaterial({ transparent: true, alphaTest: 0.5 });
    mat.colorNode = this.ctx.light.lit(map.rgb);
    mat.opacityNode = map.a;
    // PlaneGeometry lies in x, y; turned −90° about x its +y becomes −z, so image up (v = 1)
    // is plan z0 and image down is z1, as the core drew it.
    const mesh = new THREE.Mesh(new THREE.PlaneGeometry(x1 - x0, z1 - z0).rotateX(-Math.PI / 2), mat);
    mesh.position.set((x0 + x1) / 2, floor.y, (z0 + z1) / 2);
    return mesh;
  }

  /** A brass tube lying on the hammam pool's rim, with a faint glint so it can be found in
   * the dark. */
  private kaleidoscopeMesh(): THREE.Object3D {
    const { light, puzzle } = this.ctx;
    const brass = new THREE.Color('#b08a3e');
    const mat = new THREE.MeshBasicNodeMaterial();
    // A slow glint, so it can be seen across the dark hammam.
    const glint = sin(time.mul(2.2)).mul(0.5).add(0.5).pow(4).mul(0.9).add(0.15);
    mat.colorNode = light.lit(brass).add(vec3(brass.r, brass.g, brass.b).mul(glint));
    const tube = new THREE.Mesh(new THREE.CylinderGeometry(0.035, 0.042, 0.34, 24).rotateZ(Math.PI / 2), mat);
    tube.position.set(...puzzle.kaleidoscope!.position);
    tube.rotation.y = 0.4;
    return tube;
  }

  private act(): void {
    if (!this.carried && this.near) this.take();
    else if (this.carried) this.look(!this.eyepiece!.open);
  }

  private take(): void {
    this.carried = true;
    this.tube!.visible = false;
    // The glass it can show: every candidate (each has the shards set in it).
    for (const s of this.ctx.puzzle.symmetries) {
      for (const c of s.candidates) this.image(c.asset);
    }
  }

  private look(on: boolean): void {
    if (!this.eyepiece) return;
    this.eyepiece.open = on;
    this.ctx.pause(on);
  }

  private turnMirrors(step: number): void {
    this.mirrors = (this.mirrors + step + SYMMETRIES.length) % SYMMETRIES.length;
  }

  private image(asset: string): HTMLImageElement | undefined {
    let img = this.images.get(asset);
    if (!img) {
      const url = this.ctx.glassUrl(asset);
      if (!url) return undefined;
      img = new Image();
      img.src = url;
      this.images.set(asset, img);
    }
    return img.complete && img.naturalWidth > 0 ? img : undefined;
  }

  /** The candidate the kaleidoscope's settings pick: its symmetry, and the angle nearest. */
  private setting(): string {
    const points = SYMMETRIES[this.mirrors];
    const s = this.ctx.puzzle.symmetries.find((x) => x.points === points)!;
    let best = s.candidates[0];
    for (const c of s.candidates) if (Math.abs(c.angle - this.angle) < Math.abs(best.angle - this.angle)) best = c;
    return best.asset;
  }

  /** Call every frame: taking the kaleidoscope when near it, the eyepiece's view, and the
   * space's prompts and hints. */
  frame(camera: THREE.Camera, sun: THREE.Vector3, strength: number): void {
    const now = performance.now();
    const dt = Math.min((now - this.last) / 1000, 0.1);
    this.last = now;
    if (this.done) this.lingering.value = Math.min((now - this.foundAt) / 1000 / LINGER_S, 1);
    const k = this.ctx.puzzle.kaleidoscope;
    if (!this.eyepiece || !k) return;
    const p = camera.position;
    const [kx, ky, kz] = k.position;
    this.near = !this.carried && Math.hypot(p.x - kx, p.z - kz) < k.reach && Math.abs(p.y - ky) < 2.5;
    this.action.hidden = !(this.near || this.carried);
    this.action.textContent = this.carried
      ? this.eyepiece.open
        ? 'Put the kaleidoscope down (K)'
        : 'Look through the kaleidoscope (K)'
      : 'Take the kaleidoscope (E)';
    this.status.textContent = this.carried ? 'You carry a kaleidoscope.' : this.near ? 'A kaleidoscope lies on the rim of the pool.' : '';
    if (this.hinted && !this.carried && !this.near) this.status.textContent = this.ctx.puzzle.window_hint ?? '';
    if (this.restoredYet() && !this.done) this.status.textContent = this.ctx.puzzle.restored_hint ?? '';

    // Looking at the broken window empty-handed: after a while, the space says where to go.
    const aim = this.aim(camera);
    const onShard = this.aimFloor(camera);
    const sunOn = !!onShard && strength >= 0.5 && this.sunOn(onShard.x, onShard.z, sun);
    if (!this.carried && (aim.onArch || onShard)) this.looked += dt;
    if (this.looked > LOOK_BEFORE_HINT_S) this.hinted = true;

    // The key that applies now, by the centre of the view.
    let prompt = '';
    if (this.near) prompt = 'Press E to take the kaleidoscope';
    else if (this.carried && !this.eyepiece.open && onShard)
      prompt = sunOn ? 'Press K to look through the kaleidoscope' : 'No sun on the shards now';
    this.prompt.textContent = prompt;
    this.prompt.hidden = !prompt;

    if (this.eyepiece.open) this.eyepiece.draw(this.view(camera, sun, strength), SYMMETRIES[this.mirrors], this.angle);
  }

  /** Sun through the empty arch on the floor at (x, z). */
  private sunOn(x: number, z: number, sun: THREE.Vector3): boolean {
    const p = new THREE.Vector3(x, this.ctx.puzzle.floor?.y ?? 0, z);
    return litThrough(p, sun, this.ctx.plane, this.ctx.puzzle.arch, this.ctx.columns, this.ctx.solids);
  }

  private restoredYet(): boolean {
    return this.chosen === this.ctx.puzzle.target;
  }

  /** Where the view's centre falls on the floor, if on one of the shards: the plan point,
   * and where that point of the shard was in the arch (wall coordinates). */
  private aimFloor(camera: THREE.Camera): { x: number; z: number; wx: number; wy: number } | null {
    const { puzzle } = this.ctx;
    if (!puzzle.floor || !puzzle.shards || this.restoredYet()) return null;
    const eye = camera.position;
    const dir = camera.getWorldDirection(new THREE.Vector3());
    if (dir.y > -0.05 || !this.ctx.inZone(eye.x, eye.z)) return null;
    const t = (puzzle.floor.y - eye.y) / dir.y;
    if (t > 8) return null; // too far to make anything out
    const x = eye.x + dir.x * t;
    const z = eye.z + dir.z * t;
    const shard = puzzle.shards.find((s) => inRing(s.ring, x, z));
    if (!shard) return null;
    const c = Math.cos(-shard.angle);
    const sn = Math.sin(-shard.angle);
    const dx = x - shard.floor[0];
    const dz = z - shard.floor[1];
    return { x, z, wx: shard.window[0] + c * dx - sn * dz, wy: shard.window[1] + sn * dx + c * dz };
  }

  /** Where the view's centre falls on the broken window's wall, if the camera is in its room
   * and facing it: wall coordinates, and whether that's on the broken arch. */
  private aim(camera: THREE.Camera): { x: number; y: number; onArch: boolean } {
    const { plane, puzzle } = this.ctx;
    const miss = { x: 0, y: 0, onArch: false };
    const o = new THREE.Vector3(...plane.origin);
    const n = new THREE.Vector3(...plane.normal);
    const dir = camera.getWorldDirection(new THREE.Vector3());
    const towards = dir.dot(n);
    const eye = camera.position;
    if (!this.ctx.inZone(eye.x, eye.z) || towards > -0.2) return miss;
    const q = eye.clone().addScaledVector(dir, o.clone().sub(eye).dot(n) / towards).sub(o);
    const x = q.dot(new THREE.Vector3(...plane.u));
    const y = q.dot(new THREE.Vector3(...plane.v));
    const onArch = inRing(puzzle.arch, x, y);
    return { x, y, onArch };
  }

  /** What the eyepiece shows: a shard on the floor where the kaleidoscope points, its pattern
   * carried on by the mirrors (the candidate design round where that point was in the arch);
   * lit only while the sun through the empty arch falls on it. */
  private view(camera: THREE.Camera, sun: THREE.Vector3, strength: number): import('./kaleidoscope').EyepieceView {
    const { panel, puzzle } = this.ctx;
    const none = (message: string) => ({ image: null, x: 0, y: 0, radius: 1, lit: false, message });
    if (this.restoredYet()) return none('The window is whole again. Its glass is back in the arch.');
    const shard = this.aimFloor(camera);
    if (!shard) {
      const aim = this.aim(camera);
      if (aim.onArch) return none('Through the empty arch, only the court. Its shards lie at its foot.');
      return none('Only stone and colour here. Aim at a shard of the broken window.');
    }
    const asset = this.setting();
    const image = this.image(asset) ?? null;
    const lit = strength >= 0.5 && this.sunOn(shard.x, shard.z, sun);
    if (!image) return { ...none('…'), lit };
    const ppm = image.naturalWidth / (panel.x1 - panel.x0);
    const view = { image, x: (shard.wx - panel.x0) * ppm, y: (panel.y1 - shard.wy) * ppm, radius: VIEW_RADIUS_M * ppm, lit, message: '' };
    if (!lit) return { ...view, message: 'No sun falls on this shard now.' };
    if (asset === puzzle.target) {
      this.choose(puzzle.target); // the mirrors and the star agree: the window comes back
      return { ...view, message: 'The pattern holds. The window is whole again.' };
    }
    return view;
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
    // Glass in the arch: drawn now; once it's the right glass, the shards are gone from the floor.
    this.ctx.paneMesh.visible = true;
    const right = asset === this.ctx.puzzle.target;
    this.restored.value = right ? 1 : 0;
    if (this.floorShards) this.floorShards.visible = !right;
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
    // Once found it keeps a glow of its own (lingering), so it can be seen after the beam has
    // moved on, and from across the hall.
    const shine = max(glow.mul(this.restored), this.lingering.mul(0.8));
    mat.colorNode = mix(light.lit(tex.rgb), tex.rgb.mul(1.8), shine);
    mat.opacityNode = tex.a.mul(shine);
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
    if (!litThrough(p, sun, this.ctx.plane, this.ctx.puzzle.arch, this.ctx.columns, this.ctx.solids)) return;
    this.done = true;
    this.foundAt = performance.now();
    this.message.textContent = this.ctx.puzzle.solved;
    this.panel.classList.add('solved');
    chime();
    this.ctx.onSolved();
    console.info('first playable solved', { chosen: this.chosen, sun: sun.toArray() });
  }
}

/** Does sunlight reach `p` through the opening `outline` (wall coordinates on `plane`),
 * clear of `columns` and, beyond the opening, of `solids`? The shaders' test
 * (glassLight.ts), on the CPU. */
export function litThrough(
  p: THREE.Vector3,
  sun: THREE.Vector3,
  plane: WallPlane,
  outline: XY[],
  columns: Column[],
  solids: Solid[] = [],
): boolean {
  const o = new THREE.Vector3(...plane.origin);
  const n = new THREE.Vector3(...plane.normal);
  const facing = sun.dot(n);
  if (facing >= -0.02 || p.clone().sub(o).dot(n) < -0.01) return false;
  const tWall = o.clone().sub(p).dot(n) / facing;
  const q = p.clone().addScaledVector(sun, tWall).sub(o);
  const x = q.dot(new THREE.Vector3(...plane.u));
  const y = q.dot(new THREE.Vector3(...plane.v));
  if (!inRing(outline, x, y)) return false;
  if (columns.some((c) => blocks(p, sun, tWall, c))) return false;
  return !solids.some((b) => solidBlocks(p, sun, tWall, b));
}

/** The ray still inside box `b` after leaving through the opening (the slab test). */
function solidBlocks(p: THREE.Vector3, s: THREE.Vector3, tWall: number, b: Solid): boolean {
  const lo = [b[0] - p.x, b[2] - p.y, b[4] - p.z];
  const hi = [b[1] - p.x, b[3] - p.y, b[5] - p.z];
  const d = [s.x, s.y, s.z].map((v) => (Math.abs(v) < 1e-9 ? 1e-9 : v));
  let enter = -Infinity;
  let leave = Infinity;
  for (let k = 0; k < 3; k++) {
    const t1 = lo[k] / d[k];
    const t2 = hi[k] / d[k];
    enter = Math.max(enter, Math.min(t1, t2));
    leave = Math.min(leave, Math.max(t1, t2));
  }
  return leave > Math.max(enter, tWall + 0.01);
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

/** A soft bell when the light finds the panel: a few decaying partials (Web Audio; the
 * player has clicked or pressed keys by then, so the browser lets it play). */
function chime(): void {
  try {
    const audio = new AudioContext();
    const t0 = audio.currentTime;
    for (const [f, gain, decay] of [[392, 0.18, 3.5], [784, 0.1, 2.5], [1176, 0.05, 1.8], [1568, 0.03, 1.2]]) {
      const osc = audio.createOscillator();
      const env = audio.createGain();
      osc.frequency.value = f;
      env.gain.setValueAtTime(gain, t0);
      env.gain.exponentialRampToValueAtTime(0.0001, t0 + decay);
      osc.connect(env).connect(audio.destination);
      osc.start(t0);
      osc.stop(t0 + decay);
    }
    setTimeout(() => audio.close(), 4000);
  } catch {
    // No audio: the panel's glow and the message still mark the moment.
  }
}
