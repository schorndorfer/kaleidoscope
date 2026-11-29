// The kaleidoscope's eyepiece: a round view of the glass it's pointed at, mirrored round.
//
// It's drawn on a 2D canvas over the scene, the classic way: one wedge of the source
// (180°/n wide, centred on where the kaleidoscope points) is clipped and drawn, then
// repeated 2n times round the centre, every other copy mirrored, as a kaleidoscope's two
// mirrors do. With no sun on the glass the view is nearly dark.

export const SYMMETRIES = [6, 8, 10, 12];

export interface EyepieceView {
  image: CanvasImageSource | null; // the glass texture being looked at
  x: number; // where the kaleidoscope points, in that image's pixels
  y: number;
  radius: number; // how much glass the view takes in, image pixels
  lit: boolean; // sun on the glass
  message: string; // shown under the view
}

export class Eyepiece {
  readonly element: HTMLElement;
  private readonly canvas: HTMLCanvasElement;
  private readonly caption: HTMLElement;
  private readonly readout: HTMLElement;

  constructor(onSymmetry: (step: number) => void, onAngle: (dx: number) => void, onClose: () => void) {
    this.element = document.createElement('div');
    this.element.id = 'eyepiece';
    this.element.hidden = true;
    this.canvas = document.createElement('canvas');
    this.caption = document.createElement('p');
    this.caption.className = 'caption';
    this.readout = document.createElement('p');
    this.readout.className = 'readout';
    const controls = document.createElement('div');
    controls.className = 'controls';
    const button = (label: string, title: string, act: () => void) => {
      const b = document.createElement('button');
      b.textContent = label;
      b.title = title;
      b.addEventListener('click', (e) => {
        e.stopPropagation();
        act();
      });
      return b;
    };
    controls.append(
      button('◀ mirrors', 'fewer mirrors (scroll)', () => onSymmetry(-1)),
      button('mirrors ▶', 'more mirrors (scroll)', () => onSymmetry(1)),
      button('Close', 'put it down (K or Esc)', onClose),
    );
    this.element.append(this.canvas, this.readout, this.caption, controls);
    document.body.append(this.element);

    // Scroll turns the mirrors; dragging sideways turns the angle.
    this.element.addEventListener('wheel', (e) => {
      e.preventDefault();
      onSymmetry(Math.sign(e.deltaY));
    }, { passive: false });
    let drag: number | null = null;
    this.element.addEventListener('pointerdown', (e) => {
      if ((e.target as HTMLElement).closest('button')) return;
      drag = e.clientX;
      try {
        this.element.setPointerCapture(e.pointerId);
      } catch {
        // Synthetic or already-released pointers can't be captured; dragging still works.
      }
    });
    this.element.addEventListener('pointermove', (e) => {
      if (drag === null) return;
      onAngle(e.clientX - drag);
      drag = e.clientX;
    });
    const end = () => (drag = null);
    this.element.addEventListener('pointerup', end);
    this.element.addEventListener('pointercancel', end);
  }

  get open(): boolean {
    return !this.element.hidden;
  }

  set open(on: boolean) {
    this.element.hidden = !on;
  }

  draw(view: EyepieceView, mirrors: number, angle: number): void {
    const dpr = Math.min(window.devicePixelRatio, 2);
    const size = Math.round(Math.min(innerWidth, innerHeight) * 0.72);
    if (this.canvas.width !== size * dpr) {
      this.canvas.width = this.canvas.height = size * dpr;
      this.canvas.style.width = this.canvas.style.height = `${size}px`;
    }
    const ctx = this.canvas.getContext('2d')!;
    const R = (size * dpr) / 2;
    ctx.setTransform(1, 0, 0, 1, 0, 0);
    ctx.clearRect(0, 0, 2 * R, 2 * R);
    ctx.save();
    ctx.translate(R, R);
    ctx.beginPath();
    ctx.arc(0, 0, R, 0, 2 * Math.PI);
    ctx.clip();
    ctx.fillStyle = '#0b0805';
    ctx.fillRect(-R, -R, 2 * R, 2 * R);
    if (view.image) {
      const w = Math.PI / mirrors; // each mirror wedge
      for (let k = 0; k < 2 * mirrors; k++) {
        ctx.save();
        // Even copies turn by k wedges; odd ones are mirrored into place.
        if (k % 2 === 0) ctx.rotate(k * w);
        else {
          ctx.rotate((k + 1) * w);
          ctx.scale(1, -1);
        }
        ctx.beginPath();
        ctx.moveTo(0, 0);
        ctx.arc(0, 0, R * 1.02, -0.002, w + 0.002); // a hair of overlap hides the seams
        ctx.closePath();
        ctx.clip();
        const r = view.radius;
        ctx.drawImage(view.image, view.x - r, view.y - r, 2 * r, 2 * r, -R, -R, 2 * R, 2 * R);
        ctx.restore();
      }
    }
    if (!view.lit) {
      ctx.fillStyle = 'rgba(5, 4, 3, 0.88)';
      ctx.fillRect(-R, -R, 2 * R, 2 * R);
    }
    // The tube's dark edge.
    const edge = ctx.createRadialGradient(0, 0, R * 0.82, 0, 0, R);
    edge.addColorStop(0, 'rgba(0,0,0,0)');
    edge.addColorStop(1, 'rgba(0,0,0,0.85)');
    ctx.fillStyle = edge;
    ctx.fillRect(-R, -R, 2 * R, 2 * R);
    ctx.restore();
    this.readout.textContent = `${mirrors}-fold · ${Math.round(angle)}°`;
    this.caption.textContent = view.message;
  }
}
