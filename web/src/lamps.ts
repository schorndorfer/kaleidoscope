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

/** The meshes that hold a flame (persia/lamps.py) have names starting so. */
export const LAMP_ASSET = 'hanging-lamp';

/** A room with lamps: its box, the flames in it and the columns standing in it. */
export interface LampRoom {
  zone: DaylightZone;
  /** The passages through its walls (shell rooms with a door to it), which its lamps light too. */
  passages: DaylightZone[];
  lamps: LampJSON[];
  columns: Column[];
  /** Its floor's height: the lamps light nothing below it (the baths are sunk 3 m). */
  floor: number;
}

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
  /** How brightly they burn now: 0 by day to the night's level (lamplight.ts) after dark. */
  readonly lit = uniform(0);
  /** 0 by day to 1 at night (moon.ts `stars`), whatever their level. */
  dark = 0;
  /** The haze round each flame. */
  readonly haze: THREE.Group;
  private readonly rooms;

  constructor(rooms: LampRoom[]) {
    this.rooms = rooms.map(({ zone, passages, lamps, columns, floor }) => ({
      zones: [zone, ...passages],
      at: lamps.map((l) => new THREE.Vector3(...l.flame)),
      rows: columnRows(columns, 'x').rows,
      floor,
    }));
    this.haze = this.makeHaze();
  }

  /** The lamps' light on this fragment, before its albedo. In a wall's set-back arches
   * `bounced` is the share of the room's bounced light that reaches in. */
  light(bounced: Node<'float'> = float(1)): Node<'vec3'> {
    return Fn(() => {
      const sum = vec3(0).toVar();
      const P = intoRoom(positionWorld);
      for (const { zones, at, rows, floor } of this.rooms) {
        const inside = zones.map((z) => inZoneBox(P, z)).reduce((a, b) => a.or(b));
        If(this.lit.greaterThan(0).and(inside).and(P.y.greaterThan(floor - 0.1)), () => {
          const flames = uniformArray(at, 'vec3');
          const total = float(0).toVar();
          Loop(at.length, ({ i }) => {
            const to = vec3(flames.element(i) as unknown as Node<'vec3'>).sub(P).toVar();
            const d = max(to.length(), 0.05).toVar();
            const L = to.div(d).toVar();
            const facing = dot(normalWorld, L).toVar();
            If(d.lessThan(REACH).and(facing.greaterThan(0)), () => {
              let clear: Node<'float'> = float(1);
              for (const row of rows) clear = clear.mul(rowClear(P, L, d, row));
              const edge = float(1).sub(pow(d.div(REACH), 4)); // to nothing at its reach, as Godot's
              total.addAssign(facing.mul(clear).mul(edge).mul(edge).div(d.mul(d)));
            });
          });
          sum.assign(vec3(FLAME.r, FLAME.g, FLAME.b).mul(total.mul(ENERGY).add(bounced.mul(FILL))).mul(this.lit));
        });
      }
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
    for (const at of this.rooms.flatMap((r) => r.at)) {
      const s = new THREE.Sprite(mat);
      s.position.copy(at);
      s.scale.setScalar(2 * HAZE_RADIUS);
      group.add(s);
    }
    group.visible = false;
    return group;
  }

  /** `dark`: 0 by day to 1 at night; `level`: how brightly they burn (lamplight.ts). */
  update(dark: number, level = 1): void {
    this.dark = dark;
    this.lit.value = dark * level;
    this.haze.visible = this.lit.value > 0;
  }
}
