// The drafting table (pl-aul.1): a table in the Glass Hall where you draw a star pattern as
// the glass's were drawn. Walk up to it and press E: choose the tiling, turn the contact
// angle, pick a palette, and watch one tile's construction, the rays from its edges'
// midpoints meeting in the star's points. The drawing lies on the table in the world too,
// lit by the glass like everything else.
//
// The tilings, palettes and usual angles come from the core (build-assets' "drafting-data",
// persia/drafting.py). Hankin's construction is ported here (from persia/hankin.py's
// `hankin`, for the regular polygons of these tilings) so the angle can turn smoothly; the
// port checks itself at load against the core's own stars for every tiling at four angles
// (`portError`), and says so in the console if they differ.
import * as THREE from 'three/webgpu';
import { texture } from 'three/tsl';
import type { GlassLight } from './glassLight';

type XY = [number, number];

interface Shape {
  sides: number;
  circumradius: number;
  start_angle: number;
  offset: XY;
}
interface Tiling {
  a: XY;
  b: XY;
  shapes: Shape[];
  default_angle: number;
}
export interface DraftingData {
  table: { width: number; depth: number; height: number };
  tilings: Record<string, Tiling>;
  palettes: Record<string, string[]>;
  lead: string;
  rosette_min_sides: number;
  reference: Array<{ tiling: string; shape: number; angle: number; midpoints: XY[]; inner: XY[] }>;
  girih: {
    strap_angle: number;
    radius: number; // the decagon's circumradius, at unit edge
    tiles: Array<{ kind: string; vertices: XY[]; straps: Array<[XY, XY]> }>;
    regions: Array<{ tile: number; slot: number; jitter: number; polygon: XY[] }>;
  };
  girih_slots: Record<string, number>;
}

const TILING_NAMES: Record<string, string> = {
  '4.4.4.4': 'squares (4.4.4.4)',
  '6.6.6': 'hexagons (6.6.6)',
  '4.8.8': 'octagons and squares (4.8.8)',
  '3.12.12': 'dodecagons and triangles (3.12.12)',
  '4.6.12': 'dodecagons, hexagons, squares (4.6.12)',
  '3.4.6.4': 'hexagons, squares, triangles (3.4.6.4)',
};
const PENCIL = '#f6edd5';
const RAY = '#f2c46b';
const REACH = 1.7; // metres: near enough to the table to draw at it
const DRAW_SECONDS = 9; // watching a pattern drawn, start to end
const CAPTIONS = {
  hankin:
    'From the middle of every edge two lines leave at the contact angle θ, and where neighbouring edges’ lines meet they make a star’s points (Hankin’s method). A small angle opens the stars wide; near 90° they grow sharp and thin. Each tiling has angles where a star’s two rays fall in one line.',
  girih:
    'Girih: five tiles (decagon, pentagon, elongated hexagon, bowtie and rhombus), every angle a multiple of 36°, laid edge to edge. From the middle of every edge a strap leaves at 54°; where two tiles meet, their straps run straight on across the edge, so the tiles vanish and only the strapwork is left.',
};

// --- Geometry: the core's, ported. ---

function regularPolygon(center: XY, sides: number, r: number, start: number): XY[] {
  return Array.from({ length: sides }, (_, i) => {
    const t = start + (2 * Math.PI * i) / sides;
    return [center[0] + r * Math.cos(t), center[1] + r * Math.sin(t)] as XY;
  });
}

function centroid(pts: XY[]): XY {
  let a = 0;
  let cx = 0;
  let cy = 0;
  pts.forEach(([x, y], i) => {
    const [xn, yn] = pts[(i + 1) % pts.length];
    const c = x * yn - xn * y;
    a += c;
    cx += (x + xn) * c;
    cy += (y + yn) * c;
  });
  a /= 2;
  if (Math.abs(a) < 1e-15) return [pts.reduce((s, p) => s + p[0], 0) / pts.length, pts.reduce((s, p) => s + p[1], 0) / pts.length];
  return [cx / (6 * a), cy / (6 * a)];
}

export interface Star {
  midpoints: XY[];
  inner: XY[]; // where the rays from edges i and i+1 meet
}

