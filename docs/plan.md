# Persian World — preliminary plan

*Draft, 27 Nov 2026. Web first → Godot for a game → Unreal only if needed.*

## Vision
An explorable world of Persian-inspired architecture where **light is the main character**: sun moving through stained glass, geometry generated rather than hand-placed, spaces built on compression and release (dark vestibule → bright courtyard). It begins as a contemplative place you can also learn from, and later becomes a game.

**Pillars**
1. Light as time: each space has hours when it "performs."
2. Geometry as grammar: one system generates glass, tile, screens, domes, vaults.
3. Threshold and enclosure: moving between spaces is itself the experience.
4. Water and reflection: pools double the architecture and the sky.
5. Sound as architecture: every space sounds like its shape and materials (a ringing dome, a close and wet hammam, an open courtyard), and music and poetry belong to the places as much as glass and tile.

### Worlds between worlds
Persia is the first of several worlds, all reached from a shared in-between place: a quiet hub that belongs to none of them, inspired by the Wood between the Worlds in C. S. Lewis's *The Magician's Nephew*. Each world is built on its own generative idea, the way Persia is built on geometry and light (possible later worlds: Gothic tracery and rose windows, Japanese joinery and paper screens, Andalusian water gardens).

- **The hub has its own character.** It is not Persian, or it stops feeling like neutral ground: calm, timeless, unhurried. The way a world shows itself there (a pool, a doorway, a window) is ours to design; take the idea of an in-between place from Lewis, not his wood, pools or rings. Current design (see [`game-concept.md`](game-concept.md)): a quiet room in a house at night, where a shadow lamp's pierced, glass-coloured shades throw a world's pattern onto the wall, and the completed mosaic of light becomes the gate.
- **Water links to pillar 4.** Pools are a natural candidate for the passages: the courtyard pool in Persia could reflect the sky and also be a way back.
- **Persia is the only world through Phase 1.** Multi-world work in Phase 1 is limited to the core split below and a grey-box hub with a single passage (milestone 1.6).

## Guiding principle: engine-independent core
Everything that is *ideas* (patterns, tilings, architectural layouts) lives in a Python package and exports standard files. Engines are only renderers. Moving from web to Godot to Unreal then means rebuilding the renderer, not the world.

```
src/persian_light/ (Python) ──► web/public/assets/ (SVG, PNG, glTF, JSON) ──► web/ (Three.js)
  tilings, Hankin stars,          glass textures, meshes,                     later: godot/, unreal/
  girih, muqarnas, layouts        room/zone layouts
```

With more worlds coming, the core has two layers. A **world-agnostic layer** holds what every world shares: the layout format, exporters, the manifest, light-through-material data, and passages between spaces and worlds. **World grammars** plug into it; Hankin stars, girih, muqarnas and the Persian palettes are the first. The manifest and asset paths get a per-world namespace (e.g. `assets/persia/…`, `assets/hub/…`). Do this split before Persia grows much larger; it is cheap now and painful later.

