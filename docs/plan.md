# Persian World — preliminary plan

*Draft, 27 Nov 2026. Web first → Godot for a game → Unreal only if needed.*

## Vision
An explorable world of Persian-inspired architecture where **light is the main character**: sun moving through stained glass, geometry generated rather than hand-placed, spaces built on compression and release (dark vestibule → bright courtyard). It begins as a contemplative place you can also learn from, and later becomes a game.

**Pillars**
1. Light as time: each space has hours when it "performs."
2. Geometry as grammar: one system generates glass, tile, screens, domes, vaults.
3. Threshold and enclosure: moving between spaces is itself the experience.
4. Water and reflection: pools double the architecture and the sky.

## Guiding principle: engine-independent core
Everything that is *ideas* (patterns, tilings, architectural layouts) lives in a Python package and exports standard files. Engines are only renderers. Moving from web to Godot to Unreal then means rebuilding the renderer, not the world.

```
src/persian_light/ (Python) ──► web/public/assets/ (SVG, PNG, glTF, JSON) ──► web/ (Three.js)
  tilings, Hankin stars,          glass textures, meshes,                     later: godot/, unreal/
  girih, muqarnas, layouts        room/zone layouts
```

---

## Phase 0: Prototype ✅
- **The Glass Hall v0.1**: https://claude.ai/artifact/X1cj4wYwnnowyBJTqBY8pd (source: `prototypes/glass-hall/`)
- Proved: Hankin pattern generation (8/12/6-fold), exact sun-through-glass lighting via a ray to the window plane, volumetric shafts, a palette system.

## Phase 1: Web world
Goal: a small, connected, beautiful world in the browser, plus enough play-testing to know what the game is.

| # | Milestone | Contents | Size |
|---|---|---|---|
| 1.1 | Repo and toolchain | uv package (`src/persian_light`, pytest, ruff, numpy/shapely); `web/` (Vite + Three.js, TypeScript); `build-assets` CLI writing to `web/public/assets/` | S |
| 1.2 | Geometry core v1 | Port Hankin from the prototype; Archimedean tiling library; girih tiles + subdivision; exporters (SVG, glass PNG, JSON) with tests | M |
| 1.3 | Renderer foundation | WebGPU renderer with WebGL fallback; sun/sky system; reusable "lit by glass" material; first-person + touch controls; performance budget (60 fps on M-series) | M |
| 1.4 | Spaces | Glass Hall v2 (columns, carpets, polished floor) → Courtyard / chahar bagh with reflecting pool → Dome chamber (ring of windows) → Muqarnas iwan → Underground hammam/qanat | L |
| 1.5 | Explainer layer | In-world drafting table; construction overlays and animations; build a pattern and watch it appear in the architecture | M |
| 1.6 | Atmosphere and polish | Ambient audio (water, wind, footsteps), dust and particles, photo mode, loading/streaming between spaces | M |

**Muqarnas** needs its own generator (tiered cells on a 2D plan) and is the riskiest geometry; spike it early in 1.2 even if it ships in 1.4.

**Exit gate → Phase 2** when:
- 3+ connected spaces run smoothly on the MacBook Pro
- The core generates at least 3 pattern families and exports clean glTF
- A one-page **game concept** exists, answering the questions below

## Phase 2: Godot game
Goal: turn the world into a game with a core loop, using Godot 4 (text-based scenes, Python-like GDScript, SDFGI bounced light, good on Mac).

| # | Milestone | Contents |
|---|---|---|
| 2.1 | Technical spike | Import Glass Hall assets from core; rebuild the glass-light shader; compare SDFGI vs baked lightmaps |
| 2.2 | Mechanic prototype | Grey-box the core mechanic chosen in the concept; test it quickly |
| 2.3 | Vertical slice | One complete area at final quality: puzzles, audio, save/load |
| 2.4 | Production | Remaining areas, progression, onboarding |
| 2.5 | Release | Targets to decide: Steam (Mac/PC), itch.io, maybe iPad |

**Game-concept questions to answer during Phase 1**
- Core loop: light puzzles (redirect, filter, time the sun)? Restoring broken glass by rediscovering its geometry? A wordless journey through spaces?
- How much does the player *make* (patterns, glass) vs *find*?
- Story or no story? Tone references: *The Witness*, *Journey*, *Monument Valley*, *Gris*.
- Session length and scope a solo developer can realistically finish.

## Phase 3: Unreal (optional)
Only if one of these becomes true: near-photoreal light is the selling point, VR is central, or a Windows PC with a strong GPU joins the setup. Likely scope: a high-fidelity or VR edition of finished content, not a rewrite of the game. Check Unreal's Apple Silicon feature table (Lumen, hardware ray tracing) at that point.

---

## Risks
- **Scope creep**: the world is endlessly expandable. Each phase has an exit gate; add spaces only after the previous one is finished.
- **Muqarnas complexity**: spike early; fall back to simpler vaulting if needed.
- **Cultural care**: draw from real precedent with respect; keep a reference log; consider review by someone with expertise in Persian architecture before anything public.
- **Assets and licensing**: procedural or self-made assets only; reference photos are for study, never shipped.
- **Web performance**: volumetric light and dense geometry are expensive; keep a frame budget from 1.3 onward.

## References to collect
- Buildings: Nasir al-Mulk (Shiraz), Sheikh Lotfollah and Darb-i Imam (Isfahan), Kashan merchant houses, Yazd windcatchers, Fin Garden
- Geometry: Lu & Steinhardt, *Science* 2007 (girih quasicrystals); Craig Kaplan on star patterns from polygons in contact; Jay Bonner, *Islamic Geometric Patterns* (2017); Eric Broug's construction books; the Topkapı and Takht-i Sulayman muqarnas plans

## Status
- 1.1 done (PR #1).
- 1.2 part 1 done: Archimedean tilings, Hankin stars, SVG and glass PNG export, wired into `build-assets` and shown in the web viewer.
- Muqarnas spike done: a generated half-dome niche hood, exported as GLB and shown in the viewer. Approach confirmed (see decisions).
- 1.2 done: girih tiles, strapwork and patch growth, with girih glass presets and SVGs. Lu–Steinhardt subdivision deferred (see decisions).
- 1.3 done: WebGPU renderer (WebGL 2 fallback, TSL shading), sun and sky through the day and year, reusable lit-by-glass material, first-person and touch controls, frame-time overlay and budget, volumetric light shafts. Task tracking is in Beads (`bd ready`).
- 1.4 started: layout format from the core (rooms, openings, views, walkable area); columns as light occluders; Glass Hall v2 rebuilt after the winter hall of Nasir al-Mulk (east-facing orosi doors, 7 × 3 vaulted bays, 12 columns).

## Next three actions
1. Finish Glass Hall v2: spiral columns with capitals, then tilework, carpets and the polished floor.
2. Generalise the muqarnas plan to more cell shapes, ahead of the iwan space in 1.4.
3. Start the game-concept notes (Phase 2 exit gate) while building 1.4.
