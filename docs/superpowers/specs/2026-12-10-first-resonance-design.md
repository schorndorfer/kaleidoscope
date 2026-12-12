# The first resonance: a star of light in the niche (pl-0z9.4)

## Intent

The design note (`docs/making-the-glass.md`) makes the drafting table the main verb. You make
the hall's windows; most of what you make is simply beautiful; a few things *resonate*, and
the place answers. This is the first resonance, taken end to end as the proof: a sentence, the
light test that finds it, the moment in the hall, and its record in the Book.

The owner chose it from three candidates (10 Dec 2026). The muqarnas niche in the Glass Hall's
west wall stands where a mihrab would, facing the east glass. On the right morning, the
coloured light from one window you made settles in it as a whole star, and the hall answers.

A second resonance, two neighbouring windows completing one figure on the floor, was also
liked. It comes next, as its own task, on the same machinery.

## Goals

- When a whole star of coloured light sits centred in the niche, the hall answers, in both
  renderers, at the same moments.
- What the answer is, in order, over about half a minute:
  1. **The light swells.** If a cloud is over the sun, it drifts off and the light really
     brightens. If the sky is clear, the light holds and deepens a little, as if a thin
     haze had lifted. (Owner: only real clouds, never a staged one.)
  2. **A setar phrase sounds from the niche** (the `niche-voice` sound source), in a
     dastgāh mode, from the synthesized instruments that already exist (`persia/dastgah.py`).
  3. **A couplet of Hafez appears**, quietly, in the Persian with Gertrude Bell's English
     beneath, then fades. It's shown, never read aloud (owner).
  4. **The ghazal is added to the Book in the hub,** where it waits next time: the record.
     It goes in even if you weren't there to see it, in the dome chamber or looking the other
     way (owner). The light answered either way; you find out from the Book.
- The core holds the reference light test, and the web and Godot are held to it case by case,
  as with the sentences (`tests/test_sentences.py`).
- A sealed test in the studio proves that at least one sentence, date and hour answers, and
  that the trigger isn't easy: most sentences, and the right sentence at most hours, don't.

## Non-goals

- The completed figure on the floor (the next resonance).
- The hub lamp taking a resonant sentence as its shade (pl-0z9.5).
- Telling the player there's anything to find. No hint, no counter, no list.
- A spoken recitation. If a real public-domain recording turns up, it can join later.

## Anti-goals: it fails, even if it technically works, when

- **It matches a stored answer.** No sentence, window or date may be written anywhere as
  "the answer". The trigger is a measurement of light, and anything that answers it answers
  (`making-the-glass.md`, principle 5).
- **It's too quiet to notice.** The first play-test (pl-kss.4) found a reveal has to be seen.
- **It's too easy.** If the niche answers to many sentences on many mornings, it means
  nothing.
