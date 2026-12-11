// How brightly a space's lamps burn (pl-co2): a level of their own each night, drawn from its date
// so the same night always looks the same, which the player may turn down (-) or up (=). As
// core/lamplight.py, exactly: tests/test_night.py checks they agree.

export const LOW = 0.7;
export const HIGH = 1.2;
export const BRIGHTEST = 2.0;
export const STEP = 0.1;

/** A 32-bit integer hash (lowbias32, C. Wellons): neighbouring nights land far apart. */
function hash(n: number): number {
  let x = n >>> 0;
  x = (x ^ (x >>> 16)) >>> 0;
  x = Math.imul(x, 0x7feb352d) >>> 0;
  x = (x ^ (x >>> 15)) >>> 0;
  x = Math.imul(x, 0x846ca68b) >>> 0;
  return (x ^ (x >>> 16)) >>> 0;
}

/** The night a moment belongs to, named by its evening's day: it runs from noon to noon. */
export function nightOf(day: number, hour: number): number {
  return Math.floor(day) - (hour < 12 ? 1 : 0);
}

/** How brightly the lamps burn of themselves on this night, between LOW and HIGH. */
export function nightLevel(night: number): number {
  return LOW + ((HIGH - LOW) * hash(night)) / 2 ** 32;
}

/** The level after one press down (way -1) or up (+1), from out to BRIGHTEST. */
export function turned(level: number, way: number): number {
  return Math.min(Math.max(Math.round((level + way * STEP) * 1e6) / 1e6, 0), BRIGHTEST);
}
