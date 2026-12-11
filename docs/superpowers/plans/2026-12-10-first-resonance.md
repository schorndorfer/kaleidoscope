# The First Resonance Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** When a whole star of coloured light from a window set at the drafting table sits centred in the Glass Hall's niche, the hall answers: the light swells, a setar sounds from the niche, a couplet of Hafez appears, and the ghazal is recorded for the Book.

**Architecture:** The core (`persia/resonance.py`) traces points on the niche's back wall towards the sun, through the east wall into the glass picture, and asks whether they fall within one whole star of the pattern a sentence draws. The web and Godot port that test and are held to it by shared cases, as the sentences are. Each renderer runs it every few seconds while the sun is up and plays the moment. The record of what was found is kept as the windows are. A sealed test in the studio proves that a real sentence, date and hour answer.

**Tech Stack:** Python (core, numpy, shapely), TypeScript (Three.js web viewer), GDScript (Godot 4), pytest.

**Spec:** `docs/superpowers/specs/2026-12-10-first-resonance-design.md`

## Global Constraints

- No sentence, window, date or hour that answers may be written in the public repository: not in code, tests, docs, commit messages or Beads notes on public issues. They go in the studio only (`../kaleidoscope-studio`).
- The trigger is a measurement of light; nothing compares a sentence with a stored one.
- Only real clouds: a cloud may drift off the sun by the cloud field's own motion, sped up; none is ever added.
- The poem is shown, never read aloud. Hafez's Persian is copied from Ganjoor (Qazvini–Ghani) and Bell's English extracted by script from Project Gutenberg, never typed from memory (`persia/divan.py`'s rules), and goes to the expert review list (`docs/expert-review.md`).
- The record is kept even when the moment isn't seen. The check runs whenever the sun is up and the east glass holds something from the table, wherever the player is in Nasir al-Mulk.
- Only windows set at the table count: the built glass never answers.
- Core plans: z north. Renderers: z south (`core/frame.py`). Placed positions are in plan coordinates.
- Automated runs (shots, tours, tests) keep no record, as with the windows (`docs/decisions.md`, "Keeping the windows you make").
- **The couplet is written, not just shown** (owner, 10 Dec 2026): the Persian appears in nastaliq as if being written at the moment, right to left, word by word, along each word's diagonal descent, the ink settling darker as it dries; Bell's English fades in beneath once the line is written.
- Changes of look or sound are shown to the owner (labelled pictures, a recording) before any commit. Commits and pushes only with the owner's approval. Commits end with `Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>`.
- **The studio sync changes.** Once the studio has commits of its own (Task 5), `merge --ff-only public/main` fails. Sync with `git -C ../kaleidoscope-studio merge --no-edit public/main` from then on, and update the sync note in `bd remember` to match.

## Review Focus

1. **The sun behind cloud at the moment of answering.** The trigger must not depend on brightness: a star in the niche under cloud still answers, and then the cloud drifts off. Test in Task 4: `niche_answers` ignores cloud entirely, since it takes no cloud input.
2. **A record that changes while a moment plays** (the player sets another window mid-moment). The moment finishes, and the check is re-run on the new record afterwards. Test in Task 8 (web) and Task 9 (Godot): setting a window during a moment doesn't start a second one.
3. **The same morning, again.** Once answered, the same record doesn't answer again until the next day's sunrise, even though the star stays put for minutes. Test in Task 4: `NicheWatch.step` fires once per record per day.
4. **Coming back with the answering windows already set** (restored from the record) at the right hour. It must answer on arrival, not only after a fresh set. Test in Task 8 and Task 9, through the existing `?record=` / `--windows_record` routes.
5. **A star that's whole but off-centre, or centred but cut by the frame or the arch's edge.** It must not answer. Test in Task 4, with made-up stars.

---

### Task 1: Measure where the niche's light comes from (throwaway)

A study, not product code. It settles the numbers Task 4 needs and confirms that some sentence can answer and most can't.

**Files:**
- Create: `/private/tmp/claude-501/s/824044960072/scratchpad/resonance/measure.py` (scratch, never committed)
- Create, in the studio only: `../kaleidoscope-studio/docs/sealed/niche-resonance.md` (the findings)

**Interfaces:**
- Consumes: `core.sunlight.sun_direction(solar_hour, day_of_year, latitude)`, `core.sunlight.lit_through`, `persia.drafting.window_strips(layout)`, `persia.pattern.star_pattern`, `persia.glass.pattern_origin`, `build._layout()`, the hall's niche (`glass_hall.py` `niche_at = (-6.5, 0, 0)`, `HALL_NICHE.radius = 2.0`, `spring = 3.0`).
- Produces (values for Task 4's constants): `NICHE_CENTRE` (plan x, y, z on the back wall), `CORE_RADIUS` (m), `RING_RADIUS` (m), `CENTRE_TOLERANCE` (m), `SEEING_ELEVATION` reuse (4°), and the list of (window, day range, hour range) that can reach the niche (studio only).

- [ ] **Step 1:** For each of the six strips, every 5 days and every 10 minutes of morning: trace the niche's back-wall centre at heights 0.5–3.0 m towards the sun, and record which strip it passes through, and where in the picture (px).
- [ ] **Step 2:** For each of the six tilings at angles 20–80° in 5° steps and each palette, find whether a whole star (core ≥ `CORE_RADIUS` inside one star polygon, ring outside it) is centred within `CENTRE_TOLERANCE` at any of those moments. Start at `CORE_RADIUS` 0.15, `RING_RADIUS` 0.45, `CENTRE_TOLERANCE` 0.25, and tune.
- [ ] **Step 3: Check the bounds.** At least one sentence answers on some morning, and fewer than 5% of the sentences tried answer on any morning. If none answers, or more than 5% do, stop and bring the numbers to the owner.
- [ ] **Step 4:** Write the findings, with the chosen constants and the answering sentences and moments, to the studio file. Don't commit yet (Task 5 commits it).

### Task 2: Scale is a word of the sentence

The owner's decision after Task 1 (spec, "What the measurement found"). A fifth, optional part:
`east-3:6.6.6:30:Kashan:0.6`, the stars' size relative to the glass's own; absent, it's 1, so
records kept before still read.

**Files:**
- Modify: `src/persian_light/persia/sentences.py`, `web/src/sentences.ts`, `godot/drafting.gd` (the sentence functions); `tests/test_sentences.py` (cases with and without scale)
- Modify: `web/src/drafting.ts` and `godot/drafting.gd` (a Scale control, 0.3–1.0 in steps of 0.05, default 1; `Design.scale`; drawing at radius × scale on the board and in the windows); `web/src/main.ts` (`windowSetter` draws at radius × scale)
- Modify: `docs/decisions.md` ("Keeping the windows you make": the fifth part)

**Interfaces:**
- Produces: `sentence(window, tiling, angle, palette, scale=1.0) -> str`, writing the fifth part only when scale ≠ 1, rounded to 2 places; `parse_sentence(s) -> (window, tiling, angle, palette, scale)`. In TypeScript, `Said.scale: number`. In GDScript, the dictionary gains `"scale"`.

- [ ] **Step 1: Write the failing tests:** `sentence(2, "6.6.6", 30.0, "Kashan", 0.6) == "east-3:6.6.6:30:Kashan:0.6"`; `sentence(..., 1.0)` has no fifth part; `parse_sentence("east-3:6.6.6:30:Kashan")[4] == 1.0`; `"east-3:6.6.6:30:Kashan:0"` and `"…:x"` are refused (scale must be > 0). Add those cases to `CASES` so the web and Godot are held to them.
- [ ] **Step 2:** Run `uv run pytest tests/test_sentences.py -v`. Expected: FAIL.
- [ ] **Step 3:** Implement in all three, and add the Scale control and drawing in both renderers.
- [ ] **Step 4:** Run `uv run pytest tests/test_sentences.py tests/test_godot_drafting_windows.py tests/test_web_windows_kept.py -v`. Expected: PASS.
- [ ] **Step 5:** Labelled pictures for the owner: a window at scale 1 and at 0.5, in both renderers. Commit only after approval.

### Task 3: A window you set takes your pattern in its arch head too

**Files:**
- Modify: `src/persian_light/persia/glass.py` (`window_mask_and_frame(panel)` also returns a third image, `head`: the frame with the sunburst left out, its glass in the mask, so the pattern shows through the head); `src/persian_light/persia/build.py` (the `hall-window` asset gains `"head": "glass/hall-window-head.png"`)
- Modify: `web/src/main.ts` (`windowSetter` lays `head` over the strip it sets instead of `frame`); `godot/drafting.gd`, `godot/window_compose.gdshader` (the same, by a `head` sampler)
- Test: `tests/test_drafting.py` (`test_the_head_shows_the_pattern`), `tests/test_godot_drafting_windows.py` (the set strip's head differs from the built sunburst)

**Interfaces:**
- Produces: `window_mask_and_frame(panel) -> tuple[Image, Image, Image]` (mask, frame, head). The head's opaque wood: the arch's outline, the transom, the band of small panes and the sash; its glass: the head above the transom, the band and the sash panes.

- [ ] **Step 1: Write the failing test** `test_the_head_shows_the_pattern`: in a strip's head (above `spring + 0.1`, inside the arch, more than 0.05 m from the outline), the head image's alpha is 0, and the mask's is 255; below the transom, head and frame are identical.
- [ ] **Step 2:** Run it. Expected: FAIL (two images returned).
- [ ] **Step 3:** Implement, and update every caller of `window_mask_and_frame`.
- [ ] **Step 4:** Run `uv run pytest tests/test_drafting.py tests/test_godot_drafting_windows.py -v`. Expected: PASS.
- [ ] **Step 5:** Labelled pictures for the owner: a set window's head before and after, in both renderers. Commit only after approval.

### Task 4: The core's light test

**Files:**
- Create: `src/persian_light/persia/resonance.py`
- Test: `tests/test_resonance.py`
- Modify: `AGENTS.md` (the module listing, after `sentences.py`)

**Interfaces:**
- Consumes: `persia.sentences.parse_sentence`, `persia.drafting.window_strips(layout)`, `persia.windows.GLASS_HALL_PANEL`, `persia.pattern.star_pattern`, `persia.glass.pattern_origin`, `core.sunlight.sun_direction`, `lit_through`.
- Produces:
  - Constants (from Task 1): `NICHE_X = -8.5`, `NICHE_Z = 0.0` (the back wall's middle; any height from 0.6 to 2.7 m), `CORE_RADIUS = 0.15`, `RING_RADIUS = 0.45`, `CENTRE_TOLERANCE = 0.10`, `STAR_POINTS = 8`; `RING_POINTS = 8`, `CORE_POINTS = 5`.
  - `niche_points(layout: Layout) -> tuple[list[Vec3], list[Vec3]]`: the core and the ring of points on the back wall (plan coordinates).
  - `through_glass(layout: Layout, sun: Vec3, point: Vec3) -> tuple[int, float, float] | None`: the strip index (north to south) and the picture pixel (u px, v px) the sun reaches `point` through; None if it comes through no glass (the door, the wall, a column).
  - `star_at(sentence: str, px: tuple[float, float]) -> tuple[int, int] | None`: the index of the star polygon of that sentence's pattern (at its scale, Task 2) containing the picture pixel `px`, and its number of points; None if it's in a tile, a rosette or the lead. (Hankin tilings and Penrose; girih and Darb can't be set, so they're never asked.)
  - `niche_answers(layout: Layout, record: list[str], day: float, hour: float) -> bool`: True when every core point is lit through one **eight-pointed** star (a 4.8.8 octagon's, spec Decision 3) of a window the record set, through the same star, every ring point is lit through something else or nothing, and that star's centre (traced back to the wall) is within `CENTRE_TOLERANCE` of `NICHE_CENTRE`. False below `SEEING_ELEVATION`.
  - `class NicheWatch` with `step(record: list[str], day: float, hour: float) -> bool`: True once when `niche_answers` turns true; not again for the same record until the day's number changes.

- [ ] **Step 1: Write the failing tests.**
  - `test_the_built_glass_never_answers`: `niche_answers(layout, [], d, h)` is False for every day in steps of 5 and every 10 minutes from 5 to 12.
  - `test_nothing_answers_at_night_or_below_seeing`: False at hour 2 and 21, with any record.
  - `test_light_through_the_door_isnt_glass`: `through_glass` is None for a niche point when the sun lies along the line through the open middle arch (equinox sunrise, `sun_direction(6.1, 80, PLACE.latitude)`).
  - `test_only_an_eight_pointed_star_answers`: `_whole_star` with all core points on a six-pointed star, centred, is False; on an eight-pointed one, True.
  - `test_star_at_finds_the_star_and_not_the_tile`: for `"east-3:6.6.6:30:Kashan"`, the pixel at a star centre from `star_pattern` gives that star's index; a pixel at a tile corner gives None.
  - `test_an_off_centre_or_cut_star_doesnt_answer`: drive the private helper `_whole_star(core_hits, ring_hits, centre)` with made-up hits: all core points on star 4 and ring points on others, with the centre 0.1 m away → True; the same with the centre `CENTRE_TOLERANCE + 0.05` away → False; one ring point on star 4 → False; one core point None (frame) → False.
  - `test_the_watch_answers_once_a_day`: with `niche_answers` monkeypatched to True, `step` gives True, then False for the next 30 calls the same day, then True on the next day's first call.
- [ ] **Step 2:** Run `uv run pytest tests/test_resonance.py -v`. Expected: FAIL, no module `resonance`.
- [ ] **Step 3:** Implement `persia/resonance.py`, with the constants from Task 1. `through_glass` maps the wall hit to the picture with u = (x − panel.x0)·px_per_m, v = (panel.y1 − y)·px_per_m, and checks the hit is inside an arch outline that isn't a door (as `first_playable._through_arch` does, with columns and massing), and on glass by the head image (Task 3) for a window the record set, by the frame for one it didn't.
- [ ] **Step 4:** Run `uv run pytest tests/test_resonance.py -v`. Expected: PASS.
- [ ] **Step 5:** Commit, with the owner's approval: `git add src/persian_light/persia/resonance.py tests/test_resonance.py AGENTS.md`.

### Task 5: The sealed test (studio only)

**Files:**
- Create: `../kaleidoscope-studio/tests/sealed/test_niche_resonance.py`
- Commit there: `../kaleidoscope-studio/docs/sealed/niche-resonance.md` (from Task 1)

**Interfaces:**
- Consumes: `resonance.niche_answers`, `resonance.NicheWatch`, and the answering sentence and moment from Task 1's findings.

- [ ] **Step 1: Write the tests.**
  - `test_the_niche_answers`: True for the found sentence at the found day and hour.
  - `test_but_not_an_hour_either_side`: False an hour before and an hour after.
  - `test_nor_the_wrong_window`: False for the same design set in each neighbouring window.
  - `test_nor_a_near_angle`: False for the angle ±5°.
- [ ] **Step 2:** Run `cd ../kaleidoscope-studio && uv run pytest tests/sealed -v`. Expected: PASS (the core exists).
- [ ] **Step 3:** Commit in the studio only, push to the studio's `origin`, and switch the sync to `merge --no-edit` (Global Constraints).

### Task 6: The ports, held to the core

**Files:**
- Create: `web/src/resonance.ts`; `tools/web_resonance.mjs` (like `tools/web_sentences.mjs`)
- Modify: `godot/drafting.gd` (a "resonance" section of static functions, after "sentences")
- Create: `tools/godot_resonance.gd` (like `tools/godot_sentences.gd`)
- Test: `tests/test_resonance.py` (two more tests)

**Interfaces:**
- Consumes: Task 4's functions as the reference; the drafting port's tiles and `hankin` (`web/src/drafting.ts` `hankin`, Godot `drafting.gd` `draw_pattern`'s tile loop). Add `starsIn(data, design, radiusPx, origin, bounds): XY[][]` to `drafting.ts`, and `stars_in(...)` to `drafting.gd`: the star outlines `draw` makes, in the same order as the core's `star_pattern`.
- Produces: web `throughGlass`, `starAt`, `nicheAnswers`, `class NicheWatch`; Godot static `through_glass`, `star_at`, `niche_answers`, and a `NicheWatch` inner class. The names and meanings are Task 4's, in renderer coordinates (z south) at the boundary: each takes the layout JSON the renderer already has.

- [ ] **Step 1: Write the failing tests** `test_the_web_viewer_traces_the_same` and `test_godot_traces_the_same`. They use one set of cases, 40 niche points × 4 moments, and check the strip, the pixel (±1 px) and the star index for each against Task 4's functions, plus `niche_answers` on the public False cases from Task 4.
- [ ] **Step 2:** Run `uv run pytest tests/test_resonance.py -k same -v`. Expected: FAIL, no tool scripts.
- [ ] **Step 3:** Implement both ports and both tool scripts.
- [ ] **Step 4:** Run the same command. Expected: PASS. Also run the studio's sealed test against the ports by adding `test_the_ports_agree` there: run `tools/web_resonance.mjs` and `tools/godot_resonance.gd` on the answering case. Expected: True from both.
- [ ] **Step 5:** Commit, with approval.

### Task 7: The ghazal

**Files:**
- Modify: `src/persian_light/persia/texts/divan.json` (one ghazal, `"found_by": "niche"`)
- Modify: `src/persian_light/persia/divan.py` (`check` accepts `found_by`); `docs/expert-review.md` (the new ghazal on the list)
- Test: `tests/test_divan.py` (`test_a_found_ghazal_is_whole_and_copied`: it passes `check`, and its Bell stanzas are present)

- [ ] **Step 1:** Choose two or three candidate ghazals whose imagery is light, the sun or a veil lifting, by searching Bell's text and the matching Ganjoor ghazals by script. Bring them to the owner with Bell's English, and the owner chooses.
- [ ] **Step 2: Write the failing test.**
- [ ] **Step 3:** Copy the chosen ghazal in, by the same script route `divan.json`'s existing two came in by (Ganjoor and Gutenberg, recorded in the file), never typed.
- [ ] **Step 4:** Run `uv run pytest tests/test_divan.py -v` and `uv run python tools/check.py`. Expected: PASS.
- [ ] **Step 5:** Commit, with approval. Tasks 8 and 9 read the couplet from here: the ghazal's first couplet and Bell's first stanza.

### Task 8: The moment and the record, in the web viewer

**Files:**
- Create: `web/src/moment.ts` (the moment's timeline: the swell, the setar, the couplet, the fade)
- Modify: `web/src/main.ts` (run `NicheWatch` every 3 s of sky time while the sun's up; start the moment; keep the record); `web/src/clouds.ts` (`clearSun(seconds: number): void`, which speeds up the field's drift until the share at the eye is ≥ 0.95, then restores the speed); `web/index.html` (the couplet's overlay, `#couplet`, with Persian in Noto Nastaliq, which the hub already uses, and Bell's English beneath)
- Modify: `src/persian_light/persia/build.py` (a `music-setar-<mode>-niche` phrase asset, made like the `-shur` phrases)
- Test: `tests/test_web_resonance_kept.py` (like `tests/test_web_windows_kept.py`)

**Interfaces:**
- Consumes: Task 6's `NicheWatch`; `sentences.ts` `loadRecord`/`saveRecord`; the `niche-voice` sound source.
- Produces: the record of what was found, `localStorage` key `kaleidoscope/found/<world>/<space>`, a JSON list of resonance ids (`"niche"`). Tests use `?record=` as with the windows: found under `kaleidoscope/record/<name>/found`.

- [ ] **Step 1: Write the failing test** `test_the_niche_is_found_and_kept`. It loads a page with `?record=t&found=check`, where `found=check` forces the watch's next step to answer (only in the development server, `import.meta.env.DEV`, so no player can use it; it skips the light, not the record). Then it reloads with `?record=t` and asserts the `data-found` attribute on `#scene` lists `niche`. Also `test_no_second_moment_while_one_plays`: a window set 5 s into a forced moment leaves `data-moment` counting 1. And `test_it_answers_on_arrival`: with windows kept in record t and `found=check`, the first watch step after the restore answers, with no window set on this visit.
- [ ] **Step 2:** Run it. Expected: FAIL.
- [ ] **Step 3:** Implement. The moment: ~30 s in total. The light swells over 4 s: `clearSun(4)` if the share is < 0.95, else the sun's strength × 1.15, eased. The setar starts at 3 s from the niche-voice position. The couplet starts being written at 6 s: each word of the Persian revealed right to left by a soft-edged wipe along its own slant (the word's ink bounds from the font's shaping, at a reed pen's pace, about 0.5 s a word, short pauses between half-lines), its ink going from 85% to full darkness over 1 s; Bell's English fades in over 2 s once the Persian is written. It holds 10 s, then everything fades out over 4 s. A new moment can't start while one plays (Review Focus 2).
- [ ] **Step 4:** Run it. Expected: PASS. Then record the moment from the found answer (studio values, passed on the command line, never committed) with `tools/web_frames.mjs` at 1 s intervals, for the owner.
- [ ] **Step 5:** Show the pictures, and commit only after the owner's approval.

### Task 9: The moment and the record, in Godot

**Files:**
- Create: `godot/moment.gd`
- Modify: `godot/world.gd` (the watch, as in the web, and the record at `user://found/<world>-<space>.json`, or beside `--windows_record`'s file as `<file>.found.json`); `godot/clouds.gd` (`clear_sun(seconds: float)`)
- Modify: `godot/book.gd` and `godot/hub.gd` (the Book shows a found ghazal: ghazals in `divan.json` with `"found_by"` appear only once that id is in the record)
- Test: `tests/test_godot_drafting_windows.py` (`test_the_niche_is_found_and_kept`, through `tools/godot_drafting.gd` with `--found check`)

**Interfaces:**
- Consumes: Task 6's Godot functions; the same record ids as the web.
- Produces: `book.gd` `found: Array[String]`. A ghazal with `found_by` not in `found` is left out of the pages.

- [ ] **Step 1: Write the failing tests** (as Task 8 Step 1, in Godot: found and kept, no second moment while one plays, answers on arrival).
- [ ] **Step 2:** Run it. Expected: FAIL.
- [ ] **Step 3:** Implement, with the same timeline as Task 8.
- [ ] **Step 4:** Run it. Expected: PASS. Then record the moment for the owner with `--frames_dir`.
- [ ] **Step 5:** Show the recording, and commit only after approval.

### Task 10: Close

- [ ] File follow-ups in Beads: true stroke order for the written couplet (each letter's pen path from its centreline, dots last);
  showing found ghazals in the web (it has no hub yet); the second resonance (the figure on the floor, two windows); a public-domain recitation, if one turns up.
- [ ] Run `uv run python tools/check.py` and the studio's sealed tests. Expected: all pass.
- [ ] Add "The first resonance (pl-0z9.4)" to `docs/decisions.md` (the mechanism and the moment, never the answer), and the owner's reactions to `docs/worlds/taste.md`.
- [ ] Close pl-0z9.4 with the owner's approval, then push and sync, with the studio now merging (Global Constraints).
