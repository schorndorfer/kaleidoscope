// Viewer: builds a space from its layout (layout.ts), lights it with sunlight traced
// through the generated glass onto every surface (glassLight.ts), and lets you walk it.
// Renders with WebGPU, falling back to WebGL 2 where WebGPU is unavailable (add ?webgl
// to the URL to force the fallback). Custom shading is written in TSL, three's
// shader-node language, which compiles to WGSL for WebGPU and GLSL for WebGL.
import * as THREE from 'three/webgpu';
import {
  abs,
  cameraPosition,
  dot,
  float,
  fract,
  instanceIndex,
  mix,
  normalize,
  positionLocal,
  positionWorld,
  pow,
  sin,
  step,
  texture,
  time,
  uniform,
  uv,
  vec2,
  vec3,
  vec4,
  vertexColor,
} from 'three/tsl';
import type { Node } from 'three/webgpu';
import { GLTFLoader } from 'three/addons/loaders/GLTFLoader.js';
import { BakedLight } from './bakedLight';
import { SkyMesh } from 'three/addons/objects/SkyMesh.js';
import { Clouds, type CloudAsset } from './clouds';
import { LAMP_ASSET, Lamps, type LampRoom } from './lamps';
import { nightLevel, nightOf, turned } from './lamplight';
import { DAY_SKY, Moon, MOON_TINT, NIGHT_EYES, phaseName, type MoonAsset } from './moon';
import { Stars, type StarsAsset } from './stars';
import { type Column, type Grove, GlassLight, litWithin, type Solid } from './glassLight';
import { ReflectiveSurface } from './floor';
import {
  buildGarden,
  buildRooms,
  daylightZones,
  FLOOR,
  floorHeight,
  footstepsAt,
  roomAt,
  innerDoors,
  type BedJSON,
  type LayoutJSON,
  sunlitDoors,
  WATER,
  type SurfaceTile,
  type TreeJSON,
  type WallTexture,
  windowsOf,
} from './layout';
import { Puzzle } from './puzzle';
import { DraftingTable, PENROSE, draw as drawPattern, type DraftingData, type Design } from './drafting';
import { drawnName, kept, loadDrawn, loadFound, loadRecord, parseSentence, saveDrawn, saveFound, saveRecord, sentence } from './sentences';
import { Moment, TIMING, type Couplet } from './moment';
import { type Niche, NicheWatch, nicheHall } from './resonance';
import { LoadingScreen } from './loading';
import { LightShafts } from './shafts';
import { DustMotes } from './dust';
import { type AmbienceAssets, measureAudioCost, SpaceSound } from './sound';
import { FrameStats } from './stats';
import { Flock } from './birds';
import { Pebbles } from './pebbles';
import { underwater } from './poolFloor';
import { Ripples } from './ripples';
import { Walker } from './walker';
import { LANTERN_ASSET, Lantern, drawStrip, glassTexture, type LanternParams } from './lantern';
import { formatDay, formatHour, sunDirection } from './sun';
import type { WorldJSON } from './world';
import './style.css';

interface GlassAsset {
  id: string;
  kind: 'glass';
  path: string;
  params?: { tiling?: string; contact_angle?: number; palette?: string }; // a star pattern's, if it is one
}
interface MeshAsset {
  id: string;
  kind: 'mesh';
  path: string;
  faces: number;
  bounds?: [[number, number, number], [number, number, number]]; // in its own coordinates, y up
  params: { tiers: number; segments: number };
}
interface CarpetAsset {
  id: string;
  kind: 'carpet';
  path: string;
}
interface LayoutAsset {
  id: string;
  kind: 'layout';
  path: string;
  name: string;
}
interface WallTextureAsset {
  id: string;
  kind: 'wall-texture';
  path: string;
  params: { period: [number, number] };
  recess?: { albedo: string; mask: string; depth: number }; // arches set back, lit in depth
}
interface BedAsset {
  id: string;
  kind: 'bed';
  path: string;
}
interface Manifest {
  generator: string;
  version: string;
  built_at: string;
  worlds: WorldJSON[];
  assets: Array<
    (GlassAsset | MeshAsset | CarpetAsset | LayoutAsset | WallTextureAsset | BedAsset | { kind: string; id: string }) & {
      world: string;
    }
  >;
}

const canvas = document.querySelector<HTMLCanvasElement>('#scene')!;
const status = document.querySelector<HTMLParagraphElement>('#status')!;
const picker = document.querySelector<HTMLSelectElement>('#glass')!;
const spacePicker = document.querySelector<HTMLSelectElement>('#space')!;
const viewsEl = document.querySelector<HTMLElement>('#views')!;
const timeInput = document.querySelector<HTMLInputElement>('#time')!;
const timeOut = document.querySelector<HTMLOutputElement>('#time-out')!;
const dayInput = document.querySelector<HTMLInputElement>('#day')!;
const dayOut = document.querySelector<HTMLOutputElement>('#day-out')!;
const playButton = document.querySelector<HTMLButtonElement>('#play')!;
const shaftsInput = document.querySelector<HTMLInputElement>('#shafts')!;
const soundButton = document.querySelector<HTMLButtonElement>('#sound')!;

const forceWebGL = new URLSearchParams(location.search).has('webgl');
// The frame-time overlay is on in the dev server, or with ?stats; ` toggles it.
const showStats = import.meta.env.DEV || new URLSearchParams(location.search).has('stats');
const loading = new LoadingScreen(); // lifts at the first frame drawn with what's near (loading.ts)
// Every surface traces every glass pane, one texture each, and WebGPU's default limit is 16
// textures a shader: the court's walls (two façade images on top) reached it. Ask for what
// the adapter allows (48 on Apple silicon), up to 32; WebGL has no such request. (Samplers
// stay at 16 on Apple silicon: the adapter allows no more.)
const adapter = forceWebGL ? null : await navigator.gpu?.requestAdapter();
const textureLimit = Math.min(adapter?.limits.maxSampledTexturesPerShaderStage ?? 16, 32);
const renderer = new THREE.WebGPURenderer({
  canvas,
  antialias: true,
  forceWebGL,
  trackTimestamp: showStats, // GPU timing for the overlay
  requiredLimits: textureLimit > 16 ? { maxSampledTexturesPerShaderStage: textureLimit } : {},
});
renderer.setPixelRatio(Math.min(window.devicePixelRatio, 2));
renderer.outputColorSpace = THREE.SRGBColorSpace;
await loading.track(renderer.init());
const backendName = 'isWebGPUBackend' in renderer.backend ? 'WebGPU' : 'WebGL 2';
canvas.dataset.backend = backendName;

// The sky is physically based and much brighter than 1.0, so tone-map the frame.
// ?tonemap=none (with ?exposure=…, in stops, and ?noadapt) shows scene-linear light, to compare with a
// path tracer's untoned render (blender/reference_render.py --standard).
const urlQuery = new URLSearchParams(location.search);
const TONE_CURVES = {
  none: THREE.LinearToneMapping,
  aces: THREE.ACESFilmicToneMapping,
  agx: THREE.AgXToneMapping,
  neutral: THREE.NeutralToneMapping,
} as const;
// Khronos PBR Neutral by default (?tonemap=aces|agx|neutral|none): its toe keeps dim light
// that ACES's crushed to black (the Glass Hall on a winter morning, ~0.3% of white, read
// near-black: pl-dty), and it keeps the glass's hues, which AgX washed out. Its key, a stop
// over 1 (?key), as Godot's walkable scene (godot/world.gd KEY).
const tonemap = (urlQuery.get('tonemap') ?? 'neutral') as keyof typeof TONE_CURVES;
renderer.toneMapping = TONE_CURVES[tonemap] ?? THREE.NeutralToneMapping;
// ?exposure is in stops, on top of the eyes' adaptation (below).
const baseExposure = 2 ** Number(urlQuery.get('exposure') ?? 0);
const KEY = tonemap === 'none' ? 1 : Number(urlQuery.get('key') ?? 2); // untoned: as it is
renderer.toneMappingExposure = baseExposure;

const scene = new THREE.Scene();
const camera = new THREE.PerspectiveCamera(60, 1, 0.1, 100);
const walker = new Walker(camera, canvas);
const hint = document.querySelector<HTMLElement>('#hint')!;
walker.onFirstInput = () => hint.classList.add('gone');

// Everything about the space comes from the generated assets: the manifest lists them,
// and the layout places them.
// ?world=… picks a world (default: the first one), ?space=… one of its layouts (default:
// where the world starts). The space picker switches between the world's layouts.
const manifest = await loading.track(fetchJSON<Manifest>(`${import.meta.env.BASE_URL}assets/manifest.json`)).catch(() => null);
const worldId = new URLSearchParams(location.search).get('world') ?? manifest?.worlds[0]?.id;
const listed = manifest?.worlds.find((w) => w.id === worldId);
const layoutAssets = (manifest?.assets ?? []).filter(
  (a): a is LayoutAsset & { world: string } => a.kind === 'layout' && a.world === listed?.id,
);
const spaceId = new URLSearchParams(location.search).get('space');
const layoutAsset = layoutAssets.find((a) => a.id === spaceId) ?? layoutAssets.find((a) => a.id === listed?.start.space);
spacePicker.innerHTML = layoutAssets.map((a) => `<option value="${a.id}">${a.name}</option>`).join('');
spacePicker.value = layoutAsset?.id ?? '';
spacePicker.hidden = layoutAssets.length < 2;
spacePicker.addEventListener('change', () => {
  const params = new URLSearchParams(location.search);
  params.set('space', spacePicker.value);
  location.search = params.toString();
});
if (!manifest || !listed || !layoutAsset) {
  status.textContent = manifest
    ? `No layout for world "${worldId}". Worlds: ${manifest.worlds.map((w) => w.id).join(', ')}`
    : 'No assets yet. Run: uv run persian-light build-assets';
  loading.lift();
  throw new Error('missing manifest or layout');
}
const world: WorldJSON = listed;
const layout = await loading.track(fetchJSON<LayoutJSON>(`${import.meta.env.BASE_URL}assets/${layoutAsset.path}`));
loading.space = layout.name;
const assetById = new Map(manifest.assets.filter((a) => a.world === world.id).map((a) => [a.id, a]));
walker.walkable = layout.walkable;
walker.floorAt = floorHeight(layout);

