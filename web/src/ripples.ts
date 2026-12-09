// Ripples on the water (pl-s92.2), as Godot's (godot/space.gdshaderinc water_slope, kept by
// water.gd): a light breeze always, and up to eight rings spreading from where something
// fell in (a pebble: pl-s92.3). Each ring is a damped wave packet moving out at RING_SPEED,
// broadening and fading as it goes. Analytic, from the clock and the rings alone, so it costs
// a few dozen operations a pixel and needs no simulation. The water's surface slope (dh/dx,
// dh/dz) tilts its normal (the Fresnel) and shifts where it looks up its reflection.
import * as THREE from 'three/webgpu';
import { cos, exp, Fn, float, Loop, positionWorld, sqrt, step, uniform, uniformArray, vec2 } from 'three/tsl';
import type { Node } from 'three/webgpu';

const RINGS = 8;
const RING_SPEED = 0.45; // m/s
const RING_WAVELENGTH = 0.14; // m
const RING_LIFE = 8; // s

export class Ripples {
  /** Seconds, the clock the rings' start times are on. */
  readonly time = uniform(0);
  private rings = Array.from({ length: RINGS }, () => new THREE.Vector3(0, 0, -1e3)); // x, z, start
  private ringsNode = uniformArray(this.rings, 'vec3');
  private next = 0;

  /** A ring from (x, z), now. */
  drop(x: number, z: number): void {
    this.rings[this.next].set(x, z, this.time.value);
    this.next = (this.next + 1) % RINGS;
    this.ringsNode.array = this.rings;
  }

  update(seconds: number): void {
    this.time.value = seconds;
  }

  /** The water's slope (dh/dx, dh/dz) where it is drawn. */
  readonly slope: Node<'vec2'> = Fn(() => {
    const p = positionWorld.xz;
    const t = this.time;
    // The breeze: two crossing wave trains, a few millimetres.
    const a = p.x.mul(2.3).add(p.y.mul(0.7)).add(t.mul(1.1));
    const b = p.y.mul(3.7).sub(t.mul(1.6));
    const g = vec2(cos(a).mul(2.3), cos(a).mul(0.7).add(cos(b).mul(3.7)))
      .mul(0.004)
      .toVar();
    Loop(RINGS, ({ i }) => {
      const ring = this.ringsNode.element(i) as unknown as Node<'vec3'>;
      const age = t.sub(ring.z);
      const d = p.sub(ring.xy);
      const r = d.length().add(1e-4);
      const x = r.sub(age.mul(RING_SPEED));
      const w = age.mul(0.06).add(0.08);
      const envelope = exp(x.mul(x).div(w.mul(w)).negate())
        .mul(exp(age.mul(-0.5)))
        .div(sqrt(r.mul(4).add(1)));
      const live = step(0, age).mul(step(age, float(RING_LIFE)));
      const s = envelope.mul(cos(x.mul((2 * Math.PI) / RING_WAVELENGTH))).mul(0.35).mul(live);
      g.addAssign(d.div(r).mul(s));
    });
    return g;
  })() as Node<'vec2'>;
}
