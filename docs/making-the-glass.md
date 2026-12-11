# Making the glass: a design note

*Draft, 10 Dec 2026, for the owner to react to. Nothing here is built yet. It changes the game concept's main verb (`game-concept.md`, "Main verbs"), so that section should be rewritten once this is agreed.*

## The turn

The owner, 10 Dec 2026: "I'm having second thoughts about the idea of explicitly 'solving puzzles', like with the kaleidoscope. I'm thinking that I want the ability to manipulate the world, like using the drafting table to design new stained glass patterns. Perhaps some of these patterns will produce particularly beautiful patterns of light that will reveal something interesting." And: "each space will have some way to manipulate patterns, that each of the results of these will be some 'word' or 'sentence', the word will generate some aesthetic result. The possibilities are endless, by design." Asked whether the place should keep what you make, and whether discoveries should lead somewhere: yes to both. "I want the place to become something you partially create, and I want to unlock deeper worlds, or at least other worlds with a beautiful discovery."

The model is *Engare* (Mahdi Bahrami): you draw curves by the motion of a point on moving shapes, which is how such patterns are really made. Its puzzles set a shape to match, then a free mode lets you make anything.

## Principles

1. **The tool belongs to the place.** You work with what made the building: compass, straightedge and the glazier's choices, at the drafting table. The kaleidoscope was a device brought in to hold a puzzle, which is why it felt contrived.
2. **Endless, but of the place.** Each space has a small vocabulary and a grammar. Every sentence it allows is recognisably of that place. A few words and a grammar are more than anyone will exhaust.
3. **Never wrong.** There's no failure state. Every sentence makes something worth seeing; some make something more.
4. **Discoveries are found, not set.** Most sentences are simply beautiful. A few *resonate*: the place answers them. The player is never told to find one, and never needs to.
5. **The place answers physically, not by password.** A resonance is something the light (or sound) really does, computed as everything else is: the sun through the glass you made, on a date, at an hour, falling somewhere. It's never a match against a stored answer string. The whole engine is built on true light, so a resonance can't be faked and can't be guessed from the code's word list.
6. **What you make stays.** Your windows stay in the building between visits, and over time the place becomes partly yours.
7. **Discoveries open the way.** A resonance can open a deeper part of a world, or another world, through the hub's lamp.

## The vocabulary: the Glass Hall's windows

What the drafting table already offers (`docs/decisions.md`, pl-aul.1 and pl-aul.3) is most of a first vocabulary:

| Part of the sentence | Choices today | Notes |
|---|---|---|
| **Ground** (the tiling the stars are drawn on) | six Archimedean tilings, girih, Penrose rhombs | Sets the symmetry: 4-, 6-, 8-, 12-fold, girih's 10, Penrose's never-repeating 5/10. |
| **Angle** (Hankin's contact angle) | 1–89°, in half degrees | Turns stars into rosettes; the strongest single choice. |
| **Palette** | the core's palettes | The colours the light carries. |
| **Window** | the east windows, all together | Today one sentence fills every east window. |

To make it a language, I'd add:
- **Which window**, so each arch can hold its own sentence and the hall becomes a composition (east and west answer different hours).
- **A colour for each part of the design** (star, rosette, ground) from the palette, not only a whole palette, so colour placement becomes something you decide.
- Later, perhaps: **scale**, and **a centre** (where the pattern's middle sits in the arch), both of which move where the light lands.

**A sentence** is then written as a short string, for example `east-3:4.8.8:62.5:Isfahan` (the form the renderers keep, pl-0z9.3; colours for each part would join it). Strings make designs easy to save, share between friends, list in the hub's record, and compare. But principle 5 holds: a string describes a window, it doesn't unlock anything. The light does.

## What a resonance can be

These are kinds, not the actual list. Each would be checked by the core with the same light test the viewer uses, as `tests/test_first_playable.py` proves the first playable can be solved.

- **The light completes a figure.** On a date and hour, the coloured light from several windows you made lands together and forms a whole pattern on a wall or the floor: a rosette, a star, a figure that only exists in the light.
- **The light finds something.** The coloured light (not plain sun) lands on something otherwise unseen: an inscription, a panel, a carving that shows only in that colour.
- **The light meets the carpet.** The projected pattern lines up with the carpet's or the floor's own pattern, so the two become one design for a few minutes.
- **The original, rediscovered.** You arrive at the window's historical design: the building recognising its own glass.
- **Across spaces.** A sentence in one space resonates in another: the Glass Hall's glass at the right hour is what makes the dome chamber's ring answer.

**What a resonance does:**
- In the moment, the place shows that it answered: a lingering glow, a sound, the light holding a little longer. (The first play-test showed a reveal has to be seen: pl-kss.4's notes on the cartouche.)
- In the hub, it's recorded, and it may become a **shade** for the lamp (`game-concept.md`, "Story and the hub"). The game concept already has the lamp's coloured glass throw a pattern on the wall until "the wall stops being a wall and becomes the way in." Here, the resonant sentence *is* that glass: what you made in one world is how you travel to the next. That joins the two ideas the concept already had: the drafting table and the shades made from knowledge.

## The kaleidoscope

Retired as the way to mend glass. The empty window and its shards can stay as the first thing the hall teaches: a window with no glass, and a table to draw some at. The kaleidoscope could survive as a way of *seeing* (looking at light through it), not a lock, or go entirely. The quasicrystal room's point (a trusted tool failing, for a real mathematical reason) moves to the drafting table: no Archimedean tiling can make that room's ten-fold glass, so it has to be drawn another way.

## Keeping it from becoming aimless

Free play with no direction can go flat quickly. Three things hold it together:
- **Early sentences are guided by the place.** The broken window's shards show part of a design; recreating it is the first, gentle aim, like Engare's shapes to match, and teaches the moves.
- **Hints come from the world, not a list.** The light already lands near the spot that would answer; the carpet's pattern suggests a symmetry; a verse in the hub points at an hour.
- **Resonances are rare enough to matter.** A handful per space, not dozens, each one a real event.

## Where the details live

The kinds of resonance above can be public. **The actual resonances of each space are a world's secrets** and belong with its sealed files in the studio repository (`docs/worlds/process.md`), even for Persia, whose first-playable puzzle is described publicly. For players the private repository is the lock; the owner co-designs Persia's and can read them.

## First steps, when agreed

1. Rewrite `game-concept.md`'s "Main verbs" and the kaleidoscope's place in it.
2. A window at a time: let the drafting table set one arch, not all.
3. Keep what you make: the hall's windows saved between visits, in both renderers.
4. One resonance end to end, as the proof: a sentence, the light test that finds it, the moment in the hall, and its record in the hub.
5. Then the hub's lamp taking a resonant sentence as its shade.

## Open questions

- **How much you can make.** Only windows, or tiles, carpets and the dome's ring too? Each space's own medium (glass here, tile in the baths, sound under the dome) fits "each space will have some way to manipulate patterns".
- **Undoing.** Can you restore the original glass, or is the building permanently what you made? (A sketchbook in the hub holding every sentence you've set would make both possible.)
- **Sharing.** Sentences are short strings: friends could send each other windows. Wanted, or does it spoil discoveries?
- **Both renderers.** The drafting table sets the east windows in both Godot and the web (pl-aul.3, pl-s35.11); each step above has to land in both.
