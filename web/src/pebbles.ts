// Pebbles thrown into the pool (pl-s92.3), as Godot's (godot/water.gd throw): if the aim
// meets a pool's water within 15 m, a pebble arcs there from about where your hand is; where
// it falls in, a ring spreads (ripples.ts) and a few drops splash up. T throws where you look;
// a click (without a drag) throws where you click.
import * as THREE from 'three/webgpu';
import type { PoolJSON } from './layout';
import type { Ripples } from './ripples';

interface Flight {
  from: THREE.Vector3;
  to: THREE.Vector3;
  start: number;
  time: number;
  arc: number;
  pebble: THREE.Mesh | null;
  drops: Array<{ mesh: THREE.Mesh; v: THREE.Vector3 }>;
}

export class Pebbles {
  private flights: Flight[] = [];
  private stone = new THREE.MeshStandardNodeMaterial({ color: 0x6b6660, roughness: 0.8 });
  private spray = new THREE.MeshBasicNodeMaterial({ color: 0xd9e6f2 });
  private pebbleShape = new THREE.SphereGeometry(0.022, 10, 6);
  private dropShape = new THREE.SphereGeometry(0.008, 6, 3);
  private now = 0;
  private pools: PoolJSON[];
  private ripples: Ripples;
  private scene: THREE.Scene;
  /** Where a pebble falls in (the plop: sound.ts). */
  onLand: ((at: THREE.Vector3) => void) | null = null;

  constructor(pools: PoolJSON[], ripples: Ripples, scene: THREE.Scene) {
    this.pools = pools;
    this.ripples = ripples;
    this.scene = scene;
  }

  /** Throw from `eye` along `aim`; false (and nothing thrown) if it would miss the water. */
  throw(eye: THREE.Vector3, aim: THREE.Vector3): boolean {
    const dir = aim.clone().normalize();
    if (dir.y > -0.02) return false;
    for (const p of this.pools) {
      const h = (p.base ?? 0) + p.water_level;
      const d = (h - eye.y) / dir.y;
      const hit = eye.clone().addScaledVector(dir, d);
      if (d > 15 || Math.abs(hit.x - p.center[0]) > p.width / 2 || Math.abs(hit.z - p.center[1]) > p.length / 2) continue;
      const flat = new THREE.Vector3(dir.x, 0, dir.z).normalize();
      const side = flat.clone().cross(new THREE.Vector3(0, 1, 0));
      const from = eye.clone().add(new THREE.Vector3(0, -0.3, 0)).addScaledVector(flat, 0.3).addScaledVector(side, 0.2);
      const dist = from.distanceTo(hit);
      const pebble = new THREE.Mesh(this.pebbleShape, this.stone);
      pebble.position.copy(from);
      this.scene.add(pebble);
      this.flights.push({ from, to: hit, start: this.now, time: 0.35 + 0.05 * dist, arc: 0.15 + 0.08 * dist, pebble, drops: [] });
      return true;
    }
    return false;
  }

  update(seconds: number, dt: number): void {
    this.now = seconds;
    this.flights = this.flights.filter((f) => {
      const s = (seconds - f.start) / f.time;
      if (s < 1 && f.pebble) {
        f.pebble.position.lerpVectors(f.from, f.to, s).y += 4 * f.arc * s * (1 - s);
        return true;
      }
      if (f.pebble) {
        // In: a ring, and the splash.
        this.scene.remove(f.pebble);
        f.pebble = null;
        this.ripples.drop(f.to.x, f.to.z);
        this.onLand?.(f.to);
        for (let k = 0; k < 7; k++) {
          const a = (2 * Math.PI * k) / 7 + 0.4;
          const out = 0.25 + 0.2 * ((k * 0.618) % 1);
          const mesh = new THREE.Mesh(this.dropShape, this.spray);
          mesh.position.copy(f.to);
          this.scene.add(mesh);
          f.drops.push({ mesh, v: new THREE.Vector3(Math.cos(a) * out, 1.3 + 0.5 * ((k * 0.382) % 1), Math.sin(a) * out) });
        }
      }
      f.drops = f.drops.filter((d) => {
        d.v.y -= 9.8 * dt;
        d.mesh.position.addScaledVector(d.v, dt);
        if (d.mesh.position.y >= f.to.y) return true;
        this.scene.remove(d.mesh);
        return false;
      });
      return f.drops.length > 0;
    });
  }
}
