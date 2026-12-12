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
// bounced around the room, tinted by the average colour of the glass. Or, in a room with
// a bake (bakedLight.ts, ?bake=…), it is path-traced light stored in probes.
import * as THREE from 'three/webgpu';
import {
  abs,
  dFdx,
  dFdy,
  cameraPosition,
  Fn,
  If,
  atan,
  clamp,
  dot,
  faceDirection,
  float,
  frontFacing,
  max,
  min,
  mx_noise_float,
  normalize,
  normalWorld,
  positionWorld,
  floor,
  select,
  smoothstep,
  texture,
  uniform,
  vec2,
  vec3,
} from 'three/tsl';
import type { Node } from 'three/webgpu';
import type { BakedLight, BakedRoom } from './bakedLight';
import type { Lamps } from './lamps';
import type { Lantern } from './lantern';
import type { Night } from './moon';
import type { Clouds } from './clouds';

/** A wall plane from the manifest: wall point (x, y) is at origin + x·u + y·v. */
export interface WallPlane {
  origin: [number, number, number];
  u: [number, number, number];
  v: [number, number, number];
  normal: [number, number, number]; // u × v, pointing into the room
}

/** A room's footprint (an axis-aligned box in plan) and how much daylight reaches it
 * besides direct sun, relative to a glass-walled hall (1): its indirect light is scaled by
 * this, and the viewer's exposure adapts to it. */
export interface DaylightZone {
  x0: number;
  x1: number;
  z0: number;
  z1: number;
  daylight: number;
}

/** A round column standing on the floor: a vertical cylinder from `base` up `height`. */
export interface Column {
  center: [number, number]; // plan [x, z]
  radius: number; // the widest point; light is blocked by a cylinder this size
  height: number;
  base?: number; // the floor it stands on, m (0 if unset)
  asset?: string | null; // a generated mesh to draw instead of a plain cylinder
}

/** A tree's crown as the light trace sees it: an upright ellipsoid (`radius` across,
 * `halfHeight` up and down from `center`), stopping up to `density` of the sun, most where
 * the ray's path through it is longest (foliage thins toward the crown's edge). */
export interface Crown {
  center: [number, number, number];
  radius: number;
  halfHeight: number;
  density: number;
}

/** The trees of one bed, for the light trace: a ray from a point toward the sun is tested
 * against their bounding box `box` first, and only one passing through it tests the trees
 * (in a branch: the trees need no texture lookups, so the GPU can skip them). Without that
 * every pixel of a court tested every tree, and they cost more than the rest of its light. */
export interface Grove {
  box: Solid;
  crowns: Crown[];
  trunks: Column[];
}

/** Columns standing evenly spaced on a line parallel to a pane's wall (a row of a hall's
 * bays): the line is `axis` = `at`, the columns at `first + i·step` along the other plan
 * axis, i < `count`. A ray to the glass crosses the line once, so only the columns nearest
 * that crossing can stop it. */
interface ColumnRow {
  axis: 'x' | 'z';
  at: number;
  first: number;
  step: number;
  count: number;
  radius: number;
  height: number;
  base: number;
}

/** A box of building mass [x0, x1, y0, y1, z0, z1] (metres): what a room looks like from
 * outside, for the shadows buildings cast across a court onto another room's windows. */
export type Solid = [number, number, number, number, number, number];

/** The glass rectangle in wall coordinates (metres). */
export interface PanelRect {
  x0: number;
  x1: number;
  y0: number;
  y1: number;
}

// Glass shows its colour to whoever has the brighter light on its far side: by day that's
// people inside, at night people in the court (pl-7n6). From inside at night this much is left.
const NIGHT_GLASS = 0.08;
/** How brightly the rooms' lamps light the glass from within, as the court sees it at night: 1 by
 * day, the lamps' level (lamplight.ts) after dark. Set before `update`. */
export const litWithin = uniform(1);
// Brightness of a surface facing the sun through clear glass, before tone mapping.
const DIRECT = 4;
// The share of that an open sky lets through (see Pane.setSky).
const SKY_SUN = 0.5;
// How much of a sunlit court's bounce comes through an open doorway into a roofed room.
const COURT_FILL = 0.5;
// How much of a roofed room's bounce comes through a doorway into the next (a stair lit only
// from the rooms at its ends).
const DOOR_RELAY = 0.5;

/** One textured window pane: its uniforms can be updated when the glass changes. */
class Pane {
  orosi = false;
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
  /** An open doorway out to a sunlit court: besides the sun straight through it, the
   * court's sunlit paving and walls light the room through it. */
  doorway = false;
  /** Columns that can shade this pane's light: those in the room it opens into. Unset, all
   * of them. Fixed when the shaders are built (each one is a test per pixel). */
  occluders?: Column[];
  /** Trees that can shade it (all of them until assignRooms ties it to a room). */
  groves?: Grove[];
  /** Rows of columns parallel to its wall (see ColumnRow), tested in place of the columns
   * they hold: two tests a row however long the row is. */
  rows: ColumnRow[] = [];
  /** Buildings outside its wall that can shade it, each switched on only while the sun is
   * where it could (see GlassLight.update). */
  solids: Array<{ box: Solid; on: THREE.UniformNode<'float', number> }> = [];
  /** The room it opens into, as a plan box: its light falls only there. Rooms are lit
   * through their own openings, and nothing else stops a ray (walls don't cast shadows), so
   * without it the sun could reach a room through another room's window. Unset, anywhere. */
  within?: DaylightZone;
  /** Where it opens into a passage through a wall: the room beyond, lit too, and the wall's depth. */
  beyond?: { zone: DaylightZone; depth: number };
  /** 0 while the opening is shut (a closed door): no sun through it, no bounce. */
  readonly opened = uniform(1);
  /** Daylight through the glass, and sunlight scattering in it (see `setGlow`). */
  private readonly skyGlow = uniform(1);
  private readonly sunGlow = uniform(0);
  /** How much brighter than the sky's share a face behind the glass is in full sun. */
  private readonly faceSun = uniform(0);
  private readonly sun: Node<'vec3'>;

  constructor(sun: Node<'vec3'>) {
    this.sun = sun;
    const mat = new THREE.MeshBasicNodeMaterial({ transparent: true, alphaTest: 0.5, side: THREE.DoubleSide });
    mat.opacityNode = this.glass.a;
    this.mesh = new THREE.Mesh(new THREE.PlaneGeometry(1, 1), mat);
    this.lightGlass();
  }

