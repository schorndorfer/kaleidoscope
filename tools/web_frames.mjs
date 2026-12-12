// Frames of the web viewer from headless Chrome, for tools/frames.py (pl-8xw.1):
//   node tools/web_frames.mjs <out folder> <name>=<query string> ...
// WIDTH and HEIGHT set its size. PUBLIC=<folder> serves the assets/ in that folder, in place of web/public.
// SECONDS (default 2) is how long the page's clock runs before the picture; AT=<seconds>:<script>
// runs the script in the page when its clock reaches that time; EVERY=<seconds> takes a picture
// at each such interval instead (web-<name>-<k>.png), for a recording. Each page's line gives
// the picture, the renderer's backend and #scene's data attributes as JSON.
// It starts the dev server and Chrome itself, and needs only Node (its own WebSocket speaks
// Chrome's DevTools protocol). The page's clock is replaced, so the water, leaves and birds
// are always at the same moment: time stands still until everything has loaded, runs for two
// seconds of 60 steps each, then stops for the picture.
import { spawn } from 'node:child_process';
import { mkdtempSync, writeFileSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { join } from 'node:path';

const CHROME = '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome';
const WEB = join(import.meta.dirname, '..', 'web');
const PORT = 5199;
const DEBUG_PORT = 9333;
const [out, ...pages] = process.argv.slice(2);
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));

async function until(what, test, seconds) {
  for (const end = Date.now() + seconds * 1000; Date.now() < end; await sleep(200)) {
    const value = await test().catch(() => null);
    if (value) return value;
  }
  throw new Error(`timed out waiting for ${what}`);
}

const SECONDS = Number(process.env.SECONDS ?? 2);
const EVERY = Number(process.env.EVERY ?? 0);
const [atSeconds, ...atScript] = (process.env.AT ?? '').split(':');

// Runs in the page before its own scripts.
const CLOCK = `(() => {
  const real = window.requestAnimationFrame.bind(window);
  const c = (window.__frames = { run: false, step: 0, after: 0, until: ${Math.round(SECONDS * 60)} });
  const at = ${atScript.length ? Math.round(Number(atSeconds) * 60) : -1};
  let last = -1;
  performance.now = () => 1000 + (c.step * 1000) / 60;
  window.requestAnimationFrame = (f) => real((t) => {
    if (t !== last && c.run) c.step < c.until ? c.step++ : c.after++;
    if (t !== last && c.step === at && !c.done) {
      c.done = true;
      (0, eval)(${JSON.stringify(atScript.join(':'))});
    }
    last = t;
    f(performance.now());
  });
  let seed = 1; // a fixed sequence in place of Math.random (mulberry32)
  Math.random = () => {
    let t = (seed += 0x6d2b79f5);
    t = Math.imul(t ^ (t >>> 15), t | 1);
    t ^= t + Math.imul(t ^ (t >>> 7), t | 61);
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  };
  addEventListener('DOMContentLoaded', () => {
    const style = document.createElement('style');
    style.textContent = 'body * { visibility: hidden !important } #scene, #couplet, #couplet * { visibility: visible !important }';
    document.head.append(style);
  });
})()`;

