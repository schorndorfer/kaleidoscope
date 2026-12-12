// The first resonance's light test (pl-0z9.4), ported from persia/resonance.py, which is the
// reference: tests/test_resonance.py holds this to it. Points on the back wall of the Glass
// Hall's niche are traced towards the sun, through the east wall, into the glass picture, and
// asked which star of each set window's pattern lights them; the niche answers a whole,
// centred, eight-pointed star. In the renderers' frame (x east, y up, z south).
import * as THREE from 'three/webgpu';
import { starsIn, type DraftingData, type DrawnStar } from './drafting';
import type { Column, Solid, WallPlane } from './glassLight';
import { litThrough } from './puzzle';
import { parseSentence } from './sentences';
import { sunDirection } from './sun';

type XY = [number, number];

/** The niche and the trigger's numbers, as the core exports them with the hall-window asset
 * (persia/resonance.py `port_params`): in plan, z north. */
export interface Niche {
  room: string; // the room it opens from: the couplet is written only for one in it
  back_x: number;
  z: number;
  radius: number; // its back wall, a half-cylinder round its mouth
  mouth_x: number;
  hood_spring: number;
  lowest: number; // the heights the star may be centred at
  highest: number;
  height_step: number;
  core_radius: number; // the star's light must cover this circle …
  body_radius: number; // … and this one: its body, not only its heart …
  ring_radius: number; // … and none of this ring may be lit by the same star
  centre_tolerance: number;
  star_points: number;
  seeing_elevation: number; // degrees: below this the sun is not seen by
}

/** What the trace needs of the hall: its east wall, the glass picture and what's in the way. */
export interface NicheHall {
  plane: WallPlane;
  arches: XY[][]; // the glazed arches' outlines, wall metres
  panel: { x0: number; y1: number };
  pxPerM: number;
  W: number;
  H: number;
  strips: { u0: number; u1: number }[]; // north to south, 0 to 1 across the picture
  columns: Column[];
  solids: Solid[];
  mask: Uint8Array; // alpha, W × H: the glazed arches
  frame: Uint8Array; // the orosi's wood, its heads closed
  head: Uint8Array; // the wood with the heads open, for a window set at the table
  drafting: DraftingData;
  origin: XY; // the pattern's centre, px
  radius: number; // its largest polygons' circumradius, px
  niche: Niche;
  latitude: number; // the world's, for the sun
}

interface LayoutLike {
  rooms: { id: string; walls: { plane: WallPlane; openings: { id: string; outlines: XY[][]; panel?: { x0: number; y1: number } }[] }[] }[];
  columns: Column[];
  massing?: Solid[];
}

interface HallWindowParams {
  origin: XY;
  px_per_m: number;
  reference_px_per_m: number;
  star_radius_px: number;
  windows?: { u0: number; u1: number }[];
  niche?: Niche;
}

/** The hall from the layout, the `hall-window` asset's params and its pictures' alpha. */
export function nicheHall(
  layout: LayoutLike,
  params: HallWindowParams,
  alpha: { mask: Uint8Array; frame: Uint8Array; head: Uint8Array; W: number; H: number },
  drafting: DraftingData,
  latitude: number,
): NicheHall | null {
  if (!params.niche) return null;
  const hall = layout.rooms.find((r) => r.id === 'hall');
  for (const wall of hall?.walls ?? []) {
    const glass = wall.openings.find((o) => o.id === 'hall-east-glass');
    if (!glass?.panel) continue;
    return {
      plane: wall.plane,
      arches: glass.outlines,
      panel: glass.panel,
      pxPerM: params.px_per_m,
      ...alpha,
      strips: params.windows ?? [],
      columns: layout.columns,
      solids: layout.massing ?? [],
      drafting,
      origin: params.origin,
      radius: (params.star_radius_px * params.px_per_m) / params.reference_px_per_m,
      niche: params.niche,
      latitude,
    };
  }
  return null;
}

/** The point `s` metres round the back wall from its middle (+ north), at height `y`. */
function onWall(n: Niche, s: number, y: number): THREE.Vector3 {
  const phi = s / n.radius;
  return new THREE.Vector3(n.mouth_x - n.radius * Math.cos(phi), y, -(n.z + n.radius * Math.sin(phi)));
}

/** The core (the middle, four round it and eight round its body) and the ring of points on the back wall. */
export function nichePoints(n: Niche, height: number): { core: THREE.Vector3[]; ring: THREE.Vector3[] } {
  const core = [onWall(n, 0, height)];
  for (let i = 0; i < 4; i++) {
    const a = (i * Math.PI) / 2;
    core.push(onWall(n, n.core_radius * Math.cos(a), height + n.core_radius * Math.sin(a)));
  }
  for (let i = 0; i < 8; i++) {
    const a = (i * Math.PI) / 4;
    core.push(onWall(n, n.body_radius * Math.cos(a), height + n.body_radius * Math.sin(a)));
  }
  const ring = [];
  for (let i = 0; i < 8; i++) {
    const a = (i * Math.PI) / 4;
    ring.push(onWall(n, n.ring_radius * Math.cos(a), height + n.ring_radius * Math.sin(a)));
  }
  return { core, ring };
}

