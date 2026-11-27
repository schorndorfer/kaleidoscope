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
- Result: reads as muqarnas from below. about 3,800 triangles for 6 tiers × 8 segments; exports to GLB with vertex colours.
- Conventions: muqarnas are generated in plan coordinates (z up, opening toward +y) and rotated to glTF y-up on export (opening toward −z). `trimesh` handles GLB writing; vertices are not shared between cells, so creases stay sharp.
- Limitations to address when this becomes a real space (1.4): only triangular cells (historical plans also use squares, rhombi, "almonds" and jugs on a 45° grid); no outer shell or facade around the niche; all tiers share one segment count.
- Decision: no need for the simpler fallback vault; build the muqarnas iwan on this approach, generalising the plan to more cell shapes.

## Prototype
- v0.1 "The Glass Hall": https://claude.ai/artifact/X1cj4wYwnnowyBJTqBY8pd (source in `prototypes/glass-hall/`)
  - Three south-facing pointed-arch windows; glass generated live with Hankin's polygons-in-contact (8/12/6-fold), contact-angle slider, Shiraz/Isfahan/Kashan palettes.
  - Exact sun-through-glass lighting on floor/walls via a per-fragment ray to the window plane; optional volumetric light shafts.
