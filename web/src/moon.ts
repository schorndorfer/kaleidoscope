// The moon over the courts (pl-2rl.3), as core/moon.py computes it: Paul Schlyter's method
// (https://stjarnhimlen.se/comp/ppcomp.html: mean elements, Kepler's equation, the twelve
// longitude, five latitude and two distance perturbations, parallax, phase) for a year
// (the world's, or ?year=), a day of the year and a local solar hour at the world's place,
// placed by the stars' sidereal clock (core/stars.py's
// horizon_matrix) from the project's own sun.
//
// The disc is a small sphere just behind the cloud dome (so passing cloud hides it), its face
// NASA's LROC map lit by the Lommel-Seeliger law, as godot/moon.gdshaderinc draws it.
import * as THREE from 'three/webgpu';
import { cameraPosition, dot, float, max, normalWorld, positionWorld, select, texture, uniform, uv, vec3 } from 'three/tsl';
import type { Place } from './world';

const MEAN_DISTANCE = 60.2666; // Earth radii
const OBLIQUITY = 23.44; // as the project's sun (core/stars.py)
const DEG = Math.PI / 180;

/** A full moon's light against the sun's (godot/moon.gd FULL_MOON_ENERGY / (5/π)): far above
 * the true ~1/400 000, standing for eyes long adapted to the dark. */
const FULL_MOON_STRENGTH = 0.07 / (5 / Math.PI);
const NIGHT_GLOW = 0.6; // the lit face's radiance at night
const DAY_GLOW = 0.35; // by day, against the sky's luminance
const DISTANCE = 97; // m: behind the cloud dome (95), inside the far plane (100)
export const MOON_TINT = new THREE.Color(0.62, 0.78, 1.0);
// The night's grade, as godot/moon.gd (which says why): the sky's light in the shade against
// its share by day, the sky as seen, a moonless night's, how far the eyes open.
const SHADE = 0.4;
const SKY_SEEN = [0.03, 0.045, 0.065];
const STARLIGHT = 0.01;
const COOL = [0.8, 1.0, 1.25];
export const NIGHT_EYES = 6;
/** The day's sky at the zenith (godot/space.gd sky_radiance), against the sun's light. */
export const DAY_SKY = [0.45, 0.62, 1.0].map((c) => (c * 0.8) / (5 / Math.PI));

export interface MoonAsset {
  kind: 'moon';
  path: string;
  params: { mean: number; source: string };
}

export interface MoonState {
  lon: number;
  lat: number;
  distance: number;
  ra: number;
  dec: number;
  sunLon: number;
  phaseAngle: number; // degrees, sun-moon-earth
  illuminated: number; // 0..1
  dir: THREE.Vector3; // toward the moon, topocentric (y up, x east, z south)
  up: THREE.Vector3; // the celestial north across its disc
  light: number; // against a full moon at the mean distance
  radius: number; // apparent radius, radians
}

const rev = (x: number) => ((x % 360) + 360) % 360;
const sind = (x: number) => Math.sin(x * DEG);
const cosd = (x: number) => Math.cos(x * DEG);

function kepler(m: number, e: number): number {
  let ecc = m + (e / DEG) * sind(m) * (1 + e * cosd(m));
  for (let i = 0; i < 20; i++) {
    const step = (ecc - (e / DEG) * sind(ecc) - m) / (1 - e * cosd(ecc));
    ecc -= step;
    if (Math.abs(step) < 1e-7) break;
  }
  return ecc;
}

/** Schlyter's day number: days since 2000 Jan 0.0 UT. */
export function dayNumber(year: number, dayOfYear: number, utHours: number): number {
  const jan1 = Date.UTC(year, 0, 1);
  const y2k = Date.UTC(1999, 11, 31);
  return (jan1 - y2k) / 86400000 + (dayOfYear - 1) + utHours / 24;
}

/** The year's own day for the project's 365-day count (core/moon.calendar_day). */
export function calendarDay(year: number, dayOfYear: number): number {
  const leap = year % 4 === 0 && (year % 100 !== 0 || year % 400 === 0);
  return leap && dayOfYear >= 60 ? dayOfYear + 1 : dayOfYear;
}

