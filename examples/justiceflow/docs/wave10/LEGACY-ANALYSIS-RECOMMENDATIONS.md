# Wave G: actionable recommendations for the oracle-legacy-analysis plugin

Read-only review (owner-authorized 2026-12-21) of `jag-legacy-oracle-plugins/plugins/oracle-legacy-analysis`, done by a subagent; nothing in that repo was modified and no file was copied. Paths are relative to `.apm/skills/`. "Observed" = read by the reviewer; the reviewer did not open most script bodies (see end). Hypotheses are marked.

**Already strong:** typed dependency contract (`tracing-relationships`: counted/membership/requires_source_review), v2 node with facts/inferences/unknowns/provenance (`summarizing-code-objects`), enforced-vs-shown evidence classes (`analyzing-access-control/references/access-evidence-map.md`), human overrides with stale detection (`reconciling-human-overrides`), three-tier trust model code/human/AI (`composing-legacy-ontologies/references/trust-model.md`).
**Missing (hypothesis, no match for "capabilit"):** a capability unit, ordered evidence strength, per-operation enforcement matrix, state-machine/side-effect/transaction fields in workflows, intended-vs-implemented records, equivalence dispositions.

| Id | Target | Gap | Change | Cx | Pri |
|---|---|---|---|---|---|
| LA-01 | `extracting-business-knowledge/assets/schemas/` (new `capability.schema.json`) | rules and workflows have free-text Roles only | CAP record: id, role, place, outcome, surfaces, br_ids, bw_ids, evidence, status; `capabilities[]` in the v2 node | M | P1 |
| LA-02 | `business_rules_inventory_manager.py` and workflows manager | no role x outcome matrix | `capabilities` subcommand joining access-control role inventory with BR/BW roles; report roles with screens but no capability | M | P1 |
| LA-03 | `summarizing-code-objects` `v2_schema.py`, `node-v2.schema.json` | cite has `verified` boolean, no ordered strength | add `strength` (extracted / source-checked / independent / expert) and `claim_state` (confirmed / inferred / conflicting / unknown), defaulted so old nodes validate | M | P1 |
| LA-04 | `analyzing-access-control` `access_rules.py` | no per-operation matrix | restriction x operation (read/write/list/report/export) x layer verdict enforced / shown-only / unknown / conflict; flag a restriction enforced on one operation but not its sibling (the JusticeFlow availability defect) | M | P1 |
| LA-05 | `extracting-business-knowledge` workflow template | steps and roles only | require state table (state, event, guard, next, actor), side effects, transaction boundary; check COMMIT-bearing triggers map to a boundary | M | P1 |
| LA-07 | `publishing-code-map` `code_map_data.py`, `validate_data.py` | no manifest-shaped export | `export_capability_manifest.py` emitting the Workbench manifest fields below | M | P1 |
| LA-06 | `tracing-relationships` contract | predicates for commits, guards, UI gating unverified | add `commits-transaction`, `enforces-guard`, `shows-ui-element` (source-reviewed) and a `surface` tag per edge | M | P2 |
| LA-08 | `reconciling-human-overrides` schema | no intended/implemented kind | `kind` intended/implemented/defect plus `disposition` equivalent / intentionally-changed / missing / not-applicable / unverified / blocked | S | P2 |
| LA-09 | `composing-legacy-ontologies` `semantic_qa.py` | code-vs-expert differences not aggregated | per-capability table of code evidence, expert evidence, disagreement; counts of confirmed/inferred/conflicting/unknown | S | P2 |
| LA-10 | `orchestrating-legacy-analysis` gates | gates count objects | gate G7C: every role has a capability; no CAP stays unknown without an owner decision | S | P2 |
| LA-11 | equivalence contract | none | reuse CAP + disposition; a compare script lists unmatched CAPs between legacy and new manifests; no new skill | L | P3 |

## Interface to the Workbench manifest
`testing-oracle-forms-apps/assets/capability-manifest.schema.json` fields map as follows: capability id (new CAP ids referencing BR/BW ids), `surfaces` (LA-06 adds api/component), links with `strength`+`layer` (LA-03, LA-06), evidence `commit`/hash (plugin has per-file `source_hash` and a phase-7 baseline run id; add a revision), defects (LA-08), intended vs implemented (`trust-model.md` today, field via LA-08).

## Not verified by the reviewer
Script bodies beyond `relationship_evidence.py` and the contract JSON; `node-v2.schema.json`; evals; whether Forms trigger/commit extraction is deterministic. No tests were run. Implementation in that repo is **not** part of this change and needs the owner's approval for a write.