  /** How bright the glass looks from inside: it shows the light behind it, per pixel.
   * Along the view, past the glass, the nearest building face or the ground, if any, else
   * the sky: a face is lit by the sky (a share of it) and by the sun if it faces the sun and
   * no building shades it.
   * Plus the sun scattering in the glass itself, only where the sun reaches the pane (not
   * where a building shades it). Uses the pane's buildings (`solids`): call again once
   * they're set. */
  lightGlass(): void {
    const P = positionWorld;
    const view = normalize(P.sub(cameraPosition));
    const toWall = (L: Node<'vec3'>) => max(dot(this.origin.sub(P), this.n).div(dot(L, this.n)), 0);
    const tView = toWall(view);
    const tSun = toWall(this.sun);
    // The ground (y = 0) where the view goes down; then any nearer building face.
    const groundT = select(view.y.lessThan(-0.01), P.y.negate().div(min(view.y, -0.01)), float(1e6));
    let best: Node<'float'> = select(groundT.greaterThan(tView), groundT, float(1e6));
    let normal: Node<'vec3'> = vec3(0, 1, 0);
    let sunClear: Node<'float'> = float(1);
    for (const { box, on } of this.solids) {
      const hit = solidHit(P, view, tView, box);
      const nearer = hit.t.lessThan(best);
      best = select(nearer, hit.t, best);
      normal = select(nearer, hit.normal, normal);
      sunClear = sunClear.mul(select(on.greaterThan(0.5), solidClear(P, this.sun, tSun, box), float(1)));
    }
    // The sun on that face, unless another building shades it there.
    const seen = P.add(view.mul(min(best, 1e3))).add(normal.mul(0.02));
    let shade: Node<'float'> = float(1);
    for (const { box } of this.solids) shade = shade.mul(solidClear(seen, this.sun, float(0), box));
    const sunOnFace = max(dot(normal, this.sun), 0).mul(this.faceSun).mul(shade);
    const behind = select(best.lessThan(1e5), sunOnFace.add(0.4), float(1));
    const glow = this.skyGlow.mul(behind).add(this.sunGlow.mul(sunClear));
    // Two-sided: from outside (a courtyard) the glass is seen too, dark against the
    // daylight rather than glowing, since the sun is on your side of it.
    const mat = this.mesh.material as THREE.MeshBasicNodeMaterial;
    mat.colorNode = select(frontFacing, this.glass.rgb.mul(glow), this.glass.rgb.mul(litWithin.mul(0.3)));
    mat.needsUpdate = true;
  }

  /** Whether P is in a room this pane lights. */
  lights(P: Node<'vec3'>): Node<'bool'> {
    const inside = inZoneBox(P, this.within!);
    return this.beyond ? inside.or(inZoneBox(P, this.beyond.zone)) : inside;
  }

  /** Light reaching point P from the sun through this pane (zero if none).
   * `mipLevel` samples a fixed, blurrier mip level instead of the usual filtered lookup;
   * needed inside loops (e.g. the light shafts), where the GPU can't pick a level itself. */
  through(
    sun: Node<'vec3'>,
    P: Node<'vec3'> = positionWorld,
    mipLevel?: number,
    occluders: Column[] = [],
    groves: Grove[] = [],
  ): Node<'vec3'> {
    const toWall = dot(this.origin.sub(P), this.n).div(dot(sun, this.n));
    let visible: Node<'float'> = float(1);
    for (const c of occluders) visible = visible.mul(columnClear(P, sun, toWall, c));
    for (const g of groves) visible = visible.mul(groveClear(P, sun, toWall, g));
    for (const row of this.rows) visible = visible.mul(rowClear(P, sun, toWall, row));
    // (Branching these by room and by on/off was tried: no faster, see docs/performance.md.)
    for (const { box, on } of this.solids) {
      visible = visible.mul(select(on.greaterThan(0.5), solidClear(P, sun, toWall, box), float(1)));
    }
    const q = P.add(sun.mul(toWall)).sub(this.origin);
    const x = dot(q, this.u);
    const y = dot(q, this.v);
    const r = this.rect;
    const uv = vec2(x.sub(r.x).div(r.y.sub(r.x)), y.sub(r.z).div(r.w.sub(r.z)));
    // Sample unconditionally, then mask: WGSL forbids filtered sampling inside an `if`.
    // (Branching on the hit in the shafts was tried: no faster, as in a glass-walled hall
    // nearly every ray reaches the panel.)
    const lookup = this.glass.sample(uv.clamp(0, 1));
    let g = mipLevel === undefined ? lookup : lookup.level(float(mipLevel));
    if (this.orosi && mipLevel === undefined) {
      // The solar disc covers more glass as the ray gets longer. Match Godot
      // and keep the screen pixel footprint when it is already wider.
      const diameter = toWall.mul(THREE.MathUtils.degToRad(0.53));
      const disc = vec2(diameter.div(r.y.sub(r.x)), diameter.div(r.w.sub(r.z)));
      const span = max(disc, max(abs(dFdx(uv)), abs(dFdy(uv))));
      g = lookup.grad(vec2(span.x, 0), vec2(0, span.y));
    }
    let hit = dot(sun, this.n)
      .lessThan(-0.02) // sun is outside, in front of the glass
      .and(dot(P.sub(this.origin), this.n).greaterThan(-0.01)) // P is inside the room
      .and(uv.x.greaterThanEqual(0))
      .and(uv.x.lessThanEqual(1))
      .and(uv.y.greaterThanEqual(0))
      .and(uv.y.lessThanEqual(1));
    if (this.within && !this.sky) {
      hit = hit.and(this.lights(intoRoom(P)));
    }
    // Through a passage: in the room beyond, the ray must clear the doorway's inner face too,
    // the same arch `depth` nearer.
    if (this.beyond) {
      const { depth } = this.beyond;
      const inner = q.sub(sun.mul(float(depth).div(max(dot(sun, this.n).negate(), 0.02))));
      const iuv = vec2(dot(inner, this.u).sub(r.x).div(r.y.sub(r.x)), dot(inner, this.v).sub(r.z).div(r.w.sub(r.z)));
      const at = this.glass.sample(iuv.clamp(0, 1));
      const open = (mipLevel === undefined ? at : at.level(float(mipLevel))).a;
      const inRect = iuv.x.greaterThanEqual(0).and(iuv.x.lessThanEqual(1)).and(iuv.y.greaterThanEqual(0)).and(iuv.y.lessThanEqual(1));
      const inPassage = dot(P.sub(this.origin), this.n).lessThan(depth);
      visible = visible.mul(select(inPassage, float(1), select(inRect, open, float(0))));
    }
    if (this.sky) {
      // An open top lights only its own court: P must stand under it. (A window's wall
      // already bounds its room; a sky plane at wall height doesn't.) A wall shared with
      // the next room lies on the opening's very edge, so test a point a little into the
      // room the surface faces.
      const p = intoRoom(P).sub(this.origin);
      const px = dot(p, this.u);
      const py = dot(p, this.v);
      hit = hit.and(px.greaterThanEqual(r.x)).and(px.lessThanEqual(r.y));
      hit = hit.and(py.greaterThanEqual(r.z)).and(py.lessThanEqual(r.w));
    }
    return select(hit, g.rgb.mul(g.a).mul(visible).mul(this.opened), vec3(0));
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

  /** Make this pane a clear opening (no glass) over `rect`: an open doorway to the sky.
   * `outlines` (the opening's shape, wall coordinates) mask it, so the sun passes through
   * the arch and not through the solid corners of its bounding rectangle. */
  setClear(rect: PanelRect, plane: WallPlane, outlines: Array<Array<[number, number]>> = []): void {
    this.setSky(rect, plane);
    this.sky = false; // a doorway is bounded by its wall, like a window
    this.doorway = true;
    if (outlines.length === 0) return;
    const [mask, coverage] = openingMask(rect, outlines);
    this.glass.value = mask;
    this.coverage = coverage;
  }

  /** Make this pane an open top to the sky: clear "glass" over `rect`. Call before any
   * material is built: it changes the shader. The brightness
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

  /** Seen from inside. `faint` is what shows with no sun: see `NIGHT_GLASS`. */
  setGlow(sunDir: THREE.Vector3, strength: number, faint: number): void {
    // The sky through it by day; much brighter where the sun is in front of the glass and
    // reaches it.
    const facing = THREE.MathUtils.clamp(-sunDir.dot(this.n.value) * 2.5, 0, 1);
    // What's behind the glass dominates, as in the path tracer; real glass also scatters a
    // little of the sun on it.
    this.skyGlow.value = 0.25 * faint + 1.1 * strength;
    this.sunGlow.value = 0.35 * strength * facing;
    this.faceSun.value = 1.0 * strength;
  }
}

/** A dome's drum: a vertical cylinder whose ring of windows is one glass texture wrapped
 * round it (x round from +x toward +z, y up from the drum's foot; see core/dome.py). */
export interface DrumSpec {
  center: [number, number]; // plan [x, z]
  radius: number;
  y0: number; // the drum's foot and top, m
  y1: number;
}

/** The ring of windows as one pane. A ray from inside the drum toward the sun leaves the
 * cylinder at exactly one point; its angle round and its height index the glass texture,
 * so all the windows cost one lookup. */
class Drum {
  readonly glass = texture(new THREE.Texture());
  readonly average = new THREE.Color(0, 0, 0);
  coverage = 0;
  readonly mesh: THREE.Mesh;
  private readonly glow = uniform(1); // from outside
  private readonly glowInside = uniform(1);
  readonly spec: DrumSpec;

