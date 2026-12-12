// The drafting table's lamp (pl-0z9.10): a hanging fānūs whose glass is the last design drawn
// at the table. Its light on a surface is coloured by the glass the ray to the flame crosses,
// as the hub's shade does it: the rule is the core's (persia/lantern.py glass_at), held to it
// point by point (tests/test_lantern.py through tools/web_lantern.mjs). Its place, size and
// first glass come from the core, in the `drafting-lantern` asset's params.
import * as THREE from 'three/webgpu';
import { atan, cameraPosition, cos, dot, float, floor, Fn, fract, If, length, max, min, normalWorld, positionWorld, pow, select, sin, smoothstep, texture, uniform, uv, vec2, vec3, vec4 } from 'three/tsl';
import type { Node } from 'three/webgpu';
import { draw, type DraftingData, type Design } from './drafting';
import { inZoneBox, intoRoom } from './glassLight';

export const LANTERN_ASSET = 'drafting-lantern';

export interface LanternParams {
  flame: [number, number, number]; // the renderers' frame: x east, y up, z south
  radius: number; // the panes' corners from the axis, m
  glass: number; // the panes' height, m
  sides: number;
  pane_bottom: number; // the glass's foot, m above the floor
  cap: number;
  strip: [number, number]; // the glass strip, px: once round by the glass's height
  px_per_m: number;
  window_radius_px: number; // the windows' star size on the strip, at scale 1
  table_top: [number, number, number, number, number]; // x0, y, z0, x1, z1
}

type Kind = 'glass' | 'cap' | 'base';

/** Where the ray from the flame to `point` (this frame) leaves the lantern, as the core's
 * `glass_at`: the core works in the map frame (z north), so z is turned round first. */
export function glassAt(p: LanternParams, point: [number, number, number]): [Kind, number, number] | null {
  const [fx, fy, fz] = p.flame;
  const dx = point[0] - fx;
  const dy = point[1] - fy;
  const dz = -(point[2] - fz);
  const across = Math.hypot(dx, dz);
  if (across < 1e-6) {
    if (Math.abs(dy) < 1e-12) return null;
    return dy > 0 ? ['cap', 0, 1] : ['base', 0, 0];
  }
  const step = (2 * Math.PI) / p.sides;
  const apothem = p.radius * Math.cos(Math.PI / p.sides);
  const pane = 2 * p.radius * Math.sin(Math.PI / p.sides);
  const theta = ((Math.atan2(dz, dx) % (2 * Math.PI)) + 2 * Math.PI) % (2 * Math.PI);
  const k = Math.min(Math.floor(theta / step), p.sides - 1);
  const normal = (k + 0.5) * step;
  const t = apothem / (dx * Math.cos(normal) + dz * Math.sin(normal));
  const y = fy + t * dy;
  const top = p.pane_bottom + p.glass;
  if (y < p.pane_bottom) return ['base', 0, 0];
  if (y > top) {
    const lowest = Math.atan2(top - fy, apothem);
    const v = (Math.atan2(dy, across) - lowest) / (Math.PI / 2 - lowest);
    return ['cap', theta / (2 * Math.PI), Math.min(Math.max(v, 0), 1)];
  }
  const s = Math.hypot(t * dx - p.radius * Math.cos(k * step), t * dz - p.radius * Math.sin(k * step));
  return ['glass', (k + Math.min(s / pane, 1)) / p.sides, (y - p.pane_bottom) / p.glass];
}

/** The star radius to draw the strip at, for a design at scale 1: the windows' size, nudged
 * so a whole number of the tiling's repeats goes once round where its lattice has a vector
 * along x (the core's strip_radius); others close with one seam. */
