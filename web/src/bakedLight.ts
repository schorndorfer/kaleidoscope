// Baked indirect light: grids of probes across the roofed rooms, path-traced in Blender
// (blender/bake_bounce.py). Each probe holds the light arriving from six directions,
// ±x, ±y, ±z (an "ambient cube"), so any surface is lit by its position and normal, whatever
// geometry draws it. It replaces the flat sky-plus-bounce term in those rooms; the direct
// sun stays the exact per-pixel trace through the glass.
//
// The light comes in two parts: the sky's (one bake: the sky is the same at every hour),
// scaled by how bright the sky is; and the sun's bounce, baked at several moments through
// the day and the year, scaled by the sun's strength. As the sun moves, the moments whose
// sun was nearest its direction are blended with the sky, on the CPU, into one texture: the
// six directions' grids stacked along z, so a shader samples it with one sampler (Apple
// silicon allows 16 a shader stage, and six of them went on this before; the first playable
// needed 17, pl-24v). All the rooms share it: each room's grid sits at its own offset in an
// atlas, and the directions repeat the atlas along z.
import * as THREE from 'three/webgpu';
import { clamp, normalWorld, positionWorld, select, texture3D, vec3 } from 'three/tsl';
import type { Node } from 'three/webgpu';

export interface BakedRoom {
  id: string;
  origin: [number, number, number]; // world position of its first probe (a cell centre)
  size: [number, number, number]; // probes along x, y, z
  offset: [number, number, number]; // where its grid sits in the atlas, cells
}

interface BakeMeta {
  spacing: number; // metres between probes
  atlas: [number, number, number]; // cells along x, y, z
  rooms: BakedRoom[];
  sun: number; // W/m² of the bake's sun; the values are E/π (Cycles' diffuse light), for that sun and the full sky
  sky: string;
  bakes: Array<{ day: number; hour: number; toward_sun: [number, number, number]; file: string }>;
}

/** Bakes whose sun was within this angle of the sun's direction take part in the blend,
 * fading out toward it. Bakes are two hours apart (about 25–30° of the sun's path). */
const BLEND_RADIUS = THREE.MathUtils.degToRad(30);

export class BakedLight {
  readonly meta: BakeMeta;
  // The blend: the atlas six times along z, for +x, −x, +y, −y, +z, −z.
  private readonly grid: THREE.Data3DTexture;
  /** Each source's RGB, room by room, each room direction-major, x fastest: the sun
   * moments, then the sky. */
  private readonly sources: Float32Array[];
  private readonly suns: THREE.Vector3[];
  private readonly roomStart: number[]; // each room's first probe, counting all rooms
  private coefficients: number[] = [];
  /** Directions (0–5) still to blend for the current coefficients, one a frame (`step`). */
  private pending: number[] = [];
  /** Milliseconds the last direction's blend took (for the performance notes). */
  lastBlendMs = 0;

  private constructor(meta: BakeMeta, sources: Float32Array[]) {
    this.meta = meta;
    this.sources = sources;
    this.suns = meta.bakes.map((b) => new THREE.Vector3(...b.toward_sun));
    let start = 0;
    this.roomStart = meta.rooms.map((r) => {
      const at = start;
      start += r.size[0] * r.size[1] * r.size[2];
      return at;
    });
    const [X, Y, Z] = meta.atlas;
    const t = new THREE.Data3DTexture(new Uint16Array(X * Y * Z * 6 * 4), X, Y, Z * 6);
    t.type = THREE.HalfFloatType;
    t.format = THREE.RGBAFormat;
    t.minFilter = t.magFilter = THREE.LinearFilter;
    t.wrapS = t.wrapT = t.wrapR = THREE.ClampToEdgeWrapping;
    t.unpackAlignment = 1;
    this.grid = t;
  }

  /** Load the manifest `<url>.json` and every bake it lists (float16 RGB). */
  static async load(url: string): Promise<BakedLight> {
    const res = await fetch(`${url}.json`);
    if (!res.ok) throw new Error(`no bake at ${url}`);
    const meta = (await res.json()) as BakeMeta;
    const dir = url.slice(0, url.lastIndexOf('/') + 1);
    const files = [...meta.bakes.map((b) => b.file), meta.sky];
    const sources = await Promise.all(
      files.map(async (file) => {
        const half = new Uint16Array(await (await fetch(dir + file)).arrayBuffer());
        const rgb = new Float32Array(half.length);
        for (let i = 0; i < half.length; i++) rgb[i] = THREE.DataUtils.fromHalfFloat(half[i]);
        return rgb;
      }),
    );
    return new BakedLight(meta, sources);
  }