  constructor(spec: DrumSpec) {
    this.spec = spec;
    const mat = new THREE.MeshBasicNodeMaterial({ transparent: true, alphaTest: 0.5, side: THREE.DoubleSide });
    const [cx, cz] = spec.center;
    // The room below is the square round the drum's circle.
    const within = max(cameraPosition.x.sub(cx).abs(), cameraPosition.z.sub(cz).abs()).lessThan(spec.radius);
    mat.colorNode = this.glass.rgb.mul(select(within, this.glowInside, this.glow));
    mat.opacityNode = this.glass.a;
    this.mesh = new THREE.Mesh(ringGeometry(spec, 128), mat);
  }

  /** The area of the drum's wall, m² (times `coverage`: the windows). */
  get area(): number {
    return 2 * Math.PI * this.spec.radius * (this.spec.y1 - this.spec.y0);
  }

  set(tex: THREE.Texture): void {
    this.glass.value = tex;
    const [average, coverage] = averageColor(tex);
    this.average.copy(average);
    this.coverage = coverage;
  }

  through(sun: Node<'vec3'>, P: Node<'vec3'>, mipLevel?: number): Node<'vec3'> {
    const { center, radius: R, y0, y1 } = this.spec;
    const dx = P.x.sub(center[0]);
    const dz = P.z.sub(center[1]);
    const inside = intoRoom(P); // for the chamber test below: walls lie on its edge
    const a = max(sun.x.mul(sun.x).add(sun.z.mul(sun.z)), 1e-6);
    const halfB = dx.mul(sun.x).add(dz.mul(sun.z));
    const k = dx.mul(dx).add(dz.mul(dz)).sub(R * R);
    const disc = halfB.mul(halfB).sub(a.mul(k));
    const t = halfB.negate().add(disc.max(0).sqrt()).div(a); // the far crossing: the exit
    const ex = dx.add(sun.x.mul(t));
    const ez = dz.add(sun.z.mul(t));
    const h = P.y.add(sun.y.mul(t));
    const angle = atan(ez, ex); // −π…π, from +x toward +z
    const u = angle.div(2 * Math.PI).fract();
    const v = h.sub(y0).div(y1 - y0);
    const lookup = this.glass.sample(vec2(u, v.clamp(0, 1)));
    // In the air, blurrier than a wall's glass: its beams cross the whole room, and the steps
    // along a gaze are too far apart for its small pieces (they showed as a weave). On surfaces,
    // always sharp: the room is small enough that a pixel covers about a texel, and left to
    // choose, the GPU blurred to the average where the ring meets itself (a dotted line).
    const g = lookup.level(float(mipLevel === undefined ? 0 : mipLevel + 2));
    const hit = disc
      .greaterThan(0)
      .and(t.greaterThan(0))
      .and(v.greaterThanEqual(0))
      .and(v.lessThanEqual(1))
      // Only inside the chamber below: its square plan (half-width R) holds the drum.
      .and(inside.x.sub(center[0]).abs().lessThanEqual(R))
      .and(inside.z.sub(center[1]).abs().lessThanEqual(R));
    return select(hit, g.rgb.mul(g.a), vec3(0));
  }

