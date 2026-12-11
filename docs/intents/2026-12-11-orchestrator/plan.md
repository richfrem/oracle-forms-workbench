# Plan: build the app-builder skill

Status: **revised 2026-12-11 after an independent review**; nothing built yet. Stage 3 (Build). Implements
[spec.md](spec.md) for [intent.md](intent.md). Each step ends with a check. The audit and the gate come before the
steps that rely on them.

## Order of work

| Step | Work | Check | Owner |
|---|---|---|---|
| 1 | Scaffold with `scaffold.py --type skill --variant executable`; write the router and dependency list (stdlib only); read the actual `SKILL.md` length limit | Audit passes once the references exist (run at the end of step 5, not here) | |
| 2 | In `testing-oracle-forms-apps`: add `manage_rules.py gate --stage build\|uat`; add a requestor type (`human` or `simulated`) recorded in every sign-off and acceptance; reject bulk accept in the orchestrated flow; tests incl. the unsigned, stale-fingerprint, bulk and simulated cases | Unsigned catalogue fails `gate`; a simulated sign-off passes `gate` but is labelled and is not counted as acceptance; a pre-build catalogue with no results passes `gate --stage build`; `--all` rejected | |
| 3 | Run log (`run_step.py`), checklist template, `audit_run.py`; tests with one good run and bad runs: missing entry, edited output, broken chain, other app's results, stale evidence, deleted step, unsigned gate, count mismatch, unlabelled unrun item, secret in a report, bulk acceptance, a test with no enforcement behind it | The good run passes; each bad run fails with its reason | |
| 4 | Interview tree, `interview_state.py`, `render_tree_mmd.py`; tree for the six cases from plan 21; app.json round-trip test; owner-time recording | Each case reaches the end; resume works; `.mmd` regenerates with zero diff | **Reviews the tree as a diagram** |
| 5 | `app.json` schema and validator; CSC's `app.json` from what was built; ingest, process, fallback and acceptance references; skill map and `check_skill_map.py`; run the `authoring-skills` audit (source) | Validator passes on CSC; map check catches a renamed skill and a copied script; audit passes | |
| 6 | App kit, `new_app.py` (configurable target), `preflight.py`, `snapshot_diff.py`; extract what FEL and CSC share | A scratch app installs, builds and uninstalls with an empty snapshot diff; a name collision is refused; if the kit is too uneven, ship a smaller kit and list what is left out | |
| 7 | Graph template and `plan_app.py` with the build gate and confirmation nodes; validate with `orchestrating-agent-work` (`validate_manifest.py`) | Manifest validates (architecture review node included, security nodes reserved); the build node refuses when `gate --stage build` fails; one injected failure and one resume | |
| 8 | `compare_to_reference.py` with a reference manifest for CSC: structural comparison, then install the generated kit as scratch code `csx`, run its generated tests, uninstall, empty `snapshot_diff`; rerun CSC's own tests first. Containers: ask the owner, never start them. Host runs: tell the owner first | `audit_run.py` passes; one summary: structure lists from the manifest, generated test count and result, clean uninstall; says what it does not prove (the interview) | **Reads the summary** |
| 9 | Headline proof, simulated: a cold-start sub-agent implements; Claude is the requestor (invents the app, supplies requirements documents and acceptance criteria, answers the interview, "signs" as simulated); includes preflight, ingest, build, tests, per-criterion acceptance | Run labelled `simulated` throughout; `gate` and `audit_run.py` pass; the sub-agent needed nothing beyond the skill and repo docs (criterion 1); what it got wrong or had to ask is logged | **Approves container use and any visible host run beforehand; reads the result** |
| 9b | Retrospective on step 9: lessons routed into the skill, tree, references and scripts; changed parts rerun | Each lesson ties to a changed file; audits pass | Reviews the changes |
| 9c | Later, not part of this build: a human requestor runs the skill on a real app; owner time measured; real sign-off and UAT | `gate --stage uat` with a `human` run type | Owner |
| 10 | Audits (`authoring-skills` source and installed, `authoring-plugins`), evals, retrospective (`LESSONS.md`, each lesson tied to a changed file in a skill); plans and docs updated; AGENTS.md dependency rows | Audits pass; `audit_run.py` passes on the finished run | Accepts |

## Riskiest steps

- Step 3: `audit_run.py` is tamper-evident, not tamper-proof. Say so in the skill; do not oversell it.
- Step 6: the shared kit may expose differences between FEL and CSC. Prefer a smaller honest kit.
- Step 8: small differences in regenerated output must not be hidden to pass; the comparison states which matter.
- Step 9: Claude as requestor knows the skill's design and may answer too helpfully, so the proof can look easier than a real run. Mitigation: answer only what is asked, in plain business language, and include vague and conflicting answers. A real human run (9c) is still needed.

## Rejected alternatives

- Regenerate CSC as the headline proof: its spec comes from the finished app, so the interview never runs.
- A sub-agent for the interview: interviews belong in the main thread; sub-agents are for isolated reviews.
- Mermaid or YAML as the tree source: neither fits the repo's tooling without a dependency or loss of detail.
- Gating the build on `manage_rules.py check`: it fails before any tests exist and only warns when sign-off is missing.

## Not decided (owner)

Nothing open at the plan stage. The proof app is invented by the requestor (synthetic, so it can live under `examples/`).

## Done when

The success criteria in the intent are met with evidence, and the owner accepts.
