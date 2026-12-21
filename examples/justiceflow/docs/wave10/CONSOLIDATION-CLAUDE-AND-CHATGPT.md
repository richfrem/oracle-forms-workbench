# Wave 10 consolidation: Claude and ChatGPT reviews

Status: **proposal for owner decision. Nothing implemented, no skill modified, no regression run.**
Sources: Claude review (`WAVE-10-RETROSPECTIVE.md` and addenda, commit `0285012`) and the ChatGPT review pasted by the owner on 2026-12-21. ChatGPT states it read 16 files at `af4ee61` and that its conversation already held some of Claude's preliminary findings, so it is not fully blind. I read it only after my review was final.
Three ChatGPT source-level claims were checked against the repo before use (section 4).

## 1. Where the reviews agree (high confidence)

| Finding | Claude | ChatGPT |
|---|---|---|
| Wireframe §3.1 required a police bar; DB evidence was read as UI proof | C1, C5 | 1.1, 1.2 |
| Wave 5 FSAL pass (shot >10 KB, FORM_START, jars, no FRM-) is a smoke test promoted to rule proof | C3 | 1.3 |
| Persona simulation found real defects the suites missed (PSIM-1, PSIM-2), but was API-only | section 4 | 2 F-03, F-04, 3 |
| Bean event emitted but not consumed (ISS-053) | F4 | F-01 |
| Seeded records hid missing creation/hand-off paths (CAP-10/11) | F2 | F-02 |
| Layered testing; each layer claims only what it proves | L0-L6 | layer table |
| Capability register with many-to-many links, not one named test per rule | methodology | 5.2 |
| Change-aware selection with evidence reuse only when fingerprints match; 4 vs 20 min | section 4 | 7 |
| Patch ownership check (SB-002) | SIB-010 | GPT-011 |
| Disabled/clipping/actual-client usability not provable headless | SIB-011, 012 | GPT-009 |
| Legacy analysis must recover capabilities, not just an inventory; replatforming needs equivalence contracts | LEGACY doc | sections 8, 9 |
| Do not run more JusticeFlow regression; JusticeFlow should be frozen as a benchmark | owner rule | 1 |

## 2. Unique to ChatGPT (adopt, after checking)

| Item | Why it matters | Verified |
|---|---|---|
| **Shared journey widget and per-context bars are different capabilities** that the rule JF-XCTX-008 merged | Explains the owner's expectation gap (my C6 was vaguer) | wording in rule vs wireframes: yes |
| **`OWNER_ACCEPTED` collides**: rules use it for approved requirements, my status model uses it for accepted implementation | Real naming conflict I missed | traceability.json uses it for rules: yes |
| **Separate status dimensions** (requirement approval, implementation, verification, deployment, owner acceptance, blockers, exceptions) rather than one flat status | Refines my "minimum across surfaces" | design choice, see section 3 |
| **Test-harness weaknesses** F-05 (`judge_bars` does not pin the exact selected key per action; no Crown bar run) and F-06 (`wait_for` reads the accumulated trace, so an older marker can satisfy a later wait) | New, concrete, fixable | **confirmed in source** (section 4) |
| **Checkpoint contradictions** F-07 | Handoff reliability | **confirmed** |
| Three-model legacy analysis (technical dependency, business behaviour, capability/evidence) with deterministic extraction first, AI only for interpretation | Clear architecture for the legacy skills | design, not testable here |
| **Answer key must separate intended from implemented behaviour** | Prevents penalising an analysis that correctly finds a missing capability | good; applies to Wave 9 plan |
| Migration acceptance categories: Equivalent, Intentionally changed, Not applicable, Missing, Unverified, Blocked | Replatforming vocabulary | design |
| Interaction-contract template (producer, consumer, payload, authorized action) | Operationalises SIB-014 | design |
| One Police-to-Crown-to-Court slice is enough for a first APEX experiment | Scope control | design |
| Classify open items: signed-rule violation / missing approved capability / proposed requirement / accepted limitation (GPT-014) | Stops owner questions (ISS-058/059) being counted as defects | design |
| Require a business slice created through normal entry points before seeded tests count (GPT-004) | Generalises F2 | design |

## 3. Unique to Claude (keep)

- Quantified and classified the 64 unresolved test names (broken links, not proven missing; layer mismatch for `JF-SEC-013`; weak DB test behind `JF-XCTX-008`). ChatGPT explicitly could not.
- Eight-level claim vocabulary (compile, render, interaction, DB enforcement, workflow completeness, role usability, independent outcome, acceptance).
- Validator checks V01-V12, coverage manifest schema, fixture list, `strength` (smoke / asserts / independent).
- Run-ledger gap: no elapsed, tokens, retries or interventions recorded; cost cannot currently be measured.
- Design-to-build diff from wireframes; phantom acceptance-test lint; rule-to-enforcement-point map; deployed-vs-source drift check; dependency/impact graph.

## 4. Verification of ChatGPT's source claims

