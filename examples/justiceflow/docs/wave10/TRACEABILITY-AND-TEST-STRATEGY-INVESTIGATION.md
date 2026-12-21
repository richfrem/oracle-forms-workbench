# Wave 10 addendum: coverage discrepancy, methodology failure, validator and test strategy

Status: **Claude review, time-boxed, static analysis only.** No test was run or written, no full regression, no skill modified. Method: scripted cross-reference of `rules/justiceflow-rules.json` against `tests/*.py`, then hand sampling. Per-reference data: `unresolved-test-references.csv` (64 rows). Uncertainty is recorded, not chased.

Labels: **[D]** demonstrated from the repo, **[H]** hypothesis.

## 1. The 64 unresolved test references

### 1.1 Method and a correction
127 named non-scenario acceptance tests appear in the rules file. 64 are not found by name in `tests/*.py`. The retrospective said "64 missing". **That wording is withdrawn: a name that does not resolve is a broken link, not proof the behaviour is untested.** The real link between rules and tests is a rule-id tag inside the test (102 `@test(name, [rule ids])` registrations in 26 test files), and the rules file's names were never synchronised with it. [D]

Each reference was classified by (a) whether any test tags the rule id, (b) which suite and layer the tags sit in, (c) hand sampling. The tag check proves a **link**, not **adequacy**; adequacy was assessed only for the samples.

### 1.2 Result

| Class | Count | Meaning | Confidence |
|---|---:|---|---|
| Linked: rule tagged by a test in the claimed layer, name differs | 51 `db_*` | Renamed, relocated or partial. Adequacy not assessed beyond samples. | link [D]; adequacy [H] |
| UI claim, tagged only by a DB test | 2 (`JF-SEC-013`) | **Layer mismatch.** DB denies a forged action; the form-side malformed-event check is not tested. Partial. | [D] |
| UI claim, tagged by UI suites | 4 (`JF-UI-001..004`) | Covered by other suites. `JF-UI-003` is already PARTIAL and `JF-UI-004` PROPOSED in traceability, so those two are consistent, not stale. | link [D] |
| UI claim `JF-XCTX-008` | 1 | Tagged by one DB test and one smoke FSAL run. See 1.3. | [D] |
| Ops / static / report | 4 | `JF-OPS-001` (2): tagged only by API suites, install evidence is recorded in traceability as `install.sh exit 0` (manual/run evidence, not a test). `JF-SEC-015 static_no_secrets_scan`: tagged DB test. `JF-RPT-001 rpt_runtime_if_available`: conditional by its name; 7B `reports/run_reports.py` 6/6 is later evidence. | [D]/[H] |
| No test references the rule | 2 (`JF-OPS-002`) | **Missing**, but the rule is `PROPOSED`, so this is expected (unaccepted requirement), not a defect. | [D] |
| Obsolete requirement | 0 confirmed | None shown obsolete. | [H] none seen |
| Needs owner or manual verification | at least `JF-UI-003`, `JF-OPS-001` | Visual and install claims. | [D] |

Hand sample of five `db_*`/`ui_*` references:

| Rule | Named test | Tagged tests found | Verdict |
|---|---|---|---|
| `JF-SCH-001` | `db_schedule_concurrent_race` | `db_scheduling_overlap_adjacent_holiday_reschedule` plus a `concurrency_tests.py` race | **Relocated** to the concurrency suite |
| `JF-DOC-001` | `db_document_immutability_and_hash` | `db_document_mime_and_size_bounds`; chain digest checks sit in `synthetic_docs.py`/`w7_lib.py` | **Partial**, split across suites |
| `JF-SEC-006` | `db_concurrent_revocation_barrier` | `db_expired_grant_denied` and membership tests | **Partial / unconfirmed**: barrier not located by name |
| `JF-REG-001` | `db_registry_idempotent` | `db_registry_projection_and_clarification` | **Partial** |
| `JF-SEC-013` | `ui_malformed_pjc_event_rejected` | `db_forged_ui_action_denied` | **Layer mismatch** |

Sample reading: 1 of 5 relocated, 4 of 5 partial or mismatched. **[H]** Applied to the 51 linked references this suggests most are partial rather than fully covered, but five samples is not a measurement. Recorded as uncertain; a full adequacy pass is the validator's job (section 3), not a manual one.

### 1.3 The key case, `JF-XCTX-008`
Its tagged DB test `db_bounded_context_workspace_and_journey` (tagged with eight rules at once) calls `get_case_workspace('JF-DEMO-001')` as a Crown user and passes if no exception is raised (`OK:ctx=.. stages=..` printed, never compared to an expected value), then runs an alternative-task create/complete. It does not test the police or court contexts, the `unknown` state, or released-milestones-only projection. The FSAL tag is the smoke run described in the retrospective. So the rule's status `VERIFIED (Wave 4 DB)` rested on "a procedure ran without error" plus "a form launched". [D]