/** Hankin's star for a convex polygon at `angle` degrees (persia/hankin.py `hankin`). */
export function hankin(pts: XY[], angle: number): Star {
  const n = pts.length;
  const c = centroid(pts);
  const th = (angle * Math.PI) / 180;
  const co = Math.cos(th);
  const si = Math.sin(th);
  const mids: XY[] = [];
  const edges: XY[] = [];
  const normals: XY[] = [];
  for (let i = 0; i < n; i++) {
    const p = pts[i];
    const q = pts[(i + 1) % n];
    mids.push([(p[0] + q[0]) / 2, (p[1] + q[1]) / 2]);
    const len = Math.hypot(q[0] - p[0], q[1] - p[1]);
    const e: XY = [(q[0] - p[0]) / len, (q[1] - p[1]) / len];
    edges.push(e);
    let nrm: XY = [-e[1], e[0]];
    if (nrm[0] * (c[0] - mids[i][0]) + nrm[1] * (c[1] - mids[i][1]) < 0) nrm = [-nrm[0], -nrm[1]];
    normals.push(nrm);
  }
  const inner: XY[] = [];
  for (let i = 0; i < n; i++) {
    const k = (i + 1) % n;
    const u: XY = [co * edges[i][0] + si * normals[i][0], co * edges[i][1] + si * normals[i][1]];
    const v: XY = [-co * edges[k][0] + si * normals[k][0], -co * edges[k][1] + si * normals[k][1]];
    const d = u[0] * v[1] - u[1] * v[0];
    if (Math.abs(d) < 1e-9) {
      inner.push([(mids[i][0] + mids[k][0]) / 2, (mids[i][1] + mids[k][1]) / 2]);
    } else {
      const gx = mids[k][0] - mids[i][0];
      const gy = mids[k][1] - mids[i][1];
      const t = (gx * v[1] - gy * v[0]) / d;
      inner.push([mids[i][0] + t * u[0], mids[i][1] + t * u[1]]);
    }
  }
  return { midpoints: mids, inner };
}

function outline(s: Star): XY[] {
  return s.midpoints.flatMap((m, i) => [m, s.inner[i]]);
}

interface Tile {
  sides: number;
  center: XY;
  vertices: XY[];
}

/** Every whole tile overlapping the rectangle (core/tilings.py `tile_region`), unit edge. */
function tileRegion(t: Tiling, x0: number, y0: number, x1: number, y1: number): Tile[] {
  const [ax, ay] = t.a;
  const [bx, by] = t.b;
  const det = ax * by - ay * bx;
  const margin = Math.max(...t.shapes.map((s) => s.circumradius + Math.hypot(...s.offset)));
  const corners: XY[] = [
    [x0 - margin, y0 - margin],
    [x1 + margin, y0 - margin],
    [x0 - margin, y1 + margin],
    [x1 + margin, y1 + margin],
  ];
  const ij = corners.map(([x, y]) => [(x * by - y * bx) / det, (ax * y - ay * x) / det]);
  const i0 = Math.floor(Math.min(...ij.map((p) => p[0]))) - 1;
  const i1 = Math.ceil(Math.max(...ij.map((p) => p[0]))) + 1;
  const j0 = Math.floor(Math.min(...ij.map((p) => p[1]))) - 1;
  const j1 = Math.ceil(Math.max(...ij.map((p) => p[1]))) + 1;
  const out: Tile[] = [];
  for (let i = i0; i <= i1; i++) {
    for (let j = j0; j <= j1; j++) {
      for (const s of t.shapes) {
        const c: XY = [i * ax + j * bx + s.offset[0], i * ay + j * by + s.offset[1]];
        const v = regularPolygon(c, s.sides, s.circumradius, s.start_angle);
        const xs = v.map((p) => p[0]);
        const ys = v.map((p) => p[1]);
        if (Math.max(...xs) <= x0 || Math.min(...xs) >= x1 || Math.max(...ys) <= y0 || Math.min(...ys) >= y1) continue;
        out.push({ sides: s.sides, center: c, vertices: v });
      }
    }
  }
  return out;
}

/** The largest difference between this port's stars and the core's reference ones. */
export function portError(data: DraftingData): number {
  let worst = 0;
  for (const r of data.reference) {
    const s = data.tilings[r.tiling].shapes[r.shape];
    const star = hankin(regularPolygon(s.offset, s.sides, s.circumradius, s.start_angle), r.angle);
    star.midpoints.forEach((p, i) => (worst = Math.max(worst, Math.hypot(p[0] - r.midpoints[i][0], p[1] - r.midpoints[i][1]))));
    star.inner.forEach((p, i) => (worst = Math.max(worst, Math.hypot(p[0] - r.inner[i][0], p[1] - r.inner[i][1]))));
  }
  return worst;
}

