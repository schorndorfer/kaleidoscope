// Builds a space from a layout JSON exported by the Python core (persian_light/layout.py).
// The layout says where everything is; this file only turns it into three.js meshes.
//
// Plan points are [x, z] in metres. Walls are planes: wall point (x, y) is at
// origin + x·u + y·v, with the normal u × v pointing into the room.
import * as THREE from 'three/webgpu';
import type { Node } from 'three/webgpu';
import { cameraPosition, dot, float, max, positionWorld, select, texture, uniform, uv, vec2, vec3 } from 'three/tsl';
import { mergeGeometries } from 'three/addons/utils/BufferGeometryUtils.js';
import type { Column, DaylightZone, GlassLight, PanelRect, Solid, WallPlane } from './glassLight';
import type { BirdJSON } from './birds';
import type { LampJSON } from './lamps';
import type { PuzzleJSON } from './puzzle';
import type { Walkable } from './walker';

type XY = [number, number];
type Vec3 = [number, number, number];

export interface OpeningJSON {
  id: string;
  kind: 'window' | 'door' | 'niche' | 'opening'; // opening: another room's window, seen from outside
  outlines: XY[][];
  glass?: string[]; // windows: glass asset ids, the first is the default
  panel?: PanelRect; // windows
  to?: string; // doors
  sunlit?: boolean; // doors out to the sky: sunlight comes through them
  shut?: boolean; // doors closed for now (no way through, no light), opened in play
  depth?: number; // niches
}

export interface WallJSON {
  id: string;
  length: number;
  outline: XY[]; // the wall's shape in its own coordinates; arched on vaulted rooms
  plane: WallPlane;
  openings: OpeningJSON[];
  textured: boolean; // false: plain, even if the room has a wall texture
  mesh: { vertices: XY[]; triangles: Array<[number, number, number]> }; // openings cut out
}

export interface RoomJSON {
  id: string;
  floor: XY[];
  height: number;
  walls: WallJSON[];
  polished_floor?: boolean;
  // shell: a placed mesh is its walls and roof; stair: the stair's mesh has its soffit
  ceiling: 'vaults' | 'open' | 'flat' | 'dome' | 'shell' | 'stair';
  level: number; // floor height, m: wall coordinates are measured from it
  footsteps?: string; // what feet sound like on its floor: stone, wet, ... (carpets aside)
  // A flight filling the room: its floor climbs `rise` from `foot` along `dir`, between flat
  // landings at either end.
  stair?: { foot: XY; dir: XY; length: number; landing: number; rise: number };
  // Glass in the roof (oculi through the vaults), lit like a window.
  skylight?: { id: string; glass: string[]; plane: WallPlane; panel: PanelRect };
  // A dome on pendentives (its mesh is a placed object); the drum's windows are one glass
  // texture wrapped round it.
  dome?: {
    center: XY;
    radius: number;
    spring: number;
    drum: { y0: number; y1: number };
    crown: number;
    glass: string[];
  };
  daylight: number; // indirect light relative to a glass-walled hall (1)
  wall_texture?: string | null; // a wall-texture asset id
  sky?: { plane: WallPlane; panel: PanelRect }; // open to the sky: its top, as a window
}

export interface PoolJSON {
  center: XY;
  width: number;
  length: number;
  water_level: number;
  rim_width: number;
  rim_height: number;
  base: number; // the paving it stands on, m
  depth?: number; // of the water, m (its floor lies this far below the surface)
}

/** A tree in a bed (core/layout.py Tree): a trunk, then a crown the light trace treats as
 * an upright ellipsoid (`crown_radius` across, `crown_half_height` above and below
 * `crown_y`, heights above `base`). */
export interface TreeJSON {
  kind: string;
  center: XY;
  base: number;
  trunk_radius: number;
  trunk_height: number;
  crown_y: number;
  crown_radius: number;
  crown_half_height: number;
  density: number;
  asset: string;
}

