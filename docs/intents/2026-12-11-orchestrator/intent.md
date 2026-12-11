# Intent: one orchestrated process to build an Oracle Forms app, start to finish

Status: **accepted by the owner (2026-12-11)**, with the additions of the same day below. Stage 1 (Plan) of the
[way of working](../../ai-native-sdlc-way-of-working.md). The plan it feeds is
[plan 21](../../plans/in-progress/21-STANDARD-APP-BUILD-GRAPH-PROCESS.md). Owner request: 2026-12-11.

## Problem

FEL took about 3 hours and CSC about 1 hour, both built by hand with nine separate skills. The order of work, the
lessons and the owner gates live in `AGENTS.md`, the example READMEs and the owner's head. There is no single
process that a new session can run. Nothing interviews the owner, and nothing ties the skills together in order.

## Where the experience comes from

`examples/fel` and `examples/csc` are two apps built by hand with the existing skills. They are the source of
what the orchestrator must know: the order of work, the pitfalls, the owner gates, which skill does which step,
and what a finished app looks like (rules, database, forms, Java components, tests, reports). The orchestrator
turns that experience into one interactive process; it does not replace the examples.

## Proposed outcome

A new session, given an idea, runs one orchestrated process that:

1. **Interviews** the owner (a few questions at a time, resumable) and writes an app spec (`app.json`) and a rules
   catalogue. The interview follows a **decision tree kept in a data file**: the entry case picks the branch
   (greenfield idea; or an existing Oracle Forms app or screens to convert, modernize, or improve in UI or workflow;
   or documenting an existing app or form; six cases in all: new app, new form, change an app, change a form,
   document an existing app, document an existing form). The tree decides the fixed questions and their order;
   the agent adapts around it, asking follow-ups the answers call for.
   Format (owner, 2026-12-11): JSON as the single source, with a `.mmd` diagram generated from it.
   - **The app's own success and acceptance criteria are part of the interview.** The owner states and confirms
     them for their app; they become rule acceptance criteria and the UAT checklist.
   - **Existing requirements are ingested**: requirements documents, guides, tickets, or an existing form's code.
     Candidate rules and criteria are extracted and marked "extracted, not yet confirmed" until the owner confirms each.
2. **Stops for the owner's rules sign-off** before anything is built. Agents never sign off.
3. **Builds, using the existing skills by name:** database objects and seed data
   (`working-with-oracle-database-objects`), forms (`converting-oracle-artifacts`,
   `compiling-and-running-oracle-forms`), Java components (`building-forms-java-components`).
4. **Tests in three layers:** database tests, headless form tests (`testing-oracle-forms-apps`), then the owner's UAT.
5. **Reviews and learns:** security review, architecture review, and a retrospective that routes lessons back into the
   skills.

Proof (owner decision, 2026-12-11): **a totally new app is the headline proof** (interview, requirements ingest,
sign-off, build, tests, UAT, all for real). **Regenerating CSC from its spec is the build-stage check only**: an
automated structural comparison with the hand-built app (tables, roles, accounts, screens, lifecycle steps, API
procedures) plus the generated skeleton installing in a scratch schema and passing its generated state-machine tests, in
one pass/fail summary, so the owner does not inspect CSC by hand. (Changed 2026-12-11 during the build: a generic kit
cannot reproduce CSC's 24 hand-written rules, row security or chevron sections, so it does not claim to.)

## Success criteria

Orchestrator:
1. A new session runs the whole process from an idea using only the skills and plugin docs.
2. The interview is resumable, takes the right branch for each of the six cases, and saves answers in `app.json`.
3. Owner gates hold: no build before the rules are signed off (a dedicated `gate` check: signed and fingerprint
   current, independent of test results); UAT only after database and form tests pass; per-criterion acceptance (no
   bulk accept); the sign-off is the owner's act (see the open question on how strictly that is enforced).
4. Each skill is used by name and none is copied.
5. Database tests, headless form scenarios and UAT all run; every rule has a test; reports are produced.
6. Build-stage check: the kit generated from CSC's spec has the same structure as the hand-built app (expected
   lists read from a reference manifest: tables, roles, accounts, screens, lifecycle steps, API procedures), installs
   in a scratch schema, passes its generated state-machine tests, and uninstalls cleanly (empty snapshot diff), in one
   automated summary, after rerunning CSC's own tests. It does not claim the 24 hand-written rules; it proves the
   build skeleton, not the interview, because CSC's spec is written from the built app.
7. Headline proof: a totally new app, built through the interview by a cold-start sub-agent with Claude as the
   simulated requestor (this also proves criterion 1). Owner time is measured only in a later human run: the sum of
   the gaps between the owner's replies, recorded by the interview script, reported against FEL (about 3 h) and CSC
   (about 1 h), with the target ("much less") set by the owner beforehand.
8. Each run ends with a retrospective whose lessons land in the owning skill.
9. `authoring-skills` audits pass (source and installed) and evals cover the skill's triggers.

Per app (confirmed by that app's owner in the interview): the app's own success and acceptance criteria exist,
trace to rules and tests, and are what UAT checks.

## Affected users and systems

- The `oracle-forms` plugin: a new stateful skill `building-oracle-forms-apps` plus scripts, an app kit and graph templates.
- The nine existing skills (referred to by name, not copied).
- `examples/csc` (the proof), the running 14c and 23ai containers, the owner's desktop for host form runs.

## Constraints

- The interview runs in the main conversation, not in a sub-agent.
- Rules are enforced in the database only; screens are presentation.
- No container start, stop or rebuild without the owner's approval; the owner is told before host runs.
- Anything not run is labelled "not verified". No commit until the owner says.
- Each skill stays the single source for its own how-to.

## Out of scope

The FEL test rerun and review fixes (plan 24), the CSC tabs screen (plan 23), the design-system skill update, the Rust workbench.

## Decisions

- **Sign-off (owner, 2026-12-11):** the requestor signs off. A sign-off triggered by a person counts. An agent running
  its own simulated build (an eval, the CSC regeneration, a rehearsal) is not a person: it runs with a simulated
  requestor, every record and report is labelled "simulated", and it can never count as a real acceptance or UAT.

- **Version 1 scope (owner, 2026-12-11):** the new-app build path is built and proved end to end. The other five
  cases (new form, change an app, change a form, document an existing app or form) get the interview branch and
  as-is rule extraction in version 1; their build stages and the modernize baseline come after.

- **Reviews (owner, 2026-12-11):** the architecture review node (`architect-review`, read-only sub-agent) is in
  version 1. The security review nodes (`forensic-code-auditor`, plan 22) follow once the build path works.

- **Parallel build (owner, 2026-12-11):** version 1 runs one agent in one session. Revisit after a real app shows
  the forms are the slow part.

- **Headline proof (owner, 2026-12-11):** after the skill is built, the proof is a **simulated run**: a sub-agent is the
  implementer and uses the skill from a cold start (no memory of this conversation); Claude plays the requestor and
  answers the interview, supplying invented but realistic requirements documents and acceptance criteria. This is a
  `simulated` run: it can pass the gates, but it never counts as a real acceptance, and the experience is used to
  improve the skill (the retrospective). A real run with a human requestor (and owner time measurement) is separate and later.

## Open questions

None for the plan stage. Details to settle while building: how the sub-agent asks the requestor questions and is
resumed (it runs to completion and returns its questions), and the owner's approval for container use and any visible
host run during the proof.