| Claim | Result |
|---|---|
| F-05: no dedicated Crown bar interaction run | **True.** `RUNS` has `bar_police`, `bar_inbox`, `bar_files` only (`tests/test_wave6_interactive.py:109-111`). Crown is covered only by the Wave 5/6 launch runs. `judge_bars` exactness not re-read in full; treat as plausible. |
| F-06: `wait_for` evaluates the whole accumulated trace | **True** (`wait_for(pred, timeout)` calls `pred(trace())`, no offset). A per-action offset or sequence number is absent. Runtime false pass not reproduced; **hypothesis**. |
| F-07: checkpoint and map contradict final state | **True.** `wave-7b.json` still says `"remote": "nothing pushed or merged"`, "ui 4/4 before the reserve_slot change (rerun pending)", and the `process_bar_forms` block says UI was SKIPPED; `AGENCY_WORKFLOW_STATE_MAP.md` ends "Not done: placing the bars on the forms". **My own 7B edits left these stale.** |

## 5. Conflicts and how to resolve them

| Topic | Claude | ChatGPT | Proposed resolution (owner to decide) |
|---|---|---|---|
| Status model | One status = minimum across claimed surfaces | Several independent dimensions; flat status cannot represent all combinations | **Adopt both:** store dimensions (requirement approval, implementation, verification per layer, deployment, owner acceptance, blockers, exceptions); *derive* the six-value report status from them. Rename the rules-file value (`OWNER_ACCEPTED` for requirements) to `REQUIREMENT_APPROVED` in new tooling and map the old value. |
| Name of artifacts | `coverage-manifest`, validator V01-V12 | `capability-manifest`, `test-evidence`, `validate_capability_coverage.py`, `select_regression_tests.py`, etc. | **One manifest** (`capability-manifest`, containing links and evidence) and **one validator** (`validate_capability_coverage.py`). Selection and checkpoint checks are modes or sibling scripts of the same package, not separate abstractions. Names only; extend existing `manage_rules.py` first. |
| Dependency graph | SIB-031 | dependency map inside selection | One graph format shared by selection, impact review and legacy dependency mapping. |
| Cost model | ledger fields, tiers | fingerprints, escalation rules | One cost model: ledger fields + fingerprints + trigger list. |
| Extent of new scripts | many | "extend existing; avoid building all at once" | Agreed: start with the smallest set (section 6). |

## 6. Consolidated priority (proposal)

Order is by benefit across future projects and by dependency. Items map Claude ids (SIB) and ChatGPT ids (GPT).

| Wave | Deliver | SIB / GPT | Why first |
|---|---|---|---|
| A | Shared model: capability manifest schema, evidence strength, status dimensions, claim vocabulary, requirement-vs-implementation naming | 021, 023, 024, 001 / 001, 002 | everything else reads it |
| B | Validator (phantom tests, layer mismatch, smoke-as-proof, stale evidence, unsupported acceptance) with fixtures; checkpoint consistency mode | 022, 003 / 002, 010 | cheap, deterministic, catches the original miss |
| C | Interaction correctness: fresh trace boundaries, expected identity per action, mutation safety, bean event contract, Crown bar run | 005, 014, 036, 037 / 003, 006 | closes F-05, F-06, F-01 |
| D | Build-side practice: design-to-build diff, stage-area template, seed-vs-created slice rule, issue classification, patch ownership, drift check | 008, 009, 010, 029, 032, 038 / 004, 007, 011, 014 | prevents the omission |
| E | Cost-aware orchestration: ledger fields, dependency graph, selection, trigger list | 025, 026, 027, 031, 034 / 005 | needs A, B and the graph |
| F | Persona rules: API vs UI mode, constrained runner, usability gate | 004, 007, 028 / 008 | already partly proven |
| G | Legacy analysis and replatforming: capability discovery, three-model design, intended-vs-implemented answer key, equivalence contract and categories, one-slice APEX pilot | 020, 033, 035, 039, 040 / 012, 013 | needs the shared model; **owner must first approve opening the legacy repo** |
| H | Actual-client usability, clipping check | 012, 016 / 009 | independent, lower urgency |

Suggested stopping rule: after wave B, measure on JusticeFlow (static only) whether the validator flags `JF-XCTX-008` and `JF-SEC-013` and what it costs, before building more.

## 7. Decisions needed from the owner

1. Approve the **status model** (dimensions plus derived six statuses) and the **rename** of the rule-approval value for new tooling.
2. Approve **one manifest, one validator, one graph, one cost model**, and the wave order A-H (or choose a subset).
3. Approve fixing the **stale checkpoint and state-map text** now (docs only). This is my own omission; no test needed.
4. Whether wave G may open `oracle-legacy-analysis`, and in what form (written approval).
5. Whether ChatGPT's backlog ids (`GPT-W10-*`) stay as provenance tags in the merged backlog (proposed: yes, as `sources`).
6. Whether to push `docs/justiceflow-wave10-retrospective` and open a PR.

## 8. Uncertainty
- ChatGPT could not see skill source or raw results; I could not see the legacy skills. Neither review tested anything at runtime.
- F-06 and the exactness of `judge_bars` are static observations, not reproduced.
- Priorities are judgement, not measurement.
