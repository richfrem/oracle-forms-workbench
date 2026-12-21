# JusticeFlow sub-agents

Agent definitions that belong to this example application. Each file states role, owned paths, inputs, allowed actions and evidence required, so a fresh session (Claude Code, Gemini Antigravity or Codex) can pick one up without the earlier conversation.

## Strict isolation rule (owner, 2026-12-20)
Every agent here, and every agent it starts, may touch only: `~/Projects/oracle-forms-workbench/` (JusticeFlow is `examples/justiceflow`; other example apps are off limits, only shared skills under `plugins/oracle-forms/.apm/skills` may be used for their scripts), `~/oracle_home_14c/` and its existing Oracle test environment, the two JusticeFlow bundles in `~/Downloads` the owner provided, system tools and temp dirs. No searching or listing of other projects or `$HOME`; reject paths and symlinks that resolve outside these; ask the owner first. Never `rm -rf` an unvalidated path: use a uniquely named scratch directory under `$OFW_WORK_DIR/justiceflow/` and resolve it first.

## Build agents (used in Wave 6)
| File | Role | Owns |
|---|---|---|
| [doc-scribe.md](doc-scribe.md) | standing documentation owner | docs only |
| [sql-implementer.md](sql-implementer.md) | serialized SQL migration authority | `sql/1*.sql`, API tests |
| [forms-builder.md](forms-builder.md) | Forms XML modules | `forms/w6_*.py` |

Work orders: [../docs/work-orders/](../docs/work-orders/).

## Business persona agents (planned for Waves 7-9, owner request 2026-12-20)
Personas: police investigator, police supervisor, Crown intake, Crown Counsel, registry clerk, judicial case manager (scheduler), court clerk, records administrator. See [personas/README.md](personas/README.md). They act only through their own named database account and the public APIs (or the FSAL UI), never with privileged access; court staff record supplied judicial outcomes and never decide them. An independent verifier compares expected scenario results with database state, workflow states, policies, audit trail and reports. Deterministic fixture generators stay for regression and volume tests.

## Session-independent execution (owner request)
At every wave boundary write `checkpoints/wave-N.json` and `checkpoints/wave-N-continue.md` (see [../checkpoints/README.md](../checkpoints/README.md)).


## Safe scratch-directory convention (mandatory for every subagent)
Create a fresh scratch dir with `mktemp -d` under the authorized JusticeFlow work directory, quote all paths, never delete pre-existing scratch contents, resolve and validate any path before removal, make source edits idempotent and verify with `git diff`, use `set -o pipefail` (no `| tail` masking failures), and regression-test every wave affected by shared helpers. See docs/SKILL_BACKPORT_CANDIDATES.md SB-001.
