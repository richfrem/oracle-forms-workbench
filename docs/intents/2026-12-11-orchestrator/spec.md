# Spec: the app-builder skill and its parts

Status: **revised 2026-12-11 after an independent review** (critical-auditor: 3 critical, 11 important, 10 minor;
C1 to C3 and the scaffold command were confirmed by hand). Implements [intent.md](intent.md); feeds [plan.md](plan.md).
Earlier design: [plan 21](../../plans/in-progress/21-STANDARD-APP-BUILD-GRAPH-PROCESS.md).

## What it is

A skill, `building-oracle-forms-apps`, in `plugins/oracle-forms/.apm/skills/`, run in the main conversation
(interviews are never sub-agents). It owns the method and the order; the nine existing skills keep their how-to and
are referred to by name. Scaffolded as `scaffold.py --type skill --variant executable` (the scaffolder has no
`stateful` type, although the `authoring-skills` docs mention one; state is hand-written). Standard library only, so no
third-party dependency (otherwise `requirements.in` plus a hash-locked file, per the dependency rule).

## Parts

| Part | Path (under the skill) | Role |
|---|---|---|
| Router | `SKILL.md` (limit to be checked against `authoring-skills`) | Entry, dependency list, next-step chaining |
| Interview tree | `assets/interview-tree.json` | Source of truth: entry cases, questions, conditions, what each answer sets in `app.json`. Sorted keys, no timestamps |
| Tree diagram | `scripts/render_tree_mmd.py` | Generates the `.mmd`; a check regenerates it and requires zero diff |
| Interview state | `scripts/interview_state.py` | Next fixed questions from the tree and `app.json`; saves answers; resumable; records timestamps of the owner's replies (owner time) |
| App spec | `references/app-spec.md`, `assets/app.schema.json` | `examples/<app>/app.json`: identity, roles, entities, lifecycle, rules, screens, architecture, data, acceptance criteria |
| Ingest | `references/ingesting-requirements.md` | Documents, guides, tickets, form code into candidate rules, each "extracted, not yet confirmed" |
| Skill map | `references/skill-map.md`, `scripts/check_skill_map.py` | Stage to skill name to what it owns; checks names exist, names the external skills (`orchestrating-agent-work`, `authoring-skills`, `authoring-plugins`, `cli-agent`), and detects copied scripts by hash |
| Process | `references/process.md`, `fallback-tree.md`, `acceptance-criteria.md` | Order, rules first, the modernize path, failure and resume, handover |
| Gate | `manage_rules.py gate --stage build\|uat` (in `testing-oracle-forms-apps`) | **New.** `build`: signed off and fingerprint current, test results ignored. `uat`: database and form results present, each bound to the catalogue fingerprint, all criteria individually accepted |
| Scaffold | `scripts/new_app.py`, `assets/app-kit/` | Creates the app folder from `app.json`; kit extracted from FEL and CSC; target folder configurable |
| Preflight | `scripts/preflight.py` | Containers up (never starts them), database reachable, `.env` and accounts, Oracle Home, platform, `OFW_WORK_DIR` not under `/mnt/c`, `orchestrating-agent-work` installed, no name collision (schema, role, user, jar, `formsweb.cfg` section) |
| Run log | `scripts/run_step.py`, `<app>/run/run-log.jsonl` | **Only** the runner writes it. Each entry: step, command, exit code, sha256 of its output, git SHA, container image ID, catalogue fingerprint, app name, previous-entry hash |
| Run checklist | `assets/run-checklist.json` | Template step list and hash; each app run copies it; state and evidence point into the run log |
| Run audit | `scripts/audit_run.py` | See below |
| Graph | `assets/graphs/new-app.graph.json`, `scripts/plan_app.py` | Filled from the spec; validated with `orchestrating-agent-work`; confirmation nodes before any container action or visible host run |
| Compare | `scripts/compare_to_reference.py`, a reference manifest per app | Regenerates an app and compares test counts (read from the manifest), rules, database objects and normalized form XML and component jars |
| Uninstall check | `scripts/snapshot_diff.py` | Before and after snapshots of `all_users`, `all_roles`, `formsweb.cfg` and `forms/java`; the diff after uninstall must be empty |
| Secret scan | in `audit_run.py` | Scans `examples/<app>/`, reports and the run log for generated passwords |
| Architecture review | graph node, read-only `architect-review` sub-agent | In version 1: layering, coupling, kit reuse, drift from `app.json`; findings become fixes, backlog tasks or accepted notes |
| Security review | graph nodes (later) | After version 1, with plan 22's baseline rules; the graph reserves the slots |
| Evals | `evals/evals.json` | Trigger and non-trigger prompts |

## `audit_run.py`: what it proves and what it does not

