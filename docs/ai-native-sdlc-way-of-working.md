# AI-native SDLC: how we work in this repo

We follow Anthropic's [AI-native SDLC protocol](https://claude.com/resources/articles/the-ai-native-sdlc-playbook)
(fetched 2026-12-11) for new work, starting with [plan 21](plans/in-progress/21-STANDARD-APP-BUILD-GRAPH-PROCESS.md)
(the standard app-build process and orchestrator). This file records the protocol as we apply it, how it maps
onto what this repo already does, and an experience log that is updated as we go.

## Contents

- [The protocol in brief](#the-protocol-in-brief)
- [How it maps to this repo](#how-it-maps-to-this-repo)
- [Working agreement](#working-agreement)
- [Stage by stage for plan 21](#stage-by-stage-for-plan-21)
- [Gaps between the protocol and this repo](#gaps-between-the-protocol-and-this-repo)
- [Experience log](#experience-log)

## The protocol in brief

Principles:

- **Every stage commits an artifact the next stage reads.**
- **Humans decide at gates**; the agent does everything up to the production gate and nothing past it.
- **Skills are advisory, hooks are deterministic.** A policy that must always hold needs a hook or a review pass.
- **A loop, not a line**: maintenance findings re-enter as new `intent.md` files.

| Stage | Artifact | Gate (human) |
|---|---|---|
| Plan | `intent.md` | Product owner accepts or rejects |
| Design | `spec.md` | Product owner accepts; flagged concerns resolved with policy owners |
| Build | `plan.md` (plan mode first), diff, tests | Plan accepted before any edit; diverging code updates `plan.md` in the same commit |
| Test | Test output, eval results | Tests and build pass before "done" |
| Deploy | PR with review findings, approval record | Code owner approves; the author agent never approves its own work |
| Maintain | Incident record, new `intent.md` | Human triage |

## How it maps to this repo

| Protocol | What we already have | Status |
|---|---|---|
| `intent.md` | `docs/intents/<date>-<name>/intent.md` | Started 2026-12-11 for the orchestrator (accepted by the owner). |
| `spec.md` | `docs/intents/<date>-<name>/spec.md`; for an app, `app.json` plus the rules catalogue | Orchestrator spec written and revised after review; `app.json` schema is a plan step. |
| Owner gate on the spec | Rules sign-off (`manage_rules.py signoff`), agents never sign | Exists and matches the protocol. |
| `plan.md` | `docs/intents/<date>-<name>/plan.md` for the steps; `docs/plans/<n>-*.md` on the kanban lanes for the roadmap | Both exist. |
| `CLAUDE.md` | `CLAUDE.md` pointing to `AGENTS.md` (Key Findings, commands, invariants) | Exists. |
| Skills as institutional knowledge | Nine skills under `plugins/oracle-forms/.apm/skills/` | Exist; `building-oracle-forms-apps` is the planned tenth. |
| Feedback loop | `db_tests.py`, `run_scenario.py`, `manage_rules.py check` | Exists per app; no single "make test" per app yet. |
| Test layers | DB tests, then form tests, then owner UAT | Exists and matches the protocol. |
| Continuous evals | Plan 21 evals (regenerate CSC from its spec) | Planned. |
| PR review | PR per change; no `REVIEW.md`. A read-only sub-agent reviewed the orchestrator intent, spec and plan before any build | Plan-stage review done once, by hand. PR review gap remains. |
| Hooks as gates | Rules in `.agent/rules/` and `AGENTS.md` are advisory text | Gap. See below. |
| Maintain loop | Retrospective after every app run (`working-with-plans.md`) | Partial. |

## Working agreement

1. **Intent first.** Each piece of work starts as an `intent.md`, committed before design begins.
2. **Spec before build.** The spec (for apps, `app.json` plus the rules catalogue) is accepted by the owner first.
3. **Plan mode before edits.** A written plan is accepted before any file changes. Plans live in `docs/plans/`.
4. **Verify before "done".** Run the app's test commands and report the real output. Failures are reported, not hidden.
5. **Owner gates stay with the owner**: rules sign-off, UAT sign-off, container start/stop/rebuild, administrator
   passwords. The agent never signs off or approves its own work.
6. **Commit every artifact**, all changes, with the git cleanup sweep after merges.
7. **Lessons go back into skills and `AGENTS.md`** at the end of each phase, once, in the owning place
   (`document-every-step.md`). A mistake made twice becomes a rule.
8. **Skills versus hooks.** Where a rule must always hold (for example no secrets in a diff, no edits to
   `samples/` fixtures), prefer a hook or a check script over advice.

## Stage by stage for plan 21

| Stage | Output for the orchestrator work |
|---|---|
| Plan | [intent.md](intents/2026-12-11-orchestrator/intent.md): accepted by the owner; open questions listed in it. |
| Design | [spec.md](intents/2026-12-11-orchestrator/spec.md): skill parts, gates, evidence rule, isolation; revised after the independent review. |
| Build | [plan.md](intents/2026-12-11-orchestrator/plan.md) in plan mode (10 steps, each with a check); not started. |
| Test | Build-stage check: regenerate CSC and compare. Headline proof: a new app through the interview, with per-criterion owner acceptance and UAT. |
| Deploy | PR(s) reviewed by the owner; squash merge; cleanup sweep. |
| Maintain | Retrospective; findings become new intents. |

## Gaps between the protocol and this repo

- No `intent.md` convention, no `REVIEW.md`, no review pass configured on PRs.
- No hooks. Our "must always hold" policies (isolation, no committed secrets, no `samples/` edits) are advisory text.
- No evals yet (the protocol suggests 20 to 50 real tasks run on every change to `CLAUDE.md`, skills or hooks).
- No sign-off identity check: `manage_rules.py signoff --by` takes any text (open question in the orchestrator intent).

## Experience log

Newest first. Each entry says what we did, what happened, and what changed.

### 2026-12-11: starting the protocol

- **Done:** read the protocol; inspected the skills, `AGENTS.md`, `docs/plans/` and plan 21 (read-only commands only).
  Answered "do we have the full-cycle orchestrator": no, plan 21 is backlog and nothing in it is built.
- **Observation:** the repo already follows much of the protocol informally: owner sign-off on rules before a build,
  three test layers, plans on a kanban, lessons folded into skills. The main differences are the missing `intent.md`
  step, the lack of hooks and evals, and no PR review pass.
- **Observation:** a third-party plugin's session hook pushed a different workflow (brainstorming skill) into the
  session. The owner removed it. Lesson: the workflow for this repo is the one in this file and `AGENTS.md`;
  do not take a process from a plugin hook without the owner's say.
- **Not yet verified:** the protocol has not been run end to end here. Entries after this one record real runs.

### 2026-12-11: building the orchestrator and the first simulated run

- **Done:** steps 1 to 10 of the plan: skill, interview tree, run log and audit, rules gate, app kit (database, tests, forms,
  scenarios), preflight, snapshot and uninstall, build graph, CSC structural comparison (35/35 CSC tests, generated kit installs,
  25 generated tests pass, clean uninstall), and a cold-start sub-agent building a parking-permits app with me as the simulated
  requestor (15 rules signed off, 45/45 database tests, forms and beans compiled).
- **What the protocol bought us:** the review at the plan stage caught design defects; the end-of-build architecture review found
  critical issues (NULL version skips the lock, test cleanup deletes rows) that tests had not; the audit refused an out-of-order step.
- **Mistakes:** the CSC "match the hand-built app" claim could not hold (changed to a structural comparison); scenarios generated
  by the kit used values that break the rules; I tried a visible run before checking the Accessibility permission.
- **Owner's first look at a generated screen (screenshot):** the first open failed (all-Display-Item block cannot be entered), then the screen showed a linear process bar with Rejected as a stage, the create panel under an existing request, cramped labels and missing columns. All fixed in the generator, with tests; lesson: look at the screen before calling forms done.
- **Visible run, then the test ladder:** the four visible scenarios now pass (20 checks) after fixing five form bugs the owner saw (FRM-41016, FRM-40105, FRM-40401, FRM-40106, an unenterable display-only block). Lesson from the owner: test cheapest first. The skill now has a ladder: unit tests, form lint (`lint_forms.py`, wired into `build_forms.sh`), database tests, headless form tests, then the visible run. Each bug found high up becomes a check lower down.
- **Headless run (owner approved):** the four parking scenarios pass headless in the runner container (4 tests; screen and database). Reading its screenshot found FRM-41033 (ENABLED set on a hidden button) that the visible run had missed; fixed in the generator with a test. Correction: the OCR error check I added then passed vacuously (the image had no `tesseract` command); the second simulated run caught it, and the check now fails when OCR cannot run.
- **Not verified:** UAT acceptance of the 26 criteria, the Windows steps, the human run.

### 2026-12-11: plan stage for the orchestrator (what happened, including mistakes)

- **Done:** intent, spec and plan written and accepted in stages; an independent read-only review (sub-agent) ran
  before any build; spec and plan revised for its findings; plans 19 and 20 closed into `done/` and their leftovers
  split into backlog plans 23 and 24; plan 21 moved to `in-progress/` as the only active plan.
- **Mistake:** I put the old example-app plans ahead of the orchestrator because the roadmap listed them first, and
  I called it a recommendation. The owner had asked for the orchestrator plan. Lesson: take the owner's stated goal
  first; a roadmap order is a suggestion, not an instruction. I also wrote an intent for the wrong plan and had to delete it.
- **Mistake:** I used "plan 19, 20, 21" so loosely that the owner thought there were 21 plans. Lesson: say "the
  orchestrator plan" and keep file numbers for links only.
- **Review result:** the reviewer found 3 critical, 11 important and 10 minor issues. I checked three by hand and
  all held: `manage_rules.py check` exits 1 on a pre-build catalogue (so it cannot gate a build), `signoff --by`
  has no identity check, and `scaffold.py` has no `stateful` type. Lesson: a review by a separate agent is worth
  running at the spec stage; it caught design defects that reading our own documents did not.
- **Open:** sign-off enforcement, version 1 scope, parallel build, review nodes in v1, the proof app.
