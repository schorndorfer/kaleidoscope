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

## Prototype
- v0.1 "The Glass Hall": https://claude.ai/artifact/X1cj4wYwnnowyBJTqBY8pd (source in `prototypes/glass-hall/`)
  - Three south-facing pointed-arch windows; glass generated live with Hankin's polygons-in-contact (8/12/6-fold), contact-angle slider, Shiraz/Isfahan/Kashan palettes.
  - Exact sun-through-glass lighting on floor/walls via a per-fragment ray to the window plane; optional volumetric light shafts.