Fails when: a step is done without a run-log entry; an entry's output hash no longer matches its file; the log chain
is broken; evidence names a different app or catalogue fingerprint than the current run; evidence is older than the
files it covers; the checklist's step list differs from the template hash (a deleted step); a gate is unmet (`gate`
fails); an unrun item is not labelled "not verified"; a secret appears in the app folder, reports or log; bulk
acceptance was used (`gate --stage uat` marks `uat --all` records as bulk and refuses them); a step ran before the
steps it requires; a step is stale because the rules changed after it ran; `checklist.json` claims a status the log does
not support. (Built in `audit_run.py` with 18 tests.)

Not built yet (so it is not assumed): a dynamic mutation check (disable a rule's enforcement SQL and require its test
to fail). Until it exists, the static checks are `manage_rules.py check` (every rule named in the SQL and tagged in a
test) and the owner's UAT.

Does not prove: that a test is a good test, or who typed a sign-off command (it checks the run type is recorded and consistent). The
owner's UAT is the final check. The log is tamper-evident, not tamper-proof: an agent with shell access could rewrite
it, so the audit is a strong check, not a security boundary.

## Interview behaviour

- The entry case picks the branch: greenfield idea; modernize or improve the UI or workflow of an existing app or
  screens; document an existing app or form (six cases: new app, new form, change an app, change a form, document an
  existing app, document an existing form).
- The tree sets the fixed questions and order. The agent adapts: follow-ups, skipped moot questions, free-text escape.
  The agent never overrides a gate.
- A few questions at a time; answers saved after each group; resumable.
- The owner states and confirms the app's own success and acceptance criteria. Ingested requirements become
  candidate rules, each "extracted, not yet confirmed" until the owner confirms it. Data questions: source (CSV,
  extract, synthetic), volume, sensitive data (use synthetic), statuses to seed.
- Ingesting an existing app or document follows `cross-project-isolation.md`: work on a copy under `OFW_WORK_DIR`, strip
  external names and identifiers, and ask the owner whether the app may live in the public repo before anything is
  written under `examples/`.

## Gates

1. Build gate: `manage_rules.py gate --stage build` passes (signed, fingerprint current). A rule edit after sign-off
   makes the fingerprint stale: every checklist step after the interview goes stale, and the build restarts from the
   first step that depends on the changed rules.
2. Database tests, then headless form tests pass; then `gate --stage uat`; then the owner's UAT, one criterion at a time.
3. Container start, stop and rebuild are never done by the skill: the preflight stops and asks. A visible host run
   needs the owner's confirmation first (a node in the graph).
4. **Requestor types.** Each run is `human` or `simulated`. A `human` run needs the person to trigger every sign-off
   and acceptance (for example with the `!` prefix, so the command comes from them). A `simulated` run (agent-run
   eval or rehearsal, with an agent-played requestor) is allowed to pass the gates, but the run type is written into
   the sign-off records, the run log, the reports and the audit summary, and `audit_run.py` refuses to call a
   simulated run an acceptance. The scripts cannot prove who typed a command; the label and the audit make a
   simulated sign-off impossible to mistake for a real one.

## Isolation and visibility

- A new app gets its own folder, schema owner (no login), uniquely prefixed roles, test accounts (passwords generated
  into a git-ignored per-app `.env`, never shown, scanned for in reports), tables, API package, grants, VPD or audit
  where the rules need them, and seed data at every status. Provisioning needs no DBA rights beyond creating objects
  for the app's own prefix.
- Isolated at schema level; the 23ai instance is shared. Shared testbed pieces (`[app]` section in `formsweb.cfg`,
  jars in `forms/java`) are backed up first, collision-checked before writing, and removed by the uninstall, which
  `snapshot_diff.py` verifies.
- Tests: database tests as each account; headless form scenarios in the container (invisible, with screenshots and the
  HTML report); an optional visible host run (FSAL takes over the screen; the owner is told first).

## Failure and resume of the build

Each node is idempotent with an explicit cleanup. The run checklist records partial failure. One injected failure
(DDL error halfway, compile error, container down) and one resume are tested. Handover: README, SETUP, owner guide,
rules report, screenshots, credentials location, the "not verified" list; the agent stops before any production deployment.

## Execution style

Proof run (owner decision): a cold-start sub-agent is the implementer and runs the skill; Claude is the
simulated requestor. The sub-agent cannot pause to ask, so it returns its questions and is resumed with the answers
(to be verified). Its tools and container access are limited to what the owner approves; it never starts or stops
containers. Everything it produces is labelled `simulated`.

Version 1 (owner decision): one agent runs the nodes in one session; the graph is the contract. Reviews are isolated
read-only sub-agents. No parallel build; revisit after a real app shows the forms are the slow part.

## Windows and WSL

Preflight refuses a work dir under `/mnt/c`; bash scripts run inside Ubuntu WSL2. Windows steps are written, and
labelled "not verified" until run.