  setGlow(strength: number, eyes: number, faint: number): void {
    this.glow.value = (0.3 * litWithin.value) / eyes + 1.3 * strength; // some window always faces the sun
    this.glowInside.value = 0.3 * faint + 1.3 * strength;
  }
}

/** For tests of which room a surface point is in: a point 5 cm along the surface's normal,
 * into the room it faces. Walls between rooms lie exactly on rooms' edges, where such
 * tests would flip along triangle edges. Light shafts sample the air, not surfaces, so
 * there it's P itself. */
export function intoRoom(P: Node<'vec3'>): Node<'vec3'> {
  return P === positionWorld ? P.add(normalWorld.mul(0.05)) : P;
}

/** Room boxes are tested this much larger. A surface point is moved 5 cm into its room
 * (`intoRoom`), but in a corner, or on a doorway's jamb, it still lies on another wall's
 * plane, the box's edge, and fell outside every box by rounding: lit as out in the open,
 * dashed bright lines up the corners of dim rooms (pl-4b7). 2 cm takes it in, and less than
 * the 5 cm keeps a wall's outer face (moved 5 cm out) outside. */
const ZONE_SLACK = 0.02;

/** Whether P is in the box, in plan, with the slack. */
export function inZoneBox(P: Node<'vec3'>, b: { x0: number; x1: number; z0: number; z1: number }): Node<'bool'> {
  const e = ZONE_SLACK;
  return P.x.greaterThanEqual(b.x0 - e).and(P.x.lessThanEqual(b.x1 + e)).and(P.z.greaterThanEqual(b.z0 - e)).and(P.z.lessThanEqual(b.z1 + e));
}

/** An open-ended cylinder for the drum's glass, with UVs in the drum's convention. */
function ringGeometry({ center, radius, y0, y1 }: DrumSpec, segments: number): THREE.BufferGeometry {
  const pos: number[] = [];
  const uv: number[] = [];
  const index: number[] = [];
  const r = radius - 0.03; // just inside the drum's wall
  for (let i = 0; i <= segments; i++) {
    const t = (i / segments) * 2 * Math.PI;
    const x = center[0] + r * Math.cos(t);
    const z = center[1] + r * Math.sin(t);
    pos.push(x, y0, z, x, y1, z);
    uv.push(i / segments, 0, i / segments, 1);
    if (i < segments) {
      const a = 2 * i;
      index.push(a, a + 1, a + 2, a + 1, a + 3, a + 2);
    }
  }
  const g = new THREE.BufferGeometry();
  g.setAttribute('position', new THREE.Float32BufferAttribute(pos, 3));
  g.setAttribute('uv', new THREE.Float32BufferAttribute(uv, 2));
  g.setIndex(index);
  return g;
}

export class GlassLight {
  /** Unit vector toward the sun. */
  readonly sun = uniform(new THREE.Vector3(0, 1, 0));
  /** 0 at night, 1 in full sun. */
  readonly strength = uniform(1);
  /** The key light's colour: white for the sun, cool for the moon (moon.ts, pl-2rl.3). */
  readonly tint = uniform(new THREE.Vector3(1, 1, 1));
  /** Flat indirect light: sky plus bounce, before the per-normal weighting. */
  readonly sky = uniform(new THREE.Vector3(0.2, 0.2, 0.2)); // linear RGB
  /** Bounce and the direction light enters, outside every zone (a single-room space). */
  readonly bounce = uniform(new THREE.Vector3(0, 0, 0));
  readonly inward = uniform(new THREE.Vector3(0, 0, 1));
  /** The daylight zone the eye is in (−1: none); set each frame (main.ts). */
  readonly eyeZone = uniform(-1);
  readonly panes: Pane[];
  readonly drums: Drum[];
  private readonly occluders: Column[];
  private readonly groves: Grove[];
  /** Each room's own bounce and entering direction: light bounced in one room stays there. */
  private readonly zones: Array<
    DaylightZone & {
      bounce: THREE.UniformNode<'vec3', THREE.Vector3>;
      inward: THREE.UniformNode<'vec3', THREE.Vector3>;
    }
  >;

  /** Doorways between roofed rooms: each passes some of the bounce of the room behind it
   * into the room its plane faces. */
  private readonly relays: Array<{ plane: WallPlane }>;
  /** Building mass (Layout.massing in the core): the shadows cast from outside a room. */
  private readonly massing: Solid[];
  /** Path-traced indirect light for the roofed rooms (?bake=…), replacing the flat terms in
   * each baked room (see `useBake`). */
  private clouds: Clouds | null = null;
  private lamps: Lamps | null = null;
  private lantern: Lantern | null = null;
  private baked: {
    light: BakedLight;
    rooms: Array<{ grid: BakedRoom; zone: DaylightZone; floor: number; top: number }>;
  } | null = null;

  /** Columns and zones are fixed when the shaders are built; they become shader constants.
   * `zones` give each room its own indirect light (see DaylightZone); `relays` are the
   * doorways between roofed rooms (see `innerDoors` in layout.ts). */
  constructor(
    paneCount: number,
    occluders: Column[] = [],
    zones: DaylightZone[] = [],
    drums: DrumSpec[] = [],
    relays: Array<{ plane: WallPlane }> = [],
    massing: Solid[] = [],
    groves: Grove[] = [],
  ) {
    this.groves = groves;
    this.relays = relays;
    this.massing = massing;
    this.panes = Array.from({ length: paneCount }, () => new Pane(this.sun));
    this.drums = drums.map((d) => new Drum(d));
    this.occluders = occluders;
    this.zones = zones.map((z) => ({
      ...z,
      bounce: uniform(new THREE.Vector3()),
      inward: uniform(new THREE.Vector3(0, 0, 1)),
    }));
  }

  /** Sunlight arriving at point P through any pane, before N·L and sun strength.
   * `sky: false` leaves out open tops (for the light shafts: under an open sky all the
   * air is sunlit, and the beams would be a uniform haze). */
  throughAll(P: Node<'vec3'> = positionWorld, mipLevel?: number, sky = true): Node<'vec3'> {
    if (mipLevel === undefined) {
      // On surfaces every pane is traced: filtered texture lookups can't sit in a branch.
      let sum: Node<'vec3'> = vec3(0);
      for (const p of this.panes) {
        if (sky || !p.sky) sum = sum.add(p.through(this.sun, P, mipLevel, p.occluders ?? this.occluders, p.groves ?? this.groves));
      }
      for (const d of this.drums) sum = sum.add(d.through(this.sun, P, mipLevel));
      return sum;
    }
    // With a fixed mip level (in a shader function: the light shafts' march) they can, so
    // each sample traces only the panes, and tests only the columns, of the room it's in.
    const sum = vec3(0).toVar();
    const inBox = (b: { x0: number; x1: number; z0: number; z1: number }) => inZoneBox(P, b);
    for (const p of this.panes) {
      if (!sky && p.sky) continue;
      const add = () => {
        sum.addAssign(p.through(this.sun, P, mipLevel, p.occluders ?? this.occluders, p.groves ?? this.groves));
      };
      if (p.within) If(p.lights(P), add);
      else add();
    }
    for (const d of this.drums) {
      const [cx, cz] = d.spec.center;
      const R = d.spec.radius;
      If(inBox({ x0: cx - R, x1: cx + R, z0: cz - R, z1: cz + R }), () => {
        sum.addAssign(d.through(this.sun, P, mipLevel));
      });
    }
    return sum;
  }

  /** Tie each pane to the room it opens into: it lights only that room, and only that
   * room's columns shade it. `planes[i]` is pane i's plane (known before its glass loads).
   * Call before any material is built. */
  assignRooms(planes: WallPlane[]): void {
    const zoneOf = (x: number, z: number) => this.zoneAt(x, z);
    planes.forEach((plane, i) => {
      const [ox, , oz] = plane.origin;
      const [nx, , nz] = plane.normal;
      const zone = zoneOf(ox + 0.5 * nx, oz + 0.5 * nz);
      if (zone < 0) return; // outside every room: anywhere, and all the columns
      const pane = this.panes[i];
      pane.within = this.zones[zone];
      const mine = this.occluders.filter((c) => zoneOf(c.center[0], c.center[1]) === zone);
      // In a wall facing along x or z, columns in rows parallel to it are tested by row.
      const axis = Math.abs(nx) > 0.999 ? 'x' : Math.abs(nz) > 0.999 ? 'z' : null;
      const { rows, rest } = axis ? columnRows(mine, axis) : { rows: [], rest: mine };
      pane.rows = rows;
      pane.occluders = rest;
      pane.groves = this.groves.filter((g) => zoneOf((g.box[0] + g.box[1]) / 2, (g.box[4] + g.box[5]) / 2) === zone);
      // Buildings that stand at least partly outside the pane's wall can shade it.
      pane.solids = this.massing
        .filter((b) => corners(b).some(([x, y, z]) => (x - ox) * nx + (y - plane.origin[1]) * plane.normal[1] + (z - oz) * nz < -0.01))
        .map((box) => ({ box, on: uniform(1) }));
      pane.lightGlass();
    });
  }