// --- Colour, as persia/palettes.py. ---

function jitter([x, y]: XY, amount = 0.12): number {
  const s = Math.sin(x * 12.9898 + y * 78.233) * 43758.5453;
  return 1 - amount + 2 * amount * (s - Math.floor(s));
}

function shade(hex: string, f: number): string {
  const v = parseInt(hex.slice(1), 16);
  const c = [(v >> 16) & 255, (v >> 8) & 255, v & 255].map((x) => Math.max(0, Math.min(255, Math.round(x * f))));
  return `rgb(${c[0]},${c[1]},${c[2]})`;
}

// --- Drawing. ---

export interface Design {
  tiling: string; // a tiling's name, or GIRIH
  angle: number;
  palette: string;
  construction: boolean;
}

export const GIRIH = 'girih';
const clamp01 = (x: number) => Math.max(0, Math.min(1, x));

/** How far an item at `d` (0 at the middle, 1 at the edge) is through a stage running from
 * `a` to `b` of the whole drawing at time `t`: the middle's start first, rippling outward. */
function stage(t: number, a: number, b: number, d: number, spread = 0.6): number {
  return clamp01(clamp01((t - a) / (b - a)) * (1 + spread) - spread * d);
}

/** Draw the pattern filling the canvas, as the glass is drawn (persia/glass.py), its largest
 * polygons `radius` pixels round. `t` runs the drawing being made, 0 to 1: for a tiling,
 * the tiles' edges, their midpoints, the rays growing from them to meet, then the colour and
 * the lead as the pencil fades (pl-aul.2); for girih, the hidden tiles, the straps across
 * them, the colour, then the tiles' edges fading so only the strapwork is left. At 1 (the
 * default) it's done; with `construction`, the middle tile's rays (girih: every tile's
 * edges) are drawn over it. */
export function draw(
  ctx: CanvasRenderingContext2D,
  data: DraftingData,
  d: Design,
  radius: number,
  t = 1,
  at?: XY, // where the pattern is centred, in pixels (default: the canvas's middle)
): void {
  const { width: W, height: H } = ctx.canvas;
  const [ox, oy] = at ?? [W / 2, H / 2];
  const girih = d.tiling === GIRIH;
  const R1 = girih ? data.girih.radius : (() => {
    const tl = data.tilings[d.tiling];
    const top = Math.max(...tl.shapes.map((s) => s.sides));
    return tl.shapes.find((s) => s.sides === top)!.circumradius;
  })();
  const k = radius / R1; // pixels per edge
  const pen = {
    k,
    toPx: ([x, y]: XY): XY => [ox + x * k, oy - y * k],
    ox,
    oy,
    // The distance from the middle, 0 to 1 across the canvas: what ripples outward.
    far: ([x, y]: XY) => Math.min(1, Math.hypot(x * k, y * k) / Math.hypot(W / 2, H / 2)),
  };
  ctx.fillStyle = data.lead;
  ctx.fillRect(0, 0, W, H);
  ctx.lineJoin = 'round';
  ctx.lineCap = 'round';
  if (girih) drawGirih(ctx, data, d, pen, t);
  else drawHankin(ctx, data, d, pen, t);
}

interface Pen {
  k: number;
  ox: number;
  oy: number;
  toPx: (p: XY) => XY;
  far: (p: XY) => number;
}

function polyPath(ctx: CanvasRenderingContext2D, pen: Pen, pts: XY[], close = true): void {
  ctx.beginPath();
  pts.forEach((p, i) => {
    const [x, y] = pen.toPx(p);
    if (i) ctx.lineTo(x, y);
    else ctx.moveTo(x, y);
  });
  if (close) ctx.closePath();
}

/** A line from p toward q, `f` of the way. */
function partLine(ctx: CanvasRenderingContext2D, pen: Pen, p: XY, q: XY, f: number): void {
  if (f <= 0) return;
  const [x0, y0] = pen.toPx(p);
  const [x1, y1] = pen.toPx(q);
  ctx.beginPath();
  ctx.moveTo(x0, y0);
  ctx.lineTo(x0 + (x1 - x0) * f, y0 + (y1 - y0) * f);
  ctx.stroke();
}

