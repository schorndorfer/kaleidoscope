// The first resonance's moment (pl-0z9.4): when the niche answers, about half a minute of the
// hall replying. The light swells (main.ts: a cloud drifting off the sun, or the clear sun a
// little stronger), a setar phrase sounds from the niche, and a couplet of Hafez is written,
// word by word as a reed pen would, with Gertrude Bell's English fading in beneath; it holds,
// then everything fades. Driven by the frame clock, never CSS transitions, so a fixed clock
// (tools/web_frames.mjs) sees the same moment every time.

export const TIMING = {
  swell: 4, // s: the light rising
  setar: 3, // s: when the setar starts
  write: 6, // s: when the pen starts
  word: 0.5, // s: a word's wipe, at a reed pen's pace
  pause: 0.7, // s: between the half-lines
  ink: 1, // s: a word's ink darkening after its wipe, from 85 %
  english: 2, // s: Bell's English fading in, once the Persian is written
  hold: 10, // s: all of it held
  fade: 4, // s: and everything fading out
};
const SOFT = 30; // % of a word's width: the wipe's soft edge
// Nastaʿlīq words fall from right to left: the wipe runs along that slant, leftward and a
// little down (CSS gradient angles: 270deg is to the left, 180deg down).
const SLANT_DEG = 250;

/** What the hall writes: a couplet (its two half-lines) and Bell's stanza for it. */
export interface Couplet {
  persian: [string, string];
  english: string[];
}

interface Word {
  el: HTMLElement;
  at: number; // s after the start: when its wipe begins
}

export class Moment {
  private readonly el: HTMLElement;
  private readonly setar: () => void;
  private start = -1;
  private words: Word[] = [];
  private english: HTMLElement | null = null;
  private written = 0; // s after the start: the last word's wipe done
  private sounded = false;

  /** `el` is the overlay (#couplet); `setar` plays the phrase from the niche. */
  constructor(el: HTMLElement, setar: () => void) {
    this.el = el;
    this.setar = setar;
  }

  get playing(): boolean {
    return this.start >= 0;
  }

  /** Begin at `now` (seconds), writing `couplet`. */
  begin(now: number, couplet: Couplet): void {
    this.start = now;
    this.sounded = false;
    this.words = [];
    let at = TIMING.write;
    const lines = couplet.persian.map((half, i) => {
      if (i > 0) at += TIMING.pause;
      const p = document.createElement('p');
      p.className = 'fa';
      p.dir = 'rtl';
      p.lang = 'fa';
      half.split(' ').forEach((w, j) => {
        if (j > 0) p.append(' ');
        const span = document.createElement('span');
        span.textContent = w;
        p.append(span);
        this.words.push({ el: span, at });
        at += TIMING.word;
      });
      return p;
    });
    this.written = at;
    this.english = document.createElement('div');
    this.english.className = 'en';
    this.english.lang = 'en';
    for (const line of couplet.english) {
      const p = document.createElement('p');
      p.textContent = line;
      this.english.append(p);
    }
    this.el.replaceChildren(...lines, this.english);
    this.el.hidden = false;
    this.update(now);
  }

  /** The moment at `now`: draws the couplet, and returns how far the light has swelled (0 to
   * 1, eased), 0 once it's over. */
  update(now: number): number {
    if (!this.playing) return 0;
    const t = now - this.start;
    const fadeAt = this.written + TIMING.english + TIMING.hold;
    if (t >= fadeAt + TIMING.fade) {
      this.start = -1;
      this.el.hidden = true;
      this.el.replaceChildren();
      return 0;
    }
    if (!this.sounded && t >= TIMING.setar) {
      this.sounded = true;
      this.setar();
    }
    for (const w of this.words) {
      const wipe = clamp01((t - w.at) / TIMING.word);
      const x = -SOFT + wipe * (100 + SOFT); // the soft edge's leading side, % across the word
      const mask = `linear-gradient(${SLANT_DEG}deg, #000 ${x.toFixed(1)}%, transparent ${(x + SOFT).toFixed(1)}%)`;
      w.el.style.maskImage = mask;
      w.el.style.setProperty('-webkit-mask-image', mask);
      w.el.style.opacity = String(0.85 + 0.15 * clamp01((t - w.at - TIMING.word) / TIMING.ink));
    }
    if (this.english) this.english.style.opacity = String(ease(clamp01((t - this.written) / TIMING.english)));
    const out = 1 - ease(clamp01((t - fadeAt) / TIMING.fade));
    this.el.style.opacity = String(out);
    return ease(clamp01(t / TIMING.swell)) * out;
  }
}

const clamp01 = (v: number) => Math.min(Math.max(v, 0), 1);
const ease = (s: number) => s * s * (3 - 2 * s);