export interface BedJSON {
  center: XY;
  width: number;
  length: number;
  asset: string;
  kerb_height: number;
  /** A mesh of what grows in it (centred on the bed, on its planting's ground), if any. */
  planting?: string;
}

export interface ViewJSON {
  id: string;
  name: string;
  eye: Vec3;
  target: Vec3;
}

export interface LayoutJSON {
  format: string;
  id: string;
  name: string;
  rooms: RoomJSON[];
  objects: Array<{ kind: 'mesh'; asset: string; position: Vec3; rotation_y: number }>;
  columns: Column[];
  carpets: Array<{ center: XY; width: number; length: number; asset: string }>;
  pools: PoolJSON[];
  beds: BedJSON[];
  trees?: TreeJSON[];
  birds?: BirdJSON[];
  sounds: Array<{ id: string; position: Vec3; kind: string }>;
  lamps?: LampJSON[];
  acoustics?: {
    bands_hz: number[];
    rt60_eyring_s: number[];
    impulse_response: string; // asset id of the room's impulse response (WAV)
    /** Each room's own (pl-tv7.6), by room id: the reverb changes as you walk between them. */
    rooms?: Record<string, { rt60_eyring_s: number[]; impulse_response: string }>;
  };
  walkable: Walkable[];
  walkable_open?: Walkable[]; // the walkable area once every shut door is open
  bake?: string; // whose baked light to use (assets/<world>/bakes/), if not its own id
  views: ViewJSON[];
  massing?: Solid[]; // building mass, for shadows cast from outside a room
  puzzle?: PuzzleJSON; // the first playable (puzzle.ts)
}

/** A window opening together with the wall it sits in. */
export interface PlacedWindow {
  opening: OpeningJSON & { kind: 'window'; glass: string[]; panel: PanelRect };
  plane: WallPlane;
}

/** Each room's footprint and daylight, for the light model and the exposure. The
 * footprint takes in the room's niches (a muqarnas hood behind its wall), which are lit as
 * part of the room. */
export function daylightZones(layout: LayoutJSON): DaylightZone[] {
  return layout.rooms.map((r) => {
    const pts: XY[] = [...r.floor];
    for (const w of r.walls) {
      for (const o of w.openings.filter((o) => o.kind === 'niche')) {
        const [ox, , oz] = w.plane.origin;
        const [ux, , uz] = w.plane.u;
        const [nx, , nz] = w.plane.normal;
        const d = o.depth ?? 0;
        for (const [x] of o.outlines.flat()) pts.push([ox + x * ux - d * nx, oz + x * uz - d * nz]);
      }
    }
    const xs = pts.map(([x]) => x);
    const zs = pts.map(([, z]) => z);
    return { x0: Math.min(...xs), x1: Math.max(...xs), z0: Math.min(...zs), z1: Math.max(...zs), daylight: r.daylight };
  });
}

/** The room a passage through a wall leads to, and how thick the wall is. */
export interface Beyond {
  room: string;
  depth: number;
}

/** For a passage (a shell room with a door at its other end too), seen from its wall at `plane`. */
function beyond(passage: RoomJSON, plane: WallPlane): Beyond | null {
  if (passage.ceiling !== 'shell') return null;
  for (const w of passage.walls) {
    const inner = w.openings.find((o) => o.kind === 'door' && !o.sunlit);
    if (!inner?.to) continue;
    const depth = plane.normal.reduce((sum, n, i) => sum + n * (w.plane.origin[i] - plane.origin[i]), 0);
    return { room: inner.to, depth };
  }
  return null;
}

/** Doors from a roofed room out to the sky, with the rectangle of each doorway: the
 * light model treats them as clear panes. */