function drawHankin(ctx: CanvasRenderingContext2D, data: DraftingData, d: Design, pen: Pen, t: number): void {
  const { width: W, height: H } = ctx.canvas;
  const { k } = pen;
  const tl = data.tilings[d.tiling];
  const top = Math.max(...tl.shapes.map((s) => s.sides));
  const tiles = tileRegion(tl, -pen.ox / k, -(H - pen.oy) / k, (W - pen.ox) / k, pen.oy / k);
  const pal = data.palettes[d.palette];
  const cells = tiles.map((tile) => {
    const star = hankin(tile.vertices, d.angle);
    let rosette: XY[] | null = null;
    if (tile.sides >= data.rosette_min_sides) {
      const [dx, dy] = [star.inner[0][0] - tile.center[0], star.inner[0][1] - tile.center[1]];
      rosette = regularPolygon(tile.center, tile.sides, 0.5 * Math.hypot(dx, dy), Math.atan2(dy, dx));
    }
    return { tile, star, rosette, rank: tile.sides === top ? 0 : 1, far: pen.far(tile.center) };
  });
  // Colour, then lead.
  for (const c of cells) {
    const f = stage(t, 0.58, 0.85, c.far);
    if (f <= 0) continue;
    const [fTile, fStar, fRos] = c.rank === 0 ? [pal[0], pal[1], pal[2]] : [pal[3], pal[2], pal[5]];
    const j = jitter(c.tile.center);
    ctx.globalAlpha = f;
    polyPath(ctx, pen, c.tile.vertices);
    ctx.fillStyle = shade(fTile, j);
    ctx.fill();
    polyPath(ctx, pen, outline(c.star));
    ctx.fillStyle = shade(fStar, j);
    ctx.fill();
    if (c.rosette) {
      polyPath(ctx, pen, c.rosette);
      ctx.fillStyle = shade(fRos, j);
      ctx.fill();
    }
  }
  ctx.globalAlpha = 1;
  ctx.strokeStyle = data.lead;
  for (const c of cells) {
    const l = stage(t, 0.8, 1, c.far);
    if (l <= 0) continue;
    ctx.lineWidth = 0.05 * k * l;
    polyPath(ctx, pen, c.tile.vertices);
    ctx.stroke();
    ctx.lineWidth = 0.08 * k * l;
    polyPath(ctx, pen, outline(c.star));
    ctx.stroke();
    if (c.rosette) {
      ctx.lineWidth = 0.06 * k * l;
      polyPath(ctx, pen, c.rosette);
      ctx.stroke();
    }
  }
  // The pencil: edges, midpoints, rays, fading once the lead is in.
  const pencil = 1 - clamp01((t - 0.85) / 0.15);
  if (t < 1 && pencil > 0) {
    ctx.globalAlpha = pencil;
    ctx.lineWidth = Math.max(1, 0.025 * k);
    for (const c of cells) {
      const v = c.tile.vertices;
      const e = stage(t, 0, 0.18, c.far);
      ctx.strokeStyle = PENCIL;
      v.forEach((p, i) => partLine(ctx, pen, p, v[(i + 1) % v.length], e));
      const m = stage(t, 0.15, 0.3, c.far);
      if (m > 0) {
        ctx.fillStyle = PENCIL;
        for (const p of c.star.midpoints) {
          const [x, y] = pen.toPx(p);
          ctx.beginPath();
          ctx.arc(x, y, Math.max(1.5, 0.04 * k) * m, 0, 2 * Math.PI);
          ctx.fill();
        }
      }
      const r = stage(t, 0.28, 0.6, c.far);
      ctx.strokeStyle = RAY;
      const n = c.star.midpoints.length;
      c.star.midpoints.forEach((p, i) => {
        partLine(ctx, pen, p, c.star.inner[i], r);
        partLine(ctx, pen, p, c.star.inner[(i + n - 1) % n], r);
      });
    }
    ctx.globalAlpha = 1;
  }
  if (t >= 1 && d.construction) {
    const mid = cells.filter((c) => c.rank === 0).reduce((best, c) => (c.far < best.far ? c : best));
    drawConstruction(ctx, pen, mid.tile.vertices, mid.star);
  }
}

/** One tile's construction over the finished pattern: its edges dashed, their midpoints, the
 * rays meeting at the star's points, and θ between an edge and its ray. */
