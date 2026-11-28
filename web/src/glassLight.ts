// The reusable "lit by glass" material.
//
// Every surface asks, per pixel: "if I look toward the sun, do I see it through a window?"
// The ray from the surface point toward the sun is intersected with each window's wall
// plane, and the glass texture at that point colours the light (the prototype's through()).
// That gives exact coloured sun patches on any surface with no shadow maps.
//
// Columns inside the room are occluders: if the ray meets one before the glass, the point
// is in its shadow. The test is exact, so shadows are sharp and need no shadow maps.
//
// Light that isn't direct is approximated by two flat terms: sky light, and light
// bounced around the room, tinted by the average colour of the glass.
import * as THREE from 'three/webgpu';
import {
  dot,
  float,
  max,
  min,
  normalWorld,
  positionWorld,
  select,
  texture,
  uniform,
  vec2,
  vec3,
} from 'three/tsl';
import type { Node } from 'three/webgpu';

/** A wall plane from the manifest: wall point (x, y) is at origin + x·u + y·v. */
export interface WallPlane {
  origin: [number, number, number];
  u: [number, number, number];
  v: [number, number, number];
  normal: [number, number, number]; // u × v, pointing into the room
}

/** A round column standing on the floor: a vertical cylinder from y = 0 to `height`. */
export interface Column {
  center: [number, number]; // plan [x, z]
  radius: number; // the widest point; light is blocked by a cylinder this size
  height: number;
  asset?: string | null; // a generated mesh to draw instead of a plain cylinder
}

/** The glass rectangle in wall coordinates (metres). */
export interface PanelRect {
  x0: number;
  x1: number;
  y0: number;
  y1: number;
}

// Brightness of a surface facing the sun through clear glass, before tone mapping.
const DIRECT = 4;
// The share of that an open sky lets through (see Pane.setSky).
const SKY_SUN = 0.5;

/** One textured window pane: its uniforms can be updated when the glass changes. */
class Pane {
  readonly glass = texture(new THREE.Texture());
  readonly origin = uniform(new THREE.Vector3());
  readonly u = uniform(new THREE.Vector3(1, 0, 0));
  readonly v = uniform(new THREE.Vector3(0, 1, 0));
  readonly n = uniform(new THREE.Vector3(0, 0, 1));
  readonly rect = uniform(new THREE.Vector4(0, 1, 0, 1)); // x0, x1, y0, y1
  /** Linear average colour of the glass, weighted by coverage; drives the bounce light. */
  readonly average = new THREE.Color(0, 0, 0);
  coverage = 0;
  area = 0;
  readonly mesh: THREE.Mesh;
  /** An open top to the sky (a courtyard), not glass: it lets in plain sunlight and has no
   * visible pane. */
  sky = false;
  private readonly glow = uniform(1);

  constructor() {
    const mat = new THREE.MeshBasicNodeMaterial({ transparent: true, alphaTest: 0.5 });
    mat.colorNode = this.glass.rgb.mul(this.glow);
    mat.opacityNode = this.glass.a;
    // The glass texture is unlit; tone mapping still applies.
    this.mesh = new THREE.Mesh(new THREE.PlaneGeometry(1, 1), mat);
  }

  /** Light reaching point P from the sun through this pane (zero if none).
   * `mipLevel` samples a fixed, blurrier mip level instead of the usual filtered lookup;
   * needed inside loops (e.g. the light shafts), where the GPU can't pick a level itself. */
  through(
    sun: Node<'vec3'>,
    P: Node<'vec3'> = positionWorld,
    mipLevel?: number,
    occluders: Column[] = [],
  ): Node<'vec3'> {
    const toWall = dot(this.origin.sub(P), this.n).div(dot(sun, this.n));
    let visible: Node<'float'> = float(1);
    for (const c of occluders) visible = visible.mul(columnClear(P, sun, toWall, c));
    const q = P.add(sun.mul(toWall)).sub(this.origin);
    const x = dot(q, this.u);
    const y = dot(q, this.v);
    const r = this.rect;
    const uv = vec2(x.sub(r.x).div(r.y.sub(r.x)), y.sub(r.z).div(r.w.sub(r.z)));
    // Sample unconditionally, then mask: WGSL forbids filtered sampling inside an `if`.
    const lookup = this.glass.sample(uv.clamp(0, 1));
    const g = mipLevel === undefined ? lookup : lookup.level(float(mipLevel));
    const hit = dot(sun, this.n)
      .lessThan(-0.02) // sun is outside, in front of the glass
      .and(dot(P.sub(this.origin), this.n).greaterThan(-0.01)) // P is inside the room
      .and(uv.x.greaterThanEqual(0))
      .and(uv.x.lessThanEqual(1))
      .and(uv.y.greaterThanEqual(0))
      .and(uv.y.lessThanEqual(1));
    return select(hit, g.rgb.mul(g.a).mul(visible), vec3(0));
  }