const children = [];
let server;
let errors = []; // what the page itself reported
async function main() {
  const { createServer } = await import(join(WEB, 'node_modules/vite/dist/node/index.js'));
  const publicDir = process.env.PUBLIC ?? join(WEB, 'public');
  server = await createServer({ root: WEB, publicDir, server: { port: PORT, strictPort: true }, logLevel: 'error' });
  await server.listen();
  const profile = mkdtempSync(join(tmpdir(), 'frames-chrome-'));
  children.push(
    spawn(
      CHROME,
      ['--headless=new', `--remote-debugging-port=${DEBUG_PORT}`, `--user-data-dir=${profile}`,
        '--no-first-run', '--window-size=714,888', '--force-device-scale-factor=1', 'about:blank'],
      { stdio: 'ignore', detached: true },
    ),
  );
  await until('the dev server', async () => (await fetch(`http://localhost:${PORT}/`)).ok, 30);
  const tab = await until(
    'Chrome',
    async () => (await (await fetch(`http://127.0.0.1:${DEBUG_PORT}/json`)).json()).find((t) => t.type === 'page'),
    30,
  );
  const socket = new WebSocket(tab.webSocketDebuggerUrl);
  await new Promise((resolve, reject) => Object.assign(socket, { onopen: resolve, onerror: reject }));
  let id = 0;
  const waiting = new Map();
  const loading = new Set();
  let quietSince = Date.now();
  socket.onmessage = ({ data }) => {
    const m = JSON.parse(data);
    if (m.id) {
      const { resolve, reject } = waiting.get(m.id);
      waiting.delete(m.id);
      m.error ? reject(new Error(m.error.message)) : resolve(m.result);
    } else if (m.method === 'Network.requestWillBeSent') loading.add(m.params.requestId);
    else if (m.method === 'Network.loadingFinished' || m.method === 'Network.loadingFailed') {
      loading.delete(m.params.requestId);
      quietSince = Date.now();
    } else if (m.method === 'Runtime.exceptionThrown') errors.push(m.params.exceptionDetails.exception?.description ?? m.params.exceptionDetails.text);
    else if (m.method === 'Runtime.consoleAPICalled' && m.params.type === 'error') errors.push(m.params.args.map((a) => a.value ?? a.description).join(' '));
  };
  const send = (method, params = {}) =>
    new Promise((resolve, reject) => {
      waiting.set(++id, { resolve, reject });
      socket.send(JSON.stringify({ id, method, params }));
    });
  const evaluate = async (expression) => (await send('Runtime.evaluate', { expression, returnByValue: true })).result.value;

  for (const domain of ['Page', 'Network', 'Runtime']) await send(`${domain}.enable`);
  await send('Emulation.setDeviceMetricsOverride', { width: Number(process.env.WIDTH ?? 714), height: Number(process.env.HEIGHT ?? 888), deviceScaleFactor: 1, mobile: false });
  await send('Page.addScriptToEvaluateOnNewDocument', { source: CLOCK });
  for (const page of pages) {
    const name = page.slice(0, page.indexOf('='));
    errors = [];
    loading.clear();
    await send('Page.navigate', { url: `http://localhost:${PORT}/?${page.slice(name.length + 1)}` });
    await until(`${name} to load`, () => evaluate(`document.readyState === 'complete' && !document.querySelector('#loading')`), 120);
    // The far meshes stream in after the loading screen lifts.
    await until(`${name} to finish streaming`, async () => Date.now() - quietSince > 3000 && [...loading].length <= 1, 120);
    const shots = EVERY > 0 ? Math.max(1, Math.round(SECONDS / EVERY)) : 1;
    for (let k = 1; k <= shots; k++) {
      // Run the clock to the next picture's step, and hold it there while it's taken.
      const step = EVERY > 0 ? Math.round(k * EVERY * 60) : Math.round(SECONDS * 60);
      await evaluate(`Object.assign(window.__frames, { until: ${step}, after: 0, run: true })`);
      await until(`${name} to run`, () => evaluate(`window.__frames.after > ${EVERY > 0 ? 5 : 30}`), 300);
      if (errors.length) throw new Error(`${name}: the page reported errors:`);
      const { data } = await send('Page.captureScreenshot', { format: 'png' });
      const file = join(out, EVERY > 0 ? `web-${name}-${String(k).padStart(2, '0')}.png` : `web-${name}.png`);
      writeFileSync(file, Buffer.from(data, 'base64'));
      const scene = await evaluate(`JSON.stringify({ ...document.querySelector('#scene').dataset })`);
      console.log(file, await evaluate(`document.querySelector('#scene').dataset.backend`), scene);
    }
  }
  socket.close();
}

let failed = null;
await main().catch((e) => (failed = e));
for (const child of children) {
  try {
    process.kill(-child.pid); // its whole group: Chrome's helpers
  } catch {}
}
await server?.close();
if (failed) console.error([failed.message ?? failed, ...errors].join('\n'));
process.exit(failed ? 1 : 0);
