# persian-light

An explorable world of Persian-inspired architecture where light is the main character: sun through stained glass, geometry generated rather than hand-placed. Phase 1 is a web world; Phase 2 a Godot game; Phase 3 (optional) Unreal.

- Plan: `docs/plan.md` (phases, milestones, exit gates, risks)
- Decisions log: `docs/decisions.md`. Append an entry whenever we settle something non-trivial.
- Performance budget: `docs/performance.md` (frame-time overlay with `?stats`; record each space's numbers).
- Starting point: `prototypes/glass-hall/index.html`, a single-file Three.js (r128) prototype. Treat it as a reference implementation; don't build on it in place.

## Core principle
Everything that is *ideas* (tilings, Hankin stars, girih, muqarnas, room layouts) lives in the Python package (shared parts in `core/`, each world's grammar in its own package) and exports standard files (SVG, PNG, glTF, JSON). Engines only render. Never hand-edit generated assets; change the generator and rebuild.

## Layout
```
pyproject.toml          uv project (Python ≥3.12), package mode
src/persian_light/
  core/                 world-agnostic layer: never imports a world (a test checks)
    geometry.py         2D helpers (regular polygons, line intersection, centroid)
    tilings.py          Archimedean tilings as lattices; tile_region()
    mesh.py             Mesh (plan coords, z up, per-face part names), rgba()
    gltf.py             Mesh → GLB (rotates plan z-up to glTF y-up)
    panels.py           GlassPanel: a glass rectangle on a wall holding windows of any shape
    bays.py             BayGrid: bays, pointed arch profiles, vault surface heights
    layout.py           spaces: rooms, wall planes/outlines, openings, columns, carpets, sounds, views, walkable area → JSON
    acoustics.py        room acoustics from a layout: RT60 per band (Sabine/Eyring), impulse response WAV
    space_gltf.py       a whole space as one validated GLB (named nodes, shared meshes, layout in extras)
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
    build.py            build_assets(): every Persian asset, paths relative to the world folder
  cli.py                build-assets: runs each world in WORLDS into assets/<world>/, writes one manifest
tests/                  pytest
web/                    Vite + Three.js (TypeScript), reads web/public/assets/ (?world=, default the first)
web/public/assets/      generated, git-ignored: manifest.json and one folder per world
prototypes/             single-file experiments
docs/                   plan.md, decisions.md, performance.md
```
The repo uses uv's package layout (`uv init --package`); the CLI lives in `src/persian_light/cli.py`. A new world is a package beside `persia/` with a `build_assets(out_dir)`, registered in `cli.WORLDS`.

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

## Agent skills
- `.agents/skills/beads/` and `.agents/skills/land-the-plane/` are committed so everyone who clones the repo has them. Edit them here, and keep any global copies in `~/.agents/skills/` identical to these.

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

<!-- BEGIN BEADS CODEX SETUP: generated by bd setup codex -->
## Beads Issue Tracker

Use Beads (`bd`) for durable task tracking in repositories that include it. Use the `beads` skill at `.agents/skills/beads/SKILL.md` (project install) or `~/.agents/skills/beads/SKILL.md` (global install) for Beads workflow guidance, then use the `bd` CLI for issue operations.

### Quick Reference

```bash
bd ready                # Find available work
bd show <id>            # View issue details
bd update <id> --claim  # Claim work
bd close <id>           # Complete work
bd prime                # Refresh Beads context
```

### Rules

- Use `bd` for all task tracking; do not create markdown TODO lists.
- Run `bd prime` when Beads context is missing or stale. Codex 0.129.0+ can load Beads context automatically through native hooks; use `/hooks` to inspect or toggle them.
- Keep persistent project memory in Beads via `bd remember`; do not create ad hoc memory files.

**Architecture in one line:** issues live in a local Dolt DB; sync uses `refs/dolt/data` on your git remote; `.beads/issues.jsonl` is a passive export. See https://github.com/gastownhall/beads/blob/main/docs/core-concepts/sync-concepts.md for details and anti-patterns.
<!-- END BEADS CODEX SETUP -->
