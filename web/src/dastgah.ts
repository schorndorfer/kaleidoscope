// The dastgāh explainer (pl-aul.4): hear a mode and see its intervals as geometry.
//
// The modes and the instruments' settings come from the core (build-assets' "dastgah-modes",
// from persia/dastgah.py), so the page shows and plays exactly what the core defines. The
// octave is a circle, 0 cents at the top; a mode's notes are points round it, joined into
// the mode's shape; the steps between them are arcs, neutral ones (neither a whole tone
// nor a semitone) in their own colour. Notes are synthesized here (strings.ts, as the core's
// core/music.py), on a click or a key: audio starts only from a gesture.
import { play, type Voice } from './strings';

interface ModesJSON {
  notation: string;
  koron_cents: number;
  status: string;
  modes: Record<string, { cents: number[]; tonic: string; tonic_hz: number }>;
  instruments: Record<string, Voice>;
}

const R = 190; // the octave circle's radius in the SVG's units
const NOTE_SECONDS = 1.8;
const STEP_SECONDS = 0.42; // between notes when the scale plays
const SVG = 'http://www.w3.org/2000/svg';
const CHROMATIC = ['C', 'C♯', 'D', 'E♭', 'E', 'F', 'F♯', 'G', 'A♭', 'A', 'B♭', 'B'];
const NAMES: Record<string, string> = { shur: 'Shur', homayoun: 'Homāyun', chahargah: 'Chahārgāh', mahur: 'Māhur', nava: 'Navā' };

const wheel = document.querySelector<SVGSVGElement>('#wheel')!;
const modesEl = document.querySelector<HTMLElement>('#modes')!;
const instrumentsEl = document.querySelector<HTMLElement>('#instruments')!;
const stepsEl = document.querySelector<HTMLUListElement>('#steps')!;
const status = document.querySelector<HTMLElement>('#status')!;
const scaleButton = document.querySelector<HTMLButtonElement>('#scale')!;

const manifest = (await (await fetch(`${import.meta.env.BASE_URL}assets/manifest.json`)).json()) as { assets: Array<{ id: string; path: string }> };
const asset = manifest.assets.find((a) => a.id === 'dastgah-modes');
if (!asset) throw new Error('no dastgah-modes asset: run build-assets');
const data = (await (await fetch(`${import.meta.env.BASE_URL}assets/${asset.path}`)).json()) as ModesJSON;

let mode = 'shur';
let instrument = Object.keys(data.instruments)[0];

/** A point on the circle `cents` round from the top, `r` from the centre. */
function at(cents: number, r: number): [number, number] {
  const a = (cents / 1200) * 2 * Math.PI;
  return [r * Math.sin(a), -r * Math.cos(a)];
}

function el<K extends keyof SVGElementTagNameMap>(tag: K, attrs: Record<string, string | number>, parent: Element = wheel): SVGElementTagNameMap[K] {
  const e = document.createElementNS(SVG, tag);
  for (const [k, v] of Object.entries(attrs)) e.setAttribute(k, String(v));
  parent.appendChild(e);
  return e;
}

/** A note's name above `tonic` in Vaziri's notation: a koron for a degree a quarter tone low. */
function noteName(tonic: string, cents: number): string {
  const base = CHROMATIC.indexOf(tonic);
  const semis = Math.round(cents / 100);
  const off = cents - semis * 100;
  if (Math.abs(off) < 1) return CHROMATIC[(base + semis) % 12];
  const up = Math.ceil(cents / 100);
  return `${CHROMATIC[(base + up) % 12]}-koron`;
}

function isNeutral(step: number): boolean {
  return Math.abs(step / 100 - Math.round(step / 100)) > 0.01;
}