  /** Sunlight arriving at P through pane `i` alone, before N·L and sun strength. */
  throughPane(i: number, P: Node<'vec3'> = positionWorld): Node<'vec3'> {
    const p = this.panes[i];
    return p.through(this.sun, P, undefined, p.occluders ?? this.occluders, p.groves ?? this.groves);
  }

  /** Index of the zone whose box holds plan point (x, z), or -1. */
  zoneAt(x: number, z: number): number {
    return this.zones.findIndex((q) => x >= q.x0 && x <= q.x1 && z >= q.z0 && z <= q.z1);
  }

  /** The daylight factor of the zone the camera (or any point) is in: 1 outside them. */
  daylightAt(x: number, z: number): number {
    const i = this.zoneAt(x, z);
    return i < 0 ? 1 : this.zones[i].daylight;
  }

  /** Coloured direct sunlight arriving through all panes at this fragment, times N·L, and
   * the share the clouds let through along its way (pl-2rl.1). */
  direct(): Node<'vec3'> {
    const sum = this.throughAll();
    const nDotL = max(dot(normalWorld, this.sun), 0);
    return sum.mul(nDotL).mul(this.strength).mul(DIRECT).mul(this.cloudShare(positionWorld)).mul(this.tint);
  }

  /** The clouds over the courts (clouds.ts): call before any material is built. */
  useClouds(clouds: Clouds): void {
    this.clouds = clouds;
  }

  /** Their light on this fragment; `bounced`: see Lamps.light. */
  lamplight(bounced?: Node<'float'>): Node<'vec3'> {
    const lamps = this.lamps ? this.lamps.light(bounced) : vec3(0);
    return this.lantern ? lamps.add(this.lantern.light()) : lamps;
  }

  /** The drafting table's lamp (lantern.ts), lit day and night: call before any material is
   * built. */
  useLantern(lantern: Lantern): void {
    this.lantern = lantern;
  }

  /** The box of the zone holding plan point (x, z), or null. */
  zoneBoxAt(x: number, z: number): { x0: number; x1: number; z0: number; z1: number } | null {
    const i = this.zoneAt(x, z);
    return i < 0 ? null : { x0: this.zones[i].x0, x1: this.zones[i].x1, z0: this.zones[i].z0, z1: this.zones[i].z1 };
  }

  /** The rooms' lamps, lit after dark (lamps.ts): call before any material is built. */
  useLamps(lamps: Lamps): void {
    this.lamps = lamps;
  }

  /** The sun's share reaching P under the clouds (1 with none). */
  private cloudShare(P: Node<'vec3'>): Node<'float'> {
    return this.clouds ? this.clouds.sunShare(P, this.sun) : float(1);
  }

  /** Indirect light. It enters through the glass, so surfaces facing the windows get more;
   * bounce comes mostly off the sunlit floor, so ceilings get more of that. Each room
   * (zone) has its own bounce, entering direction and daylight factor. */
  indirect(surface: Node<'vec3'> = positionWorld): Node<'vec3'> {
    return Fn(() => this.indirectIn(surface))() as unknown as Node<'vec3'>;
  }

  /** Rooms are tested one after another, the last that fits winning. A chain of `select`s
   * nests each room inside the one before, and the tenth nearly doubled the WebGL 2
   * fallback's first load (pl-g4d). Call inside an Fn. */
  private indirectIn(surface: Node<'vec3'>): Node<'vec3'> {
    const P = intoRoom(surface).toVar(); // walls between rooms lie on the zones' edges
    const bounce = vec3(this.bounce).toVar();
    const inward = vec3(this.inward).toVar();
    const daylight = float(1).toVar();
    for (const z of this.zones) {
      If(inZoneBox(P, z), () => {
        bounce.assign(z.bounce);
        inward.assign(z.inward);
        daylight.assign(z.daylight);
      });
    }
    // 1 facing the glass, 0.4 for the window wall itself (dim, as in real rooms).
    const towardGlass = dot(normalWorld, inward).mul(-0.3).add(0.7);
    const fromBelow = normalWorld.y.mul(-0.25).add(0.75); // floor 0.5, walls 0.75, ceiling 1
    const flat = this.sky.add(bounce.mul(fromBelow)).mul(towardGlass).mul(daylight);
    if (!this.baked) return flat;
    // Which baked room the surface is in: its zone in plan (niches included), between its
    // floor and a little above its height (vault crowns above the probes read the top
    // ones: the lookup clamps to the room's grid).
    const { light, rooms } = this.baked;
    const inBaked = float(0).toVar(); // 1 inside any baked room
    const origin = vec3(0).toVar();
    const size = vec3(1).toVar();
    const offset = vec3(0).toVar();
    for (const { grid, zone: z, floor: y0, top } of rooms) {
      const inside = inZoneBox(P, z)
        .and(P.y.greaterThanEqual(y0 - 0.05))
        .and(P.y.lessThanEqual(top));
      If(inside, () => {
        inBaked.assign(1);
        origin.assign(vec3(...grid.origin));
        size.assign(vec3(...grid.size));
        offset.assign(vec3(...grid.offset));
      });
    }
    // The bake holds E/π for its sun (W/m²; Cycles' diffuse "light", what multiplies albedo),
    // already scaled by the sun's strength and the sky's brightness. Here a sun that strong,
    // unobstructed, lights a white surface DIRECT × SKY_SUN, so π × that / its W/m² turns the
    // bake into this viewer's units and keeps the path tracer's bounce-to-sun ratio.
    const baked = light.light(origin, size, offset, surface).mul((Math.PI * DIRECT * SKY_SUN) / light.meta.sun);
    return select(inBaked.greaterThan(0.5), baked, flat);
  }

  /** Light the baked rooms with path-traced indirect light: for each, its grid in the bake,
   * its zone (one of those given to the constructor), floor and the height its bake covers
   * to. Call before any material is built. */
  useBake(light: BakedLight, rooms: Array<{ grid: BakedRoom; zone: DaylightZone; floor: number; top: number }>): void {
    this.baked = { light, rooms };
  }