export function sunlitDoors(
  layout: LayoutJSON,
): Array<{ id: string; rect: PanelRect; outlines: XY[][]; plane: WallPlane; shut: boolean; beyond: Beyond | null }> {
  return layout.rooms.flatMap((r) =>
    r.walls.flatMap((w) =>
      w.openings
        .filter((o) => o.kind === 'door' && o.sunlit)
        .map((o) => {
          const pts = o.outlines.flat();
          const xs = pts.map(([x]) => x);
          const ys = pts.map(([, y]) => y);
          const rect = { x0: Math.min(...xs), x1: Math.max(...xs), y0: Math.min(...ys), y1: Math.max(...ys) };
          return { id: o.id, rect, outlines: o.outlines, plane: w.plane, shut: o.shut ?? false, beyond: beyond(r, w.plane) };
        }),
    ),
  );
}

/** Every window, then every skylight (glass in a roof, lit the same way). */
/** Doorways between two roofed rooms (down to the hammam, say), seen from each side: the
 * light model passes some of each room's bounce through to the other. `plane` is the wall
 * on the receiving side, its normal pointing into that room. */
export function innerDoors(layout: LayoutJSON): Array<{ plane: WallPlane }> {
  const open = new Set(layout.rooms.filter((r) => r.sky).map((r) => r.id));
  return layout.rooms
    .filter((r) => !r.sky)
    .flatMap((r) =>
      r.walls.flatMap((w) =>
        w.openings.filter((o) => o.kind === 'door' && !o.sunlit && !open.has(o.to ?? '')).map(() => ({ plane: w.plane })),
      ),
    );
}

export function windowsOf(layout: LayoutJSON): PlacedWindow[] {
  const walls = layout.rooms.flatMap((r) =>
    r.walls.flatMap((w) =>
      w.openings
        .filter((o): o is PlacedWindow['opening'] => o.kind === 'window')
        .map((opening) => ({ opening, plane: w.plane })),
    ),
  );
  const roofs = layout.rooms.flatMap((r) =>
    r.skylight
      ? [
          {
            opening: { id: r.skylight.id, kind: 'window' as const, outlines: [], glass: r.skylight.glass, panel: r.skylight.panel },
            plane: r.skylight.plane,
          },
        ]
      : [],
  );
  return [...walls, ...roofs];
}

/** The height of the walking surface at plan point (x, z): its room's floor, or its stair;
 * null outside every room (in a doorway's thickness, say), where the walker keeps its own. */
export function floorHeight(layout: LayoutJSON): (x: number, z: number) => number | null {
  return (x, z) => {
    const room = layout.rooms.find((r) => inPolygon(r.floor, x, z));
    if (!room) return null;
    const s = room.stair;
    if (!s) return room.level;
    const along = (x - s.foot[0]) * s.dir[0] + (z - s.foot[1]) * s.dir[1];
    const t = THREE.MathUtils.clamp((along - s.landing) / (s.length - 2 * s.landing), 0, 1);
    return room.level + s.rise * t;
  };
}

const EYE = 1.6; // m above the floor

/** The room an eye at height `eyeY` stands in at (x, z): the one whose floor is below it. */
export function roomAt(layout: LayoutJSON): (x: number, z: number, eyeY: number) => RoomJSON | null {
  return (x, z, eyeY) =>
    layout.rooms.find((r) => inPolygon(r.floor, x, z) && Math.abs(eyeY - EYE - r.level) < 1.2 + (r.stair?.rise ?? 0)) ?? null;
}

/** What's underfoot at (x, z) for an eye at height `eyeY`: "carpet" on a carpet (they lie on
 * the ground floor), else the room's floor sound, in the room whose floor is below the eye. */
export function footstepsAt(layout: LayoutJSON): (x: number, z: number, eyeY: number) => string | null {
  const at = roomAt(layout);
  return (x, z, eyeY) => {
    const room = at(x, z, eyeY);
    if (!room) return null;
    const onCarpet = layout.carpets.some(
      (c) => Math.abs(x - c.center[0]) <= c.width / 2 && Math.abs(z - c.center[1]) <= c.length / 2,
    );
    if (onCarpet && Math.abs(room.level) < 0.5) return 'carpet';
    return room.footsteps ?? 'stone';
  };
}

