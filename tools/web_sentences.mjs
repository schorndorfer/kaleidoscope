// What the web viewer's sentences.ts makes of tests/test_sentences.py's cases, as JSON:
//   node tools/web_sentences.mjs '{"write": [...], "read": [...], "keep": [...]}'
import { createRequire } from 'node:module';
import { join } from 'node:path';
import { pathToFileURL } from 'node:url';

const WEB = join(import.meta.dirname, '..', 'web');
const { createServer } = await import(pathToFileURL(createRequire(join(WEB, 'package.json')).resolve('vite')).href);
const server = await createServer({ root: WEB, logLevel: 'error', server: { middlewareMode: true, hmr: false, ws: false }, appType: 'custom' });
try {
  const { sentence, parseSentence, kept } = await server.ssrLoadModule('/src/sentences.ts');
  const cases = JSON.parse(process.argv[2]);
  const read = (s) => {
    const r = parseSentence(s);
    return r && [r.window, r.tiling, r.angle, r.palette, r.scale];
  };
  let record = [];
  const keep = cases.keep.map((s) => (record = kept(record, s)));
  const write = cases.write.map(([window, tiling, angle, palette, scale = 1]) => sentence({ window, tiling, angle, palette, scale }));
  console.log(JSON.stringify({ write, read: cases.read.map(read), keep }));
} finally {
  await server.close();
}
