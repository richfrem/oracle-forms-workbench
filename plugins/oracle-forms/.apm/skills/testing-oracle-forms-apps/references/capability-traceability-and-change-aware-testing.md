# Capability traceability and change-aware testing

Source: JusticeFlow Wave 10 retrospective (`examples/justiceflow/docs/wave10/`). Script: `scripts/validate_capability_coverage.py`; schema: `assets/capability-manifest.schema.json`.

## Why
A rule is not a capability. JusticeFlow passed 98 database tests and a launch-only FSAL check while police and court workspaces had no stage bar. Eight different things were all reported as "verified": compile, render, interaction, DB enforcement, workflow completeness, role usability, independent outcome, owner acceptance. Name the level every time.

## Capability and status model
- **Capability** = role + place + outcome + `surfaces` (`data`, `api`, `form`, `component`, `report`, `integration`).
- **Links** are many-to-many: capability to test, with `layer` (L0 static, L1 data/API, L2 component, L3 form interaction, L4 journey, L5 persona, L6 owner) and `strength` (`smoke` runs/renders; `asserts` checks the outcome; `independent` takes the expected value from another source).
- **Status is derived, never typed:** NOT_STARTED, PARTIAL, IMPLEMENTED, BLOCKED, VERIFIED, OWNER_ACCEPTED. VERIFIED needs, for every surface, a link at the surface's minimum layer (data/api L1, component L2, form/report L3, integration L4), strength `asserts` or `independent`, and passing evidence on the manifest commit. Smoke never verifies.
- **Separate dimensions:** requirement approval (`REQUIREMENT_APPROVED`; the legacy rules value `OWNER_ACCEPTED` is read as this, signed rules are not edited), implementation status, per-layer verification, blockers, defects, owner acceptance (by, at, seen; only for a VERIFIED capability).

```mermaid
flowchart TB
  C[Capability: surfaces S1..Sn] --> Q{each surface: link at needed layer,<br/>strength asserts/independent,<br/>passing evidence on current commit?}
  Q -- some --> P[PARTIAL]
  Q -- none, artifacts exist --> I[IMPLEMENTED]
  Q -- all --> D{open defect?}
  D -- yes --> I
  D -- no --> V[VERIFIED]
  V --> O{owner signed on real client?}
  O -- yes --> A[OWNER_ACCEPTED]
```

## Validator checks
`V01` unresolved reference (phantom test) • `V02` duplicate id • `V03` orphan test/capability • `V04` surface without asserting evidence at its layer • `V05` smoke evidence only • `V06` stale evidence (commit differs) • `V07` declared status or owner acceptance not supported • `V10` VERIFIED with an open defect. Exit 1 on errors. `--changed PATH...` prints the capabilities whose `artifacts` match and the tests linked to them.

## Change-aware testing
| Tier | Content | When |
|---|---|---|
| 1 | static: compile, lint, validator | every change |
| 2 | unit and component tests | component or package touched |
| 3 | targeted headless FSAL interaction | capabilities selected by `--changed` plus a fixed smoke |
| 4 | cross-component integration | shared helper, hand-off, VPD or trusted-context change |
| 5 | full milestone regression | triggers below |
| 6 | bounded persona simulation with independent verification | milestone, after the usability gate |

**Full regression is required** when: a shared helper/finalizer changes; a component refactor merges; schema, VPD or trusted context changes; build or deploy tooling changes; before an owner-acceptance request; at a milestone merge; after a targeted failure with no isolated cause. Selection from `artifacts` is a floor, not a ceiling: unlisted shared code forces a wider run.

**Reuse evidence** only when commit and the linked artifacts' hashes still match. Always print which capabilities were not re-verified.

```mermaid
flowchart LR
  CH[Change] --> SEL[validator --changed]
  SEL --> T1[Tier 1] --> T2[Tier 2] --> T3[Tier 3]
  T3 --> G{full-regression trigger?}
  G -- yes --> T5[Tier 5]
  G -- no --> T4[Tier 4 if shared code]
  T4 --> L[ledger entry]
  T5 --> L
  L --> M{milestone?}
  M -- yes --> T6[Tier 6 persona]
```

## Cost ledger fields (add to every run record)
`elapsed_s`, `tier`, `tokens_in`, `tokens_out` (when known), `builds`, `retries`, `human_interventions`, `tests_selected`, `tests_total`, `evidence_reused`. Without them cost cannot be reviewed. Review per wave; never trade verification away silently.

## Related
[ui-interaction-correctness.md](ui-interaction-correctness.md) • [persona-modes-and-constrained-runner.md](persona-modes-and-constrained-runner.md) • [test-layers-and-coverage.md](test-layers-and-coverage.md) • [hybrid-agentic-testing-methodology.md](hybrid-agentic-testing-methodology.md)

## Persona and acceptance evidence in the manifest
Each link carries `mode`: `api`, `ui`, `persona_api`, `persona_ui`, `owner`. An API-driven persona (L5) can prove data/API/integration behaviour but **never** a form, component or report surface (`V13`); a UI-driven persona or a trace-asserting headless test (L3) can. Independent verification is the `strength: independent` label (expected value from a rule or a read-only view); owner acceptance is only `owner_acceptance` {by, at, seen} on a VERIFIED capability. Findings feed the manifest through [persona-finding.schema.json](../assets/persona-finding.schema.json). Stage expectations come from [process-stage-decision-table.template.json](../assets/process-stage-decision-table.template.json) checked by `scripts/check_stage_decision_table.py`.