  /** Set the blend for the sun's direction `sunDir` (unit, toward the sun), its `strength`
   * (0–1) and the sky's brightness `daylight` (0–1). Nothing changes unless a coefficient
   * moves by 0.01 (less by night); then the six grids are re-blended one a frame (`step`). The first blend
   * is done at once. */
  update(sunDir: THREE.Vector3, strength: number, daylight: number): void {
    let w = this.suns.map((s) => {
      const angle = Math.acos(THREE.MathUtils.clamp(s.dot(sunDir), -1, 1));
      return Math.max(0, 1 - angle / BLEND_RADIUS) ** 2;
    });
    let sum = w.reduce((a, b) => a + b, 0);
    if (sum === 0) {
      // Between bakes further apart than the radius (or a night sun): the nearest alone.
      const near = this.suns.reduce((best, s, i) => (s.dot(sunDir) > this.suns[best].dot(sunDir) ? i : best), 0);
      w = w.map((_, i) => (i === near ? 1 : 0));
      sum = 1;
    }
    const c = [...w.map((x) => (x / sum) * strength), daylight];
    const first = this.coefficients.length === 0;
    const near = Math.min(0.01, 0.1 * Math.max(...c)); // by night they're all small
    if (!first && c.every((x, i) => Math.abs(x - this.coefficients[i]) < near)) return;
    this.coefficients = c;
    this.pending = [0, 1, 2, 3, 4, 5];
    if (first) while (this.pending.length) this.step();
  }

  /** Blend one grid still waiting for the current coefficients. Call once a frame. */
  step(): void {
    const d = this.pending.shift();
    if (d === undefined) return;
    const start = performance.now();
    const used = this.coefficients.flatMap((x, i) => (x > 0 ? [[x, this.sources[i]] as const] : []));
    const [X, Y, Z] = this.meta.atlas;
    const out = this.grid.image.data as Uint16Array;
    const toHalf = THREE.DataUtils.toHalfFloat;
    this.meta.rooms.forEach((room, r) => {
      const [nx, ny, nz] = room.size;
      const [ox, oy, oz] = room.offset;
      let k = (this.roomStart[r] * 6 + d * nx * ny * nz) * 3; // this room's grid for d
      for (let z = 0; z < nz; z++) {
        for (let y = 0; y < ny; y++) {
          let o = (((d * Z + oz + z) * Y + oy + y) * X + ox) * 4; // direction d's copy of the atlas
          for (let x = 0; x < nx; x++, k += 3, o += 4) {
            let red = 0;
            let green = 0;
            let blue = 0;
            for (const [weight, src] of used) {
              red += weight * src[k];
              green += weight * src[k + 1];
              blue += weight * src[k + 2];
            }
            out[o] = toHalf(red);
            out[o + 1] = toHalf(green);
            out[o + 2] = toHalf(blue);
            out[o + 3] = 0x3c00; // 1.0
          }
        }
      }
    });
    this.grid.needsUpdate = true;
    this.lastBlendMs = performance.now() - start;
  }

  /** The sources in the current blend, as "day:hour ×c" and "sky ×c", for the console. */
  describe(): string {
    const names = [...this.meta.bakes.map((b) => `${b.day}:${b.hour}`), 'sky'];
    return names.flatMap((n, i) => (this.coefficients[i] > 0 ? [`${n} ×${this.coefficients[i].toFixed(2)}`] : [])).join(', ');
  }

  /** The light arriving at a surface at P facing N, as E/π (W/m² for the bake's sun), in the room
   * whose grid starts at `origin`, is `size` probes and sits at `offset` in the atlas (nodes,
   * so a shader can choose the room per pixel). The lookup is half a cell out along the
   * normal, so a surface reads the probes in front of it, not the ones behind its wall; it
   * clamps to the room's own cells, never reading a neighbour's in the atlas. */
  light(
    origin: Node<'vec3'>,
    size: Node<'vec3'>,
    offset: Node<'vec3'>,
    P: Node<'vec3'> = positionWorld,
    N: Node<'vec3'> = normalWorld,
  ): Node<'vec3'> {
    const q = P.add(N.mul(this.meta.spacing * 0.5));
    const cell = clamp(q.sub(origin).div(this.meta.spacing), vec3(0), size.sub(1));
    // Cell centre i sits at texture coordinate (i + 0.5) / n; direction d's atlas is the d-th
    // along z. The cell is clamped to the room's, so filtering never reaches the next copy.
    const [X, Y, Z] = this.meta.atlas;
    const at3 = offset.add(cell).add(0.5);
    const grid = texture3D(this.grid);
    const at = (d: number) => grid.sample(at3.add(vec3(0, 0, d * Z)).div(vec3(X, Y, Z * 6))).rgb;
    const n2 = N.mul(N); // the ambient cube's weights: they sum to 1
    const x = select(N.x.greaterThan(0), at(0), at(1));
    const y = select(N.y.greaterThan(0), at(2), at(3));
    const z = select(N.z.greaterThan(0), at(4), at(5));
    return x.mul(n2.x).add(y.mul(n2.y)).add(z.mul(n2.z));
  }
}