/** The moon at day number d (core/moon.moon_at). */
export function moonAt(d: number) {
  const ws = 282.9404 + 4.70935e-5 * d;
  const es = 0.016709 - 1.151e-9 * d;
  const ms = rev(356.047 + 0.9856002585 * d);
  const ecl = 23.4393 - 3.563e-7 * d;
  const ea = kepler(ms, es);
  const sunLon = rev(Math.atan2(Math.sqrt(1 - es * es) * sind(ea), cosd(ea) - es) / DEG + ws);

  const n = rev(125.1228 - 0.0529538083 * d);
  const i = 5.1454;
  const w = rev(318.0634 + 0.1643573223 * d);
  const a = 60.2666;
  const e = 0.0549;
  const m = rev(115.3654 + 13.0649929509 * d);
  const ecc = kepler(m, e);
  const xv = a * (cosd(ecc) - e);
  const yv = a * (Math.sqrt(1 - e * e) * sind(ecc));
  const v = Math.atan2(yv, xv) / DEG;
  let r = Math.hypot(xv, yv);
  const xh = r * (cosd(n) * cosd(v + w) - sind(n) * sind(v + w) * cosd(i));
  const yh = r * (sind(n) * cosd(v + w) + cosd(n) * sind(v + w) * cosd(i));
  const zh = r * (sind(v + w) * sind(i));
  let lon = Math.atan2(yh, xh) / DEG;
  let lat = Math.atan2(zh, Math.hypot(xh, yh)) / DEG;

  const ls = ms + ws;
  const lm = m + w + n;
  const dd = lm - ls;
  const f = lm - n;
  lon +=
    -1.274 * sind(m - 2 * dd) +
    0.658 * sind(2 * dd) -
    0.186 * sind(ms) -
    0.059 * sind(2 * m - 2 * dd) -
    0.057 * sind(m - 2 * dd + ms) +
    0.053 * sind(m + 2 * dd) +
    0.046 * sind(2 * dd - ms) +
    0.041 * sind(m - ms) -
    0.035 * sind(dd) -
    0.031 * sind(m + ms) -
    0.015 * sind(2 * f - 2 * dd) +
    0.011 * sind(m - 4 * dd);
  lat +=
    -0.173 * sind(f - 2 * dd) -
    0.055 * sind(m - f - 2 * dd) -
    0.046 * sind(m + f - 2 * dd) +
    0.033 * sind(f + 2 * dd) +
    0.017 * sind(2 * m + f);
  r += -0.58 * cosd(m - 2 * dd) - 0.46 * cosd(2 * dd);
  lon = rev(lon);

  const xg = r * cosd(lon) * cosd(lat);
  const yg = r * sind(lon) * cosd(lat);
  const zg = r * sind(lat);
  const ye = yg * cosd(ecl) - zg * sind(ecl);
  const ze = yg * sind(ecl) + zg * cosd(ecl);
  const ra = rev(Math.atan2(ye, xg) / DEG);
  const dec = Math.atan2(ze, Math.hypot(xg, ye)) / DEG;
  const elong = Math.acos(Math.min(1, Math.max(-1, cosd(sunLon - lon) * cosd(lat)))) / DEG;
  const fv = 180 - elong;
  return { lon, lat, distance: r, ra, dec, sunLon, phaseAngle: fv, illuminated: (1 + cosd(fv)) / 2 };
}

/** The stars' turning (core/stars.horizon_matrix) applied to an equatorial unit vector. */
export function toHorizon(day: number, hour: number, latitude: number, eq: THREE.Vector3): THREE.Vector3 {
  const lam = ((2 * Math.PI) / 365) * (day + 10) - Math.PI / 2;
  const eps = OBLIQUITY * DEG;
  const lst = Math.atan2(Math.cos(eps) * Math.sin(lam), Math.cos(lam)) + 15 * DEG * (hour - 12);
  const c = Math.cos(-lst);
  const s = Math.sin(-lst);
  const x = c * eq.x - s * eq.y;
  const y = s * eq.x + c * eq.y;
  const z = eq.z;
  const phi = latitude * DEG;
  // columns, z south (core/frame.py, pl-5xc): meridian (0, cos φ, sin φ), east (1, 0, 0),
  // pole (0, sin φ, −cos φ)
  return new THREE.Vector3(y, x * Math.cos(phi) + z * Math.sin(phi), x * Math.sin(phi) - z * Math.cos(phi));
}