- **The weather is staged.** The hall doesn't move clouds to make its point.
- **Hafez's words are recalled, not copied.** The couplet comes from the Book's own text
  (`persia/divan.py`, copied from Ganjoor and from Bell's 1897 translation), never typed
  from memory.

## Approaches

The owner chose **A**.

- **A. Each renderer measures the light in the niche.** A small set of points on the niche's
  back wall and lower tiers is traced towards the sun to the east wall: which window, and
  where in its glass. That says which part of the pattern each point is lit by. The core
  holds the reference; the renderers port it and are tested against it. *Chosen:* it's cheap,
  it's the same in both renderers, it's testable in the core, and it's the pattern the project
  already uses (the first playable's `_through_arch` and `shard_lit`, the drafting port).
- **B. Read the rendered picture** from a hidden camera. It's truest to what you see, but
  costly, and the renderers' lighting differs, so they could disagree about whether the niche
  answered. It also can't be tested in the core.
- **C. Work out the answers ahead of time** and look them up. That's a stored answer list,
  which principle 5 forbids, and the angles are continuous anyway. Ruled out.

## The trigger: decided, and why

- **A whole star, not one colour.** The niche is 4 m wide (`MuqarnasSpec.radius` 2.0), and
  its hood springs at 3 m. The glass's cells are about 0.3–0.7 m across (`star_radius_px`
  34 at reference scale), so the niche can never be all one colour. A star's light is about
  0.7 m across, so it can sit whole within the niche. (My call, from the owner's "all one
  colour, or a whole star centred", on this measurement.)
- **Where the light can reach.** Sunlight descends, and the windows' tops are about 5.4 m
  high, so it reaches the niche's back wall and its lower tiers, never the crown. The target
  is the back wall, centred, at whatever height the sun allows.
- **What "whole and centred" means:** every point within a small circle at the niche's centre
  is lit through the same star polygon of the pattern. A ring of points just outside it is lit
  through other polygons, or the frame. And the star's centre falls within a set distance of
  the niche's centre. The sizes are settled by measurement (below).
- **Which window can do it** depends on the season. The middle arch, opposite the niche, is
  the open door, so the niche's light usually comes through it plain. By rough geometry, the
  2nd window from the north reaches the niche near midsummer, and the 5th near midwinter.
  Measuring this properly is the first step.

## What the measurement found, and the owner's decisions (10 Dec 2026)

The study (the plan's Task 1) found that, as built, the table's light can never reach the
niche. Two decisions followed.

- **Why it can't.** The table's pattern showed only in the orosi's lower sash, whose top is
  2.95 m up. To clear the court's far façade (7 m high, about 25 m east of the hall), the sun
  must stand at least about 9° high. At that angle, light through the sash has dropped below
  0.5 m by the time it crosses the hall, so it lands on the floor and the foot of the west
  wall. Light reaches the niche, at 1–2.7 m, only through the **arch heads**, the fixed
  sunburst fans above the transom. The sash panes are also too small (about 0.38 × 0.48 m,
  a medallion at each one's heart) for a whole star to pass through one.
- **Decision 1: scale is a word of the sentence.** A fifth part, the size of the stars
  relative to the glass's own, so `east-3:6.6.6:30:Kashan:0.6`. A sentence without it means
  scale 1, so records kept before still read. The table gets a Scale control.
- **Decision 2: a window you set takes your pattern in its arch head too.** Where the fixed
  sunburst is, a window set at the table shows the pattern, so the head is your canvas, and
  it's what reaches the niche. The sash below keeps its bars and medallions. Windows you
  haven't set keep their sunburst.
- **Decision 3: the star must be eight-pointed,** like the niche's own muqarnas, built on an
  eight-fold plan (owner). Measured every minute, the light sweeps through so many alignments
  that a "centred" tolerance alone would have to be about 2 cm to keep answers rare, a
  precision no one could see. Asking for the stone's own eight points keeps them rare with a
  visible 10 cm tolerance, and the niche hints at what it answers to.
- **With all three,** some arches reach the niche, each on a few mornings a year at its own season,
  for about half an hour; a whole star can sit centred there; and the "centred" tolerance is
  set so that fewer than 5% of (window, tiling, angle, scale) choices ever answer. The
  arches, the seasons and the tolerance's evidence are in the studio's sealed file.
- **Decision 4 (11 Dec 2026): the star must be whole on the wall, as the eye sees it**
  (owner, from pictures). Renders showed stars answering when the edge of an arch head's
  light, or the hood, cut them: a ring point above the hood sees no glass, so "none of the
  ring lit" passed. Now eight more points round a 0.24 m circle must be lit by the same star,
  and heights are searched only up to 2.55 m, where the 0.45 m ring stays below the hood's
  spring. Of the sizes shown (0.20, 0.24, 0.28 m), 0.24 m keeps the stars whole in pictures
  and still leaves a region of choices a player can find by feel. The counts are sealed.

## Constraints

- Coordinates: the core's plans have z north; the renderers' frame has z south. Anything
  exported goes through `core/frame.py`.
- The pattern geometry the trace needs (which polygon a point of glass is in) has to agree
  in all three languages. The drafting port already draws the same stars in the web and Godot
  as the core, with checks on it (`port_error`, `penrose_error`).
- Clouds dim the direct sun point by point (pl-2rl.1). A cloud "drifting off" has to be the
  cloud field's own motion, sped up or nudged at most, never a cloud added.
- Spoilers: the sealed test, and anything that names a working sentence, date or hour, live
  in the studio only (`../kaleidoscope-studio`). The public code says what kind of light the
  niche answers to, and nowhere names an answer.
- Cost: the check runs every few seconds while the sun is up and the east glass has something
  from the table in it, wherever you are in Nasir al-Mulk (it's one layout), since the record
  is kept unwitnessed too. It's a few traced points, not a render. It runs only while the
  world is open: time the game isn't running doesn't count.

## The order of work

1. **Measure first (a throwaway study).** For each east window, across the year and the
   morning hours, where its light lands on the niche, and how large a part of the glass the
   niche's centre sees. Settle the circle and ring sizes, and confirm that some sentence can
   answer at all and that most can't. If none can, come back to the owner before building on.
2. **The core's light test** (`persia/resonance.py`, say): given the layout, a record of
   sentences, a day and an hour, whether the niche answers. Tests with made-up glass, in
   public.
3. **The sealed test** in the studio: a real sentence, date and hour that answer, and their
   neighbours that don't.
4. **The ports**, web and Godot, held to the core by shared cases.
5. **The moment** in both renderers: the light swell (cloud or haze), the setar phrase, the
   couplet, the fade.
6. **The record:** the ghazal added to the Book in the hub, kept between visits as the windows
   are.
7. **Labelled before/after pictures, and a recording of the moment,** for the owner's eye
   before anything is committed.

## Left to the builder

- Which ghazal. Choose from the Book's own text, one whose imagery is light, the sun, or a
  veil lifting, and bring two or three to the owner with Bell's English.
- The setar phrase: its mode (perhaps the dastgāh the hour already plays in), length and
  loudness.
- How the couplet is shown: where on the screen, the type, how long it stays.
- How long the moment lasts (about half a minute), and that it can't repeat for the same
  windows the same morning.
- What's heard of the moment from elsewhere in the building, if anything (a far setar,
  perhaps), when you aren't in the hall to see it.
- How the light's swell is drawn in each renderer, within "only real clouds".