function drawConstruction(ctx: CanvasRenderingContext2D, pen: Pen, v: XY[], star: Star): void {
  const { k, toPx } = pen;
  const { midpoints, inner } = star;
  const n = midpoints.length;
  ctx.save();
  ctx.lineWidth = Math.max(1.5, 0.03 * k);
  ctx.strokeStyle = PENCIL;
  ctx.setLineDash([0.12 * k, 0.08 * k]);
  polyPath(ctx, pen, v);
  ctx.stroke();
  ctx.setLineDash([]);
  ctx.strokeStyle = RAY;
  for (let i = 0; i < n; i++) {
    partLine(ctx, pen, midpoints[i], inner[i], 1);
    partLine(ctx, pen, midpoints[i], inner[(i + n - 1) % n], 1);
  }
  ctx.fillStyle = PENCIL;
  for (const m of midpoints) {
    const [x, y] = toPx(m);
    ctx.beginPath();
    ctx.arc(x, y, Math.max(2.5, 0.05 * k), 0, 2 * Math.PI);
    ctx.fill();
  }
  const [mx, my] = toPx(midpoints[0]);
  const [ex, ey] = toPx(v[1]);
  const [rx, ry] = toPx(inner[0]);
  const a0 = Math.atan2(ey - my, ex - mx);
  const a1 = Math.atan2(ry - my, rx - mx);
  const r = 0.3 * k;
  const turn = ((a1 - a0 + 3 * Math.PI) % (2 * Math.PI)) - Math.PI; // the short way round
  ctx.beginPath();
  ctx.arc(mx, my, r, a0, a1, turn < 0);
  ctx.stroke();
  ctx.font = `${Math.max(12, 0.22 * k)}px system-ui, sans-serif`;
  ctx.fillStyle = RAY;
  const am = a0 + turn / 2;
  ctx.fillText('θ', mx + 1.5 * r * Math.cos(am) - 0.08 * k, my + 1.5 * r * Math.sin(am) + 0.08 * k);
  ctx.restore();
}

function drawGirih(ctx: CanvasRenderingContext2D, data: DraftingData, d: Design, pen: Pen, t: number): void {
  const { k } = pen;
  const g = data.girih;
  const pal = data.palettes[d.palette];
  const centres = g.tiles.map((tile) => centroid(tile.vertices));
  const far = centres.map((c) => pen.far(c));
  // The hidden tiles, faintly tinted by kind, while they're being laid.
  const laid = (i: number) => stage(t, 0, 0.25, far[i]);
  const gone = 1 - clamp01((t - 0.85) / 0.15); // the tiles' edges, fading at the end
  if (t < 1) {
    g.tiles.forEach((tile, i) => {
      const f = laid(i) * (1 - stage(t, 0.55, 0.85, far[i]));
      if (f <= 0) return;
      ctx.globalAlpha = 0.35 * f;
      polyPath(ctx, pen, tile.vertices);
      ctx.fillStyle = pal[data.girih_slots[tile.kind] ?? 0];
      ctx.fill();
    });
    ctx.globalAlpha = 1;
  }
  // The regions the straps enclose, coloured.
  for (const r of g.regions) {
    const f = stage(t, 0.55, 0.85, far[r.tile]);
    if (f <= 0) continue;
    ctx.globalAlpha = f;
    polyPath(ctx, pen, r.polygon);
    ctx.fillStyle = shade(pal[r.slot], r.jitter);
    ctx.fill();
  }
  ctx.globalAlpha = 1;
  // The straps: pencil as they grow from the midpoints, then lead.
  g.tiles.forEach((tile, i) => {
    const s = stage(t, 0.25, 0.6, far[i]);
    const l = stage(t, 0.75, 1, far[i]);
    if (s <= 0) return;
    for (const [a, b] of tile.straps) {
      if (l < 1) {
        ctx.strokeStyle = RAY;
        ctx.lineWidth = Math.max(1, 0.03 * k);
        partLine(ctx, pen, a, b, s);
      }
      if (l > 0) {
        ctx.strokeStyle = data.lead;
        ctx.lineWidth = 0.09 * k * l;
        partLine(ctx, pen, a, b, 1);
      }
    }
  });
  // The tiles' edges: pencil while laid, gone at the end unless the construction is asked for.
  const edges = t < 1 ? gone : d.construction ? 1 : 0;
  if (edges > 0) {
    ctx.save();
    ctx.strokeStyle = PENCIL;
    ctx.lineWidth = Math.max(1, 0.025 * k);
    if (t >= 1) ctx.setLineDash([0.12 * k, 0.08 * k]);
    g.tiles.forEach((tile, i) => {
      const e = t < 1 ? laid(i) : 1;
      ctx.globalAlpha = edges;
      const v = tile.vertices;
      v.forEach((p, j) => partLine(ctx, pen, p, v[(j + 1) % v.length], e));
    });
    ctx.restore();
  }
}