// Time of day and date drive the sun. URL overrides (?t=8.5&day=355) make views repeatable.
const query = new URLSearchParams(location.search);
const clock = {
  // The world's start, unless the layout names its own (the first playable: 1 February).
  hour: Number(query.get('t') ?? layout.puzzle?.start?.hour ?? world.start.hour),
  day: Number(query.get('day') ?? layout.puzzle?.start?.day ?? world.start.day),
  playing: false,
};
const sunDir = new THREE.Vector3(); // unit vector pointing *toward* the sun

// Light comes in through every window, through a courtyard's open top, and through open
// doorways from the court into roofed rooms: those are panes too, clear and invisible,
// after the windows. Each room has its own indirect light (daylight zones).
const windows = windowsOf(layout);
const skies = layout.rooms.flatMap((r) => (r.sky ? [r.sky] : []));
const doors = sunlitDoors(layout);
const zones = daylightZones(layout);
// Domes whose drum has windows: a dome without (the hammam's cold hall, lit by an eye at its
// crown, a skylight) has no drum glass to light through.
const domes = layout.rooms.flatMap((r) => (r.dome && r.dome.glass.length ? [r.dome] : []));
// Trees shade the sun as their trunks (columns) and crowns (ellipsoids), grouped by bed so a
// ray tests a bed's trees only if it passes through their box; ?notrees leaves them out of the
// trace (to compare cost), though they're still drawn.
const trees = query.has('notrees') ? [] : (layout.trees ?? []);
const groves: Grove[] = layout.beds
  .map((bed) => {
    const mine = trees.filter(
      (t) => Math.abs(t.center[0] - bed.center[0]) <= bed.width / 2 && Math.abs(t.center[1] - bed.center[1]) <= bed.length / 2,
    );
    const box: Solid = [Infinity, -Infinity, Infinity, -Infinity, Infinity, -Infinity];
    for (const t of mine) {
      box[0] = Math.min(box[0], t.center[0] - t.crown_radius);
      box[1] = Math.max(box[1], t.center[0] + t.crown_radius);
      box[2] = Math.min(box[2], t.base);
      box[3] = Math.max(box[3], t.base + t.crown_y + t.crown_half_height);
      box[4] = Math.min(box[4], t.center[1] - t.crown_radius);
      box[5] = Math.max(box[5], t.center[1] + t.crown_radius);
    }
    return {
      box,
      trunks: mine.map((t) => ({ center: t.center, radius: t.trunk_radius, height: t.trunk_height, base: t.base })),
      crowns: mine.map((t) => ({
        center: [t.center[0], t.base + t.crown_y, t.center[1]] as [number, number, number],
        radius: t.crown_radius,
        halfHeight: t.crown_half_height,
        density: t.density,
      })),
    };
  })
  .filter((g) => g.crowns.length > 0);
const glassLight = new GlassLight(
  windows.length + skies.length + doors.length,
  layout.columns,
  zones,
  domes.map((d) => ({ center: d.center, radius: d.radius, y0: d.drum.y0, y1: d.drum.y1 })),
  innerDoors(layout),
  // Buildings shading other rooms' windows; ?nobuildings leaves them out (to compare cost).
  query.has('nobuildings') ? [] : (layout.massing ?? []),
  groves,
);
// The clouds over the courts (pl-2rl.1): ?clouds=<cover 0–1> (the share of the sky in
// cloud), the manifest's default otherwise; ?clouds=0 for a clear sky (as the Cycles
// reference views are). Before any material is built: the direct sun is shaded by them.
const cloudAsset = manifest.assets.find((a) => a.kind === 'clouds') as CloudAsset | undefined;
const clouds = cloudAsset ? await Clouds.load(cloudAsset, Number(query.get('clouds') ?? -1)) : null;
if (clouds) glassLight.useClouds(clouds);
// The rooms' lamps, lit after dark (pl-7n6); ?nolamps leaves them out (to compare cost).
const lampRooms = new Map<number, LampRoom>();
for (const lamp of query.has('nolamps') ? [] : (layout.lamps ?? [])) {
  const at = glassLight.zoneAt(lamp.flame[0], lamp.flame[2]);
  const columns = layout.columns.filter((c) => glassLight.zoneAt(c.center[0], c.center[1]) === at);
  const leadsHere = (r: (typeof layout.rooms)[number]) => r.walls.some((w) => w.openings.some((o) => o.kind === 'door' && o.to === lamp.room));
  const passages = zones.filter((_, i) => layout.rooms[i].ceiling === 'shell' && leadsHere(layout.rooms[i]));
  const floor = layout.rooms.find((r) => r.id === lamp.room)?.level ?? 0;
  if (!lampRooms.has(at)) lampRooms.set(at, { zone: zones[at], passages, lamps: [], columns, floor });
  lampRooms.get(at)!.lamps.push(lamp);
}
const lamps = lampRooms.size ? new Lamps([...lampRooms.values()]) : null;
// How brightly they burn (pl-co2): the night's own level, until the player turns them down (-)
// or up (=) for the visit. ?lamps=0.5 starts them turned so, for repeatable views.
let lampsTurned: number | null = query.has('lamps') ? Number(query.get('lamps')) : null;
addEventListener('keydown', (e) => {
  if (!lamps || e.repeat || e.target instanceof HTMLInputElement || e.target instanceof HTMLSelectElement) return;
  if (e.code !== 'Minus' && e.code !== 'Equal') return;
  lampsTurned = turned(lampsTurned ?? nightLevel(nightOf(clock.day, clock.hour)), e.code === 'Minus' ? -1 : 1);
  updateSun();
});
if (lamps) {
  glassLight.useLamps(lamps);
  scene.add(lamps.haze);
}
// The drafting table's lamp (pl-0z9.10): lit day and night, its glass the last design drawn at
// the table (its first, the table's opening design, from the core). ?nolantern leaves it out.
const lanternAsset = assetById.get(LANTERN_ASSET) as { params: LanternParams } | undefined;
const lanternGlass = assetById.get(`${LANTERN_ASSET}-glass`) as
  | { path: string; params: { tiling: string; contact_angle: number; palette: string } }
  | undefined;
const lanternZone = lanternAsset ? glassLight.zoneBoxAt(lanternAsset.params.flame[0], lanternAsset.params.flame[2]) : null;
const lantern =
  lanternAsset && lanternGlass && lanternZone && !query.has('nolantern')
    ? new Lantern(lanternAsset.params, lanternTexture(new THREE.TextureLoader().load(`${import.meta.env.BASE_URL}assets/${lanternGlass.path}`)), lanternZone)
    : null;
if (lantern) {
  glassLight.useLantern(lantern);
  scene.add(lantern.haze);
  const first = lanternGlass!.params;
  canvas.dataset.lantern = drawnName({ tiling: first.tiling, angle: first.contact_angle, palette: first.palette });
}
/** A strip of the lantern's glass as a texture: once round, so u wraps. */
function lanternTexture(t: THREE.Texture): THREE.Texture {
  t.anisotropy = renderer.getMaxAnisotropy();
  return glassTexture(t);
}
// The cloud layer is drawn inside the sky (below), lit as bright as the sky the viewer draws
// (CLOUD_BRIGHTNESS, by daylight) and by the sun's strength; updateSun sets both.
const CLOUD_BRIGHTNESS = 4;
const cloudLight = uniform(1);
const cloudSun = uniform(0);
let cloudShareLit = 1; // the sun's share under the clouds when the bounce was last lit
// The moon (pl-2rl.3): ?year= (1876 by default: the mosque begun, a major lunar standstill).
// Once the sun is down and the moon up, it is the key light: its direction and strength go
// where the sun's do, so it comes through the glass and casts the same exact shadows.
const moonAsset = manifest.assets.find((a) => a.kind === 'moon') as MoonAsset | undefined;
const moon = moonAsset ? await Moon.load(moonAsset, world.place, Number(query.get('year') ?? world.year)) : null;
// The stars over the courts by night (pl-8sx), and the night sky's own colour behind them.
const starsAsset = manifest.assets.find((a) => a.kind === 'stars') as StarsAsset | undefined;
const stars = starsAsset && moon ? await Stars.load(starsAsset) : null;
const STARS = 7; // their brightness: over Godot's 3, as this tone curve shows faint light darker
const DUSK_SKY = new THREE.Vector3(...DAY_SKY);
const nightSky = uniform(new THREE.Vector3());
const daySky = uniform(1); // the day sky's own faint night, dimmed as the eyes open
const keyDir = new THREE.Vector3(0, 1, 0); // toward the key light: the sun, or the moon by night
let sunStrengthNow = 0; // the sun's own, for the kaleidoscope
// The niche's moment (pl-0z9.4): how far the light has swelled (0 to 1), and by how much it
// swells the sun when the sky is already clear (else a cloud drifts off it: clouds.clearSun).
let swellNow = 0;
let swellBy = 0;
const SWELL = 0.15;

// The roofed rooms' indirect light, path-traced in Blender at several moments
// (assets/<world>/bakes/<name>.json) and blended for the sun, in place of the flat terms: the
// space's own bake (or the one its layout names) when it has been built, ?bake=<name> for
// another, ?nobake for the flat terms (to compare).
let baked: BakedLight | null = null;
const bakeName = query.get('bake') ?? layout.bake ?? layout.id;
const bake = query.has('nobake')
  ? null
  : await BakedLight.load(`${import.meta.env.BASE_URL}assets/${world.id}/bakes/${bakeName}`).catch(() => {
      console.info(`no baked light for ${bakeName}: the flat terms light it`);
      return null;
    });