export function stripRadius(data: DraftingData, p: LanternParams, d: Design): number {
  const scale = d.scale ?? 1;
  const radius = p.window_radius_px * scale;
  const tiling = data.tilings[d.tiling];
  if (!tiling || Math.abs(tiling.a[1]) > 1e-9) return radius / scale;
  const unit = Math.max(...tiling.shapes.map((s) => s.circumradius)); // the largest polygon at unit edge
  const period = Math.hypot(tiling.a[0], tiling.a[1]) * (radius / unit);
  const repeats = Math.max(1, Math.round(p.strip[0] / period));
  return (radius * p.strip[0]) / (repeats * period) / scale; // draw() multiplies by the scale
}

/** The design as the lantern's glass: a strip once round it, glass and lead. */
/** `t` made into the glass: read the way up the core writes it (top-left origin, as glTF's
 * own textures: not flipped on upload, or the panes and their light would show the design
 * upside down), sRGB, and wrapping once round. */
export function glassTexture(t: THREE.Texture): THREE.Texture {
  t.flipY = false;
  t.colorSpace = THREE.SRGBColorSpace;
  t.wrapS = THREE.RepeatWrapping;
  t.needsUpdate = true;
  return t;
}

export function drawStrip(data: DraftingData, d: Design, p: LanternParams): HTMLCanvasElement {
  const c = document.createElement('canvas');
  [c.width, c.height] = p.strip;
  draw(c.getContext('2d')!, data, { ...d, construction: false }, stripRadius(data, p, d), 1);
  return c;
}

// How brightly it burns: one of the hall's oil lamps (lamps.ts ENERGY) to start; the owner sets
// the level from pictures.
const UNITS = 1.257;
const ENERGY = 0.11 * UNITS;
const FLAME = new THREE.Color().setRGB(1.0, 0.62, 0.3, THREE.LinearSRGBColorSpace);
const GLOW = 0.6; // the panes' own glow, toward the eye
const HAZE = 0.0035;
const HAZE_RADIUS = 1.2;
const CAP_HOLES = 24; // round the cap, in three rings

export class Lantern {
  readonly level = uniform(1);
  readonly haze: THREE.Sprite;
  readonly params: LanternParams;
  private readonly zone: { x0: number; x1: number; z0: number; z1: number };
  private readonly glass: ReturnType<typeof texture>;
  private readonly flame: THREE.Vector3;

  constructor(params: LanternParams, strip: THREE.Texture, zone: { x0: number; x1: number; z0: number; z1: number }) {
    this.params = params;
    this.zone = zone;
    this.flame = new THREE.Vector3(...params.flame);
    this.glass = texture(strip);
    this.haze = this.makeHaze();
  }

  private colour(at: Node<'vec2'>): Node<'vec3'> {
    return (this.glass.sample(at) as unknown as Node<'vec4'>).rgb;
  }

  setGlass(strip: THREE.Texture): void {
    const old = this.glass.value;
    this.glass.value = strip;
    if (old !== strip) old.dispose();
  }

  /** The glass's colour where the ray from the flame along D (map frame: z north) leaves. */
  private tint(D: Node<'vec3'>): Node<'vec3'> {
    const p = this.params;
    const step = (2 * Math.PI) / p.sides;
    const apothem = p.radius * Math.cos(Math.PI / p.sides);
    const pane = 2 * p.radius * Math.sin(Math.PI / p.sides);
    const across = max(length(vec2(D.x, D.z)), 1e-6);
    const theta = fract(atan(D.z, D.x).div(2 * Math.PI)).mul(2 * Math.PI);
    const k = min(floor(theta.div(step)), p.sides - 1);
    const normal = k.add(0.5).mul(step);
    const t = float(apothem).div(max(D.x.mul(cos(normal)).add(D.z.mul(sin(normal))), 1e-6));
    const y = t.mul(D.y).add(this.flame.y);
    const top = p.pane_bottom + p.glass;
    const sx = t.mul(D.x).sub(cos(k.mul(step)).mul(p.radius));
    const sz = t.mul(D.z).sub(sin(k.mul(step)).mul(p.radius));
    const u = k.add(min(length(vec2(sx, sz)).div(pane), 1)).div(p.sides);
    const v = y.sub(p.pane_bottom).div(p.glass);
    const glass = this.colour(vec2(u, v.oneMinus()));
    // The cap: pierced with small round holes in three rings, else brass.
    const lowest = Math.atan2(top - this.flame.y, apothem);
    const cv = atan(D.y, across).sub(lowest).div(Math.PI / 2 - lowest).clamp(0, 1);
    const hu = fract(theta.div(2 * Math.PI).mul(CAP_HOLES)).sub(0.5);
    const hv = fract(cv.mul(3)).sub(0.5);
    const hole = smoothstep(0.2, 0.14, length(vec2(hu, hv.mul(0.7))));
    const cap = vec3(hole).mul(cv.lessThan(0.95).select(float(1), float(0)));
    return select(y.lessThan(p.pane_bottom), vec3(1), select(y.greaterThan(top), cap, glass));
  }

