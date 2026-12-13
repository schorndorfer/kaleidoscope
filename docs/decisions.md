# Decisions

## 2026-11-27 — Platform: web first
- Build the explorable world as a web app first (Three.js; WebGPU with WebGL fallback).
- Reasons: fast iteration, shareable links, end-to-end build/test/publish with Claude.
- Keep the geometry generator (tilings, Hankin stars, girih, muqarnas plans) independent of any engine.
- Dev machine: MacBook Pro 16" (M5 Max, 64 GB).

## 2026-11-27 — Phase sequence
- Web world → Godot 4 for the game → Unreal only if photoreal light or VR becomes central (or a Windows PC with a strong GPU is added).
- Godot chosen for the game phase: text-based scenes and scripts, Python-like GDScript, SDFGI bounced light, runs well on Mac.

## 2026-11-27 — Tooling split
- Design, research and quick single-file prototypes in the Claude app (project "Persia").
- Repo work in Claude Code in the terminal.
- Repo: `~/projects/school/persian-light`, initialized with uv.

## 2026-11-27 — Milestone 1.1 toolchain
- Python: uv package layout, numpy + shapely; pytest and ruff (line length 100) as dev tools.
- CLI: `persian-light build-assets` writes to `web/public/assets/` with a `manifest.json` listing what was generated; the web app reads that manifest.
- Web: Vite + TypeScript + Three.js from npm (not the CDN r128 used by the prototype). The placeholder scene uses WebGLRenderer; moving to WebGPU with WebGL fallback is part of milestone 1.3.
- Generated assets are git-ignored and rebuilt from the core.

## 2026-11-27 — Milestone 1.2 (part 1): tilings, Hankin, exporters
- Six Archimedean tilings as lattices: 4.4.4.4, 6.6.6, 4.8.8, 3.12.12, 4.6.12, 3.4.6.4. Tests check no gaps or overlaps, edge-to-edge matching, vertex configurations and edge lengths.
- Hankin: when a tile's adjacent rays are collinear (90° − 180°/n, e.g. 67.5° for octagons), use the continuous limit, the midpoint between the two edge midpoints. The prototype divided by ~0 there.
- Star containment is guaranteed only for regular polygons. Irregular tiles (girih) will need Kaplan's ray-length rules. (Done 6 Dec 2026: `hankin_segments`, pl-ase, below.)
- Glass PNGs are rendered with Pillow at 2× and downsampled, transparent outside the arches. The manifest carries each panel's world rectangle and window geometry so renderers can place the glass and trace light through it.
- Default contact angles avoid exactly-degenerate values (`pattern.DEFAULT_ANGLE`).
- Still to do for 1.2: girih tiles and subdivision.

## 2026-11-27 — Muqarnas spike: feasible, keep the cell-plan approach
- Model: a half-dome hood over a polygonal niche. Concentric half-rings in plan, alternate rings rotated half a step, each band zipped into triangular *hanging* and *standing* cells. Each cell's height follows a quarter-ellipse profile of its rise from the outer ring to the inner, so neighbouring cells meet exactly along shared edges, with creases. Vertical risers separate tiers.
- Result: reads as muqarnas from below. About 3,800 triangles for 6 tiers × 8 segments; exports to GLB with vertex colours.
- Conventions: muqarnas are generated in plan coordinates (z up, opening toward +y) and rotated to glTF y-up on export (opening toward −z). `trimesh` handles GLB writing; vertices are not shared between cells, so creases stay sharp.
- Limitations to address when this becomes a real space (1.4): only triangular cells (historical plans also use squares, rhombi, "almonds" and jugs on a 45° grid); no outer shell or facade around the niche; all tiers share one segment count.
- Decision: no need for the simpler fallback vault; build the muqarnas iwan on this approach, generalising the plan to more cell shapes.

## 2026-11-27 — Girih: grow patches by search; subdivision deferred
- The five tiles (decagon, pentagon, elongated hexagon, bowtie, rhombus) with unit edges and 36° angles; straps leave each edge midpoint at 54°.
- Strap pairing: Hankin's adjacent pairing around each corner; at the bowtie's 216° waist, where that meeting point falls outside the tile, the leftover rays pair across the waist by mutual nearest meeting. Tests confirm straps run straight across every shared edge.
- Patches are grown by depth-first search with backtracking, always filling the open edge at the tightest corner first and trying tile kinds in a chosen order. The order sets the character: decagon-first gives Darb-i Imam-like decagons and bowties; hexagon-first gives fields of hexagons. A full window panel (about 550 tiles) takes 1–2 s.
- Colouring: strap-enclosed regions along a tile edge are *ground* and share one colour, so tile edges vanish; enclosed shapes take their tile kind's colour. The SVG construction layer shows the hidden tiles.
- Lu–Steinhardt self-similar subdivision (for quasi-periodic patterns) is deferred: growth already gives full coverage and varied patterns, and subdivision rules need careful sourcing. Revisit if we want true quasi-crystalline panels.
- Pentagons and rhombi rarely fit with the current orders; the growth allows them, but decagon/bowtie/hexagon patterns dominate, which matches the Darb-i Imam.

