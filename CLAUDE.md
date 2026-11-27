# persian-light

An explorable world of Persian-inspired architecture where light is the main character: sun through stained glass, geometry generated rather than hand-placed. Phase 1 is a web world; Phase 2 a Godot game; Phase 3 (optional) Unreal.

- Plan: `docs/plan.md` (phases, milestones, exit gates, risks)
- Decisions log: `docs/decisions.md`. Append an entry whenever we settle something non-trivial.
- Starting point: `prototypes/glass-hall/index.html`, a single-file Three.js (r128) prototype. Treat it as a reference implementation; don't build on it in place.

## Core principle
Everything that is *ideas* (tilings, Hankin stars, girih, muqarnas, room layouts) lives in the Python package and exports standard files (SVG, PNG, glTF, JSON). Engines only render. Never hand-edit generated assets; change the generator and rebuild.

## Layout
```
pyproject.toml          uv project (Python ≥3.12), package mode
src/persian_light/      geometry core
  geometry.py           2D helpers (regular polygons, line intersection, centroid)
  tilings.py            Archimedean tilings as lattices; tile_region()
  hankin.py             Hankin stars (polygons in contact), rosettes
  pattern.py            tiling + stars → Cells; default contact angles
  palettes.py           Shiraz / Isfahan / Kashan colours, per-cell jitter
  windows.py            arch windows and glass panels in metres (GLASS_HALL_PANEL)
  girih.py              girih tiles, strapwork, regions; grow_patch() by backtracking search
  muqarnas.py           muqarnas hood from a 2D cell plan → triangle Mesh (plan coords, z up)
  export/svg.py         layered SVG: Hankin patterns, girih (with hidden tiles), muqarnas plans
  export/glass.py       stained-glass PNG masked to arches (Hankin or girih designs)
  export/gltf.py        Mesh → GLB (rotates plan z-up to glTF y-up)
  cli.py                build-assets: glass, pattern and girih SVGs, muqarnas GLB + plan, manifest
tests/                  pytest
web/                    Vite + Three.js (TypeScript), reads web/public/assets/
web/public/assets/      generated, git-ignored
prototypes/             single-file experiments
docs/                   plan.md, decisions.md
```
The repo uses uv's package layout (`uv init --package`); the CLI lives in `src/persian_light/cli.py`.

## Commands (keep this section current)
- `uv run pytest`: tests
- `uv run ruff check . && uv run ruff format .`: lint and format
- `uv run persian-light build-assets`: regenerate everything into `web/public/assets/`
- `cd web && npm install`: first-time web setup (Node 22+)
- `cd web && npm run dev`: dev server at http://localhost:5173
- `cd web && npm run build`: type-check and production build

## Conventions
- Python: type hints, numpy for vectors, shapely for polygon operations; pure functions in the core (no global state); every generator has a test that checks geometry invariants (e.g. Hankin star vertices lie inside their polygon; tilings have no gaps or overlaps within a test region).
- 2D pattern space is unitless; scale is applied at export. 3D world units are metres, y up, north = +z (so south-facing windows face -z), matching the prototype.
- Web: one reusable "lit by glass" material that ray-traces each fragment toward the sun through window planes (see the prototype's `through()` GLSL). Keep a 60 fps budget on Apple Silicon.
- Assets: procedural or self-made only. Reference photos are for study, never shipped.
- Commits: small and descriptive; don't commit generated assets.

## Owner
Will writes Python by preference; explain non-obvious JS/TS or shader choices briefly in comments or the PR description.