function inPolygon(ring: XY[], x: number, z: number): boolean {
  let hit = false;
  for (let i = 0, j = ring.length - 1; i < ring.length; j = i++) {
    const [xi, zi] = ring[i];
    const [xj, zj] = ring[j];
    if (zi > z !== zj > z && x < ((xj - xi) * (z - zi)) / (zj - zi) + xi) hit = !hit;
  }
  return hit;
}

export const FLOOR = new THREE.Color('#9a8266');
export const WATER = new THREE.Color('#1d4850'); // looking into a pool tiled in deep turquoise
const PAVING = new THREE.Color('#b9a485'); // courtyard paving, paler in the open
const WALL = new THREE.Color('#8a7560');
const STONE = new THREE.Color('#c8b8a0');

/** A generated surface (plaster, stone paving): a seamless tile `metres` across each way. */
export interface SurfaceTile {
  texture: THREE.Texture;
  metres: number;
}

/** A texture that repeats every `period` metres [along, up] a wall. `recess`, where given:
 * its arches are set back `depth` metres, drawn with their depth (`recessedWall`) from the
 * texture with its recesses unpainted and their mask (white inside an opening). */
export interface WallTexture {
  texture: THREE.Texture;
  period: [number, number];
  recess?: { albedo: THREE.Texture; mask: THREE.Texture; depth: number };
}

/** Floors and walls (with their openings cut out) for every room, lit by the glass.
 * `polishedFloor` is the material for rooms whose floor is polished (floor.ts); those
 * floors must lie in the plane y = 0 for its reflection to be right. Each room stands at its
 * own level. `wallTextures` holds
 * the textures named by rooms' `wall_texture`. */
export function buildRooms(
  layout: LayoutJSON,
  light: GlassLight,
  polishedFloor?: THREE.Material,
  wallTextures: Map<string, WallTexture> = new Map(),
  surfaces: Map<string, SurfaceTile> = new Map(),
): THREE.Group {
  const group = new THREE.Group();
  // The core's generated plaster and stone paving where they're loaded, else plain colours.
  // Every floor, wall and ceiling here has UVs in metres, so a tile repeats at true scale.
  // The court's paving is the stone tile made paler (the plain colours' ratio).
  const tiled = (material: string, plain: THREE.Color, tint?: THREE.Color) => {
    const tile = surfaces.get(material);
    if (!tile) return light.material(tint ?? plain);
    const rgb = texture(tile.texture, uv().div(tile.metres)).rgb;
    return light.material(tint ? rgb.mul(vec3(tint.r / plain.r, tint.g / plain.g, tint.b / plain.b)) : rgb);
  };
  const floorMat = tiled('stone', FLOOR);
  const pavingMat = tiled('stone', FLOOR, PAVING);
  const plainWall = tiled('plaster', WALL);
  const ceilingMat = plainWall;
  for (const room of layout.rooms) {
    const floor = room.polished_floor && polishedFloor ? polishedFloor : room.sky ? pavingMat : floorMat;
    const look = room.wall_texture ? wallTextures.get(room.wall_texture) : undefined;
    // Wall meshes have UVs in metres along and up the wall (ShapeGeometry uses the shape's
    // own coordinates), so the texture repeats every `period` metres.
    const wallMat = look
      ? light.material(texture(look.texture, uv().div(vec2(...look.period))).rgb)
      : plainWall;
    const floorPlane = floorMesh(room.floor, floor);
    if (floor === polishedFloor) {
      const count = floorPlane.geometry.getAttribute('position').count;
      floorPlane.geometry.setAttribute('nicheUV', new THREE.BufferAttribute(new Float32Array(count * 2), 2));
    }
    floorPlane.position.y = room.level;
    group.add(floorPlane);
    if (room.ceiling === 'flat') {
      // Shape in (x, z), turned +90° about x: (x, z, 0) → (x, 0, z), its face now down.
      const shape = new THREE.Shape(room.floor.map(([x, z]) => new THREE.Vector2(x, z)));
      const ceiling = new THREE.Mesh(new THREE.ShapeGeometry(shape).rotateX(Math.PI / 2), ceilingMat);
      ceiling.position.y = room.level + room.height;
      group.add(ceiling);
    }
    for (const wall of room.walls) {
      // A shell room's walls are its placed mesh; its walls here only hold its openings.
      if (room.ceiling !== 'shell') {
        const mat = !wall.textured ? plainWall : look?.recess ? recessedWall(light, look, wall.plane) : wallMat;
        group.add(wallMesh(wall, mat));
      }
      for (const o of wall.openings) {
        if (o.kind === 'niche') group.add(nicheFloor(wall.plane, o, floor));
      }
    }
  }
  // Columns without a generated mesh are drawn as plain cylinders (see main.ts for the rest).
  const stoneMat = light.material(STONE);
  for (const c of layout.columns.filter((c) => !c.asset)) {
    const mesh = new THREE.Mesh(new THREE.CylinderGeometry(c.radius, c.radius, c.height, 32), stoneMat);
    mesh.position.set(c.center[0], (c.base ?? 0) + c.height / 2, c.center[1]);
    group.add(mesh);
  }
  return group;
}

