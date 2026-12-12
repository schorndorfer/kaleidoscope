// The Glass Hall's windows as sentences (docs/making-the-glass.md, pl-0z9.3), as the core's
// persia/sentences.py writes them: "east-3:6.6.6:30:Kashan" is the 3rd east window from the
// north ("east" alone: all of them), the tiling, the contact angle and the palette; and a fifth
// part when it isn't 1, the stars' size relative to the glass's own (pl-0z9.4). A visit's
// record is the list that rebuilds the hall from its built glass, oldest first, kept in the
// browser between visits. tests/test_sentences.py holds this to the core's.

const ALL = 'east';

export interface Said {
  window: number | null; // from 0 at the northernmost; null: all the east windows
  tiling: string;
  angle: number;
  palette: string;
  scale: number; // 1 when the sentence doesn't say
}

const two = (x: number) => Math.round(x * 100) / 100;

export function sentence({ window, tiling, angle, palette, scale }: Said): string {
  const where = window === null ? ALL : `${ALL}-${window + 1}`;
  const said = `${where}:${tiling}:${two(angle)}:${palette}`;
  return two(scale) === 1 ? said : `${said}:${two(scale)}`;
}

/** What a sentence says, or null if it isn't one. */
export function parseSentence(s: string): Said | null {
  const parts = s.split(':');
  if ((parts.length !== 4 && parts.length !== 5) || parts.some((p) => !p)) return null;
  const [where, tiling, angleText, palette] = parts;
  const angle = Number(angleText);
  const scale = parts.length === 5 ? Number(parts[4]) : 1;
  if (!Number.isFinite(angle) || !(Number.isFinite(scale) && scale > 0)) return null;
  if (where === ALL) return { window: null, tiling, angle, palette, scale };
  const n = where.startsWith(`${ALL}-`) ? where.slice(ALL.length + 1) : '';
  if (!/^\d+$/.test(n) || Number(n) < 1) return null;
  return { window: Number(n) - 1, tiling, angle, palette, scale };
}

/** The record once `said` is set: it replaces what was said of its window before; said of all
 * the windows, everything. */
export function kept(record: string[], said: string): string[] {
  const window = parseSentence(said)?.window;
  if (window === null || window === undefined) return [said];
  return [...record.filter((s) => parseSentence(s)?.window !== window), said];
}

/** The record kept under `key`: only what still reads as sentences (an older build's may not). */
export function loadRecord(storage: Storage, key: string): string[] {
  try {
    const list: unknown = JSON.parse(storage.getItem(key) ?? '[]');
    return Array.isArray(list) ? list.filter((s): s is string => typeof s === 'string' && parseSentence(s) !== null) : [];
  } catch {
    return [];
  }
}

export function saveRecord(storage: Storage, key: string, record: string[]): void {
  try {
    storage.setItem(key, JSON.stringify(record));
  } catch (e) {
    console.error('the windows you set could not be kept', e); // a private window, or full
  }
}

/** A drawn design as the drafting table's lamp shows it (pl-0z9.10): tiling:angle:palette:scale. */
export function drawnName(d: { tiling: string; angle: number; palette: string; scale?: number }): string {
  return `${d.tiling}:${d.angle}:${d.palette}:${d.scale ?? 1}`;
}

/** The design last drawn at the table, kept under `key`: null if there is none, or it names a
 * tiling or palette not in `known`, or its numbers are out of the controls' range. */
export function loadDrawn(
  storage: Storage,
  key: string,
  known: { tilings: string[]; palettes: string[] },
): { tiling: string; angle: number; palette: string; construction: boolean; scale: number } | null {
  try {
    const d = JSON.parse(storage.getItem(key) ?? 'null') as Record<string, unknown> | null;
    if (!d || typeof d !== 'object') return null;
    const { tiling, angle, palette } = d;
    const scale = d.scale ?? 1;
    if (typeof tiling !== 'string' || !known.tilings.includes(tiling)) return null;
    if (typeof palette !== 'string' || !known.palettes.includes(palette)) return null;
    if (typeof angle !== 'number' || !(angle >= 1 && angle <= 89)) return null;
    if (typeof scale !== 'number' || !(scale >= 0.3 && scale <= 1)) return null;
    return { tiling, angle, palette, construction: true, scale };
  } catch {
    return null;
  }
}

export function saveDrawn(storage: Storage, key: string, d: { tiling: string; angle: number; palette: string; scale?: number }): void {
  try {
    storage.setItem(key, JSON.stringify({ tiling: d.tiling, angle: d.angle, palette: d.palette, scale: d.scale ?? 1 }));
  } catch (e) {
    console.error('the design you drew could not be kept', e);
  }
}

/** What the hall has answered, kept under `key` (pl-0z9.4): resonance ids, "niche" the first. */
export function loadFound(storage: Storage, key: string): string[] {
  try {
    const list: unknown = JSON.parse(storage.getItem(key) ?? '[]');
    return Array.isArray(list) ? list.filter((s): s is string => typeof s === 'string') : [];
  } catch {
    return [];
  }
}

export function saveFound(storage: Storage, key: string, found: string[]): void {
  try {
    storage.setItem(key, JSON.stringify(found));
  } catch (e) {
    console.error('what was found could not be kept', e);
  }
}
