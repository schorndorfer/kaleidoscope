# WebGPU 16-Sampler Budget Audit & Plan (`pl-0v4`)

*12 Dec 2026. Audit of per-stage texture/sampler bindings in the web viewer (`web/src/`) and a staged plan to stay well under Apple Silicon's 16-sampler limit while shrinking WebGL 2 shader compile times (`pl-tse`).*

## 1. The Hardware Limit

In `web/src/main.ts`, the viewer requests up to 32 `maxSampledTexturesPerShaderStage` (Apple Silicon WebGPU adapters expose up to 48). However:

- **Apple Silicon Metal caps `maxSamplersPerShaderStage` at 16** (and WebGL 2 caps `MAX_TEXTURE_IMAGE_UNITS` at 16 on common GPUs).
- Three.js TSL binds **one sampler per distinct `THREE.Texture`** referenced in a fragment shader (`texture()`, `texture3D()`, `reflector()`).
- Therefore, **16 distinct textures per fragment shader** is the hard ceiling across both WebGPU (Apple Silicon) and WebGL 2.

Prior work already hit this wall twice: `BakedLight` packed its six directional grids into one 3D texture (`web/src/bakedLight.ts`, `pl-24v`, when `first-playable` needed 17), and `recessedWall` reused `r.albedo` for both the face and recesses (`web/src/layout.ts`, saving 1 texture).

---

## 2. Current Sampler Audit

### Base bindings inside `GlassLight.lit()`

Because `GlassLight.throughAll()` unrolls every pane, drum, cloud layer, bake atlas, and lantern into a single fragment shader shared by every room, **every opaque surface in the complex pays the full world's lighting sampler count**:

| Source | Code | `nasir-al-mulk` | `first-playable` | Notes |
|---|---|---:|---:|---|
| Wall stained-glass windows | `windowsOf()` → `Pane` | 1 | 2 | `hall-east-glass` (+ `hall-east-broken` in `first-playable`) |
| Roof skylights | `windowsOf()` → `Pane` | 2 | 2 | `sarbineh`, `hammam` star oculi |
| Open courtyard sky | `Pane.setSky()` | **1** | **1** | Samples a **1×1 constant `DataTexture`** (`SKY_SUN`) — wasted sampler |
| Sunlit court doorways | `Pane.setClear()` | **4** | **4** | `iwan`, `hall-east-door-3`, `vestibule-passage`, `dome-passage`; each allocates its own 1-channel arch-mask `CanvasTexture` |
| Dome window drum | `Drum` | 1 | 1 | Cylindrical 16-window strip |
| Cloud layer | `Clouds.tex` | 1 | 1 | Shared 2D noise |
| Baked indirect light | `BakedLight.grid` | 1 | 1 | Single 3D atlas (6 directions stacked along Z) |
| Drafting lantern | `Lantern.glass` (`pl-0z9.10`) | 1 | 1 | Octagonal glass strip (hall only, yet bound on every surface) |
| **Base `GlassLight.lit()` subtotal** | | **12** | **13** | *(11 / 12 before `pl-0z9.10`)* |

### Peak fragment-stage totals by surface material

Adding each material's own surface/reflection textures on top of `GlassLight.lit()`:

| Surface material | Extra textures | `nasir-al-mulk` | `first-playable` | Headroom to 16 |
|---|---:|---:|---:|---:|
| Plain / vertex-colour (`muqarnas`, `columns`, `trees`, `birds`) | +0 | 12 | 13 | 4 / 3 |
| Textured surface (`floor`, `wall`, `vault`, `carpet`, `bed`, `inscription`) | +1 | 13 | 14 | 3 / 2 |
| Polished floor (`ReflectiveSurface` + flat albedo) | +1 | 13 | 14 | 3 / 2 |
| **Recessed wall** (`recessedWall`: `r.mask` + `r.albedo`) | **+2** | **14** | **15** | **2 / 1** |
| **Pool water** (`ReflectiveSurface` + `underwater` `poolTiles`) | **+2** | **14** | **15** | **2 / 1** |

