# Bounded orchestration, recovery and safe execution

From the JusticeFlow build: 24-42 minute agent tasks, quota stops that lost context, owner decisions scattered across chats, wall-clock "time" that counted pauses, and recurring unsafe shell patterns.

## Contents

- [Work orders](#work-orders)
- [Centralised build, deploy and regression](#centralised-build-deploy-and-regression)
- [Recovery and continuation](#recovery-and-continuation)
- [Decision register and active time](#decision-register-and-active-time)
- [Safe execution](#safe-execution)
- [Limits](#limits)

## Work orders

One order is about 10 minutes of work, independently verifiable, with the files it owns, the few files it reads, its dependencies, checkable acceptance, a verify command, a progress file (written about every 5 minutes) and a model tier (cheap for mechanical work). `scripts/workorder.py validate` rejects an order over 15 minutes without a split plan, wildcard or escaping file ownership, more than 12 inputs, and a verify step that compiles or deploys. `workorder.py conflicts <folder>` fails when two orders own one file with no dependency between them. An order that runs over budget reports status and chooses: continue, subdivide or defer.

## Centralised build, deploy and regression

Agents write sources and unit tests. One orchestrator script compiles, deploys and runs the integrated regression, with one log per step, `pipefail`, and a recorded exit code. Agents never run compile, deploy or install steps.

## Recovery and continuation

Write a machine-readable checkpoint at every boundary (status, git state, open items, next actions, pending owner decisions) and a plain continue file. `workorder.py resume <checkpoint.json>` prints what the next session, from any model, must do. An interrupted order is resumed from its progress file, not restarted.

## Decision register and active time

Keep owner decisions in one register (`decisions` list: id, status APPROVED|REJECTED|PENDING|SUPERSEDED, statement, recorded); `workorder.py decisions` validates it and lists what is pending. Record `active_start`, `resume`, `quota_pause`, `wave_close` events in a ledger with ISO times; `workorder.py active-time` sums active spans and excludes pauses.

## Safe execution

`scripts/safe_exec.py`: `rm` removes one path only inside a named root (no wildcards, no symlink escapes, never the root, home or filesystem root); `path` checks containment; `lint` flags `rm -r` with wildcards or bare variables, environment dumps, reading `.env`, echoing secrets, credentials on a command line and pipelines that can hide failures in scripts without `pipefail`; `prereqs` reports a missing `python`, PyYAML or work directory; `hook` is a Claude Code PreToolUse hook that blocks those patterns. Installing the hook is an owner decision in settings; the skill does not edit settings.

## Limits

These are pattern checks. They cannot see commands built at run time, they are not a sandbox, and project isolation (no access to other project directories) is still enforced by instruction and by what the agent is told, not by these scripts. A run that bypasses the hook is not blocked.
