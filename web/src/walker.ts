// First-person movement at eye height.
//   Mouse or pen: drag to look; WASD or arrow keys to walk (Shift to go faster); wheel steps.
//   Touch: drag on the left of the screen is a joystick for walking, on the right to look.
// Collision is a 2D test against the walkable area on the floor plan (x, z), exported by
// the layout: a move that would leave it is retried along each axis alone, so you slide
// along walls.
import * as THREE from 'three/webgpu';

export const EYE_HEIGHT = 1.6;
const WALK_SPEED = 1.6; // m/s, a slow museum pace
const RUN_FACTOR = 2.2;
const LOOK_SPEED = 0.004; // radians per pixel dragged
const JOYSTICK_RADIUS = 60; // px for full speed

/** A walkable polygon in floor-plan coordinates [x, z], with optional holes. */
export interface Walkable {
  outer: Array<[number, number]>;
  holes: Array<Array<[number, number]>>;
}

function inside(shapes: Walkable[], x: number, z: number): boolean {
  return shapes.some((s) => inRing(s.outer, x, z) && !s.holes.some((h) => inRing(h, x, z)));
}

/** Even-odd rule: count crossings of a ray from (x, z) toward +x. */
function inRing(ring: Array<[number, number]>, x: number, z: number): boolean {
  let hit = false;
  for (let i = 0, j = ring.length - 1; i < ring.length; j = i++) {
    const [xi, zi] = ring[i];
    const [xj, zj] = ring[j];
    if (zi > z !== zj > z && x < ((xj - xi) * (z - zi)) / (zj - zi) + xi) hit = !hit;
  }
  return hit;
}

export class Walker {
  yaw = 0; // radians; 0 looks north (toward −z), increasing turns left
  pitch = 0;
  readonly position = new THREE.Vector3(0, EYE_HEIGHT, 0);
  walkable: Walkable[];
  /** The floor's height under plan point (x, z), or null where it doesn't know (keep the
   * current one). Unset, the floor is at 0 everywhere. */
  floorAt: ((x: number, z: number) => number | null) | null = null;
  private floor = 0;
  /** No walking or looking (e.g. while looking through an instrument). */
  paused = false;
  /** Called the first time the user moves or looks, e.g. to hide a hint. */
  onFirstInput: (() => void) | null = null;

  private readonly camera: THREE.PerspectiveCamera;
  private readonly keys = new Set<string>();
  private look: { id: number; x: number; y: number } | null = null;
  private stick: { id: number; x0: number; y0: number; dx: number; dy: number } | null = null;
  private readonly stickEl: HTMLElement;

  constructor(camera: THREE.PerspectiveCamera, surface: HTMLElement, walkable: Walkable[] = []) {
    this.camera = camera;
    this.walkable = walkable;
    camera.rotation.order = 'YXZ'; // yaw about world up, then pitch: no roll creeps in

    this.stickEl = document.createElement('div');
    this.stickEl.className = 'joystick';
    this.stickEl.hidden = true;
    document.body.append(this.stickEl);

    surface.style.touchAction = 'none'; // we handle touch gestures ourselves
    surface.addEventListener('pointerdown', (e) => this.down(e, surface));
    surface.addEventListener('pointermove', (e) => this.move(e));
    surface.addEventListener('pointerup', (e) => this.up(e));
    surface.addEventListener('pointercancel', (e) => this.up(e));
    surface.addEventListener('wheel', (e) => this.wheel(e), { passive: false });
    addEventListener('keydown', (e) => {
      if (isTyping(e.target)) return;
      this.keys.add(e.code);
      if (e.code.startsWith('Arrow')) e.preventDefault(); // don't scroll the page
      this.firstInput();
    });
    addEventListener('keyup', (e) => this.keys.delete(e.code));
    addEventListener('blur', () => this.keys.clear()); // avoid stuck keys after alt-tab
  }

  /** Stand at `eye` (at eye level above the floor there; its height is ignored) and look
   * toward `target`. */
  lookFrom(eye: THREE.Vector3, target: THREE.Vector3): void {
    this.position.set(eye.x, 0, eye.z);
    this.stand();
    const d = target.clone().sub(this.position);
    this.yaw = Math.atan2(-d.x, -d.z);
    this.pitch = Math.atan2(d.y, Math.hypot(d.x, d.z));
    this.apply();
  }

