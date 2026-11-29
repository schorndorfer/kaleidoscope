// Baked indirect light (pl-ocm's trial): a grid of probes across a room, path-traced in
// Blender (blender/bake_bounce.py). Each probe holds the light arriving from six directions,
// ±x, ±y, ±z (an "ambient cube"), so any surface is lit by its position and normal, whatever
// geometry draws it. It replaces the flat sky-plus-bounce term inside that room; the direct
// sun stays the exact per-pixel trace through the glass.
//
// A bake holds one moment (its sun's hour and day): away from that moment it's wrong.
import * as THREE from 'three/webgpu';
import { normalWorld, positionWorld, select, texture3D, vec3 } from 'three/tsl';
import type { Node } from 'three/webgpu';

interface BakeMeta {
  room: string;
  origin: [number, number, number]; // world position of the first probe (a cell centre)
  spacing: number; // metres between probes
  size: [number, number, number]; // probes along x, y, z
  hour: number;
  day: number;
  sun: number; // W/m²: the values are irradiance for a sun this strong
}

export class BakedLight {
  readonly meta: BakeMeta;
  private readonly grids: THREE.Data3DTexture[]; // +x, −x, +y, −y, +z, −z

  private constructor(meta: BakeMeta, grids: THREE.Data3DTexture[]) {
    this.meta = meta;
    this.grids = grids;
  }

  /** Load `<url>.json` and `<url>.bin` (float16 RGBA, six grids, x fastest). */
  static async load(url: string): Promise<BakedLight> {
    const meta = (await (await fetch(`${url}.json`)).json()) as BakeMeta;
    const data = new Uint16Array(await (await fetch(`${url}.bin`)).arrayBuffer());
    const [nx, ny, nz] = meta.size;
    const per = nx * ny * nz * 4;
    const grids = Array.from({ length: 6 }, (_, d) => {
      const t = new THREE.Data3DTexture(data.slice(d * per, (d + 1) * per), nx, ny, nz);
      t.type = THREE.HalfFloatType;
      t.format = THREE.RGBAFormat;
      t.minFilter = t.magFilter = THREE.LinearFilter;
      t.wrapS = t.wrapT = t.wrapR = THREE.ClampToEdgeWrapping;
      t.unpackAlignment = 1;
      t.needsUpdate = true;
      return t;
    });
    return new BakedLight(meta, grids);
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
