// Where the web viewer's lantern.ts says the ray from the flame leaves the lantern, for
// tests/test_lantern.py to hold to the core:
//   node tools/web_lantern.mjs '{"params": {...the drafting-lantern asset's params}, "points": [[x, y, z], ...]}'
// (points in the renderers' frame, z south). Prints one line of JSON: [[kind, u, v] | null, ...].
// With --texture: how a texture made into the glass is read (glassTexture's flipY, wrap, colour space).
import { createRequire } from 'node:module';
import { join } from 'node:path';
import { pathToFileURL } from 'node:url';

const WEB = join(import.meta.dirname, '..', 'web');
const { createServer } = await import(pathToFileURL(createRequire(join(WEB, 'package.json')).resolve('vite')).href);
const server = await createServer({ root: WEB, logLevel: 'error', server: { middlewareMode: true, hmr: false, ws: false }, appType: 'custom' });
try {
  const lantern = await server.ssrLoadModule('/src/lantern.ts');
  if (process.argv[2] === '--texture') {
    // How the glass is read: { flipY, wrapS, colorSpace } of a texture made into the glass.
    const THREE = await server.ssrLoadModule('three');
    const t = lantern.glassTexture(new THREE.Texture());
    console.log(JSON.stringify({ flipY: t.flipY, wrapS: t.wrapS === THREE.RepeatWrapping ? 'repeat' : t.wrapS, colorSpace: t.colorSpace }));
  } else {
    const { params, points } = JSON.parse(process.argv[2]);
    console.log(JSON.stringify(points.map((p) => lantern.glassAt(params, p))));
  }
} finally {
  await server.close();
}
