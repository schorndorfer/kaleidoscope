# Performance budget

Target: **60 fps on Apple Silicon** (MacBook Pro M-series), so 16.7 ms per frame. We aim well under that so older Macs and iPads have headroom, and so the volumetric shafts and larger spaces fit later.

## Measuring
The frame-time overlay (`web/src/stats.ts`) is on in the dev server, or add `?stats` to any URL. Press <kbd>`</kbd> to hide or show it. It reports, averaged over half a second:

| Row | Meaning |
|---|---|
| fps, frame | Frames per second and the time between frames (average · worst). This includes the browser's own pacing, so a capped or throttled browser shows a slow frame even when our work is tiny. |
| cpu | Time our code spends per frame (scene updates and submitting the render). |
| gpu | GPU time per frame from timestamp queries. "n/a" where the browser doesn't support them. **Overstates the cost about 3× in Chromium on Apple Silicon** (see below): use it to compare changes within one setup, not as an absolute. |
| draws, tris | Draw calls and triangles in the last frame. |
| pixels | Drawing-buffer size; pixel ratio is capped at 2. |

Colours: for cpu and gpu, green within half the frame budget, amber within budget, red over. For frame, green while the worst frame is on time (allowing vsync jitter), amber for a late frame, red when at least one frame was dropped. Judge our own cost by **cpu** and **gpu**; judge the experience by **frame** in a normal browser window (Chrome or Safari, not a throttled embedded view).

### GPU timestamps overstate (measured 2026-11-28)
Chromium's timestamp queries on Apple Silicon (tile-based GPUs) report pass times about 3× the real cost. Evidence: with the light shafts forced to 1,500 steps at full resolution, frames really take ~34 ms (29 fps) while the timestamps say 102 ms; at 1,000 steps, ~23 ms (44 fps) against 69 ms. They also jump when a pass is split in two even though the work is the same.

For real cost, make the thing being measured heavy enough to drop below the display's refresh rate (e.g. `?shaftsteps=1500&shaftscale=1` for the shafts) and read **fps / frame**, then scale back. The GPU numbers in the table below are timestamps unless marked *real*; treat them as upper bounds.

### Audio
Measured with `?audiocost`: the sound graph is rendered offline for 20 s and the wall-clock time compared with the audio duration (a real cost, unlike the GPU timestamps). Budget: **≤ 10 % of one core** for a space's sound, leaving room for more sources and crossfading reverbs.

| Space | Date | Audio cost | Graph | Notes |
|---|---|---|---|---|
| Glass Hall | 2026-11-28 | 4.4 % of a core | 1 source (HRTF panner) + 1 stereo convolver, 48 kHz, 7.1 s impulse response | Reverb tail verified present (−40 dB 1.1 s after the last note; silent without the convolver) |

## Budgets per space
At full resolution on the MacBook Pro:

| Measure | Budget | Why |
|---|---|---|
| GPU | ≤ 8 ms | Half the frame, leaving room for shafts, post-processing and slower GPUs |
| CPU | ≤ 4 ms | Leaves the main thread free for input, audio and streaming |
| Draw calls | ≤ 300 | Merge or instance repeated geometry (columns, tiles) |
| Triangles | ≤ 1.5 M | Muqarnas and tilework are the dense parts |

Record each space's numbers here when it lands.

| Space | Date | GPU | CPU | Draws | Triangles | Notes |
|---|---|---|---|---|---|---|
| Viewer (floor, window wall, glass, muqarnas niche) | 2026-11-27 | 0.7 ms | 0.7 ms | 6 | 3.8 k | 1326×1756, WebGPU, Chromium in the herdr pane (refresh capped at ~25 Hz, so fps there is not meaningful) |
| Viewer + light shafts (24 steps, full resolution) | 2026-11-27 | 2.0 ms (WebGPU) · 2.6 ms (WebGL 2) | 0.1 ms | 6 | 3.8 k | 1360×1756, herdr pane at 60 fps. Shafts cost ~1.3 ms per pane; if larger spaces need more, render them at half resolution |
| Glass Hall: closed room, niche in the north wall, 4 columns as occluders | 2026-11-27 | 3.5 ms (WebGPU) · 3.9 ms (WebGL 2); 0.9 ms without shafts | 0.2 ms | 9 | 4.4 k | Each shaft step now also tests 4 columns (+1.5 ms). Occluders cost almost nothing on surfaces. Half-resolution shafts are the first lever if a space needs more |
| Glass Hall v2: 28 × 13 m, 7 × 3 vaulted bays, 12 columns, 7 orosi doors east | 2026-11-27 | 3.4 ms (WebGPU) · 3.8 ms (WebGL 2) from the glass view; ~2.2 ms looking into the vaults | 0.2 ms | 12 | 30 k | The vault mesh is ~29 k triangles. Shafts with 12 column tests stay well inside budget |
| Glass Hall v2 + spiral columns (12 instances, ~8.4 k triangles each) | 2026-11-27 | 3.5 ms (WebGPU) · 3.7 ms (WebGL 2) | 0.2 ms | 8 | 129 k | Instancing: one draw for all 12 columns, so draw calls fell from 12 to 8 |
| Glass Hall v2 + 21 carpets (3 designs, 3.43 × 3.1 m, 160 px/m) | 2026-11-27 | 3.4 ms (WebGPU) · 3.9 ms (WebGL 2) | 0.3 ms | 11 | 129 k | One instanced draw per carpet design |
| Glass Hall, glass at 200 px/m (5600 × 1080, 2–3.7 MB PNG per design) | 2026-11-28 | 3.6 ms from the glass view; **6.1 ms standing at the glass** (1.2 ms without shafts) | 0.1 ms | 11 | 129 k | Worst case so far, and it's the shafts, not the texture: at 100 px/m the same spot costs 6.3 ms. Half-resolution shafts are next if a space needs headroom (pl-tv7.9) |
| Shafts at half resolution (default; `?shaftscale=1` for full) | 2026-11-28 | timestamps: 3.2 ms from the glass view, 5.8 ms at the glass. *Real:* shafts ≈ 0.5 ms at full resolution, ≈ 0.15 ms at half (from frame rates at 1,500 steps: full drops to 29 fps, half holds 60) | 0.3 ms | 12 | 129 k | Visually the same as full resolution (mean difference ~1/255 in the beams); slightly coarser grain |
| Glass Hall + polished floor (planar reflection, half resolution, mip-blurred) | 2026-11-28 | *Real:* < ~0.3 ms (the frame-drop threshold under `?shaftscale=1&shaftsteps=175–185` is the same with and without it; one shaft step ≈ 0.13 ms there). Full-resolution reflection ≈ 1 fps slower at that load. Timestamps (3.7–5.9 ms) too noisy to separate it | 0.3 ms | 21 | 258 k | The scene is drawn twice, so draws and triangles roughly double; `?noreflect` for comparison. Same in WebGL 2 |
| Glass Hall + tiled vaults and arches (3 textures, 307–614 px repeats, mipmapped, anisotropic) | 2026-11-28 | *Real:* no measurable change (same frame-drop threshold at `shaftsteps=175–185`) | 0.3 ms | 25 | 258 k | The vault mesh is now 3 primitives (one per texture), drawn in the view and the reflection: +4 draws. Vault .glb 1.0 MB |
| Courtyard: 21.6 × 36 m open to the sky, pool reflection (half resolution, ripples), 4 beds, textured façades, shafts off | 2026-11-28 | timestamps 1.5–1.8 ms (WebGPU) · 5.6 ms (WebGL 2): upper bounds, so well inside budget | 0.2–0.3 ms | 24 | 543 | Half the hall's GPU time: no shafts, almost no geometry. The open top is one more pane in the trace; the reflection re-renders the court once a frame |
| Connected: vestibule + court + hall in one scene, two reflections (floor, pool), shafts through glass and two doorways | 2026-11-28 | timestamps 9–13 ms (WebGPU) · 5.6 ms (WebGL 2). *Real (estimate):* ~3–4 ms; frames first drop at 80–100 full-resolution shaft steps (hall alone: ~170), and the default is 24 at half resolution | 0.5–0.9 ms | 65–92 | 390–414 k | Over the 8 ms budget by timestamps, inside it by frame rate. Levers if needed: shafts trace only the panes of the room each sample is in; skip a reflection whose surface is out of view behind walls |
| + Dome chamber: pendentives, drum and tiled dome (8.6 k faces), the drum's ring of 16 windows as one cylindrical pane | 2026-11-28 | timestamps 7–10 ms (WebGPU) · 5.3 ms (WebGL 2). *Real:* no measurable change: frames still first drop at 80–100 full-resolution shaft steps in the chamber | 0.6–1.0 ms | 94 | 436 k | The whole ring costs one texture lookup per pixel, about one window |
| + Muqarnas iwan on the court: iwan mesh (vault, pishtaq, shell) and a second hood, one more sunlit doorway pane | 2026-11-28 | timestamps 24–34 ms at 60–80 full-resolution shaft steps (upper bounds). *Real:* no measurable change: frames still first drop between 80 and 100 full-resolution shaft steps (Pool view, 1428 × 1776) | 0.7–0.9 ms | 105 | 418 k | One more pane is one more ray test per pixel and per shaft step; the second hood is drawn as its own copy |
| + Hammam below ground (stair, 3 × 3 vaults with nine oculi as one skylight pane, 4 columns, a second water level), and shafts that trace only the panes of the room each sample is in | 2026-11-28 | *Real:* the skylight alone cost about a quarter more per shaft step (frames dropped from ~60 steps, Pool view). With per-room shafts: Pool view holds 60 fps to 240 full-resolution steps (49 fps at 320); Hammam view to ~150 (49 fps at 180); Glass view, now the heaviest (12 column tests in its own room), 52 fps at 100 steps, where the code before this held 51 at 80 and 41 at 100 | 0.3–1.3 ms | 14–214 | 63–809 k | Cheaper than before the hammam everywhere measured. Surfaces still trace every pane: filtered lookups can't branch. Next lever for the hall: its 12 column tests per shaft step |
| Glass Hall columns tested by row: a ray to the glass crosses each row of columns once, so only the two columns either side of the crossing are tested (4 tests per pane instead of 12) | 2026-11-28 | *Real:* Glass view at 130 full-resolution steps: 48 fps (was 42; 55 with no column tests at all), so the columns' share of the frame fell from ~5.6 ms to ~2.6 ms; 60 fps at 100 steps (was 52). Images identical to the old test (0 pixels differ at 9:30 and 11:30) | – | – | – | Exact unless a ray runs within ~4° of a row (the last minutes of sun on the glass). Also tried: branching on whether the ray reaches the pane before the lookup and column tests: no faster, since in a glass-walled hall nearly every ray does |
| Buildings shade windows across a court (12 boxes of building mass; each pane tests those outside its wall, switched on per frame only if its room can reach them toward the sun) | 2026-11-29 | *Real* (pane 1181 × 888): default settings unchanged, 60 fps in the Glass, Pool and Muqarnas views. Overload: Glass view at 100 full-resolution shaft steps 39 → 32 fps, 130 steps 30 → 25; Pool view at 130 steps 60 → 50. `?nobuildings` restores the old numbers exactly | – | – | – | Branching the tests (by room, by on/off) made no difference. If headroom is needed: test only the boxes switched on in a uniform-sized loop, or precompute each pane's shadow from the buildings per sun direction |
| Glass Hall with baked indirect light (`?bake=hall-jun21-0800`): a 26 × 15 × 56 grid of probes from Cycles, six half-float 3D textures (1 MB), six filtered reads per pixel in the hall in place of the flat terms | 2026-11-29 | *Real:* no measurable change: 26 and 27 fps with and without it, two runs each, Glass view at `?shaftscale=1&shaftsteps=180`, 1546 × 1776 (a 1 ms cost would show as about 1 fps there) | < ~1 ms | 214 | 809 k | One bake is one moment (8:00, 21 June). Bake: `blender/bake_bounce.py`, 37 s on the M2 Pro |
| Lit stained glass: per glass pixel, the view ray past the pane against its building boxes (nearest face), that face's sun shade against them again, and the pane's own sun shade | 2026-11-29 | *Real:* within noise: 27 fps with and without it, two runs each, Glass view at `?shaftscale=1&shaftsteps=180`, 1546 × 1776 (frame 41.0 vs 39.7 ms, the two values that also alternate between runs of the same code) | < ~1.3 ms | 213 | 809 k | Only glass pixels pay; up to ~13 boxes a pane, so ~13² slab tests for the shade at the face seen |
| Glass Hall with bakes across the day (`?bake=hall-day`): 17 moments, blended on the CPU by sun direction into the six probe textures, one grid a frame when a weight moves 1 % | 2026-11-29 | *Real:* "Play the day" holds 60 fps (worst frame 16.8 ms), as it does without bakes; one grid's blend 0.7–0.9 ms once warm (the first, cold blend of all six at load ~15 ms) | < 1 ms on frames that blend | 213 | 809 k | 17 MB of bakes for one room, decoded to ~27 MB of floats in memory |
| Every roofed room baked (`?bake=nasir-al-mulk`): six rooms in one atlas (17 × 22 × 79 cells), the room chosen per pixel by zone and height, sky and sun bounce blended separately | 2026-11-29 | *Real:* "Play the day" holds 60 fps in the Glass and Hammam views, with and without bakes (worst frame 16.8 ms); one grid's blend 0.4–0.6 ms | < 1 ms on frames that blend | 213 | 809 k | 7.7 MB of bakes for the whole space (12,300 probes at 0.75 m, 18 files) |
| Godot 4.7 (spike, 2.1): Glass view with the glass-tint shader on every surface and the probe atlas, shadow maps for occlusion | 2026-11-29 | *Real:* 6.9 ms a frame (145 fps) at 1180 × 888, vsync off, 600 frames after warm-up; Godot's own lighting 1.8 ms; Unreal Lumen 21 ms at the same size | — | — | — | `godot/render.gd --fps`. Not the web's numbers: no shafts or reflections yet |
