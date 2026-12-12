# The Drafting Table's Lamp Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** A hanging fānūs over the drafting table's corner whose glass is the last design drawn
at the table, throwing that pattern in coloured light, in the web viewer and in Godot.

**Architecture:** The core defines the lantern (geometry, place, glass mapping, default glass)
and exports it as a mesh asset plus params; each renderer draws its glass from the table's
design into a strip texture, and tints the lantern's light per surface point by the glass the
ray to the flame crosses (as the hub's shade does), held to the core's reference mapping by
port tests. The table's design is kept beside the window record and restored to the board.

**Tech Stack:** Python core (`uv`, pytest), three.js WebGPU + TSL (`web/`), Godot 4 GDScript
and shaders (`godot/`).

**Spec:** `docs/superpowers/specs/2026-12-12-drafting-lamp-design.md` (Beads pl-0z9.10)

## Global Constraints

- Both renderers, the web first; the web's look approved from labelled before/after pictures
  before Godot's work starts.
- No world names in renderer code: place, size and default glass come from the core through
  the layout and asset params.
- Engine frame (x east, y up, z south) through `core/frame.py` for every exported position.
- Kept between visits like the windows, under the same `keeping` rule (`--glass`, `--shot`,
  tours keep nothing).
- The lantern's light is never read by the niche's test.
- The full check (`uv run python tools/check.py`) green at every commit; assets rebuilt
  (`uv run persian-light build-assets`) after core changes, `tests/baseline/assets.json`
  updated with them.
- Commits only with the owner's approval; messages end with
  `Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>`.

## Values the spec pins

- Eight sides; pane circumradius `RADIUS = 0.19` m; glass height `GLASS = 0.5` m; base ring
  0.05 m below the glass; cap 0.3 m and finial above; chain to the vault's crown.
- Lowest point (base ring's foot) `BASE = 1.4` m above the floor.
- Flame `FLAME = BASE + 0.05 + 0.17` m (a candle in the lower half of the glass).
- Place: over the table's corner toward the east glass and the end wall, the lantern's axis
  0.2 m in from each of the two table edges (map frame: `x = POSITION.x + WIDTH/2 - 0.2`,
  `z = POSITION.z - DEPTH/2 + 0.2`).
- Glass scale: the windows' `px_per_m` (200) and star radius
  (`star_radius_px * px_per_m / reference_px_per_m`, times the design's scale), nudged to a
  whole number of repeats around the lantern when the tiling has a lattice vector along x;
  otherwise (Penrose, girih, Darb-i Imam) one seam at the post facing the end wall.
- Default glass: the table's opening design (first tiling `4.4.4.4`, its default angle, first
  palette, scale 1).

## Review Focus

1. A design that can't be set in a window (the web disables the set button for girih) is
   drawn at the table: the lantern keeps the last design it could show, and says nothing odd.
2. A saved design from an older or corrupt record (unknown tiling, missing fields, out-of-range
   scale): the table and lantern fall back to the opening design, no exception.
3. Points straight above or below the flame and on the pane edges (the corner posts): the
   mapping returns the cap, the open base or a pane without dividing by zero or flickering
   between panes.
4. A visit that keeps nothing still shows the drawn design on the lantern for that visit.
5. The table's own top shadowing the floor beneath the lantern in the web (no shadow maps):
   the floor under the board stays dark, as in Godot.

---

### Task 1: The lantern in the core

**Files:**
- Create: `src/persian_light/persia/lantern.py`
- Modify: `src/persian_light/persia/glass_hall.py` (place it; grow the table's obstacle),
  `src/persian_light/persia/build.py` (mesh asset, default glass strip, params)
- Test: `tests/test_lantern.py`

**Interfaces:**
- Produces (`persia/lantern.py`):
  - `ASSET = "drafting-lantern"`, `GLASS_ASSET = "drafting-lantern-glass"`, `SIDES = 8`,
    `RADIUS = 0.19`, `GLASS = 0.5`, `BASE = 1.4`, `CAP = 0.3`.
  - `position() -> Vec3`: the axis at the base ring's foot, map frame, from `drafting.POSITION`.
  - `flame() -> Vec3`, map frame.
  - `glass_at(point: Vec3, flame: Vec3 | None = None) -> tuple[str, float, float] | None`: the
    ray from the flame to `point` (map frame) leaves the lantern through `("glass", u, v)`
    (u ∈ [0, 1) around from the +x corner post, anticlockwise seen from above in the map
    frame; v ∈ [0, 1] up the glass), `("cap", u, v)` (v by elevation over the cap's height),
    or `("base", 0.0, 0.0)` (the open bottom); `None` for the point at the flame.
  - `strip_px() -> tuple[int, int]`: the glass strip's pixel size (perimeter and height at
    200 px/m).
  - `lantern_mesh(chain: float) -> Mesh`: origin at the flame; materials `brass`,
    `glass-lantern` (UVs = `glass_at`'s (u, v) on the panes), `wax`, `flame`.
  - `port_params(layout) -> dict`: `{"flame": [x, y, z] engine, "radius", "glass", "sides",
    "pane_bottom" (engine y), "cap", "strip": [w, h], "table_top": [x0, y, z0, x1, z1] engine}`.
- The manifest gains assets `drafting-lantern` (mesh, `params: port_params`) and
  `drafting-lantern-glass` (png strip of the opening design); the hall's layout gains
  `PlacedMesh("drafting-lantern", flame)`; the table's obstacle covers the lantern's disc.

- [ ] **Step 1: Write the failing tests** in `tests/test_lantern.py`:

```python
def test_it_hangs_over_the_tables_corner():
    x, y, z = lantern.position()
    assert y == pytest.approx(1.4)
    assert x == pytest.approx(drafting.POSITION[0] + drafting.WIDTH / 2 - 0.2)
    assert z == pytest.approx(drafting.POSITION[2] - drafting.DEPTH / 2 + 0.2)


def test_level_rays_cross_the_glass_at_the_flames_height():
    fx, fy, fz = lantern.flame()
    a = math.pi / 8  # the middle of the first pane
    kind, u, v = lantern.glass_at((fx + 3 * math.cos(a), fy, fz + 3 * math.sin(a)))
    assert kind == "glass" and v == pytest.approx(0.17 / 0.5) and u == pytest.approx(1 / 16)


def test_u_runs_once_round_and_is_continuous_across_posts():
    fx, fy, fz = lantern.flame()
    us = [
        lantern.glass_at((fx + math.cos(a), fy, fz + math.sin(a)))[1]
        for a in np.linspace(0, 2 * math.pi, 801)[:-1]
    ]
    steps = np.diff(us)
    assert us[0] == pytest.approx(0.0) and (steps > 0).all()  # once round, from the +x post
    assert steps.max() < 2 / 800  # no jumps at the posts


def test_straight_up_is_the_cap_and_straight_down_the_open_base():
    fx, fy, fz = lantern.flame()
    assert lantern.glass_at((fx, fy + 2, fz))[0] == "cap"
    assert lantern.glass_at((fx, 0.0, fz)) == ("base", 0.0, 0.0)
    assert lantern.glass_at((fx, fy, fz)) is None


def test_the_walker_cannot_walk_into_it(layout):
    hall = layout.room("hall")
    x, _, z = lantern.position()
    for a in np.linspace(0, 2 * math.pi, 16, endpoint=False):
        p = (x + 0.22 * math.cos(a), z + 0.22 * math.sin(a))
        assert any(inside(p, o) for o in hall_obstacles(layout))


def test_the_ports_are_given_the_lantern(built_manifest):
    asset = by_id(built_manifest)["drafting-lantern"]
    assert set(asset["params"]) >= {
        "flame",
        "radius",
        "glass",
        "sides",
        "pane_bottom",
        "cap",
        "strip",
        "table_top",
    }
    assert asset["params"]["strip"] == list(lantern.strip_px())
    assert by_id(built_manifest)["drafting-lantern-glass"]["path"].endswith(".png")
```

(`inside`, `hall_obstacles`, `by_id`: use the helpers the existing tests use for obstacles
and manifests, e.g. in `tests/test_layout.py` and `tests/test_resonance.py`.)

- [ ] **Step 2: Run them to see them fail**

Run: `uv run pytest tests/test_lantern.py -q`
Expected: FAIL, `ModuleNotFoundError: persian_light.persia.lantern`.

- [ ] **Step 3: Implement `persia/lantern.py`, place it in `glass_hall.py`, export it in
  `build.py`.** The glass mapping is the hub shade's (`godot/lamp_light.gdshaderinc`
  `shade_tint_at`) for an octagonal prism: pane `k` spans angles `[k, k+1)·2π/8` from the +x
  post, its plane at the apothem `RADIUS·cos(π/8)` along angle `(k+½)·2π/8`; the ray meets
  that plane at `t = apothem / (d_xz · n_k)`; `u = (k + s/w)/8` with `s` the distance along the
  pane from post `k` and `w = 2·RADIUS·sin(π/8)`; above the glass the cap, below it the base.
  Draw the default strip with the core's pattern renderer (`glass.render_pattern`, as
  `shade-8fold-isfahan` is built) at the opening design. Grow the table's footprint to cover
  the lantern's disc plus the footprint's 0.05 m margin.

- [ ] **Step 4: Rebuild assets and run the tests**

Run: `uv run persian-light build-assets && uv run pytest tests/test_lantern.py tests/test_layout.py -q`
Expected: PASS. Update `tests/baseline/assets.json` for the two new assets (the baseline
test names the command that refreshes it).

- [ ] **Step 5: Commit** (owner's approval): core, tests, baseline.

---

### Task 2: The web lantern: its glass and its light

**Files:**
- Create: `web/src/lantern.ts`, `tools/web_lantern.mjs`
- Modify: `web/src/glassLight.ts` (add the lantern's light beside `lamplight`),
  `web/src/main.ts` (load the asset, build the lantern)
- Test: `tests/test_lantern.py` (port agreement)

**Interfaces:**
- Consumes: the `drafting-lantern` asset's `params` (Task 1).
- Produces (`web/src/lantern.ts`):
  - `glassAt(p: LanternParams, point: [number, number, number]): ['glass' | 'cap' | 'base', number, number] | null`
    in the engine frame, as the core's (z south: mirror the core's u accordingly, so the same
    world point gets the same (u, v) as the core's map-frame point).
  - `class Lantern { constructor(p: LanternParams, strip: THREE.Texture); setGlass(strip: THREE.Texture): void; light(): Node<'vec3'>; readonly object: THREE.Object3D }`:
    `light()` is the lantern's light on a fragment before albedo: inverse square, cosine,
    tinted by the strip at `glassAt`, plain through the base, the cap's holes (strip alpha of
    a sparse star mask drawn in `lantern.ts`) above, zero where the segment to the flame
    crosses the table top's box (`table_top`).
  - `drawStrip(data: DraftingData, d: Design, p: LanternParams, windowRadius: number): HTMLCanvasElement`
    using `drafting.ts`'s `draw`/`drawPattern` at the spec's scale and repeat rule.

- [ ] **Step 1: Write the failing port test** in `tests/test_lantern.py`:
  `test_the_web_viewer_maps_the_glass_the_same` — 400 cases: points on the hall's surfaces
  round the lantern (seeded random directions from the flame at 0.5–6 m, plus the straight up
  and down and the eight post directions), each through `frame` to the engine; run
  `node tools/web_lantern.mjs <json>`; assert the same kind for every case and
  `|Δu| ≤ 1e-4` (or `|Δu| ≥ 1 − 1e-4`, the wrap), `|Δv| ≤ 1e-4` where kind is glass or cap.
  Skip when `web/node_modules` is missing, as `test_the_web_viewer_traces_the_same` does.

- [ ] **Step 2: Run it to see it fail**

Run: `uv run pytest tests/test_lantern.py::test_the_web_viewer_maps_the_glass_the_same -q`
Expected: FAIL (no `tools/web_lantern.mjs`).

- [ ] **Step 3: Implement `lantern.ts` and `tools/web_lantern.mjs`** (the tool imports
  `glassAt` as `tools/web_resonance.mjs` imports `resonance.ts`), and wire the light: in
  `glassLight.ts`, add the lantern's `light()` to every lit surface in the hall alongside
  `lamplight`; the panes glow with the strip times the flame (camera only, as the oil lamps'
  bowls); a haze as `lamps.ts`'s. The lantern burns by day and night at one level,
  `LANTERN_ENERGY`, first set equal to one oil lamp's (`lamps.ts` `ENERGY`) and judged in
  Task 4. Count the hall material's samplers after: it must stay ≤ 16 per stage.

- [ ] **Step 4: Run the test and the web build**

Run: `uv run pytest tests/test_lantern.py -q && (cd web && npx tsc --noEmit -p . && npm run build)`
Expected: PASS; the build succeeds.

- [ ] **Step 5: Commit** (owner's approval).

---

### Task 3: The web table drives the lantern, and both are kept

**Files:**
- Modify: `web/src/drafting.ts` (a `start?: Design` in `TableContext`; an `onDraw?(d: Design)`
  callback on every control change), `web/src/sentences.ts` (`loadDrawn`, `saveDrawn`),
  `web/src/main.ts` (wire table → lantern; save under `keeping`; `canvas.dataset.lantern`)
- Test: `tests/test_web_lantern_kept.py`

**Interfaces:**
- Produces: `loadDrawn(storage: Storage, key: string): Design | null` (null for missing or
  invalid: unknown tiling or palette, non-finite angle, scale outside the slider's range) and
  `saveDrawn(storage, key, d: Design): void`, key `${recordKey}-drawn`;
  `canvas.dataset.lantern` = `tiling:angle:palette:scale` of the design on the lantern.
- Rule: the lantern follows the board whenever the board's design could be set in a window
  (the same test that enables the set button); otherwise it keeps its last.

- [ ] **Step 1: Write the failing tests** (pattern: `tests/test_web_resonance_kept.py`, driving
  pages with `tools/web_frames.mjs` and `AT=` scripts that call the table's controls):
  - `test_the_lantern_shows_the_opening_design_at_first`: fresh storage, `view=glass` →
    `dataset.lantern == "4.4.4.4:62:<first palette>:1"`.
  - `test_drawing_changes_the_lantern_and_it_is_kept`: change tiling to 6.6.6 and palette to
    Kashan without setting a window; reload with the same storage → lantern and the board's
    selects both show 6.6.6 / Kashan.
  - `test_a_corrupt_saved_design_falls_back`: storage holds `{"tiling":"9.9.9"}` → opening
    design, no page error.
  - `test_girih_leaves_the_lantern_as_it_was`: draw 6.6.6, then girih → lantern stays 6.6.6.
  - `test_a_view_that_keeps_nothing_still_shows_the_drawing`: `?glass=…` run → lantern
    follows the board, storage unchanged.

- [ ] **Step 2: Run them to see them fail**

Run: `uv run pytest tests/test_web_lantern_kept.py -q`
Expected: FAIL (`dataset.lantern` missing).

- [ ] **Step 3: Implement** the callbacks, `loadDrawn`/`saveDrawn`, the board's start from
  the saved design, and the lantern's `setGlass(drawStrip(...))` on each accepted change.

- [ ] **Step 4: Run the tests**

Run: `uv run pytest tests/test_web_lantern_kept.py tests/test_web_resonance_kept.py -q`
Expected: PASS.

- [ ] **Step 5: Commit** (owner's approval).

---

### Task 4: The web's look, approved by the owner

**Files:**
- Modify: `web/src/lantern.ts` (levels, glow, haze, cap holes, as the pictures decide)
- Docs: `docs/worlds/taste.md`

- [ ] **Step 1: Pictures, before and after.** With `tools/web_frames.mjs`
  (`?view=…&day=…&hour=…`, and `?nolantern` for the before), at 1200×800: from the hall's
  middle aisle toward the table at dusk and at night, at the table looking at the board, and
  by day at 10:00 on day 172. Compose them labelled, before above after.
- [ ] **Step 2: Show the owner** the grid and ask. Adjust `LANTERN_ENERGY`, the glow, and
  whether the lamp keys (`-`, `=`) turn it with the hall's lamps, as they decide; after their
  verdict explain what a trained eye looks for in it (the teach-the-owner's-eye rule). Record
  the verdict in `docs/worlds/taste.md`.
- [ ] **Step 3: Full check**

Run: `uv run python tools/check.py`
Expected: all gates pass.

- [ ] **Step 4: Commit** (owner's approval), then push and sync the studio if approved.

---

### Task 5: The Godot lantern: its glass and its light

**Files:**
- Create: `godot/lantern.gd`, `godot/lantern_light.gdshaderinc`, `tools/godot_lantern.gd`
- Modify: `godot/space.gdshaderinc` (`light()`), `godot/world.gd` (build it after the
  drafting table)
- Test: `tests/test_lantern.py` (port agreement)

**Interfaces:**
- Consumes: the asset's `params` (Task 1).
- Produces: `lantern_light.gdshaderinc` with `uniform vec3 lantern_flame;`,
  `uniform sampler2D lantern_glass;`, `vec3 lantern_tint(vec3 world_pos)`;
  `lantern.gd` with `func build(layout, assets, by_id, scene, materials) -> void`,
  `func set_glass(tex: Texture2D) -> void`, and an `OmniLight3D` with shadows at the flame;
  `func glass_at(point: Vector3) -> Array` (`[kind, u, v]` or `[]`), the port of the core's.
- Rule for `light()`: tint a non-directional light by `lantern_tint(world_pos)` only when
  `dot(LIGHT, normalize(lantern_flame - world_pos)) > 0.99999` (the lantern's own light;
  the oil lamps lie elsewhere). Ledger the choice if a light layer turns out cleaner.

- [ ] **Step 1: Write the failing port test**
  `test_godot_maps_the_glass_the_same`: the same cases as Task 2's, run through
  `tools/godot_lantern.gd` (printing `PL lantern <json>`), the same tolerances; skip when
  Godot isn't installed.
- [ ] **Step 2: Run it to see it fail**

Run: `uv run pytest tests/test_lantern.py::test_godot_maps_the_glass_the_same -q`
Expected: FAIL (no tool).

- [ ] **Step 3: Implement** `lantern.gd`, the include, the `light()` rule, and the tool.
- [ ] **Step 4: Run the tests**

Run: `uv run pytest tests/test_lantern.py -q`
Expected: PASS.

- [ ] **Step 5: Commit** (owner's approval).

---

### Task 6: The Godot table drives the lantern, kept; pictures; docs

**Files:**
- Modify: `godot/drafting.gd` (a lantern strip viewport drawn with `draw_pattern`; on each
  control change; restore the saved design to the board in `restore`), `godot/world.gd`,
  `tools/godot_drafting.gd` (print `"lantern": "tiling:angle:palette:scale"`)
- Docs: `docs/decisions.md` (a section "The drafting table's lamp (pl-0z9.10)"),
  `docs/expert-review.md` (a numbered question: the lantern is our composition; what would
  have hung over a drafting table in an 1870s Shiraz house?), `docs/worlds/taste.md`
- Test: `tests/test_godot_drafting_windows.py`

- [ ] **Step 1: Write the failing tests**, Godot's counterparts of Task 3's five (the saved
  design in the same `user://` file as the window record, under the key `drawn`).
- [ ] **Step 2: Run them to see them fail**

Run: `uv run pytest tests/test_godot_drafting_windows.py -q -k lantern`
Expected: FAIL (no `lantern` key).

- [ ] **Step 3: Implement**, then pictures as Task 4's from the same views (`--view`,
  `--day`, `--hour`, `RenderingServer.force_draw(false)` before grabbing), shown to the owner
  beside the web's; adjust and record their verdict.
- [ ] **Step 4: Full check and docs**

Run: `uv run python tools/check.py`
Expected: all gates pass. Write the decisions entry and the expert-review question.

- [ ] **Step 5: Commit** (owner's approval), push, sync the studio, close pl-0z9.10.