  /** The colour of a diffuse surface: `albedo` (a colour, or a node such as vertex
   * colours) times all light reaching it. */
  lit(albedo: THREE.Color | Node<'vec3'>): Node<'vec3'> {
    const base = albedo instanceof THREE.Color ? vec3(albedo.r, albedo.g, albedo.b) : albedo;
    return this.direct().add(this.indirect()).add(this.lamplight()).mul(base);
  }

  /** Light on a surface out in the open, facing `N`: the sun, unobstructed, and the sky and
   * the open court's bounce. For the outside of a shell that closes a room (the dome). */
  outdoors(N: Node<'vec3'>): Node<'vec3'> {
    const sun = max(dot(N, this.sun), 0).mul(this.strength).mul(DIRECT).mul(this.cloudShare(positionWorld)).mul(this.tint);
    const open = this.zones.reduce<(typeof this.zones)[number] | null>((a, z) => (!a || z.daylight > a.daylight ? z : a), null);
    const bounce = open ? open.bounce : this.bounce;
    const fromBelow = N.y.mul(-0.25).add(0.75);
    return vec3(sun).add(this.sky.add(bounce.mul(fromBelow)));
  }

  /** The index of the daylight zone holding P (−1: none), as a float. */
  zoneOf(P: Node<'vec3'> = positionWorld): Node<'float'> {
    return Fn(() => {
      const index = float(-1).toVar();
      this.zones.forEach((z, i) => {
        If(inZoneBox(P, z), () => {
          index.assign(i);
        });
      });
      return index;
    })() as unknown as Node<'float'>;
  }