if (bake) {
  const rooms = bake.meta.rooms.flatMap((grid) => {
    const index = layout.rooms.findIndex((r) => r.id === grid.id);
    if (index < 0) {
      console.warn(`bake has room "${grid.id}", not in this space`);
      return [];
    }
    const room = layout.rooms[index];
    const floor = room.level ?? 0;
    return [{ grid, zone: zones[index], floor, top: floor + room.height + 0.5 }];
  });
  glassLight.useBake(bake, rooms);
  baked = bake;
  console.info(`baked indirect light in ${rooms.map((r) => r.grid.id).join(', ')}: ${bake.meta.bakes.length} moments`);
}
windows.forEach((w, i) => { glassLight.panes[i].orosi = w.opening.id === 'hall-east-glass'; });
skies.forEach((s, i) => glassLight.panes[windows.length + i].setSky(s.panel, s.plane));
doors.forEach((d, i) => {
  const pane = glassLight.panes[windows.length + skies.length + i];
  pane.setClear(d.rect, d.plane, d.outlines);
  if (d.shut) pane.opened.value = 0; // a shut door: no light until it opens
});

// Shut doors (the first playable's way that opens): a wooden leaf fills the doorway, on each
// side, until `openDoors` takes it away, lets the light through and the walker in.
const doorLeaves = new THREE.Group();
// Planks 18 cm wide with dark seams, and two iron bands across, so it reads as a door and
// not as one more blind arch. (The leaf's uv is its wall coordinates, in metres.)
const plankSeam = step(0.07, fract(uv().x.div(0.18)));
const bands = step(0.06, abs(uv().y.sub(0.9))).mul(step(0.06, abs(uv().y.sub(2.1))));
const woodMaterial = glassLight.material(
  vec3(0.36, 0.2, 0.1).mul(mix(float(0.45), float(1), plankSeam)).mul(mix(float(0.18), float(1), bands)),
  THREE.DoubleSide,
);
for (const room of layout.rooms) {
  for (const wall of room.walls) {
    for (const o of wall.openings.filter((x) => x.kind === 'door' && x.shut)) {
      const shape = new THREE.Shape(o.outlines[0].map(([x, y]) => new THREE.Vector2(x, y)));
      const leaf = new THREE.Mesh(new THREE.ShapeGeometry(shape), woodMaterial);
      const [u, v, n] = [wall.plane.u, wall.plane.v, wall.plane.normal].map((a) => new THREE.Vector3(...a));
      leaf.quaternion.setFromRotationMatrix(new THREE.Matrix4().makeBasis(u, v, n));
      leaf.position.fromArray(wall.plane.origin).addScaledVector(n, 0.04); // just inside the room
      doorLeaves.add(leaf);
    }
  }
}
scene.add(doorLeaves);

/** Open every shut door: walkable, and the court's light and view come through. */
function openDoors(): void {
  if (!doorLeaves.parent) return;
  scene.remove(doorLeaves);
  doors.forEach((d, i) => {
    if (d.shut) glassLight.panes[windows.length + skies.length + i].opened.value = 1;
  });
  if (layout.walkable_open) walker.walkable = layout.walkable_open;
  updateSun();
}
doors.forEach((d, i) => {
  const room = layout.rooms.findIndex((r) => r.id === d.beyond?.room);
  if (d.beyond && room >= 0) glassLight.panes[windows.length + skies.length + i].beyond = { zone: zones[room], depth: d.beyond.depth };
});
glassLight.assignRooms([...windows.map((w) => w.plane), ...skies.map((s) => s.plane), ...doors.map((d) => d.plane)]);

// Polished floors and pools reflect the space, unless ?noreflect (to compare cost).
// ?reflectscale=1 renders reflections at full resolution; ?polish=0.1 makes floors shinier.
const reflect = !query.has('noreflect');
const resolutionScale = Number(query.get('reflectscale') ?? 0.5);
const floor =
  reflect && layout.rooms.some((r) => r.polished_floor)
    ? new ReflectiveSurface(glassLight, FLOOR, {
        resolutionScale,
        outlines: layout.rooms.filter((r) => r.polished_floor).map((r) => r.floor),
        f0: query.has('polish') ? Number(query.get('polish')) : undefined,
      })
    : null;
// Still water: a mirror, but for slow ripples. One reflection plane serves all the pools at
// one water level (the court's, the hammam's).
const waters = new Map<number, ReflectiveSurface>();
const ripples = new Ripples(); // the breeze, and rings where things fall in (ripples.ts)
(window as unknown as { __ripples: Ripples }).__ripples = ripples;
// Pebbles (pebbles.ts): T throws where you look, a click (not a drag) where you click.
const pebbles = new Pebbles(layout.pools, ripples, scene);
(window as unknown as { __pebbles: Pebbles }).__pebbles = pebbles;
{
  let pressed: { x: number; y: number; at: number } | null = null;
  canvas.addEventListener('pointerdown', (e) => (pressed = { x: e.clientX, y: e.clientY, at: performance.now() }));
  canvas.addEventListener('pointerup', (e) => {
    const p = pressed;
    pressed = null;
    if (!p || Math.hypot(e.clientX - p.x, e.clientY - p.y) > 4 || performance.now() - p.at > 400) return;
    const r = canvas.getBoundingClientRect();
    const ndc = new THREE.Vector2(((e.clientX - r.left) / r.width) * 2 - 1, -((e.clientY - r.top) / r.height) * 2 + 1);
    const ray = new THREE.Raycaster();
    ray.setFromCamera(ndc, camera);
    pebbles.throw(camera.position, ray.ray.direction);
  });
  addEventListener('keydown', (e) => {
    if (e.code !== 'KeyT' || e.repeat || e.target instanceof HTMLInputElement) return;
    pebbles.throw(camera.position, camera.getWorldDirection(new THREE.Vector3()));
  });
}
function waterAt(height: number): THREE.Material {
  if (!reflect) return glassLight.material(WATER);
  let surface = waters.get(height);
  if (!surface) {
    const tilesAsset = assetById.get('pool-tiles') as { path: string } | undefined;
    const here = layout.pools.filter((p) => Math.abs((p.base ?? 0) + p.water_level - height) < 1e-3);
    let under: ((n: Node<'vec3'>) => Node<'vec3'>) | undefined;
    if (tilesAsset) {
      const tiles = new THREE.TextureLoader().load(`${import.meta.env.BASE_URL}assets/${tilesAsset.path}`);
      tiles.colorSpace = THREE.SRGBColorSpace;
      tiles.wrapS = tiles.wrapT = THREE.RepeatWrapping;
      tiles.anisotropy = renderer.getMaxAnisotropy();
      under = (n) => underwater(here, tiles, n); // the tiled floor, seen through the water
    }
    surface = new ReflectiveSurface(glassLight, WATER, { height, resolutionScale, f0: 0.02, blur: 0, ripples, under });
    waters.set(height, surface);
    scene.add(surface.target);
  }
  return surface.material;
}
if (floor) scene.add(floor.target);

const loader = new THREE.TextureLoader();
const wallTextures = new Map<string, WallTexture>();
const bedTextures = new Map<string, THREE.Texture>();
await Promise.all(
  layout.rooms.map(async (r) => {
    const asset = r.wall_texture && (assetById.get(r.wall_texture) as WallTextureAsset | undefined);
    if (!asset || wallTextures.has(asset.id)) return;
    const load = async (path: string, colour: boolean) => {
      const t = await loader.loadAsync(`${import.meta.env.BASE_URL}assets/${path}`);
      t.colorSpace = colour ? THREE.SRGBColorSpace : THREE.NoColorSpace;
      t.wrapS = t.wrapT = THREE.RepeatWrapping;
      t.anisotropy = renderer.getMaxAnisotropy();
      return t;
    };
    // A façade whose arches are set back is drawn with their depth (layout.ts), unless
    // ?flatfacades shows the painted, flat texture (to compare).
    const recess = asset.recess && !query.has('flatfacades') ? asset.recess : null;
    const [tex, albedo, mask] = await Promise.all([
      load(asset.path, true),
      recess ? load(recess.albedo, true) : null,
      recess ? load(recess.mask, false) : null,
    ]);
    wallTextures.set(asset.id, {
      texture: tex,
      period: asset.params.period,
      recess: recess && albedo && mask ? { albedo, mask, depth: recess.depth } : undefined,
    });
  }),
);
// The generated plaster and paving (build-assets' "surface" assets), tiled on rooms' walls,
// ceilings and floors.
const surfaces = new Map<string, SurfaceTile>();
await Promise.all(
  [...assetById.values()]
    .filter((a) => a.kind === 'surface')
    .map(async (a) => {
      const s = a as unknown as { path: string; params: { material: string; metres: number } };
      const tex = await loader.loadAsync(`${import.meta.env.BASE_URL}assets/${s.path}`);
      tex.colorSpace = THREE.SRGBColorSpace;
      tex.wrapS = tex.wrapT = THREE.RepeatWrapping;
      tex.anisotropy = renderer.getMaxAnisotropy(); // floors are mostly seen at a slant
      surfaces.set(s.params.material, { texture: tex, metres: s.params.metres });
    }),
);
await Promise.all(
  [...new Set(layout.beds.map((b) => b.asset))].map(async (id) => {
    const asset = assetById.get(id) as BedAsset | undefined;
    if (!asset) return;
    const tex = await loader.loadAsync(`${import.meta.env.BASE_URL}assets/${asset.path}`);
    tex.colorSpace = THREE.SRGBColorSpace;
    tex.anisotropy = renderer.getMaxAnisotropy();
    bedTextures.set(id, tex);
  }),
);
scene.add(buildRooms(layout, glassLight, floor?.material, wallTextures, surfaces));
scene.add(buildGarden(layout, glassLight, waterAt, bedTextures));
for (const pane of glassLight.panes.slice(0, windows.length)) scene.add(pane.mesh);
// Each dome's drum gets its first glass design.
domes.forEach((d, i) => {
  const asset = assetById.get(d.glass[0]) as GlassAsset | undefined;
  if (!asset) return;
  loader.load(`${import.meta.env.BASE_URL}assets/${asset.path}`, (tex) => {
    tex.colorSpace = THREE.SRGBColorSpace;
    tex.wrapS = THREE.RepeatWrapping; // it wraps round the drum
    tex.anisotropy = renderer.getMaxAnisotropy();
    glassLight.drums[i].set(tex);
    updateSun();
  });
  scene.add(glassLight.drums[i].mesh);
});

