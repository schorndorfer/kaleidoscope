# Working with several agents

How the owner and several AI agents share this repository without tripping over each other
(pl-mqz, pl-drs). Three roles; the skills in `.agents/skills/` carry the detail.

| Role | Who | Where | Does | Never |
|---|---|---|---|---|
| **Owner** | the person | anywhere | decides what is built and what it looks like (pictures are approved by the owner), answers questions, approves pushes and studio syncs | |
| **Integrator** | one agent, started with `integrate` | the main checkout | splits work into Beads issues the workers can take without colliding, keeps the queue, brings the workers' questions to the owner together, lands finished branches on `main` one at a time | implements tasks itself while workers are running; lets two branches land unchecked together |
| **Worker** | any number, each started with `launch-task` | a worktree of its own on `task/<id>` | takes one ready issue, notes the files it will change, builds and tests it on its branch, hands it over labelled `ready-to-land` | edits the main checkout; pushes to `main`; closes its own issue |

One agent working alone is its own integrator: `launch-task` to start, `land-the-plane` to land
on `main` itself.

## Starting a session

- **Integrator:** in the main checkout, "integrate" (the `integrate` skill). Only one at a time.
- **Worker:** "launch task pl-…", or "launch task" to take the integrator's next ready issue.
- **Landing:** a worker's "land the plane" hands its branch over; the integrator's lands it.

## How they talk

Through Beads, not through each other. An issue's status, labels and notes are the shared
memory: `Files:` notes say who is changing what; a worker's question for the owner goes in its
issue's notes; `ready-to-land` marks a branch waiting for the integrator, with what it must
know. The integrator reads them, asks the owner, and writes the answers back.

## Asking the owner to approve a look

A game asset's look is approved from labelled before/after pictures
(`docs/worlds/taste.md`). The integrator sends each request to the owner's private Slack
channel (named on pl-b5p in Beads), so the owner can answer away from a session:

- One message per request, its first line the issue and the question
  (`pl-… · Is the lantern's glow right?`), the labelled picture attached, and the choices if
  there are any. The message's timestamp goes in the issue's notes.
- The owner answers in the message's thread, or in the channel: a channel message answers
  the one request still open, or the one whose issue it names; if it could answer several,
  the integrator asks in Slack which. At the start of each session the integrator reads the
  threads still open and the channel since the oldest of them, writes each verdict on its issue and in
  `docs/worlds/taste.md` (in the owner's words), tells the worker, and marks the message
  answered (a ✅ reaction).
- Nothing sealed goes to Slack: no answering window, date or hour, nothing from the
  studio's sealed files. A picture that would show one stays in a session.

## What counts as done

An issue is done when its commits are on `origin/main`, after the full check
(`uv run python tools/check.py`, with nothing skipped) and the studio's sealed tests pass on
the branch rebased onto `main`. A pushed branch is not done, nor is finished work left
uncommitted. The integrator closes the issue, naming the commits.

## Why

On 12 Dec 2026 three agents shared one checkout: issues were closed with their work
uncommitted, fix branches were pushed and never merged, an edit script emptied another agent's
file, and a change to the hall's glass broke the niche's sealed answers without any check
seeing it. Each rule above answers one of those.