// --- The table in the world. ---

export interface TableContext {
  data: DraftingData;
  light: GlassLight;
  scene: THREE.Scene;
  position: [number, number, number]; // the table's, on the floor under the board's centre
  rotationY: number; // degrees
  pause: (paused: boolean) => void;
  // Set a drawn pattern in the hall's windows (pl-aul.3): main.ts draws it into the glass.
  setInWindows?: (design: Design) => void;
}

export class DraftingTable {
  private design: Design;
  private readonly board: HTMLCanvasElement;
  private readonly boardTexture: THREE.CanvasTexture;
  private readonly panel: HTMLElement;
  private readonly view: HTMLCanvasElement;
  private readonly prompt: HTMLElement;
  private near = false;
  open = false;
  private readonly ctx: TableContext;
  private drawingSince: number | null = null; // when the pattern being watched began
  private watched = false; // the first time at the table, it draws itself

  constructor(ctx: TableContext) {
    this.ctx = ctx;
    const { data } = ctx;
    const tiling = '4.8.8' in data.tilings ? '4.8.8' : Object.keys(data.tilings)[0];
    this.design = { tiling, angle: data.tilings[tiling].default_angle, palette: Object.keys(data.palettes)[0], construction: true };
    const error = portError(data);
    if (error > 1e-6) console.error(`drafting: the port's stars differ from the core's by ${error}`);

    // The sheet on the board: 1 px a millimetre.
    const { width, depth, height } = data.table;
    const sheetW = width - 0.08;
    const sheetD = depth - 0.08;
    this.board = document.createElement('canvas');
    this.board.width = Math.round(sheetW * 1000);
    this.board.height = Math.round(sheetD * 1000);
    this.boardTexture = new THREE.CanvasTexture(this.board);
    this.boardTexture.colorSpace = THREE.SRGBColorSpace;
    this.boardTexture.anisotropy = 8;
    const sheet = new THREE.Mesh(new THREE.PlaneGeometry(sheetW, sheetD), ctx.light.shellMaterial(texture(this.boardTexture).rgb));
    sheet.rotation.x = -Math.PI / 2; // its top edge to the far side (-z), for whoever stands at +z
    const holder = new THREE.Group();
    holder.position.set(ctx.position[0], ctx.position[1] + height + 0.002, ctx.position[2]);
    holder.rotation.y = THREE.MathUtils.degToRad(ctx.rotationY);
    holder.add(sheet);
    ctx.scene.add(holder);

    // The panel: the drawing large, and the choices.
    this.panel = document.createElement('div');
    this.panel.id = 'drafting';
    this.panel.hidden = true;
    this.view = document.createElement('canvas');
    const controls = document.createElement('div');
    controls.className = 'controls';
    const tilingSel = select(
      [...Object.keys(data.tilings).map((t): [string, string] => [t, TILING_NAMES[t] ?? t]), [GIRIH, 'girih: five tiles and their strapwork']],
      tiling,
    );
    const paletteSel = select(Object.keys(data.palettes).map((p) => [p, p]), this.design.palette);
    const angle = document.createElement('input');
    Object.assign(angle, { type: 'range', min: '1', max: '89', step: '0.5', value: String(this.design.angle) });
    const angleOut = document.createElement('output');
    const constr = document.createElement('input');
    constr.type = 'checkbox';
    constr.checked = true;
    const watch = document.createElement('button');
    watch.textContent = 'Watch it drawn';
    const setIn = document.createElement('button');
    setIn.textContent = 'Set it in the windows';
    setIn.hidden = !ctx.setInWindows;
    const close = document.createElement('button');
    close.textContent = 'Close (E)';
    controls.append(label('Tiling', tilingSel), label('Contact angle', angle, angleOut), label('Palette', paletteSel), label('Construction', constr), watch, setIn, close);
    const caption = document.createElement('p');
    caption.className = 'caption';
    this.panel.append(this.view, controls, caption);
    document.body.append(this.panel);
    const update = () => {
      const girih = tilingSel.value === GIRIH;
      this.design = { tiling: tilingSel.value, angle: Number(angle.value), palette: paletteSel.value, construction: constr.checked };
      angle.disabled = girih; // girih's straps leave at its own 54°
      // Girih's patch covers the sheet, not the windows: its windows are the picker's.
      setIn.disabled = girih;
      setIn.title = girih ? 'Girih windows are among the designs in the glass picker' : '';
      angleOut.textContent = girih ? `${data.girih.strap_angle}°` : `${this.design.angle.toFixed(1)}°`;
      caption.textContent = girih ? CAPTIONS.girih : CAPTIONS.hankin;
      this.drawingSince = null; // a change shows the finished pattern
      this.redraw();
    };
    tilingSel.addEventListener('change', () => {
      if (tilingSel.value !== GIRIH) angle.value = String(data.tilings[tilingSel.value].default_angle);
      update();
    });
    watch.addEventListener('click', () => this.watch());
    setIn.addEventListener('click', () => {
      ctx.setInWindows?.({ ...this.design, construction: false });
      setIn.textContent = 'Set in the windows ✓';
      setTimeout(() => (setIn.textContent = 'Set it in the windows'), 1500);
    });
    for (const el of [angle, paletteSel, constr]) el.addEventListener('input', update);
    close.addEventListener('click', () => this.show(false));
    // Keys in the panel's controls are theirs (an arrow turns the angle), not the walker's;
    // E and Esc still close it.
    this.panel.addEventListener('keydown', (e) => {
      e.stopPropagation();
      if (e.code === 'KeyE' || e.code === 'Escape') this.show(false);
    });

    this.prompt = document.createElement('p');
    this.prompt.className = 'world-prompt';
    this.prompt.hidden = true;
    document.body.append(this.prompt);
    addEventListener('keydown', (e) => {
      if (e.code === 'KeyE' && (this.near || this.open)) this.show(!this.open);
      else if (e.code === 'Escape' && this.open) this.show(false);
    });
    addEventListener('resize', () => {
      if (!this.open) return;
      this.sizeView();
      this.redraw();
    });
    update();
  }