const sky = new SkyMesh();
sky.scale.setScalar(1000);
sky.cloudCoverage.value = 0; // its own clouds off: ours (clouds.ts) are the field the shadows use
sky.turbidity.value = 3;
{
  const d = normalize(positionWorld.sub(cameraPosition));
  const low = pow(d.y.abs().clamp(0, 1).oneMinus(), 4); // toward the horizon
  const night = nightSky.mul(low.mul(1.5).add(1));
  const day = vec4(sky.material.colorNode as Node<'vec4'>);
  sky.material.colorNode = vec4(day.rgb.mul(daySky).add(stars ? night.add(stars.milkyWayLight()) : night), 1);
}
scene.add(sky);
if (stars) scene.add(stars.mesh);
const cloudDome = clouds ? clouds.dome(glassLight.sun, cloudLight, cloudSun) : null;
if (cloudDome) scene.add(cloudDome);
if (moon) scene.add(moon.mesh);

let puzzle: Puzzle | null = null; // set up below, once the glass is known (puzzle.ts)

function updateSun(): void {
  sunDirection(clock.hour, clock.day, world.place.latitude, sunDir);
  // Sun strength ramps from 0 at the horizon to 1 at 8° elevation; daylight (sky
  // brightness) also starts a little before sunrise, for twilight.
  const elev = Math.asin(sunDir.y) / (Math.PI / 180);
  const strength = THREE.MathUtils.smoothstep(elev, 0, 8);
  const daylight = THREE.MathUtils.smoothstep(elev, -6, 20);
  const cloud = clouds?.share ?? 1; // the key's share where you stand (clouds.update, each frame)
  cloudShareLit = cloud;
  sunStrengthNow = strength;
  moon?.update(clock.day, clock.hour, sunDir, 0.45 * daylight);
  const byMoon = moon !== null && moon.strength > 0;
  keyDir.copy(byMoon ? moon.toward : sunDir);
  const key = byMoon ? moon.strength : strength * (1 + swellBy * swellNow);
  glassLight.tint.value.set(byMoon ? MOON_TINT.r : 1, byMoon ? MOON_TINT.g : 1, byMoon ? MOON_TINT.b : 1);
  const tonight = moon?.tonight ?? null;
  litWithin.value = lamps ? THREE.MathUtils.lerp(1, lampsTurned ?? nightLevel(nightOf(clock.day, clock.hour)), tonight?.stars ?? 0) : 1;
  glassLight.update(keyDir, key, daylight, cloud, tonight);
  // The bakes are linear in the light: the moon's bounce is the sun's bake for its direction.
  baked?.update(keyDir, key * cloud, daylight + (tonight ? tonight.sky[1] / DAY_SKY[1] : 0));
  cloudLight.value = CLOUD_BRIGHTNESS * daylight + (moon?.onClouds ?? 0);
  const level = lampsTurned ?? nightLevel(nightOf(clock.day, clock.hour));
  lamps?.update(tonight?.stars ?? 0, level);
  if (tonight) {
    // At dusk the day sky's model is brown: less of it as the eyes open, and the last daylight blue.
    const last = daylight * (1 - 1 / tonight.eyes);
    nightSky.value.fromArray(tonight.skySeen).addScaledVector(DUSK_SKY, last);
    daySky.value = (1 - tonight.stars) / tonight.eyes;
    stars?.update(clock.day, clock.hour, world.place.latitude, (STARS * tonight.stars) / (2 * NIGHT_EYES), tonight.faintest);
  }
  cloudSun.value = strength;
  puzzle?.update(sunDir, strength);
  sky.sunPosition.value.copy(sunDir);

  timeInput.value = String(clock.hour);
  timeOut.textContent = formatHour(clock.hour);
  dayOut.textContent = formatDay(clock.day) + (moon ? ` ${moon.year} · ${phaseName(moon.state!)}` : '');
}

// Each window's design as shown, and the window the picker is choosing for.
const chosen: string[] = windows.map((w) => w.opening.glass[0]);
let picked = 0;

/** Show glass design `id` in window `index`. */
function showGlass(index: number, id: string): void {
  const asset = assetById.get(id) as GlassAsset | undefined;
  if (!asset) return;
  const { opening, plane } = windows[index];
  loader.load(`${import.meta.env.BASE_URL}assets/${asset.path}`, (tex) => {
    if (chosen[index] !== id) return tex.dispose(); // chosen again since (the table, say)
    tex.colorSpace = THREE.SRGBColorSpace;
    tex.anisotropy = renderer.getMaxAnisotropy();
    const pane = glassLight.panes[index];
    pane.glass.value.dispose();
    pane.set(tex, opening.panel, plane);
    updateSun(); // the bounce light depends on the glass colour
  });
  chosen[index] = id;
  if (index === picked) describe(index); // the status line describes the picker's window
}

/** The status line: window `index`'s design. */
function describe(index: number): void {
  const asset = assetById.get(chosen[index]) as GlassAsset | undefined;
  if (!asset) return;
  const { tiling, contact_angle, palette } = asset.params ?? {};
  const design = tiling ? `${tiling} tiling · contact angle ${contact_angle}° · ${palette}` : asset.id;
  status.textContent = `${design} · ${backendName}`;
}

// Mesh assets (the muqarnas niche, the vaults) are lit by the glass like everything else.
// Textured parts (the vaults' tiles) keep their texture as the colour; the rest are
// coloured per vertex.
//
// Streaming (pl-tv7.4): they load nearest first from where you start. The loading screen waits
// for those within NEAR_M of the first view; the rest follow once you're in, still nearest
// first, two at a time, before you could walk to them.
const NEAR_M = 25;
const gltfLoader = new GLTFLoader();
const startEye = new THREE.Vector3(...(layout.views[0]?.eye ?? [0, 1.6, 0]));
const placed = layout.objects
  .map((obj) => {
    const asset = assetById.get(obj.asset) as MeshAsset | undefined;
    if (!asset) return null;
    // Where the mesh is: its bounds' centre, turned and moved as it's placed.
    const [lo, hi] = asset.bounds ?? [[0, 0, 0], [0, 0, 0]];
    const centre = new THREE.Vector3((lo[0] + hi[0]) / 2, (lo[1] + hi[1]) / 2, (lo[2] + hi[2]) / 2)
      .applyAxisAngle(new THREE.Vector3(0, 1, 0), THREE.MathUtils.degToRad(obj.rotation_y))
      .add(new THREE.Vector3(...obj.position));
    const reach = new THREE.Vector3(hi[0] - lo[0], hi[1] - lo[1], hi[2] - lo[2]).length() / 2;
    return { obj, asset, distance: Math.max(0, centre.distanceTo(startEye) - reach) };
  })
  .filter((x) => x !== null)
  .sort((a, b) => a.distance - b.distance);
async function placeObject({ obj, asset }: (typeof placed)[number]): Promise<void> {
  const gltf = await gltfLoader.loadAsync(`${import.meta.env.BASE_URL}assets/${asset.path}`);
  {
    gltf.scene.traverse((o) => {
      if (o instanceof THREE.Mesh) {
        const map = (o.material as THREE.MeshStandardMaterial).map;
        if (map) map.anisotropy = renderer.getMaxAnisotropy(); // vaults are seen at a slant
        const albedo = map ? texture(map).rgb : vertexColor().rgb;
        const material = glassLight.shellMaterial(albedo);
        if (lamps && obj.asset.startsWith(LAMP_ASSET)) material.colorNode = vec3(material.colorNode as Node<'vec3'>).add(lamps.bowl(albedo));
        if (lantern && obj.asset === LANTERN_ASSET && map) material.colorNode = lantern.panes(); // its glass, lit from within
        o.material = material;
      }
    });
    gltf.scene.position.set(...obj.position);
    gltf.scene.rotation.y = THREE.MathUtils.degToRad(obj.rotation_y);
    scene.add(gltf.scene);
  }
}
const nearLoads = placed.filter((p) => p.distance < NEAR_M).map((p) => loading.track(placeObject(p)));
const farObjects = placed.filter((p) => p.distance >= NEAR_M);
let nearReady = false;
void Promise.allSettled(nearLoads).then(() => (nearReady = true));
/** Once you're in: the far meshes, nearest first, two at a time; then what only a part of
 * the space needs (the drafting table's data). */
async function streamTheRest(): Promise<void> {
  const queue = [...farObjects];
  const worker = async () => {
    for (let p = queue.shift(); p; p = queue.shift()) await placeObject(p).catch((e) => console.error('streaming', p.asset.id, e));
  };
  // The table first if it has windows to set again, so they're in before you look round.
  const early = record.length > 0;
  if (early) await setUpDrafting();
  await Promise.all([worker(), worker()]);
  if (!early) await setUpDrafting();
  if (import.meta.env.DEV) console.info(`streamed ${farObjects.length} far meshes after the first frame`);
}

// Columns with a generated mesh: one instanced draw per mesh, one instance per column.
const columnsByAsset = new Map<string, Column[]>();
for (const c of layout.columns) {
  if (c.asset) columnsByAsset.set(c.asset, [...(columnsByAsset.get(c.asset) ?? []), c]);
}
for (const [id, columns] of columnsByAsset) {
  const asset = assetById.get(id) as MeshAsset | undefined;
  if (!asset) continue;
  gltfLoader.load(`${import.meta.env.BASE_URL}assets/${asset.path}`, (gltf) => {
    let source: THREE.Mesh | undefined;
    gltf.scene.updateMatrixWorld(true);
    gltf.scene.traverse((o) => {
      if (!source && o instanceof THREE.Mesh) source = o;
    });
    if (!source) return;
    const geometry = source.geometry.clone().applyMatrix4(source.matrixWorld);
    const material = glassLight.material(vertexColor().rgb);
    const instances = new THREE.InstancedMesh(geometry, material, columns.length);
    const m = new THREE.Matrix4();
    columns.forEach((c, i) => instances.setMatrixAt(i, m.makeTranslation(c.center[0], c.base ?? 0, c.center[1])));
    scene.add(instances);
  });
}

