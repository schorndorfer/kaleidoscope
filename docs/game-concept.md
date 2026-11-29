# Game concept — draft

*Draft, 28 Nov 2026. This is the one-page concept for the Phase 2 exit gate. Test it in the Phase 1 spaces before committing.*

## Pitch
A first-person exploration game where you learn to read a world. Persian halls, gardens and domes are full of light, pattern, sound and verse you can't understand yet. As you understand them, you can restore the broken glass and choose the hour, and the spaces come alive and open the way on. No keys, no inventory: the only thing you collect is understanding.

## Core loop
**Explore → notice → learn → apply → the space performs → the way opens.**

1. **Explore** a space and **notice** something that doesn't make sense yet: a dark window, a sealed door, light landing on blank plaster.
2. **Learn** what you need, from the world itself: a pattern family, how the astrolabe works, a numeral system, a mode, a poetic meter.
3. **Apply** it with one of the two main verbs (below).
4. **The space performs**: coloured light falls where it should, an inscription appears, the dome rings, the pool shows a doorway.
5. **The way opens** to the next space.

## Main verbs
- **The glass.** Windows are broken or dark. Shards and surviving fragments show part of the design. You work out the rest (symmetry, contact angle, tiling), and the window comes back from the core's generators. The puzzle is the real geometry, not a stand-in for it. Restored glass changes the light, and the light is usually what solves the space.
- **The astrolabe.** You can't move the sun freely; you set the hour and day of the year with an astrolabe, a real Persian instrument you learn to use as you play. Each space has moments when it performs (a winter-dawn shaft, a noon reflection). The sun system from milestone 1.3 is the engine.

**Later verbs** (after the first two are proven): routing light into dark spaces with mirror mosaic (āyneh-kāri) and still water; acoustic puzzles (finding where the dome answers, tuning a room by opening niches, playing a phrase in the right dastgāh, completing a verse by its meter).

## Knowledge as progression
The model is *Riven* and *Outer Wilds*: places that were always there become readable once you understand them. Examples: reading abjad numerals on a sundial; recognising that a fragment belongs to a 10-fold girih field, not an 8-fold star pattern; hearing which mode a fountain's music is in. This makes the explainer layer (milestone 1.5) the game itself, not a separate mode.

## Make vs find
You **find** fragments and **make** the whole. Once you've learned enough, the **drafting table** opens as a reward mode in the spirit of *Townscaper*: design your own glass, tile or dome and see it built, with no puzzles.

## Structure and scope
- **One world is one day.** Persia's chapters run from dawn to night, one space per chapter, following the 1.4 spaces: vestibule, courtyard, muqarnas iwan, Glass Hall, dome chamber, and the hammam below ground last (night, lit only by light you've carried down).
- **Sessions:** one chapter is 30–60 minutes. First release: Persia only, about 3–5 hours.
- **No fail states.** You can't die or lose progress; you can only not yet understand.

## Story and the hub
- No dialogue or narrator. The story is told through the buildings, inscriptions and poems.
- **The hub** is where you return between chapters and worlds. It keeps a record of what you've learned (a notebook, an observatory, something of its own design), and it greets you each session with a verse chosen at random, like a Hafez fāl.
- **Carried between worlds:** knowledge only. Some of it transfers (light, geometry, time), so understanding Persia helps you begin reading the next world.

## Branching: an endless choose-your-own-adventure
Inspired by the *Choose Your Own Adventure* books, and the thrill of finding the one rare ending that needs exactly the right choices. The world is a near-infinite tree of possibilities, and its best places are found by understanding, not luck.

- **Every path is an address.** A sequence of choices (`L-R-R-L-up-R`) is hashed into a seed for the core's generators, which build the room, its glass, its tiling and its hour. The tree is effectively endless, yet every node is reproducible: you can return to a place, or tell someone how to reach it (Borges's Library of Babel, with doorways).
- **Rare endings at specific addresses.** Most nodes are generated: beautiful but ordinary. A few hand-made places sit at particular addresses deep in the tree. Twenty two-way choices deep is one in a million, so they can't be brute-forced; you have to know the way.
- **The way is learnable.** Paths can be read from the culture:
  - *Meter:* Persian verse is quantitative, a pattern of long and short syllables. If each choice is long or short, walking a line of Hafez's meter is a path, and reciting the verse with your feet leads somewhere unique.
  - *Symmetry:* a path that traces an 8-fold star (turn, turn, return) leads where a random walk never would.
  - *Time:* the same doorway leads elsewhere at dawn than at noon, so the astrolabe is part of the address.
  - *Clues:* the generated rooms hint at the special ones (light falling toward one door, a broken verse on a wall).
- **Loops and convergence.** Some doors lead back and some regions funnel into the same courtyard, as in the books' loops, so the tree has a geography you can learn and map instead of pure noise.
- **Structure procedural, special places hand-made.** No machine-written prose or "Persian poetry" at the nodes: it drifts, repeats and raises the cultural-care issues in the plan. Real verses, quoted, are the better clues.
- **Where it lives:** either the shape of the whole Persia world (each doorway a branch, spaces generated by the core) or a separate *Book* opened in the hub. Decide after the prototype.
- **Prototype first, in text:** a small Python program with a deterministic tree from path hashes, generated room descriptions, and two or three hidden endings (one at a Hafez meter's address, one at a symmetry path). Playable in an evening; it tests whether hunting rare endings feels the way the books did.

## First playable (milestone 2.2, grey-box; a rough web version first)
The Glass Hall: one glass panel in the east-facing orosi doors is broken, and its shards show an 8-fold design. Restore it, then use the astrolabe to find the winter-dawn hour when its light reaches the far side of the hall and reveals an inscription that opens the way on. If that is satisfying in grey-box, the concept holds.

## References
*Riven* and *Outer Wilds* (knowledge-gated progression), *The Witness* (the environment teaches), *Journey* (wordless and emotional), *Monument Valley* (short, crafted, finishable chapters), *Townscaper* (the drafting-table mode), *Choose Your Own Adventure* books and Borges's "The Library of Babel" (branching).

## Open questions
- Can the astrolabe set any time, or only times you've learned or observed?
- Is the branching tree the whole world or a separate Book in the hub? How do branching and hand-built spaces coexist?
- How much must players read or hear Persian, and how is that made welcoming to people with no background?
- How hard should the geometry be: recognise and choose, or actually construct?
- Accessibility: colour-blind players and light puzzles; deaf players and sound puzzles (always give a visual counterpart).
- Cultural review of inscriptions, poems and music before anything public (see Risks in the plan).
