# Making worlds without the owner in the room

*Draft, 8 Dec 2026. How a new world goes from a vague idea to a finished world built to [`standard.md`](standard.md), mostly without the owner supervising, in a way that leaves room for surprise. Persia was built the other way: owner present, deciding as it went. This is the process for every world after it.*

## What it's for
The owner wants to **discover** new worlds, not specify them. A seed can be a few vague lines ("the Emerald City, from the book"); he'll know what he likes when he sees it, and part of the point is being surprised. So the process has two jobs that pull against each other:

- **Hold the quality.** Everything Persia established (light that performs, generated geometry, sound from the architecture, sources, budgets) holds for every world. That's [`standard.md`](standard.md), and the agents are held to it without the owner checking.
- **Protect the surprise.** The owner sees as little as possible before he walks the world, and what he does see is chosen so it opens possibilities rather than settling them.

The trick is to separate the two: **the standard fixes how good a world is, never what it is.** Content is the agents' to invent; quality is checked by machines and by a critic; the owner spends his attention only where taste is the only judge.

## The shape: open, choose, build, walk, learn

```
 seed ─► excavate ─► diverge ─► [owner chooses by looking] ─► sketch ─► [owner looks once]
                                                                          │
 taste.md ◄── reflect ◄── [owner walks it cold] ◄── build to the standard ◄┘
    └────────────────────────────── read by every later excavation ───────┘
```

Two short looks before the world exists and one long walk after. Everything else runs without him.

### 0. Seed (owner, minutes)
A brief from [`brief-template.md`](brief-template.md). Only the seed itself is required; it can be one line. Optional: things he wants, things he doesn't, which sources are allowed, and the **surprise dial** (how much the agents hold back from him; default *high*).