/** Leaves, petals and fruit move in the wind: each vertex as freely as 1 − its colour's
 * alpha says (the core's trees.py with_sway; 0 for everything else), as Godot's
 * space.gdshaderinc `swayed` does — a slow, gusting sway, out of step from one instance to
 * the next, and a quick flutter leaf by leaf. */
function swaying(material: THREE.MeshBasicNodeMaterial): THREE.MeshBasicNodeMaterial {
  const w = float(1).sub(vertexColor().a);
  const p = positionLocal;
  const t = time;
  const phase = float(instanceIndex).mul(2.39996).add(dot(p.xz, vec2(0.31, 0.23)));
  const gust = sin(t.mul(0.37).add(float(instanceIndex).mul(0.7))).mul(0.45).add(0.55);
  const sway = vec3(sin(t.mul(1.1).add(phase)), 0, sin(t.mul(1.43).add(phase.mul(1.3))).mul(0.6)).mul(gust);
  const flutter = sin(t.mul(6.3).add(dot(p, vec3(13.1, 17.7, 11.3))));
  material.positionNode = p.add(sway.mul(0.045).add(vec3(0.008, 0.012, 0.008).mul(flutter)).mul(w));
  return material;
}

// Trees: one instanced draw per kind, each turned a different way so they don't repeat.
const treesByAsset = new Map<string, TreeJSON[]>();
for (const t of layout.trees ?? []) treesByAsset.set(t.asset, [...(treesByAsset.get(t.asset) ?? []), t]);
for (const [id, group] of treesByAsset) {
  const asset = assetById.get(id) as MeshAsset | undefined;
  if (!asset) continue;
  gltfLoader.load(`${import.meta.env.BASE_URL}assets/${asset.path}`, (gltf) => {
    let source: THREE.Mesh | undefined;
    gltf.scene.updateMatrixWorld(true);
    gltf.scene.traverse((o) => {
      if (!source && o instanceof THREE.Mesh) source = o;
    });
    if (!source) return;
    const geometry = source.geometry.clone().applyMatrix4(source.matrixWorld);
    // Double-sided: the leaves are thin diamonds, seen from either side (trees.py _leaves).
    const material = swaying(glassLight.material(vertexColor().rgb, THREE.DoubleSide));
    const instances = new THREE.InstancedMesh(geometry, material, group.length);
    const m = new THREE.Matrix4();
    group.forEach((t, i) => {
      m.makeRotationY(i * 2.39996).setPosition(t.center[0], t.base, t.center[1]); // the golden angle
      instances.setMatrixAt(i, m);
    });
    scene.add(instances);
  });
}

// The beds' planting (hedge, roses, border flowers): one instanced draw per planting, on its
// bed's planting ground, a little below the kerb's top (as layout.ts sets the bed's texture).
const BED_SINK = 0.03;
const bedsByPlanting = new Map<string, BedJSON[]>();
for (const b of layout.beds) {
  if (b.planting) bedsByPlanting.set(b.planting, [...(bedsByPlanting.get(b.planting) ?? []), b]);
}

// Birds: a body and two wings each, moved every frame along their rounds (birds.ts).
let flock: Flock | undefined;
if (layout.birds?.length) {
  const loadMesh = async (id: string) => {
    const asset = assetById.get(id) as MeshAsset | undefined;
    if (!asset) return undefined;
    const gltf = await gltfLoader.loadAsync(`${import.meta.env.BASE_URL}assets/${asset.path}`);
    gltf.scene.updateMatrixWorld(true);
    let geometry: THREE.BufferGeometry | undefined;
    gltf.scene.traverse((o) => {
      if (!geometry && o instanceof THREE.Mesh) geometry = o.geometry.clone().applyMatrix4(o.matrixWorld);
    });
    return geometry;
  };
  const ids = [...new Set(layout.birds.flatMap((b) => [b.body, b.wing]))];
  Promise.all(ids.map(loadMesh)).then((geometries) => {
    const byId = new Map(ids.map((id, k) => [id, geometries[k]]));
    if ([...byId.values()].some((g) => !g)) return;
    const material = glassLight.material(vertexColor().rgb, THREE.DoubleSide);
    const mesh = (id: string) => new THREE.Mesh(byId.get(id), material);
    flock = new Flock(layout.birds ?? [], (b) => mesh(b.body), (b) => mesh(b.wing), scene);
  });
}
for (const [id, group] of bedsByPlanting) {
  const asset = assetById.get(id) as MeshAsset | undefined;
  if (!asset) continue;
  gltfLoader.load(`${import.meta.env.BASE_URL}assets/${asset.path}`, (gltf) => {
    let source: THREE.Mesh | undefined;
    gltf.scene.updateMatrixWorld(true);
    gltf.scene.traverse((o) => {
      if (!source && o instanceof THREE.Mesh) source = o;
    });
    if (!source) return;
    const geometry = source.geometry.clone().applyMatrix4(source.matrixWorld);
    const material = swaying(glassLight.material(vertexColor().rgb, THREE.DoubleSide)); // leaves, petals
    const instances = new THREE.InstancedMesh(geometry, material, group.length);
    const m = new THREE.Matrix4();
    group.forEach((b, i) => {
      m.makeTranslation(b.center[0], b.kerb_height - BED_SINK, b.center[1]);
      instances.setMatrixAt(i, m);
    });
    scene.add(instances);
  });
}

// Carpets: one instanced draw per design, lying just above the floor so they don't flicker
// against it. They take the coloured light like any other surface.
const CARPET_LIFT = 0.012; // m
// Wool pile leans one way (toward the end where the weaving began; here +z, along every
// carpet's length), so a carpet looks lighter seen with the pile, where the eye catches the
// fibres' sides, and darker and richer against it, looking into their tips; most at a
// slant, not at all from straight above (pl-7bw). As Godot's space shader does.
const PILE = new THREE.Vector2(0, 1);
const SHEEN = query.has('nosheen') ? 0 : 0.2; // ?nosheen leaves it out, to compare
function pileSheen(albedo: Node<'vec3'>): Node<'vec3'> {
  const V = positionWorld.sub(cameraPosition).normalize(); // eye to the carpet
  const along = vec2(V.x, V.z).normalize().dot(vec2(PILE.x, PILE.y)); // −1 against … 1 with
  const s = along.mul(float(1).sub(V.y.abs())); // fades looking straight down
  return albedo.mul(s.mul(SHEEN).add(1)); // a lift toward white made dark wool 1.4× brighter, too much
}
const carpetsByAsset = new Map<string, LayoutJSON['carpets']>();
for (const c of layout.carpets) {
  carpetsByAsset.set(c.asset, [...(carpetsByAsset.get(c.asset) ?? []), c]);
}
for (const [id, carpets] of carpetsByAsset) {
  const asset = assetById.get(id) as CarpetAsset | undefined;
  if (!asset) continue;
  loader.load(`${import.meta.env.BASE_URL}assets/${asset.path}`, (tex) => {
    tex.colorSpace = THREE.SRGBColorSpace;
    tex.anisotropy = renderer.getMaxAnisotropy(); // carpets are mostly seen at a slant
    // The plane covers the image at the carpet's scale: the image is taller than the carpet
    // by its fringes, which are cut where the texture is transparent between the threads.
    const { width, length } = carpets[0];
    const img = tex.image as { width: number; height: number };
    const span = Math.max(length, (width * img.height) / img.width);
    const geometry = new THREE.PlaneGeometry(width, span).rotateX(-Math.PI / 2);
    const material = glassLight.material(pileSheen(texture(tex).rgb));
    material.opacityNode = texture(tex).a;
    material.alphaTest = 0.5;
    const rugs = new THREE.InstancedMesh(geometry, material, carpets.length);
    const m = new THREE.Matrix4();
    carpets.forEach((c, i) => rugs.setMatrixAt(i, m.makeTranslation(c.center[0], CARPET_LIFT, c.center[1])));
    scene.add(rugs);
  });
}

// Sound: the layout's first source (a voice at the niche), through the room's reverb. Audio
// can only start from a click, so it waits for the Sound button. ?audiocost measures its
// real CPU cost offline and shows it in the status line.
const irAsset = (layout.acoustics && assetById.get(layout.acoustics.impulse_response)) as
  | { path: string }
  | undefined;
// The ambient loops and footsteps (build-assets' "sound-*" assets) for every other source.
const ambience: AmbienceAssets = { loops: {}, steps: {}, plops: [] };
for (const a of assetById.values()) {
  const s = a as { id: string; kind: string; path: string; params?: { variants?: number; seconds_each?: number } };
  if (s.kind !== 'sound') continue;
  const name = s.id.replace(/^sound-/, '');
  if (name.startsWith('steps-')) {
    ambience.steps[name.slice(6)] = { url: `${import.meta.env.BASE_URL}assets/${s.path}`, variants: s.params?.variants ?? 1, seconds: s.params?.seconds_each ?? 0.45 };
  } else if (name.startsWith('plop-')) ambience.plops?.push(`${import.meta.env.BASE_URL}assets/${s.path}`);
  else ambience.loops[name] = `${import.meta.env.BASE_URL}assets/${s.path}`;
}
// Each room's own reverb, crossfaded as you walk between rooms.
const roomIrs: Record<string, string> = {};
for (const [room, a] of Object.entries(layout.acoustics?.rooms ?? {})) {
  const asset = assetById.get(a.impulse_response) as { path: string } | undefined;
  if (asset) roomIrs[room] = `${import.meta.env.BASE_URL}assets/${asset.path}`;
}
const inRoom = roomAt(layout);
const sound =
  irAsset && layout.sounds.length
    ? new SpaceSound(`${import.meta.env.BASE_URL}assets/${irAsset.path}`, layout.sounds, ambience, footstepsAt(layout), roomIrs, (x, z, y) => inRoom(x, z, y)?.id ?? null)
    : null;
