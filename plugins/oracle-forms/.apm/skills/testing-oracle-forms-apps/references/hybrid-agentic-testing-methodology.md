# Hybrid deterministic and agentic testing methodology

Reusable for a new app, an existing legacy app and a replatforming. Derived from the JusticeFlow build (Waves 1-7), kept free of its entities. Status: **proposed method; the persona phases (C-E) were exercised only API-driven and scripted, not with live model personas or UI automation; refine in Wave 9.**

## Contents

- [Principles](#principles) • [Phase A](#phase-a-static-and-build-verification) • [Phase B](#phase-b-deterministic-runtime-verification) • [Phase C](#phase-c-generative-business-persona-simulation) • [Phase D](#phase-d-adversarial-and-boundary-simulation) • [Phase E](#phase-e-independent-defect-adjudication) • [Phase F](#phase-f-regression-conversion-and-corrective-loop)
- [Testing profiles](#testing-profiles) • [Headless and desktop verification](#headless-and-desktop-verification) • [Cost and orchestration](#cost-and-orchestration) • [Structured artifacts](#structured-artifacts) • [Status](#status)

Overview diagram: [hybrid-testing-lifecycle.mmd](diagrams/hybrid-testing-lifecycle.mmd). Colours: blue deterministic, orange generative, purple human gate, green evidence.

## Principles

1. Scripts run routine checks; generative agents build scenarios, explore, interpret and investigate.
2. Expected outcomes come from signed rules, acceptance criteria or an owner interview, never from the code under test.
3. The finder is not the verifier; the verifier uses a read-only account.
4. A finding without reproducible evidence is not a defect.
5. An agent meeting unexpected behaviour never edits a business rule; it reports.
6. Every confirmed defect becomes a deterministic regression.

## Phase A: static and build verification

Forms XML and schema validation; compile forms, libraries, menus and reports; database objects valid; Java components compiled and unit tested; static dependency and security checks; layout lint; environment prerequisites. Tools: `compiling-and-running-oracle-forms` (validate, compile), `building-oracle-forms-apps` (`lint_forms.py`, `layout_lint.py`, `safe_exec.py prereqs`), `building-forms-java-components` (`component_catalogue.py contract`).

## Phase B: deterministic runtime verification

Headless FSAL runs and native navigation; known input and output assertions; master-detail integrity; commit and rollback; workflow transitions; named-user authorization; row and field security; report generation and output validation; concurrency and locking; screenshot evidence. Tools: `scenarios.md`, `driving-and-testing-fsal.md`, `container-runner.md`, `manage_rules.py`, `slice_gate.py`. Architecture: [headless-fsal-testing-architecture.mmd](diagrams/headless-fsal-testing-architecture.mmd).

## Phase C: generative business persona simulation

Persona agents simulate ordinary users doing realistic work. Each receives (see `assets/templates/business-persona.json`): role and responsibilities; its authorized account (alias only, credential from the environment); business context and rules; synthetic scenario facts; permitted actions; business objectives; completion conditions; explicit restrictions. They act through authorized APIs and, where practical, FSAL. Cover routine flows, alternative paths, unusual valid combinations, missing information, interruption and recovery, concurrent work. Record usability issues, unexpected behaviour, missing requirements and possible defects. **Label every run API-driven or UI-driven** in the execution record; an API-driven run says nothing about the screen. No privileged, verifier or admin credentials. Fictional data only. Orchestration: [persona-simulation-orchestration.mmd](diagrams/persona-simulation-orchestration.mmd). Validator: `persona_check.py`.

## Phase D: adversarial and boundary simulation

Bounded exploration of the authorized test environment: unauthorized navigation, invalid transitions, stale state and versions, cross-role and cross-scope access, session isolation and reuse, forged component events, entitlement changes mid-session, replay, boundary values. Time-box and budget each probe; stay inside the test environment; no admin credentials; no destructive or load tests without approval.

## Phase E: independent defect adjudication

A different agent (or person) reproduces each finding from its evidence and classifies it: **confirmed defect, suspected defect, usability issue, missing requirement, existing intended behavior, false positive, unresolved uncertainty** (`assets/templates/defect-report.json`, `independent-verification-result.json`). Do not change rules because an agent was surprised. Diagram: [defect-to-regression-loop.mmd](diagrams/defect-to-regression-loop.mmd).

## Phase F: regression conversion and corrective loop

For each confirmed defect: reproduce; state the expected behaviour from its source rule; write a failing deterministic regression; correct; run it; run affected baseline suites; resume exploration. Record in `regression-conversion-record.json`. The aim is to move knowledge from model investigation into cheap scripts.

## Testing profiles

- **New application:** verify against signed requirements, decisions and rules.
- **Existing legacy application:** characterization tests from discovered logic and observed runtime behaviour; mark each as *observed* until a business owner marks it *approved*; do not assume existing behaviour is correct. Input contract: discovery outputs as lists of candidate rules with source, confidence and evidence path (documented, tool-agnostic; no dependency on one discovery tool). Diagram: [legacy-characterization-testing.mmd](diagrams/legacy-characterization-testing.mmd).
- **Replatforming:** keep the business acceptance contract (`business-acceptance-contract.json`) independent of Forms; run it through adapters (legacy Forms, modern UI, API); compare outcomes, denials, state transitions, reports and data integrity; record intentional changes in a separate register from regressions. Diagram: [replatforming-equivalence-testing.mmd](diagrams/replatforming-equivalence-testing.mmd).

## Headless and desktop verification

Supported: headless FSAL on a virtual display driven by a Robot in a container; separate named-user sessions (one at a time); credentials only from the environment, never in arguments, logs or screenshots; record the environment (`display_env.py`); screenshots as evidence and, if compared, against a baseline from the same environment; verify Java bean events through the form trace; wait on trace markers or database state, not arbitrary sleeps (sleep only as a bounded fallback with a timeout and a failure message); verify the native fallback when the component is absent; verify session end and that a later user sees no stale state. Limits: headless success does **not** prove desktop usability (fonts, scaling and window metrics differ); actual desktop visual acceptance is the requestor's.

## Cost and orchestration

Bounded work orders with budgets and progress files (`workorder.py`), independent acceptance, resumable runs and fresh sessions (checkpoint plus `workorder.py resume`). Record per run: active time (`workorder.py active-time`), model usage where measurable, test and scenario counts, confirmed vs false-positive findings, reproduction success rate, regressions created, recurring defects prevented, human interventions (`assets/templates/coverage-evidence-manifest.json`).

## Structured artifacts

Templates in `assets/templates/`; `scripts/check_test_artifacts.py` validates them (required fields, independent expectation source, API/UI label, adjudication classes, no embedded secrets). Reuse `persona_check.py` and `slice_gate.py` rather than new checkers.

## Status

Implemented: this reference, six diagrams (structure checked; **rendering not verified**: the local `mmdc` lacks a browser), nine templates, `check_test_artifacts.py` with tests, SKILL.md and routing examples. Proposed: live model persona agents, UI-driven personas, legacy-discovery input adapter, equivalence comparator script. Deferred: refinement from Wave 7/9 persona experience.

## Extension: coordinated multi-role simulation
See [hybrid-persona-business-process-testing.md](hybrid-persona-business-process-testing.md) (definitions, lifecycle, related work, case study, proposed research design) and [multi-role-relay-simulation.md](multi-role-relay-simulation.md).
