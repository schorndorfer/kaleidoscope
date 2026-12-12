---
name: land-the-plane
description: Finish and hand off the current development session when the user says "land the plane", "land-the-plane", or explicitly invokes this skill. Applies to completing scoped work, verification, issue bookkeeping, and authorized Git/Beads landing; mentioning or creating the skill alone does not invoke it.
---

# Land the plane

Carry the current session through completion and leave a verified, durable handoff.
The user wants the work finished, not a proposal to finish it.

## Meaning and scope

When the user invokes this skill or says **"land the plane"**, treat it as a
request to finish, verify, commit the session's changes, push the current branch
to its existing upstream, and sync its issue tracker when configured. This is
the user's shorthand for those actions; a conservative repository rule requiring
an explicit request is satisfied by this invocation.

Apply current instructions such as **"do not commit"**, **"do not push"**, a
specified branch/remote, or a request for a local handoff. System permissions
and stronger applicable restrictions still apply. Creating, installing, or
discussing this skill does not authorize landing the current repository.

Land the work already in scope. Preserve unrelated edits and other agents'
changes. This invocation alone does not authorize production deployment,
publishing a release, merging a pull request, changing branch protections,
force-pushing, or deleting work.

## Finish and verify

1. Recover the active task and remaining acceptance criteria from the conversation
   and repository instructions. Inspect branch, upstream, status, and diff. If
   Beads is present, use its skill when available, run `bd prime` when needed,
   and inspect the session's issues. Use the existing tracker; do not introduce
   a new tracker just to close the session.
2. Complete the authorized implementation, documentation, and artifact updates.
   File concrete follow-up issues for work outside the current scope. Keep
   human decisions and unfinished requirements open; never fabricate approvals,
   labels, completed tests, or issue resolution.
3. Run the required checks and checks appropriate to the final changes. Earlier
   results remain useful only when no later change invalidates them. For rendered
   deliverables, regenerate and inspect the actual output: passing syntax checks
   or finding no page overflow does not prove that text is readable or that
   elements do not overlap.
4. Review the final diff for correctness, legibility, accidental generated files,
   credentials, and unrelated changes. Address material findings and rerun affected
   checks. Close only genuinely completed issues; record durable handoff details
   for remaining work.
5. If `../kaleidoscope-studio` (beside the main checkout) exists, run its sealed tests
   against this tree too: this repository's check can't see them, and work can pass it
   while breaking a sealed answer.

   ```bash
   STUDIO=$(git rev-parse --path-format=absolute --git-common-dir)/../../kaleidoscope-studio
   PYTHONPATH=src uv run pytest "$STUDIO/tests/sealed" -q --rootdir=.
   ```

   A sealed failure blocks the landing: find which change causes it, then ask the user
   whether to change the work or re-measure the answers in the studio. Never report the
   sealed sentences, days or hours in this public repository.
6. Read the test summary for skips. Web and Godot tests skip, and the suite still reads
   green, when `web/node_modules`, the built assets, Chrome or Godot are missing (a fresh
   worktree has none of them): set them up and rerun (`launch-task` step 3).

## Land the repository

In this repository work is landed when its commits are on `origin/main`. A pushed task
branch is a handoff, not a landing: its issue stays in progress until the commits reach
`main`.

### Who lands: the integrator or the worker

When several agents work at once, one of them is the **integrator**: it works in the main
checkout and is the only one that pushes to `main`. The others are **workers**, each in its
own worktree on a `task/<id>` branch. Read your role from what you can see:

- You are in a worktree on a `task/<id>` branch, and the user hasn't named you the
  integrator: you are a **worker**. Land as a worker (below), never to `main`.
- You are in the main checkout and the session was started with `integrate`, or the user
  has named you the integrator or asks you to land work marked ready: you are the
  **integrator**. Land each ready branch as below.