function draw(): void {
  const m = data.modes[mode];
  while (wheel.lastChild && wheel.lastChild.nodeName !== 'title') wheel.removeChild(wheel.lastChild);
  el('circle', { r: R, fill: 'none', stroke: 'rgba(255,255,255,0.25)' });
  // Ticks: every quarter tone (the koron's grid), longer for each semitone, named from the tonic.
  for (let q = 0; q < 24; q++) {
    const semitone = q % 2 === 0;
    const [x0, y0] = at(q * 50, R);
    const [x1, y1] = at(q * 50, R + (semitone ? 12 : 6));
    el('line', { x1: x0, y1: y0, x2: x1, y2: y1, stroke: semitone ? 'rgba(255,255,255,0.45)' : 'rgba(255,255,255,0.2)' });
    if (semitone) {
      const [tx, ty] = at(q * 50, R + 28);
      const t = el('text', { x: tx, y: ty + 4, 'text-anchor': 'middle', fill: '#b7b0a2', 'font-size': 12 });
      t.textContent = CHROMATIC[(CHROMATIC.indexOf(m.tonic) + q / 2) % 12];
    }
  }
  const cents = [...m.cents, 1200];
  // The mode's shape: its notes joined in order round the circle.
  el('polygon', {
    points: m.cents.map((c) => at(c, R).join(',')).join(' '),
    fill: 'rgba(233,162,59,0.08)',
    stroke: 'rgba(233,162,59,0.5)',
  });
  // The steps: arcs just inside the circle, neutral ones in their colour, each labelled.
  stepsEl.replaceChildren();
  for (let i = 0; i < m.cents.length; i++) {
    const a = cents[i];
    const b = cents[i + 1];
    const step = b - a;
    const neutral = isNeutral(step);
    const r = R - 16;
    const [x0, y0] = at(a, r);
    const [x1, y1] = at(b, r);
    el('path', {
      d: `M ${x0} ${y0} A ${r} ${r} 0 0 1 ${x1} ${y1}`,
      fill: 'none',
      stroke: neutral ? '#2fb5c9' : 'rgba(216,207,191,0.55)',
      'stroke-width': neutral ? 5 : 3,
      'stroke-linecap': 'round',
    });
    const [lx, ly] = at((a + b) / 2, r - 22);
    const label = el('text', { x: lx, y: ly + 4, 'text-anchor': 'middle', fill: neutral ? '#2fb5c9' : '#d8cfbf', 'font-size': 12 });
    label.textContent = String(Math.round(step));
    const li = document.createElement('li');
    if (neutral) li.className = 'neutral';
    const from = document.createElement('span');
    from.textContent = `${noteName(m.tonic, a)} → ${noteName(m.tonic, b % 1200)}`;
    const size = document.createElement('span');
    size.textContent = `${Math.round(step)}${neutral ? ' · neutral' : ''}`;
    li.append(from, size);
    stepsEl.appendChild(li);
  }
  // The notes: points to click, each named, the tonic larger.
  m.cents.forEach((c, i) => {
    const g = el('g', { class: 'dot', tabindex: 0, role: 'button', 'aria-label': `Play ${noteName(m.tonic, c)}`, 'data-degree': i });
    const [x, y] = at(c, R);
    el('circle', { cx: x, cy: y, r: i === 0 ? 11 : 8, fill: '#e9a23b', stroke: '#05080f', 'stroke-width': 2 }, g);
    const [tx, ty] = at(c, R - 52);
    const t = el('text', { x: tx, y: ty + 4, 'text-anchor': 'middle', fill: '#efe9dc', 'font-size': 13 }, g);
    t.textContent = noteName(m.tonic, c);
    g.addEventListener('click', () => sound(i));
    g.addEventListener('keydown', (e) => {
      if ((e as KeyboardEvent).key === 'Enter' || (e as KeyboardEvent).key === ' ') sound(i);
    });
  });
  const name = el('text', { x: 0, y: 6, 'text-anchor': 'middle', fill: '#efe9dc', 'font-size': 22 });
  name.textContent = NAMES[mode] ?? mode;
  const sub = el('text', { x: 0, y: 28, 'text-anchor': 'middle', fill: '#b7b0a2', 'font-size': 12 });
  sub.textContent = `on ${m.tonic}`;
}

// Audio: one context, made on the first gesture; each note synthesized once and kept.
let ctx: AudioContext | null = null;
const buffers = new Map<string, AudioBuffer>();
function note(freq: number, seed: number): AudioBuffer {
  const key = `${instrument}:${freq.toFixed(3)}`;
  let b = buffers.get(key);
  if (!b) {
    const samples = play(data.instruments[instrument], freq, NOTE_SECONDS, ctx!.sampleRate, seed);
    b = ctx!.createBuffer(1, samples.length, ctx!.sampleRate);
    b.copyToChannel(samples as Float32Array<ArrayBuffer>, 0);
    buffers.set(key, b);
  }
  return b;
}

/** Sound degree `degree` of the mode (past its last, the octave), `delay` seconds from now. */
function sound(degree: number, delay = 0): void {
  ctx ??= new AudioContext();
  const m = data.modes[mode];
  const octave = Math.floor(degree / m.cents.length);
  const c = m.cents[degree % m.cents.length] + 1200 * octave;
  const src = new AudioBufferSourceNode(ctx, { buffer: note(m.tonic_hz * 2 ** (c / 1200), degree) });
  src.connect(new GainNode(ctx, { gain: 0.5 })).connect(ctx.destination);
  src.start(ctx.currentTime + delay);
  const dot = wheel.querySelector(`.dot[data-degree="${degree % m.cents.length}"]`);
  window.setTimeout(() => {
    dot?.classList.add('ringing');
    window.setTimeout(() => dot?.classList.remove('ringing'), 250);
  }, delay * 1000);
}

function choices(parent: HTMLElement, items: string[], current: () => string, pick: (v: string) => void, label: (v: string) => string): void {
  parent.replaceChildren(
    ...items.map((v) => {
      const b = document.createElement('button');
      b.textContent = label(v);
      b.setAttribute('aria-pressed', String(v === current()));
      b.addEventListener('click', () => {
        pick(v);
        parent.querySelectorAll('button').forEach((x, i) => x.setAttribute('aria-pressed', String(items[i] === current())));
      });
      return b;
    }),
  );
}

choices(modesEl, Object.keys(data.modes), () => mode, (v) => ((mode = v), draw()), (v) => NAMES[v] ?? v);
choices(instrumentsEl, Object.keys(data.instruments), () => instrument, (v) => (instrument = v), (v) => (v === 'setar' ? 'setār' : v));
scaleButton.addEventListener('click', () => {
  const n = data.modes[mode].cents.length;
  const up = Array.from({ length: n + 1 }, (_, i) => i);
  [...up, ...up.slice(0, -1).reverse()].forEach((d, i) => sound(d, i * STEP_SECONDS));
});
addEventListener('keydown', (e) => {
  const k = Number(e.key);
  if (k >= 1 && k <= 8 && !e.repeat) sound(k - 1);
});
draw();
status.textContent = `${data.notation}. These scales are ${data.status}. A mode is far more than its scale: its melodic models (gushehs), focal note and cadences aren't shown.`;

// For checking in the dev server: synthesize a note without sound.
if (import.meta.env.DEV) Object.assign(window, { __synth: (inst: string, f: number, sr = 48000) => play(data.instruments[inst], f, 1, sr) });