  /** Like `material`, drawn on both sides, for a shell that closes a room (the dome, the
   * vaults): its back face seen from outside that room is its outside, lit as out in the
   * open (pl-8fc: the dome drew black from the court); seen from inside the same room (an
   * open arch's far side) it's lit by the room, as any surface is. */
  shellMaterial(albedo: Node<'vec3'>): THREE.MeshBasicNodeMaterial {
    const mat = new THREE.MeshBasicNodeMaterial({ side: THREE.DoubleSide });
    const outside = frontFacing.not().and(this.zoneOf().notEqual(this.eyeZone));
    const N = normalWorld.mul(faceDirection); // toward the eye on either side
    mat.colorNode = select(outside, this.outdoors(N).mul(albedo), this.lit(albedo));
    return mat;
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

  /** Call when the sun moves. `daylight` (0–1) is how bright the sky is; `cloud` (0–1) the
   * sun's share where you stand under the clouds, which dims the bounce and the glass's glow
   * (the direct sun is shaded by the clouds per point); `tonight` the night's own light
   * (moon.ts), seen by wider eyes, so the glass's faint glow is dimmed to look the same. */
  update(sunDir: THREE.Vector3, sunStrength: number, daylight: number, cloud = 1, tonight: Night | null = null): void {
    this.sun.value.copy(sunDir);
    this.strength.value = sunStrength;
    const strength = sunStrength * cloud;
    const eyes = tonight?.eyes ?? 1;
    const faint = (1 - (1 - NIGHT_GLASS) * (tonight?.stars ?? 0)) / eyes;
    const s = 0.03 * (1 - (tonight?.stars ?? 0)) + 0.15 * daylight;
    const [r, g, b] = tonight?.sky ?? [0, 0, 0];
    this.sky.value.set(s * 0.9 + r, s * 0.95 + g, s * 1.1 + b);
    // Bounce grows with how much sun the glass lets in, tinted by the glass colour. It goes
    // to the room the pane opens into: the zone just inside it.
    const targets = [{ bounce: this.bounce.value, inward: this.inward.value }, ...this.zones.map((z) => ({ bounce: z.bounce.value, inward: z.inward.value }))];
    for (const t of targets) {
      t.bounce.set(0, 0, 0);
      t.inward.set(0, 0, 0);
    }
    const inside = new THREE.Vector3();
    for (const p of this.panes) {
      p.setGlow(sunDir, strength, faint);
      if (p.opened.value < 0.5) continue; // a shut door lets nothing through
      inside.copy(p.origin.value).addScaledVector(p.n.value, 0.5);
      const t = targets[this.zoneAt(inside.x, inside.z) + 1];
      t.inward.add(p.n.value);
      const facing = Math.max(-sunDir.dot(p.n.value), 0);
      // Through glass, bounce grows with how much glass there is. Under an open sky the
      // sunlit paving and walls bounce a fixed share back, however big the court.
      const k = p.sky ? 0.3 * strength * facing : 0.035 * strength * facing * p.coverage * p.area;
      // A doorway also passes light off the sunlit court, whichever way the sun is: a share
      // of the court's own bounce (which grows with the sun's height), warm off the paving.
      if (p.doorway) {
        const court = COURT_FILL * 0.3 * strength * Math.max(sunDir.y, 0);
        t.bounce.x += court;
        t.bounce.y += court * 0.94;
        t.bounce.z += court * 0.84;
      }
      // Half glass colour, half neutral: the light also bounces off pale stone.
      const grey = (p.average.r + p.average.g + p.average.b) / 3;
      t.bounce.x += (p.average.r + grey) * 0.5 * k;
      t.bounce.y += (p.average.g + grey) * 0.5 * k;
      t.bounce.z += (p.average.b + grey) * 0.5 * k;
    }
    // A drum's light comes in from high all round: its bounce is a share of the sun the
    // windows let in, entering downward.
    for (const d of this.drums) {
      d.setGlow(strength, eyes, faint);
      const t = targets[this.zoneAt(d.spec.center[0], d.spec.center[1]) + 1];
      t.inward.y -= 1;
      const k = 0.035 * strength * Math.max(sunDir.y, 0) * 0.5 * d.coverage * d.area;
      const grey = (d.average.r + d.average.g + d.average.b) / 3;
      t.bounce.x += (d.average.r + grey) * 0.5 * k;
      t.bounce.y += (d.average.g + grey) * 0.5 * k;
      t.bounce.z += (d.average.b + grey) * 0.5 * k;
    }
    // Through doorways between roofed rooms, a share of each room's bounce (as it stands
    // before this: one step) reaches the next. A room with no openings of its own to the
    // daylight (a stair) takes its light's direction from them, from the brighter side most.
    const own = targets.map((t) => ({ bounce: t.bounce.clone(), lit: t.inward.lengthSq() > 0 }));
    for (const { plane } of this.relays) {
      const [ox, , oz] = plane.origin;
      const [nx, ny, nz] = plane.normal;
      const to = this.zoneAt(ox + 0.5 * nx, oz + 0.5 * nz) + 1;
      const from = this.zoneAt(ox - 0.5 * nx, oz - 0.5 * nz) + 1;
      if (to === from) continue;
      const passed = own[from].bounce.clone().multiplyScalar(DOOR_RELAY);
      targets[to].bounce.add(passed);
      if (!own[to].lit) targets[to].inward.add(new THREE.Vector3(nx, ny, nz).multiplyScalar(passed.length()));
    }
    for (const t of targets) if (t.inward.lengthSq() > 0) t.inward.normalize();

    // Each building is tested only while the sun is where it could shade the pane: when the
    // pane's room, swept toward the sun, reaches it.
    for (const p of this.panes) {
      const room = p.within;
      for (const s of p.solids) {
        s.on.value = !room || sweepReaches(room, sunDir, s.box) ? 1 : 0;
      }
    }
  }
}

/** The eight corners of a box. */
function corners([x0, x1, y0, y1, z0, z1]: Solid): Array<[number, number, number]> {
  const out: Array<[number, number, number]> = [];
  for (const x of [x0, x1]) for (const y of [y0, y1]) for (const z of [z0, z1]) out.push([x, y, z]);
  return out;
}

/** Can a ray from somewhere in `room` (a plan box; any height from below ground to well above
 * the roofs) toward the sun reach box `b`? The two boxes' overlap along each axis, as the
 * room slides along the sun's direction: an interval of distances per axis, all of which
 * must meet beyond zero. */
function sweepReaches(room: DaylightZone, sun: THREE.Vector3, b: Solid): boolean {
  const r: Array<[number, number]> = [[room.x0, room.x1], [-5, 40], [room.z0, room.z1]];
  const box: Array<[number, number]> = [[b[0], b[1]], [b[2], b[3]], [b[4], b[5]]];
  const dir = [sun.x, sun.y, sun.z];
  let lo = 0;
  let hi = Infinity;
  for (let k = 0; k < 3; k++) {
    const [r0, r1] = r[k];
    const [b0, b1] = box[k];
    if (Math.abs(dir[k]) < 1e-9) {
      if (r1 < b0 || r0 > b1) return false;
      continue;
    }
    const t1 = (b0 - r1) / dir[k];
    const t2 = (b1 - r0) / dir[k];
    lo = Math.max(lo, Math.min(t1, t2));
    hi = Math.min(hi, Math.max(t1, t2));
  }
  return lo < hi;
}

/** 1 if the ray from P toward the sun is clear of box `b` beyond the pane (at distance
 * `tWall`), else 0. The slab test: the ray is inside the box between `enter` and `leave`;
 * it's blocked if it's still inside after leaving the room through the pane (so the room's
 * own box, behind the pane, never counts). */
function solidClear(P: Node<'vec3'>, L: Node<'vec3'>, tWall: Node<'float'>, b: Solid): Node<'float'> {
  const inv = vec3(1).div(L.add(vec3(1e-7))); // a hair off zero, so no axis divides by it
  const a = vec3(b[0], b[2], b[4]).sub(P).mul(inv);
  const c = vec3(b[1], b[3], b[5]).sub(P).mul(inv);
  const near = min(a, c);
  const far = max(a, c);
  const enter = max(max(near.x, near.y), near.z);
  const leave = min(min(far.x, far.y), far.z);
  return select(leave.greaterThan(max(enter, tWall.add(0.01))), float(0), float(1));
}

/** Where the ray from P along L first enters box `b` beyond the pane (at distance
 * `tWall`), and the outward normal of the face it enters by; t is huge if it misses. */
function solidHit(P: Node<'vec3'>, L: Node<'vec3'>, tWall: Node<'float'>, b: Solid): { t: Node<'float'>; normal: Node<'vec3'> } {
  const inv = vec3(1).div(L.add(vec3(1e-7)));
  const a = vec3(b[0], b[2], b[4]).sub(P).mul(inv);
  const c = vec3(b[1], b[3], b[5]).sub(P).mul(inv);
  const near = min(a, c);
  const far = max(a, c);
  const enter = max(max(near.x, near.y), near.z);
  const leave = min(min(far.x, far.y), far.z);
  // A hit only if it enters past the glass (the room's own box, behind it, never counts).
  const t = select(leave.greaterThan(enter).and(enter.greaterThan(tWall.add(0.01))), enter, float(1e6));
  // The entry face is on the axis whose slab is entered last; it faces back along the ray.
  const ax = near.x.greaterThanEqual(enter);
  const ay = near.y.greaterThanEqual(enter);
  const normal = select(ax, vec3(L.x.sign().negate(), 0, 0), select(ay, vec3(0, L.y.sign().negate(), 0), vec3(0, 0, L.z.sign().negate())));
  return { t, normal };
}

/** Columns grouped into evenly spaced rows on lines `axis` = constant (three or more alike
 * to a row); the rest stay single. */
export function columnRows(columns: Column[], axis: 'x' | 'z'): { rows: ColumnRow[]; rest: Column[] } {
  const a = axis === 'x' ? 0 : 1;
  const lines = new Map<string, Column[]>();
  for (const c of columns) {
    const key = [c.center[a].toFixed(4), c.radius, c.height, c.base ?? 0].join('|');
    lines.set(key, [...(lines.get(key) ?? []), c]);
  }
  const rows: ColumnRow[] = [];
  const rest: Column[] = [];
  for (const line of lines.values()) {
    const along = line.map((c) => c.center[1 - a]).sort((p, q) => p - q);
    const step = along.length > 1 ? along[1] - along[0] : 0;
    const even = along.length >= 3 && step > 0 && along.every((v, i) => Math.abs(v - along[0] - i * step) < 1e-4);
    if (!even) {
      rest.push(...line);
      continue;
    }
    const c = line[0];
    rows.push({ axis, at: c.center[a], first: along[0], step, count: along.length, radius: c.radius, height: c.height, base: c.base ?? 0 });
  }
  return { rows, rest };
}

/** 1 if the ray from P toward the sun passes row `row` clear, else 0: it crosses the row's
 * line once, and only the two columns either side of the crossing are tested. That is exact
 * unless the ray runs so close to the line that r / sin θ exceeds a step (under 4.3° for the
 * Glass Hall): the last minutes before the sun leaves the glass. */
export function rowClear(P: Node<'vec3'>, L: Node<'vec3'>, tMax: Node<'float'>, row: ColumnRow): Node<'float'> {
  const [pa, pb, la, lb] = row.axis === 'x' ? [P.x, P.z, L.x, L.z] : [P.z, P.x, L.z, L.x];
  const safe = select(la.abs().lessThan(1e-4), float(1e-4), la); // the glass needs la ≠ 0 anyway
  const cross = pb.add(lb.mul(float(row.at).sub(pa).div(safe)));
  const below = floor(cross.sub(row.first).div(row.step));
  let visible: Node<'float'> = float(1);
  for (const k of [0, 1]) {
    const along = clamp(below.add(k), 0, row.count - 1).mul(row.step).add(row.first);
    const [cx, cz] = row.axis === 'x' ? [float(row.at), along] : [along, float(row.at)];
    visible = visible.mul(columnClear(P, L, tMax, { center: [cx, cz], radius: row.radius, height: row.height, base: row.base }));
  }
  return visible;
}

/** The share of sun left after the ray from P toward it passes grove `g`'s trees: 1 unless
 * the ray passes through the grove's box (before the glass, at `tMax`), else each trunk
 * and crown tested. */
function groveClear(P: Node<'vec3'>, L: Node<'vec3'>, tMax: Node<'float'>, g: Grove): Node<'float'> {
  return Fn(() => {
    const b = g.box;
    const inv = vec3(1).div(L.add(vec3(1e-7)));
    const a = vec3(b[0], b[2], b[4]).sub(P).mul(inv);
    const c = vec3(b[1], b[3], b[5]).sub(P).mul(inv);
    const enter = max(max(min(a, c).x, min(a, c).y), min(a, c).z);
    const leave = min(min(max(a, c).x, max(a, c).y), max(a, c).z);
    const visible = float(1).toVar();
    If(leave.greaterThan(max(enter, 0)).and(enter.lessThan(tMax)), () => {
      let v: Node<'float'> = float(1);
      for (const t of g.trunks) v = v.mul(columnClear(P, L, tMax, t));
      for (const e of g.crowns) v = v.mul(crownClear(P, L, tMax, e));
      visible.assign(v);
    });
    return visible;
  })();
}

/**
 * The share of sun left after the ray from P toward it (as far as the glass, `tMax`) passes
 * crown `e`. In the ellipsoid's own space (scaled to a unit sphere) solve |d + t·l|² = 1;
 * the length of the ray inside it, past P and before the glass (0 at the silhouette, 2
 * straight through the middle), sets how much of `density` the crown stops: the shadow is
 * soft-edged, and the crown's own sunlit side (the ray leaves at once) stays lit while its
 * far side is shaded by the foliage between.
 */
function crownClear(P: Node<'vec3'>, L: Node<'vec3'>, tMax: Node<'float'>, e: Crown): Node<'float'> {
  const scale = vec3(1 / e.radius, 1 / e.halfHeight, 1 / e.radius);
  const d = P.sub(vec3(...e.center)).mul(scale);
  const l = L.mul(scale);
  const a = dot(l, l);
  const b = dot(d, l);
  const c = dot(d, d).sub(1);
  const disc = b.mul(b).sub(a.mul(c));
  const root = disc.max(0).sqrt();
  const t1 = b.negate().sub(root).div(a);
  const t2 = b.negate().add(root).div(a);
  const near = max(t1, 0);
  const far = min(t2, tMax);
  const inside = max(far.sub(near), 0).mul(a.sqrt());
  const depth = smoothstep(0, 1, inside);
  // Dappling (pl-v2f.4): gaps among the leaves, as noise fixed in the world and read where
  // the ray is halfway through the crown (t is the same in the ellipsoid's space and the
  // world's), so the sunflecks lie still on the ground and slide as the sun moves. Two
  // scales: clumps of leaves (~30 cm) and the gaps between leaves; fewest through the
  // crown's thick middle, where the light has the most leaves to get past.
  const mid = P.add(L.mul(near.add(far).mul(0.5)));
  const leaves = mx_noise_float(mid.mul(LEAF_CLUMPS)).mul(0.65).add(mx_noise_float(mid.mul(LEAF_GAPS)).mul(0.35));
  const gap = smoothstep(0.02, 0.16, leaves).mul(float(1).sub(depth.mul(0.35)));
  const stopped = smoothstep(0, 0.6, inside).mul(e.density);
  return select(disc.greaterThan(0), float(1).sub(stopped.mul(float(1).sub(gap))), float(1));
}

/** Leaf-noise frequencies for the crowns' dappling, per metre: clumps, and the gaps between leaves. */
const LEAF_CLUMPS = 2.6;
const LEAF_GAPS = 7.0;

/**
 * 1 if the ray from P toward the sun reaches the glass (at distance `tMax`) without
 * passing through column `c`, else 0. Seen from above, the column is a circle: solve
 * |P.xz + t·L.xz − centre|² = r² for the two crossings t1 ≤ t2, then check that part of
 * the ray inside the circle lies between the glass and P and within the column's height.
 */
function columnClear(
  P: Node<'vec3'>,
  L: Node<'vec3'>,
  tMax: Node<'float'>,
  c: { center: [number | Node<'float'>, number | Node<'float'>]; radius: number; height: number; base?: number },
): Node<'float'> {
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
  const base = c.base ?? 0;
  const blocked = disc
    .greaterThan(0)
    .and(t2.greaterThan(1e-3)) // ignore the column's own surface on its sunlit side
    .and(enter.lessThan(exit))
    .and(min(yEnter, yExit).lessThan(base + c.height))
    .and(max(yEnter, yExit).greaterThan(base));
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

// Mask resolution for a doorway: 32 px a metre, each pixel's coverage from 2×2 samples, so
// the arch's edge is soft over ~3 cm (linear filtering) rather than stepped.
const MASK_PX_PER_M = 32;

/** A doorway's clear "glass": SKY_SUN where the opening is, transparent elsewhere in its
 * bounding rectangle; and the share of the rectangle that's open. Row 0 is the rectangle's
 * foot (uv.y = 0), as the pane's lookup reads it. */
export function openingMask(rect: PanelRect, outlines: Array<Array<[number, number]>>): [THREE.DataTexture, number] {
  const w = Math.max(2, Math.ceil((rect.x1 - rect.x0) * MASK_PX_PER_M));
  const h = Math.max(2, Math.ceil((rect.y1 - rect.y0) * MASK_PX_PER_M));
  const data = new Uint8Array(w * h * 4);
  const v = Math.round(SKY_SUN * 255);
  let open = 0;
  for (let j = 0; j < h; j++) {
    for (let i = 0; i < w; i++) {
      let inside = 0;
      for (const [sx, sy] of [[0.25, 0.25], [0.75, 0.25], [0.25, 0.75], [0.75, 0.75]]) {
        const x = rect.x0 + ((i + sx) / w) * (rect.x1 - rect.x0);
        const y = rect.y0 + ((j + sy) / h) * (rect.y1 - rect.y0);
        if (outlines.some((ring) => inRing(ring, x, y))) inside++;
      }
      const k = (j * w + i) * 4;
      data[k] = data[k + 1] = data[k + 2] = v;
      data[k + 3] = Math.round((inside / 4) * 255);
      open += inside / 4;
    }
  }
  const tex = new THREE.DataTexture(data, w, h);
  tex.magFilter = THREE.LinearFilter;
  tex.minFilter = THREE.LinearFilter;
  tex.needsUpdate = true;
  return [tex, open / (w * h)];
}

function inRing(ring: Array<[number, number]>, x: number, y: number): boolean {
  let hit = false;
  for (let i = 0, j = ring.length - 1; i < ring.length; j = i++) {
    const [xi, yi] = ring[i];
    const [xj, yj] = ring[j];
    if (yi > y !== yj > y && x < ((xj - xi) * (y - yi)) / (yj - yi) + xi) hit = !hit;
  }
  return hit;
}