### 1.4 What the discrepancy tells us
- Test names in the rules file were aspirational labels, written before tests, never reconciled. [D]
- An eight-rules-to-one-test tag proves nothing about each rule. The many-to-many mapping exists but carries no strength: no field says "asserts the outcome" or "only runs". [D]
- Existing evidence strings ("98/98 PASS") count tests, not rules or capabilities. [D]

## 2. Why successful regression coexisted with missing capabilities

Eight different things were all reported as "passing". Each is a different claim:

| Level | What a pass establishes | What JusticeFlow had | What it cannot show |
|---|---|---|---|
| 1 Compilation | source is well formed | `.fmx` builds, 0 invalid objects, XSD valid | anything about behaviour |
| 2 Rendering | a form launches and draws | Wave 5 FSAL: screenshot >10 KB, `FORM_START`, no `FRM-` error | that the right elements exist or are right |
| 3 Functional interaction | clicks and keys cause the intended effect | none until 7B (`calendar_cycle`, `bar_*`, trace-asserting Robot) | that the capability set is complete |
| 4 Database rule enforcement | the API refuses and permits correctly | 98/98 DB tests, VPD oracle 45/45 | what any screen shows; also missed `reserve_slot` (PSIM-2) when tests used the offer list |
| 5 Business workflow completeness | every step of a role's journey exists and connects | hand-offs found unwired at takeover (CAP-10/11); only the 7A slice (9/9) approached it | tested capabilities were the ones someone listed |
| 6 Role-specific usability | a role can operate it without help | none; disabled buttons confused the owner twice; clipping seen only on Retina | headless pass |
| 7 Independent outcome verification | a second source (JF_VERIFY view, trace vs API) confirms | partial: 7A verifier, 7B `judge_bars` | only where built |
| 8 Owner acceptance | the owner accepts on the real client | none claimed | everything else |

All eight statuses were compressed into one word, `VERIFIED`, with a suffix naming the wave. [D] A green run at levels 1, 2 and 4 is an honest result and says nothing about level 5. [D]

### 2.1 Where the skills failed to separate the levels
| Skill | Failure | Evidence |
|---|---|---|
| `testing-oracle-forms-apps` | Rule status is one scalar; `manage_rules.py report` counts any tagged test as proof ("51 of 54"; a PARTIAL counted). No distinction between smoke and assertion runs. No capability concept. | `TAKEOVER_STATUS.md`; rules JSON |
| `building-oracle-forms-apps` | Rules-first workflow starts from rules, not from user capabilities or wireframes. No design-to-build diff. | wireframe 3.1 vs `w6_police.py` |
| `building-forms-java-components` | Component "verified" by its own unit test is listed as verified in `SKILL_COVERAGE.md`; wiring and event handling not part of done. | ISS-053, `SKILL_COVERAGE.md` |
| `compiling-and-running-oracle-forms` | Offers FSAL launch as proof of "runs live", without a content assertion pattern (added in 7B only). | `test_wave5_fsal.py` |

### 2.2 Could earlier gates have caught it?
| Gate | Would it have caught the missing bars? |
|---|---|
| Wave 1 rule sign-off | Possibly, if the owner had been shown a capability list ("police sees stage in workspace") instead of 54 rule statements. [H] |
| Wave 4 DB gate | No. Wrong layer. |
| Wave 5 FSAL gate | Yes if it had asserted bar content per workspace; it asserted launch only. [D] |
| Wave 6 completeness audit (`DOMAIN_COMPLETENESS.md`) | Partly: it audited **API and entity** coverage and found unwired hand-offs, but it was a data-and-API completeness check; screens were out of its frame. It was the best gate the project had and it still did not list "stage visualization per context". [D] |
| A design-to-build diff (not present) | Yes: wireframe 3.1 names the police bar. [D, by inspection] |
| Persona simulation | Would have, with a UI-driving persona; the 7B personas were API-only. [D] |

## 3. Proposed deterministic traceability validator

Target: `testing-oracle-forms-apps`, as a stdlib-only script plus a schema. **Proposal only.**

### 3.1 Inputs
One **coverage manifest** (`coverage-manifest.json`, schema in `coverage-manifest.schema.json`, same folder) referencing, not replacing, existing sources: capabilities, rules, acceptance criteria, personas/scenarios, artifacts, tests, evidence runs, defects/exceptions.

### 3.2 Mapping model
- Many-to-many via `links`: `{capability, rule?, acceptance?, scenario?, test, strength, layer}`.
- No requirement needs a uniquely named test. A test may cover many requirements, a requirement many tests.
- `strength` is explicit: `smoke` (runs, launches, renders), `asserts` (asserts the outcome), `independent` (expected value from a source other than the code under test).
- `layer` uses L0..L6 from `CAPABILITY-COMPLETENESS-METHODOLOGY.md`.

