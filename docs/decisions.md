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
- Star containment is guaranteed only for regular polygons. Irregular tiles (girih) will need Kaplan's ray-length rules.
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
**Result** (write-up: [`fidelity/README.md`](fidelity/README.md)): on the M2 Pro, Unreal's Lumen gives bounce for free but can't colour sunlight through glass without hardware ray tracing, and runs at ~48 fps; the web viewer keeps its exact coloured patches, and indirect light baked from Cycles into probes makes it read like the path tracer for under ~1 ms. Recommendation: keep the plan (web, then Godot for Phase 2 with the glass trace and probes, Unreal in Phase 3). **The engine decision is the owner's, still open.** Not tested: Godot, a full day of bakes, generated materials. The log of how we got there:

- Both comparison renderers take what the core already exports (the space glTF and the layout's named views) and the same sun formula, so all three render the same scene from the same view at the same hour and date. `blender/reference_render.py` path-traces a view in Cycles (stained glass as transparent glass tinted by its texture). `unreal/` is a Blueprint-only Unreal 5.8 project whose content is generated: `Scripts/explore.py` imports the glTF with Interchange (axes: Unreal = (x, z, y) × 100 cm), `Scripts/render_view.py` sets sun, sky, camera and a fixed exposure and takes a screenshot. Unreal's generated folders are ignored.
- First finding, from the Cycles reference: at 9:30 on 21 Dec the court's south wall and the dome chamber shade most of the Glass Hall's east glass. The web viewer's light test lets nothing outside a room block the sun, so it draws coloured patches there that couldn't exist (pl-blr). Part of the gap to the fidelity we want is correctness, not lighting technique.
- Unblocked (Xcode's Metal Toolchain installed). Unreal renders through Movie Render Queue (`unreal/Scripts/render_mrq.py`): an editor screenshot catches the imported materials while their shaders still compile (Unreal draws its world-grid placeholder meanwhile; recompiling the glTF master material from Python doesn't wait), while the render queue warms up and waits. It needs the editor kept open (`-ExecCmds="py …"`: `-ExecutePythonScript` closes it a few frames after the script returns) and quits from the queue's own finished callback.
- First like-for-like comparison, Glass view, 9:30 on 21 Dec (`docs/fidelity/glass-view-2026-11-29.jpg`; exposures not yet matched). Web: brightest and most saturated; glass drawn unlit so it glows; bounce is a flat term, so vaults and side walls are evenly dark. Cycles: the truth: with the court's buildings shading the glass, little coloured light gets in and the open door does most of the lighting. Unreal Lumen: soft, believable bounce for free (vaults and walls lit from floor and door), but the glTF's cut-out glass imports opaque, so no coloured sun comes through at all, the project's central effect. Next: matched exposures, Unreal translucent stained glass (and whether its coloured shadows work without hardware ray tracing on this Mac), then the web's baked bounce.
- Exposures: the sunlit court through the open door already reads alike in all three (web 0.21, Cycles 0.21, Unreal 0.28 linear; Unreal set 0.4 stop darker). Inside the hall they differ: Cycles' vaults sit about 5 stops below the court, Unreal's about 0.7, the web's about 1. Real interiors are several stops darker than sunlit outdoors, so both real-time renderers over-light the hall, but check Cycles' sky strength before leaning on the number.
- The deciding comparison, 8:00 on 21 June, when the sun is on the glass (`docs/fidelity/glass-view-june-morning.jpg`): Cycles throws coloured patches from the stained glass across the carpets; the web viewer throws the same patches in nearly the same pattern (its exact per-pixel trace holds up against the path tracer); Unreal, with the glass made translucent (`unreal/Scripts/stained_glass.py`), throws white ones. Its shadows ignore a translucent surface's colour unless hardware ray tracing is on, and this M2 Pro has none in Unreal (`raytracing=0`). So on this Mac Unreal gives the bounce for free and loses the project's central effect; the web keeps the effect and lacks the bounce.
- Unreal's real-time cost, same scene (8:00, 21 June, translucent glass), game mode at 1180×888 with Epic scalability defaults, vsync off, CSV profiler over 1,200 frames: GPU-bound at a median 21 ms a frame (about 48 fps; p95 23 ms; game thread 1 ms). The web viewer holds its 60 fps cap in its default views on the same M2 Pro, so the web is not the slower path here, though the two aren't drawing the same thing (Lumen's bounce versus the web's per-pixel glass trace) and Unreal's quality settings are untuned. Launch: `UnrealEditor PersianLight.uproject /Game/Spike/Space -game -windowed -ResX=1180 -ResY=888 -csvCaptureFrames=1200 -ExecCmds="r.VSync 0,t.MaxFPS 0"`; the CSV lands in `~/Library/Application Support/Epic/UnrealEngine/5.8/Saved/Profiling/CSV/`, and the game doesn't quit on its own afterwards.
- Baked bounce on the web (`docs/fidelity/glass-view-june-baked.jpg`): `blender/bake_bounce.py` path-traces the hall's indirect light into a grid of probes, 0.5 m apart, each holding the light from six directions (an ambient cube; probes rather than lightmaps because the viewer builds its rooms from the layout, not from the space glTF, and probes light any geometry by position and normal). It bakes all light minus the sun's direct light, which the viewer already traces exactly. `?bake=hall-jun21-0800` uses it in the hall's zone in place of the flat terms, scaled as the direct light is so Cycles' bounce-to-sun ratio holds. Result: the web view now reads like Cycles (dark side walls and column, bounce on the vaults, the floor's contrast), keeps the exact coloured patches Unreal can't make here, and costs under about 1 ms. 21,840 probes bake in 37 s. Open: a bake holds one moment, so a day needs several bakes blended by sun position (probably per hour per season, and per room); the glass itself is still drawn unlit and glows; probes 0.5 m apart can leak at thin walls (none seen in the hall).

## 2026-11-29 — Buildings shade windows across a court
- The light test stopped only at columns: sun outside a room went unobstructed, so the Glass Hall's southern glass caught winter-morning sun that the court's south wall and the dome chamber block (found by the Cycles reference, pl-ocm). Now the core exports each room's mass as boxes (`Layout.massing`): a roofed room's footprint up to its height; a dome chamber as a square up to the drum, the drum and the dome (three boxes); a court's walls as 0.3 m slabs outside it; and extra solids (the iwan's pishtaq). A ray toward the sun is blocked by a box only if it's still inside it after leaving the room through the pane, so the room's own box, and the court wall that is the room's window wall, never count.
- Same test in the core (`core/sunlight.solid_blocks`), the shaders (`solidClear`, a slab test) and the puzzle's CPU check. Each pane gets the boxes that stand at least partly outside its wall; each frame the CPU switches on only those its room could reach, swept toward the sun (`sweepReaches`), so most are off at any hour.
- The first playable had to move: through the southernmost window there's no sun at all from mid-November to the solstice. It now uses the second window south of the open door; the panel is on the west wall just north of the niche, lit mid-January to mid-February at about 7:25-8:00; and the playable opens on 1 February at 9:30. That morning the shards are sunlit about 7:50-8:50 and 10:25-11:30, with the dome chamber's shadow passing over them between (the 9:30 start is in it), and the panel is lit about 7:20-8:00: both steps fit one morning, and the repair needs the clock too.
- Cost: no change at default settings (60 fps in the Glass, Pool and Muqarnas views). Under overload (full-resolution shafts) the box tests show: Glass view 39 → 32 fps at 100 steps, Pool view 60 → 50 at 130 (`?nobuildings` gives back the old numbers exactly). Branching the tests by room and by on/off made no difference.

## Prototype
- v0.1 "The Glass Hall": https://claude.ai/artifact/X1cj4wYwnnowyBJTqBY8pd (source in `prototypes/glass-hall/`)
  - Three south-facing pointed-arch windows; glass generated live with Hankin's polygons-in-contact (8/12/6-fold), contact-angle slider, Shiraz/Isfahan/Kashan palettes.
  - Exact sun-through-glass lighting on floor/walls via a per-fragment ray to the window plane; optional volumetric light shafts.
