---
name: building-oracle-forms-apps
description: "Builds a new, isolated Oracle Forms 14c app end to end from an interview: confirms requirements and acceptance criteria with the requestor, ingests requirements documents, gets the rules signed off, then creates the schema, accounts, data, forms and Java components with the other oracle-forms skills, tests them headless and visibly, and audits its own run. Use when asked to build, create or start a new Oracle Forms app, or to plan, run or audit the full app build process. Not for compiling one form (use compiling-and-running-oracle-forms) or testing a running app (use testing-oracle-forms-apps)."
---

# Building Oracle Forms Apps

**Status: version 1, new-app path.** Proved by a simulated run (a cold-start agent built a parking-permits app; its retrospective is kept with the
repository's design notes). The other five cases get the interview and as-is rule extraction only.

## Contents

[Constraints](#constraints) • [Dependencies](#dependencies) • [Workflow](#workflow-order-of-work) • [Quick start](#quick-start) • [Verification](#verification)

## Constraints

1. **Interview in the main conversation**, never in a sub-agent. A few questions at a time; answers saved so it can resume.
2. **Rules first, signed off by the requestor before any build.** The sign-off is the requestor's: a person's counts;
   an agent-run rehearsal is labelled `simulated` and never counts as acceptance.
3. **Enforce every rule in the database only**; screens are presentation. Each rule has an ID, acceptance criteria and a test.
4. **Evidence comes from scripts, not from "done".** The run is audited before it is called complete.
5. **Never start, stop or rebuild containers.** Check, then stop and ask the owner. Tell the owner before a visible host run.
6. **Never copy another skill's how-to**; call that skill by name.

## Dependencies

Python 3.8+, standard library only. Skills (this plugin): `setting-up-oracle-testbed`, `connecting-to-oracle-databases`,
`working-with-oracle-database-objects`, `converting-oracle-artifacts`, `compiling-and-running-oracle-forms`,
`building-forms-java-components`, `testing-oracle-forms-apps`. Skills installed globally from other repositories:
`orchestrating-agent-work` (graph validation and state), `authoring-skills` and `authoring-plugins` (audits).

## Workflow (order of work)

| Stage | What happens | Skill that owns the how-to |
|---|---|---|
| 0 Preflight | Containers up, database reachable, accounts, platform, no name collision | `setting-up-oracle-testbed`, `connecting-to-oracle-databases` |
| 1 Interview | Entry case picks the branch; app spec and acceptance criteria; requirements ingested | this skill |
| 2 Rules | Catalogue with acceptance criteria; the requestor reviews and signs off | `testing-oracle-forms-apps` (`manage_rules.py`) |
| 3 Database | Schema, accounts, tables, API, grants, security, seed data at every status | `working-with-oracle-database-objects` |
| 4 Components | Java beans (header, process bar), deployed to the app's `formsweb.cfg` section | `building-forms-java-components` |
| 5 Forms | Generate, validate, compile | `converting-oracle-artifacts`, `compiling-and-running-oracle-forms` |
| 5b Reports | Only when asked for: report views, report XML, compile, publish; same security as the screens ([reports.md](references/reports.md)) | `compiling-and-running-oracle-forms`, `setting-up-oracle-testbed` |
| 6 Tests | The ladder in `process.md`: unit tests, form lint, database tests, headless form tests, visible run, then acceptance one criterion at a time | `testing-oracle-forms-apps` |
| 7 Review | Architecture review (read-only sub-agent); security review follows in a later version | `architect-review` agent |
| 8 Close | Run audit, handover documents, retrospective routed into skills | this skill |

Version 1 builds the new-app path end to end. The other cases (new form, change an app or form, document an existing
app or form) run the interview and as-is rule extraction; their build stages come later.

## Quick start

```bash
S=plugins/oracle-forms/.apm/skills/building-oracle-forms-apps/scripts
python3 $S/interview_state.py next --app-dir examples/<app>      # a few questions at a time; then `answer --node ID --value ...`
python3 $S/validate_app.py examples/<app>/app.json --stage spec
python3 $S/preflight.py --code <code>                      # read-only; reports what the owner must do
python3 $S/new_app.py <app.json> --target "$OFW_WORK_DIR/apps"      # SQL, tests, scenarios, rules starter, model.json
python3 $S/plan_app.py --app-dir "$OFW_WORK_DIR/apps/<code>" --code <code> --out "$OFW_WORK_DIR/apps/<code>/run/graph.json"
python3 $S/run_step.py init ...  &&  python3 $S/audit_run.py --run "$OFW_WORK_DIR/apps/<code>/run"
```

The kit (`new_app.py`, `new_app_forms.py`) generates the state machine: one API step per lifecycle transition, role,
status and version checks, forms and scenarios. Signed-off rules beyond that go where `RULE-HOOK` marks them in
`sql/03_packages.sql`, each with a test in `tests/db_tests.py`. `snapshot_diff.py` and `remove_app_forms.py` prove and do
the clean uninstall; `compare_to_reference.py` is the build-stage check against CSC.

Read before use: [tutorial.md](references/tutorial.md) (one build start to finish; read first), [process.md](references/process.md) (order, gates, failure, handover), [skill-map.md](references/skill-map.md),
[app-spec.md](references/app-spec.md), [ingesting-requirements.md](references/ingesting-requirements.md),
[fallback-tree.md](references/fallback-tree.md), [reports.md](references/reports.md), [acceptance-criteria.md](references/acceptance-criteria.md).
The interview tree is `assets/interview-tree.json` (diagram: `assets/interview-tree.mmd`, generated).

## Design standard and bounded orchestration
Before any form ask: what is the user doing, which native pattern fits, is a custom component needed, how is it verified on the real desktop. Read [ui-ux-design-principles.md](references/ui-ux-design-principles.md), [native-forms-interaction-patterns.md](references/native-forms-interaction-patterns.md), [visual-design-system.md](references/visual-design-system.md), [component-selection-guide.md](references/component-selection-guide.md); fill [workspace-design-template.md](assets/workspace-design-template.md) and [component-decision-template.md](assets/component-decision-template.md); gate with `check_ui_design.py`, `layout_lint.py`, `display_env.py`. Work in small orders with safe-execution checks: [orchestration-and-recovery.md](references/orchestration-and-recovery.md).

## Verification

```bash
python3 ~/.claude/skills/authoring-skills/scripts/audit_skill.py plugins/oracle-forms/.apm/skills/building-oracle-forms-apps --mode source
```

Tests: `python3 -m unittest discover -s plugins/oracle-forms/.apm/skills/building-oracle-forms-apps/tests`. Also
`check_skill_map.py` and `render_tree_mmd.py --check`. Routing cases are in `evals/evals.json`.

- Wave 10 additions: [process-visualization-and-stage-areas.md](references/process-visualization-and-stage-areas.md) (per-context stage bars, reserve the stage area, role-gate reasons) • [build-and-maintain-practices.md](references/build-and-maintain-practices.md) (seed vs created slice, open-item classes, enforced vs shown, drift check) • `scripts/check_patch_ownership.py` (numbered SQL patch ownership, `-- OWNS:` header) • `scripts/check_checkpoint.py` (contradictory current-state claims in checkpoint JSON)
