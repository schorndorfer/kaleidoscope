// What lies under the water (pl-s92.5), as Godot's (space.gdshaderinc underwater): the eye's
// ray, bent into the water through its (rippled) surface, met by the pool's tiled floor or
// sides, and tinted by the water it went through (red fading first), there and back for the
// light. Looking straight down you see the tiles; across the pool the mirror takes over (the
// Fresnel, in floor.ts).
import * as THREE from 'three/webgpu';
import { abs, cameraPosition, exp, float, min, max, positionWorld, refract, select, texture, vec3, vec4 } from 'three/tsl';
import type { Node } from 'three/webgpu';
import type { PoolJSON } from './layout';

const ABSORB = vec3(0.9, 0.3, 0.22); // per metre
const DEEP = vec3(0.01, 0.05, 0.06); // the water's own colour, where it's deep

/** The colour under the water's surface where it's drawn, for the pools whose water lies at
 * one height (one material serves them all: floor.ts), seen through the surface normal `N`. */
export function underwater(pools: PoolJSON[], tiles: THREE.Texture, N: Node<'vec3'>): Node<'vec3'> {
  const P = positionWorld;
  // The pool holding this point: its water's box (x0, z0, x1, z1) and its floor.
  let box: Node<'vec4'> = vec4(-1e3, -1e3, 1e3, 1e3);
  let floorY: Node<'float'> = float(-1e3);
  for (const p of pools) {
    const [x, z] = p.center;
    const w = p.width / 2;
    const l = p.length / 2;
    const inside = abs(P.x.sub(x)).lessThanEqual(w + 0.01).and(abs(P.z.sub(z)).lessThanEqual(l + 0.01));
    box = select(inside, vec4(x - w, z - l, x + w, z + l), box);
    floorY = select(inside, float((p.base ?? 0) + p.water_level - (p.depth ?? 0.6)), floorY);
  }
  const look = P.sub(cameraPosition).normalize();
  const bent = refract(look, N, 1 / 1.33);
  const r = vec3(bent.x, min(bent.y, -1e-3), bent.z).normalize();
  const tf = floorY.sub(P.y).div(r.y);
  const tx = select(abs(r.x).lessThan(1e-5), float(1e9), select(r.x.greaterThan(0), box.z, box.x).sub(P.x).div(r.x));
  const tz = select(abs(r.z).lessThan(1e-5), float(1e9), select(r.z.greaterThan(0), box.w, box.y).sub(P.z).div(r.z));
  const t = max(min(tf, min(tx, tz)), 0);
  const H = P.add(r.mul(t));
  const floorHit = t.greaterThanEqual(tf.sub(1e-4));
  const side = select(tx.lessThan(tz), texture(tiles, H.zy).rgb, texture(tiles, H.xy).rgb).mul(0.8); // in shade
  const tileColour = select(floorHit, texture(tiles, H.xz).rgb, side);
  const transmit = exp(ABSORB.negate().mul(t.add(P.y.sub(H.y))));
  return tileColour.mul(transmit).add(DEEP.mul(float(1).sub(transmit)));
}