/** The moon from a place at the project's day and solar hour (core/moon.py moon_direction). */
export function moonSeenFrom(place: Place, year: number, day: number, hour: number): MoonState {
  const mo = moonAt(dayNumber(year, calendarDay(year, day), hour - place.longitude / 15));
  const eq = (ra: number, de: number) => new THREE.Vector3(cosd(de) * cosd(ra), cosd(de) * sind(ra), sind(de));
  const v = toHorizon(day, hour, place.latitude, eq(mo.ra, mo.dec));
  let alt = Math.asin(Math.min(1, Math.max(-1, v.y)));
  alt -= Math.asin(1 / mo.distance) * Math.cos(alt); // parallax (Schlyter sec. 13)
  const h = Math.hypot(v.x, v.z) || 1;
  const dir = new THREE.Vector3((Math.cos(alt) * v.x) / h, Math.sin(alt), (Math.cos(alt) * v.z) / h);
  const pole = toHorizon(day, hour, place.latitude, new THREE.Vector3(0, 0, 1));
  const up = pole.addScaledVector(dir, -pole.dot(dir)).normalize();
  const fv = mo.phaseAngle;
  const mag = 5 * Math.log10(mo.distance / MEAN_DISTANCE) + 0.026 * fv + 4e-9 * fv ** 4;
  return {
    ...mo,
    dir,
    up,
    light: 10 ** (-0.4 * mag),
    radius: ((1873.7 * 60) / mo.distance / 3600 / 2) * DEG, // d = 1873.7" × 60 / r
  };
}

export interface Night {
  moonlight: number; // against the sun's
  sky: number[]; // the sky's radiance, which lights the shade, against the sun's light
  skySeen: number[]; // and as it's drawn
  eyes: number; // how much further the eyes open than by day
  stars: number; // how far they're out, 0 to 1
  faintest: number; // the faintest magnitude seen
}

/** The night for a moon and a sun (godot/moon.gd night): all as by day until the sun is down. */
export function night(mo: MoonState, sunDir: THREE.Vector3): Night {
  const { smoothstep, clamp } = THREE.MathUtils;
  const alt = Math.asin(clamp(mo.dir.y, -1, 1)) / DEG;
  const sunElev = Math.asin(clamp(sunDir.y, -1, 1)) / DEG;
  const dark = 1 - smoothstep(sunElev, -12, -2);
  const dusk = 1 - smoothstep(sunElev, -7, 3);
  const full = FULL_MOON_STRENGTH * mo.light * (1 - smoothstep(sunElev, -6, 0));
  const moonlit = full * smoothstep(alt, -6, 20);
  const starlit = STARLIGHT * dusk;
  return {
    moonlight: full * smoothstep(alt, 0, 8),
    sky: DAY_SKY.map((c, i) => c * (moonlit * SHADE + starlit) * COOL[i]),
    skySeen: DAY_SKY.map((c, i) => c * (moonlit + starlit) * SKY_SEEN[i]),
    eyes: NIGHT_EYES ** dusk,
    stars: dark,
    faintest: 6.5 - clamp(mo.light, 0, 1) * smoothstep(alt, 0, 20),
  };
}

export function phaseName(mo: MoonState): string {
  const waxing = rev(mo.lon - mo.sunLon) < 180;
  const lit = mo.illuminated;
  if (lit < 0.03) return 'new moon';
  if (lit > 0.97) return 'full moon';
  if (Math.abs(lit - 0.5) < 0.06) return waxing ? 'first quarter' : 'last quarter';
  if (lit < 0.5) return waxing ? 'waxing crescent' : 'waning crescent';
  return waxing ? 'waxing gibbous' : 'waning gibbous';
}

/** The disc in the sky and its light: update() each time the clock moves. */
export class Moon {
  readonly mesh: THREE.Mesh;
  readonly year: number;
  private readonly place: Place;
  state: MoonState | null = null;
  /** Its light's direction and strength on the courts (0 while the sun is up). */
  readonly toward = new THREE.Vector3(0, -1, 0);
  strength = 0;
  tonight: Night | null = null;
  /** Moonlight on the clouds (godot/moon.gd moon_sky_light). */
  onClouds = 0;
  private readonly toSun = uniform(new THREE.Vector3(0, 1, 0));
  private readonly glow = uniform(0);
  private readonly earthshine = uniform(0);