*(Volumetric light shafts in `web/src/shafts.ts` bind `depth` + non-sky panes + drum = 9 samplers in `nasir-al-mulk`, 10 in `first-playable` — well within budget.)*

### Diagnosis

1. **`first-playable` is at 15 / 16 samplers** on both recessed walls (`court`, `dome`, `vestibule`, `sarbineh`, `hammam`) and pools (`court`, `hammam`). Adding any single texture anywhere in `GlassLight` — a second broken/split window, a second lantern, a 5th sunlit doorway, a 3rd skylight, or a normal/roughness map on recessed walls or water — **immediately hits 16–17 and fails pipeline creation on Apple Silicon**.
2. **Every room pays for every other room's textures and shader branches.** The court's recessed walls bind the hammam's oculi, the dome's drum, the baked 3D atlas, and the hall's drafting lantern — none of which can ever light the court. This also bloats WebGL 2 shader ASTs and drives the 41+ second first-load compile time (`pl-tse`).
3. **Adjacent WGSL note (`pl-0z9.10`):** In `web/src/lantern.ts`, `this.glass.sample(...)` is called inside `If(inZoneBox(...))` / `If(facing.greaterThan(0))` without `.level(...)`. Because WGSL forbids implicit-derivative `textureSample` inside non-uniform control flow (the reason `glassLight.ts` samples panes unconditionally and masks with `select`), verify this under WebGPU and switch to `.level(0)` or unconditional sample + `select` if needed.

---

## 3. Staged Plan

### Tier 1 — Quick Global Wins (Saves 4 samplers immediately, small localized diff)

Both changes are confined to `web/src/glassLight.ts` and require no core or asset-format changes:

1. **Remove the 1×1 texture from `Pane.setSky()` (−1 sampler):**
   - `Pane.setSky()` currently creates a 1×1 `DataTexture` filled with `SKY_SUN` and samples it in `Pane.through()`.
   - When `this.sky` is true, skip `this.glass.sample(...)` entirely and use constant `vec3(SKY_SUN)` when `hit` is true.
2. **Pack all sunlit doorway masks into one shared texture (−3 samplers in Persia; scales to *N* doorways for 1 sampler):**
   - `Pane.setClear()` currently calls `openingMask()` per doorway, binding 4 separate `CanvasTexture`s that each hold only a single-channel silhouette mask.
   - Pack all sunlit doorways' masks into one atlas `CanvasTexture` (with a per-pane UV sub-rect uniform), or skip sampling altogether for rectangular openings (`outlines` matching `rect`).

**Outcome after Tier 1:**

| Space | Peak samplers before | Peak samplers after Tier 1 | Headroom to 16 |
|---|---:|---:|---:|
| `nasir-al-mulk` | 14 | **10** | 6 |
| `first-playable` | 15 | **11** | 5 |

Tier 1 alone buys 5–6 samplers of headroom with ~60–100 lines of code and zero risk to scene structure or draw calls.

---

### Tier 2 — Room-Scoped Materials (Structural fix: *O*(panes in room), also addresses `pl-tse`)

Every piece of geometry already belongs to a known room (or at most two rooms for wall passages):

- `buildRooms()` in `web/src/layout.ts` iterates room by room: floors, walls, ceilings, recessed walls, and niche floors are single-room.
- `buildGarden()` pools and planted beds lie inside known rooms (`court`, `hammam`, `sarbineh`).
- Placed meshes (`vaults`, `muqarnas`, `dome`, `iwan`, `stair`, `drafting-table`, `lantern`), `carpets`, `trees`, and `birds` each sit in one room (lookup via `zoneAt()` / mesh bounds).
- Instanced `columns` can be grouped by `(asset, room)` (in Persia: `hall`, `hammam` — +1 draw call against a 300-draw-call budget).

**Design:**

