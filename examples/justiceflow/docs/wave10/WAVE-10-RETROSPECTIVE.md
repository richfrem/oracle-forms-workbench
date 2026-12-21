# Wave 10 retrospective: Business Capability Completeness

Status: **Claude independent review, draft for owner.** Written from the repository record only. The ChatGPT review has not been read (see `CHATGPT-REVIEW-PROMPT.md`). No source skill was modified. Nothing here is owner-accepted.
Evidence base: repo at `af4ee61` (`main`), `examples/justiceflow` only. The `oracle-legacy-analysis` repo was not opened.

## 1. The question

The owner asked why a visible police and court workflow visualization was missing from the delivered app when every validation gate was green. Wave 7B added the bars (ISS-050) after the owner noticed by eye that only the Crown workspace had one.

## 2. Short answer

The gates measured the wrong thing at the wrong layer, and nothing compared the **design promise** with the **built screen**.

| # | Cause | Evidence |
|---|---|---|
| C1 | **One scalar status mixed layers.** Traceability says `VERIFIED (Wave 4 DB)` for 46 of 54 rules, including `JF-XCTX-008`, a rule whose subject is what a user sees. A DB pass was read as "done". | `docs/traceability.json`; `docs/TRACEABILITY.md:75` |
| C2 | **The named UI test never existed.** The rule's acceptance lists `ui_shared_journey_unknown_state`. The string appears only in `rules/justiceflow-rules.json`. A DB test (`db_bounded_context_workspace_and_journey`) is tagged with the rule id. Of 127 non-scenario acceptance test names in the rules file, 64 do not resolve by name in `tests/*.py`. **That is a broken link, not proof of no test**: see `TRACEABILITY-AND-TEST-STRATEGY-INVESTIGATION.md` (51 linked by rule-id tag, 2 layer mismatches, 2 proposed-rule gaps, rest cross-suite or partial; adequacy unassessed beyond samples). | grep over `tests/`; `tests/db_tests.py:890` |
| C3 | **The "live" UI check was a smoke test.** `test_wave5_fsal.py` passes when the screenshot is over 10 KB, `FORM_START` is in the trace, the jars loaded and no `FRM-` error appeared. It tags `JF-XCTX-008` on the Crown case form only. It never asserts what the bar shows. | `tests/test_wave5_fsal.py:336-340` |
| C4 | **The "ui" field carries no signal.** All 54 rules have a `ui` clause, only 6 have `stages: ui`. A field that is always filled cannot flag which rules need a screen test. | rules JSON |
| C5 | **Design promise had no downstream owner.** `UI_WIREFRAMES.md` §3.1 specifies a police `ProcessBar` chevron; §3.2 two Crown chevrons; §3.3 court has none. No artifact turned wireframe lines into checkable capabilities, so the police form (`w6_police.py`) shipped without the bar and the court side was never specified. | `docs/UI_WIREFRAMES.md:62-76` |
| C6 | **Requirement ambiguity.** The rule describes a "Shared Case Journey widget" (authorized projection). The owner's mental model was a per-context workflow bar in each workspace. Both were reasonable; no one asked "where does the user see progress in each context?". | rule text vs owner reports |
| C7 | **Component existed, so the capability looked done.** The generic bean was built, previewed and listed `VERIFIED` in `SKILL_COVERAGE.md` (31/31 assertions on the Java class). A component passing its own unit test says nothing about being wired into a form. | `docs/SKILL_COVERAGE.md` |
| C8 | **Only the owner's eyes closed the gap.** No automated check enumerated "every workspace shows its stage". The headless harness that now does (`bar_police`, `bar_inbox`, `bar_files`, plus a trace line per draw) was built in 7B. | `tests/test_wave6_interactive.py` |

```mermaid
flowchart LR
  W[Wireframe says: police chevron] -->|no link| R[Rule JF-XCTX-008<br/>describes widget + DB projection]
  R --> T[Traceability: VERIFIED Wave 4 DB]
  R --> A[Acceptance names ui_shared_journey_unknown_state]
  A -.->|test does not exist| X((no UI assertion))
  T --> G[Gate: all rules VERIFIED]
  F5[Wave 5 FSAL: launch + screenshot > 10 KB] -->|tags XCTX-008 on Crown form| G
  G --> S[Ship: police and court have no bar]
  S -->|owner looks at screen| D[Defect found: ISS-050]
```

Verdict: the process produced **confidence without coverage**. Every gate passed honestly; none asked the question.

## 3. The same failure mode, seen again

The visualization gap is one instance of a general pattern: **a status claimed at one layer was read as a status at another.**

