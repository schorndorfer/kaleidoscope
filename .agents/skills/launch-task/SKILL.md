---
name: launch-task
description: Use when starting work on a Beads issue or any change to this repository, when the user says "launch task", "start pl-…" or "pick up <issue>", or when other agents may be working in the repository at the same time.
---

# Launch a task

Start one task so that it can be finished and landed without touching anyone else's work.
`land-the-plane` finishes what this starts. Several agents may work here at once: each has
its own issue, its own worktree and branch, and nothing is done until it is on `origin/main`.

## 1. Take the issue

- `bd prime` if the context is missing, then `bd show <id>`. No issue yet: `bd create` one.
- `bd list --status=in_progress` shows the other agents' work. An expired lease is not
  yours to take over or release: tell the user about it.
- `bd update <id> --claim`.

## 2. Declare the files you will change

- `bd update <id> --append-notes="Files: <the files you expect to change>"`.
- Read the `Files:` notes of every other in-progress issue. If one names a file you will
  change, tell the user before you edit it, so the two can be sequenced or split. These are
  shared by most work here: `src/persian_light/persia/build.py`, `glass_hall.py`, `glass.py`;
  `web/src/main.ts`, `web/src/glassLight.ts`; `godot/world.gd`, `godot/space.gdshaderinc`;
  `docs/decisions.md`, `AGENTS.md`; `tests/baseline/assets.json` (refreshed only when
  landing).

## 3. Work in a worktree of your own

The main checkout belongs to whoever lands work; no task edits it. If you are about to edit a
checkout that already has uncommitted changes you did not make, stop: they are someone
else's work.

```bash
ROOT=$(git rev-parse --path-format=absolute --git-common-dir)/..   # the main checkout
TREE="$ROOT/../kaleidoscope-worktrees/<id>"                         # not /tmp: a reboot clears it
git -C "$ROOT" fetch origin
git -C "$ROOT" worktree add "$TREE" -b task/<id> origin/main
cd "$TREE"
uv sync && (cd web && npm ci)
cp -R "$ROOT/godot/.godot" godot/      # Godot's import cache: a first import outlasts the tests' timeouts
uv run persian-light build-assets      # the web and Godot tests read the built assets
```

Without `web/node_modules`, Chrome, Godot or the built assets, the web and Godot tests
**skip** and the suite still reads green. Before trusting a run, check its summary for skips.

If you are already in a worktree on `task/<id>` for this issue, use it. Beads works from any
worktree (it finds the main checkout's `.beads`).

## 4. Edit safely

- Read a file before you write it. A script that rewrites a file reads it whole first:
  `open(path, "w")` empties the file before anything reads it.
- Commit on your branch as you go. Work left uncommitted is invisible to the lander, to the
  next session and to anyone checking whether the issue is done.

## 5. Done means on `origin/main`

The task is done when its commits are on `origin/main`, landed with `land-the-plane` (the full
check and the studio's sealed tests passing on the branch rebased onto `origin/main`). Until
then the issue stays in progress: a pushed branch is not landed, and finished but uncommitted
work is not finished.

When an integrator is landing work (`land-the-plane`, "Who lands"), your part ends at
handing the branch over, labelled `ready-to-land`; the integrator lands it and closes the
issue.

## Quick reference

| Step | Command or check |
|---|---|
| Others' work | `bd list --status=in_progress`, their `Files:` notes |
| Claim | `bd update <id> --claim`, then `--append-notes="Files: …"` |
| Isolate | `git worktree add <ROOT>/../kaleidoscope-worktrees/<id> -b task/<id> origin/main` |
| Make it testable | `uv sync`, `npm ci` in `web`, copy `godot/.godot`, `build-assets` |
| Trust a run | no skips in the summary |
| Finish | `land-the-plane` from the worktree |

## Red flags

| You are about to… | Instead |
|---|---|
| Edit the main checkout "just this once" | Make the worktree: about two minutes |
| Close the issue because the branch is pushed | Leave it in progress; land it, or hand it to the lander |
| Commit someone else's uncommitted changes, or tidy them | Leave them; tell the user |
| Trust a green run with skipped web or Godot tests | Set up the worktree and rerun |
