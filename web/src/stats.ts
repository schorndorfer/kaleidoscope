// Frame-time overlay: frame rate, frame time (average and worst), CPU and GPU time per
// frame, draw calls and triangles, coloured against a 60 fps budget.
//
// Wrap each frame in begin()/end(). Numbers are averaged over half-second windows so
// they're readable; "worst" catches hitches that an average hides.
import * as THREE from 'three/webgpu';

export const BUDGET_MS = 1000 / 60;
const WINDOW_MS = 500;

export class FrameStats {
  private readonly el: HTMLElement;
  private readonly gpuTiming: boolean;
  private windowStart = performance.now();
  private lastFrame = 0;
  private frames = 0;
  private cpuTotal = 0;
  private gapTotal = 0;
  private gapWorst = 0;
  private gpuTotal = 0;
  private gpuSamples = 0;
  private cpuStart = 0;
  private readonly renderer: THREE.WebGPURenderer;

  constructor(renderer: THREE.WebGPURenderer, el: HTMLElement) {
    this.renderer = renderer;
    this.el = el;
    // GPU timing needs the renderer to be created with trackTimestamp, and a browser that
    // supports timestamp queries; otherwise the row shows "n/a". (Not in three's types.)
    this.gpuTiming = (renderer.backend as { trackTimestamp?: boolean }).trackTimestamp === true;
  }

  get visible(): boolean {
    return !this.el.hidden;
  }

  set visible(v: boolean) {
    this.el.hidden = !v;
  }

  begin(now = performance.now()): void {
    if (this.lastFrame > 0) {
      const gap = now - this.lastFrame;
      this.gapTotal += gap;
      this.gapWorst = Math.max(this.gapWorst, gap);
    }
    this.lastFrame = now;
    this.cpuStart = performance.now();
  }

  end(): void {
    this.cpuTotal += performance.now() - this.cpuStart;
    this.frames++;
    if (this.gpuTiming) {
      // Resolves the GPU timestamp queries of earlier frames; arrives a few frames late.
      void this.renderer.resolveTimestampsAsync(THREE.TimestampQuery.RENDER).then((ms) => {
        if (typeof ms === 'number' && ms > 0) {
          this.gpuTotal += ms;
          this.gpuSamples++;
        }
      });
    }
    const now = performance.now();
    if (now - this.windowStart >= WINDOW_MS) {
      this.show(now - this.windowStart);
      this.windowStart = now;
      this.frames = this.cpuTotal = this.gapTotal = this.gapWorst = 0;
      this.gpuTotal = this.gpuSamples = 0;
    }
  }

  private show(elapsed: number): void {
    if (!this.visible || this.frames === 0) return;
    const info = this.renderer.info.render;
    const fps = (this.frames * 1000) / elapsed;
    const frameMs = this.gapTotal / Math.max(this.frames - 1, 1);
    const cpuMs = this.cpuTotal / this.frames;
    const gpuMs = this.gpuSamples ? this.gpuTotal / this.gpuSamples : NaN;
    const size = new THREE.Vector2();
    this.renderer.getDrawingBufferSize(size);

    const rows: Array<[string, string, string]> = [
      ['fps', fps.toFixed(0), ''],
      ['frame', `${frameMs.toFixed(1)} ms · worst ${this.gapWorst.toFixed(1)}`, frameLevel(this.gapWorst)],
      ['cpu', `${cpuMs.toFixed(2)} ms`, workLevel(cpuMs)],
      ['gpu', Number.isNaN(gpuMs) ? 'n/a' : `${gpuMs.toFixed(2)} ms`, workLevel(gpuMs)],
      ['draws', String(info.drawCalls), ''],
      ['tris', info.triangles.toLocaleString('en'), ''],
      ['pixels', `${size.x}×${size.y}`, ''],
    ];
    this.el.innerHTML = rows
      .map(([k, v, cls]) => `<div class="${cls}"><span>${k}</span><span>${v}</span></div>`)
      .join('');
    this.el.dataset.fps = fps.toFixed(1);
  }
}

/** CPU or GPU work: green within half the frame budget, amber within budget, red over. */
function workLevel(ms: number): string {
  if (Number.isNaN(ms)) return '';
  if (ms <= BUDGET_MS / 2) return 'ok';
  if (ms <= BUDGET_MS) return 'warn';
  return 'over';
}

/** Worst gap between frames. At 60 Hz a steady frame is ~16.7 ms give or take vsync jitter,
 * so allow 25% slack; amber means a late frame, red means at least one frame was dropped. */
function frameLevel(worstMs: number): string {
  if (worstMs <= BUDGET_MS * 1.25) return 'ok';
  if (worstMs <= BUDGET_MS * 1.9) return 'warn';
  return 'over';
}
