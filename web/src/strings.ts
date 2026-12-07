// Synthesized strings, as the core's (src/persian_light/core/music.py), so the browser plays
// the same instruments from the same settings (dastgah.json's "instruments").
//
// pluck: Karplus–Strong, a burst of noise recirculating through a delay line one period
// long, a gentle low-pass in the loop so the highs die first, and a first-order all-pass
// making up the fraction of a sample (whole samples alone tune only in steps of many cents,
// too coarse for a koron). strike: a hammered string as a sum of slightly stretched
// partials, its fundamental exact, paired strings a little apart.

export interface PluckVoice {
  model: 'pluck';
  decay: number;
  brightness: number;
  position: number;
  detune: number;
  body: Array<[number, number]>;
}

export interface StrikeVoice {
  model: 'strike';
  partials: number;
  stretch: number;
  decay: number;
  decay_per_partial: number;
  detune: number;
  strike: number;
}

export type Voice = PluckVoice | StrikeVoice;

/** A seeded uniform random in [0, 1), so a note sounds the same every time. */
function random(seed: number): () => number {
  let s = (seed * 16807 + 12345) % 2147483647 || 1;
  return () => (s = (s * 16807) % 2147483647) / 2147483647;
}

/** One note at exactly `freq` Hz, `seconds` long, peak 1. */
export function play(voice: Voice, freq: number, seconds: number, sampleRate: number, seed = 0): Float32Array {
  const out = voice.model === 'pluck' ? pluck(voice, freq, seconds, sampleRate, seed) : strike(voice, freq, seconds, sampleRate, seed);
  let peak = 1e-9;
  for (const v of out) peak = Math.max(peak, Math.abs(v));
  for (let i = 0; i < out.length; i++) out[i] /= peak;
  return out;
}

function pluck(v: PluckVoice, freq: number, seconds: number, sr: number, seed: number): Float32Array {
  const n = Math.floor(seconds * sr);
  const out = new Float32Array(n);
  const rand = random(seed + 1);
  const courses = v.detune ? [-v.detune / 2, v.detune / 2] : [0];
  for (const c of courses) {
    const period = sr / (freq * 2 ** (c / 1200));
    const length = Math.floor(period - 0.6); // leave the all-pass a fraction in (0.1, 1.1)
    const frac = period - 0.5 - length;
    const a = (1 - frac) / (1 + frac);
    let burst = Array.from({ length }, () => rand() * 2 - 1);
    for (let k = 0; k < Math.round((1 - v.brightness) * 4); k++) {
      burst = burst.map((x, i) => 0.5 * (x + burst[(i - 1 + length) % length])); // a softer plectrum
    }
    const p = Math.max(1, Math.round(v.position * length));
    burst = burst.map((x, i) => x - burst[(i - p + length) % length]); // where it's plucked
    const mean = burst.reduce((s, x) => s + x, 0) / length;
    const line = Float32Array.from(burst, (x) => x - mean);
    let apX = 0;
    let apY = 0;
    let prev = 0;
    for (let k = 0, i = 0; k < n; k++, i = (i + 1) % length) {
      const x = line[i];
      out[k] += x;
      const lp = v.decay * 0.5 * (x + prev); // the string's losses, highs most
      prev = x;
      const y = a * lp + apX - a * apY; // the all-pass: the fraction of a sample
      apX = lp;
      apY = y;
      line[i] = y;
    }
  }
  if (v.body.length) {
    const dry = out.slice();
    for (const [hz, gain] of v.body) {
      const res = resonate(dry, hz, 8, sr);
      for (let k = 0; k < n; k++) out[k] += gain * res[k];
    }
  }
  return out;
}

/** A two-pole resonator (a body mode) at `hz` with quality `q`. */
function resonate(x: Float32Array, hz: number, q: number, sr: number): Float32Array {
  const w = (2 * Math.PI * hz) / sr;
  const r = Math.exp(-w / (2 * q));
  const b1 = 2 * r * Math.cos(w);
  const b2 = -r * r;
  const y = new Float32Array(x.length);
  let y1 = 0;
  let y2 = 0;
  for (let k = 0; k < x.length; k++) {
    const y0 = (1 - r) * x[k] + b1 * y1 + b2 * y2;
    y[k] = y0;
    y2 = y1;
    y1 = y0;
  }
  return y;
}

function strike(v: StrikeVoice, freq: number, seconds: number, sr: number, seed: number): Float32Array {
  const n = Math.floor(seconds * sr);
  const out = new Float32Array(n);
  const rand = random(seed + 7);
  for (let k = 1; k <= v.partials; k++) {
    const f = freq * k * (1 + v.stretch * (k * k - 1)); // the fundamental stays exact
    if (f > sr / 2.2) break;
    const amp = 1 / k ** 1.1;
    const decay = v.decay + v.decay_per_partial * (k - 1);
    for (const d of v.detune ? [-v.detune, v.detune] : [0]) {
      const phase = rand() * 2 * Math.PI;
      const w = (2 * Math.PI * f * 2 ** (d / 1200)) / sr;
      for (let i = 0; i < n; i++) out[i] += amp * Math.exp((-decay * i) / sr) * Math.sin(w * i + phase);
    }
  }
  const hit = Math.min(n, Math.floor(0.005 * sr));
  for (let i = 0; i < hit; i++) out[i] += (rand() * 2 - 1) * v.strike * (1 - i / hit);
  const attack = Math.min(n, Math.floor(0.002 * sr));
  for (let i = 0; i < attack; i++) out[i] *= i / attack;
  return out;
}