  set(tex: THREE.Texture, rect: PanelRect, wall: WallPlane): void {
    this.glass.value = tex;
    this.rect.value.set(rect.x0, rect.x1, rect.y0, rect.y1);
    this.origin.value.fromArray(wall.origin);
    this.u.value.fromArray(wall.u);
    this.v.value.fromArray(wall.v);
    this.n.value.fromArray(wall.normal);
    this.area = (rect.x1 - rect.x0) * (rect.y1 - rect.y0);
    const [average, coverage] = averageColor(tex);
    this.average.copy(average);
    this.coverage = coverage;

    // Place the visible glass just inside the wall.
    const cx = (rect.x0 + rect.x1) / 2;
    const cy = (rect.y0 + rect.y1) / 2;
    const o = this.origin.value;
    const u = this.u.value;
    const v = this.v.value;
    const n = this.n.value;
    this.mesh.position.copy(o).addScaledVector(u, cx).addScaledVector(v, cy).addScaledVector(n, 0.02);
    this.mesh.quaternion.setFromRotationMatrix(new THREE.Matrix4().makeBasis(u, v, n));
    this.mesh.scale.set(rect.x1 - rect.x0, rect.y1 - rect.y0, 1);
  }

  /** Make this pane an open top to the sky: clear "glass" over `rect`. The brightness
   * scale for direct light (DIRECT) was set for sun through stained glass, which lets
   * through about half; open sky passes `SKY_SUN` of it, so a sunlit court isn't burnt
   * out under the same tone mapping. */
  setSky(rect: PanelRect, plane: WallPlane): void {
    const v = Math.round(SKY_SUN * 255);
    const clear = new THREE.DataTexture(new Uint8Array([v, v, v, 255]), 1, 1);
    clear.needsUpdate = true;
    this.glass.value = clear;
    this.rect.value.set(rect.x0, rect.x1, rect.y0, rect.y1);
    this.origin.value.fromArray(plane.origin);
    this.u.value.fromArray(plane.u);
    this.v.value.fromArray(plane.v);
    this.n.value.fromArray(plane.normal);
    this.area = (rect.x1 - rect.x0) * (rect.y1 - rect.y0);
    this.average.setRGB(SKY_SUN, SKY_SUN, SKY_SUN);
    this.coverage = 1;
    this.sky = true;
  }

  setGlow(sunDir: THREE.Vector3, strength: number): void {
    // Bright when the sun is in front of the glass; faintly visible at night.
    const facing = THREE.MathUtils.clamp(-sunDir.dot(this.n.value) * 2.5, 0, 1);
    this.glow.value = 0.25 + 1.6 * strength * facing;
  }
}

export class GlassLight {
  /** Unit vector toward the sun. */
  readonly sun = uniform(new THREE.Vector3(0, 1, 0));
  /** 0 at night, 1 in full sun. */
  readonly strength = uniform(1);
  /** Flat indirect light: sky plus bounce, before the per-normal weighting. */
  readonly sky = uniform(new THREE.Vector3(0.2, 0.2, 0.2)); // linear RGB
  readonly bounce = uniform(new THREE.Vector3(0, 0, 0));
  /** Average direction light travels as it enters through the glass (into the room). */
  readonly inward = uniform(new THREE.Vector3(0, 0, 1));
  readonly panes: Pane[];
  private readonly occluders: Column[];
  /** Outdoors the open sky lights everything far more than it does through windows. */
  private readonly skyScale: number;

  /** Columns are fixed when the shaders are built; their sizes become shader constants.
   * `outdoor` is for spaces open to the sky (courtyards). */
  constructor(paneCount: number, occluders: Column[] = [], outdoor = false) {
    this.panes = Array.from({ length: paneCount }, () => new Pane());
    this.occluders = occluders;
    this.skyScale = outdoor ? 2.5 : 1;
  }

  /** Sunlight arriving at point P through any pane, before N·L and sun strength. */
  throughAll(P: Node<'vec3'> = positionWorld, mipLevel?: number): Node<'vec3'> {
    let sum: Node<'vec3'> = vec3(0);
    for (const p of this.panes) sum = sum.add(p.through(this.sun, P, mipLevel, this.occluders));
    return sum;
  }

  /** Coloured direct sunlight arriving through all panes at this fragment, times N·L. */
  direct(): Node<'vec3'> {
    const sum = this.throughAll();
    const nDotL = max(dot(normalWorld, this.sun), 0);
    return sum.mul(nDotL).mul(this.strength).mul(DIRECT);
  }

  /** Indirect light. It enters through the glass, so surfaces facing the windows get more;
   * bounce comes mostly off the sunlit floor, so ceilings get more of that. */
  indirect(): Node<'vec3'> {
    // 1 facing the glass, 0.4 for the window wall itself (dim, as in real rooms).
    const towardGlass = dot(normalWorld, this.inward).mul(-0.3).add(0.7);
    const fromBelow = normalWorld.y.mul(-0.25).add(0.75); // floor 0.5, walls 0.75, ceiling 1
    return this.sky.add(this.bounce.mul(fromBelow)).mul(towardGlass);
  }

