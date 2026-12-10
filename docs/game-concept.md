# Game concept — draft

*Draft, 28 Nov 2026. This is the one-page concept for the Phase 1 exit gate (the gate into Phase 2). Test it in the Phase 1 spaces before committing.*

## Pitch
A first-person exploration game where you learn to read a world. Persian halls, gardens and domes are full of light, pattern, sound and verse you can't understand yet. As you understand them, you can restore the broken glass and choose the hour, and the spaces come alive and open the way on. No keys: the only things you carry are understanding and a few instruments you learn to use (a kaleidoscope, an astrolabe), never tokens that unlock doors.

## Core loop
**Explore → notice → learn → apply → the space performs → the way opens.**

1. **Explore** a space and **notice** something that doesn't make sense yet: a dark window, a sealed door, light landing on blank plaster.
2. **Learn** what you need, from the world itself: a pattern family, how the astrolabe works, a numeral system, a mode, a poetic meter.
3. **Apply** it with one of the two main verbs (below).
4. **The space performs**: coloured light falls where it should, an inscription appears, the dome rings, the pool shows a doorway.
5. **The way opens** to the next space.

## Main verbs
- **The glass, through the kaleidoscope.** Windows are broken or dark; shards show part of the design. You repair them with a kaleidoscope found elsewhere in the world, and it works only with the sun: while sunlight comes through the broken window, you look through its eyepiece at the lit shards. Its symmetry sets the mirrors, its angle shapes the star they form, and when both are right the view becomes the whole design and the window comes back from the core's generators. The puzzle is the real geometry, not a stand-in for it, and it ties the glass to time: an east window can only be mended in the morning. Restored glass changes the light, and the light is usually what solves the space.
- **The astrolabe.** You can't move the sun freely; you set the hour and day of the year with an astrolabe, a real Persian instrument you learn to use as you play. Each space has moments when it performs, fixed by which way it faces and the season (a winter-morning beam across the Glass Hall, stars of light on the hammam's pool at summer noon). The sun system from milestone 1.3 is the engine.

**Later verbs** (after the first two are proven): routing light into dark spaces with mirror mosaic (āyneh-kāri) and still water; acoustic puzzles (finding where the dome answers, tuning a room by opening niches, playing a phrase in the right dastgāh, completing a verse by its meter).

## Knowledge as progression
The model is *Riven* and *Outer Wilds*: places that were always there become readable once you understand them. Examples: reading abjad numerals on a sundial; recognising that a fragment belongs to a 10-fold girih field, not an 8-fold star pattern; hearing which mode a fountain's music is in. This makes the explainer layer (milestone 1.5) the game itself, not a separate mode.

## Make vs find
You **find** fragments and **make** the whole. Once you've learned enough, the **drafting table** opens as a reward mode in the spirit of *Townscaper*: design your own glass, tile or dome and see it built, with no puzzles.

## Structure and scope
- **One world is one year, told in its hours.** Each space performs at a time set by which way it faces and by the season, so Persia's chapters follow those times rather than the walking order, and the year turns as you go:
  1. **Vestibule and courtyard**, winter dawn: you arrive in the dark and the court fills with light.
  2. **Glass Hall**, winter morning: the east glass's light crosses the hall to the far wall (the first playable, below).
  3. **Hammam**, summer noon: down the stair, the oculi's stars reach the floor and the pool only when the sun is high.
  4. **Muqarnas iwan**, afternoon: it faces west, so the low sun goes deep under the arch and onto the hood.
  5. **Dome chamber**, spring to autumn: the drum's window images leave the walls and come down onto the floor as the year turns; the chapter is the seasons.
- The astrolabe sets both the hour and the date, so a chapter can ask for a season as well as an hour.
- **Sessions:** one chapter is 30–60 minutes. First release: Persia only, about 3–5 hours.
- **No fail states.** You can't die or lose progress; you can only not yet understand.

