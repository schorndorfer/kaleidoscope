// Volumetric light shafts: coloured beams of sunlight in the dusty air.
//
// A post-processing pass. For each pixel we rebuild the world position of the visible
// surface from the depth buffer, then step along the view ray from the camera to that
// point, asking at each step "does sunlight reach here through the glass?" (the same
// test the surfaces use). The sum, times the step length, is the light scattered toward
// the eye. Stopping at the depth buffer means beams are hidden correctly behind objects.
//
// Each pixel starts its steps at a slightly different offset (interleaved gradient
// noise), which trades banding for fine grain that reads as dust.
//
// The beams are soft, so they're computed at a fraction of the screen's resolution (half
// by default: a quarter of the pixels) and scaled up when added to the scene.
import * as THREE from 'three/webgpu';
import {
  Fn,
  Loop,
  float,
  getViewPosition,
  interleavedGradientNoise,
  min,
  pass,
  rtt,
  screenCoordinate,
  screenUV,
  uniform,
  vec3,
  vec4,
} from 'three/tsl';
import type { GlassLight } from './glassLight';

const STEPS = 24; // steps along each view ray; ?shaftsteps= overrides it to measure cost
const MAX_DISTANCE = 25; // m; beyond this the room ends anyway
const MIP_LEVEL = 2; // blurrier glass: beams are soft, and small mips are cheaper

export class LightShafts {
  readonly pipeline: THREE.RenderPipeline;
  /** How much the air scatters; 0 turns the shafts off without rebuilding the shader. */
  readonly density = uniform(0.035);

  constructor(
    renderer: THREE.WebGPURenderer,
    scene: THREE.Scene,
    camera: THREE.PerspectiveCamera,
    light: GlassLight,
    resolutionScale = 0.5,
    steps = STEPS,
  ) {
    const scenePass = pass(scene, camera);
    const color = scenePass.getTextureNode('output');
    const depth = scenePass.getTextureNode('depth');

    // This pass draws a full-screen quad, so the built-in camera nodes would describe the
    // quad's camera. Reference the scene camera's matrices directly; uniforms built from
    // these objects see their updates each frame.
    const projInverse = uniform(camera.projectionMatrixInverse);
    const camWorld = uniform(camera.matrixWorld);
    const camPos = uniform(camera.position); // the camera has no parent, so this is world space

    const scattered = Fn(() => {
      const viewPos = getViewPosition(screenUV, depth.sample(screenUV).r, projInverse);
      const end = camWorld.mul(vec4(viewPos, 1)).xyz;
      const ray = end.sub(camPos);
      const len = min(ray.length(), MAX_DISTANCE);
      const dir = ray.normalize();
      const step = len.div(steps);
      const jitter = interleavedGradientNoise(screenCoordinate.xy);
      const sum = vec3(0).toVar();
      Loop(steps, ({ i }) => {
        const p = camPos.add(dir.mul(float(i).add(jitter).mul(step)));
        sum.addAssign(light.throughAll(p, MIP_LEVEL, false)); // no haze from open sky
      });
      return sum.mul(step).mul(this.density).mul(light.strength);
    })();

    // Render the scattered light into its own smaller texture, then sample it (with bilinear
    // filtering) over the full-resolution scene.
    const beams = rtt(vec4(scattered, 1), null, null, { resolutionScale });
    this.pipeline = new THREE.RenderPipeline(renderer);
    this.pipeline.outputNode = color.add(vec4(beams.sample(screenUV).rgb, 0));
  }

  render(): void {
    this.pipeline.render();
  }
}