## 2026-11-27 — Renderer: WebGPURenderer, custom shading in TSL
- The web app uses three's `WebGPURenderer` (imported from `three/webgpu`), which falls back to WebGL 2 on its own when WebGPU is unavailable. Add `?webgl` to the URL to force the fallback for testing; the active backend shows in the status line.
- Custom shading is written in TSL (three's shader-node language), not GLSL: `ShaderMaterial` does not run under `WebGPURenderer`, and TSL compiles to WGSL for WebGPU and GLSL for the fallback, so we maintain one version.
- The prototype's `through()` is ported for the floor (`MeshBasicNodeMaterial.colorNode`). WGSL only allows filtered texture sampling in uniform control flow, so the glass is sampled unconditionally and masked with `select()` rather than sampled inside an `if`.
- Addons such as GLTFLoader and OrbitControls work unchanged; standard materials are converted to node materials automatically. The bundle size didn't change, since tree-shaking already drops the classic WebGL renderer.

## 2026-11-27 — Sun and sky
- Sun position is computed in the web app (`web/src/sun.ts`) from latitude (Shiraz, 29.6° N), day of year and local solar time, using the standard low-precision declination and hour-angle formulas (checked against noon elevations at the equinox and both solstices). It's a few lines of runtime maths, not generated content, so it lives in the renderer; Godot would port it directly.
- Solar time rather than clock time: noon is always the sun due south, which is what matters for south-facing glass.
- Sky is three's `SkyMesh` (Preetham model) with clouds off. It is HDR, so the frame is now ACES tone-mapped (exposure 1.0).
- Default view is 21 Dec, 8:30: the low winter sun throws the glass furthest into the hall. `?t=…&day=…` in the URL sets the time and date, for repeatable screenshots.
- Under physically based lighting, a wall lit only by sky light renders almost black. Until the lit-by-glass material models room bounce, floor and wall use a simple ambient term that follows daylight.

## 2026-11-27 — The lit-by-glass material
- `web/src/glassLight.ts` holds it. A `GlassLight` owns any number of glass panes and hands out materials (`glassLight.material(albedo)`) for any surface; the floor, the window wall and the muqarnas (using its vertex colours) all use it, and the three.js lights are gone.
- Direct light: for each pane, the ray from the surface point toward the sun is intersected with the pane's wall plane and the glass texture is sampled there, times N·L. Panes are unrolled when the shader is built (one block per pane), so there's no GPU loop.
- Wall planes come from the core: `WallPlane` (origin, u, v; normal = u × v points into the room) in `windows.py`, exported per glass asset as `wall` in the manifest. The viewer no longer hard-codes the wall position for the light or the glass mesh.
- Indirect light is two flat terms: sky light, and bounce, scaled by how much sun the glass admits and tinted half by the glass's average colour (measured from the texture), half neutral. Both are weighted so surfaces facing the windows get more (the window wall gets 40%) and bounce favours down-facing surfaces. That weighting is what keeps the muqarnas cells readable without a directional light.
- This is an approximation; there are no shadows from objects inside the room yet (e.g. columns in Glass Hall v2 won't block the coloured light). Add that when a space needs it.

## 2026-11-27 — Performance budget
- Budgets per space, at full resolution on the MacBook Pro: GPU ≤ 8 ms, CPU ≤ 4 ms, ≤ 300 draw calls, ≤ 1.5 M triangles. Details and measurements live in `docs/performance.md`; record each space's numbers there when it lands.
- The overlay (`web/src/stats.ts`) is on in dev or with `?stats`, toggled with <kbd>`</kbd>. GPU time comes from timestamp queries (`trackTimestamp`), enabled only when the overlay is on.
- Judge our cost by CPU and GPU time, not fps in an embedded or throttled browser: the herdr preview pane caps refresh at ~25 Hz even on a blank page.

## 2026-11-27 — First-person controls
- `web/src/walker.ts` replaces OrbitControls. Eye height is fixed at 1.6 m; walking pace 1.6 m/s, Shift for 2.2×.
- Desktop: drag to look (no pointer lock, so the UI stays usable), WASD or arrow keys to walk, wheel steps. Keys are ignored while a slider or menu has focus, so arrows still adjust the sun.
- Touch: a drag starting on the left 40% of the screen is a joystick (shown under the finger); elsewhere, drag to look. Both can run at once.
- Look direction follows "grab the world": dragging right turns left and dragging down looks up, the same both ways. (The prototype mixed the two.)
- Collision is 2D on the floor plan: walkable shapes (rectangles and discs) and a slide-along-walls retry per axis. The viewer's shapes are hand-written for now; when room layouts come from the core (pl-psu.1), they should export the walkable area too.

## 2026-11-27 — Volumetric light shafts as a post-process
- `web/src/shafts.ts`: a `RenderPipeline` pass. Each pixel rebuilds the world position of the visible surface from the depth buffer and marches 24 jittered steps from the camera to it, summing the same per-pane glass test the surfaces use (at a blurrier mip level, since a fixed level is required inside loops). Added to the HDR scene colour before tone mapping.
- Chosen over the prototype's room-sized box because stopping at the depth buffer hides beams correctly behind objects, it needs no room-shaped proxy, and the pipeline is where bloom on the glass would go later.
- Cost: about 1.3 ms GPU per pane at 1360×1756. Toggle in the sun panel or `?noshafts`; switched off, or at night, the pass is skipped entirely. If bigger spaces need it, render the shafts at half resolution and upsample.

## 2026-11-27 — Layout format
- `persian_light/layout.py` defines spaces: rooms (counter-clockwise floor outlines, so wall normals point inward), openings on walls (windows with their glass designs, doors leading to another room, niches), placed mesh objects, named views and obstacles. `build-assets` writes `layouts/<id>.json` (`"format": "persian-light-layout/1"`) and lists it in the manifest as kind `layout`.
- Wall coordinates have their origin at the wall's midpoint on the floor, `u` along the wall (rightward from inside), `v` up. That makes the existing glass-panel coordinates the south wall's coordinates unchanged.
- Placement moved out of the glass assets: `WallPlane` now lives in `layout.py`, and the layout says which wall a panel is on. Glass assets are just designs (textures) for a panel.
- Openings can have several outlines: a glass panel is one opening with one hole per arch, since the texture is transparent outside the arches.
- The niche opening is read from the muqarnas mesh itself (`muqarnas.opening_outline`, its section at the opening plane), so the hole in the wall always matches the generated hood.
- The walkable area is computed with shapely: each floor shrunk by 0.4 m, plus door passages and niche floors, minus obstacles. The web walker takes polygons with holes. A test checks every view stands on walkable floor.
- The Glass Hall is now a closed 20 × 12 m room, 7 m high, with the muqarnas niche set into the north wall at z = 6 (it was free-standing at z = 5.8). No ceiling yet; that's for Glass Hall v2.

## 2026-11-27 — Interior occluders: analytic columns
- Columns are part of the layout (`Column`: plan centre, radius, height). Each one is an occluder for the glass light, cuts a hole in the walkable area, and is drawn as a plain cylinder for now.
- Occlusion is analytic, not a shadow map: in the sun ray each surface already traces toward the glass, solve for the ray's crossings with each column's circle in plan, and check that the part of the ray inside it lies between the point and the glass and within the column's height. Sharp, exact shadows at any resolution, and the light shafts get matching gaps for free because they use the same test.
- Columns are baked into the shader as constants when the materials are built, one test per column. That's fine for a handful; a hall with dozens would want a uniform array and a loop, or a coarse grid to skip far columns.
- The Glass Hall gets a row of four columns (r = 0.3 m) at z = -2.5, parallel to the glass, as in the Nasir al-Mulk winter hall. Cost: almost nothing on surfaces; +1.5 ms in the shafts (`docs/performance.md`).
- Other shapes (boxes for piers, the muqarnas hood) aren't occluders yet; add them when a space needs them.

## 2026-11-27 — Glass Hall v2: after Nasir al-Mulk's winter hall
- Precedent: the western (winter) shabestan of Nasir al-Mulk, Shiraz. Sources agree on: stained glass in seven wooden orosi doors in its east wall facing the courtyard (so it performs in the morning, best ~9–11), two rows of six spiral marble columns dividing it into smaller sections, and a roof of arches and vaults with no dome. No source we found gives dimensions; ours are estimates.
- The hall is now 28 × 13 m (long axis north–south): 7 bays of 4 m by 3 aisles, 12 columns at the inner grid crossings. Glass faces **east** (it faced south in the prototype); the default time is 9:30 on 21 Dec.
- `vaults.py`: a `BayGrid` and `build_vaults()`. Arches are two-centred (radius 0.7 × span, the same family as the windows) and spring at 4.2 m. Each bay's vault is `A + B − A·B/k` over the two arch rises, so it meets all four arches exactly and its crown rises 0.6 m above the higher arch (7.7 m overall). Interior arches get a blue-tiled soffit and rose sides. Exported as a GLB placed at the origin.
- Rooms can carry a `BayGrid`: walls then rise in arches to meet the vaults (exported as each wall's `outline`), and columns come from the grid.
- The seven orosi doors are one glass panel (2.8 m wide each, 0.15 m above the floor, 5.2 m to the apex), so `GLASS_HALL_PANEL` and the glass textures are now 2800 × 540 px.
- The muqarnas niche moves to the west wall's centre bay, turned to face east (`rotation_y` −90°), where a mihrab would be. Niche openings now account for rotation.
- Not yet: spiral columns and capitals (plain cylinders meet four arches awkwardly at the top), tile patterns on the vaults, carpets, the polished floor.

## 2026-11-27 — Worlds between worlds
- Persia is the first of several worlds, reached from a shared in-between hub, inspired by the Wood between the Worlds in C. S. Lewis's *The Magician's Nephew*. Each later world gets its own generative idea (e.g. Gothic tracery, Japanese joinery, Andalusian water gardens).
- The hub has its own, non-Persian character, so it reads as neutral ground. We take the idea of an in-between place, not Lewis's imagery; the hub's look and how passages work are our own design. Pools are a candidate for passages, tying into the water-and-reflection pillar.
- The core splits into a world-agnostic layer (layout format, exporters, manifest, light data, passages) and per-world grammars; Hankin, girih, muqarnas and the Persian palettes are the first grammar. Assets and the manifest get per-world namespaces.
- Scope: Persia is the only world through Phase 1. The only multi-world work in Phase 1 is the core split and a grey-box hub with one passage (milestone 1.6). No second world starts before Persia passes its Phase 1 exit gate.

## 2026-11-27 — Sound as a fifth pillar
- Sound joins light as a pillar: each space should sound like its shape and materials, and music and poetry are part of learning about the places.
- Same core principle as the geometry: the Python core computes room acoustics from the layout (reverb parameters or impulse responses) and sound-source positions, and exports them; the web renderer plays them back with Web Audio (convolution reverb, spatial panning). Musical scales and modes are core data, so each world's sound grammar sits beside its visual one.
- Milestone 1.6 becomes "Sound, atmosphere and polish" (acoustics, spatial ambience, synthesized instruments with Persian intervals). The explainer layer (1.5) covers the dastgāh system and poetry, including recitation and meter.
- Assets: synthesized or self-recorded sound by default; real recordings only with a licence or a collaborating musician. Poetry from the public-domain Persian originals, in public-domain or our own translations.
- First step: a spike computing a reverb for the Glass Hall from its layout.

## 2026-11-27 — Spiral columns
- `columns.py`: `ColumnSpec` and `build_column()`, after the spiral-fluted marble columns of Shiraz (Nasir al-Mulk, Vakil Mosque). Six flutes twist at 0.35 turns per metre; a square plinth and torus base; a capital that flares from the round shaft to a square block 0.66 m wide, so the 0.5 m arches springing in four directions land on it.
- The shaft's widest point is exactly the column radius (0.3 m), so the light still treats each column as a cylinder of that radius and the shadows match.
- Layouts name a column mesh (`Column.asset`, or `Room.column_asset` for bay columns); the viewer draws all columns of one mesh as a single `InstancedMesh`. Columns without a mesh are still plain cylinders.
- The glTF exporter now gives vertices that touch only zero-area triangles an "up" normal instead of NaN (it happened at the tapering ends of the vault arches and at a duplicated ring).

## 2026-11-27 — Carpets
- `carpets.py`: lachak-toranj ("corners and medallion") carpets, the classic layout of Kashan, Isfahan and Tabriz: a lobed central medallion holding an eight-fold Hankin star (the glass's geometry), outlined quarter medallions in the field's corners, a quiet lattice of small stars, and a border of alternating stars between guard stripes. Three colourways (madder field, ivory field, indigo field). Rendered with Pillow at 160 px/m.
- Abrash, the faint colour banding of hand-dyed wool, runs along each carpet's length.
- The designs are mirror-symmetric across both axes, and a test holds them to it; it caught alternating colours that counted from one end and a rectangle off-by-one.
- The layout puts a carpet in every bay (`Layout.carpets`), 0.45 m clear of the column bases so stone shows between them: one design down the central aisle, the other two alternating along the side aisles. The viewer draws each design as one `InstancedMesh` just above the floor, with the lit-by-glass material, so the coloured light falls on the carpets as it does at Nasir al-Mulk.

## 2026-11-27 — Core split: `core/` and `persia/`
- Done before Persia grows further, as the plan asks. `persian_light.core` is the world-agnostic layer: geometry, tilings, `Mesh` and glTF export, `GlassPanel` (windows of any shape, via a small protocol), `BayGrid` (bays, arch profiles, vault heights) and the layout format. `persian_light.persia` is the Persian grammar: Hankin, patterns, palettes, girih, muqarnas, the vault mesh, columns, carpets, arched windows, glass and SVG rendering, and the Glass Hall.
- Rule: `core` never imports a world. A test parses every core module's imports to hold it.
- Tilings stay in `core`: Archimedean tilings are general geometry another world could use; the Hankin stars drawn on them are Persian. `BayGrid` is in `core` for the same reason (a Gothic world would pass its own arch radius); the meshing style is per world.
- Assets are namespaced: each world writes into `assets/<world>/` via its `build_assets(out_dir)`; `cli.WORLDS` lists the worlds, and the one `manifest.json` gives every entry its `world` and a path that starts with it, plus a `worlds` list. The viewer takes `?world=` (default: the first) and shows that world's first layout.
- Tests stay in one flat folder; their imports follow the modules.

## 2026-11-28 — Sharper glass
- The Glass Hall's glass is now 200 px/m (5600 × 1080 per design); the orosi doors reach from just above the floor, so they're seen close up.
- Pixel sizes in a glass design (star radius, lead, frame) are given at 100 px/m and scale with the panel's `px_per_m`, as does the per-cell colour jitter, so a sharper panel shows the same glass in more detail. A test renders one window at 100 and 200 px/m and checks they match once downsampled.
- PNGs are 2–3.7 MB each. Fine locally (one design loads at a time); compress (WebP or KTX2) before publishing.
- Measured while doing this: standing at the glass, the light shafts cost ~5 ms, the worst case so far (6.1 ms total). It doesn't depend on the texture size.

## 2026-11-28 — Half-resolution shafts, and distrust GPU timestamps
- The shafts are computed into their own texture at half the screen's resolution (`rtt(..., { resolutionScale: 0.5 })`) and scaled up over the scene. Visually indistinguishable from full resolution; `?shaftscale=1` restores it for comparison.
- Measuring this showed the overlay's GPU timestamps overstate the cost about 3× in Chromium on Apple Silicon, and jump when work is split into more passes. Forcing the shafts to 1,500 steps gives real numbers: at full resolution frames take ~34 ms against a timestamp of 102 ms. The 24-step shafts really cost ~0.5 ms at full resolution and ~0.15 ms at half, so the "6.1 ms worst case" was about 2 ms.
- From now on, GPU budget checks use frame rate under a deliberate overload (`docs/performance.md`); timestamps are only for comparing changes in one setup.

## 2026-11-28 — More muqarnas cell shapes
- Sources: al-Kāshī's 15th-century account of muqarnas, as analysed by Dold-Samplonius and Harmsen (the Takht-i Sulayman plate paper, *Muqarnas* 22, 2005, and Harmsen's thesis). His plan vocabulary: squares, rhombi, half-squares, half-rhombi, almonds (kites), jugs (quarter-octagons) and small/large bipeds (a biped is a rhombus minus an almond); each 3D cell is vertical facets standing on its plan edges under a roof.
- The cell-plan approach stays; cells are now polygons whose corners sit on the tier's lower or upper ring. Each ring has its own segment count and may be turned half a segment (`MuqarnasSpec.ring_plan`; this also covers per-tier segment counts). How neighbouring rings line up decides the cells: turned → triangles (hanging/standing, like half-squares and half-rhombi), aligned → squares, inner ring doubled → jugs, halved → inverted jugs.
- Our rings are concentric, so these are radial versions of al-Kāshī's grid elements, not copies; almonds and bipeds need plans on a true 45° grid, which is future work.
- A cell's rise is interpolated from its corners with mean value coordinates (Floater): linear along edges, so neighbours meet exactly, and valid for non-convex cells (jugs have one slightly reflex corner; Wachspress coordinates, tried first, need convexity). For triangles this is the old formula, and the default hood is byte-identical.
- Squares and jugs are hollowed upward toward their middles by a bubble that is zero on their edges; without it, neighbours rise identically along shared sides and merge into one smooth band.
- The Glass Hall's niche now uses, from the wall up: triangles, triangles, 16 squares, 8 inverted jugs, triangles, squares under the crown.

## 2026-11-28 — Sound spike: room acoustics from the layout
- `core/acoustics.py` (world-agnostic): volume and surface areas by material from the layout (floors minus carpets, wall outlines minus openings, glass in windows, niches as recesses, vaults by sampling their surface, columns), absorption coefficients per octave band (typical published values), and Sabine and Eyring reverberation times with air absorption. Rooms carry a `materials` map; the Glass Hall's columns are marble.
- The Glass Hall comes out at ~2 600 m³ with RT60 (Eyring) 6.3 s at 125 Hz falling to ~1.9 s at 1 kHz and 1.3 s at 4 kHz: boomy in the bass like any big masonry room, and the carpets roughly halve the mid-band reverberation (a test checks both).
- The impulse response is a generated diffuse tail: per-band decaying noise, independent left and right, after a pre-delay of one mean free path; written as a 16-bit stereo WAV by `build-assets` and referenced from the layout JSON (`acoustics`). A test measures it back with Schroeder integration and finds the target decay within 15 %.
- Layouts carry sound sources (`Layout.sounds`); the Glass Hall has a voice at the niche, where a reciter would stand.
- Web (`web/src/sound.ts`): the direct sound through an HRTF `PannerNode` (it fades with distance), a copy through a `ConvolverNode` with the room's impulse response (it doesn't), so walking away shifts the balance from close to roomy. The listener follows the camera. The test source is a Karplus–Strong plucked phrase in the manner of dastgāh Shur, with the koron approximated as a quarter tone flat; it's a test signal, not a performance.
- Cost: 4.4 % of a core (offline render); budget 10 % per space. `?audiocost` measures it and checks the reverb tail is there.
- Not yet: early reflections (image sources), reverb that changes between spaces, the niche's own acoustics, real instrument synthesis.

## 2026-11-28 — Spaces as one glTF
- `core/space_gltf.py` (world-agnostic) builds a whole space from its layout plus the world's meshes and textures: floors (with niche floors) and walls with every opening cut out (shapely's constrained Delaunay triangulation), placed meshes, columns as nodes sharing one mesh, carpets sharing one quad per design, glass panes as textured quads with an alpha cut-out. Named nodes, metres, y up, north = +z; the layout JSON (views, walkable area, sounds, acoustics) rides along in the scene's `extras.persian_light`.
- `build-assets` writes `persia/spaces/glass-hall.glb` (≈4 MB, mostly the 5600 px glass texture), manifest kind `space`. It's for other engines (Godot in Phase 2.1) and tools; the web viewer still builds from the layout, because its glass light needs the panes as data, not just pixels.
- Every primitive gets a material. Vertex-coloured meshes (muqarnas, vaults, columns) had none, so glTF's default applied, which is fully metallic and renders black without an environment; they now get a matte, double-sided "vertex-colour" material, also in the standalone GLBs.
- Checked with the Khronos glTF Validator (npm `gltf-validator`): 0 errors, 0 warnings for the space and every mesh GLB. Rendered in a plain three.js `GLTFLoader` scene, independent of the viewer, to catch what the viewer hides (the black meshes and an upside-down glass texture were found that way).

## 2026-11-28 — Polished stone floor
- A planar reflection (three's TSL `reflector()`), not screen-space reflections: the floor is one plane, and SSR can't reflect what is off screen, which loses the glass doors exactly when you look down at the floor. The reflector re-renders the scene from a camera mirrored below y = 0 into a half-float texture; it hides the floor's own material during that render and clips below the plane, so the carpets (1.2 cm up) don't leak in.
- `web/src/floor.ts`: `PolishedFloor` (now `ReflectiveSurface`) mixes the lit-by-glass diffuse colour (`GlassLight.lit`, split out of `material()`) with the reflection by Schlick Fresnel, F0 = 0.05: faint looking down, strong at the grazing angles across the hall. The stone isn't a mirror, so the reflection is sampled at mip level 1 (blur), and rendered at half resolution.
- `bounces: false` updates the reflection once per frame rather than once per render call, since the shafts render the scene through their own pass.
- The reflection has no light shafts in it (they're a post pass on the main view). Not noticeable so far.
- Cost: draws 12 → 21 and triangles double (the scene is drawn twice), but the real GPU cost is below what frame-rate tests resolve (< ~0.3 ms at half resolution; full resolution ~1 fps more under load). GPU timestamps were too noisy to show it at all. `?noreflect`, `?reflectscale=1` and `?polish=0.1` compare.
- All floors must lie at y = 0 for the reflection to be right; a space with steps or a sunken pool needs a reflector per level, or water as its own reflector.

## 2026-11-28 — Tiled vaults and arches
- `persia/tiles.py`: haft-rangi-style tilework as seamless textures. A Hankin pattern on a square lattice (4.8.8 at 62°) repeats over a square period; with the period a whole number of pixels, one period is the texture and it wraps without a seam. It's drawn with a period of margin all round, downsampled, and the middle cropped, so the edges filter like the middle (a test lays one repeat 2 × 2 against a 2 × 2 render). Square glazed tiles about 20 cm across show as pale joints, each with a slight variation in glaze.
- Palettes by role: what shows of each polygon's own colour is its *corners*, between the Hankin star's points; the stars, filled with the ground colour, join up into one network. Round each small square, four corners read as a four-petalled flower: rose on ivory for the vaults, ivory on rose for the arch faces, ivory on cobalt under the arches.
- UVs in metres ÷ period. On each vault, arc length along the mesh's grid lines from the crown: tiles stay close to square up the steep sides (a top-down projection would stretch them), and a star sits at every crown. Arch faces: distance from the apex and height. Soffits: one repeat across the strip (its period is the arch width), arc length along it.
- `Mesh` gained optional `uvs`. glTF allows one material per primitive, so `write_glb(mesh, path, textures)` exports each textured part as its own primitive with its texture embedded (no sampler: glTF's default wraps); the rest stay vertex-coloured. The space glTF does the same (`part_textures`), with nodes named `glass-hall-vaults/vault` and so on. Vertex colours stay as each part's average look, for renderers that ignore textures.
- The viewer uses a mesh's texture as its albedo where it has one (`texture(map)` in place of `vertexColor()`), so the coloured light falls on the tiles as on everything else.
- Not yet: floral (painted) motifs, a different design per bay, tiles on the walls' dado.

## 2026-11-28 — The courtyard
- Second space: `persia/courtyard.py`, a chahar bagh after Nasir al-Mulk's courtyard. 21.6 × 36 m, east of the Glass Hall (its west wall is the hall's glass wall, x = 6.5, ready for pl-psu.4), walls 7 m. A long raised pool on the north–south axis, a paved cross path, four planted beds in the quarters. The viewer picks a space with `?space=` or the new space picker.
- Sunlight outdoors reuses the glass light: a room can be `open_to_sky`, and its open top is exported like a window (`rooms[].sky`: a horizontal plane at wall height facing down, and its rectangle). The viewer makes it one more pane with clear "glass" and no visible mesh, so walls cast exact shadows on the paving and on each other with the same per-fragment trace. Unfiltered sun is scaled to half the glass's DIRECT (stained glass passes about half), and outdoors the sky term is 2.5× and the bounce a fixed share rather than growing with the opening's area.
- Shafts are off by default outdoors: all the air is in sunlight, so they'd be a uniform haze.
- The pool is a raised basin (water 0.12 m above the paving, rim 0.2 m), so its reflection plane is clear of the paving and no hole is cut in the floor. Its surface is the floor's reflector generalised (`ReflectiveSurface`, was `PolishedFloor`): F0 0.02, no blur, and two crossing wave trains in world space nudging where the reflection is sampled. Only polished floors (`polished_floor`, the hall's) and pools reflect; the courtyard's paving is matte, so each space has one reflection pass.
- The façades are a texture (`render_facade`): one 3.6 m bay of two storeys of pointed blind arches in cobalt frames, spandrels tiled with the vaults' pattern (centred on the bay so it stays symmetric), recesses lightened toward their foot. Every wall is an even number of bays, so bays meet the corners and the wall's middle. Walls already have UVs in metres, so `rooms[].wall_texture` plus the asset's period is all the viewer needs.
- Beds (`persia/garden.py`): seeded value noise for ground cover, a clipped hedge inside the kerb, rose bushes in crimson, pink and white. Layouts gained `pools` and `beds`; both are excluded from the walkable area, both go into the space glTF (water and rim, planting quad and kerb).
- Acoustics: an open top absorbs everything (`open`, α = 1), planting is absorbent; RT60 comes out under 1 s. A courtyard isn't a closed room, so that is only a rough guide.
- Not yet: trees (orange trees, cypresses) and their shadows; the hall's glass seen from the court; real depth in the arcades; water sound.

## 2026-11-28 — Connected spaces: vestibule, courtyard, hall
- One layout, `persia/nasir_al_mulk.py` ("Nasir al-Mulk"), walked in order: a dim vestibule (*dehliz*) north of the court on its axis, the court, and the Glass Hall through its middle orosi door, which now stands open (`GlassPanel.doors`: the arch keeps its wooden frame, the glass texture is clear there). Compression and release: from the low dark room, the first sight is the pool running away from you. The build publishes only this layout and its glTF (`spaces/nasir-al-mulk.glb`, validated); `glass_hall()` and `courtyard()` remain as parts and for tests.
- The court's west wall is the hall's glass wall seen from outside: the hall's openings mirrored into it (`mirrored()`, since that wall's u runs the other way), as kind `opening`, a plain hole that lets no light in. The glass is drawn two-sided; from outside it's dark (×0.3) instead of glowing. The wall is left plain (`plain_walls`).
- Doorways from a roofed room out to the court are `sunlit` and become clear panes in the light model, so the low winter sun comes straight through the vestibule's south door and lays one bright patch in the dark. Only the roofed side's door counts; the court is lit by its own sky.
- Each room has its own indirect light (`Room.daylight`: vestibule 0.15, hall 1, court 2.5), as zones in the shader with their own bounce and entering direction, so the hall's coloured bounce stays in the hall. A sky pane lights only points under it (a window's wall bounds its room; a sky plane doesn't). Panes test only the columns in their own room.
- Eye adaptation: exposure eases to 1/√daylight of the room you're in, in 0.8 s toward bright and 3 s toward dark. Brightness therefore goes as √daylight: the vestibule still reads dark, the court dazzles for a moment on arrival, then settles. `?noadapt` holds it at 1.
- Wall UVs now start at the wall's end, so a repeating façade begins with a bay; the court is 7 bays wide so a bay, and its arch, is centred on the axis: that arch is the vestibule door.
- Shafts trace glass and doorways but not open sky. Every pane they trace multiplies their cost, which shows under heavy settings (frames drop at 80–100 full-resolution steps, against ~170 for the hall alone); at the default (24 steps, half resolution) the frame stays around 3–4 ms real.
- Not yet: reverb per space (one IR, the hall's, for now; pl-tv7.6), streaming spaces in and out (pl-tv7.4), the court's east wall shading the hall's glass (sun outside a room is unobstructed).

## 2026-11-28 — The dome chamber
- Fourth space, south of the court on its axis (opposite the vestibule): a 10 m square room with a dome on pendentives over a drum of sixteen stained-glass windows (`persia/nasir_al_mulk.py`, geometry in `core/dome.py`, mesh in `persia/dome.py`). One sphere of radius a√2 centred at the springing gives the walls' semicircular tops, the pendentives, and the circle of radius a at spring + a where the drum stands. Walls spring at 4 m, drum 9–11.4 m, crown 16.4 m. The dome is tiled with the vaults' pattern in 16 gores (one per window), so it narrows to the crown; the drum is plaster, the pendentives rose.
- The ring of windows is one "drum pane" in the light model: a ray from inside toward the sun leaves the cylinder at one point, whose angle and height index one glass texture holding all sixteen windows (the drum unrolled, rendered by the ordinary glass renderer from a `GlassPanel` whose x runs round the drum). One lookup for the whole ring; shafts and bounce include it. It only lights points in the chamber's square.
- Physically, the drum's light can't reach the floor in December (Shiraz's winter noon sun is ~37°; the far side of a 10 m floor needs ≥ ~40° from 9 m up): in winter the window images land on the pendentives and walls, from spring to autumn they come down onto the floor and sweep across it. Kept as is.
- Fixes found on the way: the court's open-sky plane and the room zones both have walls lying exactly on their edges, which lit a line along the chamber's north wall at the court's wall height (7 m), where the trace to the sky plane is near zero length. Room tests for surfaces now use a point 5 cm along the surface's normal, into the room it faces (`intoRoom`). The core now cuts and triangulates every wall (shapely, constrained Delaunay) and exports the triangles (`walls[].mesh`), since doorways that reach the floor make holes touching the outline; domed walls' arches lap 10 cm under the pendentives.
- Not yet: the drum's glass in the space glTF (the holes are there, the glass ring is drawn by the viewer), a picker for the drum's glass (pl-37w), a separate reverb for the dome (pl-tv7.6).

## 2026-11-28 — The iwan round the muqarnas hood
- `persia/iwan.py` builds what the hood needs to stand in a space: a tympanum (the tiled face between the hood's stepped opening and the iwan's arch, at the opening's plane), a pointed barrel vault on plaster jambs running forward `depth` (3 m), the pishtaq (a tall tiled frame, 1.2 m either side of the arch, rising 1.8 m above its apex and so above the roof) with the arch cut through its thickness as a cobalt reveal, and a plain brick block behind and over the whole, so it can be seen from outside.
- The arch has the hood's span, and its springing height comes from the hood's opening outline: the lowest that clears every step by 15 cm (3.72 m for the hall's hood, apex 6.40 m). Tested against three hood specs.
- Same coordinates and placement as the hood (plan, opening toward +y); a separate asset (`iwan/muqarnas-iwan.glb`, validated), placed by the iwan space below. Tiled parts reuse the tile designs (rose vault and tympanum, rose-arch pishtaq, cobalt reveal tiled continuously down the jambs).
- Checked by placing it in the court temporarily; not kept.
- Not yet: an alfiz (cobalt frame) and inscription band on the pishtaq; muqarnas brackets at the springing.

## 2026-11-28 — The iwan space
- The iwan stands on the court's east wall, on its cross axis, opening west: across the pool from the hall's open orosi, so the morning belongs to the hall and the afternoon sun goes deep into the iwan. Its pishtaq is widened to two façade bays (frame 1.6 m), so the arcade bays either side stay whole, stands its 0.5 m proud of the arcades, and rises 1.2 m above them; the vault and hood sit behind the court wall, the block's roof level with it.
- The iwan is a room (`Room.shell`): a floor from the court wall to the hood's mouth with its own light (daylight 2.0, between hall and court), a door (the arch, cut through the court wall) and the hood as a niche at the back, so walking, the niche floor, the sunlit door and the daylight zone all come from the existing machinery. Its walls and roof are the iwan mesh; renderers and the space glTF draw only its floor. The pishtaq's wings are layout obstacles.
- Light: the sun comes in through the arch as through any doorway to the sky. New for every doorway out to a sunlit court: it also passes a share (half) of the court's bounce, whichever way the sun is, so a west-facing iwan isn't dark all morning (`Pane.doorway`, `COURT_FILL`). Daylight zones now take in a room's niches; until now the hall's niche, outside the hall's box, had no bounce at all.
- The hood mesh is placed twice (hall, iwan); the space glTF stores it once, with a second node `muqarnas-niche#2`.
- Cost: no measurable change (frames still first drop at 80–100 full-resolution shaft steps).
- Not yet: doorways light through their bounding rectangle, not their arch (pl-w3c); the pishtaq casts no shadow on the paving (only the court's walls do, through the sky plane's edges); its alfiz and inscription band.

## 2026-11-28 — The hammam
- A hot hall after the Vakil bath in Shiraz, 3 m below ground: 3 × 3 bays of 3.6 m on four spiral-fluted stone columns, whitewashed plaster vaults, each pierced at the crown by an eight-pointed star of pale glass. The qanat's water enters through the north wall in a channel down the central aisle to a pool under the middle oculus. It hangs off the vestibule's east wall by a straight 17-riser stair, so the walk now has a third kind of light: down from the dim vestibule into a dark hall where the only daylight is a few star-shaped patches moving over plaster, columns and water. In winter they stay high on the walls; at summer noon they reach the floor and the pool.
- Rooms have a `level` (floor height); wall coordinates stay relative to their room's floor, so doors, walls and the walkable plan didn't change. A `Stair` room's floor climbs from one end wall to the other between landings; its walls reach a sloping soffit, and its treads, risers and soffit are one generated mesh (`core.stairs`). The walker follows the floor (`Layout.floor_at`, `floorHeight` in the viewer). Columns and pools have a `base`; the viewer keeps one reflection plane per water level.
- Oculi are a `Skylight`: one horizontal glass plane at the crowns whose texture is clear outside the stars, so nine oculi cost one pane, exactly like a window panel. The vaults are meshed in rings round each star (`build_vaults(oculus=…)`), so the hole's edge is exact and lies level at the glass.
- Every pane now lights only the room it opens into (its daylight zone). Nothing stops a ray but columns, so without this the sun could reach the hammam through the vestibule's doorway, through solid ground.
- Doorways between two roofed rooms pass half of each room's bounce to the other (`DOOR_RELAY`). A room with no daylight openings of its own (the stair) takes its light's direction from them, from the brighter side, so its treads and risers read; flat light alone left it a featureless dark.
- Vaulted walls now rise 5 cm (`VAULT_LAP`) above the arches where they meet the vaults: the two sample the arch at different points, and the hammam's bright exterior showed the hairline slit between them, as the dome's pendentives once did.
- Light shafts trace only the panes (and test only the columns) of the room each sample is in (pl-3ci). Shafts sample the glass at a fixed mip level, which may sit in a branch; surfaces can't, so they still test every pane. The extra pane alone had cost a quarter of the frame budget at heavy shaft settings; with this the connected world is cheaper than before the hammam.
- Not yet: the hammam's own acoustics (pl-tv7.6), steam, and the bath's other halls (the cold hall, the bent entrance that keeps the heat in).

## 2026-11-28 — The first playable
- A separate layout (`first-playable`) so the world itself is unchanged: the connected spaces with the hall's southernmost orosi arch split off its glass panel as its own pane. Its glass is the shards of the target design set in dark glass. Every candidate (4 symmetries × 4 contact angles, 10° apart) is pre-rendered with the shards in place, so a wrong choice shows where it fails to meet them. They are 100 px/m textures of one arch (~300 × 540 px), so 16 cost little; the hall keeps one panel texture with that arch left clear.
- `core/sunlight.py`: the viewer's sun and its per-pixel light test (wall plane, opening outline, columns) in Python. The puzzle's test proves the panel is lit through the restored arch only on winter mornings (about 7:30–7:55 at the solstice), and not at the start time. The viewer runs the same test on the CPU each time the sun moves (`puzzle.ts`, `litThrough`).
- The hidden panel shows only where that pane's light falls (`GlassLight.throughPane`), and only once the window is restored. In the beam it takes its own colours, like gilding, so it reads against the window's coloured patterns.
- The arch was chosen by search: the middle-south arches' light on the west wall falls in the niche or behind columns; the southernmost lights the wall just south of the niche.
- Not yet: a real astrolabe (the time and date sliders stand in), a real inscription (needs a source and a reviewer), the "way opens" doing anything beyond a message.

## 2026-11-29 — The kaleidoscope
- The player's design for the glass verb: a kaleidoscope found in the hammam repairs the broken window, but only while the sun is on its shards. Decided with the player: it lies on the hammam pool's rim; instruments may be carried but keys never (the concept's rule changed); it works whenever the sun is on the glass (east glass: mornings); using it is a view through the eyepiece.
- The eyepiece is drawn on a 2D canvas over the scene, as kaleidoscopes are drawn: a 180°/n wedge of the glass at the aim point, repeated 2n times with every other copy mirrored. Its source is the candidate design for the current settings with the shards set in (the same 16 textures as the first version), so a wrong angle breaks the image where a shard is. The window itself changes only when the settings are right: the repair is the reward. The angle is continuous, and its nearest candidate counts, so within 5° of the right angle is right.
- "Sun on the shards" means the sun in front of the east glass and over 4° up (where the viewer's sun strength passes one half): `first_playable.sun_on_shards`, tested for three seasons.
- The walker pauses while the eyepiece is up, so dragging turns the angle instead of the view.
- Not yet: a cue that the shards are where to look; the astrolabe as a found instrument; the pickup is a proximity prompt, not a hand.

## 2026-11-29 — The empty broken window
- The player's change: the broken arch is open (the court seen through it), its shards on the floor at its foot. Its pane's glass is a clear texture over the arch's exact shape, never drawn, so unfiltered sunlight comes through exactly where the opening is (sRGB 188, which is linear 0.5, the share open sky gets). It stays a window opening, so it isn't walkable.
- The shards are smaller (about half a metre across) and lie whole on the floor, each moved and turned (`SHARD_FLOOR`), in the strip just inside the arch where the sun through it falls on mornings: placed by mapping that strip with the light test for three seasons. One floor texture cuts them from the target design; a point on a floor shard maps back to where it was in the arch, and the kaleidoscope reads the pattern there.
- "Sun on the shards" is now the light test itself, through the empty arch onto the shard aimed at (`shard_lit`), in the core and the viewer.
- For checking in the dev server, the puzzle, camera and walker are on `window` (`__puzzle`, `__camera`, `__walker`); production builds leave them out.

## 2026-11-29 — Fidelity spike: the web with baked bounce beats Unreal on this Mac
**Result** (write-up: [`fidelity/README.md`](fidelity/README.md)): on the M2 Pro, Unreal's Lumen gives bounce for free but can't colour sunlight through glass without hardware ray tracing, and runs at ~48 fps; the web viewer keeps its exact coloured patches, and indirect light baked from Cycles into probes makes it read like the path tracer for under ~1 ms. Recommendation: keep the plan (web, then Godot for Phase 2 with the glass trace and probes, Unreal in Phase 3). **Decided by the owner: keep the plan** (see "Decided: the engine, the Phase 1 gate, branching as a Book"). Not tested: Godot, a full day of bakes, generated materials. The log of how we got there:

- Both comparison renderers take what the core already exports (the space glTF and the layout's named views) and the same sun formula, so all three render the same scene from the same view at the same hour and date. `blender/reference_render.py` path-traces a view in Cycles (stained glass as transparent glass tinted by its texture). `unreal/` is a Blueprint-only Unreal 5.8 project whose content is generated: `Scripts/explore.py` imports the glTF with Interchange (axes: Unreal = (x, z, y) × 100 cm), `Scripts/render_view.py` sets sun, sky, camera and a fixed exposure and takes a screenshot. Unreal's generated folders are ignored.
- First finding, from the Cycles reference: at 9:30 on 21 Dec the court's south wall and the dome chamber shade most of the Glass Hall's east glass. The web viewer's light test lets nothing outside a room block the sun, so it draws coloured patches there that couldn't exist (pl-blr). Part of the gap to the fidelity we want is correctness, not lighting technique.
- Unblocked (Xcode's Metal Toolchain installed). Unreal renders through Movie Render Queue (`unreal/Scripts/render_mrq.py`): an editor screenshot catches the imported materials while their shaders still compile (Unreal draws its world-grid placeholder meanwhile; recompiling the glTF master material from Python doesn't wait), while the render queue warms up and waits. It needs the editor kept open (`-ExecCmds="py …"`: `-ExecutePythonScript` closes it a few frames after the script returns) and quits from the queue's own finished callback.
- First like-for-like comparison, Glass view, 9:30 on 21 Dec (`docs/fidelity/glass-view-2026-11-29.jpg`; exposures not yet matched). Web: brightest and most saturated; glass drawn unlit so it glows; bounce is a flat term, so vaults and side walls are evenly dark. Cycles: the truth: with the court's buildings shading the glass, little coloured light gets in and the open door does most of the lighting. Unreal Lumen: soft, believable bounce for free (vaults and walls lit from floor and door), but the glTF's cut-out glass imports opaque, so no coloured sun comes through at all, the project's central effect. Next: matched exposures, Unreal translucent stained glass (and whether its coloured shadows work without hardware ray tracing on this Mac), then the web's baked bounce.
- Exposures: the sunlit court through the open door already reads alike in all three (web 0.21, Cycles 0.21, Unreal 0.28 linear; Unreal set 0.4 stop darker). Inside the hall they differ: Cycles' vaults sit about 5 stops below the court, Unreal's about 0.7, the web's about 1. Real interiors are several stops darker than sunlit outdoors, so both real-time renderers over-light the hall, but check Cycles' sky strength before leaning on the number.
- The deciding comparison, 8:00 on 21 June, when the sun is on the glass (`docs/fidelity/glass-view-june-morning.jpg`): Cycles throws coloured patches from the stained glass across the carpets; the web viewer throws the same patches in nearly the same pattern (its exact per-pixel trace holds up against the path tracer); Unreal, with the glass made translucent (`unreal/Scripts/stained_glass.py`), throws white ones. Its shadows ignore a translucent surface's colour unless hardware ray tracing is on, and this M2 Pro has none in Unreal (`raytracing=0`). So on this Mac Unreal gives the bounce for free and loses the project's central effect; the web keeps the effect and lacks the bounce.
- Unreal's real-time cost, same scene (8:00, 21 June, translucent glass), game mode at 1180×888 with Epic scalability defaults, vsync off, CSV profiler over 1,200 frames: GPU-bound at a median 21 ms a frame (about 48 fps; p95 23 ms; game thread 1 ms). The web viewer holds its 60 fps cap in its default views on the same M2 Pro, so the web is not the slower path here, though the two aren't drawing the same thing (Lumen's bounce versus the web's per-pixel glass trace) and Unreal's quality settings are untuned. Launch: `UnrealEditor PersianLight.uproject /Game/Spike/Space -game -windowed -ResX=1180 -ResY=888 -csvCaptureFrames=1200 -ExecCmds="r.VSync 0,t.MaxFPS 0"`; the CSV lands in `~/Library/Application Support/Epic/UnrealEngine/5.8/Saved/Profiling/CSV/`, and the game doesn't quit on its own afterwards.
- Baked bounce on the web (`docs/fidelity/glass-view-june-baked.jpg`): `blender/bake_bounce.py` path-traces the hall's indirect light into a grid of probes, 0.5 m apart, each holding the light from six directions (an ambient cube; probes rather than lightmaps because the viewer builds its rooms from the layout, not from the space glTF, and probes light any geometry by position and normal). It bakes all light minus the sun's direct light, which the viewer already traces exactly. `?bake=hall-jun21-0800` uses it in the hall's zone in place of the flat terms, scaled as the direct light is so Cycles' bounce-to-sun ratio holds. Result: the web view now reads like Cycles (dark side walls and column, bounce on the vaults, the floor's contrast), keeps the exact coloured patches Unreal can't make here, and costs under about 1 ms. 21,840 probes bake in 37 s. Open: a bake holds one moment, so a day needs several bakes blended by sun position (probably per hour per season, and per room); the glass itself is still drawn unlit and glows; probes 0.5 m apart can leak at thin walls (none seen in the hall).

## 2026-11-30 — Generated surfaces: plaster and paving
The films showed the remaining gap is surfaces, not light: walls and floors were flat colour. `core/materials.py` generates seamless textures from noise shaped in frequency space (a discrete Fourier transform wraps exactly, so no seams): **lime plaster** with soft trowel mottling a hand's breadth to an arm's length across, warmer and cooler by turns, over a fine grain; and **stone paving**, 0.6 m slabs each with its own shade and clouding, darker grout, edges a little worn. The space glTF gives walls, floors and ceilings UVs in metres, so they repeat at true scale (plaster every 2 m, paving every 2.4 m), and the textures' averages match the old plain colours, so the baked light still holds. Godot, Cycles and the bakes all read it: the court now reads as paved stone with ashlar walls. **Glaze** (same day): the tiles already varied tile by tile; now the glaze also pools unevenly within a tile (soft, seamless noise, ±3%) and is crazed with hairline cracks (the edges of a seamless Voronoi pattern, about 14 islands to a tile, 7% darker along a crack), made for one period and repeated so the textures still wrap. From the floor it's texture rather than detail. Its random seed is a checksum of the design: seeding from Python's `hash()` first made each build's cracks different (string hashing changes from run to run), which a test now guards. **Chips and grime** (same day): here and there a tile has lost a small flake of glaze at a corner, showing the clay body (12% of corners, seeded from the design). Dirt is the renderer's, since it follows the light: Godot's surface shader darkens a surface up to 18% where the baked light is dimmest (corners, window reveals, under vaults) and faintly along the foot of every wall. Subtle by design: about 1% of the Glass view's pixels change noticeably. The web viewer's rooms, which build their own surfaces, are still flat (filed).

## 2026-11-30 — Films: Godot at its best, and Cycles for hero shots
For the most beautiful video we can make on this Mac (Unreal is out: no coloured light through glass without hardware ray tracing, and its path tracer needs it too):
- **Godot, `--quality high`** (`world.gd`): supersampled 2× each way, an 8192-pixel shadow map with the softest filter and the sun's 0.53° disc, ambient occlusion, a little bloom, a finer fog grid. The 81-second tour at 1080p rendered in well under an hour.
- **Cycles, `blender/render_tour.py`**: the same tour file's views, walks, pans, sun and exposures, path-traced (48 samples, the denoiser, the scene kept built between frames), resumable frame by frame. About 45 s a frame at 1080p on the M2 Pro; five hero shots (36 s, 864 frames) take about 10–11 hours. The plain path-traced frame is the most beautiful image of the hall yet: warm bounce on vaults and columns, soft luminous patches.
- **No haze in Cycles:** a volumetric box over each roofed room, even very thin (density 0.004), turned the hall milky and blue, scattering the sky as much as the sun. Shafts there would want the haze confined to the sunbeams.
- **An ambient soundtrack** (`prototypes/music/nava_ambient.py`): the same mode as `nava.py`, as slow drones in detuned pairs, a breathy ney-like voice gliding between long notes, and sparse santur strokes into a long haze, its level following the tour's shots.

## 2026-11-30 — The hub's shadow lamp, a first spike
Plan next action 6, in Godot (`godot/hub.tscn`; `Godot --path godot res://hub.tscn`, Q and E turn the shade): a grey-box room at night, a low table, and one small lamp in a glazed, pierced shade. The shade is not geometry: as the windows' glass does for the sun, each surface follows the ray from the lamp, finds where it leaves the shade's cylinder, and reads the pattern there (`lamp_light.gdshader`): the glass colours the light, the lead throws its lines, and the open top and bottom let plain light out (a warm circle on the ceiling). The lamp's own shadow map does the room (the table's shadow on the floor). The pattern is the core's, rendered bare for the first time (`render_pattern`, the asset `shade-8fold-isfahan`). It works at once and is the most striking image yet: the eight-fold stars cover the walls in green and amber where warm light passes blue and turquoise glass (`docs/hub/shadow-lamp-spike.jpg`). Next: the wall becoming the passage when the projected pattern completes (filed).
- **The gate** (same day): the back wall is inlaid with the pattern's lead lines exactly as the shade throws them at one turn (the inlay is drawn from the same pattern, so it's right by construction). Turned anywhere else, the thrown lines and the inlaid ones cross in a double pattern; within 1.5° they coincide, each cell fills with coloured light and the mosaic completes (`docs/hub/gate-before-after.jpg`). The wall then brightens to gold-white over three seconds and the scene changes to Persia, arriving in the Glass Hall (`world.gd` takes its start view from the gate). Nothing tells the player what to do but one line, "Q and E turn the lamp's shade". The pattern repeats round the shade, so more than one turn completes it; whether that matters, and whether lining up feels like the Glass Hall's "light completes the pattern" moment, is for a play-test.

## 2026-11-30 — Godot: lit glass, reflections and light shafts
The web's remaining extras, each done the way Godot makes easiest:
- **Lit glass** (`glass.gdshader`): the pane shows the screen behind each pixel (the court, the sky, the buildings in sun or shade, already drawn) through the glass's colour, which is how the path tracer treats glass. It needs no model of the outside: the iwan's dark opening shows through the right-hand window as it does in Cycles, which the web's box model can't do. The glass casts no shadow; the sun through it is coloured by the surfaces' shader as before.
- **Reflections:** Godot's screen-space reflections, with water near a mirror (roughness 0.03) and the layout's polished floors glossy (0.12); everything else stays matte.
- **Light shafts** (`light_shafts.gdshader`): each roofed room's air is a thin fog that Godot's volumetric fog lights with the sun and its shadow map; a fog shader gives the air the glass's colour at each point (the tint shared with the surfaces through `glass_light.gdshaderinc`), so the haze is coloured where the sun came through glass and white through an open door. No sky in the fog, forward scattering, and a finer fog grid (128 cells each way). It reads as a glow along the window wall more than as crisp beams; crisper beams would want more tuning.
With the fog on, the flat background colour came out squared (the sky far too dark: in linear light, red 0.107 became 0.011), whatever the fog's sky setting; the background is now a uniform sky resource of the same colour, which the fog leaves alone. Cost, all together: 6.1 ms a frame at 1180 × 888 (163 fps). Against Cycles the room's light is unchanged (wall 0.030 of the sun patch in both); the fog dims the sun patch about 16%, as hazy air does.

## 2026-11-29 — Baked light is the web's default
On the owner's word, after seeing Godot with the bakes beside the web without: the web viewer now loads a space's baked indirect light by default (its own bake, or the one its layout names: the first playable's rooms are the connected spaces', so its layout says `"bake": "nasir-al-mulk"`). `?nobake` shows the flat terms, `?bake=<name>` another bake; a space with no bake built falls back to the flat terms quietly. It costs 7.7 MB more to load. The web's remaining extras over Godot (light shafts, reflections, glass lit by what's behind it) go to Godot next (filed). Recording a video from Godot: Godot's `--write-movie` froze (macOS stops drawing a window that isn't visible, and the writer kept the last image), so a tour records itself instead: `-- --tour <file> --frames_dir <dir>` with `--fixed-fps 30` forces each frame's draw and saves it (`godot/README.md`).

## 2026-11-29 — The day in Godot (2.2b)
In the walkable scene, `[` and `]` move the hour, `,` and `.` the date, `P` plays the day; a label shows the time. The bakes blend on the GPU here, not on the CPU as on the web: each bake (a moment, or the sky) is built once at load into one 3D texture, the rooms' atlas with its six directions stacked in depth, so the shader blends the three nearest moments and the sky by four weights, and moving the sun only changes those (GDScript is too slow to re-blend 220,000 values as the sun sweeps). The result matches the CPU blend to one level in 255. Playing the day showed the sun leaking through the Glass Hall's vaults once it climbed above the window wall: Godot culls a shadow caster's back faces, and the vault's faces point down into the hall. Every mesh now casts shadows from both sides; the 8:00 comparison with Cycles is unchanged.

## 2026-11-29 — Walking the space in Godot (2.2a)
`Godot --path godot` now opens a walkable scene (`main.tscn`, `world.gd`): the space built as the renders build it (the shared code moved to `space.gd`; the renders are pixel-identical after the move) and a first-person walker (`walker.gd`) ported from the web's: eye at 1.6 m, 1.6 m/s (Shift ×2.2), collision as a 2D test against the layout's walkable polygons with the same sliding, and the floor's height from its room, so the stair to the hammam descends from 0 to −3 m. Milestone 2.2 continues with the day (time and date, pl-s35.4) and the first playable's puzzle (pl-s35.5, after the fresh play-test). Usage: `godot/README.md`.

## 2026-11-29 — The black window wall was Cycles', and the three renderers agree
The space glTF put a room's wall in the same plane as its neighbour's (the hall's window wall and the court's west wall, back to back at x = 6.5). Shading a point on one, Cycles' shadow rays hit the other at no distance, so the wall came out black: every Cycles reference until now showed the Glass Hall's window wall and piers black, and the bakes saw them black too. Fixed in `space_gltf.py`: walls stand 1 cm inside their room (`WALL_INSET`); assets, the Cycles reference and the bakes redone. Measured untoned against a patch of direct sun, the three renderers now agree within about 1.2–1.4× (wall 0.035 Godot, 0.027 web, 0.030 Cycles; vault 0.035, 0.040, 0.030): `docs/fidelity/three-renderers-agree.jpg`.
**What this corrects:** the earlier comparisons read Cycles' "dark side walls" as the truth (the fidelity spike's images, "Baked bounce on the web", "Compare light in linear"), and the web's bakes were judged against them. Those walls were the artifact; with it gone, Cycles lights the window wall from the sunlit floor as the others do. The spike's deciding finding (coloured sun through glass: the web and Godot yes, Unreal on this Mac no) doesn't depend on it.

## 2026-11-29 — The bake's units: E/π
The bakes hold Cycles' diffuse light without colour, which is **E/π**, the factor that multiplies a surface's albedo, not the irradiance E: an upward probe under the court's open sky reads 0.44, the sky's radiance (its irradiance is about 1.5). Both renderers had taken it as E. Fixed: Godot uses the probes as they are (its sun gives radiance albedo·E/π too); the web multiplies by π × DIRECT × SKY_SUN / the bake's W/m² (unobstructed sun lights a white surface DIRECT × SKY_SUN here), 1.57× more than before. Godot and the web now agree on the same probes (the sunlit patch 0.114 in both, the vault 0.032 and 0.036 of it). Measured against Cycles by a patch of direct sun on the floor (a better reference than the sky-lit court, since each renderer models the sky its own way), both now read brighter than the path tracer: the vault about 1.5×, the dark walls beside the windows 4–7× (filed). The web's interiors are correspondingly brighter with `?bake`.

## 2026-11-29 — Godot spike (2.1): coloured light through glass, and the probes
`godot/` is a minimal Godot 4.7 project whose `render.gd` loads the core's space glTF at runtime (`GLTFDocument`: no editor import, the same axes) and renders a layout view with the same sun, sky and camera (`Godot --path godot --script render.gd -- --glb … --layout … --view glass --hour 8 --day 172 --out … [--bake nasir-al-mulk] [--native] [--fps]`).
- **Godot's own lighting colours nothing:** the translucent glass casts no shadow, so the sun's patches are white, as with Lumen without ray tracing.
- **The fix is lighter than a port of the web's light model.** Godot has real shadow maps, which already stop the sun at walls, columns and the court's buildings, through the openings cut in the walls. `space.gdshader` replaces every opaque surface's material and only adds the colour: in `light()`, the ray toward the sun crosses a window's plane (or leaves the dome's drum) and the glass there tints the light. No room zones are needed: a point the window can't light is in a wall's shadow anyway. The patches come out coloured where Cycles' are, white through the open door.
- **The Blender probes load as they do on the web:** the same manifest and blend by sun direction, six 3D atlases, the room chosen per pixel, added as emission (Godot's ambient off; outdoors, the sky's light by how much sky a surface faces). Measured untoned against Cycles (court 0.051 against 0.062), the hall reads like the path tracer, though not yet as close as the web: vault 0.023 of the court (web 0.044, Cycles 0.049), wall 0.030 (Cycles 0.014). The difference between two renderers fed the same probes is a bug to find, not a limit (filed).
- **Cost:** 6.9 ms a frame (145 fps) at 1180 × 888 on the M2 Pro with the shader and probes; Godot's native lighting 1.8 ms; Unreal 21 ms. **Effort:** an afternoon, against most of a day for Unreal; renders in about 10 s a view.
Comparison: `docs/fidelity/godot-glass-view.jpg`. Not yet in Godot: lit glass (the panes are drawn unlit), light shafts, reflections, the walker, sound.

## 2026-11-29 — Decided: the engine, the Phase 1 gate, branching as a Book
By the owner, on the evidence of the fidelity spike and the branching prototype:
- **Engine:** keep the plan. The web now; **Godot for Phase 2**, carrying over the per-pixel glass trace and the probes baked in Blender; **Unreal stays Phase 3**, worth revisiting only with hardware ray tracing in the setup (an M3-or-later Mac or a strong PC), where coloured light through translucent glass should work. Milestone 2.1's first job: coloured sun through glass in Godot (expected: by our own shader, as on the web, since its SDFGI shadows ignore a surface's colour like Lumen without ray tracing), then the probes. (`docs/fidelity/README.md`.)
- **Phase 1 is done.** The exit gate's criteria are met (connected spaces at 60 fps, three pattern families, clean glTF, the game concept written); the concept's confirmation by play-testing carries into Phase 2 as the fresh play-tests of the first playable and the branching prototype.
- **Branching lives in a Book in the hub** to start, possibly with endings that open doors in the real world. The hand-made spaces of Persia stay hand-made; the generated rooms' "ordinary" cost is paid only inside the Book.

## 2026-11-29 — Compare light in linear, and the drum's glass
**Measuring.** Blender renders through AgX by default and the viewer through ACES: two different tone curves, so the ratio of a dark wall to the sunlit court measured on the images isn't the ratio of their light. Comparisons with Cycles are now made untoned: `blender/reference_render.py --standard --exposure -2` and the viewer's `?tonemap=none&exposure=-2&noadapt` (without `noadapt` the eyes' adaptation overrides the exposure); the sunlit court then reads the same in both (0.059 against 0.062), which checks the overall scale. Measured that way, the bakes hold up: the hall's vault is 0.044 of the court against Cycles' 0.049 (the flat terms: 0.54); the dome chamber's wall 0.011 against 0.035 and its pendentive 0.0085 against 0.017 (flat: 0.099 and 0.116). The refill of probes outside a room is right (without it the vault reads 0.061). Toned comparisons made earlier (the windows' 0.36 against 0.38 in "Lit stained glass", the vault ratios while debugging) were taken within one image each, but across two tone curves; treat them as rough.
**The drum's glass.** The space glTF left a dome's drum windows open, so path tracers (Cycles, the bakes) let clear sunlight in where the viewer draws stained glass. `space_gltf.py` now writes the drum's glass as one textured, alpha-masked ring just inside it, wrapped as the viewer wraps it (`<room>-drum-glass`); the bakes were redone with it.

## 2026-11-29 — Every roofed room baked
All six roofed rooms (vestibule, stair, hammam, iwan, hall, dome chamber) now have baked indirect light, `?bake=nasir-al-mulk` (`blender/bake_bounce.py`, default every roofed room, 0.75 m: 12,300 probes, 17 moments plus one sky bake, 7.7 MB, under 3 minutes). Four changes made that work:
- **One atlas.** Six textures per room would pass WebGPU's 16 per shader stage, so the rooms share six: each room's grid sits at an offset in an atlas (stacked along the axis that keeps it smallest), and the shader picks the room per pixel by its zone and height range, then makes the same six lookups, clamped to that room's cells. The files hold only the probes; the viewer places them in the atlas at load.
- **Sky apart from sun.** The sky's light is baked once (it's the same at every hour) and the sun's bounce per moment; the viewer scales the sun's part by the sun's strength and the sky's by daylight. Before, a baked room went dark at dusk with the sky still light.
- **Probes outside their room.** A room's box reaches above its vaults and beyond a dome's curve; probes there saw the sky and the sunlit court and leaked it into the vaults (the hammam's vaults lit in bright patches). Each probe now casts six rays before baking; one that meets the backs of faces (a back, and backs + ½ misses ≥ 2) is outside, and takes the mean of its inside neighbours, ring by ring. 1,567 of 12,300 are outside, most above the hall's vaults and in the dome's corners.
- **0.75 m, not 0.5 m.** The hall looks the same at either (`docs/fidelity/rooms-baked.jpg`), for a third of the probes.
Checked against Cycles at 10:00 on 21 June in the hammam (now dim throughout, like Cycles, a little darker) and the dome chamber (darker than Cycles, whose drum windows are clear glass in the reference render: the reference needs fixing there before the chamber can be judged). "Play the day" holds 60 fps in the hall and the hammam, with or without bakes; a grid's blend 0.4–0.6 ms. Open: September still uses the March bakes; the open court isn't baked (its flat term stands); the reference renderer's drum glass.

## 2026-11-29 — Bounce across the day
One bake was one moment; now there are 17 for the hall, every 2 hours on 20 March, 21 June and 21 December (sun above ~3°), baked in one Blender run (`blender/bake_bounce.py --moments "80,172,355@6-18/2"`, a manifest plus a file per moment, 17 MB). The viewer weights each bake by how near its sun's direction is to the sun's, `(1 − angle/30°)²`, and blends them on the CPU into the same six textures, so the shader is unchanged and stays within WebGPU's 16 textures per stage; a re-blend waits until a weight moves 1 %, then does one grid a frame (0.7–0.9 ms each once warm). "Play the day" holds 60 fps, with and without it. Checked at two moments no bake holds, against Cycles (`docs/fidelity/glass-view-blended-bakes.jpg`): 9:00 on 21 June (half 8:00, half 10:00) and 9:00 on 30 April (both days' 8:00 and 10:00, leaning to June): both read like the path tracer, as the single bake did at its own moment. Open: at dusk and dawn the bake scales with the sun's strength, so the hall goes dark while the sky is still light; September uses the March bakes; other rooms aren't baked yet; 17 MB per room wants a coarser grid or compression before shipping.

## 2026-11-29 — Lit stained glass
The glass was drawn unlit, each pane one brightness, so it glowed evenly. Now it shows the light behind it, per pixel (`Pane.lightGlass` in `glassLight.ts`): the view ray past the glass meets the nearest building box or the ground, lit by a share of the sky plus the sun if that face turns to it and no other building shades it, or else the open sky; plus a little sun scattering in the glass where the sun reaches the pane. It reuses the building boxes and slab tests that cast building shadows. Checked against Cycles at 9:30 on 21 Dec: the left window (behind it, the court's east wall in shade) is now 0.36 of the right's brightness (the north wall in sun), against 0.38 in Cycles; before, 0.93. Not modelled: openings in a building's face, so the iwan's deep, dark arch reads as a lit wall (Cycles' dark block in the right-hand window). Cost within noise: 27 fps either way under the shaft load test, so at most ~1.3 ms, and only on glass pixels.

## 2026-11-29 — Buildings shade windows across a court
- The light test stopped only at columns: sun outside a room went unobstructed, so the Glass Hall's southern glass caught winter-morning sun that the court's south wall and the dome chamber block (found by the Cycles reference, pl-ocm). Now the core exports each room's mass as boxes (`Layout.massing`): a roofed room's footprint up to its height; a dome chamber as a square up to the drum, the drum and the dome (three boxes); a court's walls as 0.3 m slabs outside it; and extra solids (the iwan's pishtaq). A ray toward the sun is blocked by a box only if it's still inside it after leaving the room through the pane, so the room's own box, and the court wall that is the room's window wall, never count.
- Same test in the core (`core/sunlight.solid_blocks`), the shaders (`solidClear`, a slab test) and the puzzle's CPU check. Each pane gets the boxes that stand at least partly outside its wall; each frame the CPU switches on only those its room could reach, swept toward the sun (`sweepReaches`), so most are off at any hour.
- The first playable had to move: through the southernmost window there's no sun at all from mid-November to the solstice. It now uses the second window south of the open door; the panel is on the west wall just north of the niche, lit mid-January to mid-February at about 7:25-8:00; and the playable opens on 1 February at 9:30. That morning the shards are sunlit about 7:50-8:50 and 10:25-11:30, with the dome chamber's shadow passing over them between (the 9:30 start is in it), and the panel is lit about 7:20-8:00: both steps fit one morning, and the repair needs the clock too.
- Cost: no change at default settings (60 fps in the Glass, Pool and Muqarnas views). Under overload (full-resolution shafts) the box tests show: Glass view 39 → 32 fps at 100 steps, Pool view 60 → 50 at 130 (`?nobuildings` gives back the old numbers exactly). Branching the tests by room and by on/off made no difference.

## 2026-11-29 — Audience: for Will first, then friends and family, then perhaps a wider audience
- The game is made for its author first. Depth is allowed: meter, the crystallographic restriction and girih subdivision can be as rigorous as is satisfying. The test for a puzzle is "do I love solving and building this?"; there is no deadline.
- Close friends and family come second, and they are the fresh play-testers the discoverability problem needs. Design for a curious, intelligent player with no background in Persian art or geometry.
- **Layering, not easing,** is the design rule: the main path through each day stays approachable and taught by the world; optional hints live in the hub's notebook, never forced; the rare endings (the quasicrystal room, the Hafez meter path) stay deep.
- The web build is the way to share with friends and family (a link, no install), so it should stay beautiful even if Godot or Unreal comes later for a wider release.
- A wider audience is undecided and needs nothing redone: the plan's rules on cultural review, self-made assets and public-domain poetry already cover it. Sharing with friends is already a small "public", so seek an informal look from someone with expertise in Persian art or music before it travels far.

## Prototype
- v0.1 "The Glass Hall": https://claude.ai/artifact/X1cj4wYwnnowyBJTqBY8pd (source in `prototypes/glass-hall/`)
  - Three south-facing pointed-arch windows; glass generated live with Hankin's polygons-in-contact (8/12/6-fold), contact-angle slider, Shiraz/Isfahan/Kashan palettes.
  - Exact sun-through-glass lighting on floor/walls via a per-fragment ray to the window plane; optional volumetric light shafts.

## Carpets: curvilinear motifs and a herati field (pl-73x.1, pl-73x.2)

30 Nov 2026. The owner asked for the Glass Hall's carpets to read as rich Persian carpets (pl-73x). First the vocabulary, `persia/motifs.py`: Bézier curves, logarithmic spirals and tapered stems, and on them a leaf, a rosette, the *shah abbasi* palmette (three nested scalloped fans with a crown, heart and calyx leaves; a first version built from petals round an upright body read wrong), the *islimi* split-leaf and a scrolling vine with alternating leaves. Shapes are geometry in metres tagged by role, so carpets colour them by role (sheet: `docs/carpets/motifs.png`).

Then the field (`carpets.py`, `field="herati"`, the default): a lattice of diamonds in thin stems round rosettes, a leaf toward each side, a palmette where diamonds meet, a small rosette in each gap, every 26 cm, centred on the carpet and clipped to the field (`docs/carpets/herati.png`). It must keep the carpet mirror-symmetric both ways, as a woven carpet is; the first draft's pinwheel of leaves and palmettes all facing one way broke that (the existing symmetry test caught it), so leaves lie on the diagonals and palmettes point away from the centre lines. The star field stays as `field="stars"`. Carpets are now 256 px/m (from 160). Next: the medallion and corners (pl-73x.3), the borders (pl-73x.4).

**The medallion and corners** (pl-73x.3, same day): the toranj is now floral (`medallion="floral"`, the default): a scalloped medallion with a dark rim; inside, eight palmettes standing on a thin vine ring and pointing outward, split-leaf arabesques between them, a ring of small leaves under the rim, small rosettes and an inner scalloped medallion in the field's colour holding a twelve-petalled rosette with arabesques; along the length at each end, a pendant (a stem, a cartouche with a rosette, a palmette finial). The corners' lachak are the same making centred on each field corner and clipped to the field. Every ring is eight- or sixteen-fold from angle 0, so the carpet keeps both mirrors. The glass-star medallion remains as `medallion="star"` (`docs/carpets/toranj.png`).

**The borders** (pl-73x.4, same day): the main border is now floral (`border="floral"`, the default): along each side a gold vine meanders between a row of motifs (palmettes pointing into the field alternating with rosettes), crest inside then outside, with a twelve-petalled rosette in each corner where two sides' vines meet; the guard stripes carry chains of small four-petalled rosettes between thin dark rules (`docs/carpets/border.png`). Keeping both mirrors took two things: each side has an odd number of motifs and its vine is drawn as two halves from the corners, the leaves starting on the inward side either way (a mirror swaps left and right of travel, so leaves that always started on the left broke it); and bands are rounded to whole pixels before drawing (Pillow truncates a fractional edge, which shifted one side's rules a pixel). The old stars remain as `border="stars"`.

**The finish** (pl-73x.5, same day): `finish_carpet()` turns a rendered design into a carpet, as a separate step so the design (and its symmetry tests) stays clean: the pile (outlines softened a little, as knotted wool softens them; a fine grain stretched along the warp; faint row-to-row variation), wear where feet go (soft patches likeliest down the middle where the pile is flattened, a little paler and duller, the pale warp threads showing where it's worn most; a first try washed the patches pale and read as spilt milk), and fringes: a narrow flat-woven band, then knotted undyed warp threads of uneven length, 7 cm beyond each end. The image is RGBA, transparent between the threads, and the glTF quad is sized from the image so it reaches past the carpet's ends, its material `MASK`. Godot's space shader cuts on alpha only for masked materials (`alpha_cut`), Blender's importer links the alpha itself (checked), and the web viewer sizes its carpet planes from the image and cuts at 0.5. Seeded from the design. 320 px/m (from 256). The palettes stay: madder, indigo, ivory, saffron and green already. Costs: the pile's grain doesn't compress, so the space's glTF went from 8.5 to 13 MB (filed). Godot gained `--eye x,y,z --target x,y,z` for close-up checks.

## Ambient sound from the architecture (pl-tv7.1)

30 Nov 2026. Sources are placed by the core from what the layout already knows (`core/ambience.py`, applied in the build): water at every pool (a fountain's splash where the pool is open to the sky, a bath's lapping under a roof), birds over the court's garden beds, and wind at each open door of an open-air room, at the door itself. The layout's own sources (the niche's voice, the hammam's qanat) stay first. Every sound is synthesized, so it's ours to share: the fountain is band-passed noise with bubbles (each a decaying sine rising in pitch as the bubble closes), the lapping slow low swells and drips, the wind gusting low noise with a faint whistle wandering in pitch, the birds sparse calls of a few quick sweeping notes with a trill; each a seamless loop (its last second crossfaded into its start). Footsteps come in four variants each for stone (click and thud), carpet (a muffled thud) and wet stone (a click and a splash); each room's JSON says its floor's sound (`Layout.footsteps`: a roofed room holding a pool is a bath, so wet), and carpets are found by position.

In the web viewer every source loops through its own HRTF panner and a send to the room's reverb (outdoor kinds take little), starting at different points so the four bird sources aren't in unison; a step plays every 0.75 m walked, never the same variant twice running, and a change of view doesn't count as walking. Checked: every file loads with no errors, and 3 s of walking gave 6 steps with varied variants; the sounds' spectra are tested (bright fountain and birds, low wind and lapping, carpet steps darker than stone, stone darker than wet). Not yet: listened to by a person, a per-space reverb (birds and wind still go through the hall's, pl-tv7.6), and the cost of thirteen panners measured (`?audiocost` measures the voice alone). Godot has no sound yet.

## The Book's pages (pl-eg7.1)

30 Nov 2026. `persia/manuscript.py` draws the pages of the hub's Book, a *Divan* of Hafez, without their text: aged paper (a warm ground with long fibres, faint foxing, edges darker where hands hold it), a text block of couplets one to a line, each couplet's two hemistichs side by side with the first on the right (Persian reads right to left), framed and divided by *jadval* (gold rules edged in black ink, a lapis hairline outside), a small gold rosette in the gutter at each couplet (ours; to check), and margins wider outside and at the foot so facing pages mirror. Sides are named "right" and "left" page of the spread rather than recto and verso, since a Persian book binds on the right and opens on a right-hand page. An opening page carries a *sarlowh*: a lapis panel in a gold frame, a lobed cartouche on paper for the title, split-leaf arabesques at its ends, a vine to each side with a palmette on each crest (three to a side first, but they crowded the cartouche), small rosettes, and a gold palmette finial above, all from the carpets' motifs and mirror-symmetric.

The calligraphy is the renderer's: Pillow here can't shape Persian script (no raqm), Godot can. So `render_page` returns the boxes the text goes in (the title's, then each couplet's right and left hemistich, as fractions of the page), and the build writes three pages (an opening page on the right, text pages for either side) and `book/pages.json` (`docs/book/spread.png`). Next: the text and the font (pl-eg7.2), then the book itself in Godot (pl-eg7.3).

## Plain colours in linear light, and the bakes redone (pl-0md)

1 Dec 2026. `space_gltf._plain()` wrote a material's sRGB colour bytes straight into glTF's `baseColorFactor`, which is linear, so flat surfaces rendered as if their sRGB values were linear (plaster would have been 0.85 instead of 0.69). Textures and vertex colours were already converted. It's converted now too (tested). Few surfaces are still flat (water, pool rims, plain cylinders), so Cycles barely moves (the hall's vault 0.0017 to 0.0016, untoned at −2 stops). The probes were re-baked: the old ones dated from before the plaster and paving textures, so they had baked the old, too-bright walls.

Measured against Cycles in linear light (glass view, 9:30, 21 December), the redone bakes uncover a gap in Godot that the old ones had hidden: Godot's vault fell from 0.82 to 0.40 of Cycles'. Its causes, separated: (1) the light-shaft fog absorbs along every line of sight in the roofed rooms (without it the wall pier matches Cycles exactly and the court wall reads 0.89); (2) Godot's sky background is drawn at 0.44 of Cycles' sky (display only: surfaces take the sky from `sky_radiance` and the bakes); (3) indirect light on the vault and the shaded floor is still about half of Cycles' without fog, of which grime is about 15 %. Filed to find.

## Godot against Cycles: the sky's encoding, and the reflection the probes leave out (pl-vz2)

2 Dec 2026. Measured untoned against Cycles (glass view, 9:30, 21 December), Godot read darker inside, and the causes were three. (1) The sky: `ProceduralSkyMaterial` reads its colours as sRGB, so the sky's radiance, meant as linear, came out 0.44 as bright; it's now given its sRGB encoding and matches exactly. (2) The light-shaft haze absorbs as designed (0.03 per metre: about 0.86 of the light over 5 m, 0.72 over the hall), so it stays in the game; `render.gd --fog 0` leaves it out to compare stills with Cycles, which has none. (3) The probes are right: in a Python check that casts each pixel's ray into the space glTF, blends the bake files as Godot does and multiplies by the texel's colour, Godot's pixels match the prediction to 4 % and 0 %. What Cycles has beyond it is specular reflection: even rough surfaces reflect a few per cent, far more at grazing angles, and a dark carpet seen across the floor reflects about as much as it scatters. With specular switched off in Cycles (`reference_render.py --diffuse-only`), the gap shrinks from 1.89× to 1.12× on the carpets and 1.53× to 1.23× on the vault.

So `space.gdshader` adds the reflection the probes allow: the ambient cube read in the mirror direction, times Schlick's Fresnel damped by roughness (Lazarov's form), fading out on glossy surfaces, which keep SSR. Against Cycles (fog and grime off), the shaded carpets go from 0.31 to 0.79, the vault from 0.58 to 0.75, and the interior's median from 0.90 to 1.00. The bake now traces light with the reference's settings (8 bounces, 16 transparent), which made no measurable difference. Godot's columns read brighter than Cycles' throughout, with or without this (filed).

## The Book in the hub (pl-eg7.3)

2 Dec 2026. `godot/book.gd` puts a Divan of Hafez on a plain wooden lectern (not a *rahl*, which belongs to the Qur'an) beside the hub's lamp. Its pages are the core's manuscript pages with the text laid into the boxes `pages.json` gives: the title in the opening page's cartouche, each ghazal's heading in red in the first column of its row (as manuscripts mark a new poem), and the couplets with the first half-line on the right, all the half-lines of a page at one size, the largest at which every one fits. Each page is drawn once into a viewport and kept as a texture with mipmaps. The text flows page by page; a ghazal starts a fresh page rather than leave its heading at the foot of one.

It reads right to left: a spread's right page comes first, and → lifts the left-hand leaf and lays it over onto the right (← back). The leaf is a subdivided plane bent in the vertex shader (`book_page.gdshader`): each point turns about the spine by an angle that lags toward the free edge while the leaf is up, so the paper curls; it's two-sided, the next page on its back. The pages are lit like every hub surface, the shade's pattern falling across them: the lamp's lighting moved into `lamp_light.gdshaderinc`, shared by the walls and the pages. With two ghazals there is one spread of text and a blank spread after it; the *fāl* (opening at random) is pl-eg7.4.

## Vertex colours in Godot (pl-jn2)

3 Dec 2026. Godot drew every vertex-coloured mesh (the columns, the muqarnas) white. glTF has no flag saying a material takes its colour from the vertices, so Godot's importer leaves `vertex_color_use_as_albedo` off, and `space.gd` only applied vertex colours when it was on; it now applies them whenever a surface has them. And Godot's importer stores glTF's linear vertex colours sRGB-encoded, so `space.gdshader` decodes them. Measured against Cycles (untoned, the glass view's near column): 2.00 before, 1.15 with the colours used raw, 1.00 decoded. (Wrong, corrected 6 Dec: see Tree crowns in Godot below.) The muqarnas niche shows its tiers' turquoise, ochre and lapis for the first time in Godot.

**A reading light** (pl-h9m, same day): under the shade's coloured, patterned light the Book's script was hard to read at some turns. A small oil lamp now stands at the head of the lectern, and its light falls on the pages untinted. It's computed in `book_page.gdshader` (an inverse-square, cosine-weighted point at the flame) rather than as a Godot light, since every hub surface's `light()` tints all light by the shade; so only the pages receive it, and the room keeps its pattern.

## Sound in Godot (pl-06t)

5 Dec 2026. `godot/sound.gd` ports the web viewer's sound: the same sources from the layout, the same gains and reference distances, the loops started at random points, and footsteps every 0.75 m whose surface comes from the room (stone, wet) or a carpet underfoot. Each source is two players: an `AudioStreamPlayer3D` for the direct sound, fading with distance (inverse, `unit_size` the web's reference distance; no distance muffling, which the web hasn't), and a plain `AudioStreamPlayer` into a "Room" bus, so the reverb doesn't fade as you walk away, as the web's convolver send doesn't. Godot has no convolution reverb, so the room's generated impulse response is not used: the bus's `AudioEffectReverb` takes its room size from the mid-band RT60 (500 Hz–1 kHz) and its damping from how much sooner the highs die (4 kHz against 500 Hz). That is an approximation by ear, not a measured match; a convolution reverb (a GDExtension, or rendering the IR offline into the loops) would be the exact route if it matters. The sound starts on for play; M toggles it, and `--mute`, `--shot` and recordings start silent.

## Carpet textures as WebP (pl-fnd)

5 Dec 2026. The carpets' pile grain (pl-73x.5) is fine noise, which PNG can't compress: 2.1 MB a carpet, and the space glb grew from 8.5 to 13 MB. The carpets are now lossy WebP at quality 90, ~0.4 MB each (6.2 → 1.2 MB for the three); the alpha (the fringes' gaps) stays lossless, so the MASK cut is exact, and at that quality the grain survives. The web viewer loads them as images as before. The glb embeds the same WebP bytes (no second lossy pass) through `EXT_texture_webp` (`core/gltf.py` `with_webp_textures`), declared required: a PNG fallback would keep the weight. The glb is 8.2 MB. Checked: three.js, Godot (runtime `GLTFDocument`) and Blender's importer all load the carpets. Only the carpets changed: the glass keeps PNG, since it's traced for light and its lead lines want exact edges. Generating the grain in the shaders instead would have needed the same work in three renderers and Cycles.

## Sun through the arch, not its rectangle (pl-w3c)

5 Dec 2026. A sunlit doorway (the vestibule's, the iwan's, the hall's orosi door, the dome's) was a clear pane over its bounding rectangle, so the sun also came through the solid corners above the arch's springing: 9–11% of each rectangle, which threw a square-cornered patch and lit the top of the vestibule's west wall at 9:30 in December. The clear pane now carries a mask of the opening's outline (`openingMask` in `web/src/glassLight.ts`: 32 px a metre, 2×2 samples a pixel, linearly filtered, so the edge is soft over ~3 cm), read by the lookup every pane already makes; its open share also scales the doorway's bounce. Cost: none measurable (the same single lookup; GPU 7.7 ms against 8.3 ms before, within noise).

## Generated surfaces in the web viewer (pl-78e)

5 Dec 2026. The web viewer builds its own rooms and drew them in plain colours, so it never showed the core's generated plaster and stone paving (pl-57i), which only reached the space glb. They're now assets too (`surface-plaster`, `surface-stone`, kind "surface": one seamless tile each, 2 m and 2.4 m across, lossy WebP at 12 and 18 KB), from the same `SURFACE_TILES` the glb uses. The web's walls, ceilings and floors already had UVs in metres, so `buildRooms` samples a tile at `uv / metres`. The tiles' base colours are the web's own plain ones (stone = FLOOR, plaster = WALL), so nothing shifts in tone; the court's paler paving is the stone tile scaled by PAVING / FLOOR. The polished floors (the Glass Hall's) keep their own reflective material and colour, and the plain cylinder columns stay plain. Cost: none measurable (GPU 6.6 ms against 7.9 ms before in the vestibule view, within noise).

## Courtyard trees (pl-psu.18)

5 Dec 2026. The court's four beds now hold the trees that define a Persian garden: in each, a cypress at either end on the bed's middle line (marking the axes the paths make) and two bitter-orange trees at its thirds (the shade trees of Shiraz's courtyards), 16 in all and mirror-symmetric as the garden is (`persia/trees.py`, `bed_trees`). Each kind is one generated mesh: a tapered trunk and a crown whose radius is broken into clumps by seamless noise round and up it, darker in the hollows; the cypress flame-shaped (6.4 m, under the 7 m walls), the orange round and dense with a scatter of fruit. The layout carries each tree as `Tree` (trunk, crown ellipsoid, density), and the space glb places the meshes, so Godot and Blender shade with them directly.

The web's light trace blocks the sun with trunks (as columns) and crowns (`crownClear`: an upright ellipsoid; the length of the ray inside it, past the point, sets how much of the crown's density it stops, so shadows are soft-edged and a crown's sunlit side stays lit while its far side is shaded by the foliage between). Testing every tree at every court pixel cost 3.7 ms of GPU (5.4 → 9.1 ms in the garden view at June noon), more than the rest of the court's light; so trees are grouped by bed (`Grove`), and a ray tests a bed's trees only if it passes through their bounding box, in a branch (the trees need no texture lookups, so the GPU can skip them). With that the trees cost nothing measurable (6.6 ms against 6.8 ms with `?notrees`, which leaves them out of the trace). Not yet done: the Blender bakes don't include the trees until they're rebaked (the court isn't baked anyway).

## Tree crowns in Godot (pl-9oz)

6 Dec 2026. Godot drew the trees' crowns near black and slate-blue: against Cycles (linear, June noon, the garden view) the orange tree's sunlit top read 0.18 and its lower crown 0.09. The cause was the vertex-colour decode of 3 Dec (pl-jn2). Godot's importer does not store glTF's linear vertex colours sRGB-encoded: its mesh arrays hold the file's bytes (the orange's leaf green is (12, 27, 6) in the glb and 0.047, 0.106, 0.024 in Godot). Decoding them again squared dark colours down to almost nothing, so only the sky's blue Fresnel reflection showed. The 3 Dec measurement that seemed to support the decode was taken at exposure −2, where the column sat at about 0.0004 linear, a single sRGB step: a 2.2× change in albedo moved it only 1.15 → 1.00. `space.gdshader` now uses vertex colours as they are. The crown's top reads 0.71 of Cycles and its colour is green again. At +2 stops in the glass view, the near column reads 1.21 and the left one 0.99 (0.91 and 0.76 decoded); the column's pale warm stone is now Cycles', where decoding had turned it red-brown.

A ground-bounce term for outdoor surfaces (the sunlit paving's light from below) was tried and dropped. It washed the crowns' undersides olive (3.2× Cycles), because under a tree the ground is the crown's own shaded lawn, and Cycles keeps the underside dark. Two older faults turned up: the hall's muqarnas niche lies outside its baked zone and is lit as open sky (pl-r0l), and the dome's exterior draws black from the court (pl-kyy).

## The dome from outside in Godot (pl-kyy)

6 Dec 2026. From the court the dome drew black in Godot, while Cycles shows its tiles in the sun. The dome's shell is a single surface facing into the chamber, and its glTF material is double-sided. Godot's importer honours that (culling off), but `space.gd` replaced every material with `space.gdshader`, which culls back faces. So the court saw through the near side of the shell to its unlit inside. The shader's body now lives in `space.gdshaderinc`. `space.gdshader` keeps culling; `space_two_sided.gdshader` (culling off) is given to every material the importer marks double-sided. On a back face, which Godot has already turned to face the eye, the shell is seen from outside, so it takes the open sky's light rather than the probes baked inside the chamber it closes. The dome's exterior now reads 0.63 of Cycles (0.01 before; the rest is light bounced from the court and its walls, which the sky term leaves out). The chamber's inside is pixel-identical.

## Niches lit as open sky in Godot (pl-r0l)

6 Dec 2026. Godot lit the Glass Hall's muqarnas niche at 9.6× Cycles, and grey-blue. The iwan's hood was also blue-grey. A baked room's zone in `space.gdshader` was its floor's bounding box, and a niche is set into a wall beyond the floor (both are 2 m deep), so it fell outside every room and took the open-sky term. `space.gd` now extends a room's zone outward through each wall holding a niche, by the niche's depth (taken from the layout's openings); inside it, the probe lookup clamps to the room's nearest probes. The niche now reads 0.70 of Cycles and the hood 1.15, both with their tiers' ochre and teal.

The same renders caught a fault in pl-kyy: every two-sided back face was lit as outside, so the far side of an open arch strip in the hall glowed with sky light. Before pl-kyy those faces were culled. A back face now counts as outside only when the camera is not in the same baked room as the surface. The dome seen from the court still qualifies (exterior 0.63 of Cycles, interior unchanged), and the hall's arch is lit by the hall again.

## Bell's English in the Book (pl-eg7.6)

6 Dec 2026. Bell's English (pl-eg7.5) is never written on the Book's pages: a Persian manuscript doesn't carry an English translation, and her verse is too loose to set line against couplet anyway (28 lines for 7 couplets). Pressing T at the lectern lays it over the scene to read: one column per ghazal on the open spread, each her whole poem under its ghazal and her number, with her credit and the edition beneath. It follows the pages as they turn (`book.gd` records which ghazals each spread holds and signals the change), and T again returns to the Book. It covers the scene rather than sitting beside it because the window is portrait (714 × 888) and the open book at the lectern fills its width, so any side panel would cover the pages anyway. At 12 px both poems fit the window side by side without scrolling, and most of Bell's lines fit a column without wrapping.

## Dust motes in the beams (pl-tv7.2)

6 Dec 2026. The web viewer's light shafts now hold dust: specks that glint where a beam crosses them (`web/src/dust.ts`). 8,000 sprites fill an 8 m box that travels with the eye, each drifting on its own path (a slow sway and a slower sink) computed in the shader from its index and the time, so the CPU does nothing per frame; a mote leaving the box returns on the far side, faded near the faces so nothing pops. A mote's colour is the light reaching its point through the glass, the very test the shafts sample (`GlassLight.throughAll`, open sky left out), so motes show only inside beams, tinted by the glass they passed, and vanish in shadow; drawn additively, a dark mote adds nothing. The test runs per vertex, not per pixel. On with the shafts (and off at night); `?nodust` leaves them out, `?dust=<n>` sets their brightness (12 by default).

The first try failed to show. At 4 mm across, motes more than a couple of metres off were under a pixel, and the view tested (the Glass Hall at 9:30 on 21 December) has little sun inside: the court's buildings block the low winter sun. On a June morning the beams fill the hall. Dust shows as you walk into a beam, as in a real room, not across the hall, so the motes are packed near the eye (16 per m³), drawn 12 mm across as soft points, as a glint looks in a beam, and bright enough to read against the beam's own haze. Cost: within noise (`docs/performance.md`).

## A glass picker per window (pl-37w)

6 Dec 2026. The web viewer's glass picker served only the first window. It now chooses for one window at a time: the window with designs to choose between that you last looked at (the first such, to begin with). Four times a second the view's centre ray is tested against each such window's panel, and the nearest hit becomes the picker's window: its designs, its current choice, its id in the picker's label, its design in the status line. Looking away (at a wall, or a window with one design), the picker stays where it was. Each window keeps the design chosen for it, and switching windows only relabels; it loads nothing. Today no space has a second window with a choice (the hall's east glass has six designs; every other window, skylight and drum has one), so the picker behaves as before until one does. Checked in the browser: the ray finds the east glass from the Glass view and nothing when turned away; a choice changes that window's glass and the status line; the first playable, with nothing to choose, keeps the picker hidden.

## Every room its own reverb (pl-tv7.6)

6 Dec 2026. The connected spaces had one reverb, the Glass Hall's, heard in the court, the hammam and the dome alike. The build now writes every room's acoustics and impulse response into the layout (`acoustics.rooms`: per band RT60, surfaces and an impulse response each); the space-wide entry stays (the hall's), and a room it already describes shares its file. The web viewer sends every source's reverb copy to one bus feeding the rooms' reverbs and turns up the one for the room you stand in, crossfading over about a second as you walk (`web/src/sound.ts`). Godot follows (filed).

Taking rooms one at a time exposed a fault in the acoustics: a doorway was cut from the wall and then counted as nothing, so a small room alone rang like a sealed stone box (the vestibule 7.7 s at 500 Hz, the iwan, open to the court across its whole front, 10.8 s). A doorway to a room not counted with it now absorbs everything, as a court's open top does (what leaves doesn't come back); one between rooms counted together absorbs nothing; a shut door is wood. At 500 Hz: court 0.70 s, iwan 0.51, stair 1.40, vestibule 1.62, hall 2.18 (was 2.36), hammam 7.7, dome 8.5. The last two are bare stone and glazed tile and ring long, as such rooms do, though the model's low absorption for stone in the bass probably overstates them; the impulse responses stop at 6 s.

Cost. The audio graph runs every convolver wired to the speakers, fed or not, turned up or not: in an offline render seven reverbs cost 17 % of a core with nothing feeding them, one 6 %. So only the room heard, and the one fading out, are wired in; a reverb left behind is unplugged at both ends once its fade and then its tail have run (two at once: 13.8 %). Settled in a room, the cost is one reverb's, as before. The impulse responses add 3.2 MB, fetched only when sound is switched on. Checked offline in the browser (an `OfflineAudioContext`, never the speakers): every room's response decodes, and switching from the hall to the dome mid-render gives the dome's louder, longer tail.

## Godot's reverb follows the room (pl-tv7.10)

6 Dec 2026. Godot has no convolution reverb, so where the web crossfades rooms' impulse responses (pl-tv7.6), Godot's one "Room" reverb (Freeverb) glides: from the room you stand in (`sound.gd` `room_at`, shared with the footsteps) it takes that room's reverberation times (`acoustics.rooms`), turns them into a room size and a damping as before, and eases toward them with a 0.35 s time constant, so a change of room settles in about a second. Outside every room it returns to the space's own. Checked headless (dummy audio driver, muted): court 0.49 size / 0.17 damping, dome 0.95 / 0.70, back to the space's 0.75 / 0.42 outside. Limit: Freeverb's room size tops out, so the dome and the hammam (mid-band RT60 7–8 s) both sit at its maximum and sound alike in Godot; a longer reverb would need a second effect in series or a convolution plugin.

## The court's arcades in depth (pl-psu.19)

6 Dec 2026. The court's walls are two storeys of blind pointed arches drawn as a texture, their recesses painted dark; at low sun the painted shadow disagreed with the light. The web viewer now draws them as if set 0.4 m back, with no new geometry (`recessedWall` in `web/src/layout.ts`). The façade asset also carries the bay with its recesses unpainted (their back wall's own colour) and a mask of the openings (`render_facade_recess`, `arch_openings` in `persia/courtyard.py`). In the wall's own frame, a pixel inside an opening carries the eye's ray back the depth: if it still lands inside the opening (an arch is convex), the eye sees the back wall there, else a side wall. A point on the back is in sun where its ray toward the sun, carried forward to the face, lands inside the opening; a side wall is taken at half depth. The recess sees less sky (indirect light ×0.5 on the back, ×0.7 on the sides). So at 4 pm in June each arch shows a sunlit patch cut by its jamb's shadow, all at the sun's angle, where every recess was one painted dark. `?flatfacades` shows the painted texture to compare. Cost within noise (8.2 against 10.1 ms GPU, Pool view).

The surfaces' light trace already samples every pane's glass, and a fragment shader may bind 16 textures; one lookup node per call made the court's walls 17 and the pipeline failed. One node per image, sampled where needed, and the face drawn from the unpainted image too (it differs from the painted only inside the recesses) bring it to 16: at the limit, so a further pane lighting the court would need the limit raised (the adapter allows 48) or the mask packed into another image. Godot and Blender drew the court's walls as plain stone: the space glb never carried the façade (corrected in pl-psu.20, below). The manifest prefixes the recess's image paths with the world, as it does an asset's own path.

## The arcades in Godot and Blender (pl-psu.20)

6 Dec 2026. The space glb drew the court's walls in plain stone paving: the façade was a web-only texture. `space_scene` now takes `wall_textures` (an asset id, its image and the metres it repeats), and a room's textured walls (`Room.wall_texture`, less its `plain_walls`) carry it, repeating every bay along and the wall's height up from the foot, as the web draws them; the build passes the painted façade, so Blender and Cycles see the arcades. Godot's space shader lights their depth as the web does: `space.gd` gives the façade's material the manifest's recess images (mask, unpainted texture), depth and period, and `space.gdshaderinc` carries the eye's ray back through the recess (back wall or side wall), passes how much sun the point gets to `light()` through a varying (Godot's shadow map can't see recesses that aren't geometry), and gives a recess less sky. The wall's frame comes from the surface itself (along = up × normal), the positions from its UVs. At 4 pm in June Godot's arches show the web's patches: sunlit at the lower left of each, cut by the same diagonal shadow.

## The dome from outside in the web viewer (pl-8fc)

6 Dec 2026. As in Godot before pl-kyy, the web viewer drew the dome black from the court. Its material already drew both sides, but nothing lit the outside: the court's open top lights only points standing under it, the drum's glass only the chamber, and the indirect light read the chamber's. Placed meshes now take `GlassLight.shellMaterial`, with the rule Godot uses: a back face seen from a different daylight zone from its own (the eye's zone is set each frame, the surface's found from the zone boxes) is its outside, lit as out in the open (`outdoors`: the sun on the eye-facing normal, unobstructed, plus the sky and the open court's bounce); seen from inside its own room it's lit as before. From the Pool view at 4 pm in June the dome shows its tiles in the sun, as in Godot and Cycles; the dome and vault interiors are unchanged (0.05 % of pixels, noise). It adds no textures, so the walls' 16-texture limit is untouched.

## Instruments that play Persian intervals (pl-tv7.7)

6 Dec 2026. Scales and modes are data in the core now, Persia's sound grammar beside its visual one. `core/music.py` (any world) holds a mode as its degrees' cents above a tonic, and two synthesized string models: a Karplus–Strong pluck and an additive struck string. `persia/dastgah.py` holds Shur, Homāyun, Chahārgāh, Māhur and Navā in Vaziri's quarter-tone notation (koron and sori 50 cents, parameters, since measured practice varies), and the tar (brass plectrum: bright, a crisp attack, the skin's ringing), the setār (fingernail: soft, sustaining) and the santur (hammered, four strings a course, beating). The scales are ours, not sourced, and queued for the expert review.

