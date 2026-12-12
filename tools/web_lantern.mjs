// Where the web viewer's lantern.ts says the ray from the flame leaves the lantern, for
// tests/test_lantern.py to hold to the core:
//   node tools/web_lantern.mjs '{"params": {...the drafting-lantern asset's params}, "points": [[x, y, z], ...]}'
// (points in the renderers' frame, z south). Prints one line of JSON: [[kind, u, v] | null, ...].
import { createRequire } from 'node:module';
import { join } from 'node:path';
import { pathToFileURL } from 'node:url';

const WEB = join(import.meta.dirname, '..', 'web');
const { createServer } = await import(pathToFileURL(createRequire(join(WEB, 'package.json')).resolve('vite')).href);
const server = await createServer({ root: WEB, logLevel: 'error', server: { middlewareMode: true, hmr: false, ws: false }, appType: 'custom' });
try {
  const { glassAt } = await server.ssrLoadModule('/src/lantern.ts');
  const { params, points } = JSON.parse(process.argv[2]);
  console.log(JSON.stringify(points.map((p) => glassAt(params, p))));
} finally {
  await server.close();
}