/** The strip (0 the northernmost) and the glass picture's pixel [u, v] the sun reaches `p`
 * through; null if no glass: the door, the wall, the wood, or a sun not yet up. */
export function throughGlass(hall: NicheHall, sun: THREE.Vector3, p: THREE.Vector3, openHeads: Set<number>): [number, number, number] | null {
  const ni = hall.niche;
  if (sun.x <= 0 || (Math.asin(sun.y) * 180) / Math.PI <= ni.seeing_elevation) return null;
  const t = (ni.mouth_x - p.x) / sun.x; // in through the niche's mouth, under its hood
  if (Math.abs(-(p.z + t * sun.z) - ni.z) > ni.radius * 0.98 || p.y + t * sun.y > ni.hood_spring) return null;
  const o = new THREE.Vector3(...hall.plane.origin);
  const n = new THREE.Vector3(...hall.plane.normal);
  const facing = sun.dot(n);
  if (facing >= -0.02) return null;
  const q = p.clone().addScaledVector(sun, o.clone().sub(p).dot(n) / facing).sub(o);
  const x = q.dot(new THREE.Vector3(...hall.plane.u));
  const y = q.dot(new THREE.Vector3(...hall.plane.v));
  const u = (x - hall.panel.x0) * hall.pxPerM;
  const v = (hall.panel.y1 - y) * hall.pxPerM;
  if (!(u >= 0 && u < hall.W && v >= 0 && v < hall.H)) return null;
  const strip = hall.strips.findIndex((s) => s.u0 * hall.W <= u && u < s.u1 * hall.W);
  if (strip < 0) return null;
  const middle = (ring: XY[]) => ring.reduce((a, r) => a + r[0], 0) / ring.length;
  const arch = hall.arches.reduce((best, r) => (Math.abs(middle(r) - x) < Math.abs(middle(best) - x) ? r : best));
  if (!litThrough(p, sun, hall.plane, arch, hall.columns, hall.solids)) return null;
  const i = Math.floor(v) * hall.W + Math.floor(u);
  const wood = openHeads.has(strip) ? hall.head : hall.frame;
  if (hall.mask[i] === 0 || wood[i] > 0) return null;
  return [strip, u, v];
}

/** A design's stars, and a grid of them by centre (cells three edges wide: no star reaches a
 * pixel more than three edges from its centre), so a lookup reads nine cells, not every star. */
interface Design {
  stars: DrawnStar[];
  grid: Map<string, number[]>;
  cell: number;
}
const KEEP_DESIGNS = 12; // the designs whose stars are kept, the latest asked for
const drawn = new Map<string, Design>();

function starsOf(hall: NicheHall, tiling: string, angle: number, scale: number): Design {
  const key = `${tiling}:${angle}:${scale}`;
  const found = drawn.get(key);
  if (found) {
    drawn.delete(key); // to the end: the latest asked for
    drawn.set(key, found);
    return found;
  }
  const stars = starsIn(hall.drafting, { tiling, angle, palette: '', scale, construction: false }, hall.radius, hall.origin, hall.W, hall.H);
  const cell = Math.max(1, ...stars.map((s) => 3 * s.edge));
  const grid = new Map<string, number[]>();
  stars.forEach((s, index) => {
    const at = `${Math.floor(s.centre[0] / cell)},${Math.floor(s.centre[1] / cell)}`;
    grid.set(at, [...(grid.get(at) ?? []), index]);
  });
  if (drawn.size >= KEEP_DESIGNS) drawn.delete(drawn.keys().next().value!);
  const design = { stars, grid, cell };
  drawn.set(key, design);
  return design;
}

function inside(ring: XY[], x: number, y: number): boolean {
  let hit = false;
  for (let i = 0, j = ring.length - 1; i < ring.length; j = i++) {
    const [xi, yi] = ring[i];
    const [xj, yj] = ring[j];
    if (yi > y !== yj > y && x < ((xj - xi) * (y - yi)) / (yj - yi) + xi) hit = !hit;
  }
  return hit;
}

function distanceToEdges(ring: XY[], x: number, y: number): number {
  let best = Infinity;
  for (let i = 0, j = ring.length - 1; i < ring.length; j = i++) {
    const [ax, ay] = ring[j];
    const [bx, by] = ring[i];
    const dx = bx - ax;
    const dy = by - ay;
    const f = Math.max(0, Math.min(1, ((x - ax) * dx + (y - ay) * dy) / (dx * dx + dy * dy || 1)));
    best = Math.min(best, Math.hypot(x - ax - f * dx, y - ay - f * dy));
  }
  return best;
}