pebbles.onLand = (at) => sound?.plop(at);
soundButton.hidden = !sound;
soundButton.addEventListener('click', async () => {
  if (!sound) return;
  const on = await sound.toggle();
  soundButton.setAttribute('aria-pressed', String(on));
  soundButton.textContent = on ? 'Sound: on' : 'Sound: off';
});
if (sound && irAsset && query.has('audiocost')) {
  measureAudioCost(`${import.meta.env.BASE_URL}assets/${irAsset.path}`).then((check) => {
    const rt = layout.acoustics!.rt60_eyring_s;
    status.textContent =
      `audio cost ${(check.costRatio * 100).toFixed(2)} % of a core · ` +
      `RT60 ${rt.join(' / ')} s · peak ${check.peak.toFixed(2)} · ` +
      `tail ${check.tailRms.toFixed(4)} (dry ${check.dryTailRms.toFixed(4)})`;
    console.info('audio check', check);
  });
}

// One button per named view in the layout.
function setView(id: string): void {
  const view = layout.views.find((v) => v.id === id);
  if (!view) return;
  walker.lookFrom(new THREE.Vector3(...view.eye), new THREE.Vector3(...view.target));
  viewsEl.querySelectorAll('button').forEach((b) =>
    b.setAttribute('aria-pressed', String(b.dataset.view === id)),
  );
}
viewsEl.replaceChildren(
  ...layout.views.map((v) => {
    const b = document.createElement('button');
    b.dataset.view = v.id;
    b.textContent = v.name;
    b.addEventListener('click', () => setView(v.id));
    return b;
  }),
);

// The first playable: a broken window to restore and an hour to find (puzzle.ts).
if (layout.puzzle) {
  const spec = layout.puzzle;
  const index = windows.findIndex((w) => w.opening.id === spec.pane);
  const asset = assetById.get(spec.inscription.asset) as { path: string } | undefined;
  if (index >= 0 && asset) {
    const { origin, normal } = windows[index].plane;
    const zone = glassLight.zoneAt(origin[0] + 0.5 * normal[0], origin[2] + 0.5 * normal[2]); // its room
    const tex = await loader.loadAsync(`${import.meta.env.BASE_URL}assets/${asset.path}`);
    tex.colorSpace = THREE.SRGBColorSpace;
    puzzle = new Puzzle({
      puzzle: spec,
      light: glassLight,
      paneIndex: index,
      plane: windows[index].plane,
      columns: layout.columns.filter((c) => glassLight.zoneAt(c.center[0], c.center[1]) === zone),
      inscriptionTexture: tex,
      showGlass: (id) => showGlass(index, id),
      scene,
      panel: windows[index].opening.panel,
      glassUrl: (id) => {
        const glass = assetById.get(id) as GlassAsset | undefined;
        return glass && `${import.meta.env.BASE_URL}assets/${glass.path}`;
      },
      kaleidoscope: !query.has('buttons'), // ?buttons: the first version's panel of choices
      pause: (on) => (walker.paused = on),
      inZone: (x, z) => glassLight.zoneAt(x, z) === zone,
      paneMesh: glassLight.panes[index].mesh,
      onSolved: openDoors,
      solids: layout.massing ?? [],
      floorTexture: await (async () => {
        const floor = spec.floor && (assetById.get(spec.floor.asset) as { path: string } | undefined);
        if (!floor) return null;
        const t = await loader.loadAsync(`${import.meta.env.BASE_URL}assets/${floor.path}`);
        t.colorSpace = THREE.SRGBColorSpace;
        t.anisotropy = renderer.getMaxAnisotropy();
        return t;
      })(),
    });
  }
}

// The drafting table in the Glass Hall (drafting.ts): draw star patterns as the glass's were.
// Set up once you're in (streamTheRest): its data is half a megabyte, for one corner of the hall.
let drafting: DraftingTable | null = null;
async function setUpDrafting(): Promise<void> {
  const tableAt = layout.objects.find((o) => o.asset === 'drafting-table');
  const draftingAsset = assetById.get('drafting-data') as { path: string } | undefined;
  if (!tableAt || !draftingAsset) return;
  const data = await fetchJSON<DraftingData>(`${import.meta.env.BASE_URL}assets/${draftingAsset.path}`);
  const setter = await windowSetter(data, tableAt.position);
  drafting = new DraftingTable({
    data,
    setInWindows: setter?.set,
    windows: setter?.names,
    nearestWindow: setter?.nearest,
    light: glassLight,
    scene,
    position: tableAt.position,
    rotationY: tableAt.rotation_y,
    pause: (on) => (walker.paused = on),
    // The last design drawn, kept with the windows (pl-0z9.10): the board opens on it, and the
    // lantern shows it.
    start: keeping ? loadDrawn(localStorage, drawnKey, { tilings: [...Object.keys(data.tilings), PENROSE], palettes: Object.keys(data.palettes) }) ?? undefined : undefined,
    onDraw: (d, settable) => {
      canvas.dataset.board = drawnName(d);
      if (!settable) return; // girih's are the picker's: the lantern keeps the last it could show
      if (keeping) saveDrawn(localStorage, drawnKey, d);
      if (!lantern || drawnName(d) === canvas.dataset.lantern) return;
      lantern.setGlass(lanternTexture(new THREE.CanvasTexture(drawStrip(data, d, lantern.params))));
      canvas.dataset.lantern = drawnName(d);
    },
  });
  if (import.meta.env.DEV) Object.assign(window, { __drafting: drafting });
  // The windows kept from before, then ?glass=east-3:4.8.8:62:Shiraz (a sentence: the 3rd east
  // window from the north, or "east" for all, set as if at the table), for repeatable views;
  // give it more than once for more windows. What names a tiling, palette or window this build
  // hasn't is let go.
  for (const said of [...record, ...query.getAll('glass')]) {
    const s = parseSentence(said);
    const known = s && (s.tiling in data.tilings || s.tiling === PENROSE) && s.palette in data.palettes;
    if (!setter || !s || !known || (s.window !== null && s.window >= setter.names.length)) {
      console.error(`let go of the window ${said}: no such window, tiling or palette`);
      record = record.filter((r) => r !== said);
      if (keeping) saveRecord(localStorage, recordKey, record);
      continue;
    }
    setter.set({ tiling: s.tiling, angle: s.angle, palette: s.palette, scale: s.scale, construction: false }, s.window);
  }
  if (!setter) return;
  // In the dev server, a window can be set from the console as a sentence, for tests.
  if (import.meta.env.DEV) {
    Object.assign(window, {
      __setGlass: (said: string) => {
        const s = parseSentence(said);
        if (s) setter.set({ tiling: s.tiling, angle: s.angle, palette: s.palette, scale: s.scale, construction: false }, s.window);
      },
    });
  }
  await setUpNiche(data, setter);
}

// The first resonance (pl-0z9.4). Every few seconds while the sun's up, and on arrival, the
// watch asks whether a whole eight-pointed star of the windows' light sits centred in the
// niche (resonance.ts, the core's light test). When it does, what was found is kept for the
// Book, wherever you are, and the moment plays (moment.ts): one at a time, the watch waiting
// until it's over. ?found=check, in the dev server only, lets it answer without the light,
// so long as some window is set, for tests.
const WATCH_EVERY = 3; // s
let watch: NicheWatch | null = null;
let watchDue = false; // step at the next frame: on arrival
let nicheRoom: string | null = null; // the room the niche opens from (resonance.ts Niche.room)
let watchClock = 0;
let couplet: Couplet | null = null;
let setarUrl: string | null = null;
const nicheVoice = layout.sounds.find((s) => s.id === 'niche-voice');
const moment = new Moment(document.querySelector<HTMLElement>('#couplet')!, () => {
  if (setarUrl && nicheVoice) void sound?.once(setarUrl, new THREE.Vector3(...nicheVoice.position));
});
async function setUpNiche(data: DraftingData, setter: WindowSetter): Promise<void> {
  const hall = nicheHall(layout, setter.params, setter.alpha, data, world.place.latitude);
  const book = assetById.get('book-divan') as { path: string } | undefined;
  if (!hall) return;
  nicheRoom = hall.niche.room;
  // Restoring saved windows runs before distant meshes stream. Only the verse needs the Book.
  if (book) {
    try {
      const divan = await fetchJSON<{ ghazals: { found_by?: string; couplets: [string, string][]; english?: { stanzas: string[][] } }[] }>(
        `${import.meta.env.BASE_URL}assets/${book.path}`,
      );
      const ghazal = divan.ghazals.find((g) => g.found_by === 'niche');
      if (ghazal?.couplets[0]) couplet = { persian: ghazal.couplets[0], english: ghazal.english?.stanzas[0] ?? [] };
    } catch (error) {
      console.warn('Could not load the Divan. The niche will answer with light and sound alone.', error);
    }
  }
  const setar = assetById.get('music-setar-shur-niche') as { path: string } | undefined;
  if (setar) setarUrl = `${import.meta.env.BASE_URL}assets/${setar.path}`;
  const check = import.meta.env.DEV && query.get('found') === 'check';
  // ?found=check: the first window set answers, whatever the light.
  watch = new NicheWatch(hall, check ? (_hall, record) => record[0] ?? null : undefined);
  watchDue = true;
}

// Out of the room the niche opens from, the moment is the light and a far setar (it sounds from
// the niche); the couplet is for one who's there (owner, 11 Dec 2026). data-written counts the
// moments that wrote it.
canvas.dataset.written = '0';

function answered(): void {
  if (!found.includes('niche')) {
    found = [...found, 'niche'];
    if (keeping) saveFound(localStorage, foundKey, found);
    canvas.dataset.found = found.join(' ');
  }
  canvas.dataset.moment = String(Number(canvas.dataset.moment) + 1);
  // A cloud over the sun drifts off it; a clear sun shines a little stronger.
  swellBy = 0;
  if (clouds && clouds.share < 0.95) clouds.clearSun(TIMING.swell);
  else swellBy = SWELL;
  const there = inRoom(camera.position.x, camera.position.z, camera.position.y)?.id === nicheRoom;
  const written = there && couplet ? couplet : { persian: ['', ''] as [string, string], english: [] }; // (an older build's Book has none)
  if (written === couplet) canvas.dataset.written = String(Number(canvas.dataset.written) + 1);
  moment.begin(timer.getElapsed(), written);
}

