/**
 * The clouds over the open courts (pl-2rl.1), the same field as Godot's (clouds.gdshaderinc,
 * clouds.gd) and the core's (core/weather.py): a seamless noise, stored at 16 bits in its red
 * and green channels, read at two scales each less its drift, mixed, and cut at a threshold
 * measured from the field so that the cover is the share of the sky in cloud. Clouds lie on
 * a flat layer `height` up; a point is in a cloud's shadow where its ray toward the sun
 * crosses the layer in cloud, and the sky shows the layer where the eye's ray crosses it.
 *
 * The drift follows the sky's clock (day and hour, in seconds) plus the time the page has
 * run, worked out in double precision here and handed to the shaders wrapped into one
 * texture repeat: at day 172 the clock is 1.5e7 s, too large for a shader's float32.
 */
import * as THREE from 'three/webgpu';
import { cameraPosition, float, max, mix, normalize, pow, positionWorld, select, smoothstep, texture, uniform, vec2, vec3 } from 'three/tsl';
import type { Node } from 'three/webgpu';

const RUSH = 40; // how much faster the field drifts while clearing the sun

export interface CloudParams {
  height: number;
  scales: [number, number];
  weights: [number, number];
  speeds: [number, number];
  wind: [number, number];
  softness: number;
  shadow: number;
  thresholds: number[]; // cover 0, 1/n, … 1
  cover: number; // the default
}

export interface CloudAsset {
  id: string;
  kind: 'clouds';
  path: string;
  params: CloudParams;
}

export class Clouds {
  readonly offsets = uniform(new THREE.Vector4()); // u1, v1, u2, v2: each scale's drift
  readonly shape = uniform(new THREE.Vector4()); // height, 1/scale 1, 1/scale 2, softness
  readonly mixing = uniform(new THREE.Vector4()); // weight 1, weight 2, threshold, shadow
  readonly params: CloudParams;
  readonly tex: THREE.Texture;
  cover: number;
  /** The sun's share where the eye is, for the light that isn't traced per point. */
  share = 1;
  private clearing: { t: number; ramp: number } | null = null;

  /** Speed the field's drift up, easing in over `seconds`, until the sun's share at the eye
   * is 0.95 or more, then back to the wind's own speed: a real cloud drifting off the sun,
   * never one staged (pl-0z9.4). Gives up after three times `seconds`. */
  clearSun(seconds: number): void {
    if (this.share < 0.95) this.clearing = { t: 0, ramp: seconds };
  }
  private elapsed = 0;
  private pixels: Uint8ClampedArray | null = null;
  private size = 0;

  constructor(params: CloudParams, tex: THREE.Texture, cover: number) {
    this.params = params;
    this.tex = tex;
    this.cover = cover;
    tex.wrapS = tex.wrapT = THREE.RepeatWrapping;
    tex.colorSpace = THREE.NoColorSpace; // data, not colour
    tex.flipY = false; // row 0 at v = 0, as the core and Godot read it
    const [s1, s2] = params.scales;
    this.shape.value.set(params.height, 1 / s1, 1 / s2, params.softness);
    this.mixing.value.set(params.weights[0], params.weights[1], this.threshold(cover), params.shadow);
  }

  /** Load the asset; `cover` below 0 takes the manifest's default. */
  static async load(asset: CloudAsset, cover: number): Promise<Clouds> {
    const tex = await new THREE.TextureLoader().loadAsync(`${import.meta.env.BASE_URL}assets/${asset.path}`);
    const clouds = new Clouds(asset.params, tex, cover < 0 ? asset.params.cover : cover);
    const img = tex.image as HTMLImageElement | ImageBitmap;
    const canvas = document.createElement('canvas');
    canvas.width = img.width;
    canvas.height = img.height;
    const ctx = canvas.getContext('2d', { willReadFrequently: true })!;
    ctx.drawImage(img, 0, 0);
    clouds.pixels = ctx.getImageData(0, 0, img.width, img.height).data;
    clouds.size = img.width;
    return clouds;
  }

  /** The threshold for a cover, between the manifest table's steps. */
  threshold(c: number): number {
    const t = this.params.thresholds;
    const steps = t.length - 1;
    const f = Math.min(Math.max(c, 0), 1) * steps;
    const i = Math.min(Math.floor(f), steps - 1);
    return t[i] + (t[i + 1] - t[i]) * (f - i);
  }

  setCover(c: number): void {
    this.cover = c;
    this.mixing.value.z = this.threshold(c);
  }

  /** The 16-bit noise at `uv` (repeats), read at mip `lod`. */
  private noiseAt(uv: Node<'vec2'>, lod: Node<'float'>): Node<'float'> {
    const rg = texture(this.tex, uv).level(lod);
    return rg.r.mul(65280).add(rg.g.mul(255)).div(65535);
  }

  /** Cloud density (0–1) at a point of the layer. */
  density(xz: Node<'vec2'>, lod: Node<'float'> = float(0)): Node<'float'> {
    const o = this.offsets;
    const n = this.mixing.x
      .mul(this.noiseAt(xz.mul(this.shape.y).sub(vec2(o.x, o.y)), lod))
      .add(this.mixing.y.mul(this.noiseAt(xz.mul(this.shape.z).sub(vec2(o.z, o.w)), lod)));
    return smoothstep(this.mixing.z.sub(this.shape.w), this.mixing.z.add(this.shape.w), n);
  }