  private show(on: boolean): void {
    this.open = on;
    this.panel.hidden = !on;
    this.ctx.pause(on);
    if (on) {
      if (document.pointerLockElement) document.exitPointerLock();
      this.sizeView();
      if (!this.watched) this.watch();
      else this.redraw();
    }
  }

  /** Draw the pattern from nothing, on the sheet and in the panel (pl-aul.2). */
  private watch(): void {
    this.watched = true;
    this.drawingSince = performance.now();
    const step = () => {
      if (this.drawingSince === null) return; // stopped by a change
      const t = Math.min(1, (performance.now() - this.drawingSince) / 1000 / DRAW_SECONDS);
      this.redraw(t);
      if (t < 1) requestAnimationFrame(step);
      else this.drawingSince = null;
    };
    requestAnimationFrame(step);
  }

  private sizeView(): void {
    const size = Math.min(innerWidth - 32, innerHeight - 220, 760);
    this.view.style.width = this.view.style.height = `${size}px`;
    this.view.width = this.view.height = Math.round(size * devicePixelRatio);
  }

  private redraw(t = 1): void {
    draw(this.board.getContext('2d')!, this.ctx.data, this.design, 70, t); // the largest stars 14 cm across on the sheet
    this.boardTexture.needsUpdate = true;
    if (this.open) draw(this.view.getContext('2d')!, this.ctx.data, this.design, this.view.width / 5, t);
  }

  /** Call every frame: whether you're near enough to the table to draw at it. */
  frame(camera: THREE.Camera): void {
    const [x, y, z] = this.ctx.position;
    const p = camera.position;
    this.near = Math.hypot(p.x - x, p.z - z) < REACH && Math.abs(p.y - y) < 2.5;
    this.prompt.textContent = 'Press E to draw at the drafting table';
    this.prompt.hidden = !this.near || this.open;
  }
}

function select(options: Array<[string, string]>, value: string): HTMLSelectElement {
  const s = document.createElement('select');
  for (const [v, t] of options) s.append(new Option(t, v));
  s.value = value;
  return s;
}

function label(text: string, ...els: HTMLElement[]): HTMLLabelElement {
  const l = document.createElement('label');
  l.append(text, ...els);
  return l;
}
