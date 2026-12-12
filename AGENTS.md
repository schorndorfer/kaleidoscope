# Kaleidoscope

Explorable worlds where light is the main character, reached from a quiet room between them: geometry generated rather than hand-placed. The first is Persia, sun through stained glass. (The Python package and CLI are still named `persian_light`, the project's first name.) Phase 1 is a web world; Phase 2 a Godot game; Phase 3 (optional) Unreal.

- Plan: `docs/plan.md` (phases, milestones, exit gates, risks)
- Decisions log: `docs/decisions.md`. Append an entry whenever we settle something non-trivial.
- New worlds: `docs/worlds/process.md` (how one is made) and `docs/worlds/standard.md` (what it must meet); `docs/worlds/building.md` is the guide to adding one in code. Unfinished worlds, sealed files and the beads data live in the private `kaleidoscope-studio` repository, never in this public one.
- Several agents at once (owner, integrator, workers): `docs/agents.md`
- Performance budget: `docs/performance.md` (frame-time overlay with `?stats`; record each space's numbers).
- Starting point: `prototypes/glass-hall/index.html`, a single-file Three.js (r128) prototype. Treat it as a reference implementation; don't build on it in place.

## Core principle
Everything that is *ideas* (tilings, Hankin stars, girih, muqarnas, room layouts) lives in the Python package (shared parts in `core/`, each world's grammar in its own package) and exports standard files (SVG, PNG, glTF, JSON). Engines only render. Never hand-edit generated assets; change the generator and rebuild.

## Layout
```
pyproject.toml          uv project (Python ≥3.12), package mode
src/persian_light/
  core/                 world-agnostic layer: never imports a world (a test checks)
    build.py            the build steps any world calls: layout, space, sounds, surfaces
    shapes.py           small shapes, vertex colours and the wind's sway
    geometry.py         2D helpers (regular polygons, line intersection, centroid)
    tilings.py          Archimedean tilings as lattices; tile_region()
    mesh.py             Mesh (plan coords, z up, per-face part names), rgba()
    gltf.py             Mesh → GLB (rotates plan z-up to glTF y-up)
    panels.py           GlassPanel: a glass rectangle on a wall holding windows of any shape
    bays.py             BayGrid: bays, pointed arch profiles, vault surface heights
    layout.py           spaces: rooms, wall planes/outlines, openings, columns, carpets, sounds, views, walkable area → JSON
    acoustics.py        room acoustics from a layout: RT60 per band (Sabine/Eyring), impulse response WAV
    sky.py              the stars, clouds and moon every world shares, built into assets/shared/
    world.py            World: what a world is, as data (place, year, start, the hub's shade, build function)
    space_gltf.py       a whole space as one validated GLB (named nodes, shared meshes, layout in extras)
    frame.py            from authored maps (z north) to the renderers' frame (z south): to_engine(), as_placed()
    dome.py             a dome on pendentives: its geometry and drum windows
    stairs.py           the mesh of a straight flight of stairs
    materials.py        seamless plaster and paving, and noise
    sunlight.py         where the sun stands, and what it lights through a window
    moon.py             where the moon stands, and its phase
    stars.py            the Bright Star Catalogue and sidereal time
    lamplight.py        how brightly the lamps burn: each night's own level, and the player's turn
    weather.py          the cloud field and the wind
    ambience.py         synthesized ambient loops and footsteps; where a layout's sounds go
    music.py            plucked, struck and drum voices, and modes as intervals
  persia/               the first world's grammar
    hankin.py           Hankin stars (polygons in contact), rosettes
    pattern.py          tiling + stars → Cells; default contact angles
    palettes.py         Shiraz / Isfahan / Kashan colours, per-cell jitter
    girih.py            girih tiles, strapwork, regions; grow_patch() by backtracking search
    muqarnas.py         muqarnas hood from a 2D cell plan (triangles, squares, jugs) → Mesh; opening_outline()
    vaults.py           vault and arch mesh for a BayGrid, in the Persian manner
    columns.py          spiral-fluted columns with base and capital → Mesh
    carpets.py          lachak-toranj carpet textures (medallion, corners, border, abrash)
    windows.py          ArchWindow (two-centred pointed arch); GLASS_HALL_PANEL
    glass.py            stained-glass PNG masked to arches (Hankin or girih designs)
    svg.py              layered SVG: Hankin patterns, girih (with hidden tiles), muqarnas plans
    glass_hall.py       the Glass Hall layout (after Nasir al-Mulk's winter hall)
    girih_subdivision.py  girih within girih, after the Darb-i Imam
    penrose.py          Penrose rhombs as a base for star patterns
    motifs.py           curvilinear motifs: palmettes, split leaves, vines
    tiles.py            glazed star-pattern tiles, seamless
    haft_rangi.py       painted tile fields and patterned brick for the Glass Hall
    dome.py             the dome chamber's pendentives, drum and dome → Mesh
    iwan.py             the iwan round its muqarnas hood → Mesh
    trees.py            cypress, orange, pomegranate and palm → Mesh
    garden.py           planted beds: hedges, roses, border flowers
    birds.py            the garden's birds and their rounds
    courtyard.py        the court: its pool, beds and arcaded façade
    hammam.py           the sunken bath: stair, cold hall, hot hall
    nasir_al_mulk.py    the connected spaces as one layout
    first_playable.py   the first puzzle: the broken window
    drafting.py         the drafting table's mesh and data, and which strip of the glass is which window
    sentences.py        the hall's windows as sentences (east-3:6.6.6:30:Kashan), kept between visits
    resonance.py        the first resonance's light test: a star of light in the Glass Hall's niche (ported: web/src/resonance.ts, godot/resonance.gd)
    lamps.py            the hanging oil lamps (the Glass Hall, the dome chamber, the vestibule)
    lantern.py          the drafting table's lamp: a hanging fānūs whose glass is the last design drawn (ported: web/src/lantern.ts, godot/lantern.gd)
    dome_wall.py        the dome chamber's walls and outside, and the passages through the court's walls
    vestibule_wall.py   the vestibule's walls
    hammam_wall.py      the baths' walls (the cold hall's and the hot hall's)
    dastgah.py          the dastgāh modes; tar, setar, santur and daf
    divan.py            the Book's text, with checks on it
    manuscript.py       the Book's pages
    world.py            PERSIA, the World
    build.py            build_assets(): every Persian asset, paths relative to the world folder
  baseline.py           hashes of everything build-assets makes, to prove a refactor changed nothing
  cli.py                build-assets: runs each world in WORLDS into assets/<world>/, the shared sky into assets/shared/, writes one manifest
tests/                  pytest
godot/                  the Godot project (godot/README.md); worlds.gd finds a world's files
blender/                path-traced references, baked light and film tools
unreal/                 a fidelity spike
site/                   the published notebook (Quarto)
web/                    Vite + Three.js (TypeScript), reads web/public/assets/ (?world=, default the first)
web/public/assets/      generated, git-ignored: manifest.json, shared/ and one folder per world
tools/                  check.py: the checks GitHub runs
                        review.py: the critic and the judge, each a Claude that sees only its pictures
                        frames.py: reference frames from both renderers, captured and compared; `plain` draws the test world
                        web_sky.mjs, godot_sky.gd, godot_night.gd, godot_lamps.gd: the renderers' sun, moon, night and lamps, for the tests
                        godot_tour_input.gd: keys and mouse while a scene runs, for the test that tours ignore them
                        godot_eyes.gd: the exposure Godot's eyes settle to, for its test
prototypes/             single-file experiments
docs/                   plan.md, decisions.md, performance.md, references.md, worlds/
```
The repo uses uv's package layout (`uv init --package`); the CLI lives in `src/persian_light/cli.py`. A new world is a package beside `persia/` that defines a `World` (`core/world.py`), registered in `cli.WORLDS`.

## Commands (keep this section current)
- `uv run python tools/check.py`: every check GitHub runs on a push (lint, format, the web build, tests), and a list of the gates it doesn't cover. Run it before a commit
- `uv run pytest`: tests. Those that read Persia's built assets share one build (`built_manifest`, `tests/conftest.py`)
- `uv run ruff check . && uv run ruff format .`: lint and format
- `uv run persian-light build-assets`: regenerate everything into `web/public/assets/`
- `uv run persian-light baseline`: build afresh and check every asset is the same as recorded in `tests/baseline/assets.json` (about 90 s). When a change to the assets is intended, run it with `--update` and commit the file with the change
- `uv run python tools/frames.py capture frames/<name>`, then `compare frames/<a> frames/<b>`: the same views from Godot and the web viewer before and after changing a renderer (about 3 min a capture; needs the bakes, Godot and Chrome)
- `cd web && npm install`: first-time web setup (Node 22+)
- `cd web && npm run dev`: dev server at http://localhost:5173
- `cd web && npm run build`: type-check and production build

## Conventions
- Python: type hints, numpy for vectors, shapely for polygon operations; pure functions in the core (no global state); every generator has a test that checks geometry invariants (e.g. Hankin star vertices lie inside their polygon; tilings have no gaps or overlaps within a test region).
- 2D pattern space is unitless; scale is applied at export. 3D world units are metres, y up. Plans are authored as maps (x east, z north); every export goes through `core/frame.py` into the renderers' right-handed frame, x east, z south (north = -z), so the sky and the building are not mirrored (pl-5xc), matching the prototype.
- Web: one reusable "lit by glass" material that ray-traces each fragment toward the sun through window planes (see the prototype's `through()` GLSL). Keep a 60 fps budget on Apple Silicon.
- Assets: procedural or self-made only. Reference photos are for study, never shipped.
- Commits: small and descriptive; don't commit generated assets.

## Agent skills
- `.agents/skills/beads/`, `.agents/skills/launch-task/`, `.agents/skills/integrate/` and `.agents/skills/land-the-plane/` are committed so everyone who clones the repo has them. Edit them here, and keep any global copies in `~/.agents/skills/` identical to these.
- Several agents may work here at once: the owner, one integrator (started with `integrate`, in the main checkout, the only one to push to `main`) and workers (each started with `launch-task`, in a worktree of its own, handing their branches over with `land-the-plane` labelled `ready-to-land`). An issue closes only once its commits are on `origin/main`. The roles: `docs/agents.md`.
- `.agents/skills/world/` is `/world <name>`: one stage of `docs/worlds/process.md`, then stop. It refuses to run outside `kaleidoscope-studio`.

## Owner
Will writes Python by preference; explain non-obvious JS/TS or shader choices briefly in comments or the PR description.

<!-- BEGIN BEADS INTEGRATION v:1 profile:minimal hash:46cd31e7 -->
## Beads Issue Tracker

This project uses **bd (beads)** for issue tracking. Run `bd prime` to see full workflow context and commands.

### Quick Reference

```bash
bd ready              # Find available work
bd show <id>          # View issue details
bd update <id> --claim  # Claim work
bd close <id>         # Complete work
```

### Rules

- Use `bd` for ALL task tracking — do NOT use TodoWrite, TaskCreate, or markdown TODO lists
- Run `bd prime` for detailed command reference and session close protocol
- Use `bd remember` for persistent knowledge — do NOT use MEMORY.md files

**Architecture in one line:** issues live in a local Dolt DB; sync uses `refs/dolt/data` on your git remote; `.beads/issues.jsonl` is a passive export. See https://github.com/gastownhall/beads/blob/main/docs/core-concepts/sync-concepts.md for details and anti-patterns.

## Agent Context Profiles

The managed Beads block is task-tracking guidance, not permission to override repository, user, or orchestrator instructions.

- **Conservative (default)**: Use `bd` for task tracking. Do not run git commits, git pushes, or Dolt remote sync unless explicitly asked. At handoff, report changed files, validation, and suggested next commands.
- **Minimal**: Keep tool instruction files as pointers to `bd prime`; use the same conservative git policy unless active instructions say otherwise.
- **Team-maintainer**: Only when the repository explicitly opts in, agents may close beads, run quality gates, commit, and push as part of session close. A current "do not commit" or "do not push" instruction still wins.

## Session Completion

This protocol applies when ending a Beads implementation workflow. It is subordinate to explicit user, repository, and orchestrator instructions.

1. **File issues for remaining work** - Create beads for anything that needs follow-up
2. **Run quality gates** (if code changed) - Tests, linters, builds
3. **Update issue status** - Close finished work, update in-progress items
4. **Handle git/sync by active profile**:
   ```bash
   # Conservative/minimal/default: report status and proposed commands; wait for approval.
   git status

   # Team-maintainer opt-in only, unless current instructions forbid it:
   git pull --rebase
   bd dolt push
   git push
   git status
   ```
5. **Hand off** - Summarize changes, validation, issue status, and any blocked sync/commit/push step

**Critical rules:**
- Explicit user or orchestrator instructions override this Beads block.
- Do not commit or push without clear authority from the active profile or the current user request.
- If a required sync or push is blocked, stop and report the exact command and error.
<!-- END BEADS INTEGRATION -->
