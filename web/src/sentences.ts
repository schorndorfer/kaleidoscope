// The Glass Hall's windows as sentences (docs/making-the-glass.md, pl-0z9.3), as the core's
// persia/sentences.py writes them: "east-3:6.6.6:30:Kashan" is the 3rd east window from the
// north ("east" alone: all of them), the tiling, the contact angle and the palette. A visit's
// record is the list that rebuilds the hall from its built glass, oldest first, kept in the
// browser between visits. tests/test_sentences.py holds this to the core's.

const ALL = 'east';

export interface Said {
  window: number | null; // from 0 at the northernmost; null: all the east windows
  tiling: string;
  angle: number;
  palette: string;
}

export function sentence({ window, tiling, angle, palette }: Said): string {
  const where = window === null ? ALL : `${ALL}-${window + 1}`;
  return `${where}:${tiling}:${Math.round(angle * 100) / 100}:${palette}`;
}

/** What a sentence says, or null if it isn't one. */
export function parseSentence(s: string): Said | null {
  const parts = s.split(':');
  if (parts.length !== 4 || parts.some((p) => !p)) return null;
  const [where, tiling, angleText, palette] = parts;
  const angle = Number(angleText);
  if (!Number.isFinite(angle)) return null;
  if (where === ALL) return { window: null, tiling, angle, palette };
  const n = where.startsWith(`${ALL}-`) ? where.slice(ALL.length + 1) : '';
  if (!/^\d+$/.test(n) || Number(n) < 1) return null;
  return { window: Number(n) - 1, tiling, angle, palette };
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
