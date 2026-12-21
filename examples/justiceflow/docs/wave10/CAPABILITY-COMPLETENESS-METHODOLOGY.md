# Capability completeness methodology (proposal)

Status: **proposal for owner approval.** Generic wording; nothing here is applied to a skill. Derived from the JusticeFlow record (`WAVE-10-RETROSPECTIVE.md`).

## 1. Principle

A rule is not a capability. A capability is something **a named role can do or see**, in a named place, with an outcome a second source can confirm. Completeness is measured on capabilities, per evidence layer, never on rules or components.

## 2. Capability register

One row per capability. Sources that must each produce rows: signed rules, wireframes and design docs, scenario catalogue, owner messages, legacy inventory (for replatforming), and every bean/component event.

| Field | Meaning |
|---|---|
| `cap_id` | stable id (`CAP-nn`) |
| `statement` | "Role R can do/see X in place P, giving outcome O" |
| `source_refs` | rule ids, wireframe section, scenario ids, owner message date |
| `surfaces` | which layers the claim touches: `data`, `api`, `form`, `component`, `report`, `integration` |
| `owner_role` / `bounded_context` | who it serves |
| `evidence` | per layer: test id, run id, commit, date, result |
| `status` | see section 3 |
| `blockers` | issue ids, owner decisions |

## 3. Statuses

| Status | Definition | Exit test |
|---|---|---|
| `NOT_STARTED` | no artifact exists | none |
| `PARTIAL` | at least one claimed surface is built, at least one is missing or unwired | register lists which surface |
| `IMPLEMENTED` | every claimed surface exists and is wired; tests incomplete | no layer test yet, or a test is a smoke test |
| `VERIFIED` | **every claimed surface** has a passing test that asserts the user-visible outcome, reproduced on the current commit | see section 4 |
| `BLOCKED` | cannot progress; names an issue or owner decision | blocker id required |
| `OWNER_ACCEPTED` | owner viewed the real client (desktop for UI capabilities) and signed | owner name, date, artefact seen |

Rules of the model:
- Status is the **minimum** across claimed surfaces. A UI capability with a DB pass is `IMPLEMENTED` or `PARTIAL`, never `VERIFIED`.
- `VERIFIED` expires: any change to a file listed in the capability's artifacts, or a shared helper it uses, resets it until re-tested.
- Headless evidence can reach `VERIFIED`. Only the owner can reach `OWNER_ACCEPTED`.
- Rule-level and capability-level status are kept separate: `rule status` (signed/proposed) is not `capability status`.

JusticeFlow example, before 7B: `CAP: Police officer sees investigation stage in RCC workspace` = `PARTIAL` (data+API existed as a Crown-only projection, bean existed, form not wired). `JF-XCTX-008` was `VERIFIED (Wave 4 DB)` at the same time.

```mermaid
stateDiagram-v2
  [*] --> NOT_STARTED
  NOT_STARTED --> PARTIAL: first surface built
  PARTIAL --> IMPLEMENTED: all surfaces wired
  IMPLEMENTED --> VERIFIED: every layer test asserts outcome
  VERIFIED --> IMPLEMENTED: artifact changed, test stale
  VERIFIED --> OWNER_ACCEPTED: owner signs on real client
  PARTIAL --> BLOCKED
  IMPLEMENTED --> BLOCKED
  BLOCKED --> PARTIAL: blocker cleared
```

## 4. Layered testing and what each layer may claim

| Layer | Tests | May claim | May NOT claim |
|---|---|---|---|
| L0 static | lint, compile, schema validity, name-to-test resolution | artifact is well formed | behaviour |
| L1 data and API | direct calls, negative and boundary, independent read-only view (e.g. JF_VERIFY) | rule enforced at the enforcement point | that any screen shows it |
| L2 component | class-level assertions, headless render | bean behaves in isolation | that a form feeds or consumes it |
| L3 form wiring | headless client drives real form; assert on a trace line per refresh; compare drawn state with API | screen shows and acts on authoritative data | looks acceptable |
| L4 journey | multi-role vertical slice through hand-offs | end-to-end outcome | usability |
| L5 persona simulation | LLM personas, tool-bounded, logged, adjudicated by reproduction | gaps nobody scripted | coverage |
| L6 owner acceptance | owner on real client | acceptance | nothing further |

Gates between layers:
1. **Name resolution (L0):** every acceptance test name in a rule resolves to a test that exists, and a rule tagged `ui` has an L3 or higher test. Phantom tests fail the build.
2. **Design-to-build diff (L0):** each wireframe/spec line maps to a capability row; a row with no built screen or no L3 test fails.
3. **Emit/handle pairing (L2/L3):** every bean event parameter has a form handler and an L3 click test asserting the downstream trace.
4. **Usability gate before L5:** visual (readable, unclipped), interaction (select, navigate, complete), outcome (authorized DB result). If a persona cannot operate the screen, its business result is invalid.
5. **Mutation safety (L3):** UI tests that change data must prove they act on the record they created, choose data dynamically from the API, and restore state.
6. **Component change gate:** a component refactor merges only after the L3 click regression passes.

```mermaid
flowchart TB
  S[Sources: rules, wireframes, scenarios,<br/>owner messages, legacy inventory] --> R[Capability register]
  R --> G0{L0 gates:<br/>names resolve,<br/>design diff}
  G0 --> L1[L1 data/API] --> L2[L2 component] --> L3[L3 form wiring]
  L3 --> U{Usability gate}
  U --> L4[L4 journey] --> L5[L5 persona sim]
  L5 -->|defect| T[test first, fix, regression]
  L5 --> L6[L6 owner acceptance]
  L6 --> A[(OWNER_ACCEPTED)]
```

## 5. Evidence rules

- Evidence is `{test id, command, commit, date, result, layer}`. A claim without a commit is `UNVERIFIED`.
- Smoke tests (launches, screenshot exists, no error) are L0. They may not be tagged as proving a rule.
- Counters (`51 of 54 proven`) are computed from the register by code, never typed.
- Prose claims about code ("no procedure creates X") need a grep or call-graph query attached.
- Unrun or uncompiled code is `WRITTEN`, not `IMPLEMENTED`.

## 6. Cost note

L3 headless runs cost about 4 min (subset) to 20 min (full). Keep a fast subset keyed to the capability changed, and run the full pass only as the gate.

## 7. Approval needed

This file proposes a method. Applying it means changes to `testing-oracle-forms-apps`, `building-oracle-forms-apps` and `manage_rules.py`; see `SKILL-GAP-ANALYSIS.md`. Not started.