### 1. Excavate (agents, no owner)
Read the primary sources properly, the way the Persian work read Lu and Steinhardt or Nasir al-Mulk's descriptions, and look for what is **surprising in the source itself**. Most of a world's best ideas are already in its source and forgotten (Persia: the girih are nearly quasicrystalline; the Darb-i Imam's subdivision is in a 1453 wall). Outputs, all sealed from the owner:

- **A source digest**, with every claim marked Sourced, General or Ours, as in `references.md`, and a rights note for each source. **Every source is vetted** before it's used: which edition, translation or printing; which state of a building (before or after a restoration, with or without later additions); whether an image shows the thing itself or a later reconstruction of it. A rejected source is logged with the reason, so it isn't picked up again.
- **At least eight candidate generative ideas.** A generative idea is a rule that can make a world, the way Hankin's polygons-in-contact make glass, tile and lamp shades. One must be **the obvious interpretation, labelled as such** (for the Emerald City: "make everything green"). It may be chosen, but only on purpose.
- **The world's light**: where on Earth (or what invented sky) its sun moves through, and which hours and seasons could make each kind of space perform.
- **Its sound**: what its rooms are made of, and whether it has a musical grammar (scales, instruments, meter) with sources.

### 2. Diverge (agents)
From the candidates, build **three proposals**, deliberately spread out:

- **Faithful**: the source taken seriously and made real.
- **Oblique**: one forgotten detail of the source made into the whole world's rule.
- **Strange**: the seed crossed with a **lens** drawn at random.

**Lenses** are the generative part of the creative process itself: a deck of prompts, each a different way into a world. They cover:
- a phenomenon of light: caustics, polarisation, thin-film colour, camera obscura, total internal reflection, moonlight
- a mathematical structure: a symmetry group, a tiling, a fractal, a projection
- a craft: glassblowing, marquetry, enamel, weaving, bookbinding, lacquer
- a material
- a weather or a season
- a kind of sound: echo, drone, bells, water
- a scale: the world at the size of a jewel box, or of a valley

The deck lives in `docs/worlds/lenses.md`, grows over time, and the draw is seeded and logged. Like the Book's addresses, the space of ideas becomes something you can walk and return to: proposal `emerald-city/v1/lens:caustics+marquetry` can be rebuilt or varied.

Each proposal reaches the owner as **the back of a book, not the book**:
- a title
- one sentence
- **one frame**: a single grey-box space with its real light, path-traced in Cycles from the reference-view set

Everything else about it stays sealed.

### 3. Choose by looking (owner, minutes)
He picks one, combines two ("the light of this one, the place of that one"), or rejects all three, which sends the agents back to diverge with new draws and his note. Nothing is asked of him in words he'd have to work out in advance. Every reaction, including rejections, goes to `taste.md`.

### 4. Sketch (agents, then one look)
The chosen proposal is built as **one space** in grey-box with its light, sound and generative rule working, plus one hero frame and ten seconds of film. The owner sees the frame and the clip, nothing else. This is the last point where a wrong direction is cheap to fix. After it, a no costs days instead of hours.

### 5. Build to the standard (agents, days to weeks)
The world is built in milestones, as Persia was: grammar, spaces, light, sound, puzzles, the hub's lamp shade. Each milestone has:
- its own beads and branch
- every automated gate in the standard
- a **critic's pass** and a **judge's check**

**A spec ladder before code.** Each space is specified top-down before anything at a level is built, and each level is checked before the next is started, so that fine detail is never built on a wrong massing:

| Level | Says | Checked by |
|---|---|---|
| S0 Site | Where the space sits in the world, its orientation, its neighbours, its latitude and sky | Light test: the hours it can perform |
| S1 Massing | Volumes, heights, roofs, openings at the scale of the building | Light test again; the walk's compression and release |
| S2 Spaces | Rooms, floors, levels, thresholds, the walkable area, sound sources | Layout tests; walkable views; acoustics |
| S3 Surfaces | Wall systems: rhythm of bays, openings, the generative rule's large scale | Critic, on grey-box frames |
| S4 Elements | Families of parts: windows, arches, columns, screens, carpets, fittings | Generator invariant tests |
| S5 Shapes | Single forms and their materials at the hand's breadth | Critic, on close frames |

The spec is a file in the world's working folder, written before the grammar and revised as levels are checked.

**The critic and the judge** are two separate agents, and neither has seen the work being made.
- **The critic** scores the hero frames against the rubric in `standard.md` and against Persia's best frames, and returns a list of defects, each with the frame that shows it. The keeper files them as beads.
- **The builder** repairs each defect as its own change: a new or adjusted generator function, not an edit buried in another.
- **The judge** starts fresh each round, with no memory of earlier rounds. It sees only the defect's description, the old frame and the new one, and decides whether the defect is gone. It doesn't take the builder's word, and it checks that the repair didn't just hide the defect, for example by moving the camera or darkening the frame.

The builder never grades itself.

**Skills move into the core.** At the end of each milestone, the keeper reads what was built for repeated structure (the same arch family, vault or light primitive written twice), and proposes merging it into a parameterised function in `core/`. A merge is accepted only if it **rebuilds the originals**: every place that used the old code, rebuilt with the new, matches its old output (geometry within tolerance, textures pixel for pixel, light tests unchanged). Over many worlds, `core/` becomes a growing vocabulary, and each world costs less to make than the one before.

The owner hears nothing during the build except a spoiler-free line at each milestone ("Milestone 3 of 6: the light is in; all gates green"). The exceptions are decisions that are his:
- **rights**: a source whose licence is unclear
- **cultural care**: anything an expert should see before it's shown
- **anything irreversible**
- **a quality failure** the agents can't fix in three tries

### 6. Walk it cold (owner, hours)
He enters through the hub's lamp, as a player would, with the design notes sealed. Two files are written during the build and kept for after:
- **The ledger**: every secret, rare detail, rule and intended moment, with where and when to find it. He opens it after he has walked.
- **The field notebook**: his reactions as he goes, spoken or typed, timestamped. That's the raw material for the next step.

### 7. Reflect (owner and agents)
He reads the ledger. What he found, what he missed, what delighted him and what fell flat becomes:
- **revision beads** for this world
- **lines in `taste.md`**, the record of his judgement that every later excavation reads

Over many worlds, `taste.md` is how the process learns what "I'll know it when I see it" means, without him having to say it in advance.

## Rules that protect the surprise
- **Spoiler discipline.** Agents' messages to the owner describe progress, not content, unless he asks. Checkpoint material is chosen to show possibility (one frame, one sentence), not detail.
- **The obvious is named, not banned.** Every excavation lists the obvious interpretation; it can win, but never by default.
- **One deliberate break per world.** Each world breaks one *default* in the standard, on purpose and for a reason, recorded in the ledger. Never an *invariant*.
- **Ideas the owner has already heard don't count as surprises.** If a candidate was discussed in conversation, the brief lists it as *already seen*; it can still be used, but not as the world's reveal.
- **Seeded, logged and reproducible.** Lens draws, proposal seeds and generator seeds are recorded, so any version of any world can be rebuilt and compared.

## Roles
Each is an agent session with its own instructions; one person, or one agent at a time, can play several, except the critic and the judge, who never play another role on the same world.

| Role | Does | Sees |
|---|---|---|
| Researcher | Excavation: sources, digest, rights, candidates | Everything |
| Architect | Proposals, the world's grammar in `src/persian_light/<world>/` | Everything |
| Builder | Spaces, light, sound, puzzles, renderers | Everything |
| Critic | Scores frames and films against the rubric; lists defects | Only the outputs, the standard and Persia's exemplars |
| Judge | Checks each repair, fresh every round | Only the defect, the old frame and the new |
| Keeper | Ledger, `taste.md`, the owner's checkpoint messages; files the critic's defects as beads; proposes skills for `core/` | Everything; speaks to the owner |

The critic and the judge are separate Claude Code processes (`tools/review.py`; their instructions are beside the `/world` skill), not subagents of the builder's session, which are given the repository's instructions and recent commits. "Sees only" is meant literally: each run gets a folder of its own, outside the repository, holding nothing but its instructions and its frames, under neutral names. Read-only tools aren't enough, because they can still read the builder's notes.

## Running it
- The `/world` skill (`.agents/skills/world/`) runs one stage of this process, then stops at its checkpoint. It works only in the studio repository (below). A new world starts in a fresh session, one that hasn't discussed it with the owner.
- Briefs live in `docs/worlds/briefs/<world>.md`; each world's working files in `docs/worlds/<world>/`. Sealed files go in `docs/worlds/<world>/sealed/`, in the studio repository only (below), which the owner agrees not to open until after the walk. For him it's a promise, not a lock; for players, the private repository is the lock.
- Work is tracked in beads, one epic per world. Titles and descriptions are spoiler-free, because the owner reads `bd ready`: the detail goes in the sealed files, and the issue points there. Each milestone is a branch off the world's own branch, merged into it after its gates and critic pass. The owner merges, or delegates merging explicitly.
- Long runs happen in Claude Code sessions, started by hand or on a schedule. The keeper's checkpoint messages reach the owner wherever he reads them (Slack or email).

## Two repositories
One repository for the engine and every finished world, not one per world: `core/`, the worlds and the renderers still change together, a merge into `core/` must rebuild every world (G15), and the hub and viewers load all the worlds from one manifest. A second, private one is where unfinished worlds are made.

| | `kaleidoscope` (public) | `kaleidoscope-studio` (private) |
|---|---|---|
| Holds | `core/`, the renderers, the hub, Persia, every finished world | A full copy of the public repository, plus unfinished worlds, their sealed files and the beads data |
| Work done there | The engine and Persia | Each new world, on its branch `world/<world>` |

- **Engine changes land in public first**, described generically, with nothing about the world that needed them. The studio takes them in often: `git fetch public`, then merge `public/main` into its `main` and into each world's branch.
- **A new world stays in the studio until the owner has walked it.** Its code, tests, commit messages and branch names give it away as much as its ledger does.
- **Releasing a world is one fresh commit, never a merge.** A merge would carry the branch's whole history, sealed files included. From the public checkout, with the world's branch up to date with public `main`:

  ```sh
  git fetch ../kaleidoscope-studio world/<world>
  git merge --squash FETCH_HEAD
  git rm -rf --ignore-unmatch 'docs/worlds/*/sealed/**'
  git diff --cached --name-only | grep sealed    # must print nothing
  ```

  Then read the staged diff for spoilers, run the gates and commit. The sealed files stay in the studio for good: the owner has walked the world, but players haven't.
- **The studio checkout can't push to public.** Set it up beside the public one:

  ```sh
  git clone -o public https://github.com/schorndorfer/kaleidoscope.git kaleidoscope-studio
  cd kaleidoscope-studio
  git remote set-url --push public DISABLED-release-from-the-public-checkout
  git remote add origin https://github.com/schorndorfer/kaleidoscope-studio.git
  git config remote.pushDefault origin
  printf '../kaleidoscope/.beads' > .beads/redirect    # one beads database for both
  ```

  In the public checkout, add `docs/worlds/*/sealed/` to `.git/info/exclude`. It isn't in `.gitignore`, because the studio shares that file and does commit them.

Revisit this if other people start building worlds, or once `core/` is steady enough to publish as a versioned package.

## Before trusting it with a world: a dry run
The plan's scope rule (no second world before Persia passed Phase 1) is met, but Persia is far from finished, and a whole world built by an untested process would be expensive to throw away. The first test is therefore **a single room**, not a world. Take the Emerald City brief through stages 1–4 only, the first two alongside the engine's reorganisation (pl-8xw) and the sketch after it:
- excavate
- three proposals, three frames
- the owner picks one
- one sketched space, with one round of the critic and the judge

Then compare it with what the owner would have made himself. The gaps show where `standard.md` is missing a rule, and that's the real output of the dry run.

## Related work
- **Li, Esteves, Wang, Hołyński, Snavely, Wu and Makadia, "Building New York City with Agents"** (Stanford, Google Research, Google DeepMind; arXiv 2612.07444, Dec 2026; [project page](https://kyleleey.github.io/city_agent_web/)). Coding agents write executable Python programs for real buildings against a layered building SDK, from map footprints, aerial and street images, photos and facts. They export articulated assets (named parts, doors and sashes on joints), then scale to a district by evolving reusable skills from strong runs for a cheaper base agent. Four things here come from it: the spec ladder (their L0–L5, from site to shape functions), the split between a critic and a stateless judge that re-checks each repair, repairs as separate modular functions, and skills promoted into the core only if they rebuild the originals. Also the vetting of evidence before use. Read from the project page only, which shows no numbers; check against the paper before relying on its results.
- **Where it differs.** Their critic has ground truth: photographs of the building being rebuilt. Ours mostly doesn't, because a world's target is taste and surprise, not fidelity. So the rubric, Persia's exemplar frames, `taste.md` and the owner's two looks carry what their photos carry. Where a world does have a real precedent (as the Glass Hall has Nasir al-Mulk), the critic may compare renders with reference photos too. Those photos are for study, never shipped. Their work has no counterpart to divergence and lenses: it reconstructs, where this process invents.

## Open questions
- How much of the standard is Persia's taste rather than the game's? The dry run will show which defaults are really invariants and which are just Persian.
- Should the lens deck be curated by the owner, grown by the agents, or both?
- Can the critic be trusted on beauty at all? Calibrate it first: have it score Persia's films, then compare its ranking with the owner's.
- How sealed is sealed? Some owners would rather see more and be surprised less. The surprise dial is per world; see whether one setting suits every world.