/** The garden: planted beds in their kerbs, and each pool's rim and water. Kerbs and rims
 * are merged into one mesh (one draw). `water` gives the surface material for water at a
 * height, e.g. a reflective one from floor.ts; `beds` holds the bed textures by asset id. */
export function buildGarden(
  layout: LayoutJSON,
  light: GlassLight,
  water: (height: number) => THREE.Material,
  beds: Map<string, THREE.Texture>,
): THREE.Group {
  const group = new THREE.Group();
  const stone: THREE.BufferGeometry[] = [];
  const KERB = 0.15; // m wide
  const BED_SINK = 0.03; // the planting sits this far below the top of its kerb

  for (const bed of layout.beds) {
    const [x, z] = bed.center;
    stone.push(...frame(x, z, bed.width, bed.length, KERB, bed.kerb_height));
    const tex = beds.get(bed.asset);
    if (!tex) continue;
    const plane = new THREE.Mesh(
      new THREE.PlaneGeometry(bed.width, bed.length).rotateX(-Math.PI / 2),
      light.material(texture(tex).rgb),
    );
    plane.position.set(x, bed.kerb_height - BED_SINK, z);
    group.add(plane);
  }
  for (const pool of layout.pools) {
    const [x, z] = pool.center;
    const r = pool.rim_width;
    const base = pool.base ?? 0;
    stone.push(...frame(x, z, pool.width + 2 * r, pool.length + 2 * r, r, pool.rim_height, base));
    const surface = new THREE.Mesh(
      new THREE.PlaneGeometry(pool.width, pool.length).rotateX(-Math.PI / 2),
      water(base + pool.water_level),
    );
    surface.position.set(x, base + pool.water_level, z);
    group.add(surface);
  }
  if (stone.length) group.add(new THREE.Mesh(mergeGeometries(stone), light.material(STONE)));
  return group;
}

/** A rectangular ring `width` wide inside a `w` × `l` rectangle centred on (x, z), standing
 * `height` tall on the floor at `base`: four boxes. */
function frame(
  x: number,
  z: number,
  w: number,
  l: number,
  width: number,
  height: number,
  base = 0,
): THREE.BufferGeometry[] {
  const sides: Array<[number, number, number, number]> = [
    [x, z - l / 2 + width / 2, w, width],
    [x, z + l / 2 - width / 2, w, width],
    [x - w / 2 + width / 2, z, width, l - 2 * width],
    [x + w / 2 - width / 2, z, width, l - 2 * width],
  ];
  return sides.map(([cx, cz, sx, sz]) =>
    new THREE.BoxGeometry(sx, height, sz).translate(cx, base + height / 2, cz),
  );
}