  /** The colour of a diffuse surface: `albedo` (a colour, or a node such as vertex
   * colours) times all light reaching it. */
  lit(albedo: THREE.Color | Node<'vec3'>): Node<'vec3'> {
    const base = albedo instanceof THREE.Color ? vec3(albedo.r, albedo.g, albedo.b) : albedo;
    return this.direct().add(this.indirect()).mul(base);
  }

  /** A material for any diffuse surface, lit by the glass (see `lit`). */
  material(
    albedo: THREE.Color | Node<'vec3'>,
    side: THREE.Side = THREE.FrontSide,
  ): THREE.MeshBasicNodeMaterial {
    const mat = new THREE.MeshBasicNodeMaterial({ side });
    mat.colorNode = this.lit(albedo);
    return mat;
  }

  /** Call when the sun moves. `daylight` (0–1) is how bright the sky is. */
  update(sunDir: THREE.Vector3, strength: number, daylight: number): void {
    this.sun.value.copy(sunDir);
    this.strength.value = strength;
    const s = (0.03 + 0.15 * daylight) * this.skyScale;
    this.sky.value.set(s * 0.9, s * 0.95, s * 1.1);
    // Bounce grows with how much sun the glass lets in, tinted by the glass colour.
    this.bounce.value.set(0, 0, 0);
    this.inward.value.set(0, 0, 0);
    for (const p of this.panes) {
      this.inward.value.add(p.n.value);
      p.setGlow(sunDir, strength);
      const facing = Math.max(-sunDir.dot(p.n.value), 0);
      // Through glass, bounce grows with how much glass there is. Under an open sky the
      // sunlit paving and walls bounce a fixed share back, however big the court.
      const k = p.sky ? 0.3 * strength * facing : 0.035 * strength * facing * p.coverage * p.area;
      // Half glass colour, half neutral: the light also bounces off pale stone.
      const grey = (p.average.r + p.average.g + p.average.b) / 3;
      this.bounce.value.x += (p.average.r + grey) * 0.5 * k;
      this.bounce.value.y += (p.average.g + grey) * 0.5 * k;
      this.bounce.value.z += (p.average.b + grey) * 0.5 * k;
    }
    if (this.inward.value.lengthSq() > 0) this.inward.value.normalize();
  }
}

/**
 * 1 if the ray from P toward the sun reaches the glass (at distance `tMax`) without
 * passing through column `c`, else 0. Seen from above, the column is a circle: solve
 * |P.xz + t·L.xz − centre|² = r² for the two crossings t1 ≤ t2, then check that part of
 * the ray inside the circle lies between the glass and P and within the column's height.
 */
function columnClear(P: Node<'vec3'>, L: Node<'vec3'>, tMax: Node<'float'>, c: Column): Node<'float'> {
  const dx = P.x.sub(c.center[0]);
  const dz = P.z.sub(c.center[1]);
  const a = max(L.x.mul(L.x).add(L.z.mul(L.z)), 1e-6);
  const halfB = dx.mul(L.x).add(dz.mul(L.z));
  const k = dx.mul(dx).add(dz.mul(dz)).sub(c.radius * c.radius);
  const disc = halfB.mul(halfB).sub(a.mul(k));
  const root = disc.max(0).sqrt();
  const t1 = halfB.negate().sub(root).div(a);
  const t2 = halfB.negate().add(root).div(a);
  const enter = max(t1, 0);
  const exit = min(t2, tMax);
  const yEnter = P.y.add(L.y.mul(enter));
  const yExit = P.y.add(L.y.mul(exit));
  const blocked = disc
    .greaterThan(0)
    .and(t2.greaterThan(1e-3)) // ignore the column's own surface on its sunlit side
    .and(enter.lessThan(exit))
    .and(min(yEnter, yExit).lessThan(c.height))
    .and(max(yEnter, yExit).greaterThan(0));
  return select(blocked, float(0), float(1));
}

/** Average linear colour of a texture (weighted by alpha) and the fraction that is glass. */
function averageColor(tex: THREE.Texture): [THREE.Color, number] {
  const img = tex.image as CanvasImageSource | undefined;
  const c = new THREE.Color(0, 0, 0);
  if (!img) return [c, 0];
  const w = 64;
  const h = 32;
  const ctx = new OffscreenCanvas(w, h).getContext('2d')!;
  ctx.drawImage(img, 0, 0, w, h);
  const px = ctx.getImageData(0, 0, w, h).data;
  const linear = new THREE.Color();
  let alpha = 0;
  for (let i = 0; i < px.length; i += 4) {
    const a = px[i + 3] / 255;
    linear.setRGB(px[i] / 255, px[i + 1] / 255, px[i + 2] / 255, THREE.SRGBColorSpace);
    c.r += linear.r * a;
    c.g += linear.g * a;
    c.b += linear.b * a;
    alpha += a;
  }
  if (alpha > 0) c.multiplyScalar(1 / alpha);
  return [c, alpha / (w * h)];
}
