// The stars and the Milky Way over the courts by night (pl-8sx), as godot/stars.gd, stars.gdshader
// and milky_way.gdshaderinc draw them: the Bright Star Catalogue (core/stars.py's stars.bin), each
// star a quad a few pixels across, turned by the sidereal clock the moon uses (moon.ts). They
// stand at no distance (only their direction is projected), so a pool's mirror shows them where
// they should be; the cloud dome is drawn after them and hides them.
import * as THREE from 'three/webgpu';
import {
  cameraPosition, cameraProjectionMatrix, cameraViewMatrix, clamp, dot, exp, float, floor, fract, instancedBufferAttribute,
  log, max, min, mix, normalize, positionGeometry, positionWorld, pow, screenSize, select, sin, smoothstep, step, time, uniform,
  varying, vec2, vec3, vec4,
} from 'three/tsl';
import type { Node } from 'three/webgpu';
import { toHorizon } from './moon';

export interface StarsAsset {
  kind: 'stars';
  path: string;
  params: { count: number; galactic: number[][] };
}

const FAR = 98; // m: behind the clouds (95) and the moon (97), inside the far plane (100)
const EXTINCTION = 0.25; // magnitudes lost per airmass
const SATURATION = 0.6; // night vision sees little colour

export class Stars {
  readonly mesh: THREE.Mesh;
  private readonly horizon = uniform(new THREE.Matrix3()); // equatorial -> world
  private readonly toGalactic = uniform(new THREE.Matrix3()); // world -> galactic
  private readonly brightness = uniform(0);
  private readonly faintest = uniform(6.5);
  private readonly milkyWay = uniform(0);
  private readonly galactic: THREE.Matrix3;

  private constructor(asset: StarsAsset, data: Float32Array) {
    const [a, b, c] = asset.params.galactic; // rows
    this.galactic = new THREE.Matrix3(a[0], a[1], a[2], b[0], b[1], b[2], c[0], c[1], c[2]);
    const n = asset.params.count;
    const where = new Float32Array(n * 4); // direction, magnitude
    const colour = new Float32Array(n * 4); // colour, a seed for the twinkle
    for (let i = 0; i < n; i++) {
      where.set(data.subarray(i * 7, i * 7 + 4), i * 4);
      colour.set(data.subarray(i * 7 + 4, i * 7 + 7), i * 4);
      const s = Math.sin(i * 12.9898) * 43758.5453;
      colour[i * 4 + 3] = s - Math.floor(s);
    }
    const star = instancedBufferAttribute(new THREE.InstancedBufferAttribute(where, 4), 'vec4') as unknown as Node<'vec4'>;
    const tint = instancedBufferAttribute(new THREE.InstancedBufferAttribute(colour, 4), 'vec4') as unknown as Node<'vec4'>;

    const dir = vec3(this.horizon.mul(star.xyz));
    const up = max(dir.y, 0);
    // Airmass (Rozenberg 1966): the light lost on the way in, and the twinkle, grow with it.
    const airmass = float(1).div(up.add(exp(up.mul(-11)).mul(0.025)));
    const mag = star.w.add(airmass.sub(1).mul(EXTINCTION));
    const seed = tint.w;
    const amp = min(pow(airmass, 1.2).mul(0.08), 0.5);
    const flicker = sin(time.mul(seed.mul(5).add(9)).add(seed.mul(61)))
      .mul(0.6)
      .add(sin(time.mul(fract(seed.mul(7.3)).mul(7).add(15)).add(seed.mul(23))).mul(0.4))
      .mul(amp)
      .add(1);
    // Compressed, so a display can hold the sky's range: the brightest also grow a little.
    const flux = pow(float(10), mag.sub(this.faintest).mul(-0.4)).mul(flicker);
    const radius = clamp(log(flux).div(Math.LN10).sub(1.5), 0, 2).mul(0.35).add(1).mul(1.3); // px
    const grey = vec3(dot(tint.xyz, vec3(0.2126, 0.7152, 0.0722)));
    const light = varying(mix(grey, tint.xyz, SATURATION).mul(pow(flux, 0.6).mul(0.06)).mul(this.brightness).mul(step(0, dir.y)));
    const corner = positionGeometry.xy;
    const clip = cameraProjectionMatrix.mul(vec4(cameraViewMatrix.mul(vec4(dir, 0)).xyz.mul(FAR), 1));

    const mat = new THREE.MeshBasicNodeMaterial({ transparent: true, depthWrite: false, fog: false, side: THREE.DoubleSide });
    mat.blending = THREE.AdditiveBlending;
    mat.vertexNode = vec4(clip.xy.add(corner.mul(radius.mul(2)).div(screenSize).mul(clip.w)), clip.zw);
    const r2 = dot(varying(corner), varying(corner));
    mat.colorNode = vec3(light).mul(exp(r2.mul(-3))).mul(step(r2, 1));
    const quad = new THREE.InstancedBufferGeometry();
    quad.setAttribute('position', new THREE.Float32BufferAttribute([-1, -1, 0, 1, -1, 0, 1, 1, 0, -1, 1, 0], 3));
    quad.setIndex([0, 1, 2, 0, 2, 3]);
    quad.instanceCount = n;
    this.mesh = new THREE.Mesh(quad, mat);
    this.mesh.frustumCulled = false;
    this.mesh.renderOrder = 0.5; // after the sky, before the clouds
    this.mesh.visible = false;
  }