// ShapeGeometry is built in the xy-plane; lay it flat with plan z along world +z.
// Rotating -90° about x maps shape (x, y) to world (x, 0, -y), so feed it (x, -z).
function floorMesh(points: XY[], mat: THREE.Material): THREE.Mesh {
  const shape = new THREE.Shape(points.map(([x, z]) => new THREE.Vector2(x, -z)));
  const mesh = new THREE.Mesh(new THREE.ShapeGeometry(shape), mat);
  mesh.rotation.x = -Math.PI / 2;
  return mesh;
}

/** The wall in its own coordinates, cut and triangulated by the core (see core/layout.py:
 * doorways reaching the floor and arched tops left cracks when triangulated here). */
function wallMesh(wall: WallJSON, mat: THREE.Material): THREE.Mesh {
  const { vertices, triangles } = wall.mesh;
  const geometry = new THREE.BufferGeometry();
  // Its foot goes a little below the floor: meeting it edge to edge left hairline cracks, with
  // the bright sky behind them (pl-g4d).
  const foot = (y: number) => (Math.abs(y) < 1e-6 ? -0.02 : y);
  geometry.setAttribute('position', new THREE.Float32BufferAttribute(vertices.flatMap(([x, y]) => [x, foot(y), 0]), 3));
  // UVs in metres along and up the wall, from the wall's end, so a repeating texture (an
  // arcade bay) begins with the wall.
  geometry.setAttribute('uv', new THREE.Float32BufferAttribute(vertices.flatMap(([x, y]) => [x + wall.length / 2, y]), 2));
  // Face +z, which placeOnWall turns into the room: wind each triangle counter-clockwise.
  const index: number[] = [];
  for (const [a, b, c] of triangles) {
    const [ax, ay] = vertices[a];
    const [bx, by] = vertices[b];
    const [cx, cy] = vertices[c];
    const ccw = (bx - ax) * (cy - ay) - (by - ay) * (cx - ax) > 0;
    index.push(...(ccw ? [a, b, c] : [a, c, b]));
  }
  geometry.setIndex(index);
  geometry.setAttribute('normal', new THREE.Float32BufferAttribute(vertices.flatMap(() => [0, 0, 1]), 3));
  const mesh = new THREE.Mesh(geometry, mat);
  placeOnWall(mesh, wall.plane);
  return mesh;
}

/** A wall whose arches are set back behind its face (the court's arcades, pl-psu.19), lit
 * as if they were: no geometry, but every pixel asks what's really there. The wall's own
 * frame is along (u), up and out of the wall (n, into the room); positions on it are its UVs,
 * metres along and up. A pixel inside an opening looks into the recess: the eye's ray,
 * carried back the recess's depth, lands on its back wall if it's still inside the opening
 * there (an arch is convex), else it met a side wall (a jamb or the soffit) on the way. A
 * point on the back is in sun where its ray toward the sun, carried forward to the face,
 * lands inside the opening; a side wall is taken at half depth. A recess sees less of the
 * sky, so its indirect light is less: about half on the back, more on the sides. */