/** Drawing a pattern from the table into the hall's east windows (pl-aul.3): drawn at the
 * glass's own origin and scale, kept inside the arches, the wooden frame laid over it, as
 * the core renders glass (persia/glass.py `window_mask_and_frame`). The pane's texture is
 * what colours the light through it, so the light follows. Into all of them, or one
 * (pl-0z9.2): its strip of the picture (persia/drafting.py `window_strips`), the others
 * keeping the glass they have. */
// The windows you set are kept between visits (pl-0z9.3), in this browser, as sentences
// (sentences.ts). A ?glass= view shows what it says and keeps nothing, unless it names a record
// of its own (?record=, for tests); its windows are still this visit's record, for the niche.
const keeping = !query.has('glass') || query.has('record');
const recordKey = query.has('record') ? `kaleidoscope/record/${query.get('record')}` : `kaleidoscope/windows/${world.id}/${layout.id}`;
const drawnKey = `${recordKey}-drawn`; // the last design drawn at the table (pl-0z9.10)
let record: string[] = keeping ? loadRecord(localStorage, recordKey) : [];
// What the hall has answered, kept beside the windows (pl-0z9.4); for the Book, and for tests
// in #scene's data-found (and data-moment, the moments played this visit).
const foundKey = query.has('record') ? `${recordKey}/found` : `kaleidoscope/found/${world.id}/${layout.id}`;
let found: string[] = keeping ? loadFound(localStorage, foundKey) : [];
canvas.dataset.found = found.join(' ');
canvas.dataset.moment = '0';
interface WindowStrip {
  u0: number;
  u1: number;
}
const WINDOW_NAMES = ['the northernmost', 'the 2nd from the north', 'the 3rd from the north', 'the 3rd from the south', 'the 2nd from the south', 'the southernmost'];
interface HallWindowAsset {
  path: string;
  mask: string;
  head?: string; // the frame with its arch's head open, for a window set here (pl-0z9.4)
  params: { origin: [number, number]; px_per_m: number; reference_px_per_m: number; star_radius_px: number; windows?: WindowStrip[]; niche?: Niche };
}
interface WindowSetter {
  set: (d: Design, window: number | null) => void;
  names: string[];
  nearest: number;
  params: HallWindowAsset['params'];
  alpha: { mask: Uint8Array; frame: Uint8Array; head: Uint8Array; W: number; H: number }; // for the niche's light test
}
async function windowSetter(data: DraftingData, table: [number, number, number]): Promise<WindowSetter | undefined> {
  const asset = assetById.get('hall-window') as HallWindowAsset | undefined;
  const index = windows.findIndex((w) => w.opening.id === 'hall-east-glass');
  if (!asset || index < 0) return undefined;
  const image = async (path: string) => {
    const img = new Image();
    img.src = `${import.meta.env.BASE_URL}assets/${path}`;
    await img.decode();
    return img;
  };
  // The east glass as built, to start from: loaded here, as the pane's own may not be in yet.
  const builtId = chosen[index];
  const built = assetById.get(builtId) as GlassAsset | undefined;
  let frame: HTMLImageElement, closed: HTMLImageElement, mask: HTMLImageElement, builtImage: HTMLImageElement | null;
  try {
    // What's set fills the arch's head too: its frame with the head open, when built.
    [frame, closed, mask, builtImage] = await Promise.all([image(asset.head ?? asset.path), image(asset.path), image(asset.mask), built ? image(built.path) : null]);
  } catch (e) {
    console.error('drafting: the hall window frame or mask did not load; no setting patterns in the windows', e);
    return undefined;
  }
  const { origin, px_per_m, reference_px_per_m, star_radius_px } = asset.params;
  const strips = asset.params.windows ?? [];
  const { opening, plane } = windows[index];
  // The window nearest the table, where it's set first: each strip's middle on the wall.
  const panel = opening.panel!;
  const at = (s: WindowStrip) => {
    const x = panel.x0 + ((s.u0 + s.u1) / 2) * (panel.x1 - panel.x0);
    return new THREE.Vector3(...plane.origin).addScaledVector(new THREE.Vector3(...plane.u), x);
  };
  const here = new THREE.Vector3(...table);
  const nearest = strips.reduce((best, s, i) => (at(s).distanceTo(here) < at(strips[best]).distanceTo(here) ? i : best), 0);
  const W = frame.naturalWidth;
  const H = frame.naturalHeight;
  // The east glass as it stands: what the picker chose, then what the table set in it.
  const glass = document.createElement('canvas');
  glass.width = W;
  glass.height = H;
  const set = (design: Design, window: number | null) => {
    const g = glass.getContext('2d')!;
    if (chosen[index] !== 'drafted') {
      // The built design (or the picker's since), as the starting glass for the windows not set here.
      g.clearRect(0, 0, W, H);
      const start = chosen[index] === builtId && builtImage ? builtImage : (glassLight.panes[index].glass.value.image as CanvasImageSource);
      g.drawImage(start, 0, 0, W, H);
    }
    const strip = window === null ? { u0: 0, u1: 1 } : strips[window];
    const x0 = Math.floor(strip.u0 * W);
    const x1 = Math.ceil(strip.u1 * W);
    const pattern = document.createElement('canvas');
    pattern.width = W;
    pattern.height = H;
    const ctx = pattern.getContext('2d')!;
    ctx.beginPath();
    ctx.rect(x0, 0, x1 - x0, H);
    ctx.clip();
    drawPattern(ctx, data, design, (star_radius_px * px_per_m) / reference_px_per_m, 1, origin);
    ctx.globalCompositeOperation = 'destination-in';
    ctx.drawImage(mask, 0, 0);
    ctx.globalCompositeOperation = 'source-over';
    ctx.drawImage(frame, 0, 0);
    g.clearRect(x0, 0, x1 - x0, H);
    g.drawImage(pattern, x0, 0, x1 - x0, H, x0, 0, x1 - x0, H);
    const tex = new THREE.CanvasTexture(glass);
    tex.colorSpace = THREE.SRGBColorSpace;
    tex.anisotropy = renderer.getMaxAnisotropy();
    const pane = glassLight.panes[index];
    if (chosen[index] === 'drafted') pane.glass.value.dispose();
    pane.set(tex, opening.panel, plane);
    updateSun(); // the bounce light depends on the glass colour
    chosen[index] = 'drafted';
    // This visit's windows are known to the niche's watch whether or not they're kept, and it
    // looks at once (as Godot's).
    record = kept(record, sentence({ window, tiling: design.tiling, angle: design.angle, palette: design.palette, scale: design.scale ?? 1 }));
    if (keeping) saveRecord(localStorage, recordKey, record);
    watchDue = true;
    const where = window === null ? 'all the east windows' : WINDOW_NAMES[window] ?? `window ${window + 1}`;
    if (index === picked) status.textContent = `Drawn at the table, in ${where}: ${design.tiling} tiling · contact angle ${design.angle}°${(design.scale ?? 1) !== 1 ? ` · scale ${design.scale}` : ''} · ${design.palette} · ${backendName}`;
  };
  // The pictures' alpha, for the niche's light test (resonance.ts): the glazed arches, the wood.
  const alphaOf = (img: HTMLImageElement) => {
    const c = document.createElement('canvas');
    c.width = W;
    c.height = H;
    const g = c.getContext('2d', { willReadFrequently: true })!;
    g.drawImage(img, 0, 0);
    const rgba = g.getImageData(0, 0, W, H).data;
    return Uint8Array.from({ length: W * H }, (_, i) => rgba[4 * i + 3]);
  };
  const alpha = { mask: alphaOf(mask), frame: alphaOf(closed), head: alphaOf(frame), W, H };
  return { set, names: strips.map((_, i) => WINDOW_NAMES[i] ?? `window ${i + 1}`), nearest, params: asset.params, alpha };
}

// In the dev server, the puzzle and camera are reachable from the console, for checking.
if (import.meta.env.DEV) Object.assign(window, { __puzzle: puzzle, __scene: scene, __camera: camera, __walker: walker, __baked: baked, __openDoors: openDoors, __windowInView: windowInView });

// The picker chooses the design for one window at a time: the one you last looked at that
// has designs to choose between (the first such, to begin with). Looking at another, the
// picker follows it; looking away, it stays. Each window keeps the design chosen for it.
const choosable = windows.flatMap((w, i) => (w.opening.glass.length > 1 ? [i] : []));
function pickWindow(index: number): void {
  picked = index;
  const { opening } = windows[index];
  picker.innerHTML = opening.glass.map((id) => `<option value="${id}">${id}</option>`).join('');
  picker.value = chosen[index];
  picker.setAttribute('aria-label', `Glass design for ${opening.id}`);
  picker.title = opening.id;
  describe(index);
}
/** The choosable window whose panel the view's centre falls on, nearest first; or -1. */
function windowInView(): number {
  const eye = camera.position;
  const look = camera.getWorldDirection(new THREE.Vector3());
  let best = -1;
  let bestT = 40; // m: farther than any room
  for (const i of choosable) {
    const { opening, plane } = windows[i];
    const n = new THREE.Vector3(...plane.normal);
    const o = new THREE.Vector3(...plane.origin);
    const facing = look.dot(n);
    if (Math.abs(facing) < 1e-3) continue;
    const t = o.clone().sub(eye).dot(n) / facing;
    if (t <= 0 || t >= bestT) continue;
    const q = eye.clone().addScaledVector(look, t).sub(o);
    const x = q.dot(new THREE.Vector3(...plane.u));
    const y = q.dot(new THREE.Vector3(...plane.v));
    const r = opening.panel;
    if (x >= r.x0 && x <= r.x1 && y >= r.y0 && y <= r.y1) {
      best = i;
      bestT = t;
    }
  }
  return best;
}
if (windows.length) {
  windows.forEach((w, i) => showGlass(i, w.opening.glass[0]));
  picker.hidden = choosable.length === 0; // nothing to choose between
  if (choosable.length) pickWindow(choosable[0]);
  picker.addEventListener('change', () => {
    // A built design over the east windows covers what the table set in them.
    if (windows[picked].opening.id === 'hall-east-glass') {
      record = [];
      if (keeping) saveRecord(localStorage, recordKey, record);
    }
    showGlass(picked, picker.value);
  });
  if (choosable.length > 1) {
    setInterval(() => {
      const i = windowInView();
      if (i >= 0 && i !== picked) pickWindow(i);
    }, 250);
  }
} else {
  status.textContent = `${layout.name} · ${backendName}`;
}

