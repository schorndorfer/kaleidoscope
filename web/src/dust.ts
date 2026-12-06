// Dust motes: specks in the air that glint where a beam of sunlight crosses them.
//
// A few thousand sprites in a box that travels with the eye. Each drifts on its own slow
// path (a lazy sway and a slower sink), all computed in the shader from its index and the
// time, so the CPU does nothing per frame; leaving the box on one side, it comes back on
// the other, and fades near the box's faces so nothing pops. A mote's colour is the light
// that reaches its point through the glass, the same test the light shafts sample
// (GlassLight.throughAll, open sky left out), so motes show only inside the beams, tinted
// by the glass they came through, and vanish in shadow. Drawn additively: a dark mote adds
// nothing. The light test runs once per mote (in the vertex stage), not per pixel.
import * as THREE from "three/webgpu";
import {
  Fn,
  cameraPosition,
  float,
  hash,
  instanceIndex,
  mod,
  sin,
  smoothstep,
  time,
  uniform,
  uv,
  vec2,
  vec3,
  vec4,
  vertexStage,
} from "three/tsl";
import type { GlassLight } from "./glassLight";

// m: the cube of air round the eye that holds the motes. Dust shows only near the eye,
// where a glint is a few pixels across (beyond about 4 m a mote is under a pixel), so the
// motes are packed close, not spread through the room.
const BOX = 8;
const COUNT = 8000; // about 16 per cubic metre
// m: drawn far larger than a real speck (a fraction of a millimetre), as the eye sees one
// glinting in a beam: a soft, out-of-focus point of light. At 4 mm most were under a pixel.
const SIZE = 0.012;
const MIP_LEVEL = 3; // the glass's colour, blurred: a mote is far smaller than its pattern

export class DustMotes {
  readonly sprite: THREE.Sprite;
  /** How bright a sunlit mote is, against the light it's lit by; 0 hides them. A real mote
   * scatters far more of the beam toward the eye than its size suggests (the glint), and
   * at 12 they read as dust in a beam without outshining it. */
  readonly brightness = uniform(12);

  constructor(light: GlassLight) {
    const material = new THREE.SpriteNodeMaterial({
      transparent: true,
      depthWrite: false,
      blending: THREE.AdditiveBlending,
    });
    const i = float(instanceIndex);
    const r = (k: number) => hash(i.add(k * 7919)); // a mote's own random numbers, 0..1

    // Where it is: a fixed spot in an endless tiling of the box, plus its drift, wrapped
    // into the box centred on the eye.
    const P = Fn(() => {
      const home = vec3(r(1), r(2), r(3)).mul(BOX);
      const t = time.mul(r(4).mul(0.5).add(0.5)); // each at its own pace
      const sway = vec3(
        sin(t.mul(0.31).add(r(5).mul(6.28))).mul(0.12),
        t.mul(-0.012), // sinking, slowly
        sin(t.mul(0.23).add(r(6).mul(6.28))).mul(0.12),
      );
      const half = BOX / 2;
      const rel = mod(home.add(sway).sub(cameraPosition).add(half), BOX).sub(
        half,
      );
      return cameraPosition.add(rel);
    })();
    material.positionNode = P;
    material.scaleNode = vec2(SIZE);

    // How bright: the beam's light at its point, once per mote; faded near the box's faces
    // (so wrapping is unseen) and very near the eye (where a speck would be a blob); and a
    // slow twinkle, as a flake turns its face to the light and away.
    const lit = vertexStage(
      Fn(() => {
        const sun = light.throughAll(P, MIP_LEVEL, false).mul(light.strength);
        const d = P.sub(cameraPosition).length();
        const fade = float(1)
          .sub(smoothstep(BOX * 0.3, BOX * 0.48, d))
          .mul(smoothstep(0.25, 0.6, d));
        const glint = sin(time.mul(r(7).mul(2).add(0.5)).add(r(8).mul(6.28)))
          .mul(0.5)
          .add(0.5);
        return sun
          .mul(fade)
          .mul(glint.mul(glint).mul(0.8).add(0.2))
          .mul(this.brightness);
      })(),
    );
    // A soft round speck, not the sprite's square.
    const round = float(1).sub(smoothstep(0.15, 0.5, uv().sub(0.5).length()));
    material.colorNode = vec4(lit.mul(round), 1);

    this.sprite = new THREE.Sprite(material);
    this.sprite.count = COUNT;
    this.sprite.frustumCulled = false; // the box moves with the eye; its bounds aren't the sprite's
  }
}