function recessedWall(light: GlassLight, look: WallTexture, plane: WallPlane): THREE.Material {
  const r = look.recess!;
  const period = vec2(...look.period);
  // Uniforms, so every such wall has the same shader: written in as numbers, each wall's was its
  // own, and compiling them was much of a first visit's wait.
  const u = uniform(new THREE.Vector3(...plane.u));
  const up = vec3(0, 1, 0);
  const n = uniform(new THREE.Vector3(...plane.normal));
  // One node per image, sampled where needed: the surfaces already trace every pane's glass
  // (14 textures in the court), and a fragment shader may bind only 16.
  const maskTex = texture(r.mask);
  const albedoTex = texture(r.albedo);
  const mask = (p: Node<'vec2'>) => maskTex.sample(p.div(period)).r;
  const P = uv(); // metres along and up the wall
  const V = positionWorld.sub(cameraPosition).normalize(); // eye to the wall
  const along = vec2(dot(V, u), dot(V, up)).div(max(dot(V, n).negate(), 0.05)); // per metre deep
  const back = P.add(along.mul(r.depth));
  const side = P.add(along.mul(r.depth / 2));
  const L = light.sun;
  const facing = dot(L, n);
  const toSun = vec2(dot(L, u), dot(L, up)).div(max(facing, 0.05)); // per metre deep
  const lit = facing.greaterThan(0); // the sun in front of the wall at all
  const sunOnBack = select(lit, mask(back.add(toSun.mul(r.depth))), float(0));
  const sunOnSide = select(lit, mask(side.add(toSun.mul(r.depth / 2))), float(0));
  const direct = light.direct();
  const indirect = light.indirect();
  const deep = mask(back).greaterThan(0.5); // the eye's ray meets the back, else a side
  const inside = mask(P).greaterThan(0.5);
  const lamps = light.lamplight(select(inside, select(deep, float(0.5), float(0.7)), float(1)));
  // The face from the unpainted image too (it differs from the painted only in the recesses):
  // one texture fewer, and these walls sit at the limit.
  const face = direct.add(indirect).add(lamps).mul(albedoTex.sample(P.div(period)).rgb);
  const backColour = albedoTex.sample(back.div(period)).rgb;
  const recessBack = direct.mul(sunOnBack).add(indirect.mul(0.5)).add(lamps).mul(backColour);
  const recessSide = direct.mul(sunOnSide).add(indirect.mul(0.7)).add(lamps).mul(albedoTex.sample(P.div(period)).rgb);
  const mat = new THREE.MeshBasicNodeMaterial();
  mat.colorNode = select(inside, select(deep, recessBack, recessSide), face);
  return mat;
}

/** The semicircular floor of a niche, behind its wall. */
function nicheFloor(plane: WallPlane, niche: OpeningJSON, mat: THREE.Material): THREE.Mesh {
  const xs = niche.outlines.flat().map(([x]) => x);
  const x0 = Math.min(...xs);
  const x1 = Math.max(...xs);
  const r = (x1 - x0) / 2;
  const c = (x0 + x1) / 2;
  const o = new THREE.Vector3(...plane.origin);
  const u = new THREE.Vector3(...plane.u);
  const n = new THREE.Vector3(...plane.normal);
  const pts: XY[] = [];
  for (let i = 0; i <= 24; i++) {
    const a = (Math.PI * i) / 24;
    const p = o.clone().addScaledVector(u, c + r * Math.cos(a)).addScaledVector(n, -r * Math.sin(a));
    pts.push([p.x, p.z]);
  }
  const mesh = floorMesh(pts, mat);
  // A niche extends beyond the room outline. Its outer edge is at unit radius.
  const centre = o.clone().addScaledVector(u, c);
  const pos = mesh.geometry.getAttribute('position');
  const radial = new THREE.BufferAttribute(new Float32Array(pos.count * 2), 2);
  for (let i = 0; i < pos.count; i++) {
    radial.setXY(i, (pos.getX(i) - centre.x) / r, (-pos.getY(i) - centre.z) / r);
  }
  mesh.geometry.setAttribute('nicheUV', radial);
  mesh.position.y = plane.origin[1]; // the room's level
  return mesh;
}

export function placeOnWall(object: THREE.Object3D, plane: WallPlane): void {
  const u = new THREE.Vector3(...plane.u);
  const v = new THREE.Vector3(...plane.v);
  const n = new THREE.Vector3(...plane.normal);
  object.quaternion.setFromRotationMatrix(new THREE.Matrix4().makeBasis(u, v, n));
  object.position.set(...plane.origin);
}