## Story and the hub
- No dialogue or narrator. The story is told through the buildings, inscriptions and poems.
- **The hub** is where you return between chapters and worlds: **a quiet room in a house, at night.** It keeps a record of what you've learned and greets you each session with a verse chosen at random, like a Hafez fāl. It belongs to no world, and being a room rather than a wood keeps it further from Lewis's imagery.
  - *Night:* each world is one day, dawn to night, so you come back when the sun has gone. The only light is a small household lamp, so its shadows are the strongest thing in the room. (Keep it a lamp, never a lamp-post: Narnia has a famous one.)
  - *The shadow lamp:* the lamp takes pierced shades. Fit one with a world's pattern and the shadows filling the room become that world's geometry: girih for Persia, tracery for a Gothic world, the grid of paper screens for a Japanese one.
  - *Mosaic light is the gate:* through coloured glass the lamp throws a mosaic onto the far wall; when the pattern completes, the wall stops being a wall and becomes the way in. Travel itself is the light-completes-the-pattern moment of the Glass Hall and the quasicrystal room.
  - *Shades are made from knowledge, not found:* at a small worktable you draw a world's pattern from what you learned there, and the lamp projects it. The first shade (Persia's) may be given; each later one is earned by understanding the world before it. The worktable can also be where the drafting-table mode lives.
  - *The Book lies here:* the branching tree (decided 29 Nov: a Book in the hub) is a book on the worktable or a shelf in this room, read by lamplight.
  - *The room grows with you:* it starts nearly bare (one lamp, one blank wall), and each world understood leaves something behind: a shade on a shelf, a new colour of glass, a pattern you can still project. By the end, the room is the notebook made physical.
  - *A possible return path, the camera obscura:* a pinhole lets a world's light in, projecting it onto the wall of the darkened room, upside down; stepping into the image is stepping through. Ibn al-Haytham described the camera obscura in his *Book of Optics* (c. 1021). The lamp throws light out to leave; the pinhole lets light in to return. Decide whether the room has one or both.
- **Carried between worlds:** knowledge only. Some of it transfers (light, geometry, time), so understanding Persia helps you begin reading the next world.

## Audience
For the author first, then close friends and family, then perhaps a wider audience (see `decisions.md`, 29 Nov 2026). Depth is allowed; the design rule is **layering, not easing**: an approachable main path that the world teaches, optional hints in the hub's notebook, and rare endings that stay deep. Friends and family play the web build from a link, and they are the fresh play-testers.

## Branching: an endless choose-your-own-adventure
Inspired by the *Choose Your Own Adventure* books, and the thrill of finding the one rare ending that needs exactly the right choices. The world is a near-infinite tree of possibilities, and its best places are found by understanding, not luck.

- **Every path is an address.** A sequence of choices (`L-R-R-L-up-R`) is hashed into a seed for the core's generators, which build the room, its glass, its tiling and its hour. The tree is effectively endless, yet every node is reproducible: you can return to a place, or tell someone how to reach it (Borges's Library of Babel, with doorways).
- **Rare endings at specific addresses.** Most nodes are generated: beautiful but ordinary. A few hand-made places sit at particular addresses deep in the tree. Twenty two-way choices deep is one in a million, so they can't be brute-forced; you have to know the way.
- **The way is learnable.** Paths can be read from the culture:
  - *Meter:* Persian verse is quantitative, a pattern of long and short syllables. If each choice is long or short, walking a line of Hafez's meter is a path, and reciting the verse with your feet leads somewhere unique. (ʿArūż also counts overlong syllables, which scan as long plus short, so a binary path simplifies; take the path from a properly scanned line, log the line and its scansion in `references.md`, and have it checked in the expert review.)
  - *Symmetry:* a path that traces an 8-fold star (turn, turn, return) leads where a random walk never would.
  - *Time:* the same doorway leads elsewhere at dawn than at noon, so the astrolabe is part of the address.
  - *Clues:* the generated rooms hint at the special ones (light falling toward one door, a broken verse on a wall).