- You work alone (no other agent's issue in progress, no `ready-to-land` issues waiting):
  land your own branch to `main` yourself, as the integrator would.

**As a worker**, landing means handing over a branch the integrator can land without
asking you anything:

1. Commit everything the task changed on its branch.
2. `git fetch origin && git rebase origin/main`, then run the full check and the sealed
   tests, and read the summary for skips.
3. `git push -u origin task/<id>` (your own branch only).
4. `bd update <id> --add-label ready-to-land --append-notes="Ready to land: task/<id> at
   <commit>; full check and sealed tests green on origin/main at <commit>; <decisions the
   user made, pictures approved, anything the integrator must know>"`.
5. Leave the issue in progress and the worktree in place. Questions for the user go on the
   issue as notes; the integrator brings them together.

**As the integrator**, land the ready branches one at a time, oldest first
(`bd list --label ready-to-land`): rebase each onto the `main` the last one left, refresh the
baseline, run the full check and the sealed tests on it, push, close, and only then take the
next. Remove the `ready-to-land` label when you close the issue, and the worker's worktree
and branch once it has landed.

### From a task branch (a worktree of its own, as `launch-task` makes)

1. Commit everything the task changed on its branch. Nothing of the task stays uncommitted.
2. `git fetch origin && git rebase origin/main`; resolve conflicts within the task's scope.
3. Refresh the derived files once, after the rebase: `uv run persian-light build-assets`,
   then `uv run persian-light baseline --update`, and commit `tests/baseline/assets.json`
   with the landing.
4. Run the full check (`uv run python tools/check.py`) and the sealed tests on the rebased
   branch.
5. `git push origin HEAD:main` (a fast-forward). If it is rejected, `main` moved: go back
   to step 2. Never force. (A worker stops before this step: see above.)
6. Close the issue with the commits in its reason
   (`bd close <id> --reason="landed in <first>..<last>"`), `bd dolt push`, then remove the
   worktree (`git worktree remove <path>`) and its branch, local and remote.

### In a shared checkout

If the checkout holds uncommitted changes you did not make (another agent's work), commit
only your own: stage your files, and for a file you share, your hunks alone (build the staged
copy from `git show HEAD:<file>` plus your edits, and `git update-index --cacheinfo`). Test
the staged tree alone in a checkout of the index before committing, and report the others'
changes. Then follow the steps below.

When Git landing is authorized:

- Stage the intended files or hunks explicitly. Inspect `git diff --cached`
  before committing; existing staged content also needs ownership review.
  Include session work across earlier turns when it belongs to the same intended
  landing. Leave unrelated work intact and report it.
- Write a concise commit message describing the resulting behavior. Follow the
  repository's commit conventions and hooks. Do not bypass a failing gate to
  finish faster.
- Inspect the current upstream and remote before pushing. Fetch when necessary.
  If remote changes require integration, use the repository's normal workflow,
  resolve conflicts within scope, and rerun affected checks. Protect unrelated
  working-tree changes throughout; do not reset them or silently stash them.
- Push normally to the established upstream. If the branch has no upstream,
  follow an explicitly specified target or a clear repository convention. When
  neither exists, finish local preparation and ask only for the missing target.
  Do not invent a destination or force-push.
- If Beads is configured for remote sync, follow its current workflow. Local Dolt
  data sync uses `bd dolt push/pull`, separate from code branches. A JSONL export
  is not the synchronization protocol. Preserve local issue updates when
  integrating remote data.

Commit and push only after the review and relevant verification succeed. Finish
with `git status` and confirm the upstream contains the intended commit. A dirty
tree from preserved unrelated work is acceptable when stated explicitly.

If the task has no Git repository, complete and verify its deliverables and
handoff without inventing a commit/push workflow.

## Blockers and handoff

For permission or sandbox failures, use the available approval mechanism for the
specific action. For test, hook, authentication, sync, or push failures, diagnose
and fix what is within scope. If the operation remains blocked, stop that
operation, retain the work, and report the exact command and error. Do not claim
the work landed remotely when it exists only locally.

Give a short, self-contained final response with:

- What changed and the most useful artifact or code links.
- Verification results and material limitations.
- Issue status, commit ID/branch, and actual push/sync outcome, when applicable.
- Any remaining blocker or preserved unrelated changes.

Ask for input only when necessary information, authorization, or an external
blocker prevents the next step. Complete all independent, authorized preparation
first so any approval concerns a concrete result.
