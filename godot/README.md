# Persian Light in Godot (Phase 2)

Godot 4.7 renders the spaces the Python core exports: the glTF and layout are read at
runtime from `web/public/assets/` (build them with `uv run persian-light build-assets`), so
nothing is imported or copied into this folder.

- **Walk a space:** `Godot --path godot` (on a Mac, `/Applications/Godot.app/Contents/MacOS/Godot`).
  Click to look, Esc to let go, WASD or the arrow keys to walk, Shift to hurry; `[` and `]`
  move the hour (hold to sweep), `,` and `.` the date (Shift: a week), `P` plays the day, `T` throws a pebble into the pool you look at. Options after
  `--`: `--space nasir-al-mulk`, `--view glass` (a view id from the layout), `--hour 9`,
  `--day 172`, `--bake <name>` (default: the space's own bake, if built), `--exposure <stops>`.
  Eyes adapt as in the web viewer: the exposure eases toward the room you're in (1/√ of its
  daylight factor, quicker to bright than to dark), through a filmic curve a stop brighter than
  the web's, since its toe blacked out dim rooms (`--tonemap filmic|aces|agx`). `--linear`
  holds a fixed, untoned exposure, as `render.gd` does, for comparisons with Cycles; tours
  keep that too, each shot with its own exposure.
  `V` rises to a bird's-eye view of the whole complex with the roofs cut away (`aerial.gd`):
  drag to turn round it, the wheel or `Q`/`E` to zoom, WASD to move; `V` again walks on from
  where you were. The rooms are sunlit, as if roofless, so you can see into them; `L` keeps
  the roofs' shadows instead, the rooms lit as under them (by the glass and the hammam's
  eyes). `--view aerial` starts there (`--roof_shadows` with `L` on).
  In the Glass Hall, `E` at the drafting table opens it, as in the web viewer: choose the
  tiling, turn the contact angle, pick a palette, watch the pattern drawn, and set it in the
  east windows (their light follows). `--drafting <tiling>[,angle[,palette]]` opens it at the
  start, `--drafting_t <0-1>` holds a moment of the drawing, `--drafting_set` sets it in the
  windows.
- **Render a still view** (for comparisons with Cycles and the web):
  `Godot --path godot --script render.gd -- --glb … --layout … --view glass --hour 8 --day 172 --out view.png [--bake nasir-al-mulk] [--exposure -2] [--fog 0] [--native] [--fps]`. `--fog 0` turns off the light-shaft haze, for comparisons with Cycles (which renders without it).

