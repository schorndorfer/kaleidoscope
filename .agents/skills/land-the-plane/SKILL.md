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

## Land the repository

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