| ID | What happened | Layer confusion | Evidence |
|---|---|---|---|
| F1 | `JF-SCH-002` ("availability enforced") was `VERIFIED (Wave 4 DB)`, yet `reserve_slot` accepted any window until persona simulation found it (PSIM-2, ISS-057). | Verified the offer list, not the enforcement point. | `docs/PERSONA_SIMULATION_W7B.md` |
| F2 | Police to Crown and Crown to registry hand-offs were not wired (CAP-10/11) while the rules were `VERIFIED`. Found by a static completeness audit at takeover; fixed by ADR-012 (ISS-038/039). | Verified isolated procedures, not the journey. | `docs/DOMAIN_COMPLETENESS.md:458` |
| F3 | Traceability artifact paths (`sql/packages/jf_sec.sql`, `tests/db_security_tests.py`) do not exist in the checkout. | Traceability pointed at planned files, not built ones. | `DOMAIN_COMPLETENESS.md section 5, finding 3` |
| F4 | Bean emitted `SLOT_SELECTED` with `START_MIN`; the form ignored it, so slots could not be chosen (ISS-053). | Event emitted, never consumed; no test pairs emit with handler. | `ISSUE_LOG.md` |
| F5 | Buttons disabled for a non-scheduler looked like a defect twice (owner on Registry Clerk). | Correct behaviour with no visible reason. | 7B session |
| F6 | Component refactor (PR #95) passed its Java unit checks, then failed the live click regression: the calendar scrolled and a seed booking was misclicked and moved. | Unit-level pass, integration-level fail. A mutation test acted on a record it did not create (fixed in PR #97). | `HANDOFF-wave-7B.md` |
| F7 | Layout lint passed; the owner's Retina client clipped labels. | Estimated text widths vs real client metrics. | `UX_WAVE_BACKLOG.md`, backport item 18 |
| F8 | Wave 6 `.fmx` build, FSAL and test suites listed as `unverified` in `SKILL_COVERAGE.md` §4 after the work was reported done. | Reporting ran ahead of evidence. | `SKILL_COVERAGE.md` |
| F9 | Agent wrote `sql/20` (reports) and never compiled or tested it (ISS-048); a numbered patch restated stale package bodies (ISS-042). | Written is not deployed; patch scope unchecked. | `ISSUE_LOG.md` |
| F10 | A doc claim ("no procedure creates parties") was wrong (ISS-049); the Wave 5 "51 proven of 54" counted a PARTIAL rule as proven. | Prose and counters not reconciled with code/status. | `TAKEOVER_STATUS.md`, `ISSUE_LOG.md` |
| F11 | Demo data changed absolute counts and broke two baseline suites (ISS-044); committed fixed keys failed on re-run (ISS-028). | Tests coupled to fixture state. | `ISSUE_LOG.md` |
| F12 | Persona agents' "do not read .env" was an instruction, not a barrier; an earlier subagent dumped its environment (INC-001, credentials rotated). | Policy by prompt, not by tool boundary. | `ISSUE_LOG.md`, `PERSONA_SIMULATION_W7B.md` |
| F13 | I once reported "verified" on API output alone and the owner asked "did you check it?". | Claim stronger than evidence. | owner feedback |

## 4. What worked (keep)

- **Persona simulation found two real defects** that 98 deterministic DB tests had missed (PSIM-1 police bar, PSIM-2 `reserve_slot`). Cost about 62k tokens each. Adjudication by independent reproduction, then test first, then fix, was sound.
- **Trace line per visual refresh** (`PROCESS_BAR ctx key states`) made headless UI tests compare what was drawn with the authoritative API without reading pixels.
- **Bounded-context discipline** (no global status) held under pressure and gave the process bar a clean per-context API.
- **Signed rules plus `JF-EXT-*` for new proposals** prevented silent requirement drift.
- **Run ledger, checkpoints and handoffs** let work survive three agent changes (Neon to Claude, quota pauses, compaction).
- **Safe-scratch convention** (`safe_exec.py`) held after SB-001.

## 5. Limits of this review

- Written by the agent that built most of the work; it is not independent of its own memory. Hence the separate ChatGPT review, which must be written without reading this file.
- I did not re-run any suite for Wave 10 (owner instruction: no further 20-minute run). Numbers cited are from the repo record and the final 7B gate (db 14/14, ui 4/4, interactive 13/13).
- C2's 64 is a string search and is superseded by the investigation addendum, which classifies each reference. The XCTX-008 case was checked by hand: its DB test only proves the procedure ran, and no UI test with that intent existed before 7B.
- The Wave 5 FSAL pass criteria were read from `test_wave5_fsal.py` at `af4ee61`; earlier waves may have differed.
- Owner acceptance and desktop visual acceptance are not claimed.

## 6. Recommendations (not applied; need owner approval)

See `SKILL-IMPROVEMENT-BACKLOG.json` (ids SIB-001..) and `SKILL-GAP-ANALYSIS.md`. Top five, in order:

1. **Capability register with per-layer evidence** (`CAPABILITY-COMPLETENESS-METHODOLOGY.md`). A capability is `VERIFIED` only when every layer it claims has a passing test that asserts the user-visible outcome.
2. **Design-to-build diff gate**: every wireframe/spec line becomes a capability row; the gate fails if a row has no built screen and no test.
3. **Reject phantom tests**: acceptance test names must resolve to a real test id; a rule tagged `ui` must have a UI-layer test, not only a DB one.
4. **Usability gate before persona simulation** (visual, interaction, outcome) and **bean emit/handle pairing**.
5. **Measured text-clipping check** against real client metrics.

## 7. Addendum

`TRACEABILITY-AND-TEST-STRATEGY-INVESTIGATION.md` covers the coverage discrepancy, the eight claim levels (compile, render, interaction, DB enforcement, workflow completeness, role usability, independent outcome, owner acceptance), a traceability validator proposal with `coverage-manifest.schema.json`, and a change-aware test strategy.

## 8. Open owner decisions

Waves 8 and 9 skipped by owner decision (2026-12-21); unverified scope is listed in `checkpoints/wave-10.json`. Still open: ISS-058, ISS-059, font scale 0.75, desktop visual acceptance, hearing codes, ADR-014, P3 baseline, `safe_exec` hook, `DBMS_CRYPTO` grant, `.env.bak-*` names.