- **Loops and convergence.** Some doors lead back and some regions funnel into the same courtyard, as in the books' loops, so the tree has a geography you can learn and map instead of pure noise.
- **Addresses are versioned.** Changing a generator (a new tiling, a tweak to the glass) changes every generated place behind every address, so a shared address could lead elsewhere after an update. Generated places may change between versions; hand-made places are looked up by address before anything is generated, so they never move.
- **Structure procedural, special places hand-made.** No machine-written prose or "Persian poetry" at the nodes: it drifts, repeats and raises the cultural-care issues in the plan. Real verses, quoted, are the better clues.
- **Where it lives: a Book in the hub** (decided 29 Nov, after the text prototype), possibly with endings that open doors in the real world. The whole Persia world as the tree was the other option; it would make most of Persia generated rooms between rare special ones. Branching stays inside the Book.
- **Prototype first, in text** (in `prototypes/branching/`, beside the glass-hall prototype): a small Python program with a deterministic tree from path hashes, generated room descriptions, and two or three hidden endings (one at a Hafez meter's address, one at a symmetry path). Playable in an evening; it tests whether hunting rare endings feels the way the books did.

### The text prototype: first notes (29 Nov 2026)
`prototypes/branching/branching.py` (stdlib only; `--play` for scripted play, `--walks` to set random walkers loose). Every room has two doors, one bearing left and one right; one is a long passage, one short, decided per room, so a walk reads two ways: by **sides** (the address, `v1:LRRL…`) and by **lengths**. Three hand-made endings: the **meter** (the lengths walk *mafāʿīlon* ×4, the meter of Hafez's first ghazal: 16 rooms), the **rosette** (the sides walk "turn, turn, return" eight times: 24 rooms; taken as 45° turns, the walk closes and you return facing the way you began) and the **quasicrystal room** (the sides walk the Fibonacci word: 21 rooms). Clues at the gate and in about one room in eight; a path right so far shows a sign at a few depths.

What it shows, played by its author (the fun can only be judged by someone fresh: see the follow-up bead):
- **Reproducible and shareable.** The same address is the same room; `go v1:LLRLLR…` walks straight there. Hand-made places are looked up before generation and don't move with the version, except that the meter, being walked in lengths, moves its L/R address while the way to it (walking the meter) stays.
- **Wandering doesn't find them.** 200,000 random walks up to 30 rooms deep found the meter twice (about one in 100,000) and the 21- and 24-room endings never.
- **Knowing the way, an ending is two or three minutes**; reading the same doors two ways (left and right, long and short) is the best idea in it: the rooms don't change, what you attend to does.
- **The signs make hill-climbing possible:** trying both doors and keeping the one that keeps the sign finds the meter in at most 16 tries a foot, the rosette in 64 per sign, without understanding either. Fewer signs (or none past the first) would make reading the clue matter more; worth testing both on a fresh player.
- **Generated rooms go flat fast in words.** Seven shapes, five tilings, three palettes and six hours repeat within a dozen rooms; between the hand-made places they are filler. In 3D the core's generators would carry more, but "beautiful but ordinary" is a real cost: most of the walk is not special.

**Input to the decision (whole world, or a Book in the hub; yours to make):**
- *A Book* keeps the hand-made spaces of Persia hand-made and the branching contained, an object you return to; the filler cost is paid only inside it, and the Book can be read in text and pictures, cheap to make deep. The prototype's strengths (addresses, two readings, endings found by understanding) all survive in a Book.
- *The whole world* gives every doorway weight, but makes most of Persia generated rooms between rare special ones, the risk the plan names (an endlessly expandable world), and the generated rooms would need to be good enough in 3D to bear it.
- On this evidence the Book looks the safer first step; a hybrid (a Book whose rare endings open doors in the real world) keeps the thrill of the special place without filling the world with ordinary ones.

### The first hand-made ending: the quasicrystal room
A room where Persian girih becomes Penrose tiling, in glass, ceramic and kaleidoscopic light. It rests on real history: Lu and Steinhardt (*Science*, 2007) argued that the girih of the Darb-i Imam shrine in Isfahan (1453) is nearly quasicrystalline, built by subdividing girih tiles into smaller ones and mapping onto a Penrose tiling with few defects, five centuries before Penrose. How intentional that was is debated by historians; the room lets the player see the connection, not assert it.

- **The walk.** You enter under Darb-i Imam-like girih (decagons and bowties, tile and strapwork). Deeper in, the pattern subdivides, each tile breaking into smaller girih tiles in the golden ratio. On the far wall the strapwork fades and the hidden construction layer shows through as Penrose's thick and thin rhombi: the same pattern at another scale.
- **Glass:** the windows carry the large girih, in the core's palettes.
- **Ceramic:** floor and walls carry the subdivided levels in glazed tile; the finest level in plain glaze, so the rhombi read clearly.
- **Kaleidoscopic light, the climax.** Sunlight projects the windows' girih onto the floor, stretched by the sun's angle. The floor is laid as the projection for one hour, so only then does the projected glass fall exactly over its own subdivision: one pattern at two scales, in light and clay. The astrolabe finds the moment.
- **The kaleidoscope can't mend this window.** A mirror kaleidoscope can only make patterns that repeat, and a repeating pattern can only have 2-, 3-, 4- or 6-fold symmetry (the crystallographic restriction). The 10-fold glass here never repeats, so the instrument that solved the Glass Hall fails: the rosette is perfect at the centre and breaks at its edges. Mending this glass takes the other method, subdivision. It is the first time a trusted tool stops working, for a real mathematical reason.
- **Its address is the Fibonacci word** (L, R, L, L, R, L, R, L, L, R…), the one-dimensional quasicrystal, built by the same golden-ratio subdivision. A path that never repeats leads to the room that never repeats; periodic or random walks never find it.
- **For the core:** this is the reason to do the Lu–Steinhardt subdivision deferred in `decisions.md`. Penrose tilings are simple to generate in Python (Robinson-triangle subdivision or de Bruijn's pentagrid); the girih-to-Penrose correspondence needs careful sourcing from the paper and its supplementary material first.

## First playable (milestone 2.2, grey-box; a rough web version first)
*The sketch as first written; what was built, and how play-testing and the light changed it, follows below.*

The Glass Hall: one glass panel in the east-facing orosi doors is broken, and its shards show an 8-fold design. Restore it, then use the astrolabe to find the winter-morning hour when its light reaches the muqarnas niche on the far wall and lights an inscription there that opens the way on. In the current light model that is a real, narrow window: on the winter solstice, about 7:45–8:30, between the sun's light fading in and its beam falling short of the far wall; the columns' shadows cross the beam on the way. If that is satisfying in grey-box, the concept holds.

### The rough web version (built 28 Nov 2026)
Open the viewer with `?space=first-playable`, or choose *First playable* in the space picker. As built, it differs from the sketch above in three ways. The broken window is the southernmost door, because its light is the one that reaches the west wall clear of the niche and the columns. Its shards show a 12-fold design, not the 8-fold of its neighbours, so the answer can't be copied from the next window. And the hidden thing is a cartouche with stars beside the niche, a stand-in for an inscription (no script is invented). It shows only where the restored window's own light falls on it. On the solstice that is about 7:30–7:55 at its centre, eight steps of the time slider. The core proves the puzzle can be solved (`tests/test_first_playable.py`) with the same light test the viewer uses.

**First notes, from building it and playing it through as its builder** (not yet a play-test with anyone seeing it fresh):
- **The shards do their job for the symmetry.** A wrong symmetry fails visibly against them, so choosing among 6-, 8-, 10- and 12-fold is reading, not guessing.
- **The angle is weaker.** Ten degrees apart, the candidates look different side by side, but against the shards a near miss shows only as small seams. With 16 combinations, trying them all is quicker than reading them, which undercuts "the puzzle is the real geometry". Possible fixes: fewer, more distinct angles; making the choice a construction (drag the contact angle and watch the star change) rather than a list; or a cost to trying.
- **The hour is found by noticing, and that can work.** Once restored, the window's coloured light is always on the floor or the wall somewhere, so the natural move is to scrub the time and follow it. The panel appears only when that light crosses it. But nothing tells the player to look at the west wall, and at the start time the beam is nowhere near it. A first-time player may not connect the two without a clue in the space (the niche drawing the eye, a mark on the wall, a line of verse).
- **The window is short.** About 25 minutes of sun time, under a minute of real dragging. That suits an "aha" moment, but only with a reason to be looking there.

What this answers for the open questions: recognise-and-choose is too easy to brute-force for the angle, which leans toward construction. A free astrolabe works when the world shows the light moving; whether it needs limits depends on how the space points the player.

## References
*Riven* and *Outer Wilds* (knowledge-gated progression), *The Witness* (the environment teaches), *Journey* (wordless and emotional), *Monument Valley* (short, crafted, finishable chapters), *Townscaper* (the drafting-table mode), *Choose Your Own Adventure* books and Borges's "The Library of Babel" (branching); Lu and Steinhardt, *Science* 2007, and Penrose tilings (the quasicrystal room).

### Next version: the kaleidoscope (pl-kss.3)
Decided 29 Nov 2026, after the first play: the player expected to handle the glass, and picking from a list could be brute-forced. The kaleidoscope lies in the hammam, so the hall's puzzle sends you down the stair first. It's carried (instruments are allowed; keys never are). It works whenever sunlight is on the broken window's shards (mornings, for the east glass); the inscription stays the precise moment to find. Using it is a round, mirrored view through the eyepiece of the sunlit shards.

Built 29 Nov 2026 (the default in `?space=first-playable`; `&buttons` keeps the first version). Take it from the rim of the hammam's pool (E), carry it to the hall, and look through it (K) at the broken window. Scrolling turns the mirrors (6- to 12-fold) and dragging turns the angle. The window comes back only when both are right and the sun is on the glass; in the afternoon the view is dark ("There is no sun on this window now").

**Notes from building it** (not yet played fresh):
- **It looks like a kaleidoscope and feels like one.** The mirrored view of the sunlit glass is the most beautiful thing in the playable so far, and the trip to the hammam and back gives the hall's puzzle a shape.
- **Every setting looks good,** so the view itself doesn't say "wrong". The tell is a shard: only where the kaleidoscope points at one does a near miss break the mirrored image. Next tweak: say so in the space, or darken the view away from the shards so players aim at them.
- **It can still be brute-forced** (4 symmetries × a drag through the angles), though it's slower and more embodied than a list. Whether that matters is for the play-test.
- **Knowing the time matters twice now**: mornings to mend the glass, the half-hour after 7:30 at the solstice to find the panel.

**First play-test** (the project's author, 29 Nov 2026):
- On the first version, the player expected to drag the pieces of glass, and asked for the answer rather than reading the shards against a list.
- On the kaleidoscope version, the player solved the window and liked the direction: carrying an instrument from the hammam and using it with the sun.
- They needed help with the controls and with finding the kaleidoscope (where it lies, the E and K keys), so "the world itself and one hint line" isn't met yet: the space has to show where the kaleidoscope is and how to use it.
- They didn't look for the inscription hour until told what the second part was, then set the time from the answer. The puzzle registered as solved, but they couldn't see what had been revealed: the cartouche (1.1 × 0.9 m, just right of the niche as you face it) is small from across the 13 m hall and sits among the other windows' coloured patches. The reveal needs to be bigger, brighter or marked (a lingering glow, a sound), and the space needs to draw the eye to that wall.
- An aside for directions: in this world's axes, facing west puts south on your right (my own directions had it on the left).

**After the play-test** (pl-kss.4, built 29 Nov 2026; not yet played fresh):
- The kaleidoscope glints slowly, so it shows across the dark hammam.
- Look at the broken window a few seconds empty-handed and the space says where to go: "The shards are too few to read by eye. Something to see their pattern with was carried down to the baths."
- The key that applies appears by the centre of the view, at the moment it applies: E by the kaleidoscope; K facing the broken window (or "No sun on this window now").
- The eyepiece only completes the pattern while it points at a shard; on dark glass it says "Only dark glass here. Aim at a shard."
- Once whole, the window says its light "is looking for something in the hall". When the light finds the panel, a soft bell sounds and the panel keeps a glow of its own after the beam has moved on, so it can be seen from across the hall.

**The empty window** (pl-kss.5, the player's change, 29 Nov 2026): the broken arch now stands empty, with the court seen through it and plain sunlight coming in among the coloured beams, and its six shards lie on the floor at its foot. The kaleidoscope is aimed at a shard there, and works while the sun through the empty arch falls on it: from about 8:00 on the winter solstice, earlier the rest of the year. That puts the two times in a natural order on the solstice: mend the window from 8:00, then go back half an hour to find the panel. Restored, the glass is back in the arch and the floor is clear.

**Moved by the shadows** (pl-blr, 29 Nov 2026): once the buildings round the court cast their shadows, the southernmost window got no winter-morning sun at all. The broken window is now the second south of the open door, the panel is just north of the niche, and the playable opens on 1 February at 9:30. The shards are sunlit about 7:50-8:50 and again after 10:25, with the dome chamber's shadow passing over them between, so at the start they're dark and the player needs the clock for the repair too; the panel is lit about 7:20-8:00. The real light picked the puzzle's date. (Since 10 Dec 2026 it opens at 9:45: the dome chamber moved back 60 cm, and its shadow now covers the shards from 9:34 to 10:26, pl-g4d.)

**The way opens** (pl-kss.2, 29 Nov 2026; not yet played fresh): solving used to show only a message, with every door already open. Now the **dome chamber's door off the court starts shut** (a plank door with iron bands in the arch, no way through, no light or view), and when the restored window's light finds the panel, the message says "Across the court, a door swings open" and it does: the leaf goes, the court's light comes through, and you can walk in under the ring of stained glass. It's the dome chamber, not the hall's own door as first planned, because the kaleidoscope lies in the hammam through the court: shutting the hall would trap the player away from it (the owner's choice). The view buttons skip the dome chamber, so they can't carry you past the door. As the builder: the door reads as a door against the court's blind arches only once it has planks; the reward lands better with a place to walk into than with a message; but nothing in the hall tells you a door elsewhere is waiting, so a fresh player may not notice it opened. Worth watching in the play-test (pl-kss.4), and perhaps a line from the space when you first pass the shut door.

## Open questions
- Can the astrolabe set any time and date, or only those you've learned or observed?
- ~~Is the branching tree the whole world or a separate Book in the hub?~~ A Book in the hub (decided 29 Nov). How its endings open doors in the real world is open.
- How much must players read or hear Persian, and how is that made welcoming to people with no background? (Partly answered by the audience decision: layering, with hints in the notebook.)
- How hard should the geometry be: recognise and choose, or actually construct? The contact angle is continuous, so "solved" needs a tolerance (the right tiling and an angle within a few degrees) or a choice among a few shown options.
- Accessibility: colour-blind players and light puzzles; deaf players and sound puzzles (always give a visual counterpart).
- Cultural review of inscriptions, poems and music before the game is actively promoted (see Risks in the plan).