A Karplus–Strong string tunes by its delay line's length, and whole samples tune only in steps (14 cents apart near 400 Hz at 48 kHz, too coarse for a koron); a first-order all-pass in the loop makes up the fraction of a sample, so every degree of every mode measures within 0.5 cents of its pitch (tested), the koron included. The struck string sets each partial's frequency directly, with the fundamental exact under the stiff wire's stretch. Paired courses a few cents apart beat but stay centred (within 3 cents measured). The build writes the modes (`music/dastgah.json`, kind "music") and each instrument playing Shur up and back down. Playing them in the viewers is for the dastgāh explainer (pl-aul.4).

## The dastgāh explainer (pl-aul.4)

6 Dec 2026. A page of its own in the web app (`web/dastgah.html`, `/dastgah.html` on the dev server) until the in-world drafting table (pl-aul.1) can host it. A mode is drawn as geometry: the octave a circle with 0 cents at the top, ticked every quarter tone (the koron's grid) and named every semitone from the tonic; the mode's notes are points on it, joined into its shape; the steps between them are arcs, labelled in cents, the neutral ones (neither a whole tone nor a semitone: Shur's 150, Chahārgāh's 150 and 250) in their own colour, and listed beside. You hear it on the tar, setār or santur: the scale up and back down, or a phrase of your own by clicking the notes or pressing 1–8. Everything comes from the core: the modes and the instruments' settings (`dastgah.json`, now with `instruments`), and the strings synthesized in the browser by a port of `core/music.py` (`web/src/strings.ts`, the all-pass tuning included); audio starts only from a click or a key. Checked without sound: the browser's notes measure within 3 cents of their pitch (the santur exactly; the lutes' paired courses beat, as in the core). The page says the scales are ours, to check, and that a mode is far more than its scale; it should go to someone with expertise in Persian music before anything public (pl-pqa).

## Photo mode (pl-tv7.3)

6 Dec 2026. In the web viewer, P hides everything but the scene (a hint says how, then fades) and holds the hour still; you can still walk and look to frame the picture. Enter saves it as a PNG at twice the screen's resolution, light shafts and dust included, named for the space, the view and the hour (`persian-light-nasir-al-mulk-vestibule-900.png`). P again brings the controls back, and the day plays on if it was playing. Enter rather than S saves, as S walks backward. The picture is one extra frame rendered at the higher pixel ratio and read from the canvas at once, in the same task, before WebGPU presents it (then the ratio is restored). Checked: a 2344 × 3624 PNG from a 1172 × 1812 canvas, not blank (mean brightness 96), the canvas back to its size after.

## A one-minute film with the Shur piece

6 Dec 2026. A film of the current state, on the owner's request: Godot records a one-minute cut of the tour (`godot/tours/minute.json`: the court at dawn, the Glass Hall in summer and winter, the muqarnas niche, the iwan and its hood, the dome, the hammam's oculi, the court at evening) at 1920 × 1080 and 30 fps with `--quality high`, 1,809 frames in about 13 minutes. Its music is a new original piece in Shur (`prototypes/music/shur.py`) on the core's synthesized setār and santur: the setār opens round the tonic, climbs through the koron's colour in the hall, falls quiet in winter; the santur takes a rhythmic passage over the iwan and rings sparse high notes over the dome and the oculi; the setār brings it home at evening. Each shot's music is convolved with its own room's impulse response (pl-tv7.6), and the court's fountain and birds sit under the outdoor shots. Blender's bundled FFmpeg encodes picture and sound (`blender/encode_film.py`), as ffmpeg isn't installed: H.264 and AAC, 89 MB near-lossless or 57 MB for sharing. Checked by eye (a frame from each shot) and by measurement (no clipping, peak −1 dBFS, the winter shot a quiet valley at −20 to −29 dBFS); not listened to here.

## Carpet pile sheen (pl-7bw)

6 Dec 2026. Wool pile leans one way, toward the end where the weaving began, so a carpet looks lighter seen with the pile, where the eye catches the fibres' sides, and darker and richer against it, looking into their tips. Both viewers now scale a carpet's colour by 1 + 0.2·s, where s is how far the view runs along the pile (−1 against, 1 with) times how slanting it is (1 − |vertical|): nothing from straight above, at most ±20 % at grazing (web `pileSheen` in `main.ts`; Godot `pile_sheen` in `space.gdshaderinc`, set by `space.gd` on `carpet-*` materials). Every carpet's pile leans +z, along its length, so a room's carpets agree. `?nosheen` leaves it out in the web viewer. Measured, the same carpet spot seen from either end, untoned (`?tonemap=none`): 1.208 brighter with the pile than against at that angle (formula 1.202; 1.002 without sheen). Under ACES the darks stretch it to about 1.35. A first version also lifted toward white on the light side, which on dark wool (albedo about 0.05) made 1.4× from a small addition, so it went. Cycles has no sheen term (a sheen or anisotropic material would be needed).

## Hankin stars in irregular tiles (pl-ase)

6 Dec 2026. Hankin's construction pairs each edge's ray with the next edge's at their shared corner, which keeps the star inside a regular polygon but not an irregular one: in a long thin rectangle the corner meetings fall outside the tile. `hankin.hankin_segments` pairs rays as Kaplan describes for irregular tiles (as the author understands the 2005 paper; to check against it): every pair of rays from different edges that meet inside the polygon is a candidate, taken shortest first by the two rays' combined length, each ray joining once; rays on one line heading toward each other meet halfway; a ray left over runs to the polygon's edge. For regular polygons it gives `hankin`'s star exactly (tested for 4 to 12 sides at several angles, the collinear special angle included), and for the girih tiles exactly what the bowtie-specific code in `girih.straps` gave, so that now simply calls it. Irregular tiles (a long rectangle, an irregular pentagon, a kite) keep every strap inside at all angles tested.

## The hammam's cold hall and bent entrance (pl-z4b)

7 Dec 2026. Persian baths are entered through a cold hall (sarbineh), where bathers undressed and rested, and by a bent passage that keeps the heat in and the view out. The stair now comes down into a square cold hall under a dome on pendentives, with a pool in the middle and a glazed eye 1.8 m across at the crown (real ones are often octagonal, domed on squinches; ours is square, on the core's tested dome). From its east wall, at the south end, a narrow passage (dalan, 1.4 m wide, 3 m high) runs north and turns east into the hot hall, which moved 7.4 m east to make room: neither the stair nor the cold hall looks into it. The core's `Dome` gained an `oculus` (the dome's surface stops at the eye's rim; its glass is a skylight pane at that height), so all three renderers light it as they do the hot hall's stars. A first eye 0.9 m across left the room too dark to read; a ring of small skylights round the dome was dropped, as a skylight is one level plane and the dome curves.

On the way: the dome's drum, pendentives and dome were cut into different numbers of segments (256, 128 and 64), so the coarser rings' chords lay inside the finer ones and the sky showed through as a dotted circle, in the dome chamber too (it was in the film); all three now share 256. Godot's sun stayed on below the horizon and lit the rooms from beneath at night, leaking along every wall's foot; it now ramps from 0 at the horizon to full at 8° up, as the web's does. The web viewer asks the GPU for more textures a shader (up to 32 where the adapter allows; 48 on Apple silicon), as the new skylight pane would have pushed the court's walls past the default 16. The light was re-baked with the new rooms. Still open: the web draws the cold hall almost black (filed), and in daylight Godot shows a thin sunlit line along the foot of the underground rooms' walls that predates this (filed).


## Tone curves and eyes for dim rooms (pl-s35.8, pl-dty)

7 Dec 2026. The Glass Hall on a winter morning gets about 0.3% of the light of a white surface in full sun, and both viewers drew it nearly black, though the light itself matches Cycles. The fault was the tone curve: ACES has a toe that sends light that dim to zero (the frame's median pixel was 1 of 255 in Godot, 4 in the web). Godot's walkable scene now adapts its exposure to the room you're in, as the web's did (1/√ of the room's daylight factor; 0.8 s to brighter, 3 s to darker), through Godot's Filmic curve at a key of 2, a stop brighter; the web keeps its adaptation and now draws through Khronos PBR Neutral, also at a key of 2. AgX also lifted the darks but washed out the glass's pinks; Neutral keeps the glass's hues. Measured: the winter hall's median 1 → 20 in Godot and 4 → 14 in the web; the cold hall's frame mean 10 → 27 in the web; the noon court unclipped in both. The cold hall and its passage were also given daylight factors that fit their light (0.02 and 0.03, from 0.2 and 0.08). Comparisons with Cycles stay untoned: Godot's `render.gd` and `world.gd --linear`, and the web's `?tonemap=none` (now with `?exposure` applied on top of the eyes' adaptation rather than overridden by it, though `?noadapt` still holds the eyes still). `?tonemap=aces|agx|neutral` and `?key` choose others; Godot's tours keep their fixed, untoned exposures.

## The drafting table (pl-aul.1)

7 Dec 2026. The first explainer you walk up to: a plain wooden table (1.4 × 0.9 m, 0.82 m high) in the Glass Hall's north-east bay, under the east glass, so a summer morning's coloured light falls across it. In the web viewer, within 1.7 m of it, E opens a drafting panel: choose the tiling (the six Archimedean ones the glass is drawn on), turn the contact angle (1–89°, in half degrees), pick a palette, and see the pattern drawn as the glass's are (tile, star and rosette fills, lead lines, the same per-cell colour jitter), with the middle tile's construction drawn over it: its edges dashed, their midpoints, the rays from each meeting their neighbours' at the star's points, and θ marked between an edge and its ray. The same drawing lies on the table's board in the world, lit through the glass like every other surface. The core owns the table (`persia/drafting.py`: its size, place, mesh and footprint, which the walkable area goes round) and the data (each tiling's lattice and polygons, the palettes, each tiling's usual angle). Hankin's construction is ported to the viewer (`web/src/drafting.ts`), so the angle turns smoothly rather than stepping through prebuilt images; the port checks itself at load against the core's stars for every polygon of every tiling at 35°, 50°, 62° and 75° (76 stars; it matches to 6 × 10⁻¹⁰) and reports any difference in the console. The port covers the regular polygons of these tilings (`hankin`), not `hankin_segments`' irregular tiles. Godot draws the table, plain; drafting at it there is left for later.

## Watching a pattern drawn (pl-aul.2)

7 Dec 2026. The drafting table now draws its pattern from nothing, the first time you sit at it and whenever you press "Watch it drawn" (nine seconds), on the panel and on the sheet in the world alike, each stage rippling out from the middle. A tiling: the tiles' edges in pencil, their midpoints, the rays growing from each until they meet their neighbours', then the colour, then the lead as the pencil fades. Girih, now a seventh choice: the hidden tiles laid (faintly tinted by kind), the straps growing from every edge's midpoint at 54°, the colour of the regions they enclose, the lead, and the tiles' edges fading so only the strapwork is left (with Construction ticked they stay, dashed, over the finished pattern). Girih isn't ported: the core grows a patch big enough for the sheet (about 250 tiles, ±17 by ±11 edges, from a decagon at the origin as the glass's) and exports its tiles, straps and coloured regions with the drafting data (`girih_json`, rounded to a thousandth of an edge; 446 KB in all); its angle doesn't turn, its straps keeping girih's 54°. The drawing is one function of a time t from 0 to 1 (`draw` in `web/src/drafting.ts`); t = 1 is the finished pattern.

## Patterns from the drafting table in the windows (pl-aul.3)

7 Dec 2026. "Set it in the windows" at the drafting table puts the pattern on the sheet into the Glass Hall's east windows, and the coloured light through them follows (the shaders colour the sun by the pane's texture, so nothing else changes). The issue asked whether this needed a port of the generator or prebuilt variants; the table's port of Hankin's construction (pl-aul.1) already draws any tiling at any angle, so only the window's shape was missing. The core now exports the hall's windows without their glass (`glass.window_mask_and_frame`: where glass goes, and the wooden frame), with where the pattern is centred (the middle window's springline) and its scale; the viewer draws the pattern there at the glass's scale (the largest polygons 34 px round at 100 px/m), keeps it inside the arches and lays the frame over it, as `render_glass` does (a test checks the mask and frame against it: glass opaque inside, clear outside both). Girih can't be set from the table: its patch covers the sheet, not the 28 m panel, which would take a patch about four times larger; the picker's prebuilt girih windows remain. The manifest now prefixes an asset's `mask` path as it does a façade's recess images. Godot's windows are unchanged.

## Penrose rhombs (pl-rgs)

7 Dec 2026. Owner: "can one of those patterns be a penrose tiling". Yes: Penrose's thick and thin rhombs (72°/108° and 36°/144°) now underlie star patterns too, in the glass (`hall-penrose-isfahan`, in the hall's picker) and at the drafting table (an eighth choice, its angle live, set in the windows like the tilings). The rhombs are made by deflating Robinson triangles from a sun of ten round the origin (`persia/penrose.py`; the usual construction, as in Preshing's write-up, ours to check), dropping triangles outside the wanted rectangle as they shrink so a 28 m window costs about 2,000 rhombs; checked: unit edges, the rhombs' angles, no gaps or overlaps, thick to thin near the golden ratio over a large patch, the patch fivefold symmetric about its centre (the sun's triangles alternate mirror images, so not tenfold). Hankin's construction on them is the irregular tiles' (`hankin_segments`, as girih's straps), coloured as girih is: the ground along the edges one colour, each rhomb's enclosed pieces by its kind. 36° is the default: there the thin rhombs' star points meet at their centres and decagonal rosettes ringed by tenfold stars appear (Kaplan 2005 draws such patterns; Lu and Steinhardt 2007 found girih close to Penrose order at the Darb-i Imam, which this plain tiling isn't, pl-1gd). The viewer ports the deflation, `hankin_segments` and the cutting of a tile into pieces (a planar-graph face walk, crossing straps noded as shapely's polygonize does), and checks all three at load against the core: a small patch's rhombs and some rhombs' straps and pieces at four angles (to 5 × 10⁻¹⁰).

On the way, a bug in the core: a strap's end lies on its tile's edge in principle but a hair off in floating point, and shapely then didn't node it, so pieces merged (a thin rhomb's corner lost; 472 girih pieces where there are 631). `girih.tile_regions` now snaps the tile's outline to the straps' ends first. Girih's glass didn't change to the pixel (the merged pieces were ground beside ground, one colour, the lead drawn over the seam), but Penrose's would have.

## The drafting table in Godot (pl-s35.11)

7 Dec 2026. Godot's walkable scene has the drafting table too (`godot/drafting.gd`), as the web viewer's: E within 1.7 m opens a panel to choose the tiling (the six Archimedean ones, Penrose rhombs, girih), turn the angle, pick a palette and watch the pattern drawn from nothing; the drawing lies on the table's board, lit through the glass like every surface (a copy of the space shader's material with the drawing as its texture, its sun turned with the rest); "Set it in the windows" draws the design at the east glass's origin and scale, keeps it inside the arches and lays the frame over it on the GPU (`window_compose.gdshader`, with the core's mask and frame), and gives the result to every surface's pane texture and to the glass itself, so the light through it follows. The geometry is a third port of the core's (Hankin's stars, the tilings' lattices, Penrose's deflation, `hankin_segments`, the cutting of a tile into pieces), checked at load against the same reference data and printed (`PL drafting port`). Godot's vectors are single precision, so it agrees to about 5 × 10⁻⁷ (the web's to 10⁻¹⁰) and its tolerances are 10⁻⁵; its sort isn't stable, so near-equal pairings are ordered by index as the core's stable sort leaves them, and the check compares the straps as a set. Drawn with Godot's 2D canvas in viewports (the board, the panel, the window). For checks: `--drafting <tiling>[,angle[,palette]]`, `--drafting_t`, `--drafting_set`.

## The loading screen and streaming (pl-tv7.4)

7 Dec 2026. Owner: a loading screen that fades into the scene, and streaming of what's far away. Measured first: Nasir al-Mulk was 73 files, 12 MB, behind a plain "Loading…"; but locally the files take a quarter of a second and the wait is the rest: about 1.5 s for the page's modules and the GPU's start, and 0.5–2.3 s compiling the shaders on the first frame, during which the tab froze. So the screen (`web/src/loading.ts`, its look in `index.html` so it shows from the first paint) shows the space's name and a bar for what main.ts tracks and what three's loaders report, then "Preparing the light…" while the shaders compile ahead of the first frame (`renderer.compileAsync`, so the screen keeps moving), and fades out at the first frame drawn with what's near. Streaming: the build records each mesh asset's bounds in the manifest; the viewer orders the placed meshes by distance from the first view, waits only for those within 25 m, and loads the rest once you're in, nearest first, two at a time, then the drafting table's data (half a megabyte, for one corner of the hall). Locally: the screen lifts at about 2.55 s (2.7 before), and the worst frame after it is about 100 ms where the first frame used to freeze for 0.5–2.3 s; on a real connection streaming saves more, the far meshes (the dome chamber, the hall's vaults from the vestibule) no longer in the wait. Found on the way: the first-playable space needs 17 samplers in one shader where Apple silicon allows 16 (filed, pl-24v).

## One texture for the baked light (pl-24v)

7 Dec 2026. The first-playable space failed to draw a material: "the number of samplers (17) in the Fragment stage exceeds the maximum per-stage limit (16)". The sampled-texture limit had been raised to 32, but samplers can't be: Apple silicon's adapter allows 16, and three gives every texture its own. Every lit surface sampled one texture per glass pane, its own image, and six for the baked light (the ambient cube's ±x, ±y, ±z grids); the puzzle's inscription, lit and glowing with its pane's light, made 17. The six grids are now one texture, the atlas repeated six times along z (`bakedLight.ts`), sampled through one texture node, so every lit material needs five fewer samplers. A room's cell is already clamped to its own cells, so filtering never reaches the next direction's copy. The light is unchanged (the Glass Hall at 10:00, old against new: mean difference 0.007 of 255). The first-playable space now draws everything, with no validation errors, and its loading screen lifts at about 2.5 s warm, as Nasir al-Mulk's does; the 6.7–9.4 s seen before were cold loads and the failing pipeline.

## Roof twins for the last sun lines (pl-53m)

7 Dec 2026. Left from pl-s35.10: in Godot, hairlines of sun where a wall's top meets its roof exactly (the hot hall's arches, the stair under its sloping ceiling). A point on the wall's last row lies on its own shadow caster, and no bias shadows it. Each roof (flat ceilings, the hall's and the hammam's vaults, the domes, the stair, the iwan's hood) now has a twin 2.5 cm above it that only casts shadows (`space.gd _thicken_roofs`), so what's at a roof's edge has a caster above it. The cost is the light through the eyes in the vaults, narrowed by the twin's height × tan of the sun's zenith angle: measured on the hot hall's floor, 98.8% of the sun kept at noon and 95% at 9:00 in June with 2.5 cm (91% with 5 cm, which was also clean); the stair's line went from 276 bright pixels to none and the arches' arcs are gone. The Glass Hall is unchanged (mean difference 0.07 of 255). The web viewer's dashed lines at wall corners and door edges are a different matter and stay filed.

## Room boxes with slack (pl-4b7)

7 Dec 2026. The web viewer drew thin dashed bright lines up the corners of dim rooms, round door jambs and along a doorway's floor (the cold hall, untoned +3 stops). Not the sky through cracks (unchanged with the sky hidden): the shader finds a surface's room by testing it against each room's box in plan, after moving it 5 cm into its room along its normal; but a point in a corner, or on a jamb, still lies on another wall's plane, the box's edge, and by rounding fell outside every box, and was lit as out in the open (the open court's indirect light is about fifty times the cold hall's). Every box test in the shader (indirect light, the bake's rooms, the panes each light only their own room, the shells' inside and outside) now allows 2 cm of slack (`ZONE_SLACK`, `inZoneBox` in `glassLight.ts`): a corner is inside, and a wall's outer face, moved 5 cm out, still outside. Measured: the corner, jamb and doorway lines from 90–102 of 255 to the wall's own 17–38, the frame's mean unchanged; the court, the Glass Hall and the dome chamber unchanged against the old code (bar the pool's ripples between shots).

## Girih within girih: the Darb-i Imam's subdivision (pl-1gd)

7 Dec 2026. Deferred on 27 Nov until the rules could be sourced; now read from Lu & Steinhardt (Science 315, 2007), Fig. 3D–E, which draw the Darb-i Imam shrine's two rules: a large bowtie and a large decagon each filled with small decagons, elongated hexagons and bowties (the paper gives no hexagon rule, so a pattern of large decagons and bowties subdivides once). Not transcribed by eye: the figure is vector art, so its filled polygons were read out of the PDF (`prototypes/girih_subdivision/pdf_polygons.py`), each piece fitted with a whole girih tile (within 0.005 of a small edge), every vertex solved for so each small edge is exactly 1/(2φ³) of the large along one of the ten directions (moved at most 0.017 of an edge), and each rule centred by its symmetry (the decagon's has all ten turns and mirrors, the bowtie's its four). The large-to-small ratio, 8.469 in the drawing, is 2φ³ = 8.472. The rules (`persia/data/girih_subdivision.json`: 211 small tiles for the decagon, 43 for the bowtie) are checked where it matters: on patches of large decagons and bowties grown by the core, the small tiles straddling two large ones come out the same from both (to 10⁻⁹), none overlap, and they cover the patch, so the small straps run on unbroken across the large seams. `girih_subdivision.darb_i_imam` grows a large patch and subdivides it; the glass draws it (`hall-darb-i-imam-isfahan` in the hall's picker: the small girih leaded and coloured as girih is, the large tiles' straps over it as wide cream bands, as the shrine's large pattern reads; a full 28 m panel renders in 17 s), and the drafting table has it as a ninth choice, drawn in two acts: the large tiles laid and their straps drawn, then the small girih worked inside them and the large straps laid over as bands (the core exports each small kind's straps and pieces once and where each of the 2,132 small tiles lies: 99 KB). It can't be set in the windows from the table (the picker has it). Godot's table has it too (pl-s35.12, `_draw_darb` in `godot/drafting.gd`, from the same data), drawn as the web's; there the core's pieces skip Godot's triangulation check, which cost thousands of polygons a frame while the drawing animates.

## The glass film (pl-yd9)

7 Dec 2026. Owner: a new film, highest quality, kaleidoscopic transitions, about two minutes, solemn and contemplative, the music synced to the transitions, the ornate stained glass and its light projections foremost. Thirteen shots (`godot/tours/glass.json`, 116 s): the court at dawn; first light in the Glass Hall; twelvefold glass close; light on the carpets (girih glass, a time-lapse of the beams crossing the floor); the muqarnas niche; the Darb-i Imam windows; the drafting table drawing the Darb-i Imam on its board; Penrose windows in winter; the dome's drum; the hammam's stars of light and their patches on the floor; winter light across the floor through the Penrose windows; the court at evening. An aerial cutaway was tried and dropped: from above, the roofed rooms are mostly dark and say little of the glass. Tours gained what the film needed: a shot's own eye and target, the windows' glass per shot, the drafting table drawing, the aerial (unused here), `--bare` (no caption) and `--film_size` (frames drawn offscreen at 3840 × 2160, beyond what a window on this screen can be, with the window's 2× supersampling). The transitions are made afterwards on the frames (`blender/kaleido_cuts.py`): around each cut the outgoing shot dissolves into its own kaleidoscope, wedges of 6 or 8 mirrored and turning, aimed at the frame's richest colour (the glass), the incoming shot's kaleidoscope taking over at the cut, unfolding into it; 2.4 s each, no extra frames rendered. The music (`prototypes/music/homayoun.py`): Homāyun, the most solemn of the core's five modes, on setār, santur and a new synthesized daf (`core/music.py drum`: an ideal circular membrane's modes, a centre *dum* and a rim *tak*, the rings' shimmer; `dastgah.DAF`), in four sections following the shots: darāmad (setār alone), a measured slow 6/8 through the glass shots with each shot a whole number of bars so the daf's dum falls on every cut (measured: +2 to +10 dB at each), āvāz (setār alone in the dome and hammam, santur notes for the eyes), and forud home to the tonic. Each shot's music sounds in its room's own reverb. Ours to share; the mode and phrases to check in the expert review, as the Shur piece's. Rendering it at 4K exhausted the 16 GB Mac twice: the GPU's (wired) memory reached 13 GB in the drafting shot, with Metal fence timeouts. Each `draw_colored_polygon`, and each antialiased `draw_line`/`draw_circle` with a width, is its own GPU polygon, made and freed every redraw, and the Darb-i Imam's two thousand tiles made ~95 000 a frame. The table now batches its fills, strokes and dots into a few triangle arrays (`drafting.gd` `Fills`, triangulations cached on the pieces, MSAA 4× on its viewports instead of per-line feathering), skips tiles off the sheet, and doesn't redraw the hidden panel: wired memory now stays under 6 GB (3.3 of it the 7680 × 4320 supersampled film viewport), at 2.5 s a frame. The rest was rendered in 150-frame chunks, and their joins' small brightness steps smoothed (`blender/smooth_seams.py`). The final film: 3840 × 2160 H.264 (perceptually lossless) with AAC, 116 s, 556 MB.

## The garden's trees (pl-v2f.1, pl-v2f.2)

8 Dec 2026. Every cypress and orange tree was one identical smooth, lumpy skin. Now each kind has three seeded variants (height ±12%, width ±10%, the trunk leaning 2–5° to an upright crown, its own clumps), placed so neighbours differ; each tree's light-trace ellipsoid is its variant's. Crowns are leaves: thousands of small double-sided diamonds (vertex-coloured, lighter outside and toward the top), in clumps on the orange tree's shell over scaffold branches with oranges among them, and in upright sprays over the cypress's flame; a dark clumped heart well inside reads as the shadowed inside of a dense crown, so gaps are depth, not sky. Leaves are geometry, not alpha-tested cards: no new texture or cut-out material paths in three renderers, Godot's shadows pass sun through the gaps, and the cost (13–17k triangles a variant, instanced) is within the web's budget (60 fps in the court). The web draws tree materials double-sided.

## The beds planted (pl-v2f.3)

8 Dec 2026. The beds were a flat texture with roses painted on as dots. Now each holds a 3D planting (`garden.planting_mesh`): a clipped box hedge swept round inside the kerb (a rounded profile, its surface bumped as clipped twigs, mitred at the corners with the sections kept a hedge's width clear of them so the inner edge never folds), two rows of rose bushes either side of the trees (a dark heart, ~260 leaves, 9–14 blooms each, one colour a bush: crimson, pink or white, in the old painted proportions), and irises (violet falls with a yellow beard, lighter standards, sword leaves) alternating in pairs with red and flame tulips along the inside of the hedge. All four beds share one mesh (~32k triangles, instanced: one draw a bed on the web); `GardenBed.planting` names it, and Godot's space glTF and the web place it on the planting's ground. The texture keeps the ground cover and the hedge's band, without the painted roses. No light-trace cost: the planting is below the windows and casts its own shadows only in Godot. Web: still 60 fps in the court (GPU ~8 ms).

## Dappled tree shade on the web (pl-v2f.4)

8 Dec 2026. Godot's shadows pass sun through the gaps among the real leaves; the web traces each crown as an ellipsoid, so its shade was a smooth oval. Now `crownClear` reads leaf noise (two octaves of MaterialX noise: clumps at 2.6/m, gaps at 7/m) at the midpoint of the sun ray's path through the crown, `P + L·t_mid` (the ray parameter is the same in the ellipsoid's space and the world's), and lets sun through where it opens a gap, fewer through the crown's thick middle. The pattern is fixed in the world, so sunflecks lie still on the grass, roses and hedges and slide as the sun moves. The shade between flecks is deeper (the crown's density reached over the first 0.6 of a unit path, not the whole). Cost: none measurable (GPU time with and without the trees in the trace alike).

## Wind in the leaves (pl-v2f.5)

8 Dec 2026. Leaves, fruit, petals and stems sway. How freely a vertex moves rides in its colour's alpha, as 1 − alpha (`trees.with_sway`): the glTF materials are opaque, so alpha was never drawn, and every other mesh keeps alpha 1 and stays still. Trees: leaves and fruit from 0.5 at the crown's heart to 1 at its edge (the cypress from 0.35 at its foot to 1 at its tip), the dark heart at 0.4 of that, trunks and branches not at all; the beds: flowers fully, stems and border leaves from the foot up, roses a little, the clipped hedge not at all. Godot (`space.gdshaderinc` `swayed`) and the web (`main.ts` `swaying`) move them alike: a 4.5 cm sway at ~0.2 Hz under slow gusts, out of step from tree to tree, plus a ~1 Hz flutter of about a centimetre that differs leaf by leaf. Godot's is driven by TIME, which `--fixed-fps` steps exactly, so tours and films reproduce; its shadows sway with the leaves. `wind` (0–1) is a shader parameter for still days.

## Pomegranates and date palms (pl-v2f.6)

9 Dec 2026. Two more species, each with a source for its place in a Shiraz garden. **Pomegranate**: Pasargadae, the earliest Persian garden known, was likely planted with cypress, pomegranate and cherry ([Wikipedia, Persian gardens](https://en.wikipedia.org/wiki/Persian_gardens)). It is a small, open tree of narrow leaves and red fruit, standing in each bed's third nearer the cross path; the orange keeps the third toward the wall. **Date palm**: palms and sour oranges stand before the pool at Shiraz's Narenjestan-e Qavam ([ITTO](https://itto.org/iran/attraction/Narenjestan-Ghavam-garden), [Archnet](https://www.archnet.org/sites/3915)). Four palms stand in the paving a metre from the pool's rim, near its ends: an 8 m trunk and 26 fronds set by the golden angle, the young ones up and the old ones drooping, with hanging dates. The light trace's ellipsoid fits a palm's arching head more loosely (to 1.32), and its shade is light (density 0.45). Fronds sway with the leaves. Two species were deferred. The **oriental plane** (chenar) lined the avenues of Persian gardens ([Iranica](https://www.iranicaonline.org/articles/cenar-the-oriental-plane-tree-platanus-orientalis-l/)), but at 20–30 m it would roof this 25 m court. **Potted geraniums** in courtyards found no source.

## Birds in the garden (pl-v2f.7)

9 Dec 2026. Eight birds live in the court: four house sparrows, two white-eared bulbuls and two laughing doves. All three are recorded in Iranian gardens. eBird garden checklists in Iran list the laughing dove, the bulbul and the sparrow ([eBird](https://ebird.org/region/L29569664/bird-list)); the white-eared bulbul has been recorded in Shiraz ([xeno-canto](https://www.xeno-canto.org/contributor/DWUNQWXAGF?view=3)); and the dove feeds on the ground in gardens and orchards. Each bird is a low-poly body standing on its feet, with its folded wings painted on, plus one spread wing that is drawn mirrored for the other side and shown only in flight. The core (`persia/birds.py`) decides where every bird is at every moment. It writes a looped 240 s timetable of perches into the layout (`Bird.stops`: where, when it lands, when it leaves). Doves keep to the paving, the lawn and the rim; bulbuls to the crowns, the cypress tips and the hedges; sparrows go anywhere low and to the crowns. Godot (`birds.gd`) and the web (`birds.ts`) play the timetable back with the same arithmetic. A bird sits, glancing about every second or two (a ground feeder pecks), then flies a low arc to its next perch, flapping as it goes. Godot's clock is the sum of frame deltas, so `--fixed-fps` tours reproduce. The birdsong was already in place (`ambience.py`, a source over each bed).

## A true mirror for the water in Godot (pl-s92.1)

9 Dec 2026. Godot's water reflected by SSR, which knows only what is on screen: the arcade beyond the pool's far end, the dome and the sky above the frame were missing, and reflections faded at the screen's edges. Now a camera reflected under the water plane (`water.gd`) renders the scene into an HDR texture, untoned (its own copy of the environment: linear, exposure 1, no glow, SSR or SSAO), at half the picture's size. The water projects each of its points through that camera and shows the result with water's Fresnel (f0 0.02), lit as before where it doesn't reflect. While the mirror camera draws (its cull mask carries layer 20), the space shader discards everything at or below the plane, so the camera under the water sees only the world above it, without needing an oblique near plane, which Godot's Camera3D lacks. A single mirror serves the pool nearest the eye, moving its plane when you walk from the court's pool to the hammam's. It follows the film camera when a film renders offscreen. The web already did the same with three's reflector (`ReflectiveSurface`).

## Ripples on the water (pl-s92.2)

9 Dec 2026. The water ripples in both renderers with the same formula (`web/src/ripples.ts`, Godot's `space.gdshaderinc` `water_slope`). There is always a breeze: two crossing wave trains a few millimetres high. On top of it come up to eight rings, each a damped wave packet spreading from where something fell in. A ring moves out at 0.45 m/s with a 14 cm wavelength, broadening as it goes, fading with age and with distance, and is gone after 8 s. It's analytic (the clock and the rings' positions and start times are all it needs), so there is no simulation to step and nothing to drift between renderers. The surface's slope shifts where the water looks up its reflection and tilts the normal its Fresnel is taken from. The renderers keep the ring list: `drop(x, z)` in `water.gd` and on the web's `Ripples`. A Godot tour shot can drop rings at given moments (`"drops"`), and the clock is the frame deltas, so films reproduce. The web's old wandering-wave option for water gave way to the breeze; the polished floor keeps its blur.

## A pebble to throw (pl-s92.3)

9 Dec 2026. T, in Godot and on the web, throws a pebble where you look; on the web a click (one that isn't a drag) throws it where you click. It is thrown only if the aim meets a pool's water within 15 m, so you can't lob pebbles onto the paving. The pebble arcs from about where your right hand is (0.3 m down, ahead and aside of the eye). Its flight takes 0.35 s plus 0.05 s a metre, and its arc rises 0.15 m plus 0.08 m a metre. Where it falls in, it drops a ring (pl-s92.2), and seven drops splash up and fall back. Godot's tours can throw at the view's middle at given moments (`"throws": [seconds, ...]`), on the water's clock, so films reproduce. The plop is pl-s92.4.

## The plop (pl-s92.4)

9 Dec 2026. A pebble falling into the pool sounds. Like the fountain and the footsteps, the sound is synthesized by the core (`ambience.py` `_plop`). It starts with the slap of the splash (4 ms of bright noise, 0.9–7 kHz) and a low thunk (130–180 Hz) as the cavity opens. Then comes the ring of the bubble the pebble leaves behind (450–750 Hz, its pitch rising as the bubble closes: Minnaert, as in the fountain's bubbles), and a smaller, higher bubble after it. There are three variants, written as one-shot WAVs (`ambience/plop-1.wav` …). Godot (`sound.gd` `plop`) and the web (`SpaceSound.plop`) play a variant, never the same one twice running and a little detuned, placed where the pebble fell in and sent into the room's reverb, as every other source is. It is silent when the sound is off.

## Seeing into the pool (pl-s92.5)

9 Dec 2026. The water is no longer an opaque coloured sheet. Looking down, you see the pool's floor and sides, lined with turquoise glazed tiles in pale grout (`courtyard.render_pool_tiles`, 12.5 cm squares, each glazed a little differently). Across the pool, the mirror takes over by Fresnel. Godot (`space.gdshaderinc` `underwater`) and the web (`poolFloor.ts`) compute it the same way, without any geometry under the water. The eye's ray is bent into the water at the rippled surface (index 1.33), carried to the first of the pool's floor (`Pool.depth` below the surface, 0.6 m by default, now in the layout) or its sides, and the tiles are looked up there; the sides are taken to be in shade. What it hits is tinted by the water the light went through, down and back: red fades first, at 0.9 / 0.3 / 0.22 per metre, toward a deep teal. The result is lit as the surface's own colour was, by the sun and shadow on the surface, which puts the palms' shade on the floor where the surface sees it. The turquoise lining is a design choice, as in many Persian pools, not a record of this court's actual pool.

## The date palm's trunk (pl-v2f)

9 Dec 2026, at the owner's request ("add some character to the palm tree trunks"). The palms' trunks were plain cones. A date palm's trunk is a near-even column, clad in the bases of its old fronds (the "boots") left when the fronds are cut. They lie in the fronds' own spirals, a diamond lattice winding up the trunk, each boot jutting at its top edge over a dark groove. `trees._palm_trunk` builds the trunk from that lattice: 8 spirals each way, a boot every 16 cm up each, 3 mesh steps to a boot's side. The grooves are the mesh's own edges, so the boots' sharp top edges stay sharp. A horizontal grid of the same size (7k triangles) smeared them into a lumpy wobble. The trunk also has:
- a gentle bow
- a flare of roots at the ground
- boots worn smooth and greyer over the lowest couple of metres
- a ring of fresh-cut frond stubs under the crown

It has its own random stream, so the fronds are unchanged. Its foot is still where the lean sets it, and its top still on the crown's centre.

## Orosi windows (pl-51j.1)

9 Dec 2026. The Glass Hall's seven windows were arches of one continuous pattern. They are now orosi, set in carpentry as at Nasir al-Mulk's winter hall.

**Sources.** The look comes from the owner's reference photo (8 Dec 2026). The parts and their names come from [Destination Iran, "Orosi-Sazi Art"](https://destinationiran.com/?p=29315), a general article, not a survey:
- a fixed arched head
- a horizontal transom beam
- sashes below, in odd numbers of leaves (1, 3, 5, 7 or 9)
- a sill of 10–15 cm
- glass in azure, red, green, yellow and orange, seated in grooves in the wood

No measured drawing was found, so the sizes are estimates.

**The design.** `glass._draw_orosi` draws the carpentry over each glazed window's glass, cut to its arch:
- **The head:** a sunburst about the transom's middle, five rings of coloured glass, each ring's pieces in two colours by turns, split by radiating bars, more bars in the outer rings.
- **The transom and band:** a 9 cm transom; under it a band of ten small rectangular panes on a rail.
- **The sashes:** three leaves between mullions, over the sill, each of two columns of five stacked panes with a medallion at each pane's heart. The design's own pattern (the viewer's glass choice) shows round the medallions.

The open middle door has no carpentry: its sashes are raised out of sight.

**What follows from it.** Renderers colour the sunlight by the glass picture, so the orosi's light needed no renderer change. The sunburst, the band and the leaves' bars fall on the carpets as bands of coloured light, in Godot and on the web. A panel says how it is framed (`GlassPanel.frame`, "arch" or a world's own, here "orosi"). The drafting table's frame layer gets the carpentry too.

**Not yet updated.** The Blender bounce bakes predate the orosi, and more wood now stops some light (follow-up filed).

## The hall's vaults: painted flowers and patterned brick (pl-51j.2)

9 Dec 2026. The hall's vaults carried the same rose Hankin star tile as the arch faces. At Nasir al-Mulk they are *haft-rangi* tile of mainly rose colour with floral motifs ([Wikipedia](https://en.wikipedia.org/wiki/Nasir-ol-Molk_Mosque); [World History Encyclopedia, "Persian Seven-Colored Tiles"](https://worldhistory.org/Persian_Seven-Colored_Tiles); a [photo of the prayer hall's vault](https://bridgemanimages.com/fr/noartistknown/polychrome-tile-decorations-on-vault-of-prayer-hall-nasir-al-mulk-mosque-1876-1888-shiraz-iran-19th/photograph/asset/2595026)). Under the arches, in the owner's photo, is cream brick patterned in blue-glazed brick. `TileDesign.motif` now says what a tile texture paints: "stars" (as before), "floral" or "brick" (`persia/haft_rangi.py`).

**The vaults.** A painted floral field, 1.2 m to a repeat, drawn from the carpets' motif vocabulary. The composition is ours:
- at each crown, a great sixteen-petalled rosette with a blue heart, four palmettes on the axes and split-leaf arabesques on the diagonals
- at each repeat's middle, a cobalt rosette in a cross of rose arabesques
- small blue rosettes where neighbouring palmettes meet, and pink roses on leaf pairs in the gaps
- scrolling vines in leaf along the diagonals, each with two scrolls, joining it all into one network

The ground stays pale, so the glass's coloured light still shows on the vaults. The glazed tiles' joints, shading and crazing are kept.

**Under the arches.** Square brick faces, eight to the arch's width (about 6 cm), set in recessed joints, cream with a little variation, each with a lit and a shaded arris. Blue-glazed bricks pick out two interlaced lattices of diamonds, with a turquoise brick at each diamond's heart.

**Not done.** The square-Kufic panels in the spandrels are lettering, so they need a sourced inscription rather than invented script (follow-up filed).

## Carved capitals (pl-51j.3)

9 Dec 2026. The hall's spiral columns had plain flared bells under their square blocks. Their other model, the Vakil Mosque in Shiraz, has monolithic spiral columns "each with a capital of acanthus leaves" ([Wikipedia, "Vakil Mosque"](https://wikipedia.com/wiki/Vakil_Mosque); [Iranian Tours](https://iraniantours.com/?p=5217)). No description of Nasir al-Mulk's own capitals was found beyond "carved pillars" ([Lonely Planet](https://www.lonelyplanet.com/iran/shiraz/attractions/masjed-e-nasir-al-molk/a/poi-sig/451431/361016)), so the capital follows Vakil's.

`columns._acanthus` builds the capital:
- **The collar:** two rounded rings, an astragal and a smaller fillet, over the shaft.
- **The bell:** it flares toward the block and is clad in two tiers of eight upright leaves, the upper set between the lower. Each leaf swells from the bell, broad, with lobed edges and a groove down its midrib, and its tip curls out and over.
- **The shading:** hollows are darker and the curled tips lighter, in vertex colour.

It is one lathed skin with its radius carved, so it stays closed and outward-facing. The capital is a little taller (0.62 m from 0.5), so the leaves have room; the shaft is correspondingly shorter. The square block where the arches land is unchanged.

## The hall's walls and glaze (pl-51j.4)

9 Dec 2026. The Glass Hall's walls were plain generated plaster. After the owner's photo of the winter hall, they are now a wall texture (`haft_rangi.render_hall_wall`, asset `hall-wall`, 2.32 by 8 m to a repeat, taller than any wall), as it looks standing before it:
- a cream stone skirting
- buff brick in running bond (22 by 5 cm, lime joints) up to the arches' springing (4.2 m)
- a frieze of rose tile with ivory rosettes there
- pink plaster above, in the arched recesses the vaults leave on the walls

**The name trap.** The asset was first called `glass-hall-wall`. Godot's `space.gd` takes any material named `glass-…` for window glass and skips it, so the walls kept Godot's stock material and came out about seven times too bright. A material's name must not start with `glass-` unless it is glass.

**Glaze.** The core marks a textured part as glazed tile by its roughness: 0.6, `gltf.GLAZED_ROUGHNESS`. Parts named matte take 0.9; for the hall's vaults, the brick soffits are matte (`vaults.matte_parts`). Godot used to ignore glTF roughness. It now gives glazed tile roughness 0.4, so the room shows softly in the glaze at grazing angles, and a sun glint in `light()`: normalised Blinn-Phong (exponent 48) with Schlick's Fresnel, tinted by the glass the sun came through. Rendered with the glint on and off, the vaults differ by up to 199 levels where the sun catches them, so the light function's specular is kept despite `specular_disabled`. The web viewer does not draw the glint. The tile-to-tile colour variation the task asked for was already there (`tiles._glaze_and_joints`: each tile's glaze a touch lighter or darker, pooling, crazing, chipped corners).

## The hub's night sky: real stars, the last world's sky (pl-gdo.1)

9 Dec 2026, the owner's decision. The hub stays non-Persian neutral ground, so its sky is the real one, with nothing drawn on it: star positions and brightnesses come from a published catalogue (no Persian constellations, no girih), and it turns with sidereal time on the same clock as the sun. What links it to the worlds is where it is seen from: the hub shows the sky over the world you just came from, at that world's date and hour (for Persia, over Shiraz). Stepping into the hub, you look up at the same night. The same star sky is built once and also serves the Persian court at night (weather, pl-2rl.4). Star names or terms, if ever shown, come from the catalogue, never from memory.

The Glass Hall's bounce light was re-baked for the orosi and the brick walls (pl-51j.5). The hall's indirect light is now 4–11% dimmer, depending on the moment; the other rooms differ by about sampling noise. The bakes are generated files and are not committed.

## 2026-12-07 — Engine: Godot on the Mac now; the most beautiful game possible long-term
- **Decision:** Godot 4 on the MacBook Pro (M5 Max) for the game phase. This settles the engine question the fidelity spike left open, and corrects the reason given above for ruling Unreal out of the films (see the engine review below). The web build stays the version shared with friends and family.
- **Long-term goal:** the most beautiful game possible. Godot is the tool for now, not the ceiling; the work is organised so a later move to whatever renders best then costs as little as possible.
- **Rules that keep that path open:**
  - The Python core stays engine-independent: geometry, layouts, glass designs, sun maths, acoustics and light data export to glTF and JSON, and nothing exists only inside an engine's editor.
  - Cycles is the ground truth. A fixed set of reference views (e.g. Glass view 8:00 on 21 June, vestibule at dusk, dome chamber at noon) is rendered in Cycles and in each real-time renderer, so any engine can be scored the same way.
  - Signature effects are owned in code: the coloured sun-through-glass trace, building and column occlusion, and baked bounce probes port from the web to Godot and beyond, rather than depending on an engine feature.
  - Beauty comes mostly from art direction and materials (marble wear, glaze variation, dust in the air, the palette of Shiraz glass); generated materials upgrade every surface at once.
  - Defer new hardware until Persia is ready for a final-quality build; then reassess (a top NVIDIA card on Windows, or Apple GPUs if Epic's Mac ray tracing has matured).
- **Engine review (researched 2026-12-07):**
  - *Unreal 5:* best general realism (Lumen, Nanite, MegaLights, Substrate). **Correction to the fidelity spike:** Epic's "Using Colored Translucent Shadows" page lists Lumen GI and hardware ray tracing as *not* supporting translucent coloured shadows; only CPU/GPU Lightmass (static lights) and the Path Tracer (Thin Translucent shading model) do. So a ray-tracing GPU would not give Unreal the moving coloured sun through glass in real time. **Second correction:** Windows isn't strictly required for Unreal's hardware ray tracing: Epic's macOS requirements list hardware-ray-traced Lumen and MegaLights as Experimental on Apple Silicon M2+. The spike's `raytracing=0` was on an M2 Pro; the M5 Max has ray-tracing hardware and is worth a re-test with `r.RayTracing=1` if Unreal is reconsidered. Windows/DX12 remains Unreal's most mature path (NVIDIA GPUs, PC VR).
  - *Unity HDRP:* has ray-traced coloured shadows for directional lights (Color Shadow, with Thin/Box/Sphere refraction), the stained-glass effect built in, but HDRP ray tracing needs Windows/DX12 (Metal support only "explored" on Unity's roadmap), and Unity's 2026 render-pipeline strategy plans no new HDRP features (focus on URP). Not chosen.
  - *Godot 4:* weaker built-in realism than Unreal, but runs well on the Mac, text scenes, GDScript, and our own glass trace and baked probes port directly. Its strength in shipped games is art direction and atmosphere (Road to Vostok, Buckshot Roulette for 3D light and mood).

## The hub's night sky (pl-gdo.3)

9 Dec 2026. The hub's sky is the real one, per the owner's decision above. Its pieces:

- **Stars:** the Bright Star Catalogue, 5th revised edition (Hoffleit & Warren 1991, NSSDC/ADC catalogue V/50), from the Harvard–Smithsonian copy (`http://tdc-www.harvard.edu/catalogs/bsc5.dat.gz`, read by its ReadMe's byte layout). These are the 9,096 stars of the naked-eye sky, to about magnitude 6.5. `core/data/bright_stars.csv` is the catalogue cut to the columns used (`core/stars.bsc5_to_csv`; the source file's sha256 is in its header and in `core/stars.py`). The build turns it into `sky/stars.bin`, a manifest entry of kind `stars`.
- **Turning:** the project's clock has a day and a solar hour but no year or longitude, so local sidereal time is taken from the project's own sun: its right ascension (for the declination every renderer uses) plus its hour angle. A star at the sun's place therefore stands exactly where `sun_direction` puts the sun, and the tests check this at four moments. Real stars check too: Polaris stays at the latitude, Vega is overhead on a midsummer night, and Orion and Sirius rise in the south-east on December evenings and set in the south-west before dawn. Godot's `--check_sky` gives the same positions as the core to 0.1°. Positions are J2000; precession since then (about 0.3°) is ignored.
- **Colours:** each star's temperature comes from its B−V colour by Ballesteros's formula (EPL 97, 34008, 2012). The colour is a black body at that temperature, seen through the CIE 1931 observer (the analytic fit of Wyman, Sloan & Shirley, JCGT 2013), in linear sRGB. Vega comes out (0.60, 0.69, 1.00). Night vision sees little colour, so Godot shows 60% of it.
- **Brightness:** each star's flux against a sixth-magnitude star, compressed (flux^0.6) so a display can hold Sirius at 1,500 times the faintest, with the brightest drawn slightly larger. Extinction (0.25 magnitudes per airmass, Rozenberg's airmass) and twinkle both grow toward the horizon. Stars are drawn as quads a few pixels across, far off, following the camera, so the walls hide them.
- **The Milky Way:** placed on the real galactic plane (the IAU pole, with the Hipparcos catalogue's J2000 constants; these match every star's catalogued galactic coordinates to a median of 0.004°). The band itself is drawn, not measured: widest and brightest toward the galactic centre, clumped by noise, with a dark lane along it near the centre where the Great Rift lies. A faint airglow sits at the horizon.
- **Which sky:** `stars.gd`'s `last_world` holds the latitude, day and hour of the world last visited. Until a world can send the player back it is Persia (Shiraz, day 172, 22:00); `--day` and `--hour` set it. The hub is always night, so it shows the stars above that world at that moment, sun or no sun. Its clock runs on in real time.

## The hub's night light (pl-gdo.4)

9 Dec 2026. With the roof gone, the hub's flat "night through a window" ambient light becomes a fill from the sky overhead (`lamp_light.gdshaderinc`'s `night_fill`, used by every hub surface and the Book's pages). The lamp stays the key light, warm and patterned; the night is cool and faint. A surface gets the share of the sky that the open top lets it see, its view factor: about 0.41 at the floor's middle (the parallel-rectangle formula, a 5 × 4 m opening 3 m up), 0.24 at a wall's foot and 0.5 at its top. `(0.5 + 0.5 n_y) · mix(0.4, 1, y/H)` follows those within about 0.04, ignoring what stands in the room.

The fill's strength (`SKY_FILL`, linear 0.08, 0.104, 0.18) is set by eye for a dark-adapted view, not taken from the drawn sky's radiance. At the drawn sky's own level (about 0.005) nothing in shadow would show. Compared at ¼, ¾, 1¼ and 10× this strength, it is where the lamp's dark cells turn night blue and the walls in shade read, while dark wood and the space under the table stay near black. Exposure stays at 1 under Filmic: its toe keeps the darks dark (in the default view, a quarter of the pixels are below 5 of 255 and the lamp-lit walls reach 150), with no auto-exposure to lift them. `--starlight` scales the fill and `--exposure` the stops.

## The sun's disc in Godot's sky (pl-2rl.2)

9 Dec 2026. Godot's sky was a uniform `ProceduralSkyMaterial`, its sun disc switched off, and its colours fixed: unlike the light model's sky term, it didn't dim with the daylight ramp, so the background stayed blue at night. It is now `day_sky.gdshader`, given the same `sun_dir` and `sky_radiance` (`SKY_COLOR × 0.8 × daylight`) that `set_sun` gives every surface. Looking straight up, it is still the uniform sky the light model and Cycles use, so reference views that show the zenith don't change. Toward the horizon it brightens (×1.7) and pales, as a clear, dusty sky does along a longer path through the air. The sun is a disc of the real apparent radius (0.2665°), limb-darkened by the linear law with u = 0.6 (the usual visible-light value). It has an aureole of forward-scattered light, and both redden below about 25° of altitude. They follow the light's strength ramp (0 at the horizon, full at 8°). The sky goes black at night, ready for the stars (pl-2rl.4). The sky shapes nothing's light (ambient is 0; indirect light is the probes'); it shows only directly and in reflections. The water's mirrors share its Sky resource, so they reflect the disc too.

The web viewer already had both, from three.js's `SkyMesh` (Preetham's analytic sky): its disc stands in the same place, at 7:00 on 21 June above the iwan's portal. Its glow is wider than Godot's; the two may be brought closer with the clouds (pl-2rl.1).

## Clouds over the courts (pl-2rl.1)

9 Dec 2026. One cloud field for every renderer, defined in `core/weather.py` and built into `sky/clouds.png` with its parameters in the manifest (kind `clouds`):
- **The layer and the field.** Clouds lie on a flat layer 2,000 m up. The field is a seamless noise read at two scales (4.2 km and 1.6 km to a repeat), each drifting with one wind (about 8 m/s from the west-north-west, a design choice, not a measurement), mixed 0.65 to 0.35, and cut at a threshold.
- **Cover.** Mixing two scales narrows the noise's spread, so a threshold of 1 − cover gave too little cloud (0.3 gave 20%). The threshold for each cover is measured once from the field instead (`cover_thresholds`, 21 steps in the manifest), so cover is the share of the sky in cloud: within 0.3% when checked at another place and time.
- **Precision.** The noise is stored at 16 bits across two 8-bit channels (high byte red, low byte green); filtering is linear, so renderers rejoin them after sampling. At 8 bits the steep cloud edges showed their steps as terraces. The drift follows the sky's clock (day and hour in seconds) plus the scene's running time, so films at a fixed frame rate always get the same clouds. It is computed on the CPU in double precision and passed wrapped into one repeat, because at day 172 the clock is 1.5 × 10⁷ s, past float32's reach.
- **Light.** A point is shaded where its ray toward the sun crosses the layer in cloud: a dense cloud takes 75% of the sun. That multiplies the coloured light through the glass too, so a passing cloud dims one patch on the hall's carpets while the next stays bright. Light that isn't traced per point (the baked bounce, the web's flat bounce and glass glow, Godot's light shafts) takes the sun's share where you stand.
- **The sky** draws the layer where the eye's ray meets it, fading into the haze toward the horizon and reading coarser mips further off. Clouds are bright where the sun lights them and brightest near the sun; they shade themselves where there's more cloud toward the sun, and they dim the sun's disc.
- **Renderers.** Godot sets global shader uniforms each frame (`clouds.gd`, `clouds.gdshaderinc`). The web uses `clouds.ts`, wired into `glassLight` (direct and outdoor sun) and a cloud dome just inside the camera's 100 m far plane (three.js's `SkyMesh` has clouds of its own; they're off, since they wouldn't match the shadows). Both pools reflect them: the web's reflector draws the dome, and Godot's mirrors share the sky.
- **Defaults.** The default is scattered fair-weather cloud (cover 0.3); `--clouds`/`?clouds=` change it. Comparisons with Cycles must use 0: Godot's `render.gd` has no clouds, but `world.gd` tours and the web need `--clouds 0` / `?clouds=0`.

## The moon (pl-2rl.3)

9 Dec 2026. The moon over Shiraz, in both renderers, computed in `core/moon.py` and ported line for line to `godot/moon.gd` and `web/src/moon.ts` (all three agree to six decimals at the same moments).
- **The year.** The project's clock has no year; the moon needs one. The owner chose **1876**, overridable with `--year` / `?year=`. Sources agree the mosque was begun in 1876 (completion is given as 1888 by most, 1887 — 1293–1305 AH — by Iran Daily). 1876 is also a year of the major lunar standstill: the moon reached +28.7° of declination that year (22° in 1888), so December's full moons rode almost to Shiraz's zenith. The full moon of 29 December 1876 passes within 1.5° of it, at midnight on the pool's axis.
- **The method.** Paul Schlyter, *How to compute planetary positions* (https://stjarnhimlen.se/comp/ppcomp.html): the mean elements of the moon and sun, Kepler's equation, every perturbation the page gives (12 in longitude, 5 in latitude, 2 in distance), parallax, apparent size (d = 1873.7″ × 60 / r) and phase. Checked against Fred Espenak's *Phases of the Moon 1801–1900* (NASA GSFC, from Meeus): at every tabled new, quarter and full moon of 1876 and 1888 the moon stands within 0.15° of the right elongation (17 minutes of its motion); the mean error over 1876 is 0.001°.
- **The clock.** The solar hour is taken as local mean time at Shiraz (52.5425° E, from Wikipedia's 29°36′36″N 52°32′33″E), so UT is the hour less 3.5 h. The project's 365-day count is mapped onto the year's own (in a leap year, day 60 on is a day later), so the moon's date is the one the caption shows. The moon is placed in the sky by the stars' own sidereal turning, from the project's sun, so it stands among the stars where it should; its lit side is turned toward the project's sun by the ephemeris's phase angle.
- **The face.** NASA SVS's CGI Moon Kit (Ernie Wright, Noah Petro; svs.gsfc.nasa.gov/4720), its LROC colour map `lroc_color_poles_1k.jpg` (sha256 b246064f…0109), reduced to grey at 512 × 256 (`core/data/moon_albedo.png`, built into `sky/moon.png`). Lit by the Lommel–Seeliger law, so a full moon is evenly bright to its limb; the dark side carries a little earthshine. Lunar east is taken from the frame's handedness, not its compass labels, so the face reads as from the earth (see pl-5xc).
- **Brightness.** By day the disc is about a third of the sky's luminance, pale as the daytime moon is. By night it, and its light, stand for eyes long adapted to the dark: a full moon lights the courts at about 1/23 of the sun (truly ~1/400,000), cool in colour, set by eye. The light falls off with phase by Schlyter's magnitude law (a quarter moon gives about a tenth of full).
- **The light.** Once the sun is down and the moon up, the moon is the key light: its direction replaces the sun's for every surface, so moonlight comes through the coloured glass and the recesses and is shaded by the clouds, with the same shadows. Its bounce reuses the bakes (they are linear in the light: the sun's bake for the moon's direction, scaled to its strength). Clouds take a little of its light.
- **The night.** Godot's world clock ran only from 4:00 to 20:00; it now runs round the clock, past midnight into the next day. `--fov` narrows the view (for close looks at the sky; the telescope, pl-2rl.6, will want it).
- **Found on the way:** the world is a mirror image of the real Shiraz (north = +z with east = +x in a right-handed frame): filed as pl-5xc for the owner.

## The world is no longer a mirror image (pl-5xc)

9 Dec 2026. Plans were authored as maps (x east, z north) and handed to the renderers unchanged. But Godot, three.js, glTF and Blender are right-handed with y up, and there x east with z north is a reflection. Light and shadow were consistent, but anything with a handedness was reversed: facing north along the pool the Glass Hall stood on your right (it lies west of the court, so on your left), the sun crossed the southern sky from right to left, and the stars and the moon's face were mirrored. Found while lighting the moon's crescents (pl-2rl.3); the owner chose to fix it before the stars came over the court.
- **The renderers' frame** is now x east, y up, **z south** (north = −z). The core still authors and computes in the map, where its sums are consistent; everything the renderers read is carried across once, at export, by `core/frame.py`.
- **`to_engine(layout)`** reflects z → −z exactly, keeping each wall's frame right-handed: a room's outline is reversed (still counter-clockwise), so each wall runs the other way, its u becomes −Ru and a point x along it becomes −x. Walls, panes and their textures are built from those frames, so an authored image (a glass design, an inscription) reads as drawn while standing where the reflection puts it. Openings, glass panels and their windows (kept in order, so `doors` still names the same ones), drum windows (x round the drum becomes C − x), bays, skylights, stairs, objects, views, columns, carpets, pools, beds, trees, birds, sounds, obstacles and solids all follow. Tests check every wall, opening, panel and window lands on the reflection of where it was, normals still into their rooms, the walkable area and massing reflected, and the Glass Hall on your left facing north.
- **Placed meshes** (vaults, dome, iwan, niches, the hammam's, the drafting table) are reflected in their own frame (`engine_mesh`: plan y → −y, faces turned) and placed at −rotation, which composes to the same reflection. Trees, birds and columns stand as they are.
- **The first playable's puzzle** is carried field by field (`engine_puzzle_json`): the arch and shards' wall points x → −x, floor points z → −z, a shard's turn back into the arch −(angle + π), the inscription's u → −Ru so it reads. Its glass images are mirrored left to right and the floor's shards top to bottom, so every pixel stands where the reflection puts it.
- **The renderers' own sums** negate z: the sun (Godot, web, Blender, Unreal), the stars' horizon basis (now a rotation, determinant +1), and so the moon; the wind goes out in the new axes (`weather.engine_wind`). The tours' cameras are reflected and their pans turn the other way.
- **Bakes** were re-made from the reflected space (they are local, not committed).

## Public, as Kaleidoscope
9 Dec 2026, the owner's decision. The repository is public, partial work and all, under a new name, **kaleidoscope** (github.com/schorndorfer/kaleidoscope): the game's instrument, and a name that isn't tied to its first world. The Python package and CLI keep `persian_light` / `persian-light`.
- **Licences, by kind of work** (README, "License"): Apache-2.0 for the engine-independent code; PolyForm Noncommercial 1.0.0 for each world's own code (`src/persian_light/persia/`), so the world can't be regenerated and sold; CC BY-NC 4.0 for content and every generated asset. Third-party material keeps its own terms (`NOTICE`).
- **History rewritten before publishing:** every commit's author and committer now use GitHub's private address, and old `pyproject.toml` versions no longer carry an email (`git filter-repo --mailmap` and `--replace-text`). The old repository, `persian-light`, keeps the original history, its pull requests and the beads data, and is private.
- **Beads stays private.** Its Dolt database records every change's author email, so `refs/dolt/data` was not pushed here and `.beads/config.yaml` syncs to the private `persian-light` repository.
- **The notebook and viewer are on GitHub Pages** (https://schorndorfer.github.io/kaleidoscope/), published by hand from Actions (`.github/workflows/pages.yml`).
- **Acknowledged openly:** the README says the project is built with AI coding agents and invites corrections from people who know Persian architecture, music and poetry.
- **Expert review waits for promotion.** The review (pl-pqa) was to come "before anything public". The owner's reading: that means before actively promoting the game; an open repository and site don't need it first.

## Two repositories: the public one and a studio
9 Dec 2026, the owner's decision. One public repository for the engine and every finished world, rather than one per world, and a private one, **kaleidoscope-studio**, where unfinished worlds are made. Since 1 December, 17 of the 18 commits that touched `core/` also changed Persia, and 14 of those a renderer too, so separate repositories would turn most engine work into several coordinated changes.
- **Why a studio at all:** the process seals a world's secrets until the owner has walked it, in a folder that would have been committed here, in public. The world's code and commit messages would give it away too.
- **How worlds cross over:** as one squashed commit without the sealed files (`docs/worlds/process.md`, "Two repositories").
- **Beads moved** from the private `persian-light` repository to the studio (`.beads/config.yaml`). The old repository keeps its copy as of that day, no longer updated, along with the original history.
- **Next:** making the world-building apparatus explicit in the code, separate from Persia, before a second world starts. A survey found Persia built into the shared parts: Shiraz as the default sky in `core/`, `assets/persia/` paths and roof names in the renderers, and the sky's assets built by Persia's package.

## A baseline before the apparatus is reorganised (pl-8xw.1)
9 Dec 2026. Two checks that Persia comes out of a refactor unchanged.
- **Assets:** `persian-light baseline` builds afresh and compares a hash of every file, and of every manifest entry, with `tests/baseline/assets.json`. The build proved deterministic (two builds differed only in `built_at`), so no tolerances are needed. Changing a column's flute depth by 0.0001 was reported in exactly the four entries it reaches. Hashes may differ on another machine or with other library versions.
- **Frames:** `tools/frames.py` captures ten Godot views and eight web ones, with time controlled in both (Godot's `--fixed-fps`; the web page's clock replaced from headless Chrome), and compares them in 8 × 8 pixel blocks and as whole-frame means. Identical runs match; a latitude one degree wrong is caught in 16 of the 18. The frames aren't committed: they can be captured again from any commit, with that machine's bakes.

## What a world is, as data (pl-8xw.2)
9 Dec 2026. A world was a build function, and everything else about it was assumed in `core/` and each renderer. `core/world.py` defines a `World`: id, title, place (latitude and longitude), year, start (space, view, day, hour), its shade for the hub's lamp, its assets' licence and its build function. `persia/world.py` holds the first. The manifest's `worlds` carries all of it but the function.
- **No defaults.** A world that forgot its place would silently get another's sky.
- **Checked against the build:** the start's layout and view and the shade must be among what was built, or the build fails.
- **Persia opens in the vestibule** (the owner's choice), at 9:30 on 21 December, as the web viewer already does. Godot doesn't read it yet: it opens in the Glass Hall at 9:00 on 21 June, and the hub's gate leads to the Glass Hall too. pl-8xw.5 brings both to the vestibule.

## The core without Shiraz (pl-8xw.3)
9 Dec 2026. The core's sun, stars and moon defaulted to Shiraz, and the moon to 1876, so a world that gave no place would have had Persia's sky. Place and year are now required arguments with no defaults, and Shiraz is `SHIRAZ` in `persia/world.py`.
- **One sky for every world.** The star catalogue, the cloud field and the moon's face were built by Persia's package. `core/sky.py` builds them once, into `assets/shared/sky/`, and the manifest lists them under the world `shared` (which no world may be called). The files are byte for byte what they were. Their entries no longer carry a latitude, longitude or year: those are the world's.
- **Clouds** still have one wind and one default cover for every world (`core/weather.py`). A world that needs its own weather will have to add it to `World`.
- **Checked south of the equator too,** where Persia never goes: the noon sun stands north, and the north celestial pole is below the horizon.

## The web viewer reads its world (pl-8xw.4)
9 Dec 2026. The viewer takes its place, year, opening space, view, day and hour, and the folder of its baked light, from the manifest's world (`web/src/world.ts`), and names no world in its code (a test checks). Persia looks the same: the eight reference frames, the opening view and the first playable all match.
- **The sky is compared as numbers.** The viewer ports the core's sun and moon by hand, and a frame doesn't show a moon a degree out, so `tests/test_renderer_skies.py` runs the viewer's own code and checks it against the core at Shiraz, Dunedin and Tromsø: they agree to six decimals.
- **Bakes for the published site** are now packed as `<world>/bakes/` (`site/README.md`), so one release can hold every world's.
- **Left alone:** the page's title, "Persian Light". It names the project, not the world, so it goes with the package's name (pl-8xw.10). Saved photos are now named for the world.

## Godot and Blender read their world (pl-8xw.5, pl-8xw.12)
9 Dec 2026. Godot takes `--world` (the manifest's first by default) and finds the world's place, year, start and files through `godot/worlds.gd`. No script in `godot/` or `blender/` names a world's place, paths or roofs (a test checks).
- **Godot opens where the world starts**, as the owner chose: Persia in the vestibule at 9:30 on 21 December, not the Glass Hall in June. The hub's gate leads there too. With the view, hour and day given, all the reference frames match, the aerial view among them.
- **Roofs are data.** `space.gd` and `aerial.gd` each kept a list of Persian mesh names. Now a placed mesh says which of its pieces roof a room (`PlacedMesh.roof`), and whether the bird's-eye view takes them off (`cutaway`; the hammam stair's soffit stays, as its steps are in the same mesh). The layout exports them with the flat ceilings as `roofs`, by glTF node name, and the build fails if the space has no such node. Skylights come off by the ids the layout already had.
- **Blender** takes the latitude of the layout's world from the manifest, or `--latitude`. Its sun is now one module, `blender/sunlight.py`, compared with the core's like the web's and Godot's.
- **The hub** shows the sky over the world beyond its gate, still on a midsummer night. The Book is the hub's own.
- **Unreal** (a spike) reads its latitude the same way; that script was not run.

## What worlds share, and its licence (pl-8xw.7, pl-8xw.6)
9 Dec 2026, decided by the owner. Code in `core/` is Apache 2.0, and a move there can't be taken back for copies already released, so only what any world needs moved out of `persia/`:
- **Build steps** (`core/build.py`): writing a layout with its acoustics, the whole space as one glTF, the ambient sounds, and the plaster and paving.
- **Small helpers**: a branch, a ball, unit vectors, vertex colours and the wind's sway (`core/shapes.py`); smooth noise (`core/materials.py`).

Everything else stays in `persia/` under PolyForm Noncommercial: the star patterns (Hankin, Penrose, girih) and their SVGs, columns, trees, carpets, glass, muqarnas and the spaces. They are Persia's grammar, and no second world needs them yet; if one does, the question comes back. (The drafting table's ports in `web/` and `godot/` already put the basic Hankin and Penrose constructions under Apache.)

The CLI now gives every world's meshes their bounds, leads any file an entry names with the world's folder, however deep (no more special cases for `recess` and `mask`), and fails on an entry whose file is missing. Persia's 255 files are identical.

## A second world, plain on purpose (pl-8xw.8)
9 Dec 2026. `tests/plain_world.py` is one room with one window, in the South Pacific, built only from `core/` and registered like Persia. The tests build it and load it in Godot, the hub included; `tools/frames.py plain <folder>` draws it in the web viewer, Godot and Cycles. The sun comes from the north, and the red and blue light falls on the same paving in all three.

It needed these edits outside its own file, each a place where Persia was still assumed:
- `core/frame.py` could only mirror windows with a `center_x`, as arches have. Now any outline works.
- The web viewer's caption needed every glass to be a star pattern. Other glass is now captioned by its id.
- The hub offered the Book's keys when there was no Book.
- Godot and the frames tool could only read `web/public/assets`; now `--assets` and `PUBLIC` name another folder.

**A world needs its light baked** (`blender/bake_bounce.py`): without it Godot lights rooms as if they had no roof, flat and grey. Baked, Godot and the web viewer agree.

## Checks on every push (pl-8xw.9)
9 Dec 2026. `uv run python tools/check.py` runs the gates a machine can check (lint, format, the web build, the tests, which build every asset), and GitHub runs the same command on every push to main and every pull request (`.github/workflows/checks.yml`). It ends by listing the gates it doesn't cover, so nobody takes a pass for all of them.
- **The tests take under 3 minutes, not 9:** seven of them each built all of Persia, and now share one build.
- **Lint passes everywhere but `prototypes/`**, kept as they were tried, and notebooks, whose cells are published text.
- **Not on GitHub:** `persian-light baseline` (its hashes were recorded on a Mac, and may differ on Linux) and anything that needs Godot, Chrome or Blender.

## Players see Kaleidoscope (pl-8xw.10)
9 Dec 2026, decided by the owner. The web viewer's title and loading screen and the Godot window say Kaleidoscope, as the repository does. The Python package and command stay `persian_light` and `persian-light`: renaming them would touch nearly every file for nothing a player sees.

## The notebook is Kaleidoscope; its first post, Persian Geometry (pl-79g)
9 Dec 2026, the owner's decision. The site takes the project's name, and its first post covers star patterns, girih tiles and the Darb-i Imam's two scales, after Lu & Steinhardt (2007), Tennant (2008) and Cromwell (2009). It replaces "Stars from polygons in contact", whose address redirects to it. The papers themselves stay out of git (`docs/references/` is ignored); `docs/references.md` cites them.

## Godot's eyes settle to what you look at (pl-d2t)
9 Dec 2026, the owner's choice from before and after pictures. Godot opens in the dim vestibule, and eyes adapted to that room alone turned the sunlit court beyond the arch nearly white. Now a brighter room in the gaze counts for most of the level (`godot/eyes.gd`): nine rays within 8° of where you look, followed over the plan through doorways. The opening view closes by 1.2 stops; the other named views stay within 0.05.
- **Not from the picture:** measuring the frame would let a bird or a ripple move the exposure.
- **Not the tone curve:** a higher white point brought back some blue in the sky, but dulled the court's own views. The sky through the arch stays white.
- **Not in the web viewer**, whose tone curve already keeps the court's colour there.

## The critic, the judge and /world (pl-gh3)
9 Dec 2026, adopted by the owner. `tools/review.py` runs the critic and the judge; `/world <name>` (`.agents/skills/world/`) runs one stage of `docs/worlds/process.md` and stops.
- **Separate processes, not `.claude/agents/`.** The plan was two agent files there, but a subagent of the builder's session is given the repository's instructions and its recent commit messages. Each now starts as its own Claude, in a new folder outside the repository that holds only its pictures (neutral names, no metadata), with only the Read tool, confined to that folder. The log is checked afterwards, and a run that strayed is refused.
- **First runs.** The critic scored two Persian frames and the judge checked the vestibule's repair (pl-d2t); each read only its own pictures. The judge said *gone*, for the right reasons.
- **Lines 5 and 9 left out.** A still has no sound, and the critic isn't told what a place claims to draw from. Asked anyway, it scored line 9 from what it happened to know.
- **Not trusted yet:** its scores count for nothing until they're compared with the owner's (pl-5a6).
- **`/world` refuses** anywhere but the studio, on the world's own branch, with public pushes disabled (`studio.py`, tested).

## The critic's first calibration (pl-5a6)
10 Dec 2026. The owner ranked 12 stills of Persia, two at a time, before anyone had seen the critic's scores for them.
- **Result:** of 66 pairs, the critic's average score ordered 43 as the owner did, 22 the other way and 1 tied. They agreed on the best few and on the worst.
- **Where they parted:** the critic put all four dark views (vestibule, dome, two of the bath) above the court, garden and iwan; the owner did the reverse, finding the rooms dark and short of detail and depth. That is 12 of the 22. Another 6: the critic's favourite, winter light across the Glass Hall's floor, was the owner's seventh.
- **By line, pairs with and against the owner:** 1 36/19, 2 40/8, 3 31/8, 4 9/6 (seven pictures), 6 41/10, 7 18/29, 8 36/18, 10 40/16; the rest tied.
- **So:** lines 3 and 7 now say that shade must hold detail, and `standard.md` says which lines count. The critic is used to find defects, not to choose.
- **Limits:** one run, 12 pictures, very different subjects, which the owner found hard to compare. The film's exposures were used, not the eyes' adaptation; only the vestibule was clearly darker than in play. No "good enough" mark came out of it: the page started the line in the middle, and the owner hadn't moved it. Next time it starts unplaced.
- **A disagreement isn't always the critic's mistake.** The owner: "My taste is also trainable, it's not immutable". So strong disagreements go back to them with the critic's reason, after they've judged for themselves.
- **Round 2, the same day, at the owner's request.** Five places, four versions of each (hour, exposure, or path-traced), compared only within a place. The question became "Which would you rather come across in the game?"; round 1's "Which is better?" hadn't been clear to the owner. Lines 3 and 7 were as reworded.
  - Of 30 pairs, the critic's average ordered 17 as the owner did, 10 the other way and 3 tied: not clearly better than chance (about 1 in 6 to do as well by luck). By line, with/against: 1 10/6, 2 6/6, 3 6/2, 4 1/2, 6 12/8, 7 7/5, 8 4/2, 10 11/4; the rest tied.
  - The owner would leave 17 of the 20 as they are. The critic averaged below 3 on 15, the owner's three refusals among them.
  - Brightness alone didn't decide it: the owner chose the brightest game-rendered bath but the darkest dome. Their reasons were light you can see in the air and rich colour in the glass. The path-traced bath and dome, clearer but with no haze, were two of the three refusals (pl-g4d). The third was the moonlit court, which they'd like to see done properly (pl-df8).

## Night over the courts (pl-df8)
10 Dec 2026, approved by the owner from before and after pictures. In Godot, the hub's real stars and Milky Way now stand over a world's courts, hidden by its clouds; the sky lights the shade; and the eyes open six times further after dark (`godot/moon.gd`, `night()`).
- **Graded, not physical.** Moonlight scattered by the air as sunlight is gives shade as light as the day's, and at eyes this open it looked like an overcast afternoon. So, as films do, the shade gets 0.4 of that light, a little bluer, and the sky is drawn darker than the moonlit ground.
- **A full moon truly hides all but the brightest stars.** Here it takes only the faintest magnitude, and the Milky Way: the owner asked for a sky filled with stars.
- **Not yet:** rooms are still very dark at night (pl-g4d).
- **The web viewer has the same night** (pl-8sx; `web/src/moon.ts` `night()`, `web/src/stars.ts`), compared with Godot's by `tests/test_night.py`. Its stars are drawn brighter, because its tone curve shows faint light darker, and its glass keeps the glow it had.
- **Godot's stained glass glows from outside at night too** (pl-98q; `LAMPLIGHT` in `godot/world.gd`), as if its rooms were lit; from inside it stays dark. Stars are sized against the picture's height, so a sharp screen or a supersampled film keeps them.

## Lamps in the Glass Hall (pl-7n6)
10 Dec 2026, in Godot, approved by the owner from before and after pictures. From the court the hall's windows glowed, but its open door showed black. Seven oil lamps now hang down the middle aisle, one to a bay, and are lit as the stars come out (`persia/lamps.py`, `Layout.lamps`, `godot/lamps.gd`).
- **Oil, not kerosene**, which became common in Iran only in the 1890s; the world's year is 1876. That comes from search summaries of Encyclopaedia Iranica, whose site refuses automated readers, so nobody here has read the articles. The lamps' shape, number and height are estimates: a question in `docs/expert-review.md`.
- **Dim on purpose:** the owner likes rooms dark with light that stands out (pl-g4d).
- **Cost, hall by night at 1600 × 900:** 13.6 ms a frame without lamps, 16.8 with. It was 20.4 until the swaying plants had their own shader: while every surface's shader could move it, Godot redrew all seven lamps' shadows every frame.
- **The web viewer lights them too** (`web/src/lamps.ts`), with Godot's numbers. It has no shadow maps, so each point's ray to a flame is tested against the columns, by row, as the sun's is. Cost in the hall at 1600 × 900, Chrome's frame limit off: 5.3 ms a frame without lamps, 6.1 with.
- **The glass is dark from inside at night**, in both. It shows its colour to whoever has the brighter light on its far side: by day people inside, at night people in the court. The web viewer's had glowed both ways; the owner agreed to the true one.
- **Not yet:** the bounced light is one flat value, not baked.

## The dome chamber, by day and by night (pl-g4d)

10 Dec 2026. The owner had ranked the dark rooms lowest: "a bit dark and lacking detail", wanting more detail and a hint of depth.

- **Walls:** blind arches set back in two tiers, with the door as the middle one (`persia/dome_wall.py`). They use the court arcades' recess shading, so there's no new geometry.
- **A wall with thickness:** the chamber's and the court's walls were sheets in one plane, so the door looked "like a 2-dimensional cutout" and sun leaked in along the floor (both the owner's words or finding). The chamber now stands 0.6 m back (`DOME_WALL`), and the door is a short passage: a shell room with a mesh lining.
- **The first puzzle starts at 9:45, not 9:30.** The dome's shadow moved with it, and now covers the shards from 9:34 to 10:26.
- **Godot's drum light** was coloured only inside the drum's circle, so it fell white on the walls and corners. It is now traced as the web viewer traces it.
- **Beams:** `Room.haze` brightens the sun in a room's air (Godot only). Denser fog was tried and dropped: it greyed the beams and hid the walls.
- **Eyes:** `daylight` 0.8 to 0.3 is a choice of look. The baked light measures about the same as the hall's.
- **Two lamps**, as the hall's. In a room with its lamps lit, the eyes settle as they do in the hall.
- **Wall textures start at the wall's end** in the space glTF too. Counting from the middle had put the court's door between two arches in Godot.
- **Web load time, nothing cached:** WebGL 2 loads in 34 s (84 s before this work), WebGPU in 15 s (17). The tests for which room a surface is in were chains of `select`, which nest each room inside the one before; the passage, a tenth room, took WebGL 2 to 154 s. They now run one after another. Set-back walls also share one shader: with one each, they had added 57 s.
- **Web seams:** a dotted line across the walls came from the GPU's choice of blur where the drum's ring of glass meets itself; surfaces now always use the sharp picture. Walls reach 2 cm below the floor, which closes most of the cracks of light at their feet.
- **Not yet** (both since done for the vestibule, below): in the web viewer, direct sun through this door reaches only the passage, since light there passes one doorway. The other doors are still cut from sheets.

## The vestibule, by day and by night (pl-g4d)

10 Dec 2026. The first room you see, kept plainer and darker than the dome chamber so the court is still a release.

- **Walls** (`persia/vestibule_wall.py`): brick, a flat panel of patterned brick in the middle of each wall, a plastered niche either side. The panel is flat because the bath's door is smaller than it and is cut at the wall's face; a set-back panel would have left the door's edge hanging in front.
- **The door** is a passage through a 0.6 m wall, with the dome chamber's lining turned round (`COURT_WALL`, `_passage`).
- **Moved:** the vestibule 0.6 m north; the baths 1.2 m north, so their door is in the middle of the wall. The ceiling went from 4.2 to 4.5 m: the door's arch had touched it.
- **One lamp**, hung at 3 m, not 2.75: lower, it met the point of the arch in the opening view.
- **The web's sun goes through a passage** into the room beyond (`Pane.beyond`): a ray must clear the arch at both faces of the wall. A first load on WebGL 2 takes 41 s (34 before).
- **Godot's shadow casters:** the vestibule has thick walls and a lid, against lines of sun along its ceiling. The earth behind the bath's stair reached a metre into the room and shaded its lamp; it now stops at rooms above ground.
- **The dome chamber's outside** (`dome-base`): under the drum there was nothing, so from the vestibule you saw into the chamber, lit orange at night (pl-izy).

## How brightly the lamps burn (pl-co2)

10 Dec 2026. The owner asked whether the lamps could be dimmed and brightened, "perhaps under the player's control, perhaps sort of randomly by day".

- **Each night has its own level**, between 0.7 and 1.2 of the lamps' designed brightness (`core/lamplight.py`). It's drawn from the date by an integer hash, not at random, so the same night always looks the same and before/after pictures stay fair. A night runs from noon to noon, so the level doesn't jump at midnight. Godot (`lamps.gd`) and the web (`lamplight.ts`) mirror the Python exactly; `tests/test_night.py` checks all three agree.
- **The player turns them** with `-` and `=` (`[` and `]` already move the clock), in steps of 0.1 from out to 2, for the visit. `--lamps` (Godot) and `?lamps=` (web) start them turned, for repeatable views.
- **One number scales everything a lamp does:** its light and shadows, the bowl, the haze, the bounce, and the glass seen glowing from the court.
- **The eyes don't make up for the level** from 0.5 up, so a turn of the keys plainly shows (the owner chose this over eyes that adjust, which hid most of the change: doubling the lamps looked only 1.4 times as bright). Below 0.5 the eyes open toward the room's own night, so turning the lamps right down brings the court and its stars back through the door.
- **No flicker:** an oil flame out of a draught barely moves, and a flickering lamp would make every shadow tremble.
- **Not now:** different levels for different lamps in one room. The shaders' bounced lamplight is one value per space (pl-r0p).

## The baths, by day and by night (pl-g4d)

10 Dec 2026. The last of the dark rooms. The owner had liked the hot hall for its "great shafts of smoky light"; the cold hall was blotchy brown plaster and nothing else, the bent passage black, and both halls black at night.

- **Walls** (`persia/hammam_wall.py`): stone at the foot, a band of turquoise and cobalt tile, mottled lime plaster above; in the middle of each wall a flat panel of cream and turquoise tile set on the diagonal, framed in turquoise; niches set back, palest of all, to catch the lamps. The cold hall's niches stand 1.8 m either side of the middle, where its door to the bent passage is, so on that wall the door takes a niche's place and frame (the doors don't line up, so you can't see through: pl-z4b). The hot hall has a niche in each outer bay and stone piers where the vaults' arches come down to the wall. The composition is ours (`docs/expert-review.md`).
- **Doors through walls** (pl-se8): 0.6 m between the stair, the cold hall, the passage and the hot hall, each door a lined passage (`hammam._through`, `PASSAGE_ASSET`; `dome_wall.passage_mesh` now takes its colours and heights). The cold hall moved 0.6 m east, the passage 1.2 m, the hot hall 1.8 m. Nothing else is placed by position (the kaleidoscope lies by the pool, wherever it is).
- **Lamps:** two in the cold hall, either side of the pool across the way in, hung from the dome; four in the hot hall, on the arches round the middle bay, clear of every oculus. Godot's shader now takes lamps in six rooms (`MAX_LAMP_ROOMS`). The web viewer lit lamps' rooms only above ground level; a lamp room now has its floor's height.
- **Godot's beams in the hot hall:** `haze` 3 (from 1), since its stars are only 0.64 m across. The web's shafts are its own and unchanged; they stand out a little less against the paler walls.
- **Godot's shadow casters:** the earth behind the baths' walls was 1 m deep, so through the new 0.6 m walls it stood in the next room and threw a hard-edged shadow from the lamps. Now a wall's earth stops short of any room behind it and round its corners, and the passages have none of their own. The bent passage got a lid against sun along its ceiling's edges, as the vestibule did (`tests/test_godot_hammam_light.py`).

## One window at a time (pl-0z9.2)

The drafting table set its pattern in all six east windows at once. Now its panel asks which one:
all of them, or one of the six, counted from the north. It starts on the window nearest the
table, the southernmost. The other five keep the glass they have, whether from the picker or
from the table earlier. This is the first step in making the glass (`docs/making-the-glass.md`):
a hall whose windows differ is one you have made.

- The core says which strip of the east glass picture is which window
  (`persia/drafting.py` `window_strips`, in the `hall-window` asset's `params.windows`). The
  arches stand side by side, so each strip runs from halfway to the window before to halfway
  to the next, and holds one arch's glass whole. The middle arch is the open door: it has no
  glass and no strip.
- Each renderer draws the pattern only inside the strip, over a copy of the glass as it
  stands. The web uses a clip on the canvas; Godot passes the strip and the current glass to
  `window_compose.gdshader`. Then it hands the whole picture to the pane, so the light
  through every window follows.
- For repeatable views: `?glass=east-3:6.6.6:30:Kashan` in the web viewer, and
  `--glass east-3:6.6.6:30:Kashan` in Godot (comma-separated there for more): a sentence
  (next section).

## Keeping the windows you make (pl-0z9.3)

The windows you set at the table are there when you come back, in both renderers. This is the
design note's sixth principle: what you make stays.

- **A sentence** describes one window: `east-3:6.6.6:30:Kashan` is the 3rd east window from
  the north (`east` alone: all of them), the tiling, the contact angle and the palette. The
  core's `persia/sentences.py` is the reference. `web/src/sentences.ts` and the static
  functions in `godot/drafting.gd` are held to it case by case (`tests/test_sentences.py`).
  It's the same form the `?glass=` and `--glass` views take.
- **Scale is its fifth word** (pl-0z9.4): `east-3:6.6.6:30:Kashan:0.6` draws the stars at 0.6
  of the glass's own size; written only when it isn't 1, so records kept before still read.
  Both tables have a Scale control, 0.3 to 1 in steps of 0.05. It came from the first
  resonance's measurement: the orosi's panes are too small for a star at full size.
- **The record** is the list of sentences that rebuilds the hall from its built glass, oldest
  first. A sentence for one window replaces any earlier one for that window; a sentence for
  all of them replaces the whole list. So it never holds more than six, and setting a window
  again doesn't grow it.
- **Where it's kept:** the web uses the browser's `localStorage`
  (`kaleidoscope/windows/<world>/<space>`); Godot uses `user://windows/<world>-<space>.json`.
  Choosing a built design for the east windows in the glass picker clears it.
- **Only when you're the one walking.** A run that's a picture, a recording, a tour or a test
  neither reads nor writes it, so the owner's windows never reach a test. In Godot that's any
  of `--shot`, `--frames_dir`, `--tour`, `--walk`, `--play`, `--glass`, `--drafting` or
  `--to_frame`, or a `tools/` script running the scene. In the web, a `?glass=` view keeps
  nothing. A test can name a record of its own: `--windows_record <file>`, or `?record=<name>`.
- **On the way in,** each kept sentence is set again as at the table. One naming a tiling,
  palette or window this build doesn't have is let go, with a warning. In the web the table's
  data then loads before the far meshes, so the windows are in before you look round. The
  built glass now applies only if nothing has been set since it was asked for, so a slow load
  can't paint over your windows.
- Not yet: undoing (going back to the built glass is the picker, for now), a sketchbook of
  every sentence you've set, and sharing them. These are the design note's open questions.

### Reflections at the foot of a wall (pl-ld9)

11 Dec 2026. In the web Glass Hall in winter, the bright line along the shaded
wall disappeared with `?noreflect`. The reflected view clips at the floor, and
a blurred sample near that edge can include sky. Fade the reflected part of
the stone over one to two sample widths from the floor outline. Measuring the
width in screen pixels keeps it narrow even at a grazing angle. The stone's
own light, the wall geometry and the pools stay as they were.

## The first resonance (pl-0z9.4)

When the light of the windows you make lands in the Glass Hall's niche as one whole
eight-pointed star, the hall answers. It is found by the light, never by a password: nothing in
this repository names a window, a day or an hour that answers (those are sealed in the studio).
The design is `docs/superpowers/specs/2026-12-10-first-resonance-design.md`.

- **The light test** (`persia/resonance.py`) traces points on the niche's back wall towards the
  sun, through the east wall, into the glass picture, and asks which star of each window's
  sentence lights them. It answers when one eight-pointed star lights a small core (0.15 m) and
  a body circle (0.24 m) round the niche's centre, lights none of a ring at 0.45 m, and is
  centred within 0.10 m; at heights the sun can reach, with the ring kept below the hood. The
  star must be eight-pointed like the niche's muqarnas. The body circle came later (owner,
  11 Dec 2026): renders showed stars answering that the edge of an arch head's light had cut.
- **What made it possible:** scale became the sentence's fifth word, and a window you set takes
  your pattern in its arch head too (light reaches the niche only through the heads).
- **Both renderers port the test** (`web/src/resonance.ts`, `godot/resonance.gd`), reading the
  niche and its numbers from the `hall-window` asset, and are held to the core point by point
  (`tests/test_resonance.py`) and on the sealed answers (the studio).
- **The moment** (`web/src/moment.ts`, `godot/moment.gd`), about half a minute: the light
  swells (a cloud drifts off the sun, or a clear sun strengthens), a setar phrase in Shur sounds
  from the niche, and the first couplet of Hafez's ghazal 490 is written word by word, with
  Gertrude Bell's English (her XXIV) fading in beneath; it holds, then fades. One at a time:
  the watch waits while it plays. It answers once a day for each window whose star is in the
  niche ("the same windows the same morning"): setting other windows while that star stays
  doesn't answer again. In Godot the text's shadow is deeper than the web's, since from below
  the hood the English crosses the lit star.
- **Only in the hall is the couplet written** (owner, 11 Dec 2026). Elsewhere the moment is the
  light and the setar, heard from the niche, far off; the ghazal still goes into the Book, so
  you find out from it. The ports learn the niche's room with its numbers (`room`).
- **What's found is kept,** as the windows are (`found` beside their record), and the hub's
  Book holds ghazal 490 only once it has been found (`"found_by": "niche"` in `divan.json`).
- Not yet (Beads): a reed pen's true stroke order (pl-0z9.6), found ghazals in the web
  (pl-0z9.7), the second resonance (pl-0z9.8), a recitation (pl-0z9.9).

### Girih from the Godot drafting table (pl-5nc)

Godot can set girih and Darb-i Imam in one east window or all of them. The
core supplies a finite drawing for each. To cover the long wall at every
scale, the compositor mirrors the central patch, five drawing radii either
side of the origin. Only the pattern repeats. The wood, openings and window
selection stay in panel coordinates. The straps keep their 54° angle. This
is a mirrored repeat of the table drawing, distinct from the continuous
patch grown for the built glass.

### Glass Hall window depth (pl-6sq.2)

Keep the orosi glass and courtyard threshold on the original east plane.
Build the brick piers and arched returns 45 cm into the hall, an estimate
from the winter hall photographs. Use the glass outlines for the returns
and leave the floor continuous through the open middle bay. The masonry
travels with the hall vault mesh but stays visible when the roof is hidden.

### Ornament around the orosi (pl-6sq.3)

The east wall repeats one generated texture per bay. Pale brick follows
the pointed arch, with floral diamonds on the shoulders and blue patterned
brick above. The recesses keep their own plain brick material. The pattern
is an interpretation of the winter hall photographs, drawn procedurally.

### Orosi joinery (pl-6sq.4)

Four tall glazed leaves share a rail beneath three transom panels. The
centre transom spans both middle leaves. Only the outer two dividing
posts continue into the arch. The proportions and inset wooden feet
are estimated from winter hall photographs 031–034. Keep this joinery
in the shared frame overlay so authored and player-drawn glass agree.

### Fixed orosi arch glass (pl-6sq.5)

Stagger twelve-petal flowers around the quarter posts and place six-point
stars in the gaps. The Shiraz head uses brighter colours drawn from the
winter hall reference. The fixed frame supplies the flowers in both engines.
When the player sets a window, the drawing occupies the head between the
posts. No photograph is embedded in the texture.

### Original Shiraz sash glass (pl-6sq.6)

Each of the four lower leaves has two ten-petal flowers, with partial
flowers at its edges. The outer pair have blue centres and the middle
pair gold. This interpretation of the winter hall photographs belongs
to the default hall asset alone. Keep the drawing overlays clear and
the puzzle's separate glass unchanged even though it shares the preset.

### Scattered daylight in the Godot orosi (pl-6sq.7)

In the matched Glass view at 09:30 on day 355, fixed exposure showed
that the shaded courtyard made the lower panes almost black. Keep the
screen behind each pane and add a diffuse sky contribution that falls
away against bright backgrounds. Use the courtyard shadows and the
web viewer's 0.35 scattering coefficient for backlit sunlight. Fade
both terms out by sunset. The brightness mask approximates which
texels are wood or lead. Apply this only to the inside of the hall's
east glass. The projection onto the carpet still uses the original
transmission texture so the same light is not counted twice.

### Sunlight through the orosi (pl-6sq.8)

Use the Blender reference sun's 0.53° diameter to set a minimum texture
filter width for light projected through the east windows in both engines.
The footprint grows with distance from the pane. This approximates the
solar disc with texture filtering while retaining the pixel footprint at
a distance. The visible window and the air's fixed mip level stay unchanged.

Compare the Glass view at 08:00 on day 172 with clear skies. The four
lower panels reach the rug together at this hour. Regenerate the local
indirect lighting after geometry or original glass changes using the
Blender command in docs/worlds/building.md. The sky and 17 solar bakes
predating the new masonry missed its shadow and the revised glass colours.
The recomputed bounce is subtle on the brick. Keep it at the baked level.

### Closing wall and hood seams (pl-4cz)

Sample vaulted wall tops at the same 24 intervals as the vault mesh. Keep
paired vaulted walls 1 mm inside their rooms so the steep springing still
meets the wall. A niche wall sits flush with its hood and overlaps its rim by 0.1% in the GLB. Subdivide the risers,
crown and curved wall at the same points as the cells to avoid gaps within
the hood. Godot also backs solid vaulted end walls and the area below raised
windows with shadow casters. Allow glass to overlap the aperture for oblique
rays, as in the plain test world.

## The drafting table's lamp (pl-0z9.10)

A hanging fānūs over the corner of the Glass Hall's drafting table, its glass the last design
drawn at the table: something to draw you to the table, another source of coloured light, and
a thing worth looking at in its own right (owner, 12 Dec 2026). The design is
`docs/superpowers/specs/2026-12-12-drafting-lamp-design.md`.

- **The lantern** (`persia/lantern.py`): an octagonal prism of glass 0.5 m tall and 0.19 m
  round, its base 1.4 m above the floor so a pool of its light falls on the table top, on a
  chain from the vault, with brass posts, a pierced cap and a candle. Its place and size reach
  the renderers through the `drafting-lantern` asset's params, never by name.
- **Its light** is the hub shade's rule on a prism: the ray from the flame to each lit point
  leaves through one of the eight panes, whose glass (lead and all) colours it; through the
  pierced cap it falls in small spots on the vault, through the open base plain. The core's
  `glass_at` is ported to `web/src/lantern.ts` and `godot/lantern.gd`
  (`lantern_light.gdshaderinc`) and held to it point by point (`tests/test_lantern.py`).
- **Its glass** is a strip once round it, the windows' stars at the drawn scale, nudged to a
  whole number of repeats so the pattern closes. Drawing at the table changes it as the
  controls change, not only when a window is set; girih and the Darb-i Imam, which can't be
  set in the windows, leave it as it was. Until anything is drawn it is the table's opening
  design (4.8.8).
- **Kept** with the windows: the web under `<record>-drawn`, Godot in `windows-drawn.json`
  beside the windows' record (a file of its own, so the windows' record keeps its old form).
  The board opens on the design kept, so it and the lantern never disagree. Runs that keep
  nothing still show what's drawn.
- **Lit day and night**, as bright as one of the hall's oil lamps; the lamp keys leave it
  alone (it is the table's own candle). Approved from pictures (owner, 12 Dec 2026), the
  web's first, then Godot's beside them.
- **No source** for such a lamp in this hall: it is our composition, and the expert review
  asks what would have hung there.

### 2026-12-12 — The hub remembers the answering window (pl-0z9.5)

Godot keeps the most recent answering sentence and its source world separately from
the editable windows and the Book's discoveries. On the next hub visit the drafting
renderer wraps that design around the lamp. The shade, its projection and the gate's
inlay share one texture. An absent or unreadable design leaves the given shade in place.

Until worlds have authored connections, follow manifest order, wrapping at the end.
With Persia alone the gate still opens onto Persia. An explicit `--world` takes precedence.
