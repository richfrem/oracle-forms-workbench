# Behavioral Equivalence Testing (Layers A–D)

Diagram: [behavioral-equivalence.mmd](diagrams/behavioral-equivalence.mmd).

## Platform-Neutral Scenario Contract

Define scenarios once in `scenario-contract.json` against **signed business rules** before building the target:
- **Forms adapter:** FSAL + Java Robot (`testing-oracle-forms-apps` — `manage_rules.py`, `run_scenario.py`, `business-rules-and-tests.md`, `capability-traceability-and-change-aware-testing.md`, `owner-signoff-and-uat-guide.md`).
- **APEX adapter:** Playwright / headless Chromium.
- **Independent expected outcomes:** DB state assertions, audit attribution, allow/deny authorization checks, and report data. Never compare two broken systems as proof.

## Verification Layers (Mirroring `building-forms-java-components`)

| Layer | Scope | Tooling | Pass Condition |
|---|---|---|---|
| **A — Offline metadata** | Source manifests, capability matrix, APEXlang offline syntax | `validate_migration_artifacts.py`, SQLcl `apex validate` | 0 schema/contract errors |
| **B — Deterministic contracts** | Unit/API/DB tests, caller-contract checks, rule allow/deny | `check_caller_contracts.py`, DB test runner | 100% signed rules tested (allow + deny) |
| **C — Headless UI render** | Functional UI + **pinned default viewport** geometry | Playwright / Chromium | No unintended scroll, clipping, or overflow; key flows pass |
| **D — Live equivalence & security** | Pooled-session isolation, concurrency, source vs target state | Separate read-only verifier + FSAL baseline | Normalized state, audit, and authz match |

## Generative Persona Simulations

Scripted API journeys alone do not qualify as persona simulations. Follow the persona-testing patterns in `testing-oracle-forms-apps` (`hybrid-agentic-testing-methodology.md`, `hybrid-persona-business-process-testing.md`, `multi-role-relay-simulation.md`, `persona-modes-and-constrained-runner.md`):
- Run constrained test accounts through real UI actions.
- Adjudicate failures independently.
- Convert every accepted defect into a permanent deterministic regression scenario.