- **Record a tour:** `godot/tours/nasir-al-mulk.json` lists shots (a view, an hour, a camera move, an exposure). Set the window size in a temporary `godot/override.cfg` (`[display]` `window/size/viewport_width=1280`, `viewport_height=720`; it's ignored by git), then
  `Godot --path godot --fixed-fps 30 -- --tour $PWD/godot/tours/nasir-al-mulk.json --clean --frames_dir <dir>`
  writes one PNG a frame (add `--quality high` for a film: supersampled 2× each way, an 8192-pixel shadow map with the softest filter, ambient occlusion, a little bloom, a finer fog grid), each drawn on purpose, so it works with the window hidden (Godot's own `--write-movie` keeps saving the last image once macOS stops drawing a window that isn't visible). Encode the PNGs with any tool (ffmpeg, or AVFoundation).
- **The water's mirror** (pl-s92.1, `water.gd`): a camera reflected under the water of the pool nearest the eye renders the scene, untoned, at half the picture's size, and the water shows it with Fresnel, in place of SSR (which reflected only what was on screen). `--mirror_scale 1` draws it at full size; `--nomirror` goes back to SSR. The water ripples (pl-s92.2): a breeze always, and rings where something falls in; a tour's shot can drop them at given moments, `"drops": [[x, z, seconds], ...]`. It follows the film's camera when `--film_size` renders offscreen; at 4K with `--quality high` the GPU's wired memory peaked at 6.5 GB.
- **A film with music:** `godot/tours/minute.json` is a one-minute cut of the tour. Record it as above at 1920 × 1080 with `--quality high` (about 13 minutes; run it from a foreground or `nohup` shell, as a detached run once quit after a few frames), render its soundtrack with `uv run python prototypes/music/shur.py --acoustics web/public/assets/persia/acoustics --ambience web/public/assets/persia/ambience --out shur.wav`, and encode both with Blender's own FFmpeg: `blender -b --python blender/encode_film.py -- --frames <dir> --audio shur.wav --out film.mp4 [--quality medium]`.
- **The glass film** (pl-yd9): `godot/tours/glass.json`, two minutes of the stained glass and its light. Shots can also give their own `eye` and `target` instead of a `view`, set the hall's east windows to a built design (`"glass": "hall-darb-i-imam-isfahan"`), have the drafting table draw on its board (`"drafting": [tiling, angle, palette]`), or rise to the aerial cutaway (`"aerial": {"yaw", "pitch", "distance", "centre", "roof_shadows"}`, turned by `pan`, `zoom` in octaves a second). Record it at 4K: `--film_size 3840x2160` draws the frames offscreen at that size, beyond what a window on this screen can be, the camera following the shot's (with `--bare`, no caption at all):
  `Godot --path godot --fixed-fps 30 -- --tour $PWD/godot/tours/glass.json --bare --quality high --film_size 3840x2160 --frames_dir <dir>` (about an hour; 6.5 MB a frame). On a 16 GB Mac render it in chunks of 150 frames, a fresh Godot each, with `--from_frame N --to_frame M` (it fast-forwards to N, drawing four warm-up frames before it); then smooth the few-percent brightness steps where chunks join (each fresh Godot's fog and TAA history start unsettled): `uv run python -I blender/smooth_seams.py <dir> <dir1> 1807,1957,…` (the chunk starts). Then the kaleidoscope transitions, `uv run python -I blender/kaleido_cuts.py --frames <dir> --tour godot/tours/glass.json --fps 30 --out <dir2>`, the music, `uv run python prototypes/music/homayoun.py --tour godot/tours/glass.json --acoustics web/public/assets/persia/acoustics --ambience web/public/assets/persia/ambience --out homayoun.wav`, and encode `<dir2>` with it as above.

| File | What it does |
|---|---|
| `space.gd` | Loads the glTF, gives every opaque surface `space.gdshader` with the glass it's lit through, loads and blends the probe bakes, adds the sun and sky |
| `clouds.gd`, `clouds.gdshaderinc` | The clouds over the courts (pl-2rl.1): `core/weather.py`'s field (a seamless 16-bit noise at two scales, drifting with the wind on the sky's clock), as global shader uniforms (`project.godot`'s `[shader_globals]`) set each frame. Every surface's sun is shaded where its ray meets the layer (through the glass too); the baked bounce and the rooms' light shafts take the sun's share where you stand; the sky draws the layer. `--clouds <cover 0–1>` (the manifest's default, 0.3; 0 for a clear sky). `render.gd` has none |
| `day_sky.gdshader` | The open sky (pl-2rl.2): the light model's uniform sky at the zenith (so it matches Cycles looking up), brighter and paler toward the horizon, the sun's limb-darkened disc and aureole, reddening when low; dark at night. `set_sun` turns it with the sun, and the water's mirrors share it |
| `space.gdshader`, `space_two_sided.gdshader`, `space.gdshaderinc` | Godot's shadow maps stop the sun; the shader tints it by the stained glass it passes (windows, skylights, the dome's drum) and adds the baked indirect light, blending up to three moments and the sky on the GPU. The body is in the include; the two-sided variant draws double-sided glTF materials (the dome's shell, seen from the court) and lights a back face as outside |
| `glass.gdshader` | Stained glass lit by what's behind it: the screen behind each pixel seen through the glass's colour, as the path tracer treats it |
| `glass_light.gdshaderinc`, `light_shafts.gdshader` | The glass tint, shared by the surfaces and the air: each roofed room's air is a thin fog that Godot lights with the sun and its shadows, coloured by the glass it came through |
| `walker.gd` | First-person walking on the layout's walkable area, at its floor's height (levels, the stair), as the web viewer's walker |
| `aerial.gd` | The bird's-eye view (V): orbiting above the complex, the roofs cut away (sunlit, or with their shadows kept: L) |
| `drafting.gd` | The drafting table in the Glass Hall (E near it): star patterns drawn live on the six tilings, Penrose rhombs, girih and the Darb-i Imam's girih within girih, the construction shown and animated, set in the east windows (`window_compose.gdshader`); a port of the core's construction, checked against it at load (`PL drafting port`) |
| `world.gd`, `main.tscn` | The walkable scene |
| `sound.gd` | Its sound (pl-06t), as the web viewer's: the layout's sources (voice, fountain, lapping, qanat, birds, wind) placed in 3D, each with a copy into a "Room" reverb bus set from the reverberation times of the room you stand in (gliding to the next room's over about a second, pl-tv7.10), and footsteps every 0.75 m on stone, carpet or wet floor. M toggles it; `--mute` starts it off; shots and recordings are silent |
| `render.gd` | Still renders and frame timing |
| `hub.tscn`, `hub.gd`, `lamp_light.gdshader`, `lamp_shade.gdshader` | The hub spike: a room at night, open to the sky (four walls, no roof: pl-gdo.2), lit by a shadow lamp whose glazed shade throws the core's pattern across the walls (`Godot --path godot res://hub.tscn`; `--yaw`/`--pitch <deg>` to aim the camera; `--starlight <x>` scales the night's cool fill from the open sky (pl-gdo.4), `--exposure <stops>` the exposure; Q and E turn the shade; line its thrown pattern up with the far wall's inlay and the wall opens into Persia) |
| `stars.gd`, `stars.gdshader`, `night_sky.gdshader` | The hub's night sky (pl-gdo.3): the Bright Star Catalogue's 9,096 stars (`sky/stars.bin`, from `core/stars.py`) over the world last visited, turned by sidereal time taken from the project's sun, with extinction and twinkle toward the horizon, and a faint Milky Way on the real galactic plane. `--day`/`--hour` set the sky's clock, `--sky_speed` runs it faster, `--check_sky` prints where Polaris, Vega, Betelgeuse and Sirius stand and quits. |
| `book.gd`, `book_page.gdshader`, `lamp_light.gdshaderinc`, `fonts/` | The Book in the hub (pl-eg7.3): a Divan of Hafez on a plain lectern beside the lamp. Its pages are the core's manuscript pages with the ghazals (`book/divan.json`) set in Noto Nastaliq (OFL, `fonts/OFL.txt`), drawn once into textures; it reads right to left, so ← and → turn the left-hand leaf over onto the right and back, the leaf curling as it goes. The pages take the lamp's thrown pattern (`lamp_light.gdshaderinc`, shared with every hub surface), and a small oil lamp on the lectern lights them untinted so the script reads (computed in `book_page.gdshader`: a Godot light would be tinted by the shade like all the hub's light). T lays Gertrude Bell's English (1897, pl-eg7.6) over the scene, one column per ghazal on the open spread, never on the pages; `--english` starts with it shown. `--view book` stands at the lectern; `--book_hold <0–1>` holds a leaf part-way; `--book_spread <n>`; `--book_pages <dir>` saves the drawn pages. |

The bakes come from `blender/bake_bounce.py`; how they and the glass work, and how Godot
compares with the web and Cycles, is in `docs/decisions.md` and `docs/fidelity/`.
