# The drafting table's lamp: design

12 Dec 2026. Owner's choices from a conversation and throwaway Cycles renders
(`docs/worlds/taste.md`, 12 Dec). Beads: to be filed under the drafting table's epic.

## Intent

A hanging fānūs, a pierced brass lantern with coloured glass panes, floats on a chain over
the corner of the Glass Hall's drafting table. Its glass is the last design drawn at the
table, so the lantern throws your own pattern, in coloured light, across the walls, the
table and the floor around it.

Why (owner): something to **draw you to the table**, **another source of coloured patterns**
in the hall besides the windows, and **an object worth looking at in its own right**. The
owner's reference was a mosaic lamp hanging in a dark room with its pattern thrown on the
wall; they chose the hanging lantern over a standing one and a glass tulip on the table for
"the floating aspect of it".

## Goals

- From across the hall at dusk, the lit lantern and the pattern around it are what you
  notice in that corner, and they lead you to the table.
- The pattern on the walls, table and floor is the lantern's glass, with its lead lines and
  colours, the same in the web and in Godot.
- Drawing at the table changes the lantern's glass: you see your design thrown around you
  while you work, before you set it in any window.
- The lantern itself is a handsome object: brass frame and cap, glowing panes, a flame.

## Non-goals

- No puzzle, no resonance: the lantern's light is not read by the niche's test or any other
  (the niche is lit only by the sun through the east windows, and stays so).
- Not the hub's lamp taking a sentence (pl-0z9.5), though the two may later share the
  pattern-to-light code.
- No new lamps elsewhere; the hall's seven oil lamps stay as they are.
- Not a light you carry or turn on and off.

## Anti-goals

- It must not look like a modern souvenir mosaic lamp (the reference is Turkish revival
  work): its form is a period Persian fānūs, and the expert review is told it is our
  composition.
- It must not wash out the windows' coloured light by day: by day it is a glow in the
  shade, not a rival to the sun.
- It must not read as one more of the hall's oil lamps: its coloured, patterned light and
  its form set it apart.

## Constraints

- **Both renderers** (web, then Godot, the web's look approved first), from what the core
  exports; **no world names in renderer code**: the lantern's position, size and default
  glass come from the core through the layout and asset params, as the niche's do.
- **Engine frame**: positions and directions through `core/frame.py` (x east, y up, z south).
- The look is **approved from labelled before/after pictures**: at dusk and at night from
  the hall's middle aisle looking toward the table, from the table itself, and by day.
- **Kept between visits** like the windows: the lantern's design is saved beside the
  window record, under the same "keeping" rule (runs that keep nothing, such as `--glass`,
  `--shot` and tours, keep nothing).
- The full check (`uv run python tools/check.py`) stays green; ports are held to the core
  point by point, as the resonance ports are.
- Performance: one more light in the hall's surfaces; on the web the hall already spends
  its samplers carefully (16 per stage on Apple silicon), so the lantern's glass must fit
  the budget (one texture).

## Approaches considered

- **A. A fānūs with fixed glass,** throwing its pattern. Rejected: half of what the owner
  asked; the table wouldn't speak through it.
- **B. A fānūs whose glass is the last design drawn at the table** (chosen by the owner):
  the table's drawing lights the room before it's ever set in a window.
- **C. A lamp with plain light.** Rejected: no coloured pattern, which was one of the three
  reasons for it.

Forms compared in renders: a standing fānūs on a stool, a lāleh (glass tulip) on the table,
and a hanging fānūs. The owner chose the **hanging fānūs**.

## What was decided

- **Form:** an eight-sided hanging fānūs: flat coloured panes between brass corner posts,
  a brass base ring below, a pierced conical brass cap and finial above, one chain up into
  the vault. About 0.38 m across and 0.5 m of glass (0.6 m with cap), the size in the
  approved renders.
- **Place:** over the table's corner toward the east glass and the hall's end wall, its
  base about **1.4 m** above the floor (lower than the renders' 1.6 m, so a pool of its light
  falls on the table top too; owner agreed). Shown as a before/after at build time.
- **Its glass:** the last design drawn at the table (tiling, contact angle, scale, palette),
  as the table's board shows it, without construction lines. Until anything is drawn it is
  the table's opening design. Drawing updates it as you change the controls (not only when
  you set a window).
- **Lit day and night**, as a flame burns: at night the corner's strongest light; by day its
  panes glow and its pattern shows where the sun doesn't reach.
- **How its light is made:** as the hub's shade does it (`godot/lamp_light.gdshaderinc`):
  for each lit surface point, the ray to the flame crosses the lantern's glass, and the glass
  there colours the light, its lead lines throwing shadows. Through the open cap and base the
  light is plain (the cap is pierced: a sparse pattern of small holes on the vault above).
  Here the shade is an **octagonal prism**, not the hub's cylinder: the ray leaves through
  one of eight flat panes, and the pattern is mapped across each pane continuously around
  the lantern.

## Calls made in writing this up (not the owner's; checkable)

- **The board comes back as the lantern shows it.** On a return visit the table opens on the
  saved design (every control: tiling, including Penrose, girih and the Darb-i Imam, angle,
  scale, palette), not the opening design, so the board and the lantern never disagree. The
  saved record therefore holds the whole design, and both renderers' tables start from it.
- **The pattern's size on the glass** is the windows' (the same pixels per metre as
  `hall-window`'s glass), at the drawn scale, nudged to a whole number of repeats around the
  eight panes so the pattern closes; a design that never repeats (Penrose) has its one seam at
  the corner post facing the wall. The thrown stars' size is then judged in the pictures.
- **The niche:** only the resonance test must ignore the lantern. Its light may reach the
  niche faintly, as any lamp's would; no cut-off is built for it.
- **Walking:** the lantern hangs inside or just beyond the table's footprint; if it overhangs,
  the footprint grows to keep the walker from walking into the glass.

## What's left to the builder

- **The core** (`persia/lamps.py` or a new module): the lantern's mesh, its asset, its place
  in the layout (an object over the drafting table, set from the table's position) and its
  params: flame position, pane radius and height, sides, cap and base openings, the default
  glass (a strip texture of the table's opening design, as `shade-8fold-isfahan` is
  rendered). And the reference function the ports are tested against: for a point in the
  room, which pane and which (u, v) on the glass the ray from the flame crosses, or none.
- **The glass texture at run time:** the web's table draws into a canvas and its window
  setter composes window textures; the lantern needs the design rendered as a strip around
  the panes. Godot's `drafting.gd` composes windows in a viewport (`window_compose.gdshader`);
  the same for the lantern.
- **The web:** the lantern's light in the hall's surfaces (beside `lamps.ts`'s lamps and the
  windows' `glassLight.ts`), with occlusion as the hall's lamps do it (column rows) or
  better if cheap; its glow and haze as the oil lamps' bowls and haze.
- **Godot:** an `OmniLight3D` with shadows, as `lamps.gd`'s lamps, tinted by the glass in
  `space.gdshaderinc`'s `light()`. `light()` can't tell which omni light it is lighting
  with; one way is to tint only when the light's direction matches the lantern's flame
  from `world_pos` (the oil lamps lie elsewhere), or to give the lantern its own light
  layer/cull mask. The builder chooses and records it.
- **Levels:** its brightness by day and night, and whether the player's lamp keys (`-`, `=`)
  turn it with the hall's lamps, set by pictures with the owner.
- **The record:** the key and format for the saved design, beside the window record and
  `found`.
- **Docs:** a decisions entry; the expert review told the lantern is our composition (no
  source for one in this hall); taste notes from the approvals.
