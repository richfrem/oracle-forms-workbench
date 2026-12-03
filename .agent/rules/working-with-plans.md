---
trigger: always_on
description: How agents choose work and keep docs/plans current (kanban lanes, roadmap, work status, vision); every finished or dropped item moves lane in the same change, and every app or form run ends with a retrospective.
---

# Working with plans (`docs/plans/`)

## The Law

Plans move with the work, in the same change, every time:

- **Start work** on a plan: `git mv` it to `in-progress/`.
- **Finish** a task: mark it done with evidence; a finished plan moves to `done/` (`git mv`).
- **Drop** work: move it to `cancelled/` with the date and reason.
- **The owner flags more work:** write it down as a new plan in `backlog/` (or a task in an existing plan)
  and place it in the roadmap. Do not start it unless the owner asks; finish the current item first. Not
  everything is done at once.

## What we are working towards

Agent skills (the `oracle-forms` plugin) that let a developer and an agent build, test, document and modernize
**Oracle Forms 14c** apps with Oracle's own toolchain, owner in the loop: rules first and signed off, enforced
in the database by rule ID, proven by database tests, form tests, a security review and the owner's UAT
([vision](../../docs/vision.md)). The example apps (`examples/fel`, `examples/csc`) are the proof and feed
their lessons back into the skills; plan 21 makes the process standard, interactive and repeatable. The native
Rust workbench is closed: do not plan or start Rust work.

## Where to look

| File | Use it for |
|---|---|
| `docs/plans/ROADMAP.md` | What comes next, in order. Take the top open item unless the owner says otherwise |
| `docs/plans/README.md` | The board: every plan and its lane |
| `docs/plans/WORK-STATUS-AND-NEXT.md` | Where the last session stopped; facts to remember (launch commands, paths) |
| `docs/plans/in-progress/`, `backlog/` | The plans, with open items and status |
| `docs/plans/done/`, `cancelled/` | History only; do not reopen without the owner |
| `docs/vision.md` | Direction; change only with the owner |

## Keeping plans current (part of the work, not a cleanup task)

1. **Start of a session:** read the roadmap, then the work status, then the plan of the item you take.
2. **While working:** update the plan's status table as items land; mark anything not run as not verified.
3. **When an item or plan finishes, in the same change:** mark it done with its evidence (PR, test result,
   file); when a whole plan is done, `git mv` it to `done/`; when most is done, write a `done/` summary and
   keep the plan in `in-progress/`. Update the board and the roadmap.
4. **When work is dropped:** `git mv` the plan to `cancelled/` with a status line (date, reason) and list it in
   `cancelled/README.md`.
5. **New work:** `docs/plans/backlog/NN-TITLE.md` with the next number (22, 23, ...), a status line, the
   owner's request and date, tasks and acceptance; add it to the board and place it in the roadmap.
6. **Starting a backlog plan:** `git mv` it to `in-progress/` and update the board.
7. **End of every app or form run** (new, changed, reverse-engineered): the retrospective (plan 21,
   continuous improvement loop): lessons in the app's `LESSONS.md`, each routed to the skill, script,
   template, eval or graph template that should change; those changes made and audited; the run's metrics
   added. Lessons never stay only in a chat or a plan.
8. **End of a session:** rewrite `WORK-STATUS-AND-NEXT.md` (where things stand, next step); reorder the
   roadmap if priorities changed; propose vision changes to the owner instead of making them.
9. **After moving files:** every relative link must resolve; update the root `AGENTS.md`, `README.md` and
   `architecture.md` where they point into `docs/plans/`.

## Invariants & Forbidden Actions

- Never leave a finished, dropped or started plan in the wrong lane at the end of a change.
- Never start flagged work silently instead of the agreed item; never drop an owner request without a backlog entry.
- Never reopen `done/` or `cancelled/` plans, change the vision, or plan Rust work without the owner.

## Evaluation Checklist

- [ ] Each plan touched is in the lane that matches its status, and the board lists it there.
- [ ] Every new owner request is a backlog plan or task, placed in the roadmap.
- [ ] Work status rewritten at the end of the session; all relative links resolve.

## Applies to every plan

Owner sign-off on the rules before building; database and form tests; security review
(`forensic-code-auditor`); owner UAT; the retrospective; audits (`authoring-skills`, `authoring-plugins`);
commits and PRs only when the owner says so; no external project names; passwords only in `.env`. See also
[document-every-step.md](document-every-step.md).
