---
name: world
description: Use when the owner types /world <name> in kaleidoscope-studio to take a new world through its next stage (excavate, diverge, choose, sketch, build, walk, reflect), or asks for the critic or the judge to look at a world's frames.
argument-hint: <world>
disable-model-invocation: true
---

# World

Runs **one stage** of `docs/worlds/process.md` for one world, then stops. The process is the authority on what each stage does; this says only how to run it.

## 1. Check the place

```sh
python3 .agents/skills/world/studio.py <world>
```

If it exits with an error, give the owner its message and stop. Don't change remotes, switch branches or write a brief to get past it.

If this session discussed ideas for the world with the owner before its stage 1, stop and ask them to start a fresh one.

## 2. Read

- `docs/worlds/process.md`: the stage it named, "Rules that protect the surprise", "Roles" and "Running it"
- `docs/worlds/standard.md`, `docs/worlds/taste.md` and the world's brief
- from stage 2: the world's folder, `docs/worlds/<world>/`, with its `sealed/` files

For code, `docs/worlds/building.md`.

## 3. Do that stage

- Track it in beads, under the world's epic. The owner reads titles and descriptions, so nothing in them may give the world away: point to the sealed file.
- What the owner hasn't seen goes in `docs/worlds/<world>/sealed/`. Commit on the world's branch, and push only to `origin`, if they've said you may.
- If the engine lacks something, file it in general words, with nothing of the world in it. It's made in the public repository first.
- Stages 3, 6 and 7 are the owner's: prepare what the process says they see, ask, and record what they say in their own words.

## 4. The critic and the judge

Whoever built or repaired something never grades it, and nor does a subagent of their session, which is given this repository's instructions and commits. Use:

```sh
uv run python tools/review.py critic --frames <frames of one space> --exemplars <Persia's best> --out <file>
uv run python tools/review.py judge --defect "<what>, <where>" --old <frame> --new <frame> --out <file>
```

They use the owner's Claude account: ask before the first run of a session. Keep the results in `sealed/`.

- **Critic:** it scores stills, so not the rubric's line 5 (sound) or 9 (faithful to its sources): check those another way and say how. File each defect as a bead, with its frame.
- **Judge:** run it afresh for each repair. Close the bead only on `gone`. Pass it the critic's words, never the builder's account of the repair.
- If `review.py` refuses a run, run it again. Don't use a refused answer.

## 5. Stop at the checkpoint

1. Add a line to `docs/worlds/<world>/log.md`: `- <date> stage <n> done`, and nothing that gives the world away. Stage 3 is done when the owner has chosen; if they reject all three, stage 2 runs again: take its line out of the log.
2. Tell the owner only what the process and the brief's surprise dial let them see at this point.
3. Stop. The next stage waits for them to type `/world <world>` again, even if it looks ready.