  /** The share of the sun reaching P along `sun` (unit, toward it) under the clouds. */
  sunShare(P: Node<'vec3'>, sun: Node<'vec3'>): Node<'float'> {
    const t = this.shape.x.sub(P.y).div(max(sun.y, 1e-4));
    const at = vec2(vec2(P.x, P.z).add(vec2(sun.x, sun.z).mul(t)));
    const shaded = float(1).sub(this.mixing.w.mul(this.density(at)));
    return select(sun.y.greaterThan(1e-4), shaded, float(1));
  }

  /** The layer drawn in the sky: a dome to keep on the camera, inside the sky. `sun` is toward
   * the sun; `bright` the light on the clouds (the sky's brightness, as the viewer draws it);
   * `strength` the sun's (0–1). */
  dome(sun: Node<'vec3'>, bright: Node<'float'>, strength: Node<'float'>): THREE.Mesh {
    const d = normalize(positionWorld.sub(cameraPosition));
    const t = this.shape.x.sub(cameraPosition.y).div(max(d.y, 1e-3));
    const at = vec2(vec2(cameraPosition.x, cameraPosition.z).add(vec2(d.x, d.z).mul(t)));
    // Further off, a pixel covers more of the layer: a coarser mip keeps it smooth.
    const lod = pow(float(1).div(max(d.y, 0.02)), 1.2).log2().clamp(0, 6);
    const c = this.density(at, lod).mul(smoothstep(0.015, 0.12, d.y));
    // Self-shading: more cloud a little way toward the sun puts this side in shade.
    const sunWay = vec2(normalize(vec2(sun.x, sun.z).add(1e-4)).mul(220));
    const ahead = this.density(vec2(at.add(sunWay)), lod);
    const selfShade = ahead.sub(c).mul(1.5).add(c.mul(0.45)).clamp(0, 1);
    const forward = pow(max(d.dot(sun), 0), 6);
    const lit = vec3(0.97, 0.96, 0.94).mul(bright).mul(forward.mul(1.5).add(1.8)).mul(mix(0.55, 1, strength));
    const shade = vec3(0.66, 0.7, 0.8).mul(bright).mul(1.15);
    const mat = new THREE.MeshBasicNodeMaterial({ side: THREE.BackSide, transparent: true, depthWrite: false, fog: false });
    mat.colorNode = mix(lit, shade, selfShade);
    mat.opacityNode = select(d.y.greaterThan(0), c, float(0));
    // Just inside the camera's far plane (100 m), so what's nearer hides it; the sky (drawn at
    // the far depth) lies behind it. Keep it on the camera (main.ts's loop).
    const mesh = new THREE.Mesh(new THREE.SphereGeometry(95, 48, 24), mat);
    mesh.frustumCulled = false;
    mesh.renderOrder = 1; // after the sky
    return mesh;
  }

  /** The 16-bit noise at texel (x, y), wrapping. */
  private noise(x: number, y: number): number {
    const n = this.size;
    const i = (((((y % n) + n) % n) * n + (((x % n) + n) % n)) * 4) | 0;
    const p = this.pixels!;
    return (p[i] * 256 + p[i + 1]) / 65535;
  }

  /** Cloud density at a layer point, on the CPU (bilinear, texel centres at (i + ½)/n). */
  densityAt(x: number, z: number): number {
    if (!this.pixels) return 0;
    const n = this.size;
    const o = this.offsets.value;
    const offs = [
      [o.x, o.y],
      [o.z, o.w],
    ];
    let v = 0;
    for (let k = 0; k < 2; k++) {
      const u = (x / this.params.scales[k] - offs[k][0]) * n - 0.5;
      const w = (z / this.params.scales[k] - offs[k][1]) * n - 0.5;
      const x0 = Math.floor(u);
      const y0 = Math.floor(w);
      const fx = u - x0;
      const fy = w - y0;
      const a = this.noise(x0, y0) * (1 - fx) + this.noise(x0 + 1, y0) * fx;
      const b = this.noise(x0, y0 + 1) * (1 - fx) + this.noise(x0 + 1, y0 + 1) * fx;
      v += this.params.weights[k] * (a * (1 - fy) + b * fy);
    }
    const t = this.threshold(this.cover);
    const s = Math.min(Math.max((v - (t - this.params.softness)) / (2 * this.params.softness), 0), 1);
    return s * s * (3 - 2 * s);
  }

  /** Drift the field to the sky's day and hour (plus `dt` more of the page's time), and
   * return the sun's share at `eye`. */
  update(day: number, hour: number, dt: number, sunDir: THREE.Vector3, eye: THREE.Vector3): number {
    // Clearing the sun (clearSun): the same clouds on the same wind, only faster for a while.
    let rate = 1;
    if (this.clearing) {
      const c = this.clearing;
      c.t += dt;
      const s = Math.min(c.t / c.ramp, 1);
      rate = 1 + (RUSH - 1) * s * s * (3 - 2 * s);
      if (this.share >= 0.95 || c.t > 3 * c.ramp) this.clearing = null;
    }
    this.elapsed += dt * rate;
    const seconds = (day * 24 + hour) * 3600 + this.elapsed;
    const wrap = (v: number) => ((v % 1) + 1) % 1;
    const { wind, speeds, scales } = this.params;
    this.offsets.value.set(
      wrap((wind[0] * speeds[0] * seconds) / scales[0]),
      wrap((wind[1] * speeds[0] * seconds) / scales[0]),
      wrap((wind[0] * speeds[1] * seconds) / scales[1]),
      wrap((wind[1] * speeds[1] * seconds) / scales[1]),
    );
    if (sunDir.y <= 1e-4 || this.cover <= 0) return (this.share = 1);
    const t = (this.params.height - eye.y) / sunDir.y;
    this.share = 1 - this.params.shadow * this.densityAt(eye.x + t * sunDir.x, eye.z + t * sunDir.z);
    return this.share;
  }
}