1. Add an optional `scope?: number | number[]` (room zone index or indices) to `GlassLight.material()`, `GlassLight.shellMaterial()`, `GlassLight.lit()`, `GlassLight.direct()`, and `GlassLight.indirect()`, plus `ReflectiveSurface`.
2. When `scope` is provided, emit shader nodes **only for light sources relevant to those rooms**:
   - **Panes:** only panes where `p.within` or `p.beyond.zone` matches `scope`.
   - **Drums:** only drums whose square overlaps `scope`.
   - **Clouds:** only if `scope` has at least one sunlit pane/drum (or `shellMaterial` outdoors side).
   - **Baked probes:** only if `scope` includes a baked room; if single-room, emit direct constants for that room's `origin`/`size`/`offset` instead of looping all 6 baked rooms.
   - **Lamps & lantern:** only for rooms in `scope` (`lantern` only in the Glass Hall).
   - **Daylight zones:** for single-room scope, bind that room's `bounce`/`inward`/`daylight` directly instead of branching through all 14 zones.
3. Keep the unscoped path as a fallback for any mesh spanning unknown rooms or external callers.

**Exact peak samplers per room with Tier 2 (combined with Tier 1):**

| Room (worst material) | Panes/Drums | Clouds | Bake | Lantern | Surface | Total samplers |
|---|---:|---:|---:|---:|---:|---:|
| Court (`recessedWall` or `pool`) | 0 (sky constant) | 1 | 0 | 0 | 2 | **3** |
| Glass Hall (`carpet`/`vault`/`floor`) | 2 (`first-playable`: 3) | 1 | 1 | 1 | 1 | **6** *(7 in `first-playable`)* |
| Dome chamber (`recessedWall`) | 2 (drum + passage) | 1 | 1 | 0 | 2 | **6** |
| Vestibule / Sarbineh / Hammam (`recessedWall` or `pool`) | 1 | 1 | 1 | 0 | 2 | **5** |
| Stair / Dalan / Passages | 0–1 | 0–1 | 1 | 0 | 1 | **2–4** |

**Secondary benefits of Tier 2:**
- **Multi-world scalability:** Adding more rooms to a complex no longer increases per-shader sampler count at all. A 15-room world stays at 3–7 samplers per shader.
- **WebGL 2 compile time (`pl-tse`):** Each shader's AST drops by ~5–8× (no unused panes, columns, groves, solids, drums, 14-zone loops, or 6-room bake loops). Although distinct material shaders increase slightly (per room × surface kind), WebGL 2 / ANGLE compile time scales superlinearly with AST size, so smaller room-scoped shaders compile substantially faster and use fewer fragment registers.
- **Shell materials (`dome`, `vaults`):** `shellMaterial` scopes its interior `lit()` to its room while keeping `outdoors()` (only `clouds`, 1 sampler) for back faces seen from the court.

---

### Tier 3 — Contingency for Single Rooms with Many Textured Panes

Tier 1 + Tier 2 reduce every room in Persia to **3–7 samplers** (9–13 samplers of headroom). Only if a future world places **>8 distinct stained-glass textures inside a single room** (e.g., a Gothic nave with many individually textured lancets/rose windows):

- Pack static stained-glass panels in that room into a `THREE.DataArrayTexture` (`texture2DArray` — **1 sampler for up to 256 layers** in both WebGPU and WebGL 2), keeping any live canvas-edited panel (like a drafting table target) as its own 2D texture.
- Do not build Tier 3 until a concrete world requires it.

---

## 4. Recommended Implementation Order

1. **Tier 1 first** (low risk, immediate +4 samplers of headroom, unblocks `pl-0z9.10` and `first-playable` immediately).
2. **Tier 2 next** (after `pl-0z9.10` and `pl-ca2.5` land to avoid merge conflicts in `web/src/main.ts` and `web/src/glassLight.ts`), measuring WebGL 2 first-load compile time (`pl-tse`) and frame budget (`docs/performance.md`) before and after, and comparing rendered frames via `tools/frames.py`.
3. **Add a regression check**: log or assert max distinct textures per material in dev/test builds so no future feature silently crosses 16 samplers.
