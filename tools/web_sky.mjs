// Where the web viewer puts the sun and the moon, for tests/test_renderer_skies.py:
//   node tools/web_sky.mjs '[{"year": 1876, "day": 172, "hour": 9, "place": {...}}, ...]'
// Runs the viewer's own sun.ts and moon.ts (through Vite, which reads the TypeScript) and
// prints a JSON list of {sun, moon, night}: unit vectors in the renderers' axes, and what the
// night is made of (moon.ts night) and how brightly its lamps burn (lamplight.ts), for
// tests/test_night.py.
import { createRequire } from 'node:module';
import { join } from 'node:path';
import { pathToFileURL } from 'node:url';

const WEB = join(import.meta.dirname, '..', 'web');
const { createServer } = await import(pathToFileURL(createRequire(join(WEB, 'package.json')).resolve('vite')).href);
const server = await createServer({ root: WEB, logLevel: 'error', server: { middlewareMode: true, hmr: false, ws: false }, appType: 'custom' });
try {
  const { sunDirection } = await server.ssrLoadModule('/src/sun.ts');
  const { moonSeenFrom, night } = await server.ssrLoadModule('/src/moon.ts');
  const { nightLevel, nightOf } = await server.ssrLoadModule('/src/lamplight.ts');
  const out = JSON.parse(process.argv[2]).map(({ year, day, hour, place }) => {
    const sun = sunDirection(hour, day, place.latitude);
    const moon = moonSeenFrom(place, year, day, hour);
    return { sun: sun.toArray(), moon: moon.dir.toArray(), night: night(moon, sun), lamps: nightLevel(nightOf(day, hour)) };
  });
  console.log(JSON.stringify(out));
} finally {
  await server.close();
}
