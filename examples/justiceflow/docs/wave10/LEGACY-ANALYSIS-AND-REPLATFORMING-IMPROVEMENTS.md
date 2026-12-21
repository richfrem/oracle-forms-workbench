# Legacy analysis and replatforming: behavioural-equivalence improvements

Status: **draft requirements, generic.** The `oracle-legacy-analysis` repo was not opened (owner rule), so nothing here says what those skills do or lack. These are requirements that the JusticeFlow build suggests any legacy analysis or replatforming method should meet. The owner should compare them against their own skills.

## 1. Why the retrospective matters to legacy work

JusticeFlow was built forward from rules. Legacy analysis works backward from artifacts. The same failure applies in reverse: **an inventory that lists every object can still miss a user-visible capability**, and a replacement that passes every data and API test can still lack a screen the old system had. The visualization gap is the forward form; the backward form is a reverse-engineered rule set with no screen-level behaviour in it.

## 2. Requirements for the analysis side

| # | Requirement | Reason (JusticeFlow evidence) |
|---|---|---|
| L1 | Output a **capability register** (role, place, outcome, source artifact), not only an object inventory and rule list. | A rule is not a capability (C1, C5). |
| L2 | Record each capability's **surface**: which forms, canvases, menus, items, triggers and reports the user touches, and what is displayed when. | The missing bar lived in the screen layer, invisible to a DB inventory. |
| L3 | Capture **display logic** as first-class: status-to-colour/label mappings, enabled/disabled item rules and their reasons, list ordering, default selections. | Role-gated buttons and `unknown` vs `todo` semantics were behaviour, not data. |
| L4 | Capture **navigation and context**: how a user reaches a screen, which role sees which menu entries, what happens on denial. | Static nav list vs role-derived tokens gap. |
| L5 | Separate **enforced** from **shown**. For each restriction, find the write path that enforces it and the read path that displays it, and note if only one exists. | JF-SCH-002 offered no slots but booked anywhere (F1). Same split as the access-control skill's "shown vs enforced". |
| L6 | Mark **evidence strength** per statement: read from code, observed at runtime, inferred, or owner-stated. Unknown stays `UNKNOWN`, never filled by plausibility. | `unknown` vs `todo`; confidence without coverage. |
| L7 | Include **negative and boundary behaviour**: what the old system refuses, with its message text, and what it silently ignores. | Uniform denial behaviour was a signed rule. |
| L8 | Extract **sequence and concurrency**: ordering of triggers, commit points, locks, idempotent replays. | Hand-offs, ADR-012 trusted context, race tests. |
| L9 | Run a **completeness probe by independent route**: sample capabilities from screen recordings or an operator walkthrough and check each appears in the register; report the miss rate. | Only an owner looking at the screen caught ISS-050. |

## 3. Requirements for the replatforming side

| # | Requirement |
|---|---|
| R1 | Define **behavioural equivalence** per capability: same inputs and role give the same outcome, the same visible state, the same denial. State the tolerance (wording, layout, timing) explicitly. |
| R2 | **Characterization tests from the legacy system first** (golden outputs per capability, per role), replayed against the new system. For unreachable legacy behaviour, mark `UNVERIFIABLE`, do not skip silently. |
| R3 | Use the layered model in `CAPABILITY-COMPLETENESS-METHODOLOGY.md`: a capability is `VERIFIED` only when every surface it claims is tested; screen parity needs L3 tests that drive the real client and assert on a trace, not a screenshot size. |
| R4 | A **design-to-build diff** against the legacy capability register, run in CI. A capability in the legacy register with no built screen and no test fails the gate. |
| R5 | **Differential persona simulation:** the same persona scenario against old and new, differences adjudicated as defect, accepted improvement, or legacy bug. Preserve the adjudication record. |
| R6 | **Blind benchmark discipline** (`docs/WAVE9_BENCHMARK_PLAN.md`, `docs/WAVE10_EVIDENCE_PLAN.md`): analysis agents get the fixture only, never ground truth; fixture and ground truth are hashed and pinned to a commit; scoring is by capability recall and precision, with a severity weight and a count of invented behaviours. |
| R7 | **Owner acceptance is per capability on the real client**, recorded with who and when. Headless equivalence is not acceptance. |
| R8 | **Data parity** and **audit parity** are separate gates: row counts and constraint behaviour; and which business events leave an audit record (ISS-045 shows this is easy to omit). |

## 4. Benchmark scoring sketch (for Part B, not executed)

| Measure | Definition |
|---|---|
| Capability recall | share of ground-truth capabilities found by the analysis |
| Capability precision | share of reported capabilities that exist |
| Surface recall | share of ground-truth screen behaviours (display logic, gating, navigation) found |
| Enforced-vs-shown accuracy | share of restrictions classified correctly |
| Invented behaviour count | claims with no ground-truth basis |
| Unknowns declared | count of `UNKNOWN` correctly left open |

JusticeFlow ground truth for these: `rules/`, `docs/traceability.json`, `docs/domain-completeness.json`, `docs/DECISIONS.md`, `docs/AGENCY_WORKFLOW_STATE_MAP.md`, and the test evidence. The capability register proposed here would be the missing screen-level ground truth.

## 5. Open items

- Whether the benchmark fixture lives outside `examples/justiceflow` (evidence plan question 4).
- Written owner approval is still required before anything opens `oracle-legacy-analysis`.
- None of this has been applied or tested.
