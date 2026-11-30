# Fidelity spike: result

*29 Nov 2026 · pl-ocm · plan, next action 4. **Decided: option 1, keep the plan** (web now, Godot for Phase 2, Unreal stays Phase 3).*

**The question:** how close can the Glass Hall get to *Riven*-level light, and in which engine? Does Unreal move earlier than Phase 3?

**The short answer:** on this Mac (M2 Pro), the web path with baked bounce gets closer to the path-traced truth than Unreal does, and runs faster. Unreal can't colour sunlight through glass here, which is the project's central effect. The evidence supports keeping Unreal in Phase 3.

## What was compared

The same core-exported Glass Hall, the same view and the same sun, rendered three ways:

- **Cycles** (Blender, path-traced): the reference for what's physically right. `blender/reference_render.py`.
- **Unreal 5.8 with Lumen**: the same glTF imported through Interchange, rendered with Movie Render Queue, and played in game mode for frame timing. Scripts are in `unreal/Scripts/`.
- **The web viewer**: its exact per-pixel trace through the glass, with the flat indirect term and then with indirect light baked from Cycles into probes (`blender/bake_bounce.py`, `?bake=hall-jun21-0800`).

## Results

At 8:00 on 21 June, with the sun on the glass:

| | Coloured sun through glass | Bounced light | Frame cost on the M2 Pro |
|---|---|---|---|
| **Cycles** (truth) | Coloured patches across the carpets | Physically right | Minutes per frame |
| **Web, flat indirect** | Yes, in nearly the same pattern as Cycles | Too bright and even: walls and column lit as much as the vaults | Holds 60 fps |
| **Web + baked probes** | Yes, unchanged | Reads like Cycles: dark side walls and column, bounce on the vaults, the floor's contrast | No measurable change (< ~1 ms) |
| **Unreal Lumen** | **No: white patches.** Translucent glass casts uncoloured shadows without hardware ray tracing, which Unreal doesn't offer on this M2 Pro (`raytracing=0`) | Soft and believable, live, for any sun | GPU-bound at 21 ms (~48 fps), Epic defaults, 1180 × 888 |

Images: [`glass-view-june-morning.jpg`](glass-view-june-morning.jpg) (web, Cycles, Unreal) and [`glass-view-june-baked.jpg`](glass-view-june-baked.jpg) (web flat, web baked, Cycles). The first comparison, at a winter hour when the court's buildings shade the glass, is in [`glass-view-2026-11-29.jpg`](glass-view-2026-11-29.jpg).

**Effort.** Unreal took most of a day of the spike after installing (Epic launcher, the engine, Xcode and the Metal toolchain):
- making the import save its assets;
- getting renders that wait for shaders, via Movie Render Queue;
- a translucent glass material;
- profiling in game mode.

The Blender reference took an hour or two. The bake took about the same: a script and about 120 lines of web code.

## What this means

- **The deciding factor is coloured light, not bounce.** Bounced light was the one thing Unreal had and the web lacked, and baking closed that gap for a fraction of a millisecond. Coloured sun through glass is the one thing Unreal lacks here, and there's no cheap way round it: projected light functions per window would mean re-solving by hand what the web traces exactly.
- **The core-plus-renderer split held.** Three renderers worked from the same exported glTF and layout without any changes to the core.
- **Most of the remaining gap to *Riven* is art, in any engine:** materials (glaze, grout, wear, dirt) and lit, not glowing, glass. That cost doesn't depend on which engine is chosen.

## Not tested

- **Godot**, Phase 2's planned engine. Its SDFGI and its shadows through transparent materials are expected to have the same limit as Lumen without ray tracing: bounce, but no coloured shadows. The likely route is the same as on the web: a custom glass-light shader plus baked probes. Checking that is milestone 2.1's first job.
- **A full day of bounce** was added after the spike: 17 bakes blended by the sun's direction, checked against Cycles at moments no bake holds ([`glass-view-blended-bakes.jpg`](glass-view-blended-bakes.jpg)), and then every roofed room ([`rooms-baked.jpg`](rooms-baked.jpg)); see the decisions log.
- **Generated materials and lit glass:** in the spike plan, not built.
- **Unreal with hardware ray tracing** (an M3 or later Mac, or a Windows PC). That is Phase 3's own trigger, and coloured translucent shadows would likely work there.

## Options for the decision

1. **Keep the plan: web now, Godot for Phase 2, Unreal stays Phase 3** (*recommended*). Godot inherits the glass trace and the probes; 2.1 checks both.
2. **Stay on the web for the game too**, skipping Godot: WebGPU already carries the light model, and the browser is an easy place to share. The costs are game tooling (save and load, input, packaging for Steam) and WebGPU's reach on older devices.
3. **Move Unreal earlier:** not supported on this Mac, because the central effect is lost. Worth revisiting only with hardware ray tracing in the setup.

## After the decision: Godot (milestone 2.1)
The question the spike left for Godot is answered: Godot's own lighting colours nothing (white patches, like Lumen), but with its shadow maps doing the occlusion, a small shader that only tints the sun by the glass gives the coloured patches, and the Blender probes load as on the web. 6.9 ms a frame at 1180 × 888 (Unreal: 21 ms). [`godot-glass-view.jpg`](godot-glass-view.jpg): Godot's own lighting, Godot with the shader and probes, the web, Cycles. Details in the decisions log ("Godot spike").

**A correction (29 Nov):** the Cycles references above showed the hall's window wall black. That was an artifact of two rooms' walls sharing a plane in the exported glTF, since fixed (walls now stand 1 cm inside their room). Redone, Cycles lights that wall from the sunlit floor, and the three renderers agree within about 1.2–1.4×: [`three-renderers-agree.jpg`](three-renderers-agree.jpg). The coloured-light finding is unaffected.

