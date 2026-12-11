// What the web viewer's resonance.ts traces, for tests/test_resonance.py to hold to the core:
//   node tools/web_resonance.mjs '{"latitude": ..., "record": [...], "cases": [[day, hour, [x, y, z]], ...], "answers": [[record, day, hour], ...]}'
// (points in the renderers' frame, z south). Prints one line of JSON: {"traced": [...], "answers": [...]}.
import { readFileSync } from 'node:fs';
import { createRequire } from 'node:module';
import { join } from 'node:path';
import { pathToFileURL } from 'node:url';
import { inflateSync } from 'node:zlib';

const WEB = join(import.meta.dirname, '..', 'web');

/** The alpha of an 8-bit RGBA, non-interlaced PNG (as the core writes the glass pictures). */
function pngAlpha(path) {
  const b = readFileSync(path);
  const W = b.readUInt32BE(16);
  const H = b.readUInt32BE(20);
  if (b[24] !== 8 || b[25] !== 6 || b[28] !== 0) throw new Error(`${path}: not 8-bit RGBA, non-interlaced`);
  const idat = [];
  for (let at = 8; at < b.length; ) {
    const len = b.readUInt32BE(at);
    if (b.toString('latin1', at + 4, at + 8) === 'IDAT') idat.push(b.subarray(at + 8, at + 8 + len));
    at += len + 12;
  }
  const raw = inflateSync(Buffer.concat(idat));
  const row = W * 4;
  const out = new Uint8Array(W * H);
  let prev = new Uint8Array(row);
  for (let y = 0; y < H; y++) {
    const f = raw[y * (row + 1)];
    const cur = Uint8Array.from(raw.subarray(y * (row + 1) + 1, (y + 1) * (row + 1)));
    for (let i = 0; i < row; i++) {
      const a = i >= 4 ? cur[i - 4] : 0;
      const up = prev[i];
      const c = i >= 4 ? prev[i - 4] : 0;
      if (f === 1) cur[i] += a;
      else if (f === 2) cur[i] += up;
      else if (f === 3) cur[i] += (a + up) >> 1;
      else if (f === 4) {
        const p = a + up - c;
        const [pa, pb, pc] = [Math.abs(p - a), Math.abs(p - up), Math.abs(p - c)];
        cur[i] += pa <= pb && pa <= pc ? a : pb <= pc ? up : c;
      }
    }
    for (let x = 0; x < W; x++) out[y * W + x] = cur[x * 4 + 3];
    prev = cur;
  }
  return { W, H, alpha: out };
}

const { createServer } = await import(pathToFileURL(createRequire(join(WEB, 'package.json')).resolve('vite')).href);
const server = await createServer({ root: WEB, logLevel: 'error', server: { middlewareMode: true, hmr: false, ws: false }, appType: 'custom' });
try {
  const R = await server.ssrLoadModule('/src/resonance.ts');
  const { sunDirection } = await server.ssrLoadModule('/src/sun.ts');
  const THREE = await server.ssrLoadModule('three/webgpu');
  const cases = JSON.parse(process.argv[2]);
  // The built assets: the case's folder if it names one (a test's fresh build), else the viewer's.
  const ASSETS = cases.assets ?? join(WEB, 'public', 'assets');
  const manifest = JSON.parse(readFileSync(join(ASSETS, 'manifest.json'), 'utf8')).assets;
  const asset = (id) => manifest.find((a) => a.id === id && (a.world === 'persia' || a.world === 'shared'));
  const window = asset('hall-window');
  const [mask, frame, head] = [window.mask, window.path, window.head].map((p) => pngAlpha(join(ASSETS, p)));
  const hall = R.nicheHall(
    JSON.parse(readFileSync(join(ASSETS, asset('nasir-al-mulk').path), 'utf8')),
    window.params,
    { mask: mask.alpha, frame: frame.alpha, head: head.alpha, W: mask.W, H: mask.H },
    JSON.parse(readFileSync(join(ASSETS, asset('drafting-data').path), 'utf8')),
    cases.latitude,
  );
  const heads = new Set(hall.strips.map((_, i) => i));
  const said = cases.record[cases.record.length - 1];
  const traced = cases.cases.map(([day, hour, [x, y, z]]) => {
    const sun = sunDirection(hour, Math.trunc(day), cases.latitude, new THREE.Vector3());
    const t = R.throughGlass(hall, sun, new THREE.Vector3(x, y, z), heads);
    if (!t) return null;
    const star = R.starAt(hall, said, [t[1], t[2]]);
    return [t[0], t[1], t[2], star && star.centre, star && star.points];
  });
  const answers = cases.answers.map(([record, day, hour]) => R.nicheAnswers(hall, record, day, hour));
  console.log(JSON.stringify({ traced, answers }));
} finally {
  await server.close();
}
