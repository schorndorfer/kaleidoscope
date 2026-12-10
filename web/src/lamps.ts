// The lamps a space hangs in its rooms (the layout's "lamps"; pl-7n6), lit after dark, as
// godot/lamps.gd: a warm light at each flame, its bowl glowing, the haze round it, and a little
// light bounced about the room. Columns shade it, traced as they are for the sun; the walls
// needn't be, since the light stays in the lamps' own room.
import * as THREE from 'three/webgpu';
import { cameraPosition, dot, float, Fn, If, Loop, max, normalWorld, positionWorld, pow, smoothstep, uniform, uniformArray, uv, vec3, vec4 } from 'three/tsl';
import type { Node } from 'three/webgpu';
import { columnRows, inZoneBox, intoRoom, rowClear, type Column, type DaylightZone } from './glassLight';

export interface LampJSON {
  flame: [number, number, number];
  room: string;
}

/** The mesh that holds a flame (persia/lamps.py). */
export const LAMP_ASSET = 'hanging-lamp';

const FLAME = new THREE.Color().setRGB(1.0, 0.62, 0.3, THREE.LinearSRGBColorSpace);
// Godot's, times the sun there over the sun here (2 / (5 / π)).
const UNITS = 1.257;
const ENERGY = 0.11 * UNITS;
const FILL = 0.0018 * UNITS;
const BOWL = 0.16 * UNITS;
const REACH = 9; // m
const HAZE = 0.0035; // the glow in the air, 1 m from a flame across the view
const HAZE_RADIUS = 1.6; // m

export class Lamps {
  /** 0 by day to 1 at night (moon.ts `stars`). */
  readonly lit = uniform(0);
  /** The haze round each flame. */
  readonly haze: THREE.Group;
  private readonly at: Array<THREE.Vector3>;
  private readonly zone: DaylightZone;
  private readonly rows;

  /** `zone` is the room they hang in, `columns` the columns standing in it. */
  constructor(
    lamps: LampJSON[],
    zone: DaylightZone,
    columns: Column[],
  ) {
    this.at = lamps.map((l) => new THREE.Vector3(...l.flame));
    this.zone = zone;
    this.rows = columnRows(columns, 'x').rows;
    this.haze = this.makeHaze();
  }

  /** The lamps' light on this fragment, before its albedo. */
  light(): Node<'vec3'> {
    return Fn(() => {
      const sum = vec3(0).toVar();
      const P = intoRoom(positionWorld);
      If(this.lit.greaterThan(0).and(inZoneBox(P, this.zone)).and(P.y.greaterThan(-0.1)), () => {
        const flames = uniformArray(this.at, 'vec3');
        const total = float(0).toVar();
        Loop(this.at.length, ({ i }) => {
          const to = vec3(flames.element(i) as unknown as Node<'vec3'>).sub(P).toVar();
          const d = max(to.length(), 0.05).toVar();
          const L = to.div(d).toVar();
          const facing = dot(normalWorld, L).toVar();
          If(d.lessThan(REACH).and(facing.greaterThan(0)), () => {
            let clear: Node<'float'> = float(1);
            for (const row of this.rows) clear = clear.mul(rowClear(P, L, d, row));
            const edge = float(1).sub(pow(d.div(REACH), 4)); // to nothing at its reach, as Godot's
            total.addAssign(facing.mul(clear).mul(edge).mul(edge).div(d.mul(d)));
          });
        });
        sum.assign(vec3(FLAME.r, FLAME.g, FLAME.b).mul(total.mul(ENERGY).add(FILL)).mul(this.lit));
      });
      return sum;
    })() as unknown as Node<'vec3'>;
  }

  /** A bowl's own glow: brightest where you look through to the flame, amber at the edges. */
  bowl(albedo: Node<'vec3'>): Node<'vec3'> {
    const heart = pow(max(dot(normalWorld, cameraPosition.sub(positionWorld).normalize()), 0), 2.5);
    const through = vec3(0.16, 0.1, 0.05).mul(heart.oneMinus()).add(heart);
    return albedo.mul(vec3(FLAME.r, FLAME.g, FLAME.b)).mul(through).mul(BOWL).mul(this.lit);
  }

  /** Light scattered toward the eye near a flame falls off as one over the distance the gaze
   * passes it at. */
  private makeHaze(): THREE.Group {
    const mat = new THREE.SpriteNodeMaterial({ transparent: true, depthWrite: false, blending: THREE.AdditiveBlending });
    const r = uv().sub(0.5).length().mul(2); // 0 at the flame, 1 at the edge
    const glow = float(HAZE).div(r.mul(HAZE_RADIUS).add(0.08)).mul(smoothstep(0, 1, r.oneMinus()));
    mat.colorNode = vec4(vec3(FLAME.r, FLAME.g, FLAME.b).mul(glow).mul(this.lit), 1);
    const group = new THREE.Group();
    for (const at of this.at) {
      const s = new THREE.Sprite(mat);
      s.position.copy(at);
      s.scale.setScalar(2 * HAZE_RADIUS);
      group.add(s);
    }
    group.visible = false;
    return group;
  }

  update(dark: number): void {
    this.lit.value = dark;
    this.haze.visible = dark > 0;
  }
}