  static async load(asset: StarsAsset): Promise<Stars> {
    const res = await fetch(`${import.meta.env.BASE_URL}assets/${asset.path}`);
    if (!res.ok) throw new Error(`${asset.path}: ${res.status}`);
    return new Stars(asset, new Float32Array(await res.arrayBuffer()));
  }

  /** Turn them to the hour. `bright` 0 is day; `faintest` the faintest magnitude seen. */
  update(day: number, hour: number, latitude: number, bright: number, faintest: number): void {
    this.mesh.visible = bright > 0;
    this.brightness.value = bright;
    this.faintest.value = faintest;
    // The band is as faint as the faintest stars: gone in a full moon's light.
    this.milkyWay.value = bright * THREE.MathUtils.smoothstep(faintest, 5.5, 6.5);
    const axis = (x: number, y: number, z: number) => toHorizon(day, hour, latitude, new THREE.Vector3(x, y, z));
    const turn = this.horizon.value.identity();
    const [x, y, z] = [axis(1, 0, 0), axis(0, 1, 0), axis(0, 0, 1)];
    turn.set(x.x, y.x, z.x, x.y, y.y, z.y, x.z, y.z, z.z);
    this.toGalactic.value.copy(this.galactic).multiply(turn.clone().transpose());
  }

  /** The Milky Way's light along the view, for the sky's colour. */
  milkyWayLight(): Node<'vec3'> {
    const hash = (q: Node<'vec3'>) => {
      const p = fract(q.mul(0.3183099).add(0.1)).mul(17);
      return fract(p.x.mul(p.y).mul(p.z).mul(p.x.add(p.y).add(p.z)));
    };
    const noise = (q: Node<'vec3'>) => {
      const i = floor(q);
      const t = fract(q);
      const f = t.mul(t).mul(float(3).sub(t.mul(2)));
      const at = (x: number, y: number, z: number) => hash(vec3(i.add(vec3(x, y, z))));
      const row = (y: number, z: number) => mix(at(0, y, z), at(1, y, z), f.x);
      return mix(mix(row(0, 0), row(1, 0), f.y), mix(row(0, 1), row(1, 1), f.y), f.z);
    };
    const d = normalize(positionWorld.sub(cameraPosition));
    const g = vec3(this.toGalactic.mul(d)).toVar();
    const b = g.z.clamp(-1, 1).asin();
    const centre = g.x.div(max(vec2(g.x, g.y).length(), 1e-4)).mul(0.5).add(0.5);
    const width = centre.mul(centre).mul(9).add(5).mul(Math.PI / 180);
    const grain = noise(g.mul(9)).mul(0.55).add(noise(g.mul(23)).mul(0.3)).add(noise(g.mul(57)).mul(0.15));
    const lane = b.sub(Math.PI / 180).div((3.5 * Math.PI) / 180);
    const rift = exp(lane.mul(lane).negate()).mul(smoothstep(0.6, 0.95, centre));
    const band = exp(b.mul(b).div(width.mul(width)).negate())
      .mul(pow(centre, 3).mul(0.75).add(0.25))
      .mul(grain.mul(grain).mul(1.2).add(0.25))
      .mul(float(1).sub(rift.mul(0.45).mul(noise(g.mul(15)).mul(0.8).add(0.6))))
      .mul(smoothstep(0, 0.3, max(d.y, 0)));
    return select(this.milkyWay.greaterThan(0), vec3(0.78, 0.82, 1).mul(band).mul(0.016).mul(this.milkyWay), vec3(0)) as unknown as Node<'vec3'>;
  }
}