  constructor(asset: MoonAsset, tex: THREE.Texture, place: Place, year: number) {
    this.place = place;
    this.year = year;
    tex.colorSpace = THREE.NoColorSpace;
    tex.generateMipmaps = true;
    tex.minFilter = THREE.LinearMipmapLinearFilter;
    const albedo = texture(tex, uv()).r.div(asset.params.mean);
    // Lommel-Seeliger, x2 so a full moon's face is 1 (moon.gdshaderinc).
    const toEye = cameraPosition.sub(positionWorld).normalize();
    const mu0 = dot(normalWorld, this.toSun);
    const mu = max(dot(normalWorld, toEye), 1e-3);
    const lit = select(mu0.greaterThan(0), mu0.mul(2).div(mu0.add(mu)), float(0));
    // It writes depth, so the sky (drawn at the far plane) leaves it be; the transparent
    // cloud dome, nearer, still passes over it.
    const mat = new THREE.MeshBasicNodeMaterial({ fog: false });
    mat.colorNode = vec3(MOON_TINT.r, MOON_TINT.g, MOON_TINT.b)
      .mul(this.glow)
      .mul(albedo)
      .mul(lit.add(this.earthshine));
    // A unit sphere, its texture's middle (lunar longitude 0) on local +x, north on +y,
    // east (u rising) on −z: turned in update() so that faces the earth.
    this.mesh = new THREE.Mesh(new THREE.SphereGeometry(1, 64, 32), mat);
    this.mesh.frustumCulled = false;
  }

  static async load(asset: MoonAsset, place: Place, year: number): Promise<Moon> {
    const tex = await new THREE.TextureLoader().loadAsync(`${import.meta.env.BASE_URL}assets/${asset.path}`);
    return new Moon(asset, tex, place, year);
  }

  /** Place it for the hour: sunDir toward the project's sun, skyLum the sky's luminance. */
  update(day: number, hour: number, sunDir: THREE.Vector3, skyLum: number): void {
    const mo = moonSeenFrom(this.place, this.year, day, hour);
    this.state = mo;
    const dir = mo.dir;
    const alt = Math.asin(dir.y) / DEG;
    const sunElev = Math.asin(sunDir.y) / DEG;
    const tonight = night(mo, sunDir);
    this.tonight = tonight;
    const dusk = 1 - THREE.MathUtils.smoothstep(sunElev, -6, 20);
    // From the moon toward the sun: the ephemeris's phase angle, turned toward this sky's sun.
    const fv = mo.phaseAngle * DEG;
    const across = sunDir.clone().addScaledVector(dir, -sunDir.dot(dir));
    if (across.lengthSq() < 1e-12) across.copy(mo.up);
    across.normalize();
    this.toSun.value.copy(dir).multiplyScalar(-Math.cos(fv)).addScaledVector(across, Math.sin(fv));
    const above = THREE.MathUtils.smoothstep(alt, -0.5, 0.5);
    this.glow.value = (DAY_GLOW * skyLum + (NIGHT_GLOW * dusk * dusk) / tonight.eyes) * above;
    this.onClouds = (0.03 * mo.light * dusk * above) / tonight.eyes;
    this.earthshine.value = 0.012 * (1 - mo.illuminated) * dusk;
    // The sphere: −dir from it is the earth; the frame right-handed (x earth, y north,
    // z = x × y), so the face reads as it does from the earth (pl-5xc).
    const x = dir.clone().negate();
    const y = mo.up.clone();
    const z = new THREE.Vector3().crossVectors(x, y);
    this.mesh.quaternion.setFromRotationMatrix(new THREE.Matrix4().makeBasis(x, y, z));
    this.mesh.scale.setScalar(DISTANCE * Math.tan(mo.radius));
    this.mesh.visible = this.glow.value > 0;
    // Its light, once the sun is down: rising from the horizon as the sun's does.
    this.toward.copy(dir);
    this.strength = sunElev <= 0 ? tonight.moonlight : 0;
  }

  /** Keep it on the camera (each frame): it sits DISTANCE away along its direction. */
  follow(eye: THREE.Vector3): void {
    if (this.state) this.mesh.position.copy(eye).addScaledVector(this.state.dir, DISTANCE);
  }
}
