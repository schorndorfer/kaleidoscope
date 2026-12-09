// Where the sun is in the sky for a given place, date and time.
// World axes: y up, x east, z south (north = −z): right-handed (core/frame.py, pl-5xc).
import { Vector3 } from 'three/webgpu';

export const SHIRAZ_LATITUDE = 29.6;

const DEG = Math.PI / 180;

/**
 * Unit vector pointing toward the sun.
 * `solarHour` is local solar time (12 = sun due south); `dayOfYear` is 1–365.
 * Uses the usual low-precision formulas (declination from a cosine fit), which are
 * accurate to well under a degree: plenty for lighting.
 */
export function sunDirection(
  solarHour: number,
  dayOfYear: number,
  latitude = SHIRAZ_LATITUDE,
  out = new Vector3(),
): Vector3 {
  const decl = -23.44 * DEG * Math.cos(((2 * Math.PI) / 365) * (dayOfYear + 10));
  const hourAngle = 15 * DEG * (solarHour - 12);
  const lat = latitude * DEG;
  const sinElev =
    Math.sin(lat) * Math.sin(decl) + Math.cos(lat) * Math.cos(decl) * Math.cos(hourAngle);
  const elev = Math.asin(sinElev);
  // Azimuth measured from north, clockwise through east.
  const az =
    Math.PI +
    Math.atan2(
      Math.sin(hourAngle),
      Math.cos(hourAngle) * Math.sin(lat) - Math.tan(decl) * Math.cos(lat),
    );
  return out.set(Math.cos(elev) * Math.sin(az), sinElev, -Math.cos(elev) * Math.cos(az));
}

/** Day of year (1–365) → "21 Dec". */
export function formatDay(dayOfYear: number): string {
  const d = new Date(Date.UTC(2026, 0, dayOfYear));
  return d.toLocaleDateString('en-GB', { day: 'numeric', month: 'short', timeZone: 'UTC' });
}

/** 8.5 → "8:30". */
export function formatHour(hour: number): string {
  const h = Math.floor(hour) % 24;
  const m = Math.floor((hour - Math.floor(hour)) * 60);
  return `${h}:${String(m).padStart(2, '0')}`;
}
