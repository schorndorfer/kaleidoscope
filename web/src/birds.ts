// The garden's birds (pl-v2f.7), as Godot's (godot/birds.gd): each plays back its round from
// the layout (core persia/birds.py), sitting on a perch, glancing about and, if it feeds on
// the ground, pecking; or flying a low arc to the next, flapping. A body and two wings each
// (one wing mesh, the left mirrored), shown only in flight.
import * as THREE from 'three/webgpu';

export interface BirdJSON {
  species: string;
  body: string;
  wing: string;
  period: number;
  stand: number;
  flap_hz: number;
  pecks: boolean;
  stops: Array<[number, number, number, number, number]>; // x, y, z, arrive, leave
}

export interface Pose {
  at: THREE.Vector3; // the feet
  yaw: number;
  pitch: number;
  flap: number | null; // the wings' angle, null when perched
}

function heading(a: THREE.Vector3, b: THREE.Vector3, fallback: number): number {
  const dx = b.x - a.x;
  const dz = b.z - a.z;
  return Math.hypot(dx, dz) < 1e-4 ? fallback : Math.atan2(-dz, dx); // turning +x toward the travel
}

const at = (s: number[]) => new THREE.Vector3(s[0], s[1], s[2]);

/** Where bird i is at time t (seconds): the same arithmetic as birds.gd pose(). */
export function pose(b: BirdJSON, i: number, time: number): Pose {
  const n = b.stops.length;
  const tt = ((time % b.period) + b.period) % b.period;
  let k = 0;
  for (let j = 0; j < n; j++) if (b.stops[j][3] <= tt) k = j;
  const here = at(b.stops[k]);
  if (tt <= b.stops[k][4]) {
    const before = at(b.stops[(k - 1 + n) % n]);
    const g = Math.floor(tt * 0.6 + i * 0.37);
    const yaw = heading(before, here, i * 1.1) + 0.6 * Math.sin(g * 2.1 + i);
    const pitch = b.pecks ? -0.7 * Math.max(0, Math.sin(tt * 2.3 + i * 1.7)) ** 12 : 0;
    return { at: here, yaw, pitch, flap: null };
  }
  const next = at(b.stops[(k + 1) % n]);
  const arrive = k + 1 < n ? b.stops[k + 1][3] : b.period;
  const s = (tt - b.stops[k][4]) / (arrive - b.stops[k][4]);
  const d = next.clone().sub(here);
  const h = 0.3 + 0.12 * d.length();
  const p = here.clone().addScaledVector(d, s);
  p.y += 4 * h * s * (1 - s);
  const climb = d.y + 4 * h * (1 - 2 * s);
  const pitch = THREE.MathUtils.clamp(Math.atan2(climb, Math.max(Math.hypot(d.x, d.z), 0.1)) * 0.6, -0.6, 0.6);
  const flap = s > 0.85 ? 0.5 : 0.15 + 0.8 * Math.sin(2 * Math.PI * b.flap_hz * tt + i);
  return { at: p, yaw: heading(here, next, 0), pitch, flap };
}

/** The flock's meshes, moved each frame by update(). */
export class Flock {
  private parts: Array<[THREE.Mesh, THREE.Mesh, THREE.Mesh]> = [];
  private q = new THREE.Quaternion();
  private q2 = new THREE.Quaternion();
  private static X = new THREE.Vector3(1, 0, 0);
  private static Y = new THREE.Vector3(0, 1, 0);
  private static Z = new THREE.Vector3(0, 0, 1);

  private birds: BirdJSON[];

  constructor(
    birds: BirdJSON[],
    body: (b: BirdJSON) => THREE.Mesh,
    wing: (b: BirdJSON) => THREE.Mesh,
    scene: THREE.Scene,
  ) {
    this.birds = birds;
    for (const b of birds) {
      const trio: [THREE.Mesh, THREE.Mesh, THREE.Mesh] = [body(b), wing(b), wing(b)];
      trio[2].scale.set(1, 1, -1); // the left wing, mirrored
      for (const m of trio) {
        m.matrixAutoUpdate = true;
        scene.add(m);
      }
      this.parts.push(trio);
    }
  }

  update(time: number): void {
    this.birds.forEach((b, i) => {
      const [body, right, left] = this.parts[i];
      const p = pose(b, i, time);
      this.q.setFromAxisAngle(Flock.Y, p.yaw).multiply(this.q2.setFromAxisAngle(Flock.Z, p.pitch));
      body.position.copy(p.at).setY(p.at.y + b.stand);
      body.quaternion.copy(this.q);
      right.visible = left.visible = p.flap !== null;
      if (p.flap === null) return;
      // three applies the mirror (scale) before the turn, so the left wing turns the other way
      // to rise with the right (Godot mirrors after the flap: birds.gd).
      for (const [w, flap] of [
        [right, p.flap],
        [left, -p.flap],
      ] as const) {
        w.position.copy(body.position);
        w.quaternion.copy(this.q).multiply(this.q2.setFromAxisAngle(Flock.X, flap));
      }
    });
  }
}