### 3.3 Checks
| Id | Check | Severity | Would have caught |
|---|---|---|---|
| V01 | every reference resolves (rule, test, artifact path, scenario, persona, defect) | error | phantom `ui_shared_journey_unknown_state`; non-existent artifact paths in traceability |
| V02 | duplicate ids | error | |
| V03 | orphan test (links to nothing) and orphan requirement (no link) | warn / error by priority | |
| V04 | capability claims surface S but has no link with layer matching S | error | police/court bar: UI surface, DB-only evidence |
| V05 | link `strength: smoke` counted toward a `VERIFIED` claim | error | Wave 5 FSAL tag |
| V06 | `VERIFIED` without an evidence run on the current commit for each layer, or evidence older than a changed artifact (stale) | error | |
| V07 | `OWNER_ACCEPTED` without owner, date, artefact seen; or claimed for a UI capability from headless evidence only | error | |
| V08 | one test linked to more than N requirements (default 5) with `strength: asserts` | warn | the eight-rule DB test |
| V09 | requirement `PROPOSED` is not required to have tests, but must not be reported as proven | error | "51 proven" overstatement |
| V10 | open defect or exception attached to a capability that claims `VERIFIED` | error | |
| V11 | bean/component event without handler link (optional, from component catalogue) | warn | ISS-053 |
| V12 | wireframe/spec item without capability row (when a spec index is supplied) | error | design-to-build diff |

### 3.4 Reporting
Machine-readable `coverage-report.json` (per capability: status computed, missing layers, findings) and a one-page Markdown table. Counters are computed, never typed. Exit code non-zero on any error. A `--changed-since <commit>` mode lists capabilities whose artifacts changed (feeds section 4).

### 3.5 Regression fixtures for the validator itself
Each check gets a minimal manifest that must fail and one that must pass: phantom test; DB-only UI capability; smoke counted as proof; stale evidence after artifact change; duplicate id; orphan test; owner acceptance without a signature; many-to-many valid case; many-to-one test legitimately shared; proposed requirement without tests (must pass, must not count as proven). About 20 fixtures, stdlib `unittest`, under a few seconds.

### 3.6 Assessment
Value high, cost modest: the data already exists (rule-id tags, `@test` registrations, traceability JSON) and a first version is mostly a join. Risk: the manifest is a new artifact that can rot; mitigate by **generating** the links from tags and the rules file, and keeping only `strength`, `layer` and acceptance in the hand-edited part. Check V04 depends on declaring `surfaces` per capability, which is the part that needs a human (or the design-to-build step).

## 4. Testing efficiency

### 4.1 Observed cost [D]
- One full `orchestrate.sh ui` run is about 20 min and its log appears only at the end; the interactive suite alone is about 10 min. The 5-run subset takes about 4 min.
- In 7B the gate was run after each material change; the PR #95 component refactor needed two builds and a repair of a seed booking.
- Fixture-state coupling forced repeated fixes (ISS-028, ISS-044).
- The run ledger records `event_id, wave, driver, kind, timestamp, evidence_path, notes` and **no elapsed time, tokens, retries or interventions** (17 entries). Cost cannot currently be measured from the record.

No claim is made about total hours or tokens spent: the record does not contain them.

### 4.2 Layered, change-aware strategy
| Tier | Content | When | Typical cost |
|---|---|---|---|
| 1 | Static: compile, lint, schema, **traceability validator** | every change | seconds |
| 2 | Isolated unit and component tests | the component or package touched | seconds to a minute |
| 3 | Targeted headless FSAL interaction | capabilities whose artifacts changed (`--changed-since`) plus a fixed smoke | about 4 min |
| 4 | Cross-component integration (API journeys, slice) | change touches shared helpers, hand-offs, VPD, trusted contexts | minutes |
| 5 | Full milestone regression | see 4.4 | about 20 min |
| 6 | Bounded generative persona simulation with independent verification | milestone, after usability gate | about 1 min and 60k tokens per persona |

### 4.3 Reuse without weakening
- **Dependency-based selection:** manifest links artifact to test; a change selects the tests linked to it plus tests linked through shared artifacts (finalizer, `jf_common`, a bean).
- **Evidence reuse** is allowed only when the evidence record carries the commit and a hash of the linked artifacts and none changed. Otherwise it is stale (V06).
- **Fixture reuse:** per-run tags, dynamic data from the API, restore state; a fixture that mutates seed rows needs the PR #97 guard.
- **No silent downgrade:** the report prints which tier ran and which capabilities were **not** re-verified. A capability not re-verified keeps its previous status only until a gating event.