  /** 0 where the segment from P to the flame passes through the table's top. */
  private clearOfTable(P: Node<'vec3'>): Node<'float'> {
    const [x0, ty, z0, x1, z1] = this.params.table_top;
    const F = vec3(this.flame.x, this.flame.y, this.flame.z);
    const s = float(ty).sub(P.y).div(F.y.sub(P.y));
    const hit = P.add(F.sub(P).mul(s));
    const crosses = P.y.lessThan(ty - 0.005).and(s.greaterThan(0)).and(s.lessThan(1));
    const within = hit.x.greaterThan(x0).and(hit.x.lessThan(x1)).and(hit.z.greaterThan(z0)).and(hit.z.lessThan(z1));
    return select(crosses.and(within), float(0), float(1));
  }

  /** The lantern's light on this fragment, before its albedo. */
  light(): Node<'vec3'> {
    return Fn(() => {
      const sum = vec3(0).toVar();
      const P = intoRoom(positionWorld);
      If(inZoneBox(P, this.zone), () => {
        const F = vec3(this.flame.x, this.flame.y, this.flame.z);
        const to = F.sub(P).toVar();
        const d = max(to.length(), 0.05);
        const facing = dot(normalWorld, to.div(d));
        If(facing.greaterThan(0), () => {
          const D = vec3(P.x.sub(F.x), P.y.sub(F.y), F.z.sub(P.z)); // flame to P, z north
          const tint = this.tint(D);
          const lit = facing.mul(this.clearOfTable(P)).mul(ENERGY).div(d.mul(d)).mul(this.level);
          sum.assign(vec3(FLAME.r, FLAME.g, FLAME.b).mul(tint).mul(lit));
        });
      });
      return sum;
    })() as unknown as Node<'vec3'>;
  }

  /** The panes' own glow toward the eye: the glass lit from within. */
  panes(): Node<'vec3'> {
    const V = cameraPosition.sub(positionWorld).normalize();
    const heart = pow(max(dot(normalWorld, V), 0), 1.5);
    const glass = this.colour(uv());
    return glass.mul(vec3(FLAME.r, FLAME.g, FLAME.b)).mul(heart.mul(0.7).add(0.3)).mul(GLOW).mul(this.level);
  }

  private makeHaze(): THREE.Sprite {
    const mat = new THREE.SpriteNodeMaterial({ transparent: true, depthWrite: false, blending: THREE.AdditiveBlending });
    const r = uv().sub(0.5).length().mul(2);
    const glow = float(HAZE).div(r.mul(HAZE_RADIUS).add(0.08)).mul(smoothstep(0, 1, r.oneMinus()));
    mat.colorNode = vec4(vec3(FLAME.r, FLAME.g, FLAME.b).mul(glow).mul(this.level), 1);
    const s = new THREE.Sprite(mat);
    s.position.copy(this.flame);
    s.scale.setScalar(2 * HAZE_RADIUS);
    return s;
  }
}
