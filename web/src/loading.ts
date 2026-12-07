// The loading screen (pl-tv7.4): the space's name and a bar for what's loaded, over the canvas
// until the first frame is drawn, then fading into the scene. Its markup and look are in
// index.html, so it's there from the first paint; this takes it over once the scripts run.
// Locally most of the wait isn't loading at all but starting the GPU and compiling the
// shaders (measured: about 1.5 s and 0.5-2 s, against a quarter second for the files); the
// screen says so ("Preparing the light") while main.ts compiles them ahead of the first frame.
//
// It counts two kinds of load: what main.ts tracks itself (`track`: layouts, data, the meshes
// near where you start), and what three's loaders report through their default manager
// (textures and models). What's loaded after the screen lifts (streaming: the far meshes,
// the drafting table's data) doesn't hold it up.
import * as THREE from 'three/webgpu';

export class LoadingScreen {
  private readonly el: HTMLElement;
  private readonly bar: HTMLElement;
  private readonly text: HTMLElement;
  private tracked = 0;
  private settled = 0;
  private threeLoaded = 0;
  private threeTotal = 0;
  private lifted = false;

  private stageText = '';

  constructor() {
    this.el = document.querySelector<HTMLElement>('#loading') ?? LoadingScreen.make();
    this.bar = this.el.querySelector<HTMLElement>('.bar')!;
    this.text = this.el.querySelector<HTMLElement>('.text')!;
    const manager = THREE.DefaultLoadingManager;
    const before = manager.onProgress;
    manager.onProgress = (url, loaded, total) => {
      before?.(url, loaded, total);
      this.threeLoaded = loaded;
      this.threeTotal = total;
      this.show();
    };
    this.show();
  }

  private static make(): HTMLElement {
    const el = document.createElement('div');
    el.id = 'loading';
    el.innerHTML = '<p class="title">Persian Light</p><div class="track"><div class="bar"></div></div><p class="text"></p>';
    document.body.append(el);
    return el;
  }

  /** What's happening after the files are in (compiling the shaders), shown under the bar. */
  set stage(text: string) {
    this.stageText = text;
    this.show();
  }

  /** The space's name, once it's known. */
  set space(name: string) {
    this.el.querySelector('.title')!.textContent = name;
  }

  /** Count a load toward the bar; returns it, for awaiting. */
  track<T>(p: Promise<T>): Promise<T> {
    if (this.lifted) return p;
    this.tracked++;
    this.show();
    const done = () => {
      this.settled++;
      this.show();
    };
    p.then(done, done);
    return p;
  }

  private show(): void {
    if (this.lifted) return;
    const total = this.tracked + this.threeTotal;
    const done = this.settled + this.threeLoaded;
    const f = total ? done / total : 0;
    this.bar.style.width = `${Math.round(100 * f)}%`;
    this.el.setAttribute('aria-valuenow', String(Math.round(100 * f)));
    this.text.textContent = this.stageText || (total ? `Loading ${done} of ${total}` : 'Loading…');
  }

  /** Fade into the scene. */
  lift(): void {
    if (this.lifted) return;
    this.lifted = true;
    this.bar.style.width = '100%';
    this.el.classList.add('lifted');
    setTimeout(() => this.el.remove(), 900);
  }
}