### 4.4 Conditions that require full regression (proposal)
Shared helper or finalizer changed; component refactor merged; schema, VPD or trusted-context change; build/deploy tooling changed; before any `OWNER_ACCEPTED` request; before merge of a milestone; after a failed targeted run whose cause is not isolated.

### 4.5 Measure
Extend each ledger entry with: `elapsed_s`, `tier`, `tokens_in/out` where known, `builds`, `retries`, `human_interventions` (type), `tests_selected/total`, `evidence_reused`. Review per wave. [H] Expected effect: most iterations use tiers 1-3.

## 5. Generalising beyond JusticeFlow

| Use | Benefit |
|---|---|
| New Forms apps | the capability register forces "what can each role do and see" before build; the validator turns wireframes and rules into gates; fewer late discoveries. |
| Enhancing legacy apps | change-aware selection limits re-testing; characterization tests record current behaviour before change. |
| Reverse engineering | register of capabilities with surfaces and evidence strength (see `LEGACY-ANALYSIS-AND-REPLATFORMING-IMPROVEMENTS.md`); `UNKNOWN` stays visible. |
| Replatforming to APEX or others | each legacy capability is a row that needs a verified equivalent on every surface; unmatched rows block. |
| Behavioural equivalence | same manifest drives differential persona runs; strength `independent` for expected values from the legacy system. |

### Diagrams

```mermaid
flowchart LR
  subgraph Sources
    W[Wireframes / specs]
    RU[Signed rules]
    SC[Scenarios / personas]
    OW[Owner messages]
    LG[Legacy inventory]
  end
  W & RU & SC & OW & LG --> CAP[Capabilities<br/>role, place, outcome, surfaces]
  CAP --> LK[Links many-to-many<br/>layer + strength]
  RU --> AC[Acceptance criteria] --> LK
  LK --> T[Tests / persona runs]
  T --> EV[Evidence: commit, hash, result]
  EV --> VAL{{Validator V01-V12}}
  DEF[Defects / exceptions] --> VAL
  VAL --> ST[Computed status<br/>NOT_STARTED..OWNER_ACCEPTED]
```

```mermaid
flowchart TB
  C[Capability claims surfaces S1..Sn] --> Q{each surface has a link<br/>strength >= asserts<br/>on current commit?}
  Q -- no --> P[PARTIAL / IMPLEMENTED]
  Q -- yes --> I{independent expected value<br/>for outcome layers?}
  I -- no --> P2[IMPLEMENTED]
  I -- yes --> V[VERIFIED]
  V --> O{owner signed on real client?}
  O -- yes --> A[OWNER_ACCEPTED]
  O -- no --> V
```

```mermaid
flowchart LR
  CH[Change] --> D[Diff -> artifacts]
  D --> S[Select via manifest links<br/>+ shared helpers]
  S --> T1[Tier 1 static + validator]
  T1 --> T2[Tier 2 unit/component]
  T2 --> T3[Tier 3 targeted FSAL]
  T3 --> G{full-regression trigger?}
  G -- yes --> T5[Tier 5 full] --> T4
  G -- no --> T4[Tier 4 integration if shared code]
  T4 --> LED[Ledger: elapsed, tier, retries, reuse]
  LED --> M{milestone?}
  M -- yes --> T6[Tier 6 persona sim + usability gate]
```

## 6. Recommendations

Every item below is in `SKILL-IMPROVEMENT-BACKLOG.json` with evidence, root cause, skill, change, benefit, complexity, validation, priority and kind (demonstrated or hypothesis). New items: SIB-021 to SIB-028. Summary:

| Id | Kind | Title | Priority |
|---|---|---|---|
| SIB-021 | demonstrated | Coverage manifest and schema | P1 |
| SIB-022 | demonstrated | Traceability validator V01-V12 with fixtures | P1 |
| SIB-023 | demonstrated | Evidence strength (smoke / asserts / independent) | P1 |
| SIB-024 | demonstrated | Eight-level claim vocabulary in reports and skills | P1 |
| SIB-025 | hypothesis | Change-aware test selection and evidence reuse rules | P2 |
| SIB-026 | demonstrated | Run ledger cost fields | P2 |
| SIB-027 | demonstrated | Full-regression trigger list | P2 |
| SIB-028 | hypothesis | UI-driving persona mode with independent verification | P3 |

## 7. Limits
- Static analysis; no test execution. Tag links are by string match of rule ids, which can over-link (a rule id mentioned in a docstring) or under-link.
- Adequacy assessed for five samples and `JF-XCTX-008` only.
- Efficiency figures are the few durations recorded in session notes; no token or hour totals exist in the record.
- Hypotheses (H) are not findings. Nothing has been approved or applied.