/** Which star of `said`'s pattern holds the glass pixel, its number of points and its centre;
 * null in a tile's ground or the lead (the core's stars are drawn 0.04 of an edge inside it). */
export function starAt(hall: NicheHall, said: string, [x, y]: XY): { index: number; points: number; centre: XY } | null {
  const d = parseSentence(said);
  if (!d) return null;
  const { stars, grid, cell } = starsOf(hall, d.tiling, d.angle, d.scale);
  const [cx, cy] = [Math.floor(x / cell), Math.floor(y / cell)];
  const near: number[] = [];
  for (const dx of [-1, 0, 1]) for (const dy of [-1, 0, 1]) near.push(...(grid.get(`${cx + dx},${cy + dy}`) ?? []));
  near.sort((a, b) => a - b); // in the pattern's order, as the core's
  for (const index of near) {
    const s = stars[index];
    if (Math.hypot(x - s.centre[0], y - s.centre[1]) > 3 * s.edge) continue; // beyond any tile's reach
    if (inside(s.outline, x, y) && distanceToEdges(s.outline, x, y) >= 0.04 * s.edge) {
      return { index, points: s.points, centre: s.centre };
    }
  }
  return null;
}

type Hit = { index: number; points: number } | null;

/** One eight-pointed star lights the whole core, none of the ring, and is centred. */
export function wholeStar(n: Niche, core: Hit[], ring: Hit[], off: number): boolean {
  const first = core[0];
  if (!first || first.points !== n.star_points || core.some((c) => c?.index !== first.index)) return false;
  return ring.every((r) => r?.index !== first.index) && off <= n.centre_tolerance;
}

/** Does the niche answer the windows `record` sets, at this solar hour of this day? */
export function nicheAnswers(hall: NicheHall, record: string[], day: number, hour: number): boolean {
  return nicheAnswer(hall, record, day, hour) !== null;
}

/** The sentence whose star answers in the niche, at this solar hour of this day; null if none does. */
export function nicheAnswer(hall: NicheHall, record: string[], day: number, hour: number): string | null {
  if (!record.length) return null;
  const sun = sunDirection(hour, Math.trunc(day), hall.latitude, new THREE.Vector3());
  const n = hall.niche;
  const said = new Map<number, string>();
  for (const s of record) {
    // oldest first: "east" sets them all, a window's own sentence after wins
    const window = parseSentence(s)?.window;
    if (window === undefined) continue;
    for (const k of window === null ? hall.strips.map((_, i) => i) : [window]) said.set(k, s);
  }
  const heads = new Set(said.keys());
  for (let i = 0; n.lowest + i * n.height_step <= n.highest + 1e-9; i++) {
    const { core, ring } = nichePoints(n, n.lowest + i * n.height_step);
    const traced = core.map((p) => throughGlass(hall, sun, p, heads));
    if (traced.some((t) => !t) || new Set(traced.map((t) => t![0])).size !== 1) continue;
    const strip = traced[0]![0];
    const sentence = said.get(strip);
    if (!sentence) continue;
    const hits = traced.map((t) => starAt(hall, sentence, [t![1], t![2]]));
    if (!hits[0]) continue;
    const ringHits = ring.map((p) => {
      const t = throughGlass(hall, sun, p, heads);
      return !t || t[0] !== strip ? null : starAt(hall, sentence, [t[1], t[2]]);
    });
    const [cx, cy] = hits[0].centre;
    const off = Math.hypot(cx - traced[0]![1], cy - traced[0]![2]) / hall.pxPerM;
    if (wholeStar(n, hits, ringHits, off)) return sentence;
  }
  return null;
}

/** Run every few seconds of sky time: true when the niche answers, once a day for each
 * window's sentence that answers ("the same windows the same morning", the spec, is the window
 * whose star is in the niche: setting others while it stays doesn't answer again). */
export class NicheWatch {
  private answered = new Set<string>();
  private hall: NicheHall;
  private answer: typeof nicheAnswer;

  /** `answer` is the light test; the dev server's ?found=check swaps in one that skips the light. */
  constructor(hall: NicheHall, answer: typeof nicheAnswer = nicheAnswer) {
    this.hall = hall;
    this.answer = answer;
  }

  step(record: string[], day: number, hour: number): boolean {
    const said = this.answer(this.hall, record, day, hour);
    const today = `#${Math.trunc(day)}`;
    if (said === null || this.answered.has(said + today)) return false;
    this.answered = new Set([...this.answered].filter((k) => k.endsWith(today)));
    this.answered.add(said + today);
    return true;
  }
}
