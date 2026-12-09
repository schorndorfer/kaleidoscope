// Where the web viewer puts the sun and the moon, for tests/test_renderer_skies.py:
//   node tools/web_sky.mjs '[{"year": 1876, "day": 172, "hour": 9, "place": {...}}, ...]'
// Runs the viewer's own sun.ts and moon.ts (through Vite, which reads the TypeScript) and
// prints a JSON list of {sun, moon}, unit vectors in the renderers' axes.
import { createRequire } from 'node:module';
import { join } from 'node:path';
import { pathToFileURL } from 'node:url';

const WEB = join(import.meta.dirname, '..', 'web');
const { createServer } = await import(pathToFileURL(createRequire(join(WEB, 'package.json')).resolve('vite')).href);
const server = await createServer({ root: WEB, logLevel: 'error', server: { middlewareMode: true, hmr: false, ws: false }, appType: 'custom' });
try {
  const { sunDirection } = await server.ssrLoadModule('/src/sun.ts');
  const { moonSeenFrom } = await server.ssrLoadModule('/src/moon.ts');
  const out = JSON.parse(process.argv[2]).map(({ year, day, hour, place }) => ({
    sun: sunDirection(hour, day, place.latitude).toArray(),
    moon: moonSeenFrom(place, year, day, hour).dir.toArray(),
  }));
  console.log(JSON.stringify(out));
} finally {
  await server.close();
}
