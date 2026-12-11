# 21: A standard, repeatable process for building and modernizing Forms apps (spec, skill, graph plan)

**Status: in progress (started 2026-12-11).** Next step: intent, then plan, per [the way of working](../../ai-native-sdlc-way-of-working.md). Owner request (2026-12-03), after FEL (about 3 hours) and CSC (about
1 hour). Goal: what was done by hand for the two example apps becomes a standard process that a new session
runs interactively, from an interview to a tested, documented app, and that keeps improving with each use.

## Contents

- [Why now](#why-now)
- [Two cases](#two-cases)
- [Shape](#shape)
- [Owner sign-off before building](#owner-sign-off-before-building)
- [Interactive interview and rule review](#interactive-interview-and-rule-review)
- [The app spec](#the-app-spec)
- [The new skill](#the-new-skill)
- [Graph templates](#graph-templates)
- [Security review](#security-review)
- [Continuous improvement loop](#continuous-improvement-loop)
- [Order of work](#order-of-work)
- [Sequencing rules already learned](#sequencing-rules-already-learned)
- [Shared parts (app kit)](#shared-parts-app-kit)
- [Execution: efficient, not over-orchestrated](#execution-efficient-not-over-orchestrated)
- [Dependencies](#dependencies)
- [Tasks](#tasks)
- [Proof](#proof)

## Why now

- Two data points: FEL took about 3 hours with the skills built alongside; CSC about 1 hour. Most of CSC
  was mechanical copying of FEL (SQL file layout, `install.sh`, `db_tests.py`, the common library, the Forms
  XML generator helpers, `build_forms.sh`): the signal to standardize.
- The lessons are spread over six skills (database objects, connecting, converting, compiling, Java
  components, testing) and are easy to miss. One process can put them in order.

## Two cases

1. **Net new app** (FEL, CSC).
2. **Modernize an existing app or single forms**: apply the design (theme, header bean, chevron sections
   instead of tabs), keep behaviour. Same process, different first steps (inventory and characterize before
   changing anything). A single form and a whole app are the same plan with fan-out over forms.

## Shape

An interactive interview produces an **app spec**; the spec produces a **graph plan** from a template; the
plan is run step by step with the existing skills, scripts and templates; owner gates sit where judgement is
needed; each run's lessons update the skill.

```text
interview -> app.json (spec + rules) -> [owner approves] -> graph plan (from template) -> run nodes with
skills -> reports (tests, rules, screenshots) -> [owner reviews] -> lessons back into the skill
```

## Owner sign-off before building

Owner rule (2026-12-03): for **every** case (new app, app revision, new form, form revision) the owner
reviews the rules and the test plan as HTML views and signs off **before** anything is built or changed.

- Views: the rules report (`manage_rules.py report`: one card per rule, search and filters by text, result
  and stage) and the planned tests per rule; later the test report (search, status and runner filters).
- Sign-off: the owner runs `manage_rules.py signoff <catalogue> --by <name>`. It records who, when and a
  fingerprint of the rules. Agents never sign off for the owner.
- Gate: `manage_rules.py check` fails when the rules changed after sign-off, and the report shows a red
  "changed since sign-off" banner. Every graph template's build nodes depend on a passing sign-off check.
- A revision repeats the loop for the rules it touches: change the catalogue, review, sign off, then build.
- Second gate, **UAT**, after the automated database and form tests pass: the owner uses the app themselves and
  signs off with `manage_rules.py signoff --stage uat` (refused while a test fails or a rule is untested).

## Interactive interview and rule review

Owner request (2026-12-03): real projects need an interview, not one big build. FEL and CSC were built in one
pass because the agent held the whole design; a real app, form or change needs the owner (and business
experts) in the loop at each decision.

**Six entry cases**, one interview each, all ending in the same app spec and rules catalogue:

| Case | Starts from | First questions |
|---|---|---|
| New app | an idea | purpose, users and roles, lifecycle, entities, offices or scope |
| New form in an app | the app's spec | which stage or task, which roles, which rules apply or are new |
| Change an app | spec, catalogue, tests | what changes and why, which rules change, which screens and tests are affected |
| Change a form | the form, its rules | the same, for one form |
| Document an existing app (reverse engineering) | binaries or XML, PL/SQL, the schema | extract the as-is rules from triggers, packages and constraints; the owner confirms each |
| Document an existing form | one form | the same, for one form |

**Rule review loop** (the core of every case):

1. The agent drafts or extracts rules **with their acceptance criteria** (as, given, when, then) into the
   catalogue JSON and regenerates the rules report (HTML). Rule and criteria are defined together, at the start;
   the tests prove the criteria and UAT checks the same criteria (one JSON: `review` per rule, `uat` per criterion).
2. The owner reviews, by choice, **one rule at a time** (statement, where enforced, how the screen supports it,
   planned tests) or **all rules of a form or the whole app** in the report (search and filters).
3. For each rule: accept, edit (the owner's wording), split or merge, reject, or mark "ask the business".
   The agent applies the edit to the JSON (new `manage_rules.py` commands: `edit`, `review` with state of
   what has been reviewed), regenerates the HTML, and updates the affected test stubs (database tests and
   scenarios carry the same IDs).
4. Repeat until every rule is reviewed; the review starts by asking the mode (accept the whole set after
   reading the report, or one by one) and ends with "do you approve all the rules and controls; is anything
   missing?" and "anything to improve?" (answers become backlog tasks). Then the owner signs off (`signoff`), and
   only then the build. UAT has the same shape (owner guide: `owner-signoff-and-uat-guide.md`).
5. After the build and the automated tests: the owner's UAT; findings become rule edits (back to step 2) or
   defects.

**How it is built**: as a stateful interactive skill, using `authoring-skills` (`create-stateful-skill.md`,
`discovery-interview.md`, `hitl-interaction-design.md`): questions asked a few at a time, answers saved in the
spec so an interview can stop and resume, each gate an explicit owner choice. The interview stays in the main
conversation (not a sub-agent), per the skills-vs-agents rule. The reverse-engineering case reuses
`converting-oracle-artifacts` (form XML, `.pld`) and the database-objects skill (reading packages and
constraints) to find candidate rules, each marked "extracted, not yet confirmed".

## The app spec

`examples/<app>/app.json`, the single source of truth. Everything after it is generated from it or checked
against it.

| Part | Holds | Drives |
|---|---|---|
| Identity | code, title, offices or other scope | schema and account names, formsweb.cfg section |
| Roles | application roles and test accounts | `CSC_USER_ACCESS`-style mapping, `.env` keys, test personas |
| Entities | tables, columns, keys | `02_tables.sql` skeleton |
| Lifecycle | statuses, transitions, who acts | state machine in the API, process-bar stages, default section per status and role |
| Rules | the rules catalogue (JSON, as `examples/csc/rules/csc-rules.json`) | error codes, API checks, tagged test stubs, HTML rules report |
| Screens | forms, sections per stage, side panel, actions | Forms XML generator input |
| Architecture | design system, navigation variant (chevron sections, or the variant 2 `section-nav`), security model (VPD, roles, API-only writes), shared components to reuse | which kit parts are pulled in |

**Rules first:** the catalogue is written and approved before tables exist. Every rule gets an ID, an error
code, the place it is enforced (database only) and how the screen supports it (presentation only).

## The new skill

Working name `building-oracle-forms-apps` (oracle-forms plugin). It owns the method and the order; the other
skills keep owning their parts and are referred to by name.

- **References:** the overall process and sequencing; rules-first (catalogue, enforce in the database with
  the rule ID in the message, tagged tests, report); database build order and why; architecture decisions
  (navigation variant, security model, shared components); the modernize path; the interview questions.
- **Scripts:** `new_app.py` (scaffold `examples/<app>/` from `app.json`: SQL skeletons, `install.sh`,
  rules catalogue, `db_tests.py` with rule-tagged stubs, library, generator, build script, README and
  SETUP skeletons); `plan_app.py` (fill a graph template from the spec).
- **Assets:** the app kit (below) and the graph templates.
- **Evals:** regenerate CSC from its spec; a modernize run on a sample form.

## Graph templates

Validated and tracked with the owner's `orchestrating-agent-work` skill (`validate_manifest.py`,
`graph_runner.py` state). Gates are owner approvals.

**`new-app.graph.json`**

1. Interview -> `app.json` (architecture choices included).
2. Rules catalogue and planned tests as HTML -> **gate: owner signs off** (`manage_rules.py signoff`; `check` must pass before step 3).
3. Database: accounts, tables, API with rule-ID messages, views, grants, seed, VPD, audit (connecting and
   database-object skills); `install.sh` reruns cleanly.
4. Database tests tagged with rule IDs; `manage_rules.py check` shows no gaps.
4a. **Security review of the database layer** (`forensic-code-auditor`, focused on the API, grants, VPD and
    roles): findings become rules, tests or fixes before the forms are built -> **gate: no open high findings**.
5. Shared components: Java beans from the factory (header, process bar with `SELECTED`), deployed to the
   app's formsweb.cfg section.
6. Forms, menu, library from the generator; schema check; compile as the build account (compiling and
   converting skills).
7. UI tests: scenarios and Robot tagged with rule IDs; trace contract (testing skill).
7a. **Security review of the whole app** (`forensic-code-auditor`: forms, menus and library against the
    database's authority; cross-entry points, the previewer, launch configuration) -> findings fixed or accepted
    by the owner in writing.
8. Reports: test report (database and form tests, screenshots as evidence), rules report -> **gate: owner UAT**:
   the owner uses the app and signs off (`manage_rules.py signoff --stage uat`; `check --require-uat` before release).
9. Docs: README, SETUP, change log, AGENTS/architecture/README rows; audits.
9a. **Architecture review of the built app by a sub-agent** (owner request 2026-12-03; `architect-review`,
    isolated context, read only): layering (database API vs forms vs library), coupling, reuse of the app kit
    and shared components, naming, how a change would ripple, drift from the app spec. Findings become fixes,
    backlog tasks or accepted notes, and feed the retrospective.
10. **Retrospective** (always the last node; see [Continuous improvement loop](#continuous-improvement-loop)):
    lessons recorded, each routed to the skill, script, template, eval or graph template that should change;
    the changes made and audited; the run's metrics added to the trend.

**`modernize-app.graph.json`**

1. Inventory the existing form(s): convert, list blocks, tabs, triggers, packages (converting skill).
2. Extract the **as-is** rules from triggers and packages into the same JSON catalogue; add the rules the change
   introduces -> **gate: owner signs off** (per form for a form revision).
3. Characterization tests before any change (database and UI), tagged with the rules.
3a. **Security review of the as-is app** (`forensic-code-auditor`): legacy forms often enforce access by hiding
    menus and buttons; each such finding becomes a database rule to add (the redesign must not keep the hole).
4. Field-usage-by-status evidence (which fields matter in which status) to decide what to hide.
5. Apply the design per form (fan-out): theme, header bean, chevron sections instead of tabs, side panel,
   status- and role-driven default section.
6. Regression: same tests, same results; parity report -> **gate: owner UAT** per form (`signoff --stage uat`).
7. Security review of the changed forms (as 7a above).
8. Docs, then the retrospective node, as above.

## Security review

A step in every graph, not an afterthought, using the owner's `forensic-code-auditor` skill (business-logic
invariants, authorization data, Oracle Forms permissions, cross-entry-point authority). Two points per new app
(database layer before the forms; the whole app before UAT), one before any change in a modernization (the
as-is app), one after. Outputs: a findings file per run kept with the app's test results, each finding
linked to a rule ID (new or existing), a test that proves the fix, or the owner's written acceptance. The rules
report shows rules that came from a security finding. Not verified yet: the skill has not been run on FEL or
CSC (first use: CSC, roadmap).

## Continuous improvement loop

Every run of the process (new app, new form, app or form change, reverse engineering) ends with a
retrospective node, and the process itself is versioned like code.

1. **Record** in `examples/<app>/LESSONS.md` (or the run's folder for a real app): what failed, what was slow,
   what the owner corrected (rule edits, look, wording), what a test layer caught that another missed,
   security findings, and timings (agent time, owner minutes, number of build-test loops).
2. **Route** each lesson to one target: a skill reference (pitfall, sequencing rule), a script (a check that
   would have caught it), a template or the app kit, an eval case, the interview questions, or a graph
   template (a missing node or gate). "Remember next time" is not a target.
3. **Apply** with the owner's skills: `authoring-skills` (edit and audit, both modes), `authoring-plugins`
   (plugin audit), and `evolving-agent-skills` or `improving-skills-in-lab` when a skill needs a measured
   change (eval before and after). Each change gets a change-log row.
4. **Prove** the process still works: the evals and the regenerate-CSC proof (21.6) run after any change to the
   kit or a graph template; a change that makes the proof slower or less complete is reverted.
5. **Trend**: one row per run in a metrics table (app, case, date, owner minutes, agent time, loops, defects
   by layer: database, form, security, UAT). The target is fewer owner minutes and defects found earlier.

This is how FEL's lessons reached CSC by hand (CSC took a third of the time); the loop makes it routine.

## Order of work

The graph planner and executor come first: they are the backbone every other part plugs into, and they make
the security and retrospective steps impossible to skip.

1. 21.2 app spec (`app.json`) and CSC's spec written from what was built.
2. 21.5 graph templates and `plan_app.py` (the DAG planner: spec -> graph; executed and tracked with
   `orchestrating-agent-work`), with the owner gates (21.10), security nodes (21.12) and the retrospective node
   (21.13) from the start.
3. 21.3 skill references; 21.11 interactive interview and rule review; 21.4 app kit and `new_app.py`.
4. 21.6 proof 1 (regenerate CSC), then 21.7 modernize graph and proof 2; then a third app.

## Sequencing rules already learned

- Database: accounts -> tables -> packages -> views that call packages -> grants -> CSV loads -> seed ->
  VPD (seed before VPD: an unmapped administrator inserts nothing once VPD is on) -> audit.
- Uninstall ends the example's own sessions first (an open FSAL window blocks `DROP USER`, ORA-01940) and
  must leave nothing half-installed.
- Every refusal names its rule (`CSC-BR-008: ...`, error -20108); a `-- CSC-BR-0nn` comment marks where the
  SQL enforces it, so `manage_rules.py check` can find it.
- Forms: generate XML -> XSD check -> binaries -> compile as a build account with direct grants -> publish to
  `forms_apps/<app>` (registered in FORMS_PATH).
- Java beans: build against `frmall.jar` with `--release 17`; deploy into `forms/java` and the app's own
  formsweb.cfg section; launch with `--config <section>`.
- Form parameters reach a form only through `otherparams` (`--param otherparams=UI_TRACE=Y`).
- Stacked canvases: move the cursor to a content-canvas item before `HIDE_VIEW`; the chevron click never
  changes status; later stages cannot be opened.
- Passwords only in the git-ignored `.env`, generated by `create_env.py --generate`.
- Three test layers, in order: database tests per rule (roles enforced there), form tests per screen behaviour
  (roles guided there), owner UAT. Form tests find what database tests cannot (CSC: `ROLLBACK` clearing the
  form, `GO_BLOCK` into an all-read-only block). Reinstall before a full form run: scenarios use up seed data.

## Shared parts (app kit)

FEL and CSC are about 90% identical in three places; they become one kit inside the new skill:

- the app library (`fel_common` / `csc_common`): start-up, header, status line, errors, theme, trace,
  `set_editable`, `short_name`;
- the Forms XML helpers (`display`, `text`, `poplist`, `button`, `form_module`, stacked sections, LOVs);
- the build script; the `install.sh` and `db_tests.py` skeletons.

Kept where they are: the bean kinds in the Java components skill's factory; the design system in the
`bc-gov-design-system` skill. "Chevron sections" becomes a documented pattern with a ready-made
`show_section` program unit. Variant 2 (`section-nav`) is not added to the kit until variant 1 has been used
more.

## Execution: efficient, not over-orchestrated

- The graph is the **contract** (order, inputs, outputs, gates, checks), not necessarily the executor.
- Default: one agent runs the nodes in one session, tracking state against the graph (no cold start per node).
- Delegate or fan out (`graph_runner.py`, swarm) only where work is independent and large: modernizing many
  forms, many screens, independent reviews.
- No new orchestration engine; no sub-agent per node by default.

## Dependencies

- `richfrem/agent-plugins-skills`: `orchestrating-agent-work` (graph validation and state), `authoring-skills`
  and `authoring-plugins` (audits), `cli-agent` (optional reviews). Document in AGENTS.md, README.md and the
  new skill's dependencies reference when the skill is built.
- `richfrem/bc-gov-design-system`: the theme and BC Sans.

## Tasks

| # | Task | Status |
|---|---|---|
| 21.1 | CSC variant 1 is the worked example; its tabs comparison screen, Robot tests and screenshots are plan [23](../backlog/23-CSC-TABS-COMPARISON-AND-ROBOT-TESTS.md) (not a blocker) | tracked in 23 |
| 21.2 | App spec format (`app.json` schema) and CSC's spec written from what was built | open |
| 21.3 | Skill `building-oracle-forms-apps`: references (process, sequencing, rules first, architecture, modernize) | open |
| 21.4 | App kit: shared library, XML helpers, build and install skeletons; `new_app.py` | open |
| 21.5 | `new-app.graph.json` + `plan_app.py`; validated with `orchestrating-agent-work` | open |
| 21.6 | Proof 1: regenerate CSC from its spec and compare with the hand-built app | open |
| 21.7 | `modernize-app.graph.json`; proof 2 on a legacy sample form with tabs | open |
| 21.8 | Dependencies documented (AGENTS.md, README.md, skill); audits; evals | open |
| 21.10 | Sign-off before build in every graph (owner rule): done in `manage_rules.py` (2026-12-03); wire into the graph templates | partly done |
| 21.11 | Interactive interview for the six cases; rule review loop one by one or per form/app; `manage_rules.py edit` and `review` (reviewed state); test stubs updated with rule edits; built with `authoring-skills` stateful mode | open |
| 21.12 | Security review nodes in every graph (`forensic-code-auditor`): database layer, whole app, as-is app; findings linked to rules, tests or owner acceptance; first run and baseline security rules: plan [22](../backlog/22-APP-SECURITY-REVIEW-AND-CONTROLS.md) | open |
| 21.13 | Retrospective node and continuous improvement loop: `LESSONS.md` per app, routing to skill/script/template/eval/graph, metrics trend, proof rerun after process changes | open |
| 21.15 | End-to-end build guide `compiling-and-running-oracle-forms/references/building-a-forms-application.md` (from plan 19 A1): a worked vertical slice in order (rules, schema and data, forms, Java components, tests) linking each skill by name; includes the process-bar and Java component pattern (plan 19 C5). It is the human-readable form of 21.3 | open |
| 21.16 | FEL rules catalogue (plan 19 B1): number FEL's rules, tag its tests, rules report, owner sign-off. Doubles as proof 3 for the "document an existing app" case | open |
| 21.14 | Architecture review node at the end of every build (and after a modernization): `architect-review` sub-agent on the built app; findings into fixes, backlog or the retrospective; first run on CSC | open |
| 21.9 | Continuous improvement: each run's lessons recorded and folded into the skill (done by hand for FEL and CSC; made a graph node by 21.13) | ongoing |

## Proof

1. The new skill regenerates CSC from `app.json`, and the result matches the hand-built app (same tests pass,
   same rules report).
2. The modernize graph turns a legacy tabbed sample form into chevron sections with the same test results.
3. Only then a third app, which should need minutes of owner time, not an hour.

## Status (2026-12-11)

Built: skill `building-oracle-forms-apps` (steps 1 to 10 of the orchestrator plan). Proved: CSC structural comparison PASS; simulated run of a parking-permits app reached 45/45 database tests. **Open:** visible form scenarios and UAT acceptance (need the owner's Accessibility grant for the terminal app), kit v1.1 items from the architecture review (`docs/intents/2026-12-11-orchestrator/`), human run.
