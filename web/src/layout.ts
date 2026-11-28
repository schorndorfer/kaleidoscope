// Builds a space from a layout JSON exported by the Python core (persian_light/layout.py).
// The layout says where everything is; this file only turns it into three.js meshes.
//
// Plan points are [x, z] in metres. Walls are planes: wall point (x, y) is at
// origin + x·u + y·v, with the normal u × v pointing into the room.
import * as THREE from 'three/webgpu';
import type { Column, GlassLight, PanelRect, WallPlane } from './glassLight';
import type { Walkable } from './walker';

type XY = [number, number];
type Vec3 = [number, number, number];

export interface OpeningJSON {
  id: string;
  kind: 'window' | 'door' | 'niche';
  outlines: XY[][];
  glass?: string[]; // windows: glass asset ids, the first is the default
  panel?: PanelRect; // windows
  to?: string; // doors
  depth?: number; // niches
}

export interface WallJSON {
  id: string;
  length: number;
  outline: XY[]; // the wall's shape in its own coordinates; arched on vaulted rooms
  plane: WallPlane;
  openings: OpeningJSON[];
}

export interface RoomJSON {
  id: string;
  floor: XY[];
  height: number;
  walls: WallJSON[];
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
  sounds: Array<{ id: string; position: Vec3; kind: string }>;
  acoustics?: {
    bands_hz: number[];
    rt60_eyring_s: number[];
    impulse_response: string; // asset id of the room's impulse response (WAV)
  };
  walkable: Walkable[];
  views: ViewJSON[];
}

/** A window opening together with the wall it sits in. */
export interface PlacedWindow {
  opening: OpeningJSON & { kind: 'window'; glass: string[]; panel: PanelRect };
  plane: WallPlane;
}

export function windowsOf(layout: LayoutJSON): PlacedWindow[] {
  return layout.rooms.flatMap((r) =>
    r.walls.flatMap((w) =>
      w.openings
        .filter((o): o is PlacedWindow['opening'] => o.kind === 'window')
        .map((opening) => ({ opening, plane: w.plane })),
    ),
  );
}

export const FLOOR = new THREE.Color('#9a8266');
const WALL = new THREE.Color('#8a7560');
const STONE = new THREE.Color('#c8b8a0');

/** Floors and walls (with their openings cut out) for every room, lit by the glass.
 * `floorMat` replaces the plain floor, e.g. with the polished one (floor.ts); floors must
 * lie in the plane y = 0 for its reflection to be right. */
export function buildRooms(
  layout: LayoutJSON,
  light: GlassLight,
  floorMat: THREE.Material = light.material(FLOOR),
): THREE.Group {
  const group = new THREE.Group();
  const wallMat = light.material(WALL);
  for (const room of layout.rooms) {
    group.add(floorMesh(room.floor, floorMat));
    for (const wall of room.walls) {
      group.add(wallMesh(wall, wallMat));
      for (const o of wall.openings) {
        if (o.kind === 'niche') group.add(nicheFloor(wall.plane, o, floorMat));
      }
    }
  }
  // Columns without a generated mesh are drawn as plain cylinders (see main.ts for the rest).
  const stoneMat = light.material(STONE);
  for (const c of layout.columns.filter((c) => !c.asset)) {
    const mesh = new THREE.Mesh(new THREE.CylinderGeometry(c.radius, c.radius, c.height, 32), stoneMat);
    mesh.position.set(c.center[0], c.height / 2, c.center[1]);
    group.add(mesh);
  }
  return group;
}

// ShapeGeometry is built in the xy-plane; lay it flat with plan z along world +z.
// Rotating -90° about x maps shape (x, y) to world (x, 0, -y), so feed it (x, -z).
function floorMesh(points: XY[], mat: THREE.Material): THREE.Mesh {
  const shape = new THREE.Shape(points.map(([x, z]) => new THREE.Vector2(x, -z)));
  const mesh = new THREE.Mesh(new THREE.ShapeGeometry(shape), mat);
  mesh.rotation.x = -Math.PI / 2;
  return mesh;
}

/** The wall's outline in its own coordinates, with every opening as a hole. */
function wallMesh(wall: WallJSON, mat: THREE.Material): THREE.Mesh {
  const shape = new THREE.Shape(wall.outline.map(([x, y]) => new THREE.Vector2(x, y)));
  for (const o of wall.openings) {
    for (const ring of o.outlines) {
      shape.holes.push(new THREE.Path(ring.map(([x, y]) => new THREE.Vector2(x, y))));
    }
  }
  const mesh = new THREE.Mesh(new THREE.ShapeGeometry(shape), mat);
  placeOnWall(mesh, wall.plane);
  return mesh;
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
  return floorMesh(pts, mat);
}

export function placeOnWall(object: THREE.Object3D, plane: WallPlane): void {
  const u = new THREE.Vector3(...plane.u);
  const v = new THREE.Vector3(...plane.v);
  const n = new THREE.Vector3(...plane.normal);
  object.quaternion.setFromRotationMatrix(new THREE.Matrix4().makeBasis(u, v, n));
  object.position.set(...plane.origin);
}
