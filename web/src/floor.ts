// Reflective horizontal surfaces: the polished stone floor, and still water in a pool.
//
// Each is one plane, so the reflection is a planar one: three's reflector node renders the
// scene again from a camera mirrored below the plane, into a texture the surface then
// samples at its own screen position. Unlike screen-space reflections, it also shows what
// is off screen, such as the glass doors when you look down at the floor.
//
// Neither is a mirror, so:
// - The reflection is weighted by Fresnel (Schlick): faint looking straight down, strong at
//   the grazing angles you see across a long hall or down a pool.
// - Stone blurs it, by sampling a smaller mip level of the reflection. Water instead
//   ripples it, nudging where the reflection is sampled with a few slow moving waves.
// - It is rendered at reduced resolution. That is most of the saving: every reflected
//   surface runs the full lit-by-glass shading.
//
// The reflected render leaves out the surface itself (the reflector hides its own
// material), and clips everything below the plane, so the carpets lying just above the
// floor, or the paving under a raised pool, don't leak in.
import * as THREE from 'three/webgpu';
import {
  attribute,
  cameraPosition,
  dot,
  float,
  fwidth,
  max,
  min,
  mix,
  normalWorld,
  positionWorld,
  pow,
  reflector,
  sin,
  smoothstep,
  time,
  uniform,
  vec2,
  vec3,
} from 'three/tsl';
import type { Node } from 'three/webgpu';
import type { GlassLight } from './glassLight';
import type { Ripples } from './ripples';

export interface ReflectiveOptions {
  /** Height of the plane, m. */
  height?: number;
  /** Reflection resolution as a fraction of the screen's (per axis). */
  resolutionScale?: number;
  /** Reflectance looking straight down: ~0.05 for polished stone, 0.02 for water. */
  f0?: number;
  /** Mip level the reflection is sampled at: 0 is a mirror, higher is blurrier. */
  blur?: number;
  /** Polished floor boundaries in the horizontal (x, z) plane. */
  outlines?: [number, number][][];
  /** How far ripples shift the reflection, as a fraction of the screen; 0 for none. */
  ripple?: number;
  /** The water's ripples (ripples.ts): they tilt its surface, instead of `ripple`'s waves. */
  ripples?: Ripples;
  /** What's seen through the surface, given its normal (the pool's floor: poolFloor.ts),
   * lit as the albedo is otherwise. */
  under?: (normal: Node<'vec3'>) => Node<'vec3'>;
}

export class ReflectiveSurface {
  readonly material: THREE.MeshBasicNodeMaterial;
  /** The plane the reflection is mirrored in; add it to the scene. */
  readonly target: THREE.Object3D;
  readonly f0: THREE.UniformNode<'float', number>;
  readonly blur: THREE.UniformNode<'float', number>;

  constructor(light: GlassLight, albedo: THREE.Color, options: ReflectiveOptions = {}) {
    const { height = 0, resolutionScale = 0.5, f0 = 0.05, blur = 1, ripple = 0, ripples, under } = options;
    this.f0 = uniform(f0);
    this.blur = uniform(blur);

    // bounces: false renders the reflection once a frame, not once per render call (the
    // light shafts render the scene through their own pass).
    const reflection = reflector({ resolutionScale, generateMipmaps: blur > 0, bounces: false });
    if (blur > 0) reflection.levelNode = this.blur;
    let normal: Node<'vec3'> = normalWorld;
    if (ripples) {
      // The surface's slope shifts the reflection (a tilted mirror looks elsewhere) and tilts
      // the normal the Fresnel is taken from, as Godot's water does.
      const g = ripples.slope;
      reflection.uvNode = (reflection.uvNode as Node<'vec2'>).add(g.mul(vec2(0.25, -0.25)));
      normal = vec3(g.x.negate(), 1, g.y.negate()).normalize();
    } else if (ripple > 0) {
      // Two crossing wave trains in world space (so they don't swim with the camera).
      const p = positionWorld.xz;
      const t = time;
      const wave = vec2(
        sin(p.x.mul(2.3).add(p.y.mul(0.7)).add(t.mul(1.1))).add(sin(p.y.mul(3.7).sub(t.mul(1.6)))),
        sin(p.y.mul(2.9).sub(p.x.mul(0.9)).add(t.mul(1.3))).add(sin(p.x.mul(4.1).add(t.mul(0.9)))),
      );
      reflection.uvNode = (reflection.uvNode as Node<'vec2'>).add(wave.mul(ripple * 0.5));
    }
    this.target = reflection.target;
    this.target.rotateX(-Math.PI / 2); // its normal (local +z) points up
    this.target.position.y = height;

    const view = cameraPosition.sub(positionWorld).normalize();
    const cos = max(dot(normal, view), 0);
    let fresnel = this.f0.add(float(1).sub(this.f0).mul(pow(float(1).sub(cos), 5)));
    // The reflected camera clips walls at the floor. A blurred sample can straddle
    // that cut and pick up sky. Fade only the reflection over its footprint in pixels.
    if (options.outlines) {
      const footprint = this.blur.exp2().div(resolutionScale);
      let coverage: Node<'float'> = float(1);
      for (const outline of options.outlines) {
        outline.forEach(([x, z], i) => {
          const [u, v] = outline[(i + 1) % outline.length];
          const length = Math.hypot(u - x, v - z);
          if (!length) return;
          const dx = (u - x) / length, dz = (v - z) / length;
          const p = positionWorld.xz.sub(vec2(x, z));
          const along = dot(p, vec2(dx, dz));
          const across = dot(p, vec2(-dz, dx));
          const pastEnd = max(along.negate(), along.sub(length));
          const distance = max(across.abs(), pastEnd);
          const width = max(fwidth(across).mul(footprint), 0.00001);
          coverage = min(coverage, smoothstep(width, width.mul(2), distance));
        });
      }
      const radial = attribute('nicheUV', 'vec2');
      const rim = float(1).sub(dot(radial, radial));
      const rimWidth = max(fwidth(rim).mul(footprint), 0.00001);
      fresnel = fresnel.mul(coverage).mul(smoothstep(rimWidth, rimWidth.mul(2), rim));
    }

    this.material = new THREE.MeshBasicNodeMaterial();
    // Light the surface doesn't reflect, it scatters: the coloured sun patches stay.
    this.material.colorNode = mix(light.lit(under ? under(normal) : albedo), reflection.rgb, fresnel);
  }
}