function resize(): void {
  const { clientWidth: w, clientHeight: h } = canvas;
  renderer.setSize(w, h, false);
  camera.aspect = w / h;
  camera.updateProjectionMatrix();
}
timeInput.addEventListener('input', () => {
  clock.hour = Number(timeInput.value);
  updateSun();
});
dayInput.addEventListener('input', () => {
  clock.day = Number(dayInput.value);
  updateSun();
});
playButton.addEventListener('click', () => {
  clock.playing = !clock.playing;
  playButton.setAttribute('aria-pressed', String(clock.playing));
  playButton.textContent = clock.playing ? 'Pause' : 'Play the day';
});

new ResizeObserver(resize).observe(canvas);
// ?view=… opens at one of the layout's named views (as a blog post embeds a moment), else
// where the world starts, else (in another of its spaces) the first.
const startView = [query.get('view'), layout.id === world.start.space ? world.start.view : null].find((id) =>
  layout.views.some((v) => v.id === id),
);
setView(startView ?? layout.views[0]?.id ?? '');
// ?eye=x,y,z&look=x,y,z: any eye, for pictures from where no named view stands.
const eyeAt = query.get('eye')?.split(',').map(Number);
const lookAt = query.get('look')?.split(',').map(Number);
if (eyeAt?.length === 3 && lookAt?.length === 3 && [...eyeAt, ...lookAt].every(Number.isFinite)) {
  walker.lookFrom(new THREE.Vector3(...eyeAt), new THREE.Vector3(...lookAt));
}
dayInput.value = String(clock.day);
updateSun();

const HOURS_PER_SECOND = 1 / 3; // daytime; nights pass eight times faster
const timer = new THREE.Timer();
const stats = new FrameStats(renderer, document.querySelector<HTMLElement>('#stats')!);
stats.visible = showStats;
addEventListener('keydown', (e) => {
  if (e.key === '`') stats.visible = !stats.visible;
});

// Photo mode (pl-tv7.3): P hides everything but the scene and holds the hour still (walk and
// look to frame it); Enter saves the view as a PNG at twice the screen's resolution, light
// shafts and all; P again comes back, the day playing on if it was.
const photoHint = document.querySelector<HTMLElement>('#photo-hint')!;
const photo = { on: false, wasPlaying: false, save: false };
let photoHintTimer = 0;
addEventListener('keydown', (e) => {
  if (e.target instanceof HTMLInputElement || e.target instanceof HTMLSelectElement || e.repeat) return;
  if (e.code === 'KeyP') {
    photo.on = !photo.on;
    document.body.classList.toggle('photo', photo.on);
    photoHint.hidden = !photo.on;
    photoHint.classList.remove('gone');
    window.clearTimeout(photoHintTimer);
    if (photo.on) {
      photoHintTimer = window.setTimeout(() => photoHint.classList.add('gone'), 3000);
      photo.wasPlaying = clock.playing;
      clock.playing = false;
    } else clock.playing = photo.wasPlaying;
  } else if (e.code === 'Enter' && photo.on) {
    photo.save = true;
  }
});

/** Render one frame at `scale` times the screen's resolution and save it as a PNG. Read at
 * once, in the same task as the render, before the frame is presented. */
function savePhoto(scale: number): void {
  const ratio = renderer.getPixelRatio();
  renderer.setPixelRatio(Math.min(window.devicePixelRatio * scale, 4));
  resize();
  if (shaftsInput.checked && glassLight.strength.value > 0) shafts.render();
  else renderer.render(scene, camera);
  const view = layout.views.find((v) => v.id === viewsEl.querySelector('[aria-pressed="true"]')?.getAttribute('data-view'))?.id ?? 'view';
  const name = `${world.id}-${layout.id}-${view}-${formatHour(clock.hour).replace(':', '')}.png`;
  canvas.toBlob((blob) => {
    if (!blob) return;
    const a = document.createElement('a');
    a.href = URL.createObjectURL(blob);
    a.download = name;
    a.click();
    window.setTimeout(() => URL.revokeObjectURL(a.href), 1000);
    if (import.meta.env.DEV) Object.assign(window, { __lastPhoto: { name, blob, width: canvas.width, height: canvas.height } });
  }, 'image/png');
  renderer.setPixelRatio(ratio);
  resize();
}

// Shafts are on unless ?noshafts; switching them off skips the pass entirely. They come
// only through glass and doorways, not open sky, where all the air is sunlit.
// ?shaftscale=1 renders them at full resolution, for comparison; ?shaftsteps=1500 makes
// them heavy enough to drop frames, which measures their real cost (docs/performance.md).
const shafts = new LightShafts(
  renderer,
  scene,
  camera,
  glassLight,
  Number(query.get('shaftscale') ?? 0.5),
  query.has('shaftsteps') ? Number(query.get('shaftsteps')) : undefined,
);
shaftsInput.checked = !query.has('noshafts');
// Dust motes glinting in the beams (dust.ts): with the shafts, unless ?nodust; ?dust=<n>
// sets how bright a sunlit mote is.
const dust = query.has('nodust') ? null : new DustMotes(glassLight);
if (dust) {
  if (query.has('dust')) dust.brightness.value = Number(query.get('dust'));
  scene.add(dust.sprite);
}

// Eyes adapt: exposure eases toward the level of the room you're in (from its daylight),
// quickly when it gets brighter, slowly when it gets darker. Stepping from the dim
// vestibule into the court dazzles for a moment, then settles. ?noadapt holds it at 1.
const adapt = !query.has('noadapt');
const LAMPS_SEEN_FULL = 0.5; // as eyes.gd
function targetExposure(): number {
  const { x, z } = camera.position;
  let daylight = glassLight.daylightAt(x, z);
  // With its lamps lit, it's the lamps that light a room: alike in all that have them (eyes.gd).
  // The eyes don't make up for their level down to LAMPS_SEEN_FULL, so turning them shows; turned
  // lower, the eyes open wider, but never further than the room's own night (pl-co2).
  if (lamps && lampRooms.has(glassLight.zoneAt(x, z)) && lamps.dark > 0) {
    const seen = Math.min(lamps.lit.value / lamps.dark / LAMPS_SEEN_FULL, 1);
    daylight = THREE.MathUtils.lerp(daylight, Math.max(seen, daylight), lamps.dark);
  }
  return (baseExposure * KEY * (moon?.tonight?.eyes ?? 1)) / Math.sqrt(daylight);
}
if (adapt) renderer.toneMappingExposure = targetExposure();
function adaptExposure(dt: number): void {
  const target = targetExposure();
  const current = renderer.toneMappingExposure;
  const tau = target < current ? 0.8 : 3.0; // seconds: to bright, to dark
  renderer.toneMappingExposure = target + (current - target) * Math.exp(-dt / tau);
}

// Compile the shaders before the first frame, so the screen keeps moving meanwhile rather
// than the tab freezing on that frame (most of the local wait, pl-tv7.4).
loading.stage = 'Preparing the light…';
await renderer.compileAsync(scene, camera).catch((e) => console.warn('precompiling the shaders', e));
let streaming = false; // the loading screen lifted, the far parts on their way
renderer.setAnimationLoop((now) => {
  stats.begin(now);
  timer.update(now);
  const dt = Math.min(timer.getDelta(), 0.1); // seconds; capped so a stalled tab doesn't jump
  if (clock.playing) {
    const rate = sunDir.y > -0.1 ? HOURS_PER_SECOND : HOURS_PER_SECOND * 8;
    clock.hour = (clock.hour + dt * rate) % 24;
    updateSun();
  }
  walker.update(dt);
  if (clouds) {
    // The clouds drift on; when the sun's share where you stand moves, relight the bounce.
    clouds.update(clock.day, clock.hour, dt, keyDir, camera.position);
    cloudDome?.position.copy(camera.position);
    if (Math.abs(clouds.share - cloudShareLit) > 0.02) updateSun();
  }
  if (watch && !moment.playing) {
    watchClock += dt;
    if (watchDue || watchClock >= WATCH_EVERY) {
      watchClock = 0;
      watchDue = false;
      if (sunDir.y > 0 && watch.step(record, clock.day, clock.hour)) answered();
    }
  }
  if (moment.playing || swellNow > 0) {
    const s = moment.update(timer.getElapsed());
    if (Math.abs(s - swellNow) > 0.005 || (s === 0 && swellNow > 0)) {
      swellNow = s;
      updateSun();
    }
  }
  flock?.update(timer.getElapsed());
  ripples.update(timer.getElapsed());
  pebbles.update(timer.getElapsed(), dt);
  glassLight.eyeZone.value = glassLight.zoneAt(camera.position.x, camera.position.z);
  puzzle?.frame(camera, sunDir, sunStrengthNow);
  moon?.follow(camera.position);
  drafting?.frame(camera);
  baked?.step(); // one grid of a pending blend a frame
  if (adapt) adaptExposure(dt);
  sound?.update(camera);
  if (dust) dust.sprite.visible = shaftsInput.checked && glassLight.strength.value > 0;
  // No sun, no shafts: skip the pass at night.
  if (shaftsInput.checked && glassLight.strength.value > 0) shafts.render();
  else renderer.render(scene, camera);
  if (photo.save) {
    photo.save = false;
    savePhoto(2);
  }
  // In: the first frame with what's near you is drawn; lift the screen and stream the rest.
  if (nearReady && !streaming) {
    streaming = true;
    loading.lift();
    void streamTheRest();
  }
  stats.end();
});

async function fetchJSON<T>(url: string): Promise<T> {
  const res = await fetch(url);
  if (!res.ok) throw new Error(`${url}: ${res.status}`);
  return (await res.json()) as T;
}
