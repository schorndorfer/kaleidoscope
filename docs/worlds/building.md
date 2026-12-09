# Adding a world

How the code takes a world from a Python package to three renderers. [`process.md`](process.md) says how a world is conceived, and [`standard.md`](standard.md) what it must meet. An unfinished world is built in the private studio repository ([two repositories](process.md#two-repositories)); the steps are the same there.

The shortest complete example is [`tests/plain_world.py`](../../tests/plain_world.py): one room, one window, about a hundred lines. Read it beside this page.

## The parts

| Part | What it holds | What it may know |
|---|---|---|
| `src/persian_light/core/` | What every world shares: layouts, meshes, glTF, sun, moon, sound, the build steps | Nothing of any world (a test checks) |
| `src/persian_light/<world>/` | A world's grammar (its patterns, shapes and colours), its spaces, its `World` and its build | `core/` |
| `web/`, `godot/`, `blender/` | The renderers. They read the manifest and the files it lists | No world's names or place (a test checks) |

If your world seems to need an edit to `core/` or a renderer, that's a gap in the apparatus. Fix it there in general terms, and check that Persia comes out the same (below).

## Steps

1. **Make the package**, `src/persian_light/<world>/`, with its own licence file if it isn't Apache 2.0 (Persia's is PolyForm Noncommercial; see the README). Code that moves to `core/` becomes Apache, so that is the owner's decision.
2. **Lay out a space** with `core.layout`: a `Layout` of `Room`s, their openings, placed meshes and views. See the conventions below.
3. **Write the build**: a function that takes the world's folder, writes files into it and returns manifest entries.
4. **Define the `World`** (`core/world.py`): id, title, place, year, where and when you start, the hub lamp's shade, the assets' licence and the build function. Nothing has a default, so no world gets another's sky by accident.
5. **Register it** in `WORLDS` in `src/persian_light/cli.py`. The first world is the one renderers open by default.
6. **Build**: `uv run persian-light build-assets`.
7. **Bake its light** in Blender. Without it Godot's rooms are flat and grey:
   ```sh
   blender -b -P blender/bake_bounce.py -- \
       --glb web/public/assets/<world>/spaces/<layout>.glb \
       --layout web/public/assets/<world>/layouts/<layout>.json \
       --moments "80,172,355@6-18/2" --out web/public/assets/<world>/bakes/<layout>
   ```
8. **Look at it**: `cd web && npm run dev`, then `?world=<id>`; `Godot --path godot -- --world <id>`; and `blender/reference_render.py` for the path-traced reference. Each takes the sun's latitude from the world.
9. **Test it.** Every generator gets a test of its geometry, and `uv run python tools/check.py` must pass. It lists the gates left to do by hand. A new world adds files, so record the baseline again (`uv run persian-light baseline --update`) and check that only yours changed.

## Conventions that bite

- **Plans are maps:** x east, z north, y up, in metres. A room's floor runs counter-clockwise, and wall `i` runs from corner `i` to the next. A wall's own coordinates are x along it from its middle (to the right, seen from inside) and y up from the floor.
- **Renderers have z south.** Carry a finished layout over once with `core.frame.to_engine`; don't negate anything yourself.
- **A placed mesh's plan y runs south**, though the layout's z runs north: map (x, height, z) is mesh (x, −z, height). `write_space` carries meshes over for you; for a mesh's own `.glb`, use `core.frame.as_placed`.
- **Glass** is a PNG covering its panel's whole rectangle, clear outside the windows. Its colours are the light's colours. A window can be any shape (`core.panels.Window`).
- **Roofs:** flat ceilings are found for you. A placed mesh that roofs a room names the pieces that do (`PlacedMesh.roof`), so the bird's-eye view can lift them.
- **Days** count 1 to 365 and **hours** are local solar time: at 12 the sun is on the meridian.
- **Builds are deterministic:** seed every random generator.

## What the build writes

`core/build.py` has the steps a world can call:

| Step | Writes |
|---|---|
| `write_layout` | The layout's JSON, with each room's acoustics and impulse response |
| `write_space` | The whole space as one glTF, for Godot and Blender (the web viewer builds its rooms from the layout) |
| `write_ambience` | The ambient loops and footsteps |
| `write_surfaces` | Plaster and paving for the web viewer |

Everything goes into `assets/<world>/`, and the sky every world shares into `assets/shared/`. `assets/manifest.json` has two lists:
- **`worlds`**: each `World`, without its build function.
- **`assets`**: an entry for each asset, with its `id`, `kind`, `path` and `world`.

In your entries, give paths relative to the world's folder; the CLI makes them relative to `assets/`, and adds each mesh's bounds. The build stops if an entry's file is missing, or if the world's start, shade or a roof names something that isn't there.

Renderers find things by kind and id:

| Kind | What it is |
|---|---|
| `layout` | A space, as `Layout.to_json` writes it |
| `space` | The same space as one glTF, its id `<layout>-space` |
| `glass` | The id an opening's `glass` names |
| `mesh` | The id a `PlacedMesh`, column, tree or bird names |
| `shade` | The pattern the hub's lamp throws, the way into the world |

`Layout.to_json` in `core/layout.py` is the layout format's definition, and `web/src/layout.ts` its types.

## Changing what's shared

Before and after an edit to `core/` or a renderer:
- `uv run persian-light baseline` proves that every built file is the same, or lists those that aren't.
- `uv run python tools/frames.py capture frames/<name>`, then `compare`, does the same for Godot's and the web viewer's pictures.
- `uv run python tools/frames.py plain frames/<name>` draws the plain world in all three renderers, to look at.