**Sound follows the same principle.** The core computes each space's acoustics from its layout (volume, surface materials, domes, niches) and exports them alongside the geometry: reverb parameters or generated impulse responses, plus where sound sources sit (fountains, channels, windcatchers). Renderers only play them back. Scales and modes for music are data in the core too, so a world's sound grammar travels with its visual one.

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
| 1.4 | Spaces | Glass Hall v2 (after Nasir al-Mulk's winter hall: east-facing orosi doors, vaulted bays, spiral columns, carpets, polished floor) → Courtyard / chahar bagh with reflecting pool → Dome chamber (ring of windows) → Muqarnas iwan → Underground hammam/qanat | L |
| 1.5 | Explainer layer | In-world drafting table; construction overlays and animations; build a pattern and watch it appear in the architecture. Music and poetry too: hear a dastgāh and see its intervals, try a phrase in it; find an inscription, hear it recited, see its meter scanned | M |
| 1.6 | Sound, atmosphere and polish | Room acoustics from the core (reverb per space via Web Audio convolution); spatial ambient sound (water in channels and fountains, dripping in the qanat, wind through windcatchers, birds in the garden, footsteps that change with stone, carpet and tile); synthesized instruments that can play Persian intervals; dust and particles, photo mode, loading/streaming between spaces; a grey-box hub with one passage into Persia, so streaming is built for crossing between worlds from the start | M |

**Muqarnas** needs its own generator (tiered cells on a 2D plan) and is the riskiest geometry; spike it early in 1.2 even if it ships in 1.4.

**Exit gate → Phase 2** when:
- 3+ connected spaces run smoothly on the MacBook Pro
- The core generates at least 3 pattern families and exports clean glTF
- A one-page **game concept** exists, answering the questions below — drafted in [`game-concept.md`](game-concept.md); confirm it by play-testing

**Gate passed 29 Nov 2026** (the owner's call): all three hold; the play-tests that confirm the concept carry into Phase 2.

## Phase 2: Godot game
Goal (engine confirmed by the fidelity spike, 29 Nov): turn the world into a game with a core loop, using Godot 4 (text-based scenes, Python-like GDScript, SDFGI bounced light, good on Mac).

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
- Story or no story? Tone references: *The Witness*, *Journey*, *Monument Valley*, *Gris*. The hub-and-worlds frame gives structure without much story: each world can open the next, and the hub is where you return.
- What does the player do in the hub, and what (if anything) do they carry between worlds?
- Session length and scope a solo developer can realistically finish.

## Phase 3: Unreal (optional)
Only if one of these becomes true: near-photoreal light is the selling point, VR is central, or a Windows PC with a strong GPU joins the setup. Likely scope: a high-fidelity or VR edition of finished content, not a rewrite of the game. Check Unreal's Apple Silicon feature table (Lumen, hardware ray tracing) at that point.

**Light is the main character, so the first condition may already hold.** Before committing to Godot, run the fidelity spike in Next actions: it decides whether Riven-level light and materials are reachable on the web or Godot, or whether Unreal should move earlier. Most of the cost of high fidelity is art content (materials, wear, detail, set dressing), which is the same in any engine; what Unreal mainly saves is building bounced light ourselves.

---

## Risks
- **Scope creep**: the world is endlessly expandable. Each phase has an exit gate; add spaces only after the previous one is finished. Multiple worlds multiply this: no second world starts before Persia passes its Phase 1 exit gate.
- **Borrowing from Narnia**: the in-between place is an idea we take, not scenery we copy. Keep the hub's look and the way passages work our own.
- **Muqarnas complexity**: the spike worked and no fallback is needed (see decisions). What remains is generalising the cell plan to historical shapes for the iwan.
- **Cultural care**: draw from real precedent with respect; keep a reference log (`docs/references.md`); consider review by someone with expertise in Persian architecture, and in Persian music, before the game is actively promoted.
- **Assets and licensing**: procedural or self-made assets only; reference photos are for study, never shipped. The same for sound: synthesized or self-recorded by default; any real recording or performance needs a licence or a collaborating musician. Poetry: the original Persian texts are public domain; use public-domain translations or our own.
- **Audio performance**: convolution reverb and many spatial sources cost CPU; budget audio alongside the frame budget.
- **Web performance**: volumetric light and dense geometry are expensive; keep a frame budget from 1.3 onward.

## References to collect
- Buildings: Nasir al-Mulk (Shiraz), Sheikh Lotfollah and Darb-i Imam (Isfahan), Kashan merchant houses, Yazd windcatchers, Fin Garden
- Acoustics: the Ali Qapu music room (its vase-shaped niches, traditionally said to tame echo); the echo under the main dome of the Shah (Imam) Mosque, Isfahan
- Music: the dastgāh system and the radif; instruments (tar, setar, santur, kamancheh, ney, daf)
- Poetry: Hafez and Saadi (both buried in Shiraz), Rumi; Persian quantitative meter (ʿarūż); inscriptions in the buildings above
- Geometry: Lu & Steinhardt, *Science* 2007 (girih quasicrystals); Craig Kaplan on star patterns from polygons in contact; Jay Bonner, *Islamic Geometric Patterns* (2017); Eric Broug's construction books; the Topkapı and Takht-i Sulayman muqarnas plans

## Status
- 1.1 done (PR #1).
- 1.2 part 1 done: Archimedean tilings, Hankin stars, SVG and glass PNG export, wired into `build-assets` and shown in the web viewer.
- Muqarnas spike done: a generated half-dome niche hood, exported as GLB and shown in the viewer. Approach confirmed (see decisions).
- 1.2 done: girih tiles, strapwork and patch growth, with girih glass presets and SVGs. Lu–Steinhardt subdivision deferred (see decisions).
- 1.3 done: WebGPU renderer (WebGL 2 fallback, TSL shading), sun and sky through the day and year, reusable lit-by-glass material, first-person and touch controls, frame-time overlay and budget, volumetric light shafts. Task tracking is in Beads (`bd ready`).
- 1.4 started: layout format from the core (rooms, openings, views, walkable area); columns as light occluders; Glass Hall v2 rebuilt after the winter hall of Nasir al-Mulk (east-facing orosi doors, 7 × 3 vaulted bays, 12 spiral columns, carpets). Core split into `core/` and `persia/` with per-world asset namespaces. Then the courtyard, dome chamber, muqarnas iwan and an underground hammam (rooms at their own level, stairs, oculi as one skylight), all connected.

Phase 1 exit gate: 3+ pattern families ✅ (Hankin, girih, muqarnas); clean glTF export ✅ (one validated GLB per space); connected spaces ✅ (courtyard, Glass Hall, dome chamber, muqarnas iwan and the hammam below ground, plus the vestibule); game concept drafted ([`game-concept.md`](game-concept.md)), to be confirmed by play-testing.

## Next actions
1. The 1.4 spaces are all built and connected: vestibule, courtyard, muqarnas iwan, Glass Hall, dome chamber, and the hammam down a stair from the vestibule. The game concept (pl-kss) is drafted in [`game-concept.md`](game-concept.md).
2. Play-test the rough in-browser first playable (`?space=first-playable`, pl-kss.1) with someone seeing it fresh: restore the broken window, then find the winter-morning hour its light lights the hidden panel beside the niche. First notes from building it are in [`game-concept.md`](game-concept.md): the symmetry choice reads well; the angle can be brute-forced; the hour needs a reason to look at the west wall.
3. Sound: early reflections and reverb that changes between spaces (the spike is done: Glass Hall reverb from its layout, 4.4 % of a core).
4. Fidelity spike: how close can the Glass Hall get to *Riven*-level light and materials, and in which engine? Two versions of the same core-exported hall, compared side by side at the same sun times:
   - **Web:** global illumination baked with Blender Cycles (scripted from Python) at about five sun times, blended as the hour changes; physically based plaster and tile materials generated in the core (glaze variation, grout, chipped edges, dirt where light reaches least); bloom, exposure adaptation and pool reflections.
   - **Unreal 5 on the Mac:** the same GLB with Lumen and the same sun, a day or two of setup, no hand-made art.
   - Record quality, frame cost and effort per version in `docs/performance.md` and a decision entry. The result settles the engine for Phase 2 and whether Phase 3 moves earlier.
   - **Done 29 Nov; decided: keep the plan (Godot for Phase 2, Unreal stays Phase 3):** [`fidelity/README.md`](fidelity/README.md). On this Mac Unreal can't colour sunlight through glass (no hardware ray tracing); the web with probes baked from Cycles reads like the path tracer at under ~1 ms. Recommended: keep the plan. Since then: bakes across the day for every roofed room, blended by sun position, and lit glass. Not yet built: generated materials.
5. Branching prototype (see "Branching" in [`game-concept.md`](game-concept.md)); **text prototype built 29 Nov** (`prototypes/branching/`, first notes and the decision input in the concept; a fresh play-test to come): a text-only Python program with a deterministic tree from path hashes, generated room descriptions, and two or three hidden endings (one at a Hafez meter's address, one at a symmetry path), to test whether hunting rare endings is fun. Make the quasicrystal room (girih → Penrose; see the concept) one of its hidden endings, at the Fibonacci word's address. Before building the room itself: the Lu–Steinhardt girih subdivision and a Penrose generator in the core, sourced from the paper.
6. Hub spike, the shadow lamp (grey-box, toward milestone 1.6's hub with one passage); **built 30 Nov in Godot** (`godot/hub.tscn`, see decisions): the lamp, and the gate (line the thrown pattern up with the wall's inlay and it opens into Persia): a point light inside a pierced, coloured shade projecting a core-generated pattern onto a room's walls, using the glass-light approach with a point source in place of the sun; then the wall turning into the passage into Persia when the projected pattern completes.