  update(dt: number): void {
    const k = this.keys;
    let forward = (k.has('KeyW') || k.has('ArrowUp') ? 1 : 0) - (k.has('KeyS') || k.has('ArrowDown') ? 1 : 0);
    let right = (k.has('KeyD') || k.has('ArrowRight') ? 1 : 0) - (k.has('KeyA') || k.has('ArrowLeft') ? 1 : 0);
    if (this.paused) forward = right = 0;
    if (this.stick && !this.paused) {
      forward -= this.stick.dy / JOYSTICK_RADIUS;
      right += this.stick.dx / JOYSTICK_RADIUS;
    }
    const len = Math.hypot(forward, right);
    if (len > 1) {
      forward /= len;
      right /= len;
    }
    if (forward || right) {
      const speed = WALK_SPEED * (k.has('ShiftLeft') || k.has('ShiftRight') ? RUN_FACTOR : 1);
      this.step(forward * speed * dt, right * speed * dt);
    }
    this.apply();
  }

  private step(forward: number, right: number): void {
    const s = Math.sin(this.yaw);
    const c = Math.cos(this.yaw);
    const dx = -s * forward + c * right;
    const dz = -c * forward - s * right;
    const p = this.position;
    if (inside(this.walkable, p.x + dx, p.z + dz)) {
      p.x += dx;
      p.z += dz;
    } else if (inside(this.walkable, p.x + dx, p.z)) {
      p.x += dx;
    } else if (inside(this.walkable, p.x, p.z + dz)) {
      p.z += dz;
    }
    this.stand();
  }

  /** Eye level above the floor where you stand: down a stair, the floor drops under you. */
  private stand(): void {
    this.floor = this.floorAt?.(this.position.x, this.position.z) ?? this.floor;
    this.position.y = this.floor + EYE_HEIGHT;
  }

  private apply(): void {
    this.pitch = THREE.MathUtils.clamp(this.pitch, -1.45, 1.45);
    this.camera.position.copy(this.position);
    this.camera.rotation.set(this.pitch, this.yaw, 0);
  }

  private down(e: PointerEvent, surface: HTMLElement): void {
    if (e.button > 0 || this.paused) return; // left button, touch or pen only
    try {
      surface.setPointerCapture(e.pointerId); // keep receiving moves outside the canvas
    } catch {
      // Synthetic or already-released pointers can't be captured; dragging still works.
    }
    this.firstInput();
    const isTouch = e.pointerType === 'touch';
    if (isTouch && !this.stick && e.clientX < surface.clientWidth * 0.4) {
      this.stick = { id: e.pointerId, x0: e.clientX, y0: e.clientY, dx: 0, dy: 0 };
      this.stickEl.style.left = `${e.clientX}px`;
      this.stickEl.style.top = `${e.clientY}px`;
      this.stickEl.style.setProperty('--dx', '0px');
      this.stickEl.style.setProperty('--dy', '0px');
      this.stickEl.hidden = false;
    } else if (!this.look) {
      this.look = { id: e.pointerId, x: e.clientX, y: e.clientY };
    }
  }

  private move(e: PointerEvent): void {
    if (this.stick?.id === e.pointerId) {
      const dx = e.clientX - this.stick.x0;
      const dy = e.clientY - this.stick.y0;
      const scale = Math.min(1, JOYSTICK_RADIUS / Math.max(Math.hypot(dx, dy), 1e-6));
      this.stick.dx = dx * scale;
      this.stick.dy = dy * scale;
      this.stickEl.style.setProperty('--dx', `${this.stick.dx}px`);
      this.stickEl.style.setProperty('--dy', `${this.stick.dy}px`);
    } else if (this.look?.id === e.pointerId) {
      // Drag the world: moving the pointer right turns the view left, as in the prototype.
      this.yaw += (e.clientX - this.look.x) * LOOK_SPEED;
      this.pitch += (e.clientY - this.look.y) * LOOK_SPEED;
      this.look.x = e.clientX;
      this.look.y = e.clientY;
    }
  }

  private up(e: PointerEvent): void {
    if (this.stick?.id === e.pointerId) {
      this.stick = null;
      this.stickEl.hidden = true;
    }
    if (this.look?.id === e.pointerId) this.look = null;
  }

  private wheel(e: WheelEvent): void {
    e.preventDefault();
    this.step(-Math.sign(e.deltaY) * 0.4, 0);
    this.firstInput();
  }

  private firstInput(): void {
    this.onFirstInput?.();
    this.onFirstInput = null;
  }
}

function isTyping(target: EventTarget | null): boolean {
  return target instanceof HTMLInputElement || target instanceof HTMLSelectElement;
}
