// Baked indirect light: a grid of probes across a room, path-traced in Blender
// (blender/bake_bounce.py). Each probe holds the light arriving from six directions,
// ±x, ±y, ±z (an "ambient cube"), so any surface is lit by its position and normal, whatever
// geometry draws it. It replaces the flat sky-plus-bounce term inside that room; the direct
// sun stays the exact per-pixel trace through the glass.
//
// A bake holds one moment (a day and an hour). There are several, through the day and the
// year; as the sun moves, the bakes whose sun was nearest its direction are blended, on the
// CPU, into one set of textures, so the shader reads six textures however many bakes there
// are (WebGPU allows 16 per shader stage).
import * as THREE from 'three/webgpu';
import { normalWorld, positionWorld, select, texture3D, vec3 } from 'three/tsl';
import type { Node } from 'three/webgpu';

interface BakeMeta {
  room: string;
  origin: [number, number, number]; // world position of the first probe (a cell centre)
  spacing: number; // metres between probes
  size: [number, number, number]; // probes along x, y, z
  sun: number; // W/m²: the values are irradiance for a sun this strong
  bakes: Array<{ day: number; hour: number; toward_sun: [number, number, number]; file: string }>;
}

/** Bakes whose sun was within this angle of the sun's direction take part in the blend,
 * fading out toward it. Bakes are two hours apart (about 25–30° of the sun's path). */
const BLEND_RADIUS = THREE.MathUtils.degToRad(30);

export class BakedLight {
  readonly meta: BakeMeta;
  private readonly grids: THREE.Data3DTexture[]; // +x, −x, +y, −y, +z, −z: the blend
  private readonly bakes: Float32Array[]; // each bake's RGB, direction-major, x fastest
  private readonly suns: THREE.Vector3[];
  private weights: number[] = [];
  /** Directions (0–5) still to blend for the current weights: one per frame (see `step`). */
  private pending: number[] = [];
  /** Milliseconds the last direction's blend took (for the performance notes). */
  lastBlendMs = 0;

  private constructor(meta: BakeMeta, bakes: Float32Array[]) {
    this.meta = meta;
    this.bakes = bakes;
    this.suns = meta.bakes.map((b) => new THREE.Vector3(...b.toward_sun));
    const [nx, ny, nz] = meta.size;
    this.grids = Array.from({ length: 6 }, () => {
      const t = new THREE.Data3DTexture(new Uint16Array(nx * ny * nz * 4), nx, ny, nz);
      t.type = THREE.HalfFloatType;
      t.format = THREE.RGBAFormat;
      t.minFilter = t.magFilter = THREE.LinearFilter;
      t.wrapS = t.wrapT = t.wrapR = THREE.ClampToEdgeWrapping;
      t.unpackAlignment = 1;
      return t;
    });
  }

  /** Load the manifest `<url>.json` and every bake it lists (float16 RGBA, six grids). */
  static async load(url: string): Promise<BakedLight> {
    const meta = (await (await fetch(`${url}.json`)).json()) as BakeMeta;
    const dir = url.slice(0, url.lastIndexOf('/') + 1);
    const bakes = await Promise.all(
      meta.bakes.map(async (b) => {
        const half = new Uint16Array(await (await fetch(dir + b.file)).arrayBuffer());
        const rgb = new Float32Array((half.length / 4) * 3);
        for (let i = 0, j = 0; i < half.length; i += 4, j += 3) {
          rgb[j] = THREE.DataUtils.fromHalfFloat(half[i]);
          rgb[j + 1] = THREE.DataUtils.fromHalfFloat(half[i + 1]);
          rgb[j + 2] = THREE.DataUtils.fromHalfFloat(half[i + 2]);
        }
        return rgb;
      }),
    );
    return new BakedLight(meta, bakes);
  }

  /** Set the blend for the sun's direction `sunDir` (unit, toward the sun). Nothing changes
   * unless a weight moves by 1 %; then the six grids are re-blended one per frame (`step`),
   * as a whole blend takes ~15 ms. The first blend is done at once. */
  update(sunDir: THREE.Vector3): void {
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
    w = w.map((x) => x / sum);
    const first = this.weights.length === 0;
    if (!first && w.every((x, i) => Math.abs(x - this.weights[i]) < 0.01)) return;
    this.weights = w;
    this.pending = [0, 1, 2, 3, 4, 5];
    if (first) while (this.pending.length) this.step();
  }

  /** Blend one grid still waiting for the current weights. Call once a frame. */
  step(): void {
    const d = this.pending.shift();
    if (d === undefined) return;
    const start = performance.now();
    const used = this.weights.flatMap((x, i) => (x > 0 ? [[x, i] as const] : []));
    const n = this.meta.size[0] * this.meta.size[1] * this.meta.size[2];
    const toHalf = THREE.DataUtils.toHalfFloat;
    const out = this.grids[d].image.data as Uint16Array;
    const base = d * n * 3;
    for (let p = 0; p < n; p++) {
      let r = 0;
      let g = 0;
      let b = 0;
      const k = base + p * 3;
      for (const [x, i] of used) {
        const src = this.bakes[i];
        r += x * src[k];
        g += x * src[k + 1];
        b += x * src[k + 2];
      }
      out[p * 4] = toHalf(r);
      out[p * 4 + 1] = toHalf(g);
      out[p * 4 + 2] = toHalf(b);
      out[p * 4 + 3] = 0x3c00; // 1.0
    }
    this.grids[d].needsUpdate = true;
    this.lastBlendMs = performance.now() - start;
  }

  /** The bakes in the current blend, as "day:hour ×weight", for the console. */
  describe(): string {
    return this.meta.bakes
      .flatMap((b, i) => (this.weights[i] > 0 ? [`${b.day}:${b.hour} ×${this.weights[i].toFixed(2)}`] : []))
      .join(', ');
  }

  /** Irradiance (in the bake's units, W/m² for its sun) arriving at a surface at P facing N.
   * The lookup is half a cell out along the normal, so a surface reads the probes in front
   * of it, not the ones behind its wall. */
  light(P: Node<'vec3'> = positionWorld, N: Node<'vec3'> = normalWorld): Node<'vec3'> {
    const { origin, spacing, size } = this.meta;
    const q = P.add(N.mul(spacing * 0.5));
    // Cell centre i sits at texture coordinate (i + 0.5) / n.
    const uvw = q
      .sub(vec3(...origin))
      .div(spacing)
      .add(0.5)
      .div(vec3(...size));
    const at = (d: number) => texture3D(this.grids[d], uvw).rgb;
    const n2 = N.mul(N); // the ambient cube's weights: they sum to 1
    const x = select(N.x.greaterThan(0), at(0), at(1));
    const y = select(N.y.greaterThan(0), at(2), at(3));
    const z = select(N.z.greaterThan(0), at(4), at(5));
    return x.mul(n2.x).add(y.mul(n2.y)).add(z.mul(n2.z));
  }
}
