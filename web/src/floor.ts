// Polished stone floor: it mirrors the glass, the columns and the coloured light.
//
// The floor is one plane (y = 0), so the reflection is a planar one: three's reflector
// node renders the scene again from a camera mirrored below the floor, into a texture the
// floor then samples at its own screen position. Unlike screen-space reflections, it also
// shows what is off screen, such as the glass doors when you look down at the floor.
//
// Polished stone is not a mirror, so:
// - The reflection is weighted by Fresnel (Schlick): faint looking straight down, strong at
//   the grazing angles you see across a long hall.
// - It is blurred by sampling a smaller mip level of the reflection.
// - It is rendered at reduced resolution. That is most of the saving: every reflected
//   surface runs the full lit-by-glass shading.
//
// The reflected render leaves out the floor itself (the reflector hides its own material),
// and clips everything below the plane, so the carpets lying just above it don't leak in.
import * as THREE from 'three/webgpu';
import { cameraPosition, dot, float, max, mix, normalWorld, positionWorld, pow, reflector, uniform } from 'three/tsl';
import type { GlassLight } from './glassLight';

export interface PolishOptions {
  /** Reflection resolution as a fraction of the screen's (per axis). */
  resolutionScale?: number;
  /** Reflectance looking straight down; ~0.04–0.06 for polished stone. */
  f0?: number;
  /** Mip level the reflection is sampled at: 0 is a mirror, higher is blurrier. */
  blur?: number;
}

export class PolishedFloor {
  readonly material: THREE.MeshBasicNodeMaterial;
  /** The plane the reflection is mirrored in; add it to the scene. */
  readonly target: THREE.Object3D;
  readonly f0: THREE.UniformNode<'float', number>;
  readonly blur: THREE.UniformNode<'float', number>;

  constructor(light: GlassLight, albedo: THREE.Color, options: PolishOptions = {}) {
    const { resolutionScale = 0.5, f0 = 0.05, blur = 1 } = options;
    this.f0 = uniform(f0);
    this.blur = uniform(blur);

    // bounces: false renders the reflection once a frame, not once per render call (the
    // light shafts render the scene through their own pass).
    const reflection = reflector({ resolutionScale, generateMipmaps: true, bounces: false });
    reflection.levelNode = this.blur;
    this.target = reflection.target;
    this.target.rotateX(-Math.PI / 2); // its normal (local +z) points up: the floor plane

    const view = cameraPosition.sub(positionWorld).normalize();
    const cos = max(dot(normalWorld, view), 0);
    const fresnel = this.f0.add(float(1).sub(this.f0).mul(pow(float(1).sub(cos), 5)));

    this.material = new THREE.MeshBasicNodeMaterial();
    // Light the stone doesn't reflect, it scatters: the coloured sun patches stay.
    this.material.colorNode = mix(light.lit(albedo), reflection.rgb, fresnel);
  }
}
